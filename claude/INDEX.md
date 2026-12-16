# NoblePort project index

Evidence tiers: LIVE / STAGED / SIMULATED / TARGET / REPORTED (see
`compliance/harvey/Retirement_Note_Harvey_Materials.md` where filed). A
document's own label does not set its tier; only what was checked does.
Production stays CLOSED.

## Current

| item | tier | path | notes |
|---|---|---|---|
| Sales Rep Agent System (10 sub-agents, orchestrator, rep_id model, HubSpot mapping) | SIMULATED | `core/sales/` · `core/migrations/004_sales_rep_agents.sql` | 69 tests pass locally; HubSpot client raises without a token (STAGED by its own label, unverified live). PR gcagentgit/nobleport-ecosystem#5 |
| Unified sales intake (TypeScript side) | SIMULATED | nobleport-gateway `server/salesIntake.ts`, `shared/salesPipeline.ts`, migration 0009 | 246 vitest tests pass on the merged branch. PR Nobleport-Systems-Inc/nobleport-gateway#6 |
| NobleHub Telegram Bridge v0.2.0 — Telegram to leads | SIMULATED (code) / TARGET (Telegram, HubSpot) | `core/sales/telegram.py` · `core/sales/store.py` · `code/noblehub_telegram_bridge_v0.2.0/` · `verification/noblehub_telegram_bridge_v0.2.0_results.md` | 27 new tests in a 234-test run, 6 of 6 mutations caught, process smoke over HTTP, all 2026-11-30. NOT CONNECTED. Decisions pending: AUTO_ACK, Telegram approval as signature. |
| North Shore development brief, week of Nov 30 2026 | REPORTED | `market/briefs/2026-11-30_North_Shore_Development_Brief_REPORTED.md` | Market and competitor signals, not sales leads. No sources attached. Dec 1, 2 and 8 dates listed in filing notes. |
| NobleHub Solana RWA Compliance route v0.1.0 — simulation only | SIMULATED (route) / REPORTED (dashboard) | `code/noblehub_solana_compliance_v0.1.0/` · `verification/noblehub_solana_compliance_v0.1.0_results.md` | 7 of 7 checks and 4 of 4 mutations caught locally 2026-11-30. RED gate (tokenized_fractional_ownership): no live mode. Dashboard component and styles.css never supplied. |
| LM-001 NoblePort Systems Master Application Registry (50 rows) | REPORTED (content) · LIVE: HubSpot, GitHub · TARGET: Harvey | `registry/LM-001_Master_Application_Registry_REPORTED.md` · `core/registry/` · `verification/lm001_registry_v1_results.md` | Totals reconcile; 4 of 5 BUILT and 2 PROPOSED rows break the registry's own definitions; 4 of 6 VERIFIED are REPORTED here. P0 rows redacted in this public repo. Checker 16/16, mutations 5/5, 2026-12-12. |
| BD funnel v1 (`core.sales.bd`): partner lanes + homeowner side | SIMULATED (code) · REPORTED (Dec 15 BD day summary) | `core/sales/bd.py` · `core/sales/fixtures/bd_2026-12-15_redacted.json` · `verification/bd_funnel_v1_results.md` | 18/18 tests, 5/5 mutations, 2026-12-16. Partner emails parked, 0 sent. Real register (names, contacts) delivered to Michael privately, not committed. |
| Stephanie.ai Telegram webhook (Telegram-A) | STAGED (by code) | `netlify/functions/telegram-webhook.js` | Gateway-routed, danger-word screened. Sibling of Telegram-B, not superseded. |
| Working-funnel register + runner (`core.sales.funnel`) | SIMULATED | `core/sales/funnel.py` · `core/sales/fixtures/funnel_2026Q4_redacted.json` · `core/sales/tests/test_funnel.py` | 6 tests pass locally 2026-11-30 (75 in core/sales). Loads a dated register, ranks follow-up priority, buckets 30/60/90, caveats draft prices, parks every outbound. |
| Sales funnel working report, Sep 2–Nov 30 2026 (five prospects) | REPORTED | not filed in this public repository (customer contact details); real register delivered to Michael as a file | Redacted fixture committed instead. Underlying entries remain REPORTED until confirmed in HubSpot. |

## Superseded / unverified claims

| claim | status | reason |
|---|---|---|
| Telegram bridge "STAGED" header and `srv.log` run of 2026-09-27 | REPORTED | supplied log, not reproducible; live paths never exercised here |
| Funnel midpoint $160,675–$163,700 | REPORTED | midpoint of two unverified draft estimates, not a job-price average |
| Upload `NobleHubSolanaCompliance.jsx` as originally written (live-capable embed) | superseded | replaced by the simulation-only wrapper; original kept as `.original.jsx` |
| NobleHub Telegram Bridge v0.1.0 (Node, HubSpot-direct, auto-reply) | superseded by v0.2.0 | five gaps closed; source kept at `code/noblehub_telegram_bridge_v0.1.0/` |
| LM-001 "VERIFIED" labels for Supabase, Asana, Notion, nobleport.eth | REPORTED | evidence is a document citation or undated |
| LM-001 HubSpot figure "8 deals, $589K" (July 15, 2026) | stale | 150 days old at filing; connection itself confirmed 2026-11-30 |
| LeadConnector column totals ($1.9M / $1.3M) | not real | placeholders per the Dec 15 BD summary; do not report |
