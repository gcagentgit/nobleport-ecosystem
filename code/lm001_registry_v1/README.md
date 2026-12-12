# LM-001 registry checker v1

> **Filing notes (2026-12-12).** Tier: **SIMULATED** — built and run in this project:
> 16 of 16 tests passed and a mutation check caught 5 of 5 injected bugs. Standard
> library only: offline, no network, no credentials. The registry *content* stays
> REPORTED; see `registry/LM-001_Master_Application_Registry_REPORTED.md`.

The code lives in `core/registry/` so it can import the launch gates directly.

| file | role |
|---|---|
| `core/registry/lm001.py` | load, recompute totals, rule checks, evidence tiers, redaction, CLI |
| `core/registry/data/lm001_registry.public.json` | the 50 rows, P0 rows redacted |
| `core/registry/tests/test_lm001.py` | 16 tests |

## Run

```
python -m core.registry.lm001                      # markdown report on the public copy
python -m core.registry.lm001 --json
python -m core.registry.lm001 FULL.json --redact-to core/registry/data/lm001_registry.public.json
python -m pytest core/registry/tests -q
```

`--redact-to` refuses to write when any vulnerability phrase survives redaction.

## Rules

| rule | fires when |
|---|---|
| `built_not_meeting_definition` | BUILT row without a full passing test count, or with drafted / unverified / skipped work |
| `proposed_has_tests` | PROPOSED row that cites test runs |
| `verified_by_document_citation` | VERIFIED row whose evidence only cites a document |
| `verified_without_date`, `verified_evidence_stale` | VERIFIED evidence undated, or older than 90 days |
| `verified_while_gate_closed` | VERIFIED row in TEST_MODE or behind a closed production gate |
| `missing_evidence` | no evidence at all (the governance invariant) |
| `self_reported_tests`, `zero_acceptance_checks` | supplied-not-reproduced results; 0 acceptance checks |
| `launch_gate_red_scope` | row touches a RED module in `launch-gates.json` |
| `prohibited_term_in_product` | row text uses a launch-gates prohibited term |
| `row_counts_multiple_systems`, `versions_counted_separately` | one row = several systems; versions of one system as separate rows |

Evidence tier: `session_evidence` checked in-project sets LIVE (HubSpot, GitHub);
Harvey / HITL rows default to TARGET; everything else is REPORTED. A registry label
never sets the tier.
