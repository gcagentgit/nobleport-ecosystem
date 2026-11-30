"""NobleHub Telegram bridge v0.2.0 — Telegram messages become sales leads.

Replaces the standalone Node bridge (code/noblehub_telegram_bridge_v0.1.0),
which wrote straight to HubSpot and auto-replied. Here every private Telegram
message enters the same Sales Rep Agent System as web, phone, email, social
and referral leads:

  webhook (secret required) -> idempotency + hash-chained inbound ledger
    -> /start, /stop, admin commands
    -> classify (payment / contract / safety are human-gated)
    -> new chat: RawLead(channel="telegram") -> orchestrator.intake
         (dedupe, score, capture, assign, next action)
       known chat: inbound touch + note on the existing opportunity
    -> orchestrator.run: outreach_agent drafts the first reply and PARKS it
    -> admin alert; state persisted to SQLite

What is sent without a human signature, and only these fixed texts:
  * /start welcome (with the AI-assistant disclaimer) and /stop confirmation
  * the life-safety notice ("call 911") — protective action never waits
  * the fixed acknowledgement, ONLY when AUTO_ACK=true (default false)
Every other customer-facing message is a SEND_OUTBOUND action that waits for
a human approval, which then goes through the gateway / governance gate.
Templates are screened against launch-gates.json prohibited claims at start
and the bridge refuses to start if one matches.

Run:  TELEGRAM_WEBHOOK_SECRET=... python -m core.sales.telegram
"""

from __future__ import annotations

import asyncio
import hmac
import json
import logging
import os
import re
import sys
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Optional, Protocol

from ..gateway.config import settings
from ..gateway.governance import GovernanceGate
from .approvals import ApprovalError
from .crm import InMemoryCrm
from .models import (ActionStatus, ActionType, Opportunity, PipelineStage, RawLead, SalesRep,
                     TERMINAL_STAGES, utcnow)
from .orchestrator import SalesOrchestrator
from .scoring import PRIMARY_MARKET_TOWNS
from .store import SqliteSalesStore

log = logging.getLogger("nobleport.sales.telegram")

CHANNEL = "telegram"
VERSION = "0.2.0"

# --- Fixed templates (the only texts sent without a signature) ---------------
TEMPLATES: dict[str, str] = {
    "start": (
        "Welcome to NoblePort Construction. Stephanie.ai is NoblePort's executive orchestration "
        "assistant for intake, routing, document preparation, workflow tracking, and human-gated "
        "decision support. A NoblePort team member reviews every request before anything is "
        "scheduled, priced or agreed.\n\n"
        "Tell us about your project (roof, remodel, addition, deck, permit question) with your town "
        "and the best email or phone to reach you. Send /stop at any time to opt out."
    ),
    "ack": (
        "Thanks, your request is logged. A NoblePort team member will review it and follow up. "
        "Nothing in this chat is a quote, a schedule commitment or a contract."
    ),
    "gated": (
        "Thanks. This needs review by a NoblePort team member before we respond, and someone will "
        "reach out directly. Please don't send payment or banking details in this chat."
    ),
    "safety": "If anyone is in danger, call 911 now. Your message has been flagged for immediate human review.",
    "stop": "You're opted out. NoblePort won't message you here again unless you write to us.",
}

# --- Classification (ported from v0.1.0) -------------------------------------
INTENTS: tuple[tuple[str, re.Pattern], ...] = (
    ("estimate", re.compile(r"\b(estimate|quote|price|bid|cost)\b", re.I)),
    ("roof", re.compile(r"\b(roof|shingle|leak|flashing|gutter)\b", re.I)),
    ("permit", re.compile(r"\b(permit|inspection|zoning|variance)\b", re.I)),
    ("schedule", re.compile(r"\b(schedule|appointment|site visit|walkthrough|when can)\b", re.I)),
    ("payment", re.compile(r"\b(pay|payment|invoice|deposit|refund|wire|venmo|zelle)\b", re.I)),
    ("contract", re.compile(r"\b(contract|sign|agreement|warranty claim|lawyer|93a|lawsuit)\b", re.I)),
    ("safety", re.compile(r"\b(injur\w*|hazard|collapse\w*|fire|gas leak|electrocut\w*|emergency)\b", re.I)),
)
HUMAN_GATED = frozenset({"payment", "contract", "safety"})

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}")
_MONEY = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s*(k)?\b", re.I)
_PROJECT_WORDS: tuple[tuple[str, re.Pattern], ...] = (
    ("roof", re.compile(r"\b(roof|shingle|leak|flashing)\b", re.I)),
    ("deck", re.compile(r"\bdeck\b", re.I)),
    ("siding", re.compile(r"\bsiding\b", re.I)),
    ("foundation", re.compile(r"\bfoundation\b", re.I)),
    ("addition", re.compile(r"\baddition\b", re.I)),
    ("adu", re.compile(r"\b(adu|in-law|accessory dwelling)\b", re.I)),
    ("new_construction", re.compile(r"\b(new home|new construction|build a house)\b", re.I)),
    ("commercial", re.compile(r"\b(commercial|office|retail|storefront)\b", re.I)),
    ("hvac", re.compile(r"\b(hvac|heat pump|furnace|mini[- ]split)\b", re.I)),
    ("electrical", re.compile(r"\belectric\w*\b", re.I)),
    ("plumbing", re.compile(r"\bplumb\w*\b", re.I)),
    ("painting", re.compile(r"\bpaint\w*\b", re.I)),
    ("demolition", re.compile(r"\bdemo\w*\b", re.I)),
    ("renovation", re.compile(r"\b(kitchen|bath\w*|remodel\w*|renovat\w*)\b", re.I)),
)
_TOWNS = sorted(PRIMARY_MARKET_TOWNS, key=len, reverse=True)


@dataclass(frozen=True)
class Classification:
    intents: tuple[str, ...]
    gated: tuple[str, ...]

    @property
    def requires_approval(self) -> bool:
        return bool(self.gated)


def classify(text: str = "") -> Classification:
    hits = tuple(name for name, rx in INTENTS if rx.search(text or ""))
    return Classification(hits or ("general",), tuple(h for h in hits if h in HUMAN_GATED))


def extract_contact(text: str = "") -> dict[str, Optional[str]]:
    email = _EMAIL.search(text or "")
    phone = _PHONE.search(text or "")
    return {"email": email.group(0) if email else None, "phone": phone.group(0) if phone else None}


def guess_project_type(text: str = "") -> str:
    for name, rx in _PROJECT_WORDS:
        if rx.search(text or ""):
            return name
    return "other"


def guess_town(text: str = "") -> Optional[str]:
    low = (text or "").lower()
    for town in _TOWNS:
        if re.search(rf"\b{re.escape(town)}\b", low):
            return f"{town.title()}, MA"
    return None


def guess_budget(text: str = "") -> tuple[Optional[int], Optional[int]]:
    vals = []
    for m in _MONEY.finditer(text or ""):
        v = float(m.group(1).replace(",", ""))
        vals.append(int(v * 1000) if m.group(2) else int(v))
    if not vals:
        return None, None
    return (min(vals), max(vals)) if len(vals) > 1 else (None, vals[0])


# --- Telegram transport -------------------------------------------------------------
class TelegramSender(Protocol):
    async def send(self, chat_id: int, text: str) -> Any: ...


class TelegramApi:
    """Bot API over urllib (standard library). Used only when a token is set."""

    def __init__(self, token: str, timeout_s: float = 10.0):
        if not token:
            raise ValueError("TELEGRAM_BOT_TOKEN is required for TelegramApi")
        self._base = f"https://api.telegram.org/bot{token}"
        self.timeout_s = timeout_s

    def _post(self, method: str, body: dict) -> dict:
        import urllib.request
        req = urllib.request.Request(f"{self._base}/{method}", data=json.dumps(body).encode(),
                                     headers={"content-type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout_s) as r:   # noqa: S310 (fixed host)
            return json.loads(r.read().decode() or "{}")

    async def send(self, chat_id: int, text: str) -> dict:
        return await asyncio.to_thread(self._post, "sendMessage", {"chat_id": chat_id, "text": text})


class LogOnlySender:
    """No token configured: record what would have been sent, send nothing."""

    def __init__(self):
        self.outbox: list[tuple[int, str]] = []

    async def send(self, chat_id: int, text: str) -> dict:
        self.outbox.append((chat_id, text))
        log.info("would send to %s: %s", chat_id, text[:80])
        return {"ok": True, "simulated": True}


# --- Bridge ---------------------------------------------------------------------------
@dataclass(frozen=True)
class BridgeConfig:
    webhook_secret: str
    admin_chat_id: Optional[int] = None
    admin_user_id: Optional[int] = None
    auto_ack: bool = False
    test_mode: bool = True


class TemplateRefused(ValueError):
    pass


def screen_templates(templates: dict[str, str], prohibited: tuple[str, ...]) -> None:
    for key, text in templates.items():
        low = text.lower()
        hits = [t for t in prohibited if re.search(rf"\b{re.escape(t.lower())}\b", low)]
        if hits:
            raise TemplateRefused(f"template {key!r} contains prohibited claim(s): {hits}")


class TelegramBridge:
    def __init__(self, orch: SalesOrchestrator, store: SqliteSalesStore, sender: TelegramSender,
                 config: BridgeConfig, *, gate: Optional[GovernanceGate] = None,
                 templates: Optional[dict[str, str]] = None):
        if not config.webhook_secret:
            raise ValueError("webhook secret is required (fail closed)")
        self.orch, self.store, self.sender, self.config = orch, store, sender, config
        self.templates = dict(templates or TEMPLATES)
        screen_templates(self.templates, (gate or orch.gate).prohibited)
        # approved telegram replies are delivered through this sender
        self.orch.senders.setdefault(CHANNEL, self._send_to_opportunity)
        hydrate(orch, store)

    # -- webhook auth ------------------------------------------------------
    def authorized(self, header_value: Optional[str]) -> bool:
        return bool(header_value) and hmac.compare_digest(header_value, self.config.webhook_secret)

    # -- main entry ---------------------------------------------------------
    async def handle_update(self, update: dict) -> dict:
        update_id = update.get("update_id")
        if update_id is None:
            return {"ignored": "no update_id"}
        if self.store.seen(CHANNEL, update_id):
            return {"duplicate": update_id}
        self.store.append_inbound(CHANNEL, update_id, update)
        result = await self._dispatch(update)
        self._persist()
        self.store.mark_processed(CHANNEL, update_id)
        return result

    async def _dispatch(self, update: dict) -> dict:
        msg = update.get("message") or update.get("edited_message")
        if not msg or not isinstance(msg.get("text"), str):
            return {"ignored": "not a text message"}
        chat = msg.get("chat") or {}
        sender = msg.get("from") or {}
        chat_id, text = chat.get("id"), msg["text"].strip()

        if self._is_admin(chat_id, sender.get("id")):
            return await self._admin(text, sender, msg)
        if chat.get("type", "private") != "private":
            return {"ignored": "group chats are not intake"}
        if text.startswith("/start"):
            await self._system_send(chat_id, "start")
            return {"handled": "start"}
        if text.lower() in ("/stop", "stop", "unsubscribe"):
            return await self._opt_out(chat_id)
        if text.startswith("/"):
            return {"ignored": "unknown command"}
        return await self._lead_message(chat_id, sender, text, msg)

    # -- customer messages ----------------------------------------------------
    async def _lead_message(self, chat_id: int, sender: dict, text: str, msg: dict) -> dict:
        cls = classify(text)
        out: dict[str, Any] = {"chat_id": chat_id, "intents": list(cls.intents), "gated": list(cls.gated)}

        # life-safety first: protective action never waits for a signature or the CRM
        if "safety" in cls.gated:
            await self._system_send(chat_id, "safety")
            out["safety_notice_sent"] = True

        opp = self._open_opportunity_for(chat_id)
        if opp is None:
            raw = self._raw_lead(chat_id, sender, text, msg)
            first = await self.orch.intake(raw)
            opp = self.orch.opportunities[first.opportunity_id]
            out["new_lead"] = True
            loop = await self.orch.run(opp) if opp.pipeline_stage is PipelineStage.ASSIGNED else first
        else:
            self.orch.inbound_reply(opp.opportunity_id, CHANNEL, text[:500])
            await self.orch.crm.add_note(deal_id=opp.deal_id, contact_id=opp.contact_id,
                                         body=f"[Telegram] {text}", by="telegram_bridge")
            loop = await self.orch.run(opp)
            out["new_lead"] = False

        if cls.requires_approval:
            for tag in ("human_review_required", *[f"gated:{g}" for g in cls.gated]):
                if tag not in opp.tags:
                    opp.tags.append(tag)
            await self.orch.crm.add_note(deal_id=opp.deal_id, contact_id=opp.contact_id,
                                         body=f"HUMAN REVIEW REQUIRED ({', '.join(cls.gated)}): {text}",
                                         by="telegram_bridge")

        if self.config.auto_ack and "safety" not in cls.gated and not opp.contact.do_not_contact:
            await self._system_send(chat_id, "gated" if cls.requires_approval else "ack", opp=opp)
            out["auto_ack_sent"] = True

        out.update(opportunity_id=opp.opportunity_id, stage=opp.pipeline_stage.value,
                   assigned_rep=opp.assigned_rep, score=opp.score,
                   parked=[a.action_id for a in loop.parked],
                   parked_types=[a.action_type.value for a in loop.parked])
        await self._alert_admin(opp, text, cls, loop.parked)
        return out

    def _raw_lead(self, chat_id: int, sender: dict, text: str, msg: dict) -> RawLead:
        c = extract_contact(text)
        bmin, bmax = guess_budget(text)
        name = " ".join(x for x in (sender.get("first_name"), sender.get("last_name")) if x).strip()
        received = datetime.fromtimestamp(msg["date"], tz=timezone.utc) if msg.get("date") else utcnow()
        return RawLead(channel=CHANNEL, name=name or f"@{sender.get('username') or chat_id}",
                       email=c["email"], phone=c["phone"], property_address=guess_town(text),
                       project_type=guess_project_type(text), description=text,
                       budget_min=bmin, budget_max=bmax,
                       telegram_chat_id=chat_id, telegram_username=sender.get("username"),
                       received_at=received,
                       raw={"telegram_user_id": sender.get("id"), "message_id": msg.get("message_id")})

    def _open_opportunity_for(self, chat_id: int) -> Optional[Opportunity]:
        opp_id = self.orch.deduper.by_telegram.get(chat_id)
        opp = self.orch.opportunities.get(opp_id) if opp_id else None
        if opp is None or opp.pipeline_stage in TERMINAL_STAGES or opp.duplicate_of:
            return None
        return opp

    async def _opt_out(self, chat_id: int) -> dict:
        opp_id = self.orch.deduper.by_telegram.get(chat_id)
        opp = self.orch.opportunities.get(opp_id) if opp_id else None
        if opp:
            opp.contact.do_not_contact = True
            if "do_not_contact" not in opp.tags:
                opp.tags.append("do_not_contact")
            for a in self.orch.approvals.pending():          # nothing parked may go out now
                if a.opportunity_id == opp.opportunity_id and a.action_type in (
                        ActionType.SEND_OUTBOUND, ActionType.SEND_PROPOSAL):
                    self.orch.reject(a.action_id, reason="contact opted out", by="telegram_opt_out")
        await self._system_send(chat_id, "stop")
        return {"handled": "stop", "opportunity_id": opp_id}

    # -- admin (Michael) --------------------------------------------------------
    def _is_admin(self, chat_id: Any, user_id: Any) -> bool:
        c = self.config
        return (c.admin_chat_id is not None and c.admin_user_id is not None
                and chat_id == c.admin_chat_id and user_id == c.admin_user_id)

    async def _admin(self, text: str, sender: dict, msg: dict) -> dict:
        parts = text.split(maxsplit=2)
        cmd = parts[0].lower() if parts else ""
        approver = f"telegram:{sender.get('username') or sender.get('id')}"
        if cmd == "/pending":
            lines = [self._describe(a) for a in self.orch.pending()[:15]] or ["Nothing pending."]
            await self.sender.send(self.config.admin_chat_id, "\n\n".join(lines))
            return {"admin": "pending", "count": len(self.orch.pending())}
        if cmd == "/approve" and len(parts) >= 2:
            signature = f"tg:{sender.get('id')}:{msg.get('message_id')}:{msg.get('date')}"
            try:
                a = await self.orch.approve(parts[1], signature=signature, approver=approver)
                reply = f"Approved and executed {a.action_id} ({a.action_type.value})."
            except (ApprovalError, PermissionError, KeyError) as exc:
                reply = f"Not executed: {exc}"
            await self.sender.send(self.config.admin_chat_id, reply)
            return {"admin": "approve", "action_id": parts[1], "reply": reply}
        if cmd == "/reject" and len(parts) >= 2:
            reason = parts[2] if len(parts) > 2 else "rejected by admin"
            try:
                self.orch.reject(parts[1], reason=reason, by=approver)
                reply = f"Rejected {parts[1]}."
            except ApprovalError as exc:
                reply = f"Not rejected: {exc}"
            await self.sender.send(self.config.admin_chat_id, reply)
            return {"admin": "reject", "action_id": parts[1], "reply": reply}
        if cmd == "/funnel":
            v = self.orch.command_view()
            reply = (f"Open {v['opportunities']['open']} of {v['opportunities']['total']} · "
                     f"pending approvals {v['pending_approvals']['total']} · "
                     f"by source {v['opportunities']['by_source']}")
            await self.sender.send(self.config.admin_chat_id, reply)
            return {"admin": "funnel"}
        await self.sender.send(self.config.admin_chat_id,
                               "Commands: /pending, /approve <id>, /reject <id> [reason], /funnel")
        return {"admin": "help"}

    def _describe(self, a) -> str:
        opp = self.orch.opportunities.get(a.opportunity_id or "")
        who = opp.contact.name if opp else "?"
        body = str(a.payload.get("body", ""))[:160]
        ch = f" via {a.channel.value}" if a.channel else ""
        return f"{a.action_id} · {a.action_type.value}{ch} · {who}\n{body}".rstrip()

    async def _alert_admin(self, opp: Opportunity, text: str, cls: Classification, parked) -> None:
        if self.config.admin_chat_id is None:
            return
        flag = f"⚠️ HUMAN REVIEW ({', '.join(cls.gated)}) " if cls.requires_approval else ""
        lines = [f"{flag}Telegram lead {opp.opportunity_id} · {opp.contact.name or '?'} · "
                 f"score {opp.score} · {opp.pipeline_stage.value} · rep {opp.assigned_rep or '-'}",
                 text[:400]]
        for a in parked:
            lines.append(f"Parked: /approve {a.action_id}  ({a.action_type.value})")
        await self.sender.send(self.config.admin_chat_id, "\n".join(lines))

    # -- sending ------------------------------------------------------------------
    async def _system_send(self, chat_id: int, key: str, opp: Optional[Opportunity] = None) -> None:
        text = self.templates[key]
        await self.sender.send(chat_id, text)
        if opp is not None:
            opp.touch("outbound", CHANNEL, "telegram_bridge", f"fixed template: {key}")
            await self.orch.crm.add_note(deal_id=opp.deal_id, contact_id=opp.contact_id,
                                         body=f"Fixed template '{key}' sent on Telegram", by="telegram_bridge")

    async def _send_to_opportunity(self, opp: Opportunity, body: str) -> None:
        if not opp.contact.telegram_chat_id:
            raise PermissionError("no Telegram chat to reply in")
        await self.sender.send(opp.contact.telegram_chat_id, body)

    # -- persistence -------------------------------------------------------------------
    def _persist(self) -> None:
        for opp in self.orch.opportunities.values():
            self.store.save_opportunity(opp)
        for a in self.orch.approvals.all():
            self.store.save_action(a)
        self.store.save_learning(self.orch.learning.all())


def hydrate(orch: SalesOrchestrator, store: SqliteSalesStore) -> None:
    """Load persisted state into a fresh orchestrator (idempotent)."""
    for opp in store.load_opportunities():
        if opp.opportunity_id in orch.opportunities:
            continue
        orch.opportunities[opp.opportunity_id] = opp
        orch.deduper.index(opp)
        if opp.is_open and opp.assigned_rep:
            orch.assigner.note_assignment(opp.assigned_rep)
    orch.approvals.restore(a for a in store.load_actions()
                           if a.action_id not in {x.action_id for x in orch.approvals.all()})
    for rec in store.load_learning():
        orch.learning._by_rep.setdefault(rec.rep_id, rec)


# --- HTTP surface (standard library) ---------------------------------------------------------
MAX_BODY = 1_000_000


def make_handler(bridge: TelegramBridge, loop: asyncio.AbstractEventLoop):
    class Handler(BaseHTTPRequestHandler):
        server_version = f"NobleHubTelegram/{VERSION}"

        def _json(self, code: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, fmt, *args):  # route to logging, not stderr
            log.info("%s %s", self.address_string(), fmt % args)

        def do_GET(self):
            if self.path == "/health":
                seq, h = bridge.store.head()
                return self._json(200, {"ok": True, "version": VERSION, "test_mode": bridge.config.test_mode,
                                        "auto_ack": bridge.config.auto_ack,
                                        "ledger_head": {"seq": seq, "hash": h}})
            return self._json(404, {"error": "not_found"})

        def do_POST(self):
            if self.path != "/telegram/webhook":
                return self._json(404, {"error": "not_found"})
            if not bridge.authorized(self.headers.get("x-telegram-bot-api-secret-token")):
                return self._json(401, {"error": "unauthorized"})
            length = int(self.headers.get("content-length") or 0)
            if length <= 0 or length > MAX_BODY:
                return self._json(400, {"error": "bad_length"})
            try:
                update = json.loads(self.rfile.read(length))
            except json.JSONDecodeError:
                return self._json(400, {"error": "bad_json"})
            try:
                fut = asyncio.run_coroutine_threadsafe(bridge.handle_update(update), loop)
                out = fut.result(timeout=25)
            except Exception as exc:            # not marked processed -> Telegram retries
                log.exception("update failed")
                return self._json(500, {"error": type(exc).__name__})
            log.info(json.dumps({"at": utcnow().isoformat(), **out}, default=str))
            return self._json(200, {"ok": True})

    return Handler


def serve(bridge: TelegramBridge, host: str = "0.0.0.0", port: int = 8080) -> HTTPServer:
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()
    return HTTPServer((host, port), make_handler(bridge, loop))


def build_from_env(env: dict[str, str] = os.environ) -> TelegramBridge:
    secret = env.get("TELEGRAM_WEBHOOK_SECRET", "")
    if not secret:
        raise SystemExit("TELEGRAM_WEBHOOK_SECRET is required; refusing to start (fail closed)")
    test_mode = env.get("TEST_MODE", "true").lower() != "false"
    reps = [SalesRep(rep_id=env.get("SALES_REP_ID", "rep_michael"), name=env.get("SALES_REP_NAME", "Michael"),
                     hubspot_owner_id=env.get("HUBSPOT_OWNER_ID") or None)]
    if test_mode or not env.get("HUBSPOT_TOKEN"):
        crm = InMemoryCrm()                       # TEST_MODE: no HubSpot writes at all
    else:
        from .crm import HubSpotCrm
        crm = HubSpotCrm(env["HUBSPOT_TOKEN"])
    token = env.get("TELEGRAM_BOT_TOKEN", "")
    sender: TelegramSender = TelegramApi(token) if token else LogOnlySender()
    as_int = lambda k: int(env[k]) if env.get(k) else None  # noqa: E731
    cfg = BridgeConfig(webhook_secret=secret, admin_chat_id=as_int("ADMIN_CHAT_ID"),
                       admin_user_id=as_int("ADMIN_USER_ID"),
                       auto_ack=env.get("AUTO_ACK", "false").lower() == "true", test_mode=test_mode)
    store = SqliteSalesStore(env.get("SALES_DB", "sales.db"))
    return TelegramBridge(SalesOrchestrator(crm, reps), store, sender, cfg)


def main() -> int:  # pragma: no cover
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    bridge = build_from_env()
    port = int(os.environ.get("PORT", "8080"))
    server = serve(bridge, port=port)
    log.info("NobleHub Telegram bridge %s on :%s (TEST_MODE=%s, AUTO_ACK=%s)", VERSION, port,
             bridge.config.test_mode, bridge.config.auto_ack)
    server.serve_forever()
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
