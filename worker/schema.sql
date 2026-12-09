-- Cloudflare D1 (SQLite). Apply with:
--   npx wrangler d1 execute ai-saathi --remote --file=schema.sql
CREATE TABLE IF NOT EXISTS members (
  id                  INTEGER PRIMARY KEY AUTOINCREMENT,
  email               TEXT NOT NULL UNIQUE,
  name                TEXT,
  stripe_customer     TEXT,
  stripe_subscription TEXT,
  status              TEXT NOT NULL,          -- active | past_due | cancelled
  current_period_end  INTEGER,                -- unix seconds
  created_at          INTEGER NOT NULL DEFAULT (unixepoch()),
  updated_at          INTEGER NOT NULL DEFAULT (unixepoch())
);
CREATE INDEX IF NOT EXISTS idx_members_customer ON members (stripe_customer);

CREATE TABLE IF NOT EXISTS stripe_events (
  id          TEXT PRIMARY KEY,               -- evt_..., for idempotency
  type        TEXT,
  received_at INTEGER NOT NULL DEFAULT (unixepoch())
);

-- Rate limiting only. Stores a salted hash of the sender, never the message text or number.
CREATE TABLE IF NOT EXISTS message_log (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_hash  TEXT NOT NULL,
  channel    TEXT NOT NULL,
  created_at INTEGER NOT NULL DEFAULT (unixepoch())
);
CREATE INDEX IF NOT EXISTS idx_log_user_time ON message_log (user_hash, created_at);
