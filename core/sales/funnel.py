"""Working-funnel register — load a dated set of prospects into the Sales Rep
Agent System, run the loop over them read-only, and render the follow-up
plan management asked for (priority, 30/60/90 buckets, price caveats).

A register is *evidence*, not truth: every entry carries an evidence tier
(LIVE / STAGED / SIMULATED / TARGET / REPORTED) and its sources. Draft
prices never become ``deal_amount`` — that is a signed, material change.
Outbound follow-ups the agents propose are PARKED for a human; nothing is
sent and the CRM used is the in-memory sandbox unless a caller wires one.

    python -m core.sales.funnel register.json            # markdown report
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from statistics import mean
from typing import Any, Optional

from pydantic import BaseModel, Field

from .crm import InMemoryCrm
from .models import (ActionType, Contact, Gate, Opportunity, PipelineStage, ProjectType,
                     Qualification, SalesRep, Timeline, LeadSource)
from .orchestrator import LoopResult, SalesOrchestrator


class EvidenceTier(str, Enum):
    LIVE = "LIVE"
    STAGED = "STAGED"
    SIMULATED = "SIMULATED"
    TARGET = "TARGET"
    REPORTED = "REPORTED"


class FunnelEntry(BaseModel):
    label: str
    prospect: str = Field(description="name(s) or a redacted label")
    contact: Contact = Field(default_factory=Contact)
    property_address: Optional[str] = None
    project_type: ProjectType = ProjectType.OTHER
    description: str = ""
    channel: str = "manual"
    source: LeadSource = LeadSource.OTHER
    stage: PipelineStage = PipelineStage.LEAD_ENTERED
    last_activity: datetime
    activity_summary: str = ""
    draft_prices: list[int] = Field(default_factory=list,
                                    description="working/draft totals; never contract values")
    crm_amount: Optional[int] = None
    evidence_tier: EvidenceTier = EvidenceTier.REPORTED
    sources: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    identity_confirmed: bool = True
    assigned_rep: Optional[str] = None
    hubspot_contact_id: Optional[str] = None
    hubspot_deal_id: Optional[str] = None

    @property
    def contact_known(self) -> bool:
        return bool(self.contact.email or self.contact.phone)


class FunnelRegister(BaseModel):
    title: str
    window_start: datetime
    window_end: datetime
    as_of: datetime
    default_rep: str = "rep_owner"
    entries: list[FunnelEntry]
    capacity_commitments: list[str] = Field(default_factory=list,
                                            description="jobs already in production")
    notes: list[str] = Field(default_factory=list)

    @classmethod
    def load(cls, path: str | Path) -> "FunnelRegister":
        return cls.model_validate(json.loads(Path(path).read_text()))


# --- Register -> Opportunity -------------------------------------------------------
def to_opportunity(entry: FunnelEntry, default_rep: str) -> Opportunity:
    opp = Opportunity(
        opportunity_id=f"opp_{entry.label.lower()}",
        contact_id=entry.hubspot_contact_id, deal_id=entry.hubspot_deal_id,
        property_address=entry.property_address, source=entry.source, channel=entry.channel,
        project_type=entry.project_type, description=entry.description,
        contact=entry.contact, assigned_rep=entry.assigned_rep or default_rep,
        timeline=Timeline.FLEXIBLE, referred_by=None,
        created_at=entry.last_activity, stage_entered_at=entry.last_activity,
        tags=[f"evidence:{entry.evidence_tier.value}", f"funnel:{entry.label}"],
    )
    # draft prices are *not* the deal amount; keep them as tags for the brief
    for p in entry.draft_prices:
        opp.tags.append(f"draft_price:{p}")
    if entry.crm_amount is not None:
        opp.deal_amount = entry.crm_amount
    opp.touch("inbound", entry.channel, None, entry.activity_summary or "documented activity",
              at=entry.last_activity)
    opp.set_stage(entry.stage, now=entry.last_activity)
    opp.qualification = (Qualification.QUALIFYING if not entry.identity_confirmed
                         else Qualification.QUALIFIED if entry.stage in
                         (PipelineStage.APPOINTMENT, PipelineStage.SCOPE_ESTIMATE,
                          PipelineStage.FOLLOW_UP, PipelineStage.CONTRACT_DEPOSIT)
                         else Qualification.QUALIFYING)
    opp.confidence = {EvidenceTier.LIVE: 0.9, EvidenceTier.STAGED: 0.7, EvidenceTier.SIMULATED: 0.6,
                      EvidenceTier.TARGET: 0.4, EvidenceTier.REPORTED: 0.3}[entry.evidence_tier]
    if not entry.identity_confirmed:
        opp.confidence = min(opp.confidence, 0.3)
    return opp


# --- Priority -------------------------------------------------------------------------
def priority_band(entry: FunnelEntry) -> str:
    if not entry.identity_confirmed:
        return "identify_and_qualify"
    if entry.draft_prices or entry.crm_amount:
        return "follow_up_now"
    return "qualify"


_BAND_RANK = {"follow_up_now": 0, "qualify": 1, "identify_and_qualify": 2}


def rank(entries: list[FunnelEntry]) -> list[FunnelEntry]:
    return sorted(entries, key=lambda e: (_BAND_RANK[priority_band(e)],
                                          0 if e.contact_known else 1,
                                          -e.last_activity.timestamp(), e.label))


# --- 30 / 60 / 90 -----------------------------------------------------------------------
def bucket_30_60_90(register: FunnelRegister) -> dict[str, list[str]]:
    end = register.window_end
    out = {"0-30": [], "31-60": [], "61-90": [], "outside_window": []}
    for e in register.entries:
        age = (end - e.last_activity).days
        if age < 0 or e.last_activity < register.window_start:
            out["outside_window"].append(e.label)
        elif age <= 30:
            out["0-30"].append(e.label)
        elif age <= 60:
            out["31-60"].append(e.label)
        else:
            out["61-90"].append(e.label)
    return out


# --- Price caveat ------------------------------------------------------------------------
def price_summary(register: FunnelRegister) -> dict[str, Any]:
    priced = [e for e in register.entries if e.draft_prices]
    if len(priced) < 2:
        return {"entries_with_drafts": len(priced), "midpoint_range": None,
                "caveat": "fewer than two draft prices; no midpoint computed"}
    # every combination of one draft per priced entry -> min/max midpoint
    import itertools
    combos = list(itertools.product(*(e.draft_prices for e in priced)))
    mids = [mean(c) for c in combos]
    return {
        "entries_with_drafts": len(priced),
        "labels": [e.label for e in priced],
        "midpoint_range": [round(min(mids)), round(max(mids))],
        "caveat": ("midpoint of unverified draft estimates across the priced entries only; "
                   "not an average job price and not a quote"),
    }


# --- Run -------------------------------------------------------------------------------------
class FunnelRow(BaseModel):
    priority: int
    band: str
    label: str
    prospect: str
    stage: str
    evidence_tier: str
    contact_known: bool
    identity_confirmed: bool
    draft_prices: list[int]
    crm_amount: Optional[int]
    risk: int
    risk_reasons: list[str]
    parked_actions: list[str]
    data_flags: list[str]
    open_questions: list[str]
    recommended_next_step: str


class FunnelReport(BaseModel):
    title: str
    as_of: datetime
    window: list[datetime]
    truth_label: str = "STAGED"
    rows: list[FunnelRow]
    buckets: dict[str, list[str]]
    price: dict[str, Any]
    capacity_commitments: list[str]
    executed_outbound: int = 0                 # must stay 0 — nothing is sent
    parked_total: int
    notes: list[str]


def _seed_sandbox(orch: SalesOrchestrator, opp: Opportunity) -> None:
    """A register may reference real CRM ids. When the run is against the
    in-memory sandbox, mirror those records so the agents' non-material writes
    (next action, notes, tasks) land somewhere instead of failing."""
    crm = orch.crm
    if not isinstance(crm, InMemoryCrm):
        return
    if opp.contact_id and opp.contact_id not in crm.contacts:
        crm.contacts[opp.contact_id] = {"id": opp.contact_id, "email": opp.contact.email,
                                        "phone": opp.contact.phone, "_mirrored": True}
    if opp.deal_id and opp.deal_id not in crm.deals:
        from .crm import deal_properties
        crm.deals[opp.deal_id] = {"id": opp.deal_id, "contact_id": opp.contact_id, "_mirrored": True,
                                  **deal_properties(opp, stage_map=crm.stage_map)}


def _next_step(entry: FunnelEntry, risk_reasons: list[str]) -> str:
    if not entry.identity_confirmed:
        return "Identify the customer and property; confirm whether scopes are separate; then timing and pricing."
    if not entry.contact_known:
        if len(entry.draft_prices) > 1:
            then = "reconcile the draft prices and confirm whether a proposal was received."
        elif entry.draft_prices:
            then = f"follow up on the ${entry.draft_prices[0]:,} quote: timing, budget, and whether a smaller or phased scope helps."
        else:
            then = "obtain scope, budget and desired start."
        return "Record contact details before any outreach; then " + then
    if entry.draft_prices and entry.crm_amount is None:
        return ("Confirm whether the estimate went out and is still wanted; get desired start, "
                "duration and crew needs; a human enters the amount in HubSpot.")
    if entry.stage in (PipelineStage.APPOINTMENT, PipelineStage.SCOPE_ESTIMATE):
        return "Obtain scope, budget and desired start before reserving crew time."
    return "Set a next action with a due date."


async def run_funnel(register: FunnelRegister, orch: Optional[SalesOrchestrator] = None,
                     *, reps: Optional[list[SalesRep]] = None) -> FunnelReport:
    orch = orch or SalesOrchestrator(
        InMemoryCrm(), reps or [SalesRep(rep_id=register.default_rep, name="Owner")],
        clock=lambda: register.as_of)
    results: dict[str, LoopResult] = {}
    for e in register.entries:
        opp = to_opportunity(e, register.default_rep)
        _seed_sandbox(orch, opp)
        orch.opportunities[opp.opportunity_id] = opp
        orch.deduper.index(opp)
        results[e.label] = await orch.run(opp)

    rows: list[FunnelRow] = []
    executed_outbound = 0
    parked_total = 0
    for i, e in enumerate(rank(register.entries), start=1):
        r = results[e.label]
        analyst = next((f for f in r.findings if f.agent == "pipeline_analyst"), None)
        compliance = next((f for f in r.findings if f.agent == "compliance_data_agent"), None)
        parked = [a.action_type.value + (f":{a.channel.value}" if a.channel else "") for a in r.parked]
        parked_total += len(r.parked)
        executed_outbound += sum(1 for a in r.executed if a.action_type is ActionType.SEND_OUTBOUND)
        flags = []
        if compliance:
            flags += [f"missing:{m}" for m in compliance.details.get("missing", [])]
            flags += [f"consent_blocked:{c}" for c in compliance.blocking]
            if compliance.details.get("sensitive"):
                flags.append("sensitive_data_in_notes")
        flags += [f"failed:{a.action_type.value}" for a in r.vetoed
                  if a.status.value == "failed"]
        if len(e.draft_prices) > 1:
            flags.append("conflicting_draft_prices")
        if e.draft_prices and e.crm_amount is None:
            flags.append("crm_amount_blank")
        rows.append(FunnelRow(
            priority=i, band=priority_band(e), label=e.label, prospect=e.prospect,
            stage=e.stage.value, evidence_tier=e.evidence_tier.value,
            contact_known=e.contact_known, identity_confirmed=e.identity_confirmed,
            draft_prices=e.draft_prices, crm_amount=e.crm_amount,
            risk=analyst.details.get("risk", 0) if analyst else 0,
            risk_reasons=analyst.details.get("reasons", []) if analyst else [],
            parked_actions=parked, data_flags=flags, open_questions=e.open_questions,
            recommended_next_step=_next_step(e, analyst.details.get("reasons", []) if analyst else []),
        ))
    return FunnelReport(
        title=register.title, as_of=register.as_of,
        window=[register.window_start, register.window_end], rows=rows,
        buckets=bucket_30_60_90(register), price=price_summary(register),
        capacity_commitments=register.capacity_commitments,
        executed_outbound=executed_outbound, parked_total=parked_total, notes=register.notes,
    )


# --- Render ------------------------------------------------------------------------------------
def render_markdown(rep: FunnelReport) -> str:
    L = [f"# {rep.title}", "",
         f"As of {rep.as_of.date()} · window {rep.window[0].date()} to {rep.window[1].date()} · "
         f"truth label {rep.truth_label}", "",
         f"{len(rep.rows)} working entries → {rep.price['entries_with_drafts']} with draft prices → "
         f"0 confirmed awards. Outbound sent by agents: {rep.executed_outbound}. "
         f"Actions parked for human approval: {rep.parked_total}.", "",
         "| # | Band | Prospect | Stage | Evidence | Drafts | CRM amt | Risk | Flags | Next step |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rep.rows:
        L.append(f"| {r.priority} | {r.band.replace('_', ' ')} | {r.prospect} | {r.stage} | {r.evidence_tier} | "
                 f"{', '.join(f'${p:,}' for p in r.draft_prices) or '—'} | "
                 f"{f'${r.crm_amount:,}' if r.crm_amount is not None else 'blank'} | {r.risk} | "
                 f"{', '.join(r.data_flags) or '—'} | {r.recommended_next_step} |")
    L += ["", "## 30 / 60 / 90 by last documented activity", ""]
    for k in ("0-30", "31-60", "61-90"):
        L.append(f"- **{k} days:** {', '.join(rep.buckets[k]) or 'none confirmed as a separate new lead'}")
    if rep.buckets["outside_window"]:
        L.append(f"- outside window: {', '.join(rep.buckets['outside_window'])}")
    L += ["", "## Price", ""]
    if rep.price.get("midpoint_range"):
        lo, hi = rep.price["midpoint_range"]
        L.append(f"Draft midpoint across {', '.join(rep.price['labels'])}: ${lo:,}–${hi:,}. {rep.price['caveat']}.")
    else:
        L.append(rep.price["caveat"])
    L += ["", "## Capacity", "",
          "Price alone does not establish fit. Each entry still needs desired start, duration, trades and crew. "
          "Committed work: " + (", ".join(rep.capacity_commitments) or "none listed") + ".", ""]
    if any(r.parked_actions for r in rep.rows):
        L += ["## Parked for approval (nothing sent)", ""]
        for r in rep.rows:
            if r.parked_actions:
                L.append(f"- {r.prospect}: {', '.join(r.parked_actions)}")
        L.append("")
    if rep.notes:
        L += ["## Notes", ""] + [f"- {n}" for n in rep.notes] + [""]
    return "\n".join(L)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m core.sales.funnel register.json", file=sys.stderr)
        return 2
    report = asyncio.run(run_funnel(FunnelRegister.load(argv[1])))
    print(render_markdown(report))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv))
