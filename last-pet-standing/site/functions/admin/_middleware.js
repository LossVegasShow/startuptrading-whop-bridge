// Every /admin page asks for a password (browser sign-in box). Any user name works;
// the password is the ADMIN_PASSWORD secret set in Cloudflare.

import { safeEqual } from "../../lib/util.js";

const SECURITY_HEADERS = {
  "cache-control": "no-store",
  "x-frame-options": "DENY",
  "x-content-type-options": "nosniff",
  "referrer-policy": "no-referrer",
  "x-robots-tag": "noindex, nofollow",
};

function withHeaders(response) {
  const out = new Response(response.body, response);
  for (const [k, v] of Object.entries(SECURITY_HEADERS)) out.headers.set(k, v);
  return out;
}

export async function onRequest({ request, env, next }) {
  if (!env.ADMIN_PASSWORD || env.ADMIN_PASSWORD.length < 12) {
    return withHeaders(new Response(
      "Admin is locked: set an ADMIN_PASSWORD secret of 12+ characters in Cloudflare, then redeploy.",
      { status: 503 },
    ));
  }
  const header = request.headers.get("authorization") || "";
  let password = "";
  if (header.startsWith("Basic ")) {
    try {
      const decoded = atob(header.slice(6));
      password = decoded.slice(decoded.indexOf(":") + 1);
    } catch {
      password = "";
    }
  }
  if (!safeEqual(password, env.ADMIN_PASSWORD)) {
    return withHeaders(new Response("Password needed.", {
      status: 401,
      headers: { "www-authenticate": 'Basic realm="Last Pet Standing admin", charset="UTF-8"' },
    }));
  }
  return withHeaders(await next());
}
