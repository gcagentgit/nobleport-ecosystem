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
| NobleHub Telegram Bridge v0.1.0 (Telegram-B) | SIMULATED (code) / TARGET (live paths) | `code/noblehub_telegram_bridge_v0.1.0/` · `verification/noblehub_telegram_bridge_v0.1.0_results.md` | 9 of 9 tests + webhook smoke passed locally 2026-11-30. NOT CONNECTED. Governance gaps listed in filing notes. |
| NobleHub Solana RWA Compliance route v0.1.0 — simulation only | SIMULATED (route) / REPORTED (dashboard) | `code/noblehub_solana_compliance_v0.1.0/` · `verification/noblehub_solana_compliance_v0.1.0_results.md` | 7 of 7 checks and 4 of 4 mutations caught locally 2026-11-30. RED gate (tokenized_fractional_ownership): no live mode. Dashboard component and styles.css never supplied. |
| Stephanie.ai Telegram webhook (Telegram-A) | STAGED (by code) | `netlify/functions/telegram-webhook.js` | Gateway-routed, danger-word screened. Sibling of Telegram-B, not superseded. |
| Working-funnel register + runner (`core.sales.funnel`) | SIMULATED | `core/sales/funnel.py` · `core/sales/fixtures/funnel_2026Q4_redacted.json` · `core/sales/tests/test_funnel.py` | 6 tests pass locally 2026-11-30 (75 in core/sales). Loads a dated register, ranks follow-up priority, buckets 30/60/90, caveats draft prices, parks every outbound. |
| Sales funnel working report, Sep 2–Nov 30 2026 (five prospects) | REPORTED | not filed in this public repository (customer contact details); real register delivered to Michael as a file | Redacted fixture committed instead. Underlying entries remain REPORTED until confirmed in HubSpot. |

## Superseded / unverified claims

| claim | status | reason |
|---|---|---|
| Telegram bridge "STAGED" header and `srv.log` run of 2026-09-27 | REPORTED | supplied log, not reproducible; live paths never exercised here |
| Funnel midpoint $160,675–$163,700 | REPORTED | midpoint of two unverified draft estimates, not a job-price average |
| Upload `NobleHubSolanaCompliance.jsx` as originally written (live-capable embed) | superseded | replaced by the simulation-only wrapper; original kept as `.original.jsx` |
