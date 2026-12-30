# Mystery Class Records

These instructions apply throughout the repository.

## Project overview and purpose

Mystery Class Records is a record label website. Visitors can discover artists,
listen to music, watch videos, browse merchandise, and access release downloads
and press materials.

## Technology stack

- Static HTML, CSS, and vanilla JavaScript run directly in the browser.
- Pages load Adobe Fonts through Typekit. Store integrations use the Shopify
  Buy Button SDK. Media integrations include YouTube and Bandcamp.
- GitHub Pages serves the static site. A separate Cloudflare Worker handles
  artist submissions at `/api/submissions`.

## Repository structure

- `index.html` and `home.*.css` define the homepage.
- `about/`, `contact/`, `roster/`, and `store/` contain section landing pages.
  Store uses the shared styles. The other three add local CSS.
- Artist pages live under `roster/<artist>/`, for example `roster/powdr/`.
- `store/<artist>/<product>/index.html` contains individual product pages.
  Use lowercase, hyphenated names and include the format for releases, such as
  `store/garden-ants/workhorse-vinyl/`. Use `mystery-class-records/` for label
  items and `accessories/` for unbranded gear. Match the canonical URL to the
  public directory URL, including the trailing slash.
- `dl/` contains release download pages. `epk/powdr/` contains the press kit.
- `assets/shared-styles/` holds global, header, footer, artist, product,
  download, and press kit styles. `assets/scripts/` holds browser scripts.
- `assets/images/` and `assets/videos/` hold local media. Consult
  `assets/images/artists/naming-conventions.txt` for artist photo categories.
- [ArtistSubmissions](tools/ArtistSubmissions/README.md) covers Worker setup,
  testing, and recovery of submissions from Cloudflare D1.

## Development and build commands

Edit the source files directly. The static site has no install or build step.
The Python preview server serves the form only. Test its endpoint separately
with `node --experimental-sqlite --test tools/ArtistSubmissions/Worker.test.mjs`.

Local stylesheet and script URLs use the first 12 characters of each file's
Git blob ID as `?v=`. On a fresh clone, copy `tools/VersionCSS/pre-commit` to
`.git/hooks/pre-commit` (make it executable on Unix, or integrate it with
an existing hook). The hook needs Python 3 as `python`. It refreshes the
URLs from staged CSS and JavaScript and includes the matching HTML changes
in the commit. For a manual refresh, stage the CSS and JavaScript first, run
`python tools/VersionCSS/VersionCSS.py`, then review and stage the HTML.

For optional image preparation, see [PrepareImage](tools/PrepareImage/README.md).
To sort roster cards by Spotify monthly listeners and refresh
`tools/SortRoster/Report.md`, see [SortRoster](tools/SortRoster/README.md).
Before editing the roster grid, review [the card markup and conflict guidance](tools/SortRoster/README.md#editing-the-roster-html).
The workflow uses the `roster` environment secret `STREAMCLOUT_API_KEY`.
Manual runs are previews. Scheduled runs on the first of each month
commit the changed roster HTML and report on a separate branch, open
and squash-merge a PR under the existing rules, request a Pages build
and check the live roster against the merged revision.
The site has no Python dependency.

For an optional local preview with Python 3, run this from the repository root.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Open `http://127.0.0.1:8000/` and navigate to the affected pages. Stop the
server with Ctrl+C. Serving from the root preserves directory URL behavior.

## Coding standards and conventions

- Prioritize clean, readable, maintainable code. Keep solutions simple, reuse
  existing components and functions, and avoid unnecessary dependencies.
- Limit edits to the requested scope. Preserve existing functionality unless
  explicitly instructed otherwise. Avoid unrelated formatting changes.
- Follow the closest comparable page and match local indentation. HTML and CSS
  commonly use two spaces, section comments, and lowercase hyphenated classes.
  Preserve existing component selectors such as `.mcr-player__audio`.
- Follow the existing PascalCase script filenames and camelCase JavaScript
  identifiers. Match the surrounding script's initialization pattern.
- Keep this file updated when significant architectural changes are made.
  Summarize changes and validation concisely, including potential issues and
  any checks you could not run.

## UI and styling guidelines

- Maintain consistent styling across the site. Start with the shared reset
  and body colors in `global.css` (background `#0B1215`, text `#F3F4F6`).
  Match existing typography using Ringold Sans, Articulat CF, and Coolvetica.
  See `tools/fonts-used.txt` for weights and styles.
- Use `.page-title` for the four landing page headings. Align page content
  with `--page-inset` and use `--section-space` and `--item-gap` for spacing.
  Large displays scale the shared type and layout limits together using rem.
- Preserve stylesheet order. Shared styles precede page styles. Where split,
  load `.base.css`, then `.md.css` (up to 1280px), then `.sm.css` (up to 768px).
  About, Contact, and press kit styles use media queries within their CSS files.
  Download pages use 900px and 480px breakpoints.
- Ensure responsive desktop and mobile layouts. Preserve the header spacer,
  rainbow strip, mobile menu behavior, image alt text, and button labels.

## Testing and validation

Run checks appropriate to each change.

- After page, asset, navigation, catalog or indexing changes, run
  `python tools/ValidateSEO/ValidateSEO.py` from the repository root. If a
  sitemap update is needed, run GenerateSitemap first. Review the findings,
  fix issues introduced by the change and report outstanding issues.
  See [ValidateSEO](tools/ValidateSEO/README.md) for options and limitations.
- Review `git status --short` and `git diff`. Run `git diff --check` for tracked
  edits and inspect new files separately.
- With Node.js available, syntax-check changed standalone scripts using
  `node --check assets/scripts/Carousel.js` with the relevant file path.
- Preview changed pages on desktop and mobile, including widths around the
  affected breakpoints. Check for overflow, broken navigation, missing assets,
  console errors, and failed network requests. Compare against the baseline.
- For shared changes, test representative consumers at different URL depths.
  Exercise affected interactions such as the mobile menu, carousel, audio,
  video embeds, product zoom, and Shopify product and cart controls.

## Deployment workflow

**Never commit, push, or deploy without the user's explicit permission for
that action.**

The root `CNAME` specifies `mysteryclassrecords.com`. Preserve it and the
static directory structure. GitHub Pages builds the site from the root of
`main`. The scheduled [roster workflow](.github/workflows/sort-roster.yml)
explicitly requests the build after its bot merge. Keep its live HTML
check in sync with the roster markup. Verify Pages settings before any
separately authorized release.

## Important architectural decisions

- Each directory's `index.html` defines its page. Headers, footers, and
  merchandise listings repeat across documents. For site-wide requests,
  locate all affected copies. Keep page-specific changes local.
- `global.css` defines the roster and merchandise grids. Keep the white Home
  and Store grids identical. Rainbow-framed grids use their own widths and
  spacing, with up to three columns on artists and four on products. The details
  strip takes 20% of the inner height, with 75% of the strip's width for
  merchandise names and 25% for the price. Its scrolling labels
  share the music player's animation and mobile speed adjustment.
- Keep public page titles, descriptions, canonicals, Open Graph tags and
  JSON-LD in sync with the page. Match each product offer to the displayed
  price and format. Use CSS for visual capitalization.
- Run `python tools/GenerateSitemap/GenerateSitemap.py` to regenerate the root
  `sitemap.xml` when adding, moving, removing or changing the search visibility
  of a page. See [GenerateSitemap](tools/GenerateSitemap/README.md).
  Keep download links, press kits and construction pages marked
  `noindex` and out of the sitemap. Allow crawling in `robots.txt` so search
  engines can read those directives.
- Use root-relative paths for internal navigation and shared assets. Keep
  page-local stylesheets relative to their document. Serve previews from
  the repository root and preserve filename case and query strings.
- Group product images in `assets/images/products/<artist>/<release-or-item>/`.
  Keep all formats together. Use descriptive filenames with the artist, item,
  and applicable format before suffixes such as `-full` and `-hover`.
- Save one WebP thumbnail beside each artist or product photo. Append
  `-thumbnail` to its stem (e.g. `garden-ants-workhorse-vinyl-hover-thumbnail.webp`).
  Keep the long edge at most 800px without upscaling. Use thumbnails for all roster
  and merchandise cards, including hover images. Use full-size files elsewhere.
  For full-size photos, aim for up to 1920px for artists, 1600px for products
  and cover art, 1200px for hover photos, and 2560px for backgrounds.
  Prioritize the first two roster photos and lazy-load the remaining cards.
  Keep merchandise hover images at low priority.
- Scripts depend on specific markup. For example, `MobileHeaderExpand.js`
  toggles the header's `data-expanded` and button's `aria-expanded` together.
  Keep the button before the links for keyboard navigation. The header, rainbow
  strip and spacer share the expanded height in `header.css`.
  `YoutubeEmbed.js` reads `data-youtube-url` from embed elements. Keep markup
  and script selectors in sync.
- The Contact form posts to the Worker. Keep field names and limits in sync
  with `Worker.mjs`. It saves entries before sending email. Each rolling
  12 hours allows two submissions per email and five per public IP. Block
  identical entries for 24 hours and preserve safe retries of the same request.
  Keep the destination in the Worker secret
  `SUBMISSIONS_INBOX`. Support JSON confirmation for `ArtistSubmission.js`
  and a normal POST with a redirect for browsers without JavaScript.
- Product pages include inline Shopify configuration. Keep each product ID
  associated with the intended release and format, and match the component
  container ID to the script's DOM lookup.
