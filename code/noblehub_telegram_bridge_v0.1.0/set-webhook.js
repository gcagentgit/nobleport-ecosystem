// Registers the webhook with Telegram.
// Usage: PUBLIC_URL=https://your-host TELEGRAM_BOT_TOKEN=... TELEGRAM_WEBHOOK_SECRET=... node set-webhook.js
const { TELEGRAM_BOT_TOKEN: token, PUBLIC_URL: url, TELEGRAM_WEBHOOK_SECRET: secret } = process.env;
if (!token || !url) {
  console.error("Set TELEGRAM_BOT_TOKEN and PUBLIC_URL");
  process.exit(1);
}
const api = (m, b) =>
  fetch(`https://api.telegram.org/bot${token}/${m}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(b || {}),
  }).then((r) => r.json());

console.log("getMe:", await api("getMe"));
console.log(
  "setWebhook:",
  await api("setWebhook", {
    url: `${url.replace(/\/$/, "")}/telegram/webhook`,
    secret_token: secret,
    allowed_updates: ["message", "edited_message"],
    drop_pending_updates: true,
  })
);
console.log("getWebhookInfo:", await api("getWebhookInfo"));
await api("setMyCommands", { commands: [{ command: "start", description: "Start a project inquiry" }] });
