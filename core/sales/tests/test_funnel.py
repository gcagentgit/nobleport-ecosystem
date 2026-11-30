from pathlib import Path

from core.sales import funnel as F
from core.sales.models import ActionType, PipelineStage

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "funnel_2026Q4_redacted.json"


def test_register_loads_and_buckets():
    reg = F.FunnelRegister.load(FIXTURE)
    assert len(reg.entries) == 5
    b = F.bucket_30_60_90(reg)
    assert sorted(b["0-30"]) == ["P1", "P2", "P3", "P4", "P5"]
    assert b["31-60"] == [] and b["61-90"] == []


def test_priority_bands_and_order():
    reg = F.FunnelRegister.load(FIXTURE)
    ranked = [e.label for e in F.rank(reg.entries)]
    assert ranked == ["P1", "P2", "P3", "P4", "P5"]
    bands = {e.label: F.priority_band(e) for e in reg.entries}
    assert bands["P1"] == bands["P2"] == "follow_up_now"
    assert bands["P3"] == "qualify"
    assert bands["P4"] == bands["P5"] == "identify_and_qualify"


def test_price_midpoint_matches_report_and_is_caveated():
    reg = F.FunnelRegister.load(FIXTURE)
    p = F.price_summary(reg)
    assert p["midpoint_range"] == [160675, 163700]
    assert "not a quote" in p["caveat"]


def test_draft_prices_never_become_deal_amount():
    reg = F.FunnelRegister.load(FIXTURE)
    for e in reg.entries:
        opp = F.to_opportunity(e, reg.default_rep)
        assert opp.deal_amount is None
        assert all(f"draft_price:{p}" in opp.tags for p in e.draft_prices)
        assert opp.pipeline_stage is e.stage


async def test_run_is_read_only_and_parks_every_outbound():
    reg = F.FunnelRegister.load(FIXTURE)
    rep = await F.run_funnel(reg)
    assert rep.executed_outbound == 0
    assert rep.parked_total >= 1
    rows = {r.label: r for r in rep.rows}
    # P1 has consented email -> an outreach send is parked, not sent
    assert any(a.startswith("send_outbound") for a in rows["P1"].parked_actions)
    # P2 conflicting drafts and blank CRM amount are flagged
    assert "conflicting_draft_prices" in rows["P2"].data_flags
    assert "crm_amount_blank" in rows["P2"].data_flags
    # P2 has no contact details -> no send proposed, compliance blocks channels
    assert not any(a.startswith("send_outbound") for a in rows["P2"].parked_actions)
    # Unidentified entries are ranked last with an identification step
    assert rows["P5"].priority == 5 and "Identify the customer" in rows["P5"].recommended_next_step
    # pricing stays gated for the scope_estimate entries
    assert "final_pricing" in rows["P2"].parked_actions


async def test_render_markdown_mentions_caveats():
    rep = await F.run_funnel(F.FunnelRegister.load(FIXTURE))
    md = F.render_markdown(rep)
    assert "$160,675–$163,700" in md
    assert "Outbound sent by agents: 0" in md
    assert "Parked for approval (nothing sent)" in md
    assert "Price alone does not establish fit" in md


async def test_entry_with_real_crm_ids_is_mirrored_into_the_sandbox():
    reg = F.FunnelRegister.load(FIXTURE)
    reg.entries[0].hubspot_contact_id = "600000000001"
    reg.entries[0].hubspot_deal_id = "372000000001"
    from core.sales.crm import InMemoryCrm
    from core.sales.models import SalesRep
    from core.sales.orchestrator import SalesOrchestrator
    orch = SalesOrchestrator(InMemoryCrm(), [SalesRep(rep_id=reg.default_rep, name="Owner")],
                             clock=lambda: reg.as_of)
    rep = await F.run_funnel(reg, orch)
    row = next(r for r in rep.rows if r.label == "P1")
    # no write failed against the sandbox, and the agents' next action landed
    assert not any(f.startswith("failed:") for f in row.data_flags)
    assert orch.opportunities["opp_p1"].next_action
    assert orch.crm.deals["372000000001"]["np_next_action"]
    # the flag column is a snapshot of the register as received, so it still reports the gap
    assert "missing:next_action" in row.data_flags
