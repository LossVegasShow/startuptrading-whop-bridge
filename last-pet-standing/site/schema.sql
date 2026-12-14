-- Last Pet Standing: audition and email-list database (Cloudflare D1).
-- Paste this into the D1 console once (Workers & Pages > D1 > lps > Console). Safe to run again.

CREATE TABLE IF NOT EXISTS auditions (
  id               TEXT PRIMARY KEY,          -- short code, also sent to Stripe as client_reference_id
  created_at       TEXT NOT NULL,             -- ISO time, UTC
  owner_name       TEXT NOT NULL,
  email            TEXT NOT NULL,
  handle           TEXT NOT NULL DEFAULT '',  -- social handle to credit on screen
  pet_name         TEXT NOT NULL,
  species          TEXT NOT NULL,             -- species and breed, as the owner wrote it
  personality      TEXT NOT NULL,
  alerts           INTEGER NOT NULL DEFAULT 0, -- 1 = also wants new-episode emails
  consent_version  TEXT NOT NULL,             -- which wording of the terms they agreed to
  status           TEXT NOT NULL DEFAULT 'new', -- new, shortlisted, cast, aired, declined
  paid             INTEGER NOT NULL DEFAULT 0, -- 1 = paid for a guaranteed cameo
  paid_at          TEXT,
  stripe_session   TEXT,
  ip_hash          TEXT NOT NULL DEFAULT ''   -- salted hash, only for the 5-a-day limit
);
CREATE INDEX IF NOT EXISTS auditions_created ON auditions (created_at);
CREATE INDEX IF NOT EXISTS auditions_ip ON auditions (ip_hash, created_at);

CREATE TABLE IF NOT EXISTS photos (
  id            TEXT PRIMARY KEY,
  audition_id   TEXT NOT NULL REFERENCES auditions (id) ON DELETE CASCADE,
  position      INTEGER NOT NULL,
  content_type  TEXT NOT NULL,
  data          BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS photos_audition ON photos (audition_id, position);

CREATE TABLE IF NOT EXISTS subscribers (
  email       TEXT PRIMARY KEY,
  created_at  TEXT NOT NULL,
  source      TEXT NOT NULL DEFAULT ''        -- 'alerts' (email form) or 'audition'
);
