# NobleHub Telegram Bridge v0.2.0 — verification results

**Executed locally on 2026-11-30**, Python 3.11, pydantic 2.9.2, SQLite
(standard library), no network, no tokens. Tier: **SIMULATED**.

## Tests

- `core/sales/tests/test_telegram.py` + `test_store.py`: 27 of 27 passed.
- Full `core/sales` + `core/gateway` run: 234 of 234 passed.

Invariants covered:

| invariant | test |
|---|---|
| Nothing reaches the customer unsigned except fixed start / stop / safety texts | `test_new_telegram_message_becomes_a_lead_and_nothing_is_sent_to_the_customer` |
| AUTO_ACK sends only the fixed text | `test_auto_ack_sends_only_the_fixed_template` |
| Life-safety notice never waits | `test_safety_notice_goes_out_immediately_even_without_auto_ack` |
| Silence is never approval | `test_silence_is_never_approval` |
| AI actors cannot approve | `test_ai_actors_cannot_approve` |
| Only the configured admin chat + user can approve | `test_only_the_configured_admin_user_in_the_admin_chat_can_approve` |
| Missing secret fails closed | `test_bridge_refuses_to_start_without_secret`, HTTP 401s |
| Prohibited claim in a template refuses start; in an approved body is blocked | `test_template_with_prohibited_claim_refuses_start`, `test_prohibited_claim_in_an_approved_body_is_blocked_by_the_gate` |
| Opt-out cancels parked sends | `test_stop_opts_out_and_cancels_parked_sends` |
| Redelivery processed once; failure retried | `test_redelivered_update_is_processed_once`, `test_http_webhook_end_to_end` |
| Restart keeps leads and the approval queue | `test_restart_restores_leads_and_the_approval_queue` |
| Ledger: edits and deletions caught; truncation and rewritten tail caught against the anchor | `test_store.py` (6) |

## Mutation check: 6 of 6 caught

| injected bug | result |
|---|---|
| acknowledgement sent with AUTO_ACK off | caught |
| AI actors allowed to approve | caught |
| webhook accepts a missing secret | caught |
| safety notice skipped | caught |
| anchor ignored by `verify_chain` | caught |
| opt-out leaves parked sends live | caught |

## Process smoke test (real server, `python -m core.sales.telegram`)

| step | result |
|---|---|
| start without `TELEGRAM_WEBHOOK_SECRET` | refused to start |
| `GET /health` | `{"ok": true, "version": "0.2.0", "test_mode": true, "auto_ack": false, ...}` |
| webhook without secret | 401 |
| "Need a quote for a roof in Newburyport, jane@example.com" | 200; lead created: channel telegram, source phone, stage assigned, rep_michael, score 35, Newburyport, MA; one reply parked; admin alert logged |
| same update id again | 200, logged as duplicate, no second lead |
| SQLite afterwards | 1 opportunity, 1 parked action, 1 ledger row, 1 processed update |

## Defect found and fixed during the build

`lead_router` disqualified any lead without an email or phone. A Telegram
lead is reachable in the chat it opened, so it now counts as contactable.

## Not verified (TARGET)

Telegram Bot API calls, webhook registration, HubSpot writes with
`TEST_MODE=false`, and HubSpot's acceptance of `CUSTOM_CHANNEL_CONVERSATION`
for Telegram communications.
