# Artist submissions

GitHub Pages serves the Contact page. A Cloudflare Worker handles only
`https://mysteryclassrecords.com/api/submissions`. **Set up and test the Worker
before publishing the updated form.** GitHub Pages alone cannot accept a POST.

## Check Cloudflare first

1. Sign in to the label's Cloudflare account. Open [DNS records](https://dash.cloudflare.com/?to=/:account/:zone/dns/records)
   and select `mysteryclassrecords.com`. The **apex domain** means this name
   without `www`. Under **DNS → Records**, find the A, AAAA or CNAME rows
   named `mysteryclassrecords.com` or `@`. Look for an orange cloud marked
   **Proxied**. Leave the MX and TXT records alone.
2. Return to the account menu. Open [Email Routing](https://dash.cloudflare.com/?to=/:account/email-service/routing)
   under **Compute → Email Service → Email Routing**. In **Destination Addresses**,
   check that the label's actual Gmail address is verified. If missing, add it
   and click the verification link Cloudflare sends to Gmail.
3. Under **Routing Rules**, check for an enabled rule forwarding
   `submissions@mysteryclassrecords.com` to that Gmail account. If missing,
   choose **Create routing rule**, enter `submissions`, select
   `mysteryclassrecords.com`, choose **Send to an email**, select the verified
   Gmail destination and save. An existing catch-all forwarding to that same
   inbox also works. This rule handles direct emails and the form's fallback.
4. Send a test email from a different account to the submissions address.
   Confirm it arrives in Gmail. This checks forwarding only.

## Set up the Worker

1. For an authorized release, run these commands from this directory with
   Node.js 24 and npm. Wrangler can
   [create and bind the D1 database](https://developers.cloudflare.com/changelog/post/2025-10-24-automatic-resource-provisioning/)
   on the first deploy. Confirm the account and keep the resulting
   `database_id` in the existing `DB` entry in `wrangler.jsonc`.

   ```sh
   npx wrangler@4.177.0 login
   npx wrangler@4.177.0 deploy
   npx wrangler@4.177.0 d1 migrations apply mcr-artist-submissions --remote
   npx wrangler@4.177.0 secret put SUBMISSIONS_INBOX
   ```

2. At the secret prompt enter the **verified Gmail destination** behind the
   alias. Keep it out of Git. The Worker sends directly to that inbox from
   `submissions@mysteryclassrecords.com` and sets Reply-To to the artist.
   [Cloudflare supports verified destinations](https://developers.cloudflare.com/email-service/platform/limits/)
   on domains with Email Routing enabled.
3. To test before publishing, open the live Contact page and run this in the
   browser console. It sends one real notification and uses one submission slot.

   ```js
   await fetch("/api/submissions", {
     method: "POST",
     headers: { Accept: "application/json" },
     body: new URLSearchParams({
       artist: "Label test", genre: "Indie", music: "https://example.org/demo",
       email: "test@example.org", message: "Delivery check",
     }),
   }).then(response => response.json())
   ```

   Confirm `ok: true`, a saved row, and the email in Gmail. Check Reply-To.
   Publish the Contact page and script together once verified.

## Updating the site or Worker

GitHub Pages publishes the Contact page, styles, and browser scripts from
`main`. Publishing to GitHub does not update the Cloudflare Worker.

For changes to `Worker.mjs` or `wrangler.jsonc`, run the tests below. When
ready to release, run `npx.cmd wrangler@4.177.0 deploy` from this directory
in PowerShell. The existing database and inbox secret stay in place.

For the change from two submissions per IP to separate email and IP limits,
run these commands in order once the release is approved. Migration
`0002_submission_email.sql` adds an index to speed up email lookups and
leaves existing entries intact. Check that the migration succeeded before
running the second command.

```powershell
npx.cmd wrangler@4.177.0 d1 migrations apply mcr-artist-submissions --remote
npx.cmd wrangler@4.177.0 deploy
```

Publish the updated Contact page and browser script together through GitHub
Pages. For future form fields, support the old and new forms in the Worker
before publishing the page.

## Submission limits

- Allow two accepted submissions per email address and five per public IP
  in any rolling 12 hours. Artists on shared Wi-Fi share the IP quota.
- Block identical submissions for 24 hours across networks. Compare all
  five trimmed fields, ignoring email capitalization and normalizing line
  endings. Retrying a saved request with its original ID and contents returns
  success without using another slot or sending another email.
- A blocked request gets HTTP 429 with the longest applicable wait in the
  `Retry-After` header. The form keeps the entries and rounds the countdown
  up to whole minutes. Rejected requests do not extend any window.

The scheduled job clears each IP hash after 12 hours and deletes saved
entries after 30 days, including failed deliveries. It leaves Gmail copies alone.

## Find a missing submission

In the Cloudflare dashboard, open D1 → `mcr-artist-submissions` → Console.
Only share database access with people who should see artist details.

```sql
SELECT datetime(created_at, 'unixepoch') AS received_utc, artist, id,
       attempts, last_error, mail_id
FROM submissions ORDER BY created_at DESC LIMIT 25;

SELECT artist, genre, email, music, message
FROM submissions WHERE id = 'paste the full id here';
```

The form confirms once D1 saves the entry. The Worker tries email immediately
and retries failed sends on a five-minute schedule, up to five attempts total.
Check rows with no `mail_id` for errors. A mail ID means Cloudflare accepted
the send. For delivery status, check Cloudflare's Email Routing analytics
or Email Sending activity if the domain uses Email Sending. In Gmail, search
all folders including spam for `in:anywhere "Artist Submission"`. The subject
shows the artist and genre. The submission reference at the bottom of the
email matches the first ten characters of the row ID.

For submissions sent through the previous form, check Gmail for
`in:anywhere ShipMyForm` and the routing activity for the submissions alias.
[ShipMyForm activation](https://shipmyform.com/docs/instant) may be needed
to retrieve held entries within 14 days. The Worker cannot recover those.

## Local tests

Run `node --experimental-sqlite --test Worker.test.mjs` in this directory
with Node.js 22.13 or later. Tests use in-memory SQLite and simulated mail.
For a local Worker, use a dummy `.dev.vars` containing
`SUBMISSIONS_INBOX=local-test@example.org` and run the following commands.

```sh
npx wrangler@4.177.0 d1 migrations apply DB --local
npx wrangler@4.177.0 dev --local --infer-origin-from-routes=false --test-scheduled
```

Use the local Worker origin for test POSTs and the matching `Origin` header.
Wrangler [simulates email locally](https://developers.cloudflare.com/email-service/observability/local-development/sending/).
