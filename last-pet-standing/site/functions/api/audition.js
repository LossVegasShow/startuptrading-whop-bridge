// POST /api/audition: a free audition, with 1 to 3 photos of the pet.
// The page shrinks photos in the browser first, so each one is normally 100 to 300 KB.

import { CONSENT_VERSION, clean, fail, ipHash, isEmail, json, newId, nowIso } from "../../lib/util.js";

const MAX_PHOTOS = 3;
const MAX_PHOTO_BYTES = 1_500_000; // D1 stores at most 2 MB in one row
const PHOTO_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);
const MAX_PER_DAY_PER_VISITOR = 5;

export async function onRequestPost({ request, env }) {
  if (!env.DB) return fail("Auditions open soon. Please try again later.", 503);

  let form;
  try {
    form = await request.formData();
  } catch {
    return fail("Something went wrong sending the form. Please try again.");
  }

  // Bots fill the hidden "website" field. Pretend it worked and keep nothing.
  if (clean(form.get("website"), 200)) return json({ ok: true, id: "THANKYOU", pet: "" });

  const audition = {
    owner_name: clean(form.get("owner_name"), 80),
    email: clean(form.get("email"), 254).toLowerCase(),
    handle: clean(form.get("handle"), 60).replace(/^@+/, ""),
    pet_name: clean(form.get("pet_name"), 40),
    species: clean(form.get("species"), 80),
    personality: clean(form.get("personality"), 280),
    alerts: form.get("alerts") === "yes" ? 1 : 0,
  };

  if (!audition.owner_name) return fail("Please add your name.");
  if (!isEmail(audition.email)) return fail("Please check your email address.");
  if (!audition.pet_name) return fail("Please add your pet's name.");
  if (!audition.species) return fail("Please say what kind of pet it is.");
  if (!audition.personality) return fail("Please describe your pet's personality in a line.");
  if (form.get("consent_owner") !== "yes" || form.get("consent_likeness") !== "yes") {
    return fail("Please tick both boxes so we can use your pet in the show.");
  }

  const photos = form.getAll("photos").filter((f) => typeof f === "object" && f && f.size > 0);
  if (photos.length === 0) return fail("Please add at least one photo of your pet.");
  if (photos.length > MAX_PHOTOS) return fail(`Please send at most ${MAX_PHOTOS} photos.`);
  for (const photo of photos) {
    if (!PHOTO_TYPES.has(photo.type)) return fail("Photos must be JPG, PNG or WebP.");
    if (photo.size > MAX_PHOTO_BYTES) return fail("One photo is too large. Please use a smaller one.");
  }

  const visitor = await ipHash(request, env);
  const since = new Date(Date.now() - 24 * 3600 * 1000).toISOString();
  const recent = await env.DB.prepare(
    "SELECT COUNT(*) AS n FROM auditions WHERE ip_hash = ? AND created_at > ?",
  ).bind(visitor, since).first();
  if ((recent?.n ?? 0) >= MAX_PER_DAY_PER_VISITOR) {
    return fail("That's a lot of auditions for one day. Please try again tomorrow.", 429);
  }

  const id = newId();
  const created = nowIso();
  const statements = [
    env.DB.prepare(
      `INSERT INTO auditions (id, created_at, owner_name, email, handle, pet_name, species, personality,
                              alerts, consent_version, ip_hash)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
    ).bind(id, created, audition.owner_name, audition.email, audition.handle, audition.pet_name,
      audition.species, audition.personality, audition.alerts, CONSENT_VERSION, visitor),
  ];
  let position = 0;
  for (const photo of photos) {
    statements.push(env.DB.prepare(
      "INSERT INTO photos (id, audition_id, position, content_type, data) VALUES (?, ?, ?, ?, ?)",
    ).bind(newId(16), id, position++, photo.type, await photo.arrayBuffer()));
  }
  if (audition.alerts) {
    statements.push(env.DB.prepare(
      "INSERT OR IGNORE INTO subscribers (email, created_at, source) VALUES (?, ?, 'audition')",
    ).bind(audition.email, created));
  }
  await env.DB.batch(statements);

  return json({ ok: true, id, pet: audition.pet_name });
}
