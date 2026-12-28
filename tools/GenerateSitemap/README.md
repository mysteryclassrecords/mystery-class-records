# GenerateSitemap

Run this tool after adding, moving, removing or changing the search visibility
of a page. Editing text, photos or prices at the same URL needs no sitemap update.

On Windows, double-click `GenerateSitemap.bat`. You can also run this command
from the repository root with Python 3. No extra packages are needed.

```sh
python tools/GenerateSitemap/GenerateSitemap.py
```

The tool rebuilds the root `sitemap.xml` from `CNAME` and the directories
containing `index.html`. It skips pages marked `noindex` or `none` for robots
or Googlebot. It also skips `dl/`, `epk/powdr/`, `assets/`, `tools/`, hidden
paths, symbolic links and `node_modules/`.

Review the generated sitemap alongside your page changes. Running the tool
only updates the local file. It does not publish anything.
