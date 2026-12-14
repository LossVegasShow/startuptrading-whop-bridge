// GET /admin/photo/<id>: one audition photo (admin only, see _middleware.js).

import { blobBytes } from "../../../lib/util.js";

export async function onRequestGet({ params, env }) {
  if (!env.DB) return new Response("No database", { status: 503 });
  const row = await env.DB.prepare("SELECT content_type, data FROM photos WHERE id = ?")
    .bind(String(params.id)).first();
  if (!row) return new Response("Not found", { status: 404 });
  return new Response(blobBytes(row.data), {
    headers: { "content-type": row.content_type, "cache-control": "private, max-age=3600" },
  });
}
