import json
import threading
import urllib.error
import urllib.request
from datetime import timedelta

import pytest

from core.sales import telegram as T
from core.sales.approvals import ApprovalError
from core.sales.crm import InMemoryCrm
from core.sales.models import ActionStatus, ActionType, LeadSource, PipelineStage, SalesRep
from core.sales.orchestrator import SalesOrchestrator
from core.sales.store import SqliteSalesStore

ADMIN_CHAT, ADMIN_USER, CUSTOMER = 1000, 2000, 555


class FakeSender:
    def __init__(self):
        self.sent: list[tuple[int, str]] = []

    async def send(self, chat_id, text):
        self.sent.append((chat_id, text))
        return {"ok": True}

    def to(self, chat_id):
        return [t for c, t in self.sent if c == chat_id]


def make(tmp_path=None, *, auto_ack=False, admin=True, db=":memory:", sender=None):
    reps = [SalesRep(rep_id="rep_michael", name="Michael", territories=["newburyport"], hubspot_owner_id="80881927")]
    orch = SalesOrchestrator(InMemoryCrm(), reps)
    store = SqliteSalesStore(db)
    sender = sender or FakeSender()
    cfg = T.BridgeConfig(webhook_secret="s3cret", auto_ack=auto_ack,
                         admin_chat_id=ADMIN_CHAT if admin else None,
                         admin_user_id=ADMIN_USER if admin else None)
    return T.TelegramBridge(orch, store, sender, cfg), sender


_uid = iter(range(1, 10_000))


def msg(text, chat=CUSTOMER, user=CUSTOMER, chat_type="private", uid=None, **frm):
    return {"update_id": uid if uid is not None else next(_uid),
            "message": {"message_id": 7, "date": 1796083200, "text": text,
                        "chat": {"id": chat, "type": chat_type},
                        "from": {"id": user, "first_name": "Jane", "last_name": "Doe", "username": "janed", **frm}}}


# --- parsing --------------------------------------------------------------------------
def test_classify_and_extraction():
    assert T.classify("Need an estimate for a roof leak").intents == ("estimate", "roof")
    assert T.classify("Can I pay the deposit by Zelle?").gated == ("payment",)
    assert T.classify("I'm sending a 93A demand").gated == ("contract",)
    assert T.classify("hello").intents == ("general",)
    assert T.extract_contact("jane@x.com or (978) 555-0123") == {"email": "jane@x.com", "phone": "(978) 555-0123"}
    assert T.guess_project_type("kitchen remodel") == "renovation"
    assert T.guess_project_type("new deck please") == "deck"
    assert T.guess_town("house in North Andover") == "North Andover, MA"
    assert T.guess_town("lynnfield job") == "Lynnfield, MA"
    assert T.guess_budget("budget $40k to $60k") == (40000, 60000)
    assert T.guess_budget("about $25,000") == (None, 25000)


# --- fail closed ------------------------------------------------------------------------
def test_bridge_refuses_to_start_without_secret():
    orch = SalesOrchestrator(InMemoryCrm(), [SalesRep(rep_id="r", name="R")])
    with pytest.raises(ValueError):
        T.TelegramBridge(orch, SqliteSalesStore(), FakeSender(), T.BridgeConfig(webhook_secret=""))
    with pytest.raises(SystemExit):
        T.build_from_env({})


def test_template_with_prohibited_claim_refuses_start():
    orch = SalesOrchestrator(InMemoryCrm(), [SalesRep(rep_id="r", name="R")])
    bad = {**T.TEMPLATES, "ack": "Logged. Guaranteed returns on every remodel!"}
    with pytest.raises(T.TemplateRefused):
        T.TelegramBridge(orch, SqliteSalesStore(), FakeSender(), T.BridgeConfig(webhook_secret="s"), templates=bad)


def test_shipped_templates_pass_the_screen_and_carry_disclaimers():
    b, _ = make()
    assert "human-gated" in T.TEMPLATES["start"] and "/stop" in T.TEMPLATES["start"]
    assert "not a quote" in T.TEMPLATES["ack"] or "Nothing in this chat is a quote" in T.TEMPLATES["ack"]


def test_webhook_secret_compare():
    b, _ = make()
    assert b.authorized("s3cret") and not b.authorized("wrong") and not b.authorized(None)


# --- lead flow ----------------------------------------------------------------------------
async def test_new_telegram_message_becomes_a_lead_and_nothing_is_sent_to_the_customer():
    b, s = make()
    out = await b.handle_update(msg("Need an estimate for an addition in Newburyport, about $150k. jane@x.com 978-555-0123"))
    opp = b.orch.opportunities[out["opportunity_id"]]
    assert out["new_lead"] is True
    assert opp.channel == "telegram" and opp.source is LeadSource.PHONE
    assert opp.contact.telegram_chat_id == CUSTOMER and opp.contact.telegram_username == "janed"
    assert opp.contact.email == "jane@x.com" and opp.contact.phone == "9785550123"
    assert opp.project_type.value == "addition" and opp.property_address == "Newburyport, MA"
    assert opp.pipeline_stage is PipelineStage.ASSIGNED and opp.assigned_rep == "rep_michael"
    assert opp.contact_id and opp.deal_id and opp.score > 0
    # first reply is drafted for the Telegram chat and parked, not sent
    parked = [b.orch.approvals.get(i) for i in out["parked"]]
    send = next(a for a in parked if a.action_type is ActionType.SEND_OUTBOUND)
    assert send.channel.value == "telegram" and send.status is ActionStatus.PARKED
    assert s.to(CUSTOMER) == []
    # Michael is alerted with an /approve command
    assert any(f"/approve {send.action_id}" in t for t in s.to(ADMIN_CHAT))


async def test_auto_ack_sends_only_the_fixed_template():
    b, s = make(auto_ack=True)
    out = await b.handle_update(msg("Roof leak in Salem, can someone look?"))
    assert s.to(CUSTOMER) == [T.TEMPLATES["ack"]]
    opp = b.orch.opportunities[out["opportunity_id"]]
    assert any("fixed template: ack" in t.summary for t in opp.touches)


async def test_safety_notice_goes_out_immediately_even_without_auto_ack():
    b, s = make(auto_ack=False)
    out = await b.handle_update(msg("Ceiling collapse, water everywhere"))
    assert out["safety_notice_sent"] is True
    assert s.to(CUSTOMER) == [T.TEMPLATES["safety"]]
    assert "human_review_required" in b.orch.opportunities[out["opportunity_id"]].tags


async def test_payment_message_is_flagged_and_gets_the_hold_text_when_acking():
    b, s = make(auto_ack=True)
    out = await b.handle_update(msg("Can I wire the deposit today?"))
    opp = b.orch.opportunities[out["opportunity_id"]]
    assert {"human_review_required", "gated:payment"} <= set(opp.tags)
    assert s.to(CUSTOMER) == [T.TEMPLATES["gated"]]
    assert any("HUMAN REVIEW REQUIRED" in n["body"] for n in b.orch.crm.notes)
    assert any("HUMAN REVIEW" in t for t in s.to(ADMIN_CHAT))


async def test_repeat_message_from_same_chat_updates_the_same_opportunity():
    b, _ = make()
    first = await b.handle_update(msg("Deck in Newburyport"))
    second = await b.handle_update(msg("Also want a quote for the stairs"))
    assert second["new_lead"] is False and second["opportunity_id"] == first["opportunity_id"]
    assert len(b.orch.opportunities) == 1
    opp = b.orch.opportunities[first["opportunity_id"]]
    assert [t.direction for t in opp.touches][-1] == "inbound"
    assert any("[Telegram] Also want a quote" in n["body"] for n in b.orch.crm.notes)


async def test_redelivered_update_is_processed_once():
    b, _ = make()
    u = msg("Siding job in Beverly", uid=4242)
    await b.handle_update(u)
    assert await b.handle_update(u) == {"duplicate": 4242}
    assert len(b.orch.opportunities) == 1


async def test_group_chats_and_unknown_commands_never_create_leads():
    b, _ = make()
    assert (await b.handle_update(msg("roof", chat=-99, chat_type="group")))["ignored"]
    assert (await b.handle_update(msg("/approve act_x")))["ignored"] == "unknown command"
    assert b.orch.opportunities == {}


async def test_start_sends_welcome_without_creating_a_lead():
    b, s = make()
    assert (await b.handle_update(msg("/start")))["handled"] == "start"
    assert s.to(CUSTOMER) == [T.TEMPLATES["start"]] and b.orch.opportunities == {}


async def test_stop_opts_out_and_cancels_parked_sends():
    b, s = make()
    out = await b.handle_update(msg("Kitchen remodel in Ipswich"))
    parked = out["parked"]
    await b.handle_update(msg("/stop"))
    opp = b.orch.opportunities[out["opportunity_id"]]
    assert opp.contact.do_not_contact
    for a in parked:
        if b.orch.approvals.get(a).action_type is ActionType.SEND_OUTBOUND:
            assert b.orch.approvals.get(a).status is ActionStatus.REJECTED
    assert s.to(CUSTOMER)[-1] == T.TEMPLATES["stop"]
    later = await b.handle_update(msg("one more question"))
    assert "send_outbound" not in later["parked_types"]


# --- the human gate -------------------------------------------------------------------------
async def test_admin_approves_from_telegram_and_the_reply_goes_to_the_customer_chat():
    b, s = make()
    out = await b.handle_update(msg("Roof replacement in Newburyport, jane@x.com"))
    send_id = next(i for i in out["parked"] if b.orch.approvals.get(i).action_type is ActionType.SEND_OUTBOUND)
    r = await b.handle_update(msg(f"/approve {send_id}", chat=ADMIN_CHAT, user=ADMIN_USER, username="michael"))
    assert r["reply"].startswith("Approved and executed")
    a = b.orch.approvals.get(send_id)
    assert a.status is ActionStatus.EXECUTED and a.approved_by == "telegram:michael"
    assert a.human_signature.startswith(f"tg:{ADMIN_USER}:")
    assert len(s.to(CUSTOMER)) == 1 and "Jane" in s.to(CUSTOMER)[0]
    opp = b.orch.opportunities[out["opportunity_id"]]
    assert opp.pipeline_stage is PipelineStage.RESPONDED
    assert b.orch.crm.outbound[0]["channel"] == "telegram"
    assert a.payload["gateway_result"]["decision"] == "PERMIT"


async def test_only_the_configured_admin_user_in_the_admin_chat_can_approve():
    b, s = make()
    out = await b.handle_update(msg("Deck in Salem"))
    send_id = out["parked"][0]
    # right chat, wrong user -> treated as an ordinary (group-less) message, no approval
    await b.handle_update(msg(f"/approve {send_id}", chat=ADMIN_CHAT, user=31337))
    assert b.orch.approvals.get(send_id).status is ActionStatus.PARKED
    # no admin configured -> nobody can approve over Telegram
    b2, _ = make(admin=False)
    out2 = await b2.handle_update(msg("Deck in Salem"))
    await b2.handle_update(msg(f"/approve {out2['parked'][0]}", chat=ADMIN_CHAT, user=ADMIN_USER))
    assert b2.orch.approvals.get(out2["parked"][0]).status is ActionStatus.PARKED


async def test_ai_actors_cannot_approve():
    b, _ = make()
    out = await b.handle_update(msg("Deck in Salem"))
    for bot in ("Stephanie.ai", "outreach_agent", "telegram_bridge", "Cyborg", "NobleHarvey", ""):
        with pytest.raises(ApprovalError):
            await b.orch.approve(out["parked"][0], signature="sig", approver=bot)
    assert b.orch.approvals.get(out["parked"][0]).status is ActionStatus.PARKED


async def test_silence_is_never_approval():
    b, s = make()
    out = await b.handle_update(msg("Roof in Salem"))
    clock_now = b.orch.clock()
    b.orch.clock = lambda: clock_now + timedelta(days=30)
    await b.orch.sweep()
    assert all(b.orch.approvals.get(i).status is ActionStatus.PARKED for i in out["parked"])
    assert s.to(CUSTOMER) == []


async def test_prohibited_claim_in_an_approved_body_is_blocked_by_the_gate():
    b, s = make()
    out = await b.handle_update(msg("Addition in Newburyport"))
    send = b.orch.approvals.get(next(i for i in out["parked"]
                                     if b.orch.approvals.get(i).action_type is ActionType.SEND_OUTBOUND))
    send.payload["body"] = "Book now for guaranteed returns on your home!"
    r = await b.handle_update(msg(f"/approve {send.action_id}", chat=ADMIN_CHAT, user=ADMIN_USER))
    assert r["reply"].startswith("Not executed")
    assert s.to(CUSTOMER) == [] and send.status is ActionStatus.FAILED


# --- persistence --------------------------------------------------------------------------------
async def test_restart_restores_leads_and_the_approval_queue(tmp_path):
    db = tmp_path / "sales.db"
    b1, _ = make(db=db)
    out = await b1.handle_update(msg("Deck in Newburyport", uid=900))
    b1.store.close()
    b2, s2 = make(db=db)
    assert out["opportunity_id"] in b2.orch.opportunities
    assert {a.action_id for a in b2.orch.pending()} >= set(out["parked"])
    assert await b2.handle_update(msg("Deck in Newburyport", uid=900)) == {"duplicate": 900}
    again = await b2.handle_update(msg("follow-up from the same chat"))
    assert again["opportunity_id"] == out["opportunity_id"] and again["new_lead"] is False
    ok, why = b2.store.verify_chain()
    assert ok, why


# --- HTTP ---------------------------------------------------------------------------------------
def _post(port, body, secret=None):
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/telegram/webhook", data=data, method="POST",
                                 headers={"content-type": "application/json",
                                          **({"x-telegram-bot-api-secret-token": secret} if secret else {})})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def test_http_webhook_end_to_end():
    b, s = make()
    server = T.serve(b, host="127.0.0.1", port=0)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=10) as r:
            h = json.loads(r.read())
        assert h["ok"] and h["version"] == "0.2.0" and h["auto_ack"] is False
        assert _post(port, msg("roof"), secret=None) == 401
        assert _post(port, msg("roof"), secret="wrong") == 401
        assert _post(port, b"{not json", secret="s3cret") == 400
        assert _post(port, msg("Roof leak in Salem", uid=7001), secret="s3cret") == 200
        assert len(b.orch.opportunities) == 1
        # a failure is not marked processed, so Telegram's retry is handled
        original = b._dispatch
        async def boom(update): raise RuntimeError("crm down")
        b._dispatch = boom
        other = dict(chat=777, user=777)
        assert _post(port, msg("Deck in Beverly", uid=7002, **other), secret="s3cret") == 500
        assert len(b.orch.opportunities) == 1 and not b.store.seen("telegram", 7002)
        b._dispatch = original
        assert _post(port, msg("Deck in Beverly", uid=7002, **other), secret="s3cret") == 200
        assert len(b.orch.opportunities) == 2 and b.store.seen("telegram", 7002)
        assert b.store.verify_chain() == (True, "ok")
    finally:
        server.shutdown()
