import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { test } from "node:test";
import worker from "./Worker.mjs";

const origin = "https://mysteryclassrecords.com";
const sample = {
  artist: "Test & Co", genre: "Indie", email: "artist+demo@example.org",
  music: "https://example.org/music?a=1&b=2", message: "Hello!\nHere's our demo.",
};

// Run the Worker's SQL against SQLite without Cloudflare credentials or real mail.
function setup(t) {
  const db = new DatabaseSync(":memory:");
  t.after(() => db.close());
  let now = 1800000000;
  db.function("unixepoch", () => now);
  const migrations = new URL("./migrations/", import.meta.url);
  for (const name of readdirSync(migrations).sort()) {
    if (name.endsWith(".sql")) db.exec(readFileSync(new URL(name, migrations), "utf8"));
  }
  function prepare(sql, args = []) {
    const stmt = db.prepare(sql);
    return {
      bind: (...values) => prepare(sql, values),
      run: () => ({ success: true, meta: stmt.run(...args) }),
      first: () => stmt.get(...args),
      all: () => ({ results: stmt.all(...args) }),
    };
  }
  const sent = [];
  const env = {
    SUBMISSIONS_INBOX: "label@example.org",
    DB: { prepare, batch: statements => statements.map(stmt => stmt.run()) },
    EMAIL: { send: mail => ({ messageId: String(sent.push(mail)) }) },
  };
  async function post(fields = {}, headers = {}) {
    const body = new URLSearchParams({ ...sample, ...fields });
    const tasks = [];
    const req = new Request(origin + "/api/submissions", {
      method: "POST", body,
      headers: {
        Origin: origin, "CF-Connecting-IP": "192.0.2.1", "Content-Length": String(body.toString().length),
        Accept: "application/json", ...headers,
      },
    });
    const response = await worker.fetch(req, env, { waitUntil: task => tasks.push(task) });
    await Promise.all(tasks);
    return response;
  }
  return { db, env, post, sent, advance: seconds => now += seconds, tick: () => worker.scheduled({}, env) };
}

const hour = 3600;
const otherIP = { "CF-Connecting-IP": "192.0.2.2" };

async function checkLimit(response, pattern, seconds) {
  assert.equal(response.status, 429);
  assert.equal(response.headers.get("Retry-After"), String(seconds));
  assert.match((await response.json()).message, pattern);
}

test("email quota follows an artist across networks and expires one slot at a time", async t => {
  const { db, post, advance, tick, sent } = setup(t);
  assert.deepEqual(await (await post()).json(), { ok: true });
  advance(hour);
  assert.equal((await post({ message: "New song" })).status, 200);
  const third = { email: " " + sample.email.toUpperCase() + " ", message: "Third song" };
  await checkLimit(await post(third, otherIP), /email address/, 11 * hour);
  advance(11 * hour - 1);
  await checkLimit(await post(third), /email address/, 1);
  assert.equal(sent.length, 2);
  advance(1);
  assert.equal((await post(third, otherIP)).status, 200);
  await checkLimit(await post({ message: "Fourth song" }), /email address/, hour);
  await tick();
  assert.equal(db.prepare("SELECT source FROM submissions WHERE rowid = 1").get().source, null);
});

test("five artists can share an IP and the sixth can retry when the first slot expires", async t => {
  const { post, advance, sent } = setup(t);
  const artist = i => ({ artist: "Band " + i, email: "band" + i + "@example.org" });
  for (let i = 1; i <= 5; i++) {
    assert.equal((await post(artist(i))).status, 200);
    advance(hour);
  }
  await checkLimit(await post(artist(6)), /network/, 7 * hour);
  assert.equal((await post(artist(7), otherIP)).status, 200);
  advance(7 * hour);
  assert.equal((await post(artist(6))).status, 200);
  await checkLimit(await post(artist(8)), /network/, hour);
  assert.equal(sent.length, 7);
});

test("duplicates wait 24 hours across IPs, lost-response retries succeed without sending twice", async t => {
  const { post, sent, advance, tick } = setup(t);
  const first = { requestId: "retry" };
  assert.equal((await post(first)).status, 200);
  await checkLimit(await post({ email: sample.email.toUpperCase(),
    message: sample.message.replace("\n", "\r\n") + " " }, otherIP), /already received/, 24 * hour);
  assert.equal((await post({ ...first, music: "https://example.org/another" })).status, 200);
  assert.equal((await post(first)).status, 200);
  await checkLimit(await post(), /already received/, 24 * hour);
  assert.equal(sent.length, 2);
  advance(24 * hour - 1);
  await tick();
  await checkLimit(await post(), /already received/, 1);
  advance(1);
  assert.equal((await post()).status, 200);
  assert.equal(sent.length, 3);
});

test("the longest active wait wins, including for plain HTML submissions", async t => {
  const { post, advance } = setup(t);
  await post();
  advance(18 * hour);
  await post({ message: "Second" });
  await post({ message: "Third" });
  await checkLimit(await post(), /email address/, 12 * hour);
  const plain = await post({}, { Accept: "text/html" });
  assert.equal(plain.status, 429);
  assert.match(await plain.text(), /email address.*Try again at .*GMT/);
});

test("concurrent requests cannot exceed any of the three limits", async t => {
  for (const [expected, fields] of [
    [1, () => ({})],
    [2, i => ({ message: "Song " + i })],
    [5, i => ({ email: "artist" + i + "@example.org" })],
  ]) {
    const { post, sent, db } = setup(t);
    const burst = await Promise.all(Array.from({ length: 8 }, (_, i) => post(fields(i))));
    assert.equal(burst.filter(r => r.status === 200).length, expected);
    assert.equal(burst.filter(r => r.status === 429).length, 8 - expected);
    assert.equal(sent.length, expected);
    assert.equal(db.prepare("SELECT COUNT(*) AS count FROM submissions").get().count, expected);
  }
});

test("reject invalid inputs before storage and keep email routing server-side", async t => {
  const { db, post, sent, env } = setup(t);
  for (const invalid of [{ artist: " " }, { message: "x".repeat(3001) },
    { artist: "Test\nBcc: other@example.org" }, { genre: "Indie\rRock" },
    { email: "name@example.org\nBcc: bad@example.org" }, { music: "file:///demo" }]) {
    assert.equal((await post(invalid)).status, 400);
  }
  assert.equal((await post({}, { Origin: "https://example.org" })).status, 403);
  const response = await post({ to: "other@example.org" }, { Accept: "text/html" });
  assert.equal(response.status, 303);
  assert.equal(response.headers.get("Location"), origin + "/contact/#thanks");
  assert.equal(sent.length, 1);
  assert.equal(sent[0].to, env.SUBMISSIONS_INBOX);
  assert.equal(sent[0].replyTo, sample.email);
  assert.equal(sent[0].subject, "Artist Submission | Test & Co | Indie");
  const { id } = db.prepare("SELECT id FROM submissions").get();
  assert.ok(sent[0].text.endsWith(`\n\nSubmission reference: ${id.slice(0, 10)}`));
  for (const value of Object.values(sample)) assert.ok(sent[0].text.includes(value));
});

test("never confirm or email an unsaved submission", async t => {
  const { db, env, post, sent } = setup(t);
  const inbox = env.SUBMISSIONS_INBOX;
  delete env.SUBMISSIONS_INBOX;
  assert.equal((await post()).status, 503);
  env.SUBMISSIONS_INBOX = inbox;
  env.DB.prepare = () => ({ bind: () => ({ run: () => ({ success: false }) }) });
  await assert.rejects(post(), /storage failed/);
  assert.equal(db.prepare("SELECT COUNT(*) AS count FROM submissions").get().count, 0);
  assert.equal(sent.length, 0);
});

test("save before notifying, recover from a send failure, then expire the backup", async t => {
  const { db, env, post, tick, sent } = setup(t);
  const row = () => db.prepare("SELECT * FROM submissions").get();
  const send = env.EMAIL.send;
  env.EMAIL.send = () => {
    assert.equal(row().message, sample.message);
    throw Object.assign(new Error(), { code: "E_DELIVERY_FAILED" });
  };
  assert.equal((await post()).status, 200);
  assert.equal(row().last_error, "E_DELIVERY_FAILED");
  env.EMAIL.send = send;
  await tick();
  assert.equal(sent.length, 0);
  db.exec("UPDATE submissions SET next_attempt = 0");
  await Promise.all([tick(), tick()]);
  assert.equal(sent.length, 1);
  assert.equal(row().attempts, 2);
  assert.equal(row().last_error, null);
  assert.equal(row().mail_id, "1");
  db.exec("UPDATE submissions SET created_at = unixepoch() - 30 * 86400");
  await tick();
  assert.equal(row(), undefined);
});

test("cap retries and retain undelivered submissions for manual recovery", async t => {
  const { db, env, post, tick } = setup(t);
  env.EMAIL.send = () => { throw new Error(); };
  await post();
  for (let i = 0; i < 6; i++) {
    db.exec("UPDATE submissions SET next_attempt = 0");
    await tick();
  }
  const row = db.prepare("SELECT * FROM submissions").get();
  assert.equal(row.attempts, 5);
  assert.equal(row.message, sample.message);
  assert.equal(row.last_error, "SEND_FAILED");
});
