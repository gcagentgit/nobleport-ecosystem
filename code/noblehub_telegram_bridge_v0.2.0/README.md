# NobleHub Telegram Bridge v0.2.0 — Telegram to leads

> **Filing notes (2026-11-30)**
>
> **Evidence tier: SIMULATED.** Built and run in this session: 27 new tests
> (bridge 21, ledger 6) inside a 234-test run of `core/sales` + `core/gateway`,
> all passing; a mutation check caught 6 of 6 injected bugs; the real server
> process was started from its environment and exercised over HTTP. No
> Telegram, HubSpot or Airtable call was made; those paths stay **TARGET**.
>
> **Supersedes v0.1.0** (`code/noblehub_telegram_bridge_v0.1.0/`, Node). v0.1.0
> wrote to HubSpot directly and auto-replied. v0.2.0 closes the five gaps
> recorded in v0.1.0's filing notes:
>
> | v0.1.0 gap | v0.2.0 |
> |---|---|
> | Separate lead path | Every message enters the Sales Rep Agent System (`core/sales`): dedupe, score, CRM capture, rep assignment, next action, same pipeline as web, phone, email, social and referral. |
> | Auto-replies not gated | The first reply is drafted by outreach_agent and **parked**. Michael approves in Telegram with `/approve <id>`; the signed action then passes the governance gate before it is sent. |
> | No prohibited-claim screen, no disclaimer | Fixed texts are screened against `launch-gates.json` at start (refuses to start on a match); `/start` carries the approved Stephanie.ai description and human-review line; approved bodies are screened again at the gate. |
> | Hard-coded account ids | Defaults removed from code; all ids come from the environment. (`HUBSPOT_OWNER_ID` appears only in `.env.example`.) |
> | Open webhook when no secret | Secret required; constant-time compare; no secret = refuses to start. |
>
> **Policy decisions that need Michael** (defaults are the conservative choice):
> 1. `AUTO_ACK` — default **false**, so a customer gets no reply until you
>    approve one. Setting it true sends one fixed acknowledgement at once
>    ("logged; a team member will follow up; nothing here is a quote, schedule
>    commitment or contract"). This is an outbound message without a
>    signature; your rule says those are human-gated, so it stays off unless
>    you say otherwise.
> 2. Telegram approval as a signature — `/approve` from your configured chat
>    *and* user id is recorded as `tg:<user>:<message>:<date>`. Confirm this
>    counts as your signature for outbound replies. It is not adequate for
>    pricing or contracts; those should still be signed elsewhere.
>
> **Always sent without a signature** (fixed text): `/start` welcome, `/stop`
> confirmation, and the life-safety notice ("call 911"), which never waits.

## Flow

```
Telegram -> POST /telegram/webhook (secret) -> seen? -> hash-chained inbound ledger
  /start -> welcome         /stop -> do-not-contact, parked sends rejected, confirmation
  admin chat+user -> /pending /approve <id> /reject <id> [reason] /funnel
  group chat / unknown command -> ignored, no lead
  text -> classify (payment, contract, safety = human review)
       -> safety: 911 notice now
       -> new chat: RawLead(channel=telegram) -> intake -> lead_router (score, capture, assign)
          known chat: inbound touch + CRM note on the same opportunity
       -> orchestrator.run -> outreach_agent drafts reply -> PARKED
       -> admin alert with /approve commands; state saved to SQLite; update marked processed
```

A failed update is not marked processed, so Telegram's retry is handled;
a redelivered update id is ignored. `GET /health` reports version, modes and
the ledger head (record that head somewhere outside the database: it is the
anchor that makes truncation or a rewritten tail detectable).

## Run

```
cp code/noblehub_telegram_bridge_v0.2.0/.env.example .env   # fill in, keep out of git
python -m core.sales.telegram                                # from the repo root
```

Register the webhook with Telegram's `setWebhook` (url `<PUBLIC_URL>/telegram/webhook`,
`secret_token` = `TELEGRAM_WEBHOOK_SECRET`). That call changes the live bot:
Michael runs it, not an agent.

## Code

| file | role |
|---|---|
| `core/sales/telegram.py` | bridge, classification, fixed templates, admin commands, HTTP server |
| `core/sales/store.py` | SQLite state + hash-chained inbound ledger with external-anchor check |
| `core/sales/tests/test_telegram.py`, `test_store.py` | 27 tests |
| changes in `models.py`, `agents.py`, `intake.py`, `orchestrator.py`, `approvals.py`, `gating.py`, `crm.py` | Telegram reply channel, Telegram dedupe, sender hook for approved replies, AI actors barred from approving, gate screens message bodies |
