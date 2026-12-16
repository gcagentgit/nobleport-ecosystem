import assert from "node:assert/strict";
import { renderToStaticMarkup } from "react-dom/server";
import Page, { SIMULATION_ONLY, SIMULATION_NOTICE, isBlockedControl } from "./pages/NobleHubSolanaCompliance.jsx";

let n = 0; const t = (name, fn) => { fn(); n++; console.log("✓", name); };
const html = renderToStaticMarkup(<Page />);

t("simulation flag is a constant true", () => assert.equal(SIMULATION_ONLY, true));
t("banner renders outside the dashboard, before it", () => {
  assert.match(html, /data-testid="simulation-banner"/);
  assert.ok(html.indexOf("simulation-banner") < html.indexOf('data-testid="dashboard"'));
  assert.ok(html.includes("SIMULATION"));
  assert.ok(html.includes("not an offer") || html.includes("is an offer to buy"));
});
t("wrapper is marked data-simulation", () => assert.match(html, /<section data-simulation="true"/));
t("dashboard receives forced simulation props", () => {
  const raw = html.match(/data-props="([^"]*)"/)[1].replace(/&quot;/g, '"');
  const p = JSON.parse(raw);
  assert.equal(p.mode, "simulation");
  assert.equal(p.simulation, true);
  assert.equal(p.readOnly, true);
  assert.equal(p.dataSource, "mock");
  assert.equal(p.allowWallet, false);
  assert.equal(p.allowTransactions, false);
  assert.equal(p.embedded, true);
  assert.match(p.title, /Simulation/);
});
t("live-action controls are blocked", () => {
  for (const label of ["Connect Wallet", "Sign", "Buy tokens", "Mint", "Transfer", "Swap", "Invest now", "Redeem", "Submit transaction"])
    assert.equal(isBlockedControl(label), true, label);
  assert.equal(isBlockedControl("", "connect-wallet"), true);
});
t("read-only controls are not blocked", () => {
  for (const label of ["View holdings", "Export report", "Filter", "Next page", "Design review"])
    assert.equal(isBlockedControl(label), false, label);
});
t("notice avoids prohibited claims", () => {
  for (const w of ["guaranteed returns", "yield", "dividend", "passive income", "risk-free", "SEC-compliant", "staking rewards"])
    assert.ok(!SIMULATION_NOTICE.toLowerCase().includes(w.toLowerCase()), w);
});
console.log(`\n${n} of ${n} passed`);
