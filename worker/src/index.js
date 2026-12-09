// AI Saathi backend on Cloudflare Workers (free plan).
// Routes:
//   POST /stripe/webhook     Stripe events -> D1 members table -> GitHub repository_dispatch
//   GET  /whatsapp/webhook   Meta verification handshake
//   POST /whatsapp/webhook   WhatsApp Cloud API messages -> Claude -> reply
//   POST /telegram/webhook   Telegram bot messages -> Claude -> reply
import { verifyStripeSignature, memberChange, hmacHex, safeEqual } from "./stripe.js";
import { dispatch } from "./github.js";
import { askClaude } from "./claude.js";

const ok = (body = "ok", status = 200) => new Response(body, { status });
const HOURLY_LIMIT = 20; // auto-replies per person per hour; protects your Claude bill
const HOLDING = {
  en: "Thanks for your message. Bir will reply to you personally soon.",
  ne: "सन्देशको लागि धन्यवाद। बीरले छिट्टै तपाईंलाई जवाफ दिनुहुनेछ।",
};

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    try {
      if (url.pathname === "/stripe/webhook" && request.method === "POST") return await stripe(request, env);
      if (url.pathname === "/whatsapp/webhook" && request.method === "GET") return whatsappVerify(url, env);
      if (url.pathname === "/whatsapp/webhook" && request.method === "POST") return await whatsapp(request, env, ctx);
      if (url.pathname === "/telegram/webhook" && request.method === "POST") return await telegram(request, env, ctx);
      return ok("not found", 404);
    } catch (err) {
      console.error(err.stack || err);
      return ok("error", 500);
    }
  },
};

// ---------- Stripe ----------
async function stripe(request, env) {
  const raw = await request.text();
  const valid = await verifyStripeSignature(raw, request.headers.get("stripe-signature"), env.STRIPE_WEBHOOK_SECRET);
  if (!valid) return ok("bad signature", 400);
  const event = JSON.parse(raw);

  // Idempotency: Stripe can deliver the same event more than once.
  const ins = await env.DB.prepare("INSERT OR IGNORE INTO stripe_events (id, type) VALUES (?, ?)")
    .bind(event.id, event.type).run();
  if (ins.meta.changes === 0) return ok("duplicate");

  const change = memberChange(event);
  if (!change) return ok("ignored");

  try {
    if (change.email) {
      await env.DB.prepare(
        `INSERT INTO members (email, name, stripe_customer, stripe_subscription, status)
         VALUES (?, ?, ?, ?, ?)
         ON CONFLICT(email) DO UPDATE SET name=excluded.name, stripe_customer=excluded.stripe_customer,
           stripe_subscription=excluded.stripe_subscription, status=excluded.status, updated_at=unixepoch()`)
        .bind(change.email.toLowerCase(), change.name, change.customer, change.subscription, change.status).run();
    } else {
      await env.DB.prepare(
        `UPDATE members SET status=?, current_period_end=COALESCE(?, current_period_end), updated_at=unixepoch()
         WHERE stripe_customer=?`)
        .bind(change.status, change.period_end ?? null, change.customer).run();
    }
    if (change.dispatch) {
      const m = await env.DB.prepare("SELECT email, name FROM members WHERE stripe_customer=?")
        .bind(change.customer).first();
      if (m) await dispatch(env, change.dispatch, { email: m.email, name: m.name });
    }
  } catch (err) {
    // Let Stripe retry: forget the event id so the retry is processed.
    await env.DB.prepare("DELETE FROM stripe_events WHERE id=?").bind(event.id).run();
    throw err;
  }
  return ok("processed");
}

// ---------- shared auto-reply ----------
async function sha256(text) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function underLimit(env, channel, userId) {
  const h = await sha256(`${env.HASH_SALT || ""}:${channel}:${userId}`); // no raw phone numbers stored
  const row = await env.DB.prepare(
    "SELECT COUNT(*) AS n FROM message_log WHERE user_hash=? AND created_at > unixepoch() - 3600").bind(h).first();
  if ((row?.n ?? 0) >= HOURLY_LIMIT) return false;
  await env.DB.prepare("INSERT INTO message_log (user_hash, channel) VALUES (?, ?)").bind(h, channel).run();
  return true;
}

async function answer(env, channel, userId, text) {
  if (!text || !(await underLimit(env, channel, userId))) return null;
  const { reply, needs_human } = await askClaude(env, text);
  if (needs_human || !reply) {
    await alertOwner(env, `[${channel}] needs you: ${text.slice(0, 300)}`);
    return /[ऀ-ॿ]/.test(text) ? HOLDING.ne : HOLDING.en;
  }
  return reply;
}

async function alertOwner(env, msg) {
  if (!env.TELEGRAM_BOT_TOKEN || !env.OWNER_CHAT_ID) return;
  await sendTelegram(env, env.OWNER_CHAT_ID, msg);
}

// ---------- WhatsApp Cloud API ----------
function whatsappVerify(url, env) {
  const p = url.searchParams;
  if (p.get("hub.mode") === "subscribe" && p.get("hub.verify_token") === env.WA_VERIFY_TOKEN) {
    return ok(p.get("hub.challenge") || "");
  }
  return ok("forbidden", 403);
}

async function whatsapp(request, env, ctx) {
  const raw = await request.text();
  const sig = (request.headers.get("x-hub-signature-256") || "").replace("sha256=", "");
  if (!safeEqual(sig, await hmacHex(env.WA_APP_SECRET, raw))) return ok("bad signature", 401);
  const msg = JSON.parse(raw).entry?.[0]?.changes?.[0]?.value?.messages?.[0];
  if (msg?.type === "text") {
    // Reply after returning 200, so Meta does not retry while Claude is thinking.
    ctx.waitUntil((async () => {
      const reply = await answer(env, "whatsapp", msg.from, msg.text.body);
      if (reply) await sendWhatsApp(env, msg.from, reply);
    })().catch((e) => console.error(e)));
  }
  return ok();
}

async function sendWhatsApp(env, to, body) {
  const res = await fetch(`https://graph.facebook.com/${env.GRAPH_VERSION || "v21.0"}/${env.WA_PHONE_NUMBER_ID}/messages`, {
    method: "POST",
    headers: { Authorization: `Bearer ${env.WA_TOKEN}`, "Content-Type": "application/json" },
    body: JSON.stringify({ messaging_product: "whatsapp", to, type: "text", text: { body } }),
  });
  if (!res.ok) console.error("WhatsApp send failed", res.status, await res.text());
}

// ---------- Telegram ----------
async function telegram(request, env, ctx) {
  if (request.headers.get("x-telegram-bot-api-secret-token") !== env.TELEGRAM_SECRET) return ok("forbidden", 403);
  const update = await request.json();
  const m = update.message;
  if (m?.text && String(m.chat.id) !== String(env.OWNER_CHAT_ID)) {
    ctx.waitUntil((async () => {
      const reply = await answer(env, "telegram", m.chat.id, m.text);
      if (reply) await sendTelegram(env, m.chat.id, reply);
    })().catch((e) => console.error(e)));
  }
  return ok();
}

async function sendTelegram(env, chatId, text) {
  await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: chatId, text }),
  });
}
