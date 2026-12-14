// GET /admin/export?list=auditions|subscribers: download a CSV for a spreadsheet or an email tool.

import { csvCell } from "../../lib/util.js";

const LISTS = {
  auditions: {
    sql: `SELECT id, created_at, status, paid, paid_at, owner_name, email, handle, pet_name, species,
                 personality, alerts, consent_version
          FROM auditions ORDER BY created_at DESC`,
    columns: ["id", "created_at", "status", "paid", "paid_at", "owner_name", "email", "handle",
      "pet_name", "species", "personality", "alerts", "consent_version"],
  },
  subscribers: {
    sql: "SELECT email, created_at, source FROM subscribers ORDER BY created_at DESC",
    columns: ["email", "created_at", "source"],
  },
};

export async function onRequestGet({ request, env }) {
  if (!env.DB) return new Response("No database", { status: 503 });
  const name = new URL(request.url).searchParams.get("list") || "auditions";
  const list = LISTS[name];
  if (!list) return new Response("Unknown list", { status: 400 });

  const { results } = await env.DB.prepare(list.sql).all();
  const lines = [list.columns.join(",")];
  for (const row of results) lines.push(list.columns.map((c) => csvCell(row[c])).join(","));
  const day = new Date().toISOString().slice(0, 10);
  return new Response(lines.join("\r\n") + "\r\n", {
    headers: {
      "content-type": "text/csv; charset=utf-8",
      "content-disposition": `attachment; filename="last-pet-standing-${name}-${day}.csv"`,
    },
  });
}
