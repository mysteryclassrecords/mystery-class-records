"""Rebuild the public sitemap from the site's directory pages."""

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parents[2]


class RobotsParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.noindex = False

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        meta = dict(attrs)
        name = (meta.get("name") or "").strip().lower()
        if name in {"robots", "googlebot"}:
            directives = (meta.get("content") or "").lower().replace(",", " ").split()
            if "noindex" in directives or "none" in directives:
                self.noindex = True


def public_pages(directory):
    for path in directory.iterdir():
        if path.name.startswith(".") or path.is_symlink():
            continue
        if path.is_dir():
            if path.name == "node_modules" or path.relative_to(ROOT).as_posix() in {
                "assets", "tools", "dl", "epk/powdr"
            }:
                continue
            yield from public_pages(path)
        elif path.name == "index.html":
            parser = RobotsParser()
            parser.feed(path.read_text(encoding="utf-8"))
            parser.close()
            if not parser.noindex:
                yield path


def main():
    domain = (ROOT / "CNAME").read_text(encoding="utf-8").strip()
    urls = []
    for page in public_pages(ROOT):
        parts = page.parent.relative_to(ROOT).parts
        path = "".join(quote(part) + "/" for part in parts)
        urls.append(f"https://{domain}/{path}")

    if not domain or not urls:
        raise SystemExit("Missing domain or public pages. Sitemap left unchanged.")

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for url in sorted(urls):
        lines.append(f"  <url><loc>{escape(url)}</loc></url>")
    lines.append("</urlset>")
    sitemap = ROOT / "sitemap.xml"
    sitemap.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {len(urls)} public URLs to {sitemap}")


if __name__ == "__main__":
    main()
