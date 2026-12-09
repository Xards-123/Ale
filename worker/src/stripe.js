// Stripe webhook signature check with Web Crypto (no Stripe SDK needed).
// Header format: "t=1700000000,v1=<hex>,v1=<hex>"; signed payload is `${t}.${rawBody}`.

const enc = new TextEncoder();

export async function hmacHex(secret, message) {
  const key = await crypto.subtle.importKey(
    "raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign("HMAC", key, enc.encode(message));
  return [...new Uint8Array(sig)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export function safeEqual(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

export async function verifyStripeSignature(rawBody, header, secret, toleranceSec = 300, nowSec = Date.now() / 1000) {
  if (!header || !secret) return false;
  const parts = header.split(",").map((p) => p.split("="));
  const t = parts.find(([k]) => k === "t")?.[1];
  const sigs = parts.filter(([k]) => k === "v1").map(([, v]) => v);
  if (!t || sigs.length === 0) return false;
  if (Math.abs(nowSec - Number(t)) > toleranceSec) return false; // replay protection
  const expected = await hmacHex(secret, `${t}.${rawBody}`);
  return sigs.some((s) => safeEqual(s, expected));
}

// Map a Stripe event to a member change. Returns null for events we ignore.
export function memberChange(event) {
  const o = event.data?.object ?? {};
  switch (event.type) {
    case "checkout.session.completed":
      if (o.mode !== "subscription") return null;
      return {
        status: "active", dispatch: "member_paid",
        email: o.customer_details?.email, name: o.customer_details?.name ?? "",
        customer: o.customer, subscription: o.subscription,
      };
    case "invoice.paid":
      return { status: "active", customer: o.customer, subscription: o.subscription,
               period_end: o.lines?.data?.[0]?.period?.end ?? null };
    case "invoice.payment_failed":
      return { status: "past_due", customer: o.customer };
    case "customer.subscription.deleted":
      return { status: "cancelled", dispatch: "member_cancelled", customer: o.customer };
    default:
      return null;
  }
}
