"""Business-development (BD) funnel — partner referral lanes plus the homeowner side.

A BD day register (one rep, one date) records partner outreach by lane:

    public_adjuster   adjusters who refer homeowners with approved claims
    kb_vendor         kitchen / bath showrooms and cabinet shops
    restoration       mitigation firms whose customers need a GC for the rebuild
    supplier          building-supply houses

Each partner moves through PARTNER_STAGES. ``run_bd`` turns the register into
the management view: funnel counts per lane, the meeting calendar, follow-ups
due on the next BD day, outreach drafts PARKED for a human (nothing is sent),
coverage and data-quality flags, the homeowner funnel (via core.sales.funnel),
prospect pools with a do-not-pitch list, CRM hygiene, and the decisions the
register says belong to Michael.

Company policy enforced here: no referral fees in either direction; emergency
mitigation is left to restoration firms. Outbound partner email goes through
the same human gate and governance gate as customer outreach.
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
from datetime import date, datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

from ..gateway.config import settings
from ..gateway.governance import GovernanceGate
from .approvals import ApprovalQueue
from .funnel import FunnelEntry, FunnelRegister, run_funnel
from .gating import classify, to_envelope
from .models import ActionType, OutboundChannel, SalesAction
from .scoring import PRIMARY_MARKET_TOWNS


class Lane(str, Enum):
    PUBLIC_ADJUSTER = "public_adjuster"
    KB_VENDOR = "kb_vendor"
    RESTORATION = "restoration"
    SUPPLIER = "supplier"


class Stage(str, Enum):
    IDENTIFIED = "identified"          # on the list, not yet contacted
    HELD = "held"                      # deliberately parked as a fallback
    ATTEMPTED = "attempted"            # voicemail / no answer / dead number
    CONVERSATION = "conversation"      # spoke with someone
    INFO_REQUESTED = "info_requested"  # asked for company info
    INFO_SENT = "info_sent"
    MEETING_SET = "meeting_set"
    MET = "met"
    REFERRING = "referring"            # has sent us a customer
    CLOSED = "closed"                  # declined / not a fit


PARTNER_STAGES = (Stage.IDENTIFIED, Stage.ATTEMPTED, Stage.CONVERSATION, Stage.INFO_REQUESTED,
                  Stage.INFO_SENT, Stage.MEETING_SET, Stage.MET, Stage.REFERRING)
# Main ladder; the info request is a side branch off "conversation" — a partner can
# book a meeting without ever asking for (or being sent) company info.
_MAIN = (Stage.IDENTIFIED, Stage.ATTEMPTED, Stage.CONVERSATION, Stage.MEETING_SET, Stage.MET, Stage.REFERRING)
_INFO = (Stage.INFO_REQUESTED, Stage.INFO_SENT)
CLAIM_WORDS = re.compile(r"\b(licensed|insured|bonded|voted|best|award|certified|guarantee\w*)\b", re.I)
OFF_LADDER = (Stage.HELD, Stage.CLOSED)
BD_WEEKDAYS = (1, 3)                   # Tuesday, Thursday
REFERRAL_FEE = re.compile(r"\b(referral fee|finder'?s fee|kickback|commission|per[- ]referral)\b", re.I)


class Contact(BaseModel):
    name: str = ""
    role: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    phone_status: str = "unverified"   # ok | dead | unverified


class Partner(BaseModel):
    partner_id: str
    org: str
    lane: Lane
    town: Optional[str] = None
    contacts: list[Contact] = Field(default_factory=list)
    stage: Stage = Stage.IDENTIFIED
    last_touch: Optional[date] = None
    touch_note: str = ""
    meeting_at: Optional[datetime] = None
    meeting_kind: Optional[str] = None          # meeting | drop-by | call
    meeting_time_tbd: bool = False              # date agreed, time not yet set
    requested_info: bool = False
    draft_ready: bool = False
    draft_body: Optional[str] = None
    attachments: list[str] = Field(default_factory=list)
    next_action: Optional[str] = None
    outside_coverage_reason: Optional[str] = None
    notes: str = ""

    def in_coverage(self) -> bool:
        return bool(self.town) and self.town.strip().lower() in PRIMARY_MARKET_TOWNS


class ProspectPool(BaseModel):
    name: str
    criteria: str
    towns: list[str]
    homes_total: int
    homes_on_clustered_streets: Optional[int] = None
    street_clusters: Optional[int] = None
    vetted: dict[str, dict[str, int]] = Field(default_factory=dict)   # town -> {vetted, good, redone, unverified}
    do_not_pitch: list[dict[str, str]] = Field(default_factory=list)  # {address, reason}


class PipelineHygiene(BaseModel):
    system: str
    opportunities_total: int
    by_column: dict[str, int]
    stated_counts: dict[str, int] = Field(default_factory=dict)      # counts quoted in prose
    column_totals_reported: list[str] = Field(default_factory=list)
    totals_are_real: bool = False
    estimated_real: dict[str, int] = Field(default_factory=dict)
    oldest_card: Optional[str] = None
    closed_as_fake: int = 0
    cleanup_plan: list[str] = Field(default_factory=list)
    cleanup_approved: bool = False


class Decision(BaseModel):
    decision_id: str
    question: str
    owner: str = "Michael"
    status: str = "pending"


class BDRegister(BaseModel):
    date: date
    rep_id: str
    rep_name: str
    cadence: str = "Tuesday/Thursday"
    policy: dict[str, Any] = Field(default_factory=lambda: {
        "referral_fees": False, "emergency_mitigation": "left to restoration firms"})
    stated: dict[str, int] = Field(default_factory=dict)  # e.g. {"public_adjuster_targets": 5, ...}
    partners: list[Partner] = Field(default_factory=list)
    homeowners: list[FunnelEntry] = Field(default_factory=list)
    pools: list[ProspectPool] = Field(default_factory=list)
    hygiene: list[PipelineHygiene] = Field(default_factory=list)
    decisions: list[Decision] = Field(default_factory=list)
    asks: list[str] = Field(default_factory=list)
    access_gaps: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    @classmethod
    def load(cls, path: str | Path) -> "BDRegister":
        return cls.model_validate(json.loads(Path(path).read_text()))


# --- helpers ----------------------------------------------------------------------
def next_bd_day(d: date) -> date:
    """The next Tuesday or Thursday strictly after d."""
    nxt = d + timedelta(days=1)
    while nxt.weekday() not in BD_WEEKDAYS:
        nxt += timedelta(days=1)
    return nxt


def reached(stage: Stage) -> set[Stage]:
    """Stages a partner at `stage` has certainly passed through (inclusive)."""
    if stage is Stage.HELD:
        return {Stage.IDENTIFIED}
    if stage is Stage.CLOSED:
        return {Stage.IDENTIFIED, Stage.ATTEMPTED, Stage.CONVERSATION}
    if stage in _INFO:
        return set(_MAIN[:3]) | set(_INFO[: _INFO.index(stage) + 1])
    return set(_MAIN[: _MAIN.index(stage) + 1])


def lane_funnel(partners: list[Partner]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for lane in Lane:
        ps = [p for p in partners if p.lane is lane]
        if not ps:
            continue
        row = {s.value: sum(1 for p in ps if s in reached(p.stage)) for s in PARTNER_STAGES}
        row["held"] = sum(1 for p in ps if p.stage is Stage.HELD)
        row["closed"] = sum(1 for p in ps if p.stage is Stage.CLOSED)
        row["total"] = len(ps)
        out[lane.value] = row
    return out


# --- outreach (human-gated) ------------------------------------------------------------
def partner_outreach(partner: Partner, rep_id: str, gate: GovernanceGate) -> Optional[SalesAction]:
    """Draft the info email for a partner who asked for it. Returns a PARKED-ready
    action, or None when there is no one to send to. Raises on a policy breach."""
    if not (partner.requested_info and partner.stage is Stage.INFO_REQUESTED):
        return None
    to = next((c.email for c in partner.contacts if c.email), None)
    body = partner.draft_body or f"Company information for {partner.org}, with the partner one-pager attached."
    if REFERRAL_FEE.search(body):
        raise PermissionError(f"{partner.partner_id}: draft mentions a referral fee; company policy is no referral fees")
    action = classify(SalesAction(
        action_type=ActionType.SEND_OUTBOUND, agent="bd_outreach", rep_id=rep_id,
        channel=OutboundChannel.EMAIL,
        rationale=f"partner info email to {partner.org} (requested)",
        payload={"partner_id": partner.partner_id, "to": to, "body": body,
                 "attachments": partner.attachments, "lane": partner.lane.value}))
    outcome = gate.evaluate(to_envelope(action))
    action.payload["gate"] = {"decision": outcome.decision, "level": outcome.level, "reason": outcome.reason}
    if outcome.decision == "BLOCK":
        raise PermissionError(f"{partner.partner_id}: governance gate blocked the draft ({outcome.reason})")
    return action


# --- report -----------------------------------------------------------------------------
class BDReport(BaseModel):
    date: date
    rep_name: str
    next_bd_day: date
    truth_label: str = "STAGED"
    funnel: dict[str, dict[str, int]]
    calendar: list[dict[str, Any]]
    follow_ups: list[dict[str, Any]]
    parked: list[dict[str, Any]]
    sent: int = 0
    flags: list[dict[str, str]]
    homeowner_rows: list[dict[str, Any]]
    pools: list[dict[str, Any]]
    hygiene: list[dict[str, Any]]
    decisions: list[Decision]
    asks: list[str]
    access_gaps: list[str]
    materials: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


async def run_bd(reg: BDRegister, *, gate: Optional[GovernanceGate] = None,
                 queue: Optional[ApprovalQueue] = None) -> BDReport:
    gate = gate or GovernanceGate(settings.launch_gates_path)
    queue = queue or ApprovalQueue()
    flags: list[dict[str, str]] = []
    nbd = next_bd_day(reg.date)

    def flag(kind: str, subject: str, detail: str):
        flags.append({"kind": kind, "subject": subject, "detail": detail})

    # policy, coverage, contact quality
    if reg.policy.get("referral_fees"):
        flag("policy", "referral fees", "register says referral fees are allowed; company policy is none")
    for p in reg.partners:
        if p.stage is not Stage.CLOSED and not p.town:
            flag("location", p.org, "no town recorded; confirm the office serving our area")
        elif p.stage is not Stage.CLOSED and not p.in_coverage():
            flag("coverage", p.org, p.outside_coverage_reason or f"{p.town} is outside the coverage area")
        dead = [c for c in p.contacts if c.phone_status == "dead"]
        if dead and not any(c.phone_status == "ok" or c.email for c in p.contacts if c not in dead):
            flag("contact", p.org, "only known number is dead; confirm a working number")
        elif dead:
            flag("contact", p.org, "listed number is dead; using an alternate number")
        if p.stage is Stage.INFO_REQUESTED and not any(c.email for c in p.contacts):
            flag("contact", p.org, "asked for company info but no email address is on record"
                 + ("; the summary counts this email as drafted" if p.draft_ready else ""))
        if p.stage is Stage.MEETING_SET and not p.meeting_at:
            flag("data", p.org, "stage is meeting_set but no meeting time is recorded")

    # stated counts vs records
    called = sum(1 for p in reg.partners if p.lane is Lane.PUBLIC_ADJUSTER
                 and p.stage not in (Stage.IDENTIFIED, Stage.HELD))
    if "public_adjuster_called" in reg.stated and reg.stated["public_adjuster_called"] != called:
        flag("count", "public adjusters", f"summary says {reg.stated['public_adjuster_called']} called; records show {called}")
    targets = sum(1 for p in reg.partners if p.lane is Lane.PUBLIC_ADJUSTER)
    if "public_adjuster_targets" in reg.stated and reg.stated["public_adjuster_targets"] != targets:
        flag("count", "public adjusters", f"summary says {reg.stated['public_adjuster_targets']} targets; records show {targets}")

    # calendar
    calendar = sorted(
        ({"when": p.meeting_at, "kind": p.meeting_kind or "meeting", "org": p.org, "lane": p.lane.value,
          "contact": (p.contacts[0].name if p.contacts else ""), "time_tbd": p.meeting_time_tbd,
          "within_7_days": (p.meeting_at.date() - reg.date).days <= 7}
         for p in reg.partners if p.meeting_at and p.stage is not Stage.CLOSED),
        key=lambda x: x["when"])

    # follow-ups and outreach
    follow_ups: list[dict[str, Any]] = []
    parked: list[dict[str, Any]] = []
    for p in reg.partners:
        if p.stage in (Stage.CLOSED, Stage.HELD) or (p.meeting_at and p.stage is Stage.MEETING_SET):
            continue
        if p.stage is Stage.INFO_REQUESTED:
            a = partner_outreach(p, reg.rep_id, gate)
            if a and a.payload.get("to"):
                queue.park(a)
                parked.append({"action_id": a.action_id, "org": p.org, "to": a.payload["to"],
                               "attachments": a.payload["attachments"], "gate": a.payload["gate"]["decision"]})
                continue
            follow_ups.append({"org": p.org, "due": nbd.isoformat(),
                               "action": "Find an email address, then send company info (needs approval)"})
            continue
        if p.stage in (Stage.ATTEMPTED, Stage.IDENTIFIED, Stage.CONVERSATION):
            follow_ups.append({"org": p.org, "due": nbd.isoformat(),
                               "action": p.next_action or ("Call back" if p.stage is Stage.ATTEMPTED else "First contact")})
    for p in reg.partners:
        if p.stage is Stage.HELD:
            follow_ups.append({"org": p.org, "due": None, "action": p.next_action or "Fallback; contact only if the primary fails"})

    # homeowners via the existing funnel runner (read-only, sandbox CRM)
    homeowner_rows: list[dict[str, Any]] = []
    suppress = {(d["address"] or "").lower(): d["reason"] for pool in reg.pools for d in pool.do_not_pitch}
    if reg.homeowners:
        freg = FunnelRegister(title=f"Homeowner side, {reg.date}", window_start=datetime.combine(reg.date - timedelta(days=90), datetime.min.time()).astimezone(),
                              window_end=datetime.combine(reg.date, datetime.max.time()).astimezone(),
                              as_of=datetime.combine(reg.date, datetime.min.time()).astimezone(),
                              default_rep=reg.rep_id, entries=reg.homeowners)
        frep = await run_funnel(freg)
        homeowner_rows = [r.model_dump() for r in frep.rows]
        for h in reg.homeowners:
            if (h.property_address or "").lower() in suppress:
                flag("do_not_pitch", h.prospect, suppress[(h.property_address or "").lower()])
            if not h.hubspot_contact_id:
                flag("crm", h.prospect, "not in HubSpot; capture the contact and deal so the quote is tracked")

    pools = []
    for pool in reg.pools:
        v = {t: dict(x, check=(x.get("good", 0) + x.get("redone", 0) + x.get("unverified", 0) == x.get("vetted", 0)))
             for t, x in pool.vetted.items()}
        for t, x in v.items():
            if not x["check"]:
                flag("count", pool.name, f"{t}: good + redone + unverified does not equal vetted")
        unvetted_towns = [t for t in pool.towns if t not in pool.vetted]
        pools.append({"name": pool.name, "homes_total": pool.homes_total,
                      "clustered": pool.homes_on_clustered_streets, "street_clusters": pool.street_clusters,
                      "vetted": v, "unvetted_towns": unvetted_towns, "do_not_pitch": pool.do_not_pitch})

    for m in reg.materials:
        words = sorted({w.lower() for w in CLAIM_WORDS.findall(m)})
        if words:
            flag("claim", m.split(":")[0].split("(")[0].strip(),
                 f"printed claim ({', '.join(words)}) needs evidence on file: license, current insurance certificate, award record")

    hygiene = []
    for h in reg.hygiene:
        col_sum = sum(h.by_column.values())
        if col_sum != h.opportunities_total:
            flag("count", h.system, f"columns add to {col_sum}, total says {h.opportunities_total}")
        for col, n in h.stated_counts.items():
            if col in h.by_column and h.by_column[col] != n:
                flag("count", h.system, f"'{col}' is {h.by_column[col]} on the board but {n} in the summary text")
        if not h.totals_are_real and h.column_totals_reported:
            flag("data", h.system, f"column dollar totals {', '.join(h.column_totals_reported)} are placeholders; do not report them")
        cleanup = None
        if h.cleanup_plan:
            a = classify(SalesAction(action_type=ActionType.DELETE_RECORD, agent="bd_hygiene", rep_id=reg.rep_id,
                                     rationale=f"{h.system} cleanup", payload={"plan": h.cleanup_plan, "system": h.system}))
            if not h.cleanup_approved:
                queue.park(a)
                cleanup = {"action_id": a.action_id, "status": "parked", "needs": "Michael's permission"}
        hygiene.append({**h.model_dump(), "column_sum": col_sum, "cleanup": cleanup})

    return BDReport(date=reg.date, rep_name=reg.rep_name, next_bd_day=nbd, funnel=lane_funnel(reg.partners),
                    calendar=calendar, follow_ups=follow_ups, parked=parked, flags=flags,
                    homeowner_rows=homeowner_rows, pools=pools, hygiene=hygiene,
                    decisions=[d for d in reg.decisions if d.status == "pending"],
                    asks=reg.asks, access_gaps=reg.access_gaps, materials=reg.materials, notes=reg.notes)


# --- render -----------------------------------------------------------------------------------
_LANE_TITLES = {"public_adjuster": "Public adjusters", "kb_vendor": "Kitchen/bath vendors",
                "restoration": "Restoration firms", "supplier": "Suppliers"}
_COLS = ("total", "attempted", "conversation", "info_requested", "info_sent",
         "meeting_set", "met", "referring", "held", "closed")
_COL_TITLES = {"attempted": "contacted", "conversation": "spoke", "info_requested": "info requested",
               "info_sent": "info sent", "meeting_set": "meeting set"}


def _fmt_when(dt: datetime) -> str:
    return dt.strftime("%a %b %d, %I:%M %p").replace(" 0", " ")


def render_markdown(rep: BDReport) -> str:
    total_partners = sum(r["total"] for r in rep.funnel.values())
    meetings = [c for c in rep.calendar if c["kind"] != "call"]
    L = [f"# BD funnel — {rep.rep_name}, {rep.date.strftime('%a %b %d, %Y')}", "",
         f"{total_partners} partners across {len(rep.funnel)} lanes · {len(meetings)} meetings booked · "
         f"{len(rep.parked)} emails drafted and waiting for approval · {rep.sent} sent · "
         f"{len(rep.decisions)} decisions for Michael. Next BD day: {rep.next_bd_day.strftime('%a %b %d')}.", "",
         "## Partner funnel by lane", "",
         "| Lane | " + " | ".join(_COL_TITLES.get(c, c) for c in _COLS) + " |",
         "|---|" + "---|" * len(_COLS)]
    for lane, row in rep.funnel.items():
        L.append(f"| {_LANE_TITLES.get(lane, lane)} | " + " | ".join(str(row.get(c, 0)) for c in _COLS) + " |")
    L += ["", "Counts are cumulative: a partner with a meeting set is also counted as contacted and spoke. "
          "Info requested / sent is a side branch and is not implied by a meeting.", "",
          "## Calendar", ""]
    for c in rep.calendar:
        when = c["when"].strftime("%a %b %d") + ", time to be set" if c["time_tbd"] else _fmt_when(c["when"])
        L.append(f"- {when} — {c['org']} ({c['contact'] or 'contact tbd'}), {c['kind']}"
                 + (" · this week" if c["within_7_days"] else ""))
    if rep.parked:
        L += ["", "## Drafted, waiting for approval (nothing sent)", ""]
        L += [f"- {p['org']} → {p['to']} · attachments: {', '.join(p['attachments']) or 'none'} · gate: {p['gate']}"
              for p in rep.parked]
    if rep.follow_ups:
        L += ["", "## Follow-ups", ""]
        L += [f"- {f['org']}: {f['action']}" + (f" (by {f['due']})" if f["due"] else "") for f in rep.follow_ups]
    if rep.homeowner_rows:
        L += ["", "## Homeowner side", ""]
        for r in rep.homeowner_rows:
            amt = ", ".join(f"${x:,}" for x in r["draft_prices"]) or "—"
            L.append(f"- {r['prospect']} · {r['stage']} · quoted {amt} · {r['recommended_next_step']}")
    for pool in rep.pools:
        L += ["", f"## Prospect pool — {pool['name']}", "",
              f"{pool['homes_total']} homes" + (f"; {pool['clustered']} on {pool['street_clusters']} streets" if pool["clustered"] else "") + "."]
        for t, v in pool["vetted"].items():
            L.append(f"- {t}: {v['vetted']} vetted → {v['good']} good, {v['redone']} likely redone, {v['unverified']} unverified")
        if pool["unvetted_towns"]:
            L.append(f"- Not yet vetted: {', '.join(pool['unvetted_towns'])}")
        for d in pool["do_not_pitch"]:
            L.append(f"- Do not pitch: {d['address']} — {d['reason']}")
    for h in rep.hygiene:
        L += ["", f"## {h['system']} hygiene", "",
              f"{h['opportunities_total']} cards: " + ", ".join(f"{k} {v}" for k, v in h["by_column"].items()) + "."]
        if h["estimated_real"]:
            L.append("Estimated real: " + ", ".join(f"{k} ~{v}" for k, v in h["estimated_real"].items()) + ".")
        if h["closed_as_fake"]:
            L.append(f"Closed as fake so far: {h['closed_as_fake']}.")
        if h["cleanup"]:
            L.append("Cleanup plan is parked for Michael's permission: " + "; ".join(h["cleanup_plan"]) + ".")
    if rep.flags:
        L += ["", "## Flags", ""] + [f"- **{f['kind']}** · {f['subject']}: {f['detail']}" for f in rep.flags]
    if rep.decisions:
        L += ["", "## Decisions for Michael", ""] + [f"- {d.question}" for d in rep.decisions]
    if rep.asks or rep.access_gaps:
        L += ["", "## Asks and access gaps", ""] + [f"- {a}" for a in rep.asks + rep.access_gaps]
    if rep.materials:
        L += ["", "## Materials", ""] + [f"- {m}" for m in rep.materials]
    if rep.notes:
        L += ["", "## Notes", ""] + [f"- {n}" for n in rep.notes]
    return "\n".join(L) + "\n"


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m core.sales.bd register.json", file=sys.stderr)
        return 2
    print(render_markdown(asyncio.run(run_bd(BDRegister.load(argv[1])))))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv))
