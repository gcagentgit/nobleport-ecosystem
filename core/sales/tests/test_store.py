from core.sales.store import GENESIS, SqliteSalesStore


def _filled(n=3):
    s = SqliteSalesStore()
    for i in range(n):
        s.append_inbound("telegram", i, {"text": f"m{i}"})
    return s


def test_chain_verifies_and_head_moves():
    s = _filled()
    assert s.verify_chain() == (True, "ok")
    seq, h = s.head()
    assert seq == 3 and h != GENESIS


def test_modified_row_is_detected():
    s = _filled()
    s.db.execute("UPDATE inbound_ledger SET body='{\"text\":\"forged\"}' WHERE seq=2")
    ok, why = s.verify_chain()
    assert not ok and "modified" in why


def test_deleted_middle_row_breaks_the_chain():
    s = _filled()
    s.db.execute("DELETE FROM inbound_ledger WHERE seq=2")
    ok, why = s.verify_chain()
    assert not ok and "broken" in why


def test_truncation_is_caught_only_against_an_external_anchor():
    s = _filled()
    anchor = s.head()
    s.db.execute("DELETE FROM inbound_ledger WHERE seq=3")
    assert s.verify_chain() == (True, "ok")              # internally consistent after truncation
    ok, why = s.verify_chain(anchor)
    assert not ok and "truncated" in why


def test_rewritten_tail_is_caught_by_the_anchor():
    """An attacker with database access replaces the last row and recomputes a
    valid hash: the chain alone still verifies, only the anchor catches it."""
    from core.sales.store import _hash
    s = _filled()
    anchor = s.head()
    prev = s.db.execute("SELECT hash FROM inbound_ledger WHERE seq=2").fetchone()[0]
    at, body = "2026-11-30T00:00:00+00:00", '{"text":"rewritten"}'
    s.db.execute("UPDATE inbound_ledger SET at=?, body=?, hash=? WHERE seq=3",
                 (at, body, _hash(prev, at, "telegram", "2", body)))
    assert s.verify_chain() == (True, "ok")
    ok, why = s.verify_chain(anchor)
    assert not ok and "anchor mismatch" in why


def test_processed_updates_are_idempotent():
    s = SqliteSalesStore()
    assert not s.seen("telegram", 1)
    s.mark_processed("telegram", 1)
    s.mark_processed("telegram", 1)
    assert s.seen("telegram", 1)
