CREATE TABLE submissions (
  id TEXT PRIMARY KEY,
  created_at INTEGER NOT NULL DEFAULT (unixepoch()),
  source TEXT,
  artist TEXT NOT NULL,
  genre TEXT NOT NULL,
  email TEXT NOT NULL,
  music TEXT NOT NULL,
  message TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0,
  next_attempt INTEGER NOT NULL DEFAULT (unixepoch()),
  mail_id TEXT,
  last_error TEXT
);

CREATE INDEX submissions_source ON submissions (source, created_at);
CREATE INDEX submissions_created ON submissions (created_at);
CREATE INDEX submissions_pending ON submissions (next_attempt) WHERE mail_id IS NULL;
