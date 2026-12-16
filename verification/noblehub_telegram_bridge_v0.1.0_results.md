# NobleHub Telegram Bridge v0.1.0 — verification results

**Executed locally on 2026-11-30**, Node v22.23.5, in an empty extraction folder,
with no environment tokens (`env -i`). Tier for these results: **SIMULATED**.

## Unit tests (`node test.js`)

9 of 9 passed:

- roof + estimate intents
- payment is human-gated
- contract/93A is human-gated
- safety is gated
- general fallback
- extract email + phone
- handler runs offline in TEST_MODE, routes to sandbox contact
- gated message gets hold reply, not Steph draft
- non-text updates ignored

## Webhook smoke test (server on :8099, `TELEGRAM_WEBHOOK_SECRET` set, no tokens)

| request | result |
|---|---|
| `GET /health` | `{"ok":true,"testMode":true}` |
| `POST /telegram/webhook` without secret header | 401 |
| `POST /telegram/webhook` with secret, "Can I wire the deposit?" | 200; classified `payment`, `requiresApproval: true`; HubSpot note skipped (no token); hold reply selected |
| `GET /nope` | 404 |

## Not verified (TARGET)

Telegram send, HubSpot writes, Airtable mirror, Steph.ai endpoint, webhook
registration. No tokens were supplied and none were used. No message was sent
to any customer or chat.

## Comparison with known build

`netlify/functions/telegram-webhook.js` (Telegram-A) routes through the MCP
gateway and screens danger words; this bridge (Telegram-B) does neither. See
the filing notes in `code/noblehub_telegram_bridge_v0.1.0/README.md`.
