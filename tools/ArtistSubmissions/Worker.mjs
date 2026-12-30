const windowSeconds = 12 * 60 * 60;
const duplicateSeconds = 24 * 60 * 60;
const maxAttempts = 5;
const limits = { artist: 120, genre: 100, email: 254, music: 2048, message: 3000 };

async function digest(value) {
  const bytes = new TextEncoder().encode(value);
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  return btoa(String.fromCharCode(...new Uint8Array(hash)));
}

function readSubmission(body) {
  const fields = {};
  for (const [name, max] of Object.entries(limits)) {
    const value = body.get(name)?.trim().replaceAll("\r\n", "\n");
    if (!value || value.length > max || value.includes("\0")) return null;
    if (name !== "message" && /[\r\n]/.test(value)) return null;
    fields[name] = value;
  }

  if (!/^[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+$/i.test(fields.email)) return null;
  if (!/^https?:\/\//i.test(fields.music) || !URL.canParse(fields.music)) return null;
  return fields;
}

// The second and fifth most recent entries determine when each quota opens.
// If multiple rules apply, wait until the last one expires.
const blocked = `
  SELECT reason, expires - unixepoch() AS seconds FROM (
    SELECT 'email' AS reason, (
      SELECT created_at + ? FROM submissions WHERE email = ? COLLATE NOCASE
      ORDER BY created_at DESC LIMIT 1 OFFSET 1
    ) AS expires
    UNION ALL
    SELECT 'network', (
      SELECT created_at + ? FROM submissions WHERE source = ?
      ORDER BY created_at DESC LIMIT 1 OFFSET 4
    )
    UNION ALL
    SELECT 'duplicate', (
      SELECT created_at + ? FROM submissions WHERE email = ? COLLATE NOCASE
      AND artist = ? AND genre = ? AND music = ? AND message = ?
      ORDER BY created_at DESC LIMIT 1
    )
  ) WHERE expires > unixepoch() ORDER BY expires DESC LIMIT 1
`;

const explanations = {
  email: "This email address has reached the limit of two submissions in 12 hours.",
  network: "This network has reached the limit of five submissions in 12 hours.",
  duplicate: "We’ve already received this submission. Identical submissions are limited to one every 24 hours.",
};

async function submit(request, env, ctx) {
  const url = new URL(request.url);
  if (url.pathname !== "/api/submissions") return new Response(null, { status: 404 });
  if (request.method !== "POST") return new Response(null, { status: 405, headers: { Allow: "POST" } });
  const ip = request.headers.get("CF-Connecting-IP");
  if (!ip || request.headers.get("Origin") !== url.origin) {
    return new Response("Please submit from the Contact page.", { status: 403 });
  }

  if (!request.headers.get("Content-Type")?.startsWith("application/x-www-form-urlencoded")) {
    return new Response("Expected form data.", { status: 415 });
  }
  const length = Number(request.headers.get("Content-Length"));
  if (!length || length > 65536) return new Response("Invalid form size.", { status: 413 });

  const body = new URLSearchParams(await request.text());
  const fields = readSubmission(body);
  if (!fields) return new Response("Please check all five fields and try again.", { status: 400 });
  if (!env.SUBMISSIONS_INBOX || !env.EMAIL) {
    return new Response("Please email submissions@mysteryclassrecords.com.", { status: 503 });
  }

  const source = await digest(ip);
  const requestId = body.get("requestId") || crypto.randomUUID();
  const id = await digest(JSON.stringify([requestId, fields]));

  const wantsJson = request.headers.get("Accept")?.includes("application/json");
  const checks = [
    windowSeconds, fields.email, windowSeconds, source,
    duplicateSeconds, fields.email, fields.artist, fields.genre, fields.music, fields.message,
  ];
  // Keep the checks and insert atomic even for simultaneous submissions.
  const result = await env.DB.prepare(`
    INSERT INTO submissions (id, source, artist, genre, email, music, message)
    SELECT ?, ?, ?, ?, ?, ?, ?
    WHERE NOT EXISTS (${blocked})
    ON CONFLICT(id) DO NOTHING
  `).bind(id, source, fields.artist, fields.genre, fields.email, fields.music, fields.message,
    ...checks).run();

  if (!result.success) throw new Error("Submission storage failed");
  if (result.meta.changes === 1) {
    ctx.waitUntil(notify(env, id));
  } else if (!await env.DB.prepare("SELECT 1 FROM submissions WHERE id = ?").bind(id).first()) {
    // The last second of the window may have elapsed since the insert.
    const rule = await env.DB.prepare(blocked).bind(...checks).first();
    const seconds = rule?.seconds ?? 1;
    const message = explanations[rule?.reason] ?? "Please wait a moment.";
    const options = { status: 429, headers: { "Retry-After": String(seconds) } };
    if (wantsJson) return Response.json({ message }, options);
    const retryAt = new Date(Date.now() + seconds * 1000).toUTCString();
    return new Response(`${message} Try again at ${retryAt}.`, options);
  }

  if (wantsJson) {
    return Response.json({ ok: true });
  }
  return Response.redirect(new URL("/contact/#thanks", url), 303);
}

async function notify(env, id) {
  // The request and the scheduled retry can race. Only the caller that claims the row sends.
  const row = await env.DB.prepare(`
    UPDATE submissions SET attempts = attempts + 1, next_attempt = unixepoch() + 300
    WHERE id = ? AND mail_id IS NULL AND attempts < ? AND next_attempt <= unixepoch()
    RETURNING artist, genre, email, music, message
  `).bind(id, maxAttempts).first();
  if (!row) return;

  let mail;
  try {
    mail = await env.EMAIL.send({
      from: "submissions@mysteryclassrecords.com",
      to: env.SUBMISSIONS_INBOX,
      replyTo: row.email,
      subject: `Artist Submission | ${row.artist} | ${row.genre}`,
      text: [
        `Artist: ${row.artist}`, `Genre: ${row.genre}`, `Email: ${row.email}`,
        `Music: ${row.music}`, "", row.message,
        "", `Submission reference: ${id.slice(0, 10)}`,
      ].join("\n"),
    });
  } catch (error) {
    // Keep provider error codes for diagnosis without logging submission contents.
    await env.DB.prepare("UPDATE submissions SET last_error = ? WHERE id = ?")
      .bind(error.code || "SEND_FAILED", id).run();
    return;
  }
  await env.DB.prepare("UPDATE submissions SET mail_id = ?, last_error = NULL WHERE id = ?")
    .bind(mail.messageId, id).run();
}

async function scheduled(event, env) {
  await env.DB.batch([
    env.DB.prepare("UPDATE submissions SET source = NULL WHERE source IS NOT NULL AND created_at <= unixepoch() - ?")
      .bind(windowSeconds),
    env.DB.prepare("DELETE FROM submissions WHERE created_at <= unixepoch() - 30 * 86400"),
  ]);
  if (!env.SUBMISSIONS_INBOX || !env.EMAIL) return;
  const pending = await env.DB.prepare(`
    SELECT id FROM submissions WHERE mail_id IS NULL AND attempts < ? AND next_attempt <= unixepoch()
    ORDER BY next_attempt LIMIT 10
  `).bind(maxAttempts).all();
  for (const row of pending.results) await notify(env, row.id);
}

export default { fetch: submit, scheduled };
