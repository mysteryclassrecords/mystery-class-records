# ValidateSEO

Double-click `ValidateSEO.bat` on Windows to check the local site. The window
stays open until you press a key. The tool uses Python 3.9 or later and the
standard library. It runs offline and leaves the site unchanged.

From the repository root, run any of these commands.

| Command | Result |
| --- | --- |
| `python tools/ValidateSEO/ValidateSEO.py` | Print the findings |
| `python tools/ValidateSEO/ValidateSEO.py --report` | Also save a timestamped text file in `tools/ValidateSEO/reports/` |
| `python tools/ValidateSEO/ValidateSEO.py --no-color` | Disable terminal colors |

Reports are ignored by Git and may contain unlisted page paths. Keep them
local. The tool never publishes changes or sends data to a third party.

## Reading the results

Open the reported file at the indicated line when available. For example,
`store/index.html:65` means line 65 of the store page. If two prices disagree,
check the intended price before changing either one.

- **Errors** identify broken references, conflicting data or missing required
  parts of this site's templates. Any error gives the command exit code 1.
- **Warnings** flag likely mistakes that need review, such as an unfamiliar
  format or artist spelling. Intentional exceptions may be fine.
- **Suggestions** include titles over 70 characters and descriptions over
  170 characters. These are local review thresholds. Search previews vary.

Warnings and suggestions alone give exit code 0. Colors are enabled on
supported terminals and omitted from saved reports and redirected output.

## Coverage

- Page titles, descriptions, duplicate metadata, capitalization, headings,
  canonical URLs, Open Graph fields and primary images.
- Local HTML and CSS references, filename case, anchors, image alt attributes,
  thumbnail pairs, card loading priorities and links from the homepage.
- JSON-LD syntax, homepage identity, artist profiles, product names, photos,
  prices, currency, offer URLs and breadcrumbs.
- Roster and merchandise cards, release formats, dropdown destinations,
  Shopify product IDs and buy button container IDs.
- Sitemap coverage, duplicates, stale URLs, crawl restrictions and the sitemap
  address in `robots.txt`. Expected URLs come from `CNAME` and the page paths.

The checker expects public directory pages except for downloads, press kits,
the construction placeholder and pages redirecting to it. It checks those
exceptions for `noindex` separately so accidentally adding `noindex` to a
public page is still reported. Hidden files, tools and dependencies are skipped.

When you change a page URL or its search visibility, run
[GenerateSitemap](../GenerateSitemap/README.md) before validating.

## Limits

The checks follow the current static templates. They do not run JavaScript,
open external links, read live Shopify data, inspect rendered layouts, or
predict Google indexing or rankings. The tool compares text, URLs and file
names. It cannot confirm what a photo shows or which of two prices is correct.
If you change the templates, review the corresponding checks in
`ValidateSEO.py` as well.
