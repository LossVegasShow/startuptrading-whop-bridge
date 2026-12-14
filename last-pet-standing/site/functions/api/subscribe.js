// POST /api/subscribe: join the new-episode email list.

import { clean, fail, isEmail, json, nowIso } from "../../lib/util.js";

export async function onRequestPost({ request, env }) {
  if (!env.DB) return fail("Sign-ups open soon. Please try again later.", 503);

  let form;
  try {
    form = await request.formData();
  } catch {
    return fail("Something went wrong. Please try again.");
  }
  if (clean(form.get("website"), 200)) return json({ ok: true });

  const email = clean(form.get("email"), 254).toLowerCase();
  if (!isEmail(email)) return fail("Please check your email address.");

  await env.DB.prepare(
    "INSERT OR IGNORE INTO subscribers (email, created_at, source) VALUES (?, ?, 'alerts')",
  ).bind(email, nowIso()).run();
  return json({ ok: true });
}
