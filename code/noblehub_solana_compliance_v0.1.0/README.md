# NobleHub Solana RWA Compliance route — v0.1.0, simulation only

> **Filing notes (2026-11-30)**
>
> **Evidence tier: SIMULATED** for the updated route wrapper
> (`NobleHubSolanaCompliance.jsx`): rendered here against a stub dashboard,
> 7 of 7 checks passed, and a mutation check caught 4 of 4 injected bugs.
> **REPORTED** for `SolanaComplianceDashboard.jsx` and `styles.css`: the
> upload imports them but neither was supplied, and neither exists in
> nobleport-ecosystem or nobleport-gateway. Nothing about the dashboard's own
> behaviour is verified.
>
> **Why simulation only.** Tokenized real-world assets fall under the RED
> launch gate `tokenized_fractional_ownership` in `core/config/launch-gates.json`;
> `tokenized_real_estate` is also NY geo-blocked. The page therefore has no
> live mode and no switch for one.
>
> **What the wrapper enforces by itself** (does not rely on the dashboard):
> 1. A simulation banner rendered outside and above the dashboard on every render.
> 2. Forced props: `mode="simulation"`, `simulation`, `readOnly`,
>    `dataSource="mock"`, `allowWallet={false}`, `allowTransactions={false}`,
>    title suffixed "(Simulation)".
> 3. A capture-phase click guard that blocks any button or link whose label
>    or `data-action` names connect / wallet / sign / approve / send / buy /
>    sell / mint / burn / transfer / swap / purchase / invest / stake /
>    redeem / withdraw / deposit / submit transaction / execute, plus a
>    capture-phase submit guard on every form inside the page.
>
> **What it cannot enforce.** Whether the dashboard honours the props, what
> data it fetches, or a wallet adapter it may load on mount. Those need the
> dashboard source. The click guard is defense in depth, not a substitute.
>
> **Route path.** `/governance/solana-compliance` as in the upload. The
> NobleHub app this mounts in was not identified; nobleport-gateway uses
> TypeScript pages and has no `styles.css`, so it is not that app as-is.

## Files

| file | what it is |
|---|---|
| `NobleHubSolanaCompliance.jsx` | updated route, simulation only |
| `NobleHubSolanaCompliance.original.jsx` | the upload, as received |
| `check.jsx` | render + guard checks (7) |
| `SolanaComplianceDashboard.stub.jsx` | stub used by the check; echoes props, not the real dashboard |

## Run the check

From a scratch folder with `pages/`, `components/` (the stub) and an empty
`styles.css`, using the nobleport-gateway `node_modules` for React and esbuild:

```
esbuild check.jsx --bundle --platform=node --format=cjs --jsx=automatic --loader:.css=empty --outfile=out/check.cjs
node out/check.cjs
```
