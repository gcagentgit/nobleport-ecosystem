import json
from datetime import date
from pathlib import Path

import pytest

from core.sales import bd as B
from core.sales.approvals import ApprovalQueue
from core.sales.models import ActionStatus, ActionType, Gate

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "bd_2026-12-15_redacted.json"


def reg(**changes):
    data = json.loads(FIXTURE.read_text())
    for k, v in changes.items():
        data[k] = v
    return B.BDRegister.model_validate(data)


async def report(r=None, queue=None):
    return await B.run_bd(r or reg(), queue=queue)


def kinds(rep, kind):
    return [f for f in rep.flags if f["kind"] == kind]


# --- cadence and ladder ------------------------------------------------------------
def test_next_bd_day_is_tuesday_or_thursday():
    assert B.next_bd_day(date(2026, 12, 15)) == date(2026, 12, 17)   # Tue -> Thu
    assert B.next_bd_day(date(2026, 12, 16)) == date(2026, 12, 17)   # Wed -> Thu
    assert B.next_bd_day(date(2026, 12, 17)) == date(2026, 12, 22)   # Thu -> Tue
    assert B.next_bd_day(date(2026, 12, 18)) == date(2026, 12, 22)   # Fri -> Tue


def test_a_meeting_does_not_imply_info_was_requested_or_sent():
    S = B.Stage
    assert B.reached(S.MEETING_SET) == {S.IDENTIFIED, S.ATTEMPTED, S.CONVERSATION, S.MEETING_SET}
    assert B.reached(S.INFO_SENT) == {S.IDENTIFIED, S.ATTEMPTED, S.CONVERSATION, S.INFO_REQUESTED, S.INFO_SENT}
    assert B.reached(S.CLOSED) == {S.IDENTIFIED, S.ATTEMPTED, S.CONVERSATION}
    assert B.reached(S.HELD) == {S.IDENTIFIED}


# --- the Dec 15 register (redacted) ----------------------------------------------------
async def test_lane_funnel_counts():
    rep = await report()
    f = rep.funnel
    pa = f["public_adjuster"]
    assert (pa["total"], pa["attempted"], pa["conversation"], pa["info_requested"], pa["info_sent"],
            pa["held"], pa["closed"]) == (5, 4, 3, 3, 0, 1, 0)
    assert (f["kb_vendor"]["total"], f["kb_vendor"]["attempted"], f["kb_vendor"]["conversation"],
            f["kb_vendor"]["meeting_set"], f["kb_vendor"]["info_sent"], f["kb_vendor"]["closed"]) == (7, 7, 5, 4, 0, 1)
    assert (f["restoration"]["total"], f["restoration"]["attempted"], f["restoration"]["meeting_set"]) == (7, 1, 1)
    assert (f["supplier"]["total"], f["supplier"]["attempted"], f["supplier"]["conversation"]) == (1, 1, 0)


async def test_nothing_is_sent_and_requested_info_emails_are_parked():
    q = ApprovalQueue()
    rep = await report(queue=q)
    assert rep.sent == 0
    assert len(rep.parked) == 2 and all(p["gate"] == "PARK" for p in rep.parked)
    emails = [a for a in q.pending() if a.action_type is ActionType.SEND_OUTBOUND]
    assert len(emails) == 2
    for a in emails:
        assert a.gate is Gate.HUMAN_GATED and a.status is ActionStatus.PARKED
        assert a.channel.value == "email" and a.payload["attachments"] == ["partner one-pager"]
        assert a.payload["to"].endswith("@example.invalid")


async def test_info_request_without_an_email_becomes_a_follow_up_and_a_flag():
    rep = await report()
    missing = [f for f in kinds(rep, "contact") if "no email address" in f["detail"]]
    assert len(missing) == 1 and "counts this email as drafted" in missing[0]["detail"]
    assert any("Find an email address" in fu["action"] for fu in rep.follow_ups)


async def test_calendar_is_sorted_and_marks_this_week_and_unset_times():
    rep = await report()
    whens = [c["when"] for c in rep.calendar]
    assert whens == sorted(whens) and len(rep.calendar) == 5
    this_week = [c for c in rep.calendar if c["within_7_days"]]
    assert len(this_week) == 3 and all(c["when"].date() == date(2026, 12, 17) for c in this_week)
    assert [c["kind"] for c in rep.calendar if c["time_tbd"]] == ["call"]
    assert rep.calendar[-1]["when"].date() == date(2027, 1, 6)


async def test_follow_ups_are_due_on_the_next_bd_day():
    rep = await report()
    dated = [f for f in rep.follow_ups if f["due"]]
    assert dated and all(f["due"] == "2026-12-17" for f in dated)
    assert sum(1 for f in rep.follow_ups if f["action"] == "First contact") == 6
    assert [f for f in rep.follow_ups if f["due"] is None]          # the held fallback, no date


async def test_flags_on_the_register():
    rep = await report()
    assert len(kinds(rep, "location")) == 5                          # restoration firms with no town
    assert [f["subject"] for f in kinds(rep, "coverage")] == ["Supplier A"]
    assert any("dead" in f["detail"] for f in kinds(rep, "contact"))
    counts = [f["detail"] for f in kinds(rep, "count")]
    assert any("86 on the board but 83" in d for d in counts)
    assert any("placeholders" in f["detail"] for f in kinds(rep, "data"))
    assert [f["subject"] for f in kinds(rep, "crm")] == ["Homeowner A"]
    assert len(kinds(rep, "claim")) == 2


async def test_stated_counts_are_checked():
    rep = await report(reg(stated={"public_adjuster_targets": 6, "public_adjuster_called": 5}))
    details = " ".join(f["detail"] for f in kinds(rep, "count"))
    assert "says 5 called; records show 4" in details and "says 6 targets; records show 5" in details


async def test_do_not_pitch_list_catches_an_existing_customer():
    data = json.loads(FIXTURE.read_text())
    data["homeowners"][0]["property_address"] = data["pools"][0]["do_not_pitch"][0]["address"]
    rep = await report(B.BDRegister.model_validate(data))
    assert [f["subject"] for f in kinds(rep, "do_not_pitch")] == ["Homeowner A"]


async def test_homeowner_quote_is_followed_up_not_booked():
    rep = await report()
    row = rep.homeowner_rows[0]
    assert row["draft_prices"] == [7500] and row["crm_amount"] is None
    assert "follow up on the $7,500 quote" in row["recommended_next_step"]


async def test_crm_cleanup_is_parked_until_michael_approves():
    q = ApprovalQueue()
    rep = await report(queue=q)
    h = rep.hygiene[0]
    assert h["column_sum"] == 223 and h["cleanup"]["status"] == "parked"
    cleanup = [a for a in q.pending() if a.action_type is ActionType.DELETE_RECORD]
    assert len(cleanup) == 1 and cleanup[0].gate is Gate.HUMAN_GATED
    data = json.loads(FIXTURE.read_text())
    data["hygiene"][0]["cleanup_approved"] = True
    rep2 = await report(B.BDRegister.model_validate(data))
    assert rep2.hygiene[0]["cleanup"] is None


async def test_column_sum_mismatch_is_flagged():
    data = json.loads(FIXTURE.read_text())
    data["hygiene"][0]["opportunities_total"] = 225
    rep = await report(B.BDRegister.model_validate(data))
    assert any("columns add to 223, total says 225" in f["detail"] for f in kinds(rep, "count"))


# --- policy ------------------------------------------------------------------------------
async def test_referral_fee_language_is_refused():
    data = json.loads(FIXTURE.read_text())
    data["partners"][0]["draft_body"] = "We pay a referral fee for every customer you send."
    with pytest.raises(PermissionError, match="referral fee"):
        await report(B.BDRegister.model_validate(data))


async def test_prohibited_claim_in_a_partner_draft_is_blocked_by_the_gate():
    data = json.loads(FIXTURE.read_text())
    data["partners"][0]["draft_body"] = "Partner with us for guaranteed returns on every claim."
    with pytest.raises(PermissionError, match="governance gate blocked"):
        await report(B.BDRegister.model_validate(data))


async def test_register_allowing_referral_fees_is_flagged():
    rep = await report(reg(policy={"referral_fees": True}))
    assert kinds(rep, "policy")


# --- output and fixture hygiene ----------------------------------------------------------------
async def test_markdown_states_that_nothing_was_sent():
    md = B.render_markdown(await report())
    assert "0 sent" in md and "Drafted, waiting for approval (nothing sent)" in md
    assert "time to be set" in md and "Decisions for Michael" in md
    assert "| Lane | total | contacted | spoke |" in md


def test_public_fixture_carries_no_real_contact_details():
    data = json.loads(FIXTURE.read_text())
    for p in data["partners"]:
        for c in p["contacts"]:
            assert c["name"].startswith("Contact ")
            assert c.get("email") is None or c["email"].endswith("@example.invalid")
            assert c.get("phone") is None or c["phone"] == "000-000-0000"
    assert data["homeowners"][0]["prospect"] == "Homeowner A"
    assert data["rep_name"] == "BD rep"
