// NobleHub Telegram Bridge — @B44_39BC96FCD43E03B9_BOT
// Zero-dependency Node 18+ webhook server.
// Flow: Telegram update -> verify secret -> classify intent -> governance gate
//       -> HubSpot contact/note -> Airtable mirror -> Steph.ai (optional) -> reply
//
// Status per Canonical Evidence Standard: STAGED (code written + unit-tested locally).
// Not "verified live" until a real Telegram round-trip is logged.

import http from "node:http";

const env = (k, d) => process.env[k] ?? d;
const CFG = {
  port: Number(env("PORT", 8080)),
  botToken: env("TELEGRAM_BOT_TOKEN"),
  webhookSecret: env("TELEGRAM_WEBHOOK_SECRET"),
  hubspotToken: env("HUBSPOT_TOKEN"),
  hubspotOwnerId: env("HUBSPOT_OWNER_ID", "80881927"),
  testMode: env("TEST_MODE", "true") === "true",
  testContactId: env("HUBSPOT_TEST_CONTACT_ID", "521485778630"),
  airtableToken: env("AIRTABLE_TOKEN"),
  airtableBase: env("AIRTABLE_BASE_ID"),
  airtableTable: env("AIRTABLE_TABLE", "Telegram Inbound"),
  stephUrl: env("STEPH_AI_URL"), // optional orchestrator endpoint
  adminChatId: env("ADMIN_CHAT_ID"), // Michael's Telegram chat id for approvals
};

// ---------- Intent + governance ----------
const INTENTS = [
  { id: "estimate", re: /\b(estimate|quote|price|bid|cost)\b/i },
  { id: "roof", re: /\b(roof|shingle|leak|flashing|gutter)\b/i },
  { id: "permit", re: /\b(permit|inspection|zoning|variance)\b/i },
  { id: "schedule", re: /\b(schedule|appointment|site visit|walkthrough|when can)\b/i },
  { id: "payment", re: /\b(pay|payment|invoice|deposit|refund|wire|venmo|zelle)\b/i },
  { id: "contract", re: /\b(contract|sign|agreement|warranty claim|lawyer|93a|lawsuit)\b/i },
  { id: "safety", re: /\b(injur|hazard|collapse|fire|gas leak|electrocut|emergency)\b/i },
];
// Steph.ai boundary: financial / legal / safety / contract => human approval required
const HUMAN_GATED = new Set(["payment", "contract", "safety"]);

export function classify(text = "") {
  const hits = INTENTS.filter((i) => i.re.test(text)).map((i) => i.id);
  const gated = hits.filter((h) => HUMAN_GATED.has(h));
  return { intents: hits.length ? hits : ["general"], requiresApproval: gated.length > 0, gated };
}

export function extractContact(text = "") {
  const email = text.match(/[\w.+-]+@[\w-]+\.[\w.-]+/)?.[0];
  const phone = text.match(/(\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}/)?.[0];
  return { email, phone };
}

// ---------- Integrations ----------
async function tg(method, body) {
  if (!CFG.botToken) return { skipped: "no TELEGRAM_BOT_TOKEN" };
  const r = await fetch(`https://api.telegram.org/bot${CFG.botToken}/${method}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  return r.json();
}

async function hubspot(path, method = "GET", body) {
  if (!CFG.hubspotToken) return { skipped: "no HUBSPOT_TOKEN" };
  const r = await fetch(`https://api.hubapi.com${path}`, {
    method,
    headers: { authorization: `Bearer ${CFG.hubspotToken}`, "content-type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const json = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(`HubSpot ${r.status}: ${JSON.stringify(json).slice(0, 300)}`);
  return json;
}

async function upsertContact({ from, contact }) {
  // TEST_MODE: never touch production leads — always write to the sandbox record.
  if (CFG.testMode) return { id: CFG.testContactId, mode: "test" };
  if (contact.email) {
    const found = await hubspot("/crm/v3/objects/contacts/search", "POST", {
      filterGroups: [{ filters: [{ propertyName: "email", operator: "EQ", value: contact.email }] }],
      limit: 1,
    });
    if (found.results?.[0]) return { id: found.results[0].id, mode: "existing" };
  }
  const created = await hubspot("/crm/v3/objects/contacts", "POST", {
    properties: {
      firstname: from.first_name || "Telegram",
      lastname: from.last_name || `@${from.username || from.id}`,
      email: contact.email,
      phone: contact.phone,
      hubspot_owner_id: CFG.hubspotOwnerId,
      hs_lead_status: "NEW",
      lifecyclestage: "lead",
    },
  });
  return { id: created.id, mode: "created" };
}

async function logNote(contactId, text) {
  return hubspot("/crm/v3/objects/notes", "POST", {
    properties: {
      hs_timestamp: new Date().toISOString(),
      hs_note_body: text,
      hubspot_owner_id: CFG.hubspotOwnerId,
    },
    associations: [
      { to: { id: contactId }, types: [{ associationCategory: "HUBSPOT_DEFINED", associationTypeId: 202 }] },
    ],
  });
}

async function airtableMirror(fields) {
  if (!CFG.airtableToken || !CFG.airtableBase) return { skipped: "no Airtable config" };
  const r = await fetch(
    `https://api.airtable.com/v0/${CFG.airtableBase}/${encodeURIComponent(CFG.airtableTable)}`,
    {
      method: "POST",
      headers: { authorization: `Bearer ${CFG.airtableToken}`, "content-type": "application/json" },
      body: JSON.stringify({ records: [{ fields }], typecast: true }),
    }
  );
  return r.json();
}

async function askSteph(payload) {
  if (!CFG.stephUrl) return null;
  try {
    const r = await fetch(CFG.stephUrl, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
    });
    const j = await r.json();
    return j.reply || null; // Steph.ai drafts only; never executes gated actions
  } catch {
    return null;
  }
}

// ---------- Replies ----------
const REPLIES = {
  start:
    "Welcome to NoblePort Systems. I'm Stephanie, the NoblePort assistant.\n\n" +
    "Tell me about your project — roof, remodel, permit, or estimate — and include your email or phone so our team can follow up.",
  estimate: "Thanks — I've logged your estimate request. A NoblePort project lead will reach out to schedule a site visit.",
  roof: "Got it — roof request logged. If there's an active leak, tell me and we'll prioritize it.",
  permit: "Permit question logged. PermitStream will review requirements for your town and we'll follow up.",
  schedule: "Scheduling request logged. We'll confirm a time with you directly.",
  general: "Thanks for reaching out to NoblePort. Your message is logged and a team member will follow up.",
  gated:
    "Thanks — this needs review by a NoblePort team member before we respond. Someone will reach out directly.",
  safety:
    "If anyone is in danger, call 911 now. We've flagged your message for immediate human review.",
};

// ---------- Core handler ----------
export async function handleUpdate(update) {
  const msg = update.message || update.edited_message;
  if (!msg?.text) return { ignored: true };
  const chatId = msg.chat.id;
  const text = msg.text.trim();
  const from = msg.from || {};

  if (text.startsWith("/start")) {
    await tg("sendMessage", { chat_id: chatId, text: REPLIES.start });
    return { handled: "start" };
  }

  const cls = classify(text);
  const contact = extractContact(text);
  const result = { chatId, cls, contact, steps: {} };

  try {
    const c = await upsertContact({ from, contact });
    result.steps.contact = c;
    if (c.id) {
      const note =
        `[Telegram ${CFG.testMode ? "TEST" : "LIVE"}] @${from.username || from.id}\n` +
        `Intents: ${cls.intents.join(", ")}${cls.requiresApproval ? " | HUMAN APPROVAL REQUIRED" : ""}\n\n${text}`;
      result.steps.note = await logNote(c.id, note).then((n) => n.id || n);
    }
  } catch (e) {
    result.steps.hubspotError = e.message;
  }

  result.steps.airtable = await airtableMirror({
    "Telegram User": from.username || String(from.id),
    "Chat ID": String(chatId),
    Message: text,
    Intents: cls.intents.join(", "),
    "Requires Approval": cls.requiresApproval,
    Email: contact.email,
    Phone: contact.phone,
    Mode: CFG.testMode ? "TEST" : "LIVE",
    Received: new Date().toISOString(),
  }).catch((e) => ({ error: e.message }));

  let reply;
  if (cls.gated.includes("safety")) reply = REPLIES.safety;
  else if (cls.requiresApproval) reply = REPLIES.gated;
  else {
    reply =
      (await askSteph({ text, intents: cls.intents, contact, channel: "telegram" })) ||
      REPLIES[cls.intents[0]] ||
      REPLIES.general;
  }

  if (cls.requiresApproval && CFG.adminChatId) {
    await tg("sendMessage", {
      chat_id: CFG.adminChatId,
      text: `⚠️ Approval needed (${cls.gated.join(", ")})\nFrom @${from.username || from.id}:\n${text}`,
    });
  }

  await tg("sendMessage", { chat_id: chatId, text: reply });
  result.reply = reply;
  return result;
}

// ---------- HTTP server ----------
export function createServer() {
  return http.createServer(async (req, res) => {
    if (req.method === "GET" && req.url === "/health") {
      res.writeHead(200, { "content-type": "application/json" });
      return res.end(JSON.stringify({ ok: true, testMode: CFG.testMode }));
    }
    if (req.method !== "POST" || req.url !== "/telegram/webhook") {
      res.writeHead(404);
      return res.end();
    }
    if (CFG.webhookSecret && req.headers["x-telegram-bot-api-secret-token"] !== CFG.webhookSecret) {
      res.writeHead(401);
      return res.end();
    }
    let raw = "";
    for await (const chunk of req) raw += chunk;
    res.writeHead(200); // ack fast so Telegram doesn't retry
    res.end();
    try {
      const out = await handleUpdate(JSON.parse(raw));
      console.log(JSON.stringify({ at: new Date().toISOString(), ...out }));
    } catch (e) {
      console.error("handler error", e);
    }
  });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  createServer().listen(CFG.port, () =>
    console.log(`NobleHub Telegram bridge on :${CFG.port} (TEST_MODE=${CFG.testMode})`)
  );
}
