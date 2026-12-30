CREATE INDEX submissions_email ON submissions (email COLLATE NOCASE, created_at);
