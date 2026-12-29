-- Cloudflare D1 schema for the AI Saathi paid chatbot.
-- Apply: npx wrangler d1 execute ai-saathi --remote --file=schema.sql
-- No column is ever bound to NULL (D1 rejects undefined from Python): defaults are '' and 0.

CREATE TABLE IF NOT EXISTS users (
  user_key            TEXT PRIMARY KEY,          -- tg-<chat id> | wa-<phone> | em-<hash of email>
  channel             TEXT NOT NULL,             -- telegram | whatsapp | email
  email               TEXT NOT NULL DEFAULT '',
  status              TEXT NOT NULL DEFAULT 'free',  -- free | active | past_due | cancelled
  trial_left          INTEGER NOT NULL DEFAULT 0,
  paid_until          INTEGER NOT NULL DEFAULT 0,    -- unix seconds; access ends after this
  plan                TEXT NOT NULL DEFAULT '',      -- weekly | monthly | yearly | travel | nepal_monthly | nepal_yearly ('' = none)
  stripe_customer     TEXT NOT NULL DEFAULT '',
  stripe_subscription TEXT NOT NULL DEFAULT '',
  source              TEXT NOT NULL DEFAULT '',      -- first link used: facebook | youtube | web | ... ('' = unknown)
  created_at          INTEGER NOT NULL DEFAULT (unixepoch()),
  updated_at          INTEGER NOT NULL DEFAULT (unixepoch())
);
CREATE INDEX IF NOT EXISTS idx_users_customer ON users (stripe_customer);
CREATE INDEX IF NOT EXISTS idx_users_email ON users (email);

CREATE TABLE IF NOT EXISTS stripe_events (
  id          TEXT PRIMARY KEY,                  -- evt_..., Stripe may deliver twice
  received_at INTEGER NOT NULL DEFAULT (unixepoch())
);

CREATE TABLE IF NOT EXISTS inbound_seen (
  id          TEXT PRIMARY KEY,                  -- channel message id, so retries never reply twice
  received_at INTEGER NOT NULL DEFAULT (unixepoch())
);

CREATE TABLE IF NOT EXISTS usage (
  user_key TEXT NOT NULL,
  day      TEXT NOT NULL,                        -- YYYY-MM-DD (UTC)
  count    INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (user_key, day)
);

-- Short memory for conversation practice. Purged after 24 hours.
CREATE TABLE IF NOT EXISTS history (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_key   TEXT NOT NULL,
  role       TEXT NOT NULL,                      -- user | assistant
  content    TEXT NOT NULL,
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_history_user ON history (user_key, created_at);
