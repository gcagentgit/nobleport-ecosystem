# NoblePort Production Ecosystem
## AI-Assisted Construction Operating Layer

### System Profile

NoblePort Systems is an AI-assisted construction and real estate operating layer
providing intake, estimating, permit preparation, compliance routing, audit
logging, and human-gated execution.

**Canonical Reference:** April 2026 Whitepaper
**Audit Ref:** TA-2026-05-23 — Deep Truth Audit

---

## Operational Status

| Component | Classification | Status |
|-----------|---------------|--------|
| Construction Ingress API | LIVE (95%) | Property attribute parsing pipelines |
| Scope & Estimate Support | LIVE | Baseline project brief generation |
| Job & AWO Tracking | LIVE | Postgres write-ahead log operations |
| Invoice Workflow Support | LIVE | Billing state management and ledger emission |
| Human Approval Routing | LIVE | Manual sign-off on all high-risk events |
| Stephanie.ai Orchestrator | STAGED (81%) | Multi-agent state manager in dev containers |
| GCagent.ai Compliance | STAGED (44%) | Municipal regulation text-matching routines |
| PermitStream.ai Review | STAGED (38%) | Document parsing schemas; awaiting API validation |
| Cyborg.ai Identity Layer | STAGED (28%) | ERC-3643 / identity token scaffolding |
| KUZO Swap Policy Engine | STAGED / READ-ONLY | Simulated quotes only; on-chain execution disabled |
| NBPT Token Contracts | STAGED | Contract framework validated; mainnet pending |

## Tokenomics (NBPT)

- **Total Supply:** 100,000,000 NBPT (Fixed)
- **Standard:** ERC-3643 (T-REX) security token
- **Compliance:** Human-gated mint/burn, identity-verified transfers
- **Status:** Mainnet deployment pending

## AI Operating Layer

### Steph Email Engine (v0.1.0)
Stephanie.ai's inbox layer for Michael, delivered in two directories:

| Directory | What it is | Stack | Tests |
|---|---|---|---|
| `steph-email/` | The delivered **Steph_Email_Engine_v0.1.0** pilot build: multi-IMAP ingestion with IDLE, construction urgency rules, expected-email watches, spam review, private authenticated dashboard, Twilio SMS, Telnyx voice with an approved ElevenLabs voice option, reversible cleanup review. Setup and VPS deployment in `steph-email/README.md` and `steph-email/docs/`. | Flask, IMAPClient, YAML config | 71 passing |
| `steph-email-engine/` | The extended build from the follow-up session: mailbox adapters with send/reply, 0-100 urgency scoring with reasons, two-way expected-reply tracking with drafted follow-ups, a rendered morning brief (markdown, spoken script, SMS), Twilio SMS and calls with ElevenLabs synthesised directly, originals-preserving cleanup, REST API and CLI. | FastAPI, imaplib, env config | 97 passing |

Both install a Python package named `steph_email`, so use a separate virtualenv
for each. Live activation of either still needs mailbox authorization,
notification credentials and a verified voice playback; nothing in this
repository has sent an SMS, placed a call or touched a live mailbox.

### Stephanie.ai — Core Orchestrator
- Multi-agent construction workflow coordinator
- Human-gated approval routing for all financial and legal actions
- Constitutional governance framework

### Stephanie.ai Voice — `stephanie-ai/`
- Voice generation + telephony layer (FastAPI backend, CustomTkinter desktop client)
- ElevenLabs-style synthesis features and Twilio-style telephony features
- Compliance-screened against `core/config/launch-gates.json`; LIVE outbound is human-gated
- Truth-labelled: STAGED local synthesis until ElevenLabs / Twilio credentials are configured
- See [`stephanie-ai/README.md`](stephanie-ai/README.md)

### Specialized Agents
- **GCagent.ai:** Compliance monitoring and municipal regulation matching
- **PermitStream.ai:** Permit document parsing and review pipeline
- **CyBorg.ai:** Identity verification and security monitoring

## Sales Rep Agent System (100 Salespeople)

`core/sales/` turns the sub-agent pattern into a sales force: each rep
(`rep_id`) gets ten AI sub-agents — lead_router, followup_agent,
outreach_agent, meeting_prep, account_research, pipeline_analyst,
estimate_agent, call_recap_agent, sales_coach, compliance_data_agent — and
management gets one Sales Orchestrator above them. HubSpot is the CRM source
of truth; social, phone, website, email and referral leads share one intake.

Loop: lead → dedupe → qualify → assign → immediate response → appointment →
scope/estimate → follow-up → contract/deposit → production handoff →
closed won/lost → rep learning loop.

Agents are autonomous for research, monitoring, prioritization and drafting,
and **human-gated** (signature required, parked at the governance gate) for
outbound communications, final pricing/estimates, contractual commitments and
material CRM changes. See `core/sales/README.md`.

## Architecture

```
[ PUBLIC / INVESTOR ENTRYPOINT ]
              |
   +----------+----------+
   v                      v
 LIVE OPERATIONAL     STAGED / SIMULATED
 - Construction       - Stephanie Orchestrator
 - Scope & Estimate   - GCagent & PermitStream
 - AWO & Invoices     - KUZO Read-Only Engine
 - Human-Gate Router  - NBPT Framework
```

## MailHub — every mailbox in one place

`nobleport-mailhub/` connects Gmail, Microsoft 365, Yahoo, iCloud, Zoho,
GoDaddy and any IMAP/SMTP account into one local inbox (Python 3.11+, SQLite,
FastAPI, systemd). Auto-tags permits, bids, invoices, closings and leases.
See [nobleport-mailhub/README.md](nobleport-mailhub/README.md).

## Multi-Chain Integration

- **Primary:** Ethereum (ERC-3643 security tokens)
- **Payment Rail:** Solana (USDC settlement only)
- **Storage:** IPFS + Arweave (document anchoring)

## NoblePort.eth ENS Gateway

`nobleport.eth` is the decentralized front door: a federated namespace where every product is a subname
(`stephanie.`, `gcagent.`, `permitstream.`, `cyborg.`, `pay.`, `token.`, `treasury.`, `escrow.`, `docs.`, `dao.`, `verify.`).
The resolver service lives in the `nobleport-gateway` repo and reads the namespace through a pool of public RPC
endpoints, routing to content through several independent IPFS/ENS gateways. It is read-only: record changes are
prepared as Safe calldata and executed only through L3/L4 human approval.

| Artifact | Purpose |
|---|---|
| `docs/ENS_GATEWAY.md` | Architecture, surfaces, governance flow |
| `scripts/ens-records.json` | Declared record set + evidence tier per name (not live state) |
| `scripts/ens-drift-check.js` | Read-only on-chain vs declared diff; prints resolver calldata, sends nothing |
| `scripts/verify-ens-solana.js` | Read-only check of the Solana (coinType 501) record |

Status: **Simulation-Validated**. Subnames are not yet created on-chain; the root contenthash is unset until a build is pinned and approved.

## Property Registry, Ledger Sandbox, Land Program

| Artifact | Tier | What it is |
|---|---|---|
| `contracts/src/property/PropertyRegistry.sol` | Simulation-Validated | Identity-gated ERC-1155 fractional property interests. Dependency-free, wired to the existing `IIdentityRegistry` / `ICompliance`. Register (agent) → attest (distinct verifier) → issue to verified custody → gated transfers. `cd contracts && npm run test:offline` (6 tests; compiles with solc-js when the compiler download host is blocked). |
| `dashboards/ledger-sandbox.html` | Simulation-Validated | Browser-only block ledger and analytics that replays the registry lifecycle, including rejections by the identity gate. Optional read-only inspection of a testnet deployment. Labelled SIMULATION throughout. |
| `dashboards/land-program.html` | Roadmap | Framework page for a tokenized undeveloped-land program: thesis, target categories, mechanics, and the launch gates that must clear first. No offering language, no holdings, no return figures. |
| `tokenomics/NBPT_Utility_Architecture.md` | Roadmap | Fee medium, performance-bond escrow, and proposed governance, written to the `danger_words` rule. |

Tokenized fractional ownership is **BLOCKED** under `core/config/launch-gates.json` until securities counsel clears it. The deploy script refuses mainnet.

## Email Engine (QR invites)

The gateway repo also carries the ecosystem's transactional email engine: an SMTP outbox with retries and
delivery events, QR-code invitations whose code is a single-use HTTPS activation link, consent tracking
with one-click unsubscribe, and standard mail-client autoconfiguration (Mozilla autoconfig, Apple profile)
for the day NoblePort hosts mailboxes. See `nobleport-gateway/docs/EMAIL_ENGINE.md`. It does not, and cannot,
reconfigure or forward a recipient's existing Gmail/Outlook mail; activation only verifies the address.

## Quick Start

```bash
git clone https://github.com/GCagent/nobleport-ecosystem
cd nobleport-ecosystem
python3 -m http.server 8000
# Open http://localhost:8000
```

## Security & Compliance

- **ERC-3643:** Identity-gated transfer restrictions
- **zkSBT:** Zero-knowledge accredited investor verification
- **Multi-sig:** Gnosis Safe treasury management
- **Human Gate:** All treasury/securities actions require manual approval
- **Autonomous Treasury Actions:** BLOCKED (hard-coded restriction)
- **Autonomous Securities Operations:** BLOCKED (human multi-sig required)

## Key Addresses

- **Ethereum Wallet:** `0xc59e66BB2b6E19699F82A72a1569821cb1711504`
- **Solana Rail:** `6fbr88Qmc1LSh5XATjcaGzvVnq1H7QmB57wAyxrKMXas`
- **NBPT Contract:** `0x3778E67655Ec26D6bC8294C6F7a1e754AFD2C91C`
- **ENS:** `nobleport.eth`

---

## API Reference

### Just getting started?

Check out the [development quickstart](https://docs.stripe.com/get-started/development-environment.md) guide.

### Not a developer?

Use Stripe's [no-code options](https://docs.stripe.com/payments/no-code.md) or apps from [our partners](https://stripe.partners/) to get started with Stripe and to do more with your Stripe account — no code required.

### Base URL

```plaintext
https://api.stripe.com
```

The Stripe API is organized around [REST](http://en.wikipedia.org/wiki/Representational_State_Transfer). Our API has predictable resource-oriented URLs, accepts [form-encoded](https://en.wikipedia.org/wiki/POST_\(HTTP\)#Use_for_submitting_web_forms) request bodies, returns [JSON-encoded](http://www.json.org/) responses, and uses standard HTTP response codes, authentication, and verbs.

You can use the Stripe API in [sandboxes](https://docs.stripe.com/sandboxes.md) without affecting your live data or interacting with banking networks. The API key you use to [authenticate](https://docs.stripe.com/api/authentication.md) the request determines whether the request runs in live mode or in a sandbox. Sandboxes support all v2 APIs. Test mode sandboxes support some [v2 APIs](https://docs.stripe.com/testing-use-cases.md#compare).

The Stripe API doesn't support bulk updates. You can work on only one object per request.

The Stripe API differs for every account as we release new [versions](https://docs.stripe.com/api/versioning.md) and tailor functionality.

### NoblePort Stripe Account

| Field | Value |
|---|---|
| **Account** | Nobleport Construction LLC |
| **Account ID** | `acct_1PlvB3ILYKNQuMMs` |
| **Mode** | Live |
| **Payout Destination** | Mercury (Choice Bank) ••••9888 · routing `091311229` |
| **Payout Schedule** | Automatic · Daily |
| **Dashboard** | [dashboard.stripe.com](https://dashboard.stripe.com/acct_1PlvB3ILYKNQuMMs/dashboard) |

---

**Contact:** nobleport.eth
