# LM-001 registry checker v1 — results

**Executed locally on 2026-12-12**, Python 3.11, standard library (pytest as runner).
Tier: **SIMULATED**.

## Tests

- `core/registry/tests/test_lm001.py`: 16 of 16 passed.
- Combined run with `core/sales` and `core/gateway`: 250 of 250 passed.

## Mutation check: 5 of 5 caught

| injected bug | result |
|---|---|
| BUILT accepted without passing tests | caught |
| redaction keeps vulnerability evidence | caught |
| registry label sets the evidence tier | caught |
| stale VERIFIED evidence accepted | caught |
| PROPOSED / SIM header tile not checked | caught |

## Checker output on LM-001

| measure | result |
|---|---|
| rows | 50 |
| systems covered | at least 54 |
| declared totals (6 classifications, 5 header tiles, 36 categories) | all match |
| evidence tiers | LIVE 2 · TARGET 1 · REPORTED 47 |
| public copy leak check | no vulnerability phrases |

| rule | rows |
|---|---|
| verified_without_date | 5 |
| built_not_meeting_definition | 4 |
| launch_gate_red_scope | 3 rows (4 hits) |
| row_counts_multiple_systems | 3 |
| verified_by_document_citation | 3 |
| versions_counted_separately | 3 |
| proposed_has_tests | 2 |
| prohibited_term_in_product | 1 |
| self_reported_tests | 1 |
| verified_evidence_stale | 1 |
| zero_acceptance_checks | 1 |

## Not verified

Every test count quoted inside LM-001 (83/83, 13/13, 7/7, 9/9, 35/35, 50/50, 155/155,
109/109) was supplied, not re-run here. The live state of the five P0 Replit apps was
not checked.
