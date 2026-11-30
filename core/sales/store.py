"""SQLite persistence for the sales system — standard library only.

Holds the orchestrator's working state so a restart does not lose leads or
the approval queue, plus an append-only, hash-chained inbound ledger:

    inbound_ledger(seq, at, channel, update_id, body_json, prev_hash, hash)

Each row's hash covers the previous hash and the row body, so editing,
reordering or deleting a row breaks ``verify_chain``. ``head()`` returns
(seq, hash) to record somewhere outside this database (the external anchor):
truncating the tail is only detectable against that anchor.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional

from .learning import RepLearning
from .models import Opportunity, SalesAction, utcnow

GENESIS = "0" * 64


def _locked(fn):
    def wrapper(self, *a, **kw):
        with self._lock:
            return fn(self, *a, **kw)
    wrapper.__name__, wrapper.__doc__ = fn.__name__, fn.__doc__
    return wrapper

_SCHEMA = """
CREATE TABLE IF NOT EXISTS opportunities (id TEXT PRIMARY KEY, body TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS actions (id TEXT PRIMARY KEY, status TEXT NOT NULL, body TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS rep_learning (rep_id TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS processed_updates (channel TEXT NOT NULL, update_id TEXT NOT NULL,
    PRIMARY KEY (channel, update_id));
CREATE TABLE IF NOT EXISTS inbound_ledger (
    seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, channel TEXT NOT NULL,
    update_id TEXT, body TEXT NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL);
"""


def _hash(prev: str, at: str, channel: str, update_id: Optional[str], body: str) -> str:
    material = json.dumps([prev, at, channel, update_id, body], separators=(",", ":"))
    return hashlib.sha256(material.encode()).hexdigest()


class SqliteSalesStore:
    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        # one connection shared by the webhook thread and the event-loop thread;
        # every access goes through self._lock
        self.db = sqlite3.connect(self.path, isolation_level=None, check_same_thread=False)
        self._lock = threading.RLock()
        self.db.executescript(_SCHEMA)

    @_locked
    def close(self) -> None:
        self.db.close()

    # --- state ---------------------------------------------------------------
    @_locked
    def save_opportunity(self, opp: Opportunity) -> None:
        self.db.execute("INSERT OR REPLACE INTO opportunities VALUES (?,?,?)",
                        (opp.opportunity_id, opp.model_dump_json(), utcnow().isoformat()))

    @_locked
    def load_opportunities(self) -> list[Opportunity]:
        rows = self.db.execute("SELECT body FROM opportunities ORDER BY id").fetchall()
        return [Opportunity.model_validate_json(r[0]) for r in rows]

    @_locked
    def save_action(self, action: SalesAction) -> None:
        self.db.execute("INSERT OR REPLACE INTO actions VALUES (?,?,?,?)",
                        (action.action_id, action.status.value, action.model_dump_json(),
                         utcnow().isoformat()))

    @_locked
    def load_actions(self) -> list[SalesAction]:
        rows = self.db.execute("SELECT body FROM actions ORDER BY id").fetchall()
        return [SalesAction.model_validate_json(r[0]) for r in rows]

    @_locked
    def save_learning(self, records: Iterable[RepLearning]) -> None:
        for r in records:
            self.db.execute("INSERT OR REPLACE INTO rep_learning VALUES (?,?)", (r.rep_id, r.model_dump_json()))

    @_locked
    def load_learning(self) -> list[RepLearning]:
        return [RepLearning.model_validate_json(r[0])
                for r in self.db.execute("SELECT body FROM rep_learning ORDER BY rep_id")]

    # --- idempotency -----------------------------------------------------------
    @_locked
    def seen(self, channel: str, update_id: Any) -> bool:
        return self.db.execute("SELECT 1 FROM processed_updates WHERE channel=? AND update_id=?",
                               (channel, str(update_id))).fetchone() is not None

    @_locked
    def mark_processed(self, channel: str, update_id: Any) -> None:
        """Recorded only after an update was fully handled, so a failed attempt
        is retried by the sender instead of being lost."""
        self.db.execute("INSERT OR IGNORE INTO processed_updates VALUES (?,?)", (channel, str(update_id)))

    # --- hash-chained inbound ledger ---------------------------------------------
    @_locked
    def append_inbound(self, channel: str, update_id: Any, payload: dict,
                       at: Optional[datetime] = None) -> str:
        at_s = (at or utcnow()).isoformat()
        body = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
        uid = None if update_id is None else str(update_id)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self.db.execute("SELECT hash FROM inbound_ledger ORDER BY seq DESC LIMIT 1").fetchone()
            prev = row[0] if row else GENESIS
            h = _hash(prev, at_s, channel, uid, body)
            self.db.execute("INSERT INTO inbound_ledger (at, channel, update_id, body, prev_hash, hash) "
                            "VALUES (?,?,?,?,?,?)", (at_s, channel, uid, body, prev, h))
            self.db.execute("COMMIT")
        except Exception:
            self.db.execute("ROLLBACK")
            raise
        return h

    @_locked
    def head(self) -> tuple[int, str]:
        row = self.db.execute("SELECT seq, hash FROM inbound_ledger ORDER BY seq DESC LIMIT 1").fetchone()
        return (row[0], row[1]) if row else (0, GENESIS)

    @_locked
    def verify_chain(self, anchor: Optional[tuple[int, str]] = None) -> tuple[bool, str]:
        """(ok, reason). With an external ``anchor`` (seq, hash) taken earlier,
        also detects truncation of rows at or before that point."""
        prev = GENESIS
        last_seq = 0
        seen_anchor = anchor is None or anchor[0] == 0
        for seq, at, ch, uid, body, prev_hash, h in self.db.execute(
                "SELECT seq, at, channel, update_id, body, prev_hash, hash FROM inbound_ledger ORDER BY seq"):
            if prev_hash != prev:
                return False, f"chain broken at seq {seq}"
            if _hash(prev_hash, at, ch, uid, body) != h:
                return False, f"row {seq} was modified"
            if anchor and seq == anchor[0]:
                if h != anchor[1]:
                    return False, f"anchor mismatch at seq {seq}"
                seen_anchor = True
            prev, last_seq = h, seq
        if not seen_anchor:
            return False, f"ledger truncated before anchored seq {anchor[0]} (last seq {last_seq})"
        return True, "ok"
