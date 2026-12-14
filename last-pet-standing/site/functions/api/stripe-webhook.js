// POST /api/stripe-webhook: Stripe calls this when someone pays for a guaranteed cameo.
// It marks the matching audition as paid, using the code the page put in client_reference_id.
// Optional: without STRIPE_WEBHOOK_SECRET, payments still arrive; match them in Stripe by the code.

import { hmacSha256Hex, json, nowIso, safeEqual } from "../../lib/util.js";

const TOLERANCE_SECONDS = 300;

async function verify(request, payload, secret) {
  const header = request.headers.get("stripe-signature") || "";
  const parts = header.split(",").map((p) => p.split("="));
  const timestamp = parts.find(([k]) => k === "t")?.[1];
  const signatures = parts.filter(([k]) => k === "v1").map(([, v]) => v);
  if (!timestamp || signatures.length === 0) return false;
  if (Math.abs(Date.now() / 1000 - Number(timestamp)) > TOLERANCE_SECONDS) return false;
  const expected = await hmacSha256Hex(secret, `${timestamp}.${payload}`);
  return signatures.some((s) => safeEqual(s, expected));
}

export async function onRequestPost({ request, env }) {
  if (!env.STRIPE_WEBHOOK_SECRET || !env.DB) return json({ error: "not configured" }, 503);

  const payload = await request.text();
  if (!(await verify(request, payload, env.STRIPE_WEBHOOK_SECRET))) {
    return json({ error: "bad signature" }, 400);
  }

  let event;
  try {
    event = JSON.parse(payload);
  } catch {
    return json({ error: "bad payload" }, 400);
  }

  const session = event?.data?.object;
  const paidNow =
    (event.type === "checkout.session.completed" && session?.payment_status === "paid") ||
    event.type === "checkout.session.async_payment_succeeded";
  if (paidNow && session?.client_reference_id) {
    await env.DB.prepare(
      "UPDATE auditions SET paid = 1, paid_at = ?, stripe_session = ? WHERE id = ?",
    ).bind(nowIso(), String(session.id || ""), String(session.client_reference_id)).run();
  }
  return json({ received: true });
}
