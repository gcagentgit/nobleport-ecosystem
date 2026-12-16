# NobleHub Solana RWA Compliance route v0.1.0 — verification results

**Executed locally on 2026-11-30**, Node v22.23.5, React 19.2.1 (server
render), esbuild from nobleport-gateway. Tier: **SIMULATED**. The real
dashboard was not supplied; a stub that echoes its props stood in.

## Checks: 7 of 7 passed

- simulation flag is a constant true
- banner renders outside the dashboard, before it
- wrapper is marked data-simulation
- dashboard receives forced simulation props
- live-action controls are blocked (connect wallet, sign, buy, mint, transfer, swap, invest, redeem, submit transaction, data-action connect-wallet)
- read-only controls are not blocked (view holdings, export report, filter, next page, design review)
- notice avoids prohibited claims from launch-gates.json

## Mutation check: 4 of 4 caught

| injected bug | result |
|---|---|
| banner test id removed | caught |
| `allowWallet` set true | caught |
| `sign` removed from the blocked-action list | caught |
| `SIMULATION_ONLY` set false | caught |

## Not verified (TARGET / REPORTED)

The dashboard component, its data source, any wallet adapter it loads, and
browser click/submit behaviour in a real DOM (the guard's predicate was
tested; event dispatch was not).
