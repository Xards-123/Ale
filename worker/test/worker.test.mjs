// Run: node --test test/*.test.mjs   (Node 22+; uses node:sqlite to stand in for Cloudflare D1)
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { verifyStripeSignature, hmacHex } from "../src/stripe.js";
import worker from "../src/index.js";

const SECRET = "whsec_test_secret";

function fakeD1() {
  const db = new DatabaseSync(":memory:");
  db.exec(readFileSync(new URL("../schema.sql", import.meta.url), "utf8"));
  return {
    raw: db,
    prepare(sql) {
      let args = [];
      const stmt = db.prepare(sql);
      return {
        bind(...a) { args = a.map((v) => (v === undefined ? null : v)); return this; },
        async run() { const r = stmt.run(...args); return { meta: { changes: r.changes } }; },
        async first() { return stmt.get(...args) ?? null; },
      };
    },
  };
}

async function signed(body, t = Math.floor(Date.now() / 1000)) {
  return `t=${t},v1=${await hmacHex(SECRET, `${t}.${body}`)}`;
}

test("signature: valid, tampered, expired", async () => {
  const body = '{"id":"evt_1"}';
  assert.equal(await verifyStripeSignature(body, await signed(body), SECRET), true);
  assert.equal(await verifyStripeSignature(body + " ", await signed(body), SECRET), false);
  const old = Math.floor(Date.now() / 1000) - 3600;
  assert.equal(await verifyStripeSignature(body, await signed(body, old), SECRET), false);
  assert.equal(await verifyStripeSignature(body, null, SECRET), false);
});

test("stripe webhook: checkout -> member row + one GitHub dispatch; duplicate ignored; cancel dispatches", async () => {
  const env = { DB: fakeD1(), STRIPE_WEBHOOK_SECRET: SECRET, GITHUB_REPO: "me/repo", GITHUB_TOKEN: "x" };
  const calls = [];
  globalThis.fetch = async (url, init) => { calls.push({ url, body: JSON.parse(init.body) }); return new Response(null, { status: 204 }); };

  const send = async (event) => {
    const body = JSON.stringify(event);
    const req = new Request("https://w.example/stripe/webhook", {
      method: "POST", body, headers: { "stripe-signature": await signed(body) } });
    return worker.fetch(req, env, { waitUntil() {} });
  };

  const checkout = { id: "evt_a", type: "checkout.session.completed", data: { object: {
    mode: "subscription", customer: "cus_1", subscription: "sub_1",
    customer_details: { email: "Ram@Example.com", name: "Ram Gurung" } } } };

  let res = await send(checkout);
  assert.equal(await res.text(), "processed");
  const row = env.DB.raw.prepare("SELECT * FROM members").get();
  assert.equal(row.email, "ram@example.com");
  assert.equal(row.status, "active");
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "https://api.github.com/repos/me/repo/dispatches");
  assert.deepEqual(calls[0].body, { event_type: "member_paid", client_payload: { email: "ram@example.com", name: "Ram Gurung" } });

  res = await send(checkout); // Stripe retry of the same event
  assert.equal(await res.text(), "duplicate");
  assert.equal(calls.length, 1);

  res = await send({ id: "evt_b", type: "customer.subscription.deleted", data: { object: { customer: "cus_1" } } });
  assert.equal(await res.text(), "processed");
  assert.equal(env.DB.raw.prepare("SELECT status FROM members").get().status, "cancelled");
  assert.equal(calls[1].body.event_type, "member_cancelled");
});

test("stripe webhook: bad signature rejected, nothing stored", async () => {
  const env = { DB: fakeD1(), STRIPE_WEBHOOK_SECRET: SECRET };
  const req = new Request("https://w.example/stripe/webhook", {
    method: "POST", body: '{"id":"evt_x"}', headers: { "stripe-signature": "t=1,v1=deadbeef" } });
  const res = await worker.fetch(req, env, { waitUntil() {} });
  assert.equal(res.status, 400);
  assert.equal(env.DB.raw.prepare("SELECT COUNT(*) n FROM stripe_events").get().n, 0);
});

test("stripe webhook: GitHub failure -> 500 and event forgotten so Stripe retries", async () => {
  const env = { DB: fakeD1(), STRIPE_WEBHOOK_SECRET: SECRET, GITHUB_REPO: "me/repo", GITHUB_TOKEN: "x" };
  globalThis.fetch = async () => new Response("boom", { status: 502 });
  const event = { id: "evt_c", type: "checkout.session.completed", data: { object: {
    mode: "subscription", customer: "cus_2", subscription: "sub_2", customer_details: { email: "a@b.c", name: "A" } } } };
  const body = JSON.stringify(event);
  const res = await worker.fetch(new Request("https://w.example/stripe/webhook", {
    method: "POST", body, headers: { "stripe-signature": await signed(body) } }), env, { waitUntil() {} });
  assert.equal(res.status, 500);
  assert.equal(env.DB.raw.prepare("SELECT COUNT(*) n FROM stripe_events").get().n, 0);
});

test("whatsapp verify handshake", async () => {
  const env = { WA_VERIFY_TOKEN: "tok" };
  const res = await worker.fetch(new Request(
    "https://w.example/whatsapp/webhook?hub.mode=subscribe&hub.verify_token=tok&hub.challenge=42"), env, {});
  assert.equal(await res.text(), "42");
});

test("telegram: wrong secret rejected", async () => {
  const res = await worker.fetch(new Request("https://w.example/telegram/webhook", {
    method: "POST", body: "{}", headers: { "x-telegram-bot-api-secret-token": "nope" } }), { TELEGRAM_SECRET: "s" }, {});
  assert.equal(res.status, 403);
});
