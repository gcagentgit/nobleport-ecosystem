# LM-001 NoblePort Systems Master Application Registry

> **Filing notes (2026-12-12)**
>
> **Evidence tier: REPORTED.** Received as a 3-page PDF export ("Copy of LM-001") with no
> linked evidence. Its own labels (VERIFIED, BUILT, ...) do not set the tier. Checked
> in this project: **HubSpot CRM** connection (read-only queries, 2026-11-30) and
> **GitHub** access (reads and pushes, through 2026-12-12) are **LIVE**;
> **Harvey.ai / NobleHarvey** stays **TARGET**; the other 47 rows are **REPORTED**.
> Four of the six rows the registry calls VERIFIED are REPORTED here.
>
> **Public-repository redaction.** This repository is public. The five rows carrying P0
> security alerts are filed with their names and vulnerability details withheld. The
> unredacted registry was delivered to Michael privately; the PDF is not committed.
>
> **Totals reconcile.** 50 rows; every declared classification count, the header tiles
> and all 36 category counts match the rows. But the 50 rows cover at least 54 systems
> (Stripe / Mercury / Slack is one row, SecureKeyManager is "2 apps", NBPT.sol / NPETF is
> two contracts), and Nano Cloud Evidence Engine is counted three times (v0.4, v0.5, v0.6).
>
> **Labels that break the registry's own definitions:**
> 1. BUILT ("code complete with 100% tests passing"): 4 of 5 rows show no passing test
>    count — PermitStream.ai v0.1 (integration test still to run, TEST_DATA_UNVERIFIED),
>    Nano Cloud v0.4 (gates "drafted"), Cyborg.ai (starter code, maturity 0-1),
>    SecureKeyManager (only "skipped" in triage). Only Construction Law OS (7/7) qualifies.
> 2. PROPOSED ("no backing repo or deployment"): Nano Cloud v0.5 cites 9/9 tests and
>    NobleHub Command Router v4.0 cites 155/155 (self-reported). Both have code.
> 3. VERIFIED ("current production evidence"): Supabase, Asana and Notion cite only
>    Roadmap v2.2; GitHub and nobleport.eth carry no date; HubSpot's evidence is dated
>    July 15, 2026 (150 days old) and its "8 deals, $589K" figure should not be reused.
> 4. Platforms the registry relies on have no row: Airtable (named "source of truth" for
>    15 Warehouse Lane), Hostinger (GitHub OAuth, systemd target), Vercel (the billing
>    block on two rows) and Replit (16 rows run there).
>
> **Launch-gate cross-check** (`core/config/launch-gates.json`): NBPT.sol / NPETF touches
> RED `nbpt_sale` and `tokenized_fractional_ownership`; NoblePort Realty's tokenization
> spec touches `tokenized_fractional_ownership`; KUZO API v2.1 matches `kuzo_swap_execution`
> by name — confirm whether the API includes swap execution. StockInsight shows a
> "dividend yield" figure, and both words are prohibited in public materials.
>
> **Name collisions with filed work:**
> - "Telegram Gateway v3" (STAGED here) vs NobleHub Telegram Bridge v0.2.0 (SIMULATED,
>   `core/sales/telegram.py`) vs the Netlify Stephanie.ai webhook (Telegram-A).
> - "NobleHub" names both the Command Router v4.0 and the Telegram bridge.
> - "Gateway" (a Replit app) vs the MCP gateway (`core/gateway`) vs the
>   nobleport-gateway repository.
> - "PermitStream.ai (v0.1)" vs "Permit Stream Monitor" (Replit) vs the PermitStream.ai
>   agent in `core/gateway`; LM-001's "50 systems" vs `core/gateway`'s "50 modules".
>
> **Filed in this project but absent from LM-001:** the Sales Rep Agent System
> (`core/sales`), the Telegram bridge v0.2.0, the MCP gateway (`core/gateway`), and the
> simulation-only Solana RWA compliance route.
>
> **Machine-readable copy and checker:** `core/registry/lm001.py`,
> `core/registry/data/lm001_registry.public.json`; results in
> `verification/lm001_registry_v1_results.md`.

## Registry (as received; P0 rows redacted)

| ID | System | Category | Registry label | Evidence tier here | Environment | Evidence (as stated) | Next action (as stated) | Source |
|---|---|---|---|---|---|---|---|---|
| LM001-01 | HubSpot CRM | Operational System | VERIFIED | LIVE | Cloud SaaS | Connected as of July 15, 2026; 8 deal records ($589K) | Refresh stale July 2026 pipeline figures | Roadmap v2.2 |
| LM001-02 | Supabase | Operational System | VERIFIED | REPORTED | Cloud SaaS | Verified/Connected in Roadmap v2.2 | Confirm production RLS & backup policy | Roadmap v2.2 |
| LM001-03 | GitHub | Operational System | VERIFIED | LIVE | Cloud SaaS | Verified/Connected; Hostinger OAuth linked | Consolidate repos for LM-009 | Roadmap v2.2 |
| LM001-04 | Asana | Operational System | VERIFIED | REPORTED | Cloud SaaS | Verified/Connected in Roadmap v2.2 | Maintain task sync | Roadmap v2.2 |
| LM001-05 | Notion | Operational System | VERIFIED | REPORTED | Cloud SaaS | Verified/Connected in Roadmap v2.2 | Maintain read-only governance docs | Roadmap v2.2 |
| LM001-06 | nobleport.eth (ENS) | Web3 Identity | VERIFIED | REPORTED | Ethereum ENS | Active ENS domain pointing to primary project IDs | Resolve operations.nobleport.eth routing | System Status Report |
| LM001-07 | NoblePort Broadcast Engine (V3.4-B) | Governance / Audit | SIMULATED | REPORTED | Local Simulator | 83/83 Python & 13/13 contract tests passed (Nov 29, 2026) | Move test keys out of DB; add external checkpoint sink | NoblePort.eth NotebookLM |
| LM001-08 | Stephanie.ai (Executive Router / OS) | Core Agent | STAGED | REPORTED | FastAPI / Local | Router & Voice/Avatar runtime staged; 0/15 checks passed | Complete 15 acceptance checks & voice latency gate | Roadmap v2.2 |
| LM001-09 | Stephanie Nexus | Core Agent | BLOCKED | REPORTED | Replit | Phase 0 5-agent roster drafted (CMD-20261129-0001) | Missing voice token; commit Phase 0 policy manifest | Phase 0 Back-Office Roster |
| LM001-10 | PermitStream.ai (v0.1) | Municipal Intelligence | BUILT | REPORTED | Local Docker | 21-file Next.js 15 + FastAPI + pgvector + Ed25519 repo built | Run full Docker integration test; replace TEST_DATA_UNVERIFIED | NoblePort.eth NotebookLM |
| LM001-11 | GCagent.ai | Construction Ops | STAGED | REPORTED | Local Docker / Spec | Cost/schedule engine built in PermitStream 0.1 | Execute controlled construction pilot (G07) | NoblePort.eth NotebookLM |
| LM001-12 | Construction Law OS (v0.1.0) | Compliance | BUILT | REPORTED | Local Repo | Apache-2.0 MA tracker (142A/254/93A); 7/7 tests pass | Stage & deploy; requires Gate Delta attorney review | Roadmap v2.2 |
| LM001-13 | Nano Cloud Evidence Engine (v0.4) | Governance / Audit | BUILT | REPORTED | Python / FastAPI | server.py with HMAC-SHA256 & G01-G10 gates drafted | Deploy & wire live probes (Vercel/GitHub/VPS) | Nano Cloud v0.4 Doc |
| LM001-14 | Nano Cloud Evidence Engine (v0.5) | Governance / Audit | PROPOSED | REPORTED | Local Offline Reference Core (SQLite / Python) | 9/9 offline security unit tests passed (54 ms): authenticated ingestion, replay prevention (5-min window + nonce), stale packet rejection, source auth, automated G08 rejection, server-side fingerprint validation, invalid signature rejection, ledger tamper & truncation detection | Production gate CLOSED (TEST_MODE); pending FastAPI v0.5 integration, transactional register projection, G01-G10 gate evaluator, G08 human signature verification, external append-only GitHub checkpoints, and Hostinger systemd deployment | Nano Cloud v0.5 Upgrade Spec (Dec 10, 2026) |
| LM001-15 | Cyborg.ai (Policy Gate & Monitor) | Security | BUILT | REPORTED | FastAPI / Postgres 19 | Starter code & PQC PoC built; Habitat Maturity Level 0-1 | Deploy out-of-band Gate/Monitor & SPIFFE/Vault | NoblePort.eth NotebookLM |
| LM001-16 | AuditBeacon | Governance / Audit | SIMULATED | REPORTED | Arbitrum Sepolia / SQL | Testnet deployed; Postgres 19 append-only schema built | Verify runtime enforcement & OCSF logging | System Status Report |
| LM001-17 | NBPT.sol / NPETF (ERC-1400) | Web3 / Tokenization | SIMULATED | REPORTED | Arbitrum Sepolia | Security token partitions initialized on testnet | Out of launch scope; requires counsel gate before mainnet | System Status Report |
| LM001-18 | n8n Workflow Automation | Orchestration | STAGED | REPORTED | Local Docker | Running locally for workflow testing | Migrate to hardened cloud & wrap with Credential Broker | System Status Report |
| LM001-19 | Telegram Gateway v3 | Messaging | STAGED | REPORTED | Staged / Pilot | Listed as Staged/Pilot in Roadmap v2.2 | Complete production acceptance & telemetry | Roadmap v2.2 |
| LM001-20 | Predictive Intelligence Engine (v1.0) | Analytics | STAGED | REPORTED | FastAPI / Postgres | Built and staged for cost/schedule forecasting | Measure predictive alert against live project outcome | Roadmap v2.2 |
| LM001-21 | eSign v2 | Operations | STAGED | REPORTED | Staged / Pilot | Listed as Staged/Pilot in Roadmap v2.2 | Verify signing audit trail | Roadmap v2.2 |
| LM001-22 | Stripe / Mercury / Slack Integrations | Finance / Comms | STAGED | REPORTED | Staged / Pilot | Listed as Staged/Pilot in Roadmap v2.2 | Audit Stripe RAKs & key placement | Roadmap v2.2 |
| LM001-23 | Local LLM / Ollama Runtime | Compute / AI | STAGED | REPORTED | Local Runtime | Listed as Staged/Pilot in Roadmap v2.2 | Benchmark latency & fallback behavior | Roadmap v2.2 |
| LM001-24 | Algorithm Engine v2.0 | Compute Engine | BLOCKED | REPORTED | Packaged (Vercel) | 35/35 tests passed (10k sorted in 2 ms) | Update Vercel team billing to lift suspension | Replit Triage Doc |
| LM001-25 | KUZO API v2.1 | API Service | BLOCKED | REPORTED | Packaged (Vercel) | 50/50 tests passed (100k random in 13.8 ms) | Update Vercel team billing to lift suspension | Replit Triage Doc |
| LM001-26 | Replit app LM001-26 (P0 containment; name withheld) | Finance App (Replit) | BLOCKED | REPORTED | Replit | P0 security containment alert (details withheld from the public repository; see the private registry) | Containment action pending (details withheld) | Replit Triage Doc |
| LM001-27 | Replit app LM001-27 (P0 containment; name withheld) | Finance App (Replit) | BLOCKED | REPORTED | Replit | P0 security containment alert (details withheld from the public repository; see the private registry) | Containment action pending (details withheld) | Replit Triage Doc |
| LM001-28 | Replit app LM001-28 (P0 containment; name withheld) | Finance App (Replit) | BLOCKED | REPORTED | Replit | P0 security containment alert (details withheld from the public repository; see the private registry) | Containment action pending (details withheld) | Replit Triage Doc |
| LM001-29 | Replit app LM001-29 (P0 containment; name withheld) | Finance App (Replit) | BLOCKED | REPORTED | Replit | P0 security containment alert (details withheld from the public repository; see the private registry) | Containment action pending (details withheld) | Replit Triage Doc |
| LM001-30 | Replit app LM001-30 (P0 containment; name withheld) | Web3 App (Replit) | BLOCKED | REPORTED | Replit | P0 security containment alert (details withheld from the public repository; see the private registry) | Containment action pending (details withheld) | Replit Triage Doc |
| LM001-31 | nobleport.io Command Center | Dashboard (Replit) | BLOCKED | REPORTED | Replit (Hold) | P2 sample-data violation | Keep unpublished until backed by live data | Replit Triage Doc |
| LM001-32 | NoblePort Dashboard | Dashboard (Replit) | BLOCKED | REPORTED | Replit (Hold) | P2 sample-data violation; restarts wipe edits | Keep unpublished; add persistent database | Replit Triage Doc |
| LM001-33 | NoblePortTracker | Tracker (Replit) | BLOCKED | REPORTED | Replit (Hold) | P2 sample-data violation | Keep unpublished until backed by live data | Replit Triage Doc |
| LM001-34 | TaskTrackFusion | Tracker (Replit) | BLOCKED | REPORTED | Replit (Hold) | P2 sample-data violation | Keep unpublished until backed by live data | Replit Triage Doc |
| LM001-35 | StockInsight | Analytics (Replit) | BLOCKED | REPORTED | Replit (Hold) | P2 bug: 100x dividend yield calculation error | Fix yield calculation before any release | Replit Triage Doc |
| LM001-36 | OpenAI Python GPT-4 | AI App (Replit) | BLOCKED | REPORTED | Replit (Hold) | P2 failure: missing live Stripe config | Configure live Stripe in Publishing pane | Replit Triage Doc |
| LM001-37 | Gateway | Infrastructure (Replit) | BLOCKED | REPORTED | Replit (Hold) | P2 failure: database schema drift | Check database against latest schema | Replit Triage Doc |
| LM001-38 | Permit Stream Monitor | Monitoring (Replit) | BLOCKED | REPORTED | Replit (Hold) | P2 failure: review timed out | Rerun Permit Stream Monitor security review | Replit Triage Doc |
| LM001-39 | SecureKeyManager (2 apps) | Security (Replit) | BUILT | REPORTED | Replit (Skipped) | Marked correctly skipped in Replit triage | Keep untouched; migrate secrets to HashiCorp Vault | Replit Triage Doc |
| LM001-40 | TreasuryBot | Financial Control | PROPOSED | REPORTED | Architecture Only | 4-tier permission spec; out-of-band signing unbuilt | Out of launch scope; keep financial txns disabled | NoblePort.eth NotebookLM |
| LM001-41 | NoblePort Realty / Capital Properties | Real Estate Ops | PROPOSED | REPORTED | Business Spec | Pitch & Parallel Markets KYC / tokenization spec | Define & verify real estate admin workflows (LM-010) | NoblePort Realty Doc |
| LM001-42 | Harvey.ai / NobleHarvey | Legal Assistance | PROPOSED | TARGET | Architecture Only | Referenced as Harvey.ai in docs; NobleHarvey in V1.0 | Clarify naming & build regulatory risk register (G08) | NoblePort.eth NotebookLM |
| LM001-43 | NobleMonitor | Telemetry | PROPOSED | REPORTED | Unverified (V1.0) | Named in V1.0; no backing repo or telemetry found | Stand up Prometheus/Grafana & OpenTelemetry (G04) | System Status Report |
| LM001-44 | NobleEarth | Geographic Intel | PROPOSED | REPORTED | Unverified (V1.0) | Named in V1.0; no backing repo or spec found | Provide source repo & mapping integration spec | System Status Report |
| LM001-45 | AvatarGPU | Avatar Infra | PROPOSED | REPORTED | Unverified (V1.0) | Named in V1.0; no backing repo or spec found | Provide rendering performance evidence (G06) | System Status Report |
| LM001-46 | CUDAOrchestrator | Compute Mgmt | PROPOSED | REPORTED | Unverified (V1.0) | Named in V1.0; only generic Blackwell deploy guide exists | Provide verified compute utilization evidence | CUDA Blackwell Guide |
| LM001-47 | MDR-5000 | Decision Governance | PROPOSED | REPORTED | Unverified (V1.0) | Named in V1.0; no backing repo or spec found | Establish approval & escalation register | System Status Report |
| LM001-48 | NoblePort Repository | Software Consolidation | PROPOSED | REPORTED | Unverified (V1.0) | Named in V1.0; no consolidated master repo found | Consolidate GitHub & Replit repos (LM-009) | NoblePort.eth NotebookLM |
| LM001-49 | NobleHub Command Router (v4.0) | Orchestration / Governance | PROPOSED | REPORTED | Local / Simulated (TEST_MODE; Production gate CLOSED; Financial execution Disabled) | Reported 155/155 regression tests & 109/109 injected bugs detected (supplied evidence, not independently verified); 40 commands registered (36 blocked, 4 locally answered, 0 externally executed); 27 connections registered (0 verified); 100 AI skills & 20 human roles cataloged | Independent reproduction of 155 tests; implement v4.1 dual security veto (Cyborg.ai + independent policy validator); verify 27 external connections (0% verified), AI skills (0% verified), and explicit human role/recipient ownership (currently 97.5% recipient / 90% ownership inferred) | NoblePort Master Index Addendum (Dec 10, 2026) |
| LM001-50 | Nano Cloud Evidence Engine (v0.6) | Governance / Audit | PROPOSED | REPORTED | Architecture / Spec (TEST_MODE; Production gate CLOSED) | Proposed independent evidence & governance verification layer beneath NobleHub v4.0 and Stephanie.ai, feeding AuditBeacon and NoblePort Brain | Implement v0.6 independent verification gate & append-only checkpoint anchoring (v4.2) before any production promotion | NoblePort Master Index Addendum (Dec 10, 2026) |

## Checker output

50 rows covering at least 54 systems. Declared totals match the rows.

| Label (registry) | Rows |
|---|---|
| VERIFIED | 6 |
| STAGED | 8 |
| BUILT | 5 |
| SIMULATED | 3 |
| BLOCKED | 16 |
| PROPOSED | 12 |

| Evidence tier (this project) | Rows |
|---|---|
| LIVE | 2 |
| STAGED | 0 |
| SIMULATED | 0 |
| TARGET | 1 |
| REPORTED | 47 |

## Findings by rule

**verified_without_date** (5)
- LM001-02 Supabase — no date on the production evidence
- LM001-03 GitHub — no date on the production evidence
- LM001-04 Asana — no date on the production evidence
- LM001-05 Notion — no date on the production evidence
- LM001-06 nobleport.eth (ENS) — no date on the production evidence

**built_not_meeting_definition** (4)
- LM001-10 PermitStream.ai (v0.1) — BUILT means code complete with 100% tests passing; evidence shows no passing test count
- LM001-13 Nano Cloud Evidence Engine (v0.4) — BUILT means code complete with 100% tests passing; evidence shows no passing test count
- LM001-15 Cyborg.ai (Policy Gate & Monitor) — BUILT means code complete with 100% tests passing; evidence shows no passing test count
- LM001-39 SecureKeyManager (2 apps) — BUILT means code complete with 100% tests passing; evidence shows no passing test count

**launch_gate_red_scope** (4)
- LM001-17 NBPT.sol / NPETF (ERC-1400) — touches RED gate 'nbpt_sale'; must stay out of launch scope
- LM001-17 NBPT.sol / NPETF (ERC-1400) — touches RED gate 'tokenized_fractional_ownership'; must stay out of launch scope
- LM001-25 KUZO API v2.1 — touches RED gate 'kuzo_swap_execution'; must stay out of launch scope
- LM001-41 NoblePort Realty / Capital Properties — touches RED gate 'tokenized_fractional_ownership'; must stay out of launch scope

**row_counts_multiple_systems** (3)
- LM001-17 NBPT.sol / NPETF (ERC-1400) — one row covers 2 systems
- LM001-22 Stripe / Mercury / Slack Integrations — one row covers 3 systems
- LM001-39 SecureKeyManager (2 apps) — one row covers 2 systems

**verified_by_document_citation** (3)
- LM001-02 Supabase — evidence cites a document, not current production evidence
- LM001-04 Asana — evidence cites a document, not current production evidence
- LM001-05 Notion — evidence cites a document, not current production evidence

**versions_counted_separately** (3)
- LM001-13 Nano Cloud Evidence Engine (v0.4) — 'Nano Cloud Evidence Engine' appears 3 times
- LM001-14 Nano Cloud Evidence Engine (v0.5) — 'Nano Cloud Evidence Engine' appears 3 times
- LM001-50 Nano Cloud Evidence Engine (v0.6) — 'Nano Cloud Evidence Engine' appears 3 times

**proposed_has_tests** (2)
- LM001-14 Nano Cloud Evidence Engine (v0.5) — PROPOSED means no backing repo; evidence cites test runs 9/9
- LM001-49 NobleHub Command Router (v4.0) — PROPOSED means no backing repo; evidence cites test runs 155/155

**prohibited_term_in_product** (1)
- LM001-35 StockInsight — launch-gates prohibited term(s) ['dividend', 'yield']; keep unpublished

**self_reported_tests** (1)
- LM001-49 NobleHub Command Router (v4.0) — test results supplied, not independently reproduced

**verified_evidence_stale** (1)
- LM001-01 HubSpot CRM — latest evidence 2026-07-15 is 150 days old

**zero_acceptance_checks** (1)
- LM001-08 Stephanie.ai (Executive Router / OS) — no acceptance checks passed yet


## Registry's own reference text

- **VERIFIED**: Demonstrated live capability with current production evidence
- **STAGED**: Code or pilot exists without full production acceptance
- **BUILT**: Code complete with 100% tests passing; awaiting staging
- **SIMULATED**: Validated in testnet/simulated environment; not mainnet
- **BLOCKED**: Security alert, containment, billing, or review blocker active
- **PROPOSED**: Approved architecture/spec; no backing repo or deployment
- **Governance invariant**: Missing evidence, conflicting decisions, or unverified validators must block execution
- **Architectural flow**: Stephanie routes -> NobleHub dispatches -> Cyborg protects -> Nano Cloud verifies -> AuditBeacon anchors
