# NobleHub Telegram Bridge v0.1.0 — filed source

> **Filing notes (2026-11-30)**
>
> **Evidence tier: SIMULATED** for the bridge code — extracted from the uploaded
> `noblehub-telegram-bridge.tgz` into an empty folder and run here: `node test.js`
> → 9 of 9 passed; local webhook smoke test with a secret and no tokens →
> `/health` 200, bad secret 401, good secret 200, unknown route 404, a
> "wire the deposit" message classified `payment` and held for human review.
> **TARGET** for everything the code only promises: Telegram round-trip,
> HubSpot contact/note writes, Airtable mirror, Steph.ai drafting. None ran
> (no tokens were supplied or used). The file header's own "STAGED" label does
> not set the tier. `srv.log` (one run on 2026-09-27) is **REPORTED**: a log
> file is not reproducible evidence.
>
> **Relation to the known build.** `netlify/functions/telegram-webhook.js`
> (Stephanie.ai Telegram webhook, routed through the MCP gateway, danger-word
> screened, disclaimer attached) is a different design, not an older version.
> Label them **Telegram-A** (Netlify, gateway-routed) and **Telegram-B** (this
> bridge, HubSpot-direct). Neither supersedes the other yet.
>
> **Inconsistencies / gaps to resolve before any live connection:**
> 1. The bridge bypasses the MCP governance gate: it has its own three-item
>    human-gate set (payment, contract, safety) and no prohibited-claim screen,
>    while launch-gates.json makes `stephanie_ai_routing` GO only with proper
>    disclaimers. The `/start` reply introduces "Stephanie" with no disclaimer.
> 2. `TEST_MODE=false` lets it create HubSpot contacts and notes autonomously.
>    Under the Sales Rep Agent System policy, lead capture is autonomous but
>    the auto-reply to the customer is an outbound send and should be
>    human-gated or template-locked. Replies here go out automatically.
> 3. Account identifiers are hard-coded as defaults (HubSpot owner id,
>    sandbox contact id, bot handle). Not secrets, but account-specific and
>    now in a public repository.
> 4. Zero npm dependencies and no lockfile: fine, but `set-webhook.js` is a
>    live mutation (registers the webhook, drops pending updates) and must
>    only be run by Michael.
> 5. Intake overlap: Telegram leads should land in the unified sales intake
>    (`core/sales`, channel `telegram` → source `phone`), not a separate path.
>
> **Connection status: NOT CONNECTED.** Connecting requires a BotFather token,
> a webhook secret, a public URL and a HubSpot private-app token, all stored
> as secrets, never committed. Michael decides; nothing was registered or sent.

Original contents below are as uploaded (README was not part of the archive).

## Files

| file | purpose |
|---|---|
| `server.js` | zero-dependency Node 18+ webhook server: verify secret → classify intent → gate → HubSpot → Airtable → optional Steph.ai → reply |
| `test.js` | offline unit tests (`node test.js`) |
| `set-webhook.js` | registers the Telegram webhook (live mutation, run by a human only) |
| `.env.example` | required environment (tokens blank) |
| `package.json` | scripts: start / test / webhook |
| `srv.log` | one supplied run log from 2026-09-27 (REPORTED) |
