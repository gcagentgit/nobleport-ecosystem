// Offline tests — no network, no tokens. Run: node test.js
import assert from "node:assert/strict";
import { classify, extractContact, handleUpdate } from "./server.js";

let n = 0;
const t = async (name, fn) => { await fn(); n++; console.log("✓", name); };

await t("roof + estimate intents", () => {
  const c = classify("Need an estimate for a roof leak in Newburyport");
  assert.deepEqual(c.intents.sort(), ["estimate", "roof"]);
  assert.equal(c.requiresApproval, false);
});
await t("payment is human-gated", () => {
  const c = classify("Can I send the deposit by Zelle?");
  assert.equal(c.requiresApproval, true);
  assert.ok(c.gated.includes("payment"));
});
await t("contract/93A is human-gated", () => {
  assert.equal(classify("I'm sending a 93A demand letter").requiresApproval, true);
});
await t("safety is gated", () => {
  assert.ok(classify("ceiling collapse, water everywhere").gated.includes("safety"));
});
await t("general fallback", () => {
  assert.deepEqual(classify("hello").intents, ["general"]);
});
await t("extract email + phone", () => {
  const c = extractContact("reach me at jane.doe@example.com or (978) 555-0123");
  assert.equal(c.email, "jane.doe@example.com");
  assert.equal(c.phone, "(978) 555-0123");
});
await t("handler runs offline in TEST_MODE, routes to sandbox contact", async () => {
  const out = await handleUpdate({
    message: { chat: { id: 1 }, from: { id: 9, username: "tester" }, text: "Roof estimate please, jane@x.com" },
  });
  assert.equal(out.steps.contact.id, "521485778630");
  assert.equal(out.steps.contact.mode, "test");
  assert.match(out.reply, /estimate|roof/i);
});
await t("gated message gets hold reply, not Steph draft", async () => {
  const out = await handleUpdate({
    message: { chat: { id: 1 }, from: { id: 9 }, text: "Refund my deposit" },
  });
  assert.match(out.reply, /review by a NoblePort team member/);
});
await t("non-text updates ignored", async () => {
  assert.deepEqual(await handleUpdate({ message: { chat: { id: 1 } } }), { ignored: true });
});
console.log(`\n${n} passed`);
