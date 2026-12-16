"""LM-001 NoblePort Systems Master Application Registry — machine-readable copy and checker.

Standard library only; offline; reads no network and holds no credentials.

    python -m core.registry.lm001                 # markdown report on the public copy
    python -m core.registry.lm001 path.json --json

What it does:
  1. recompute_summary   counts by classification and category, compared with the
                         totals the registry declares about itself
  2. check_rules         tests each row against the registry's OWN label definitions,
                         the launch gates (core/config/launch-gates.json) and the
                         governance invariant "missing evidence must block"
  3. assign_tier         maps each row to the project evidence tiers
                         (LIVE / STAGED / SIMULATED / TARGET / REPORTED). A row's own
                         label never sets its tier; only evidence checked in-project does.
  4. redact              produces the copy that may live in a public repository:
                         security-sensitive rows lose their name and vulnerability detail.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any, Optional

HERE = Path(__file__).resolve().parent
PUBLIC_DATA = HERE / "data" / "lm001_registry.public.json"
LAUNCH_GATES = HERE.parent / "config" / "launch-gates.json"

CLASSIFICATIONS = ("VERIFIED", "STAGED", "BUILT", "SIMULATED", "BLOCKED", "PROPOSED")
TIERS = ("LIVE", "STAGED", "SIMULATED", "TARGET", "REPORTED")
STALE_DAYS = 90

REDACTED_NAME = "Replit app {id} (P0 containment; name withheld)"
REDACTED_EVIDENCE = "P0 security containment alert (details withheld from the public repository; see the private registry)"
REDACTED_ACTION = "Containment action pending (details withheld)"
SENSITIVE_PHRASES = ("hardcoded admin key", "header bypass", "unauthenticated", "key swap",
                     "sk_live", "pk_/sk_live_")

_TESTS = re.compile(r"(\d+)\s*/\s*(\d+)\s+(?:[\w&]+\s+){0,4}?(?:tests?|checks?)\b[^.;]*?\bpass", re.I)
_TESTS_ANY = re.compile(r"(\d+)\s*/\s*(\d+)\s+(?:[\w&-]+\s+){0,4}?(?:tests?|checks?)\b", re.I)
_NOT_COMPLETE = re.compile(r"\b(drafted|unverified|skipped|starter|poc|maturity level 0)\b", re.I)
_DOC_CITATION = re.compile(r"\b(in Roadmap|Listed as)\b", re.I)
_SELF_REPORTED = re.compile(r"\b(reported|supplied evidence|not independently verified)\b", re.I)
_ZERO_ACCEPT = re.compile(r"\b0\s*/\s*\d+\s+(?:acceptance\s+)?checks?\b", re.I)
_GATE_CLOSED = re.compile(r"TEST_MODE|gate CLOSED", re.I)
_DATE = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|"
                   r"November|December)\s+(\d{1,2}),\s*(\d{4})\b|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|"
                   r"Sep|Oct|Nov|Dec)\s+(\d{1,2}),\s*(\d{4})\b")
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug",
                                       "sep", "oct", "nov", "dec"), 1)}
_VERSION = re.compile(r"\s*\((?:v|V)\d[\w.\-]*\)\s*$")

# keyword -> launch-gates RED module key (only applied if that key exists in the config)
RED_KEYWORDS: tuple[tuple[re.Pattern, str], ...] = (
    (re.compile(r"\bNBPT\b", re.I), "nbpt_sale"),
    (re.compile(r"tokeni[sz]|ERC-1400|security token", re.I), "tokenized_fractional_ownership"),
    (re.compile(r"\bKUZO\b", re.I), "kuzo_swap_execution"),
)


# --- load -------------------------------------------------------------------------
def load(path: str | Path = PUBLIC_DATA) -> dict:
    return json.loads(Path(path).read_text())


def load_launch_gates(path: str | Path = LAUNCH_GATES) -> dict:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def _text(e: dict) -> str:
    return " ".join(str(e.get(k, "")) for k in ("name", "environment", "evidence", "next_action"))


def _dates(text: str) -> list[date]:
    out = []
    for m in _DATE.finditer(text):
        mon, day, yr = (m.group(1) or m.group(4)), (m.group(2) or m.group(5)), (m.group(3) or m.group(6))
        out.append(date(int(yr), _MONTHS[mon[:3].lower()], int(day)))
    return out


def systems_in_row(e: dict) -> int:
    name = e["name"]
    m = re.search(r"\((\d+)\s+apps?\)", name, re.I)
    if m:
        return int(m.group(1))
    if name.lower().endswith("integrations"):
        return len(name[: -len("integrations")].split(" / "))
    if "NBPT" in name and " / " in name:
        return len(name.split(" / "))
    return 1


def base_name(name: str) -> str:
    return _VERSION.sub("", name).strip()


# --- 1. summary -------------------------------------------------------------------
def recompute_summary(doc: dict) -> dict:
    entries = doc["entries"]
    by_cls = Counter(e["classification"] for e in entries)
    by_cat = Counter(e["category"] for e in entries)
    return {
        "rows": len(entries),
        "systems_at_least": sum(systems_in_row(e) for e in entries),
        "by_classification": {c: by_cls.get(c, 0) for c in CLASSIFICATIONS},
        "by_category": dict(sorted(by_cat.items())),
        "proposed_plus_simulated": by_cls.get("PROPOSED", 0) + by_cls.get("SIMULATED", 0),
    }


def check_summary(doc: dict) -> list[str]:
    """Differences between what the registry declares and what its rows add up to."""
    declared = doc.get("declared_summary", {})
    actual = recompute_summary(doc)
    problems = []
    if declared.get("total") is not None and declared["total"] != actual["rows"]:
        problems.append(f"declared total {declared['total']} != {actual['rows']} rows")
    for c, n in declared.get("by_classification", {}).items():
        if actual["by_classification"].get(c, 0) != n:
            problems.append(f"{c}: declared {n}, rows give {actual['by_classification'].get(c, 0)}")
    tiles = declared.get("header_tiles", {})
    if "PROPOSED / SIM" in tiles and tiles["PROPOSED / SIM"] != actual["proposed_plus_simulated"]:
        problems.append(f"PROPOSED / SIM tile {tiles['PROPOSED / SIM']} != {actual['proposed_plus_simulated']}")
    if "VERIFIED LIVE" in tiles and tiles["VERIFIED LIVE"] != actual["by_classification"]["VERIFIED"]:
        problems.append(f"VERIFIED LIVE tile {tiles['VERIFIED LIVE']} != {actual['by_classification']['VERIFIED']}")
    for c, n in declared.get("by_category", {}).items():
        if actual["by_category"].get(c, 0) != n:
            problems.append(f"category {c}: declared {n}, rows give {actual['by_category'].get(c, 0)}")
    return problems


# --- 2. rules -----------------------------------------------------------------------
def check_rules(doc: dict, gates: Optional[dict] = None, today: Optional[date] = None) -> dict[str, list[dict]]:
    """Flags per entry id: {id: [{"rule": ..., "detail": ...}]}."""
    gates = load_launch_gates() if gates is None else gates
    today = today or date.fromisoformat(doc.get("received", date.today().isoformat()))
    red = set((gates.get("launch_gates", {}).get("red", {}) or {}).get("modules", {}) or {})
    prohibited = [w.lower() for w in gates.get("danger_words", {}).get("prohibited_in_public_materials", [])]
    flags: dict[str, list[dict]] = {}

    def add(e, rule, detail):
        flags.setdefault(e["id"], []).append({"rule": rule, "detail": detail})

    names = Counter(base_name(e["name"]) for e in doc["entries"])
    for e in doc["entries"]:
        cls, ev, txt = e["classification"], e.get("evidence", ""), _text(e)
        if cls not in CLASSIFICATIONS:
            add(e, "unknown_classification", cls)
        if not ev.strip():
            add(e, "missing_evidence", "governance invariant: missing evidence must block execution")

        passed = [(int(a), int(b)) for a, b in _TESTS.findall(ev)]
        any_counts = [(int(a), int(b)) for a, b in _TESTS_ANY.findall(ev)]
        if cls == "BUILT":
            full = passed and all(a == b and b > 0 for a, b in passed)
            if not full or _NOT_COMPLETE.search(ev) or re.search(r"TEST_DATA_UNVERIFIED|integration test", e.get("next_action", "")):
                add(e, "built_not_meeting_definition",
                    "BUILT means code complete with 100% tests passing; evidence shows "
                    + ("no passing test count" if not passed else "incomplete or unverified work"))
        if cls == "PROPOSED" and any_counts:
            add(e, "proposed_has_tests",
                "PROPOSED means no backing repo; evidence cites test runs " + ", ".join(f"{a}/{b}" for a, b in any_counts))
        if cls == "VERIFIED":
            if _DOC_CITATION.search(ev):
                add(e, "verified_by_document_citation", "evidence cites a document, not current production evidence")
            ds = _dates(ev)
            if not ds:
                add(e, "verified_without_date", "no date on the production evidence")
            elif (today - max(ds)).days > STALE_DAYS:
                add(e, "verified_evidence_stale", f"latest evidence {max(ds).isoformat()} is {(today - max(ds)).days} days old")
            if _GATE_CLOSED.search(txt):
                add(e, "verified_while_gate_closed", "TEST_MODE / production gate closed")
        if _SELF_REPORTED.search(ev):
            add(e, "self_reported_tests", "test results supplied, not independently reproduced")
        if _ZERO_ACCEPT.search(ev):
            add(e, "zero_acceptance_checks", "no acceptance checks passed yet")
        for rx, key in RED_KEYWORDS:
            if key in red and rx.search(txt):
                add(e, "launch_gate_red_scope", f"touches RED gate '{key}'; must stay out of launch scope")
        low = txt.lower()
        hits = sorted({w for w in prohibited if re.search(rf"\b{re.escape(w)}\b", low)})
        if hits:
            add(e, "prohibited_term_in_product", f"launch-gates prohibited term(s) {hits}; keep unpublished")
        n = systems_in_row(e)
        if n > 1:
            add(e, "row_counts_multiple_systems", f"one row covers {n} systems")
        if names[base_name(e["name"])] > 1:
            add(e, "versions_counted_separately", f"'{base_name(e['name'])}' appears {names[base_name(e['name'])]} times")
    return flags


# --- 3. evidence tier ----------------------------------------------------------------
def assign_tier(e: dict) -> tuple[str, str]:
    se = e.get("session_evidence")
    if se and se.get("tier") in TIERS:
        return se["tier"], f"checked in-project {se.get('date', '?')}: {se.get('what', '')}"
    if re.search(r"harvey|\bHITL\b", e["name"], re.I):
        return "TARGET", "Harvey / HITL claims default to TARGET until verified"
    return "REPORTED", "described in the registry; not reproduced in this project"


# --- 4. redaction ---------------------------------------------------------------------
def redact(doc: dict) -> dict:
    out = json.loads(json.dumps(doc))
    for e in out["entries"]:
        if e.get("security_sensitive"):
            e["name"] = REDACTED_NAME.format(id=e["id"])
            e["evidence"] = REDACTED_EVIDENCE
            e["next_action"] = REDACTED_ACTION
            # deployment state (e.g. "published") would tell a reader which app is reachable
            e["environment"] = re.sub(r"\s*\(.*\)\s*$", "", e.get("environment", "")) or "withheld"
            e["redacted"] = True
    out["redaction_note"] = ("Security-sensitive rows are redacted in this copy: names and vulnerability "
                             "details are withheld until containment is confirmed.")
    return out


def leaks(doc: dict) -> list[str]:
    """Sensitive phrases found anywhere in a document meant to be public."""
    blob = json.dumps(doc).lower()
    return [p for p in SENSITIVE_PHRASES if p.lower() in blob]


# --- report -------------------------------------------------------------------------------
def build_report(doc: dict, gates: Optional[dict] = None) -> dict:
    flags = check_rules(doc, gates)
    tiers = {e["id"]: assign_tier(e) for e in doc["entries"]}
    return {
        "registry": doc.get("registry"),
        "summary": recompute_summary(doc),
        "summary_mismatches": check_summary(doc),
        "flags": flags,
        "flag_counts": dict(Counter(f["rule"] for fl in flags.values() for f in fl)),
        "tiers": {k: v[0] for k, v in tiers.items()},
        "tier_counts": dict(Counter(v[0] for v in tiers.values())),
        "blocked_p0": [e["id"] for e in doc["entries"] if e["classification"] == "BLOCKED"
                       and (e.get("security_sensitive") or "P0" in e.get("evidence", ""))],
    }


def render_markdown(doc: dict, rep: dict) -> str:
    by_id = {e["id"]: e for e in doc["entries"]}
    s = rep["summary"]
    L = [f"# {rep['registry']} — check", "",
         f"{s['rows']} rows covering at least {s['systems_at_least']} systems. "
         f"Declared totals {'match' if not rep['summary_mismatches'] else 'DO NOT match'} the rows.", "",
         "| Label (registry) | Rows |", "|---|---|"]
    L += [f"| {c} | {n} |" for c, n in s["by_classification"].items()]
    L += ["", "| Evidence tier (this project) | Rows |", "|---|---|"]
    L += [f"| {t} | {rep['tier_counts'].get(t, 0)} |" for t in TIERS]
    if rep["summary_mismatches"]:
        L += ["", "## Summary mismatches", ""] + [f"- {m}" for m in rep["summary_mismatches"]]
    L += ["", "## Findings by rule", ""]
    rules: dict[str, list[str]] = {}
    for eid, fl in rep["flags"].items():
        for f in fl:
            rules.setdefault(f["rule"], []).append(f"{eid} {by_id[eid]['name']} — {f['detail']}")
    for rule in sorted(rules, key=lambda r: (-len(rules[r]), r)):
        L.append(f"**{rule}** ({len(rules[rule])})")
        L += [f"- {x}" for x in rules[rule]]
        L.append("")
    return "\n".join(L)


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("path", nargs="?", default=str(PUBLIC_DATA))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--redact-to", help="write a redacted copy of PATH here and check it for leaks")
    a = ap.parse_args(argv)
    doc = load(a.path)
    if a.redact_to:
        red = redact(doc)
        bad = leaks(red)
        if bad:
            print(f"refusing to write: redacted copy still contains {bad}", file=sys.stderr)
            return 2
        Path(a.redact_to).write_text(json.dumps(red, indent=1, ensure_ascii=False) + "\n")
        print(f"wrote {a.redact_to}")
        return 0
    rep = build_report(doc)
    print(json.dumps(rep, indent=1) if a.json else render_markdown(doc, rep))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
