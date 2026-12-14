// /admin: review auditions, see who paid, set casting status, delete on request.
// GET shows the list; POST changes one audition (same-origin form posts only).

import { escapeHtml as e } from "../../lib/util.js";

const STATUSES = ["new", "shortlisted", "cast", "aired", "declined"];
const PAGE_SIZE = 100;

function sameOrigin(request) {
  const site = request.headers.get("sec-fetch-site");
  if (site) return site === "same-origin";
  const origin = request.headers.get("origin");
  return origin === new URL(request.url).origin;
}

export async function onRequestPost({ request, env }) {
  if (!env.DB) return new Response("No database", { status: 503 });
  if (!sameOrigin(request)) return new Response("Forbidden", { status: 403 });

  const form = await request.formData();
  const id = String(form.get("id") || "");
  const action = String(form.get("action") || "");
  if (action === "status" && STATUSES.includes(String(form.get("status")))) {
    await env.DB.prepare("UPDATE auditions SET status = ? WHERE id = ?").bind(String(form.get("status")), id).run();
  } else if (action === "paid") {
    await env.DB.prepare(
      "UPDATE auditions SET paid = 1 - paid, paid_at = CASE WHEN paid = 0 THEN ? ELSE NULL END WHERE id = ?",
    ).bind(new Date().toISOString(), id).run();
  } else if (action === "delete") {
    await env.DB.batch([
      env.DB.prepare("DELETE FROM photos WHERE audition_id = ?").bind(id),
      env.DB.prepare("DELETE FROM auditions WHERE id = ?").bind(id),
    ]);
  } else {
    return new Response("Unknown action", { status: 400 });
  }
  const back = new URL(request.url);
  back.hash = action === "delete" ? "" : `a-${id}`;
  return Response.redirect(back.toString(), 303);
}

export async function onRequestGet({ request, env }) {
  if (!env.DB) {
    return page("<p class=warn>The database isn't connected. Add the D1 binding named DB, then redeploy.</p>");
  }
  const url = new URL(request.url);
  const filter = url.searchParams.get("status") || "all";
  const paidOnly = filter === "paid";

  let where = "";
  const binds = [];
  if (paidOnly) where = "WHERE paid = 1";
  else if (STATUSES.includes(filter)) { where = "WHERE status = ?"; binds.push(filter); }

  const [counts, subs, rows, photos] = await env.DB.batch([
    env.DB.prepare("SELECT status, COUNT(*) AS n, SUM(paid) AS paid FROM auditions GROUP BY status"),
    env.DB.prepare("SELECT COUNT(*) AS n FROM subscribers"),
    env.DB.prepare(`SELECT * FROM auditions ${where} ORDER BY paid DESC, created_at DESC LIMIT ${PAGE_SIZE}`).bind(...binds),
    env.DB.prepare(
      `SELECT id, audition_id FROM photos WHERE audition_id IN
         (SELECT id FROM auditions ${where} ORDER BY paid DESC, created_at DESC LIMIT ${PAGE_SIZE})
       ORDER BY position`,
    ).bind(...binds),
  ]);

  const byStatus = Object.fromEntries(counts.results.map((r) => [r.status, r]));
  const total = counts.results.reduce((s, r) => s + r.n, 0);
  const paid = counts.results.reduce((s, r) => s + (r.paid || 0), 0);
  const photoMap = {};
  for (const p of photos.results) (photoMap[p.audition_id] ||= []).push(p.id);

  const tab = (key, label, n) =>
    `<a class="tab${filter === key ? " on" : ""}" href="?status=${key}">${label} <b>${n}</b></a>`;
  const tabs = [
    tab("all", "All", total),
    tab("paid", "Paid cameos", paid),
    ...STATUSES.map((s) => tab(s, s[0].toUpperCase() + s.slice(1), byStatus[s]?.n || 0)),
  ].join("");

  const cards = rows.results.map((a) => `
    <article class="card${a.paid ? " paid" : ""}" id="a-${e(a.id)}">
      <div class="photos">${(photoMap[a.id] || []).map((pid) =>
        `<a href="/admin/photo/${e(pid)}" target="_blank" rel="noopener"><img src="/admin/photo/${e(pid)}" alt="" loading="lazy"></a>`).join("")}
      </div>
      <div class="body">
        <h2>${e(a.pet_name)} <small>${e(a.species)}</small> ${a.paid ? '<span class="badge">PAID CAMEO</span>' : ""}</h2>
        <p class="pers">“${e(a.personality)}”</p>
        <p class="meta">${e(a.owner_name)} · <a href="mailto:${e(a.email)}">${e(a.email)}</a>${a.handle ? ` · @${e(a.handle)}` : ""}</p>
        <p class="meta">Code <code>${e(a.id)}</code> · ${e(a.created_at.slice(0, 16).replace("T", " "))} UTC${a.paid_at ? ` · paid ${e(a.paid_at.slice(0, 10))}` : ""}${a.alerts ? " · wants emails" : ""}</p>
        <div class="actions">
          <form method="post"><input type="hidden" name="id" value="${e(a.id)}"><input type="hidden" name="action" value="status">
            <select name="status" aria-label="Status">${STATUSES.map((s) => `<option${s === a.status ? " selected" : ""}>${s}</option>`).join("")}</select>
            <button>Save</button></form>
          <form method="post"><input type="hidden" name="id" value="${e(a.id)}"><input type="hidden" name="action" value="paid">
            <button class="ghost">${a.paid ? "Mark unpaid" : "Mark paid"}</button></form>
          <form method="post" onsubmit="return confirm('Delete ${e(a.pet_name)} and all photos? This cannot be undone.')">
            <input type="hidden" name="id" value="${e(a.id)}"><input type="hidden" name="action" value="delete">
            <button class="danger">Delete</button></form>
        </div>
      </div>
    </article>`).join("");

  return page(`
    <header>
      <h1>Auditions</h1>
      <p>${total} auditions · ${paid} paid cameos · ${subs.results[0].n} on the email list ·
        <a href="/admin/export?list=auditions">Auditions CSV</a> ·
        <a href="/admin/export?list=subscribers">Email list CSV</a></p>
      <nav>${tabs}</nav>
    </header>
    ${cards || '<p class="empty">Nothing here yet.</p>'}
    ${rows.results.length === PAGE_SIZE ? `<p class="empty">Showing the first ${PAGE_SIZE}. Use the CSV for the rest.</p>` : ""}`);
}

function page(body) {
  return new Response(`<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Admin · Last Pet Standing</title>
<style>
  :root{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:#1d1a2b;background:#f6f3ee}
  body{margin:0 auto;max-width:980px;padding:16px}
  h1{margin:.2em 0}a{color:#0f6e6a}
  nav{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 16px}
  .tab{padding:6px 10px;border-radius:999px;background:#fff;border:1px solid #ddd;text-decoration:none;color:inherit;font-size:14px}
  .tab.on{background:#1d1a2b;color:#fff;border-color:#1d1a2b}
  .card{display:grid;grid-template-columns:minmax(0,260px) 1fr;gap:14px;background:#fff;border:1px solid #e4dfd6;border-radius:14px;padding:12px;margin:0 0 12px}
  .card.paid{border:2px solid #e0632f}
  .photos{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;align-content:start}
  .photos img{width:100%;aspect-ratio:1;object-fit:cover;border-radius:8px;display:block}
  h2{margin:0;font-size:20px}h2 small{font-weight:400;color:#6b6578;font-size:14px}
  .badge{background:#e0632f;color:#fff;font-size:11px;padding:3px 7px;border-radius:999px;vertical-align:middle}
  .pers{margin:6px 0}.meta{margin:2px 0;color:#6b6578;font-size:14px}
  .actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}.actions form{display:flex;gap:4px}
  button,select{font:inherit;font-size:14px;padding:5px 10px;border-radius:8px;border:1px solid #ccc;background:#1d1a2b;color:#fff}
  select{background:#fff;color:inherit}button.ghost{background:#fff;color:inherit}button.danger{background:#fff;color:#b42318;border-color:#e6b4ae}
  .empty,.warn{color:#6b6578}.warn{color:#b42318}
  @media (max-width:640px){.card{grid-template-columns:1fr}}
</style></head><body>${body}</body></html>`, { headers: { "content-type": "text/html; charset=utf-8" } });
}
