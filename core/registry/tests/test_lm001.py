import json
from datetime import date

import pytest

from core.registry import lm001 as L

GATES = {
    "launch_gates": {"red": {"modules": {"nbpt_sale": {}, "tokenized_fractional_ownership": {}, "kuzo_swap_execution": {}}}},
    "danger_words": {"prohibited_in_public_materials": ["dividend", "yield", "guaranteed returns"]},
}


def entry(i=1, **kw):
    base = {"id": f"T-{i:02d}", "name": f"System {i}", "category": "Test", "classification": "STAGED",
            "environment": "Local", "evidence": "something exists", "next_action": "next", "source": "test",
            "security_sensitive": False}
    base.update(kw)
    return base


def doc(*entries, received="2026-12-12"):
    return {"registry": "test", "received": received, "entries": list(entries)}


def rules_for(e, **kw):
    return [f["rule"] for f in L.check_rules(doc(e, **kw), GATES).get(e["id"], [])]


@pytest.fixture(scope="module")
def public():
    return L.load()


# --- the committed public copy ---------------------------------------------------
def test_public_copy_has_fifty_rows_and_matches_every_declared_total(public):
    assert len(public["entries"]) == 50
    assert L.check_summary(public) == []
    s = L.recompute_summary(public)
    assert s["by_classification"] == {"VERIFIED": 6, "STAGED": 8, "BUILT": 5, "SIMULATED": 3,
                                      "BLOCKED": 16, "PROPOSED": 12}
    assert s["proposed_plus_simulated"] == 15
    assert len(s["by_category"]) == 36
    assert s["systems_at_least"] == 54


def test_public_copy_leaks_no_vulnerability_detail(public):
    assert L.leaks(public) == []
    sensitive = [e for e in public["entries"] if e.get("security_sensitive")]
    assert len(sensitive) == 5
    for e in sensitive:
        assert e.get("redacted") is True
        assert e["name"] == L.REDACTED_NAME.format(id=e["id"])
        assert e["evidence"] == L.REDACTED_EVIDENCE
        assert "publish" not in e["environment"].lower()       # deployment state withheld
    assert "redaction_note" in public


def test_expected_findings_on_the_real_registry(public):
    flags = L.check_rules(public, GATES)
    by_rule = {}
    for eid, fl in flags.items():
        for f in fl:
            by_rule.setdefault(f["rule"], set()).add(eid)
    assert by_rule["built_not_meeting_definition"] == {"LM001-10", "LM001-13", "LM001-15", "LM001-39"}
    assert by_rule["proposed_has_tests"] == {"LM001-14", "LM001-49"}
    assert by_rule["verified_evidence_stale"] == {"LM001-01"}
    assert by_rule["verified_by_document_citation"] == {"LM001-02", "LM001-04", "LM001-05"}
    assert by_rule["prohibited_term_in_product"] == {"LM001-35"}
    assert by_rule["self_reported_tests"] == {"LM001-49"}
    assert by_rule["versions_counted_separately"] == {"LM001-13", "LM001-14", "LM001-50"}
    assert {"LM001-17", "LM001-25", "LM001-41"} <= by_rule["launch_gate_red_scope"]
    # Construction Law OS (7/7 tests pass) meets the BUILT definition
    assert not any(f["rule"] == "built_not_meeting_definition" for f in flags.get("LM001-12", []))


def test_evidence_tiers_on_the_real_registry(public):
    rep = L.build_report(public, GATES)
    assert rep["tiers"]["LM001-01"] == "LIVE" and rep["tiers"]["LM001-03"] == "LIVE"
    assert rep["tiers"]["LM001-42"] == "TARGET"                # Harvey.ai / NobleHarvey
    assert rep["tier_counts"] == {"LIVE": 2, "TARGET": 1, "REPORTED": 47}
    # four of the six rows the registry labels VERIFIED are only REPORTED here
    verified = [e["id"] for e in public["entries"] if e["classification"] == "VERIFIED"]
    assert sorted(rep["tiers"][i] for i in verified) == ["LIVE", "LIVE", "REPORTED", "REPORTED", "REPORTED", "REPORTED"]


# --- summary checks ----------------------------------------------------------------
def test_tampered_declared_totals_are_caught(public):
    d = json.loads(json.dumps(public))
    d["declared_summary"]["by_classification"]["VERIFIED"] = 7
    d["declared_summary"]["header_tiles"]["PROPOSED / SIM"] = 14
    d["declared_summary"]["by_category"]["Core Agent"] = 3
    probs = L.check_summary(d)
    assert any("VERIFIED: declared 7" in p for p in probs)
    assert any("PROPOSED / SIM tile 14" in p for p in probs)
    assert any("category Core Agent" in p for p in probs)


def test_removed_row_breaks_the_total(public):
    d = json.loads(json.dumps(public))
    d["entries"].pop()
    assert any("declared total 50" in p for p in L.check_summary(d))


# --- rules on synthetic rows -----------------------------------------------------------
def test_built_needs_full_passing_tests():
    assert "built_not_meeting_definition" in rules_for(entry(classification="BUILT", evidence="repo built"))
    assert "built_not_meeting_definition" in rules_for(entry(classification="BUILT", evidence="9/10 tests passed"))
    assert "built_not_meeting_definition" in rules_for(entry(classification="BUILT", evidence="5/5 tests pass; gates drafted"))
    assert "built_not_meeting_definition" not in rules_for(entry(classification="BUILT", evidence="7/7 tests pass"))


def test_proposed_with_test_runs_is_flagged():
    assert "proposed_has_tests" in rules_for(entry(classification="PROPOSED", evidence="9/9 offline security unit tests passed"))
    assert "proposed_has_tests" not in rules_for(entry(classification="PROPOSED", evidence="Named in V1.0; no backing repo"))


def test_verified_needs_dated_first_hand_current_evidence():
    assert "verified_by_document_citation" in rules_for(entry(classification="VERIFIED", evidence="Verified in Roadmap v2.2"))
    assert "verified_without_date" in rules_for(entry(classification="VERIFIED", evidence="Connected"))
    assert "verified_evidence_stale" in rules_for(entry(classification="VERIFIED", evidence="Connected as of July 15, 2026"))
    fresh = rules_for(entry(classification="VERIFIED", evidence="Connected as of December 1, 2026"))
    assert not {"verified_evidence_stale", "verified_without_date"} & set(fresh)
    assert "verified_while_gate_closed" in rules_for(entry(classification="VERIFIED", evidence="Connected Dec 1, 2026",
                                                           environment="TEST_MODE"))


def test_missing_evidence_blocks():
    assert "missing_evidence" in rules_for(entry(evidence="  "))


def test_red_scope_prohibited_terms_multi_and_versions():
    assert "launch_gate_red_scope" in rules_for(entry(name="Token Thing", evidence="ERC-1400 partitions"))
    assert "launch_gate_red_scope" not in rules_for(entry(name="Roof tracker"))
    assert "prohibited_term_in_product" in rules_for(entry(evidence="shows dividend yield"))
    assert "row_counts_multiple_systems" in rules_for(entry(name="KeyVault (3 apps)"))
    d = doc(entry(1, name="Engine (v0.1)"), entry(2, name="Engine (v0.2)"))
    assert all(any(f["rule"] == "versions_counted_separately" for f in fl) for fl in L.check_rules(d, GATES).values())


def test_red_scope_only_uses_keys_present_in_the_gate_config():
    no_red = {"launch_gates": {"red": {"modules": {}}}, "danger_words": {}}
    e = entry(evidence="ERC-1400 partitions")
    assert not L.check_rules(doc(e), no_red)


# --- tiers -------------------------------------------------------------------------------
def test_a_label_never_sets_the_tier():
    assert L.assign_tier(entry(classification="VERIFIED", evidence="Live in production Dec 1, 2026"))[0] == "REPORTED"
    assert L.assign_tier(entry(session_evidence={"tier": "LIVE", "date": "2026-12-01", "what": "x"}))[0] == "LIVE"
    assert L.assign_tier(entry(name="NobleHarvey"))[0] == "TARGET"
    assert L.assign_tier(entry(session_evidence={"tier": "PRODUCTION"}))[0] == "REPORTED"   # unknown tier ignored


# --- redaction ----------------------------------------------------------------------------
def test_redact_strips_sensitive_rows_and_leaves_the_rest():
    d = doc(entry(1, name="PayApp", evidence="unauthenticated finance app", environment="Replit (Published)",
                  security_sensitive=True),
            entry(2, name="Roof tracker", evidence="7/7 tests pass"))
    r = L.redact(d)
    assert r["entries"][0]["name"] == L.REDACTED_NAME.format(id="T-01")
    assert r["entries"][0]["environment"] == "Replit"
    assert "unauthenticated" not in json.dumps(r) and L.leaks(r) == []
    assert r["entries"][1]["name"] == "Roof tracker"
    assert d["entries"][0]["name"] == "PayApp"                 # input untouched


def test_cli_refuses_to_write_a_leaking_public_copy(tmp_path):
    src = tmp_path / "in.json"
    # sensitive wording in a row NOT marked sensitive survives redaction -> refused
    src.write_text(json.dumps(doc(entry(1, evidence="hardcoded admin key found"))))
    out = tmp_path / "out.json"
    assert L.main([str(src), "--redact-to", str(out)]) == 2
    assert not out.exists()


def test_cli_report_runs(capsys):
    assert L.main([]) == 0
    text = capsys.readouterr().out
    assert "50 rows covering at least 54 systems" in text and "match" in text
