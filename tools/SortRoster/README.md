# SortRoster

SortRoster reorders the cards in `roster/index.html` by Spotify monthly
listeners, highest first. The count measures unique listeners over the
last 28 days. Ties sort by directory name. Unranked artists follow everyone
with a count, including zero.

Each successful sort replaces [Report.md](Report.md), even when the card
order stays the same. It lists the run date, data source, position, artist,
listener count and Spotify link. The date uses Central time on GitHub and
the machine's local date when run locally. The report and its history
are public once committed to the public repository.

## Monthly updates

[Sort roster](../../.github/workflows/sort-roster.yml) is scheduled for
**7:17 a.m. Central on the first of each month**. GitHub runs it against
the latest default branch (`main`). Only scheduled runs can write to GitHub.

1. The workflow fetches listener counts, sorts the cards, writes the report
   and runs ValidateSEO. A failed lookup or validation stops the update.
2. A separate job commits changes to `roster/index.html` and
   `tools/SortRoster/Report.md` together on a new `automation/sort-roster-…`
   branch. An unchanged order can produce a report-only commit. If neither
   file changed, it skips the commit.
3. The bot opens a pull request into `main` and requests a squash merge.
   It checks that `main` still points to the revision it validated and asks
   GitHub to merge only the exact commit it created. Normal branch rules
   apply. No approval or administrator override is issued.
4. A separate job checks that the merged revision is current on `main`.
   It [requests a GitHub Pages build](https://docs.github.com/en/rest/pages/pages#request-a-github-pages-build)
   and waits for a successful deployment for that revision. The explicit
   request is needed because [commits made with the workflow token do not trigger Pages builds](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site).
5. The job compares the live roster section on
   [mysteryclassrecords.com](https://mysteryclassrecords.com/roster/)
   with the HTML in the merged commit. It retries while caches update.
   Comparing just the roster avoids differences from Cloudflare's script
   at the end of the document.

### Checking a run

Open [Sort roster](https://github.com/mysteryclassrecords/mystery-class-records/actions/workflows/sort-roster.yml)
and select the run. The summary links to the PR, Pages deployment and
verified live roster as these steps finish.

- **Before the merge**, a failed API request or validation leaves `main`
  untouched. If GitHub blocks PR creation, check the Actions permission
  below. If the base or PR changed, review the diff and sort the combined
  roster again. Respect any new review or check requirements.
- **After the merge**, a publishing failure leaves the commit on `main`.
  Check the Pages run for that revision. If it is still the latest commit,
  use **Re-run failed jobs** to retry publication without another sort.
  The job reuses an existing running or successful Pages build. If `main`
  advanced, check the newer deployment instead.

GitHub [can delay scheduled jobs or disable them after 60 days of public repository inactivity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

## Editing the roster HTML

Start from the latest `main` and sync again before merging your edits.
The first of the month can bring an automatic reorder. The sorter moves each entire artist link,
including its image and name. Manual positioning lasts only until the
next sort. Put artist-specific content inside the link. Comments, headings
and other elements between cards stay in place.

- **Add an artist** by copying a full card in `roster/index.html` and
  creating its matching `roster/<artist>/index.html`. Use one card per
  artist. Remove unused cards completely because the sorter can also
  match HTML inside comments.
- Keep the opening tag in the form `<a href="/roster/artist-slug/" class="artist-link">`.
  The sorter matches the attribute order, spacing, double quotes and trailing
  slash literally. Use lowercase letters, numbers and hyphens in the slug.
  Keep the display name as plain text in `<p class="artist-block-artist-name">`.
- Use a matching WebP thumbnail. Each card needs exactly one
  `fetchpriority="high"` or `loading="lazy"`. The first two cards get high
  priority and the rest load lazily. When appending a card, use lazy loading.
- In the artist page's `<script type="application/ld+json">`, put the unique
  Spotify **artist** URL in the `sameAs` list for `MusicGroup` or `Person`.
  The visible Spotify button alone does not supply the ID. Omit the URL
  for unreleased artists. They remain visible at the end of the roster.
- Run GenerateSitemap when adding, moving or removing a page, then run
  ValidateSEO. When changing the card template, update the matching code
  in `SortRoster.py` too and test a sort before merging.
- **Resolve conflicts by artist URL.** Keep each artist's name, image and
  URL together. If a monthly PR overlaps your edits, incorporate the latest
  `main` and rerun the sorter on the combined roster. Review both files.
  Avoid replacing newer HTML with a stale download or editing the report
  by hand. If you rename `<main class="roster-section">` or change the
  artist link class, update the live verification step in the workflow too.

## Shared key on GitHub Actions

Developers with write access can start the workflow from GitHub or their
terminal. GitHub runs the copy on `main`. A local checkout does not receive
the secret, and the workflow cannot see uncommitted changes.

### One-time setup for an administrator

1. In [Settings → Environments](https://github.com/mysteryclassrecords/mystery-class-records/settings/environments),
   create an environment called `roster`.
2. Under **Deployment branches and tags**, choose **Selected branches and tags**.
   Add a **Branch** rule for `main` only. Restrict who can change the workflow
   and sorter on `main` through your normal branch protections and reviews.
3. Under **Environment secrets**, select **Add environment secret**. Name it
   `STREAMCLOUT_API_KEY`, paste only the key from your Streamclout download,
   and save. Keep the key file outside the repository.
4. In [Settings → Actions → General](https://github.com/mysteryclassrecords/mystery-class-records/settings/actions),
   under **Workflow permissions**, enable **Allow GitHub Actions to create
   and approve pull requests** and save. Keep default token permissions
   restricted. The workflow creates and merges its own PR without voting.
5. Keep squash merging enabled under **Settings → General → Pull Requests**.
   The current `main` rules require a PR and zero approving reviews. Added
   review requirements can pause the merge. The workflow uses a direct
   merge request, so GitHub's optional **Allow auto-merge** setting is
   unnecessary.
6. Keep [Pages](https://github.com/mysteryclassrecords/mystery-class-records/settings/pages)
   set to **Deploy from a branch**, `main`, `/ (root)`, with the custom
   domain `mysteryclassrecords.com`. Ensure that the `roster` and
   `github-pages` environments permit unattended runs from `main`.
7. Enable Actions and merge the [workflow](../../.github/workflows/sort-roster.yml)
   and sorter into `main`. Use a manual preview to test the Streamclout
   secret. Merging the setup does not run the scheduled jobs immediately.

Only the read-only sort job uses the `roster` environment and its secret.
The commit job requests `contents: write` and `pull-requests: write`.
The publishing job requests `pages: write` plus read access to Actions
and repository contents. Both use GitHub's temporary token. No personal
access token or separate publishing key is needed.

### Preview manually

1. Open [Actions → Sort roster](https://github.com/mysteryclassrecords/mystery-class-records/actions/workflows/sort-roster.yml).
   Choose **Run workflow**, select `main` and start the run.
2. Read the report on the run summary. After SEO validation passes,
   download **sorted-roster** under **Artifacts**.
3. Extract into a separate folder. Compare the two files with your local
   checkout of the same revision. Copy `roster/index.html` and
   `tools/SortRoster/Report.md` into the matching paths when ready.
   Review your changes before including them in a pull request.

Alternatively, use the [GitHub CLI](https://cli.github.com/) from an
authenticated checkout. Replace `RUN_ID` with the numeric ID for your run.

```sh
gh workflow run sort-roster.yml --ref main
gh run list --workflow sort-roster.yml --limit 5
gh run watch RUN_ID --exit-status
gh run download RUN_ID --name sorted-roster --dir ../sorted-roster-RUN_ID
```

Each run uses one Streamclout request per linked artist. Manual previews
do not commit, push or deploy. A new run creates a separate GitHub
artifact. The report path inside it stays the same.

## Run locally with your own key

Use Python 3 from the repository root. This option also works with
changes that have not reached `main` yet.

Download a [Streamclout API key](https://streamclout.io/api) and keep the
file outside the repository. Substitute its path in this command.

```sh
python tools/SortRoster/SortRoster.py --key-file "path/to/STREAMCLOUT_API_KEY.txt"
```

Alternatively, set `STREAMCLOUT_API_KEY` in your local environment and omit
`--key-file`. If a request fails or a count is missing, the tool leaves
the roster and last successful report unchanged.

## Use your own listener counts

To work offline or fill gaps in API coverage, create a CSV with the current
artists and Spotify links. Save it outside the site.

```sh
python tools/SortRoster/SortRoster.py --template ../listeners.csv
```

Fill in `monthly_listeners` for the same date across artists. Use whole
numbers without thousands separators. Keep every artist row and leave a
count blank to mark that artist unranked. The `artist` column identifies
the card. The URL is for reference.

```sh
python tools/SortRoster/SortRoster.py --csv ../listeners.csv
```

## Review local changes

Add `--dry-run` to either sort command to preview the order without
changing the HTML or report. An API preview uses the same number of
requests as an update.
After sorting, run `python tools/ValidateSEO/ValidateSEO.py` and review
`git diff -- roster/index.html tools/SortRoster/Report.md`. In the HTML,
only the card order and image loading priorities should change.
