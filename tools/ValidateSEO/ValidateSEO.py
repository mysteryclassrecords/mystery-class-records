"""Offline checks for the static Mystery Class Records website."""

import argparse
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import quote, unquote, urljoin, urlsplit
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
VOID = set("area base br col embed hr img input link meta param source track wbr".split())
FORMATS = {"cd", "cassette", "vinyl"}
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
SEVERITIES = {"ERROR": 31, "WARNING": 33, "SUGGESTION": 36}
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def words(value):
    return " ".join(re.findall(r"\w+", str(value).casefold()))


def page_path(path):
    return "/" + quote(path.removesuffix("index.html") if Path(path).name == "index.html" else path)


def matches_product(title, name):
    # Store headings can omit details or use album initials on merchandise.
    title = re.sub(r"\bociw\b", "of course i will", words(title))
    tokens = iter(words(name).split())
    return bool(title) and all(word in tokens for word in title.split())


def price(value):
    try:
        number = Decimal(str(value).strip().removeprefix("$"))
        if number.is_finite() and number >= 0:
            return number
    except InvalidOperation:
        pass
    return None


def location(path, line):
    return f"{path}:{line}"


@dataclass
class Element:
    tag: str
    attrs: dict
    line: int
    text: str = ""
    children: list = field(default_factory=list)

    def get(self, key):
        return self.attrs.get(key, "")

    def has(self, cls):
        return cls in self.get("class").split()

    def find(self, tag=None, cls=None):
        for child in self.children:
            if (not tag or child.tag == tag) and (not cls or child.has(cls)):
                yield child
            yield from child.find(tag, cls)

    def first(self, cls):
        return next(self.find(cls=cls), Element("", {}, self.line))


class Page(HTMLParser):
    """Collect active elements with source lines. Never execute inline scripts."""

    def __init__(self, path, html):
        super().__init__()
        self.path = path
        self.url = page_path(path)
        self.root = Element("document", {}, 1)
        self.stack = [self.root]
        self.feed(html)
        self.close()
        self.head = next(self.root.find("head"), Element("head", {}, 1))
        self.meta = defaultdict(list)
        for node in self.head.find("meta"):
            self.meta[(node.get("name") or node.get("property")).strip().lower()].append(node)
        directives = {
            token for key in ("robots", "googlebot") for node in self.meta[key]
            for token in re.split(r"[\s,]+", node.get("content").lower())
        }
        self.noindex = bool(directives & {"noindex", "none"})
        self.private = (
            path.startswith(("dl/", "epk/")) or path.endswith("under-construction.html")
            or any("/assets/scripts/under-construction.html" in s.text
                   for s in self.root.find("script"))
        )
        self.product = self.url.startswith("/store/") and self.url != "/store/"
        self.artist = self.url.startswith("/roster/") and self.url != "/roster/"
        self.links = set()
        self.title = ""
        self.description = ""
        self.image = ""

    def handle_starttag(self, tag, attrs):
        node = Element(tag, {k: v or "" for k, v in attrs}, self.getpos()[0])
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                if tag not in {"script", "style"}:
                    self.stack[i - 1].text += self.stack[i].text
                del self.stack[i:]
                break

    def handle_data(self, data):
        self.stack[-1].text += data

    def where(self, node):
        return location(self.path, node.line)


class Audit:
    def __init__(self, root):
        self.root = root
        self.files = set()
        self.pages = {}
        self.findings = defaultdict(list)
        self.seen = defaultdict(dict)
        self.references = 0

    def error(self, where, message):
        self.findings["ERROR"].append((where, message))

    def warn(self, where, message):
        self.findings["WARNING"].append((where, message))

    def suggest(self, where, message):
        self.findings["SUGGESTION"].append((where, message))

    def unique(self, kind, value, where):
        key = " ".join(value.casefold().split())
        if key and key in self.seen[kind]:
            self.error(where, f"Duplicate {kind}. Check the copy at {self.seen[kind][key]}.")
        elif key:
            self.seen[kind][key] = where

    def read(self, path):
        try:
            return (self.root / path).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            self.error(path, f"Could not read file. {exc}")
            return ""

    def run(self):
        self.domain = self.read("CNAME").strip().lower()
        if not re.fullmatch(r"[\w.-]+\.[a-z]+", self.domain):
            self.error("CNAME", "Expected the public hostname without a scheme or path.")
            return
        self.origin = "https://" + self.domain
        for folder, dirs, files in os.walk(self.root, onerror=self.walk_error):
            parent = Path(folder)
            dirs[:] = [d for d in dirs if not d.startswith(".") and d != "node_modules"
                       and not (parent == self.root and d == "tools")]
            for name in files:
                path = parent / name
                if not name.startswith(".") and not path.is_symlink():
                    self.files.add(path.relative_to(self.root).as_posix())

        self.casing = {name.casefold(): name for name in sorted(self.files)}
        for path in sorted(self.files):
            if path.endswith(".html"):
                page = Page(path, self.read(path))
                self.pages[page.url] = page
            elif path.endswith(".css"):
                self.css_links(path, self.read(path), 1)

        self.public = {url for url, page in self.pages.items() if not page.private}
        for page in self.pages.values():
            if page.private != page.noindex:
                action = "Add noindex to this private or construction page" if page.private else (
                    "Unexpected noindex on a public page. Check its search visibility")
                self.error(page.path, action + ".")
            self.page_links(page)
            if page.private:
                continue
            self.metadata(page)
            self.structured_data(page)
            if page.product:
                self.product_checks(page)
            if page.artist and not re.fullmatch(f"/roster/{SLUG}/", page.url):
                self.warn(page.path, "Use /roster/lowercase-artist-name/ for artist pages.")
            self.cards(page)
        self.reachability()
        self.thumbnails()
        self.indexing()

    def walk_error(self, exc):
        self.error(exc.filename, f"Directory could not be scanned. {exc.strerror}")

    def reference(self, path, line, value):
        """Return a site-relative directory URL or asset path for a local reference."""
        if not value:
            return None
        where = location(path, line)
        try:
            url = urlsplit(urljoin(self.origin + "/" + quote(path), value.strip()))
        except ValueError:
            self.error(where, f"Malformed URL {value!r}.")
            return None
        if url.scheme not in ("https", "http") or url.hostname != self.domain:
            return None
        self.references += 1
        target = unquote(url.path).lstrip("/")
        if not target or target.endswith("/"):
            target += "index.html"
        elif target not in self.files and (target + "/index.html").casefold() in self.casing:
            self.warn(where, f"Add the trailing slash to /{target}/.")
            target += "/index.html"
        if target not in self.files:
            actual = self.casing.get(target.casefold())
            if actual:
                self.error(where, f"Filename case mismatch for {target}. Use {actual}.")
            else:
                self.error(where, f"Missing local target {target}. Fix the URL or restore the file.")
            return None
        page_url = page_path(target)
        if url.fragment and page_url in self.pages and not url.fragment.startswith(":~:"):
            anchor = unquote(url.fragment)
            if not any(e.get("id") == anchor or (e.tag == "a" and e.get("name") == anchor)
                       for e in self.pages[page_url].root.find()):
                self.warn(where, f"Check the missing anchor #{anchor} on {page_url}.")
        return page_url

    def css_links(self, path, source, line):
        css = re.sub(r"/\*.*?\*/", lambda m: "\n" * m[0].count("\n"), source, flags=re.S)
        for m in re.finditer(r"""(?:url\(\s*|@import\s+)['"]?([^'")\s]+)""", css, re.I):
            if not m[1].startswith("#"):
                self.reference(path, line + css.count("\n", 0, m.start()), m[1])

    def page_links(self, page):
        for node in page.root.find():
            where = page.where(node)
            for key in ("src", "href", "poster", "data-src"):
                if key in node.attrs and node.get("rel") != "canonical":
                    target = self.reference(page.path, node.line, node.get(key))
                    if node.tag == "a" and key == "href" and target in self.public:
                        page.links.add(target)
            if node.tag == "option":
                self.reference(page.path, node.line, node.get("value"))
            if node.tag == "a" and "href" in node.attrs and not node.get("href").strip():
                self.warn(where, "Supply the missing link destination.")
            srcset = node.get("srcset")
            if srcset and "data:" not in srcset:
                for source in srcset.split(","):
                    if source.strip():
                        self.reference(page.path, node.line, source.split()[0])
            if "onclick" in node.attrs:
                for href in re.findall(r"""location\.href\s*=\s*['"]([^'"]+)""", node.get("onclick")):
                    self.reference(page.path, node.line, href)
            if node.get("style") or node.tag == "style":
                self.css_links(page.path, node.get("style") or node.text, node.line)
            if node.tag == "script" and "src" in node.attrs and not node.get("src").strip():
                self.error(where, "Missing script src. Supply the script path.")
            if node.tag != "img":
                continue
            if not node.get("src"):
                self.error(where, "Missing image src. Supply the image path.")
            if "alt" not in node.attrs:
                self.warn(where, 'Missing alt attribute. Use alt="" for decorative images.')
            elif node.has("artist-image") and not node.get("alt").strip():
                self.warn(where, "Add an alternative description for the artist photo.")
            if node.has("artist-block-image") or node.has("merch-block-product-image"):
                if not re.search(r"-thumbnail\.webp(?:[?#]|$)", node.get("src")):
                    self.warn(where, "Use the -thumbnail.webp version on this grid card.")
                if node.has("hover-image") and node.get("fetchpriority") != "low":
                    self.warn(where, 'Give the hover image fetchpriority="low".')
                if node.has("merch-block-product-image") and node.get("loading") != "lazy":
                    if node.get("fetchpriority") != "high" or node.has("hover-image"):
                        self.suggest(where, 'Use loading="lazy" for secondary merchandise images.')

        for i, image in enumerate(page.root.find("img", "artist-block-image")):
            if i < 2 and (image.get("fetchpriority") != "high" or image.get("loading") == "lazy"):
                self.warn(page.where(image), "Prioritize the first two roster images without lazy loading.")
            if i >= 2 and image.get("loading") != "lazy":
                self.warn(page.where(image), 'Use loading="lazy" after the first two roster images.')

    def thumbnails(self):
        for path in sorted(self.files):
            if not path.startswith(("assets/images/products/", "assets/images/artists/")):
                continue
            photo = Path(path)
            if photo.suffix.lower() not in {".webp", ".jpg", ".jpeg", ".png"}:
                continue
            if re.search(r"-(thumbnail|background|latest-release|effect\d*|hero)$", photo.stem):
                continue
            if photo.name.startswith("rainbow-container-"):
                continue
            thumbnail = photo.with_name(photo.stem + "-thumbnail.webp")
            if thumbnail.as_posix() not in self.files:
                self.warn(path, f"Create a matching {thumbnail.name} with PrepareImage.")

    def reachability(self):
        if "/" not in self.public:
            self.error("index.html", "Missing public homepage. Restore the root index.html.")
            return
        queue = ["/"]
        reached = set()
        while queue:
            url = queue.pop()
            if url not in reached:
                reached.add(url)
                queue.extend(self.pages[url].links - reached)
        for url in sorted(self.public - reached):
            self.warn(self.pages[url].path, "Unreachable from the homepage. Add a public link.")

    def metadata(self, page):
        url = self.origin + page.url

        def single(nodes, label, attr=None):
            nodes = list(nodes)
            if len(nodes) > 1:
                self.error(page.where(nodes[1]), f"Multiple {label} entries. Keep just one.")
            node = nodes[0] if nodes else page.head
            value = (node.get(attr) if attr else node.text).strip() if nodes else ""
            if not value:
                self.error(page.where(node), f"Missing {label}. Add it to the page head.")
            return value, page.where(node)

        page.title, title_at = single(page.head.find("title"), "title")
        page.description, desc_at = single(page.meta["description"], "meta description", "content")
        for name, value, where, limit in (
            ("title", page.title, title_at, 70),
            ("description", page.description, desc_at, 170),
        ):
            self.unique(name, value, where)
            if len(value) > limit:
                self.suggest(where, f"Long {name} ({len(value)} characters). Consider shortening it.")
            caps = [w for w in re.findall(r"[A-Za-z]+", value) if w.isupper()
                    and len(w) >= 3 and w not in {"MCR", "DIY", "OKC", "USA", "NFC", "MP3"}]
            if caps:
                self.warn(where, f"Review all caps in {name} ({', '.join(caps)}). Keep artist styling.")
        canonical, where = single(
            (n for n in page.head.find("link") if "canonical" in n.get("rel").lower().split()),
            "canonical link", "href")
        if canonical and canonical != url:
            self.error(where, f"Incorrect canonical {canonical!r}. Use {url}.")
        for key, expected in (("og:title", page.title), ("og:url", url), ("og:type", "website"),
                              ("og:site_name", "Mystery Class Records"), ("og:image", None)):
            value, where = single(page.meta[key], key, "content")
            if value and expected and value != expected:
                self.warn(where, f"Update {key} to {expected!r}.")
            if key == "og:image" and value:
                page.image = value
                if not value.startswith(self.origin + "/"):
                    self.warn(where, "Use the absolute public URL of a local preview image.")
                self.reference(page.path, page.meta[key][0].line, value)
        if page.meta["og:description"] and page.meta["og:description"][0].get("content") != page.description:
            self.warn(page.where(page.meta["og:description"][0]), "Check og:description against the meta description.")
        headings = list(page.root.find("h1"))
        if len(headings) != 1:
            self.warn(page.path, f"Expected one main heading. Found {len(headings)} h1 elements.")

    def entities(self, page):
        entities = {}
        for script in page.root.find("script"):
            if script.get("type").lower() != "application/ld+json":
                continue
            where = page.where(script)
            try:
                data = json.loads(script.text)
            except json.JSONDecodeError as exc:
                self.error(location(page.path, script.line + exc.lineno - 1),
                           f"Invalid JSON-LD. {exc.msg} at column {exc.colno}.")
                continue
            context = data.get("@context") if isinstance(data, dict) else None
            items = data.get("@graph", [data]) if isinstance(data, dict) else data
            if not isinstance(items, list):
                self.error(where, "Expected a JSON-LD object or list of objects.")
                continue
            for item in items:
                if not isinstance(item, dict) or not isinstance(item.get("@type"), str):
                    self.error(where, "Supply a JSON-LD object with a string @type.")
                    continue
                kind = item["@type"]
                if item.get("@context", context) not in ("https://schema.org", "https://schema.org/"):
                    self.warn(where, f"Check the {kind} JSON-LD @context. Expected https://schema.org.")
                if kind in entities:
                    self.warn(where, f"Check repeated {kind} structured data.")
                entities[kind] = (item, where)
        return entities

    def structured_data(self, page):
        url = self.origin + page.url
        entities = self.entities(page)
        if page.url == "/":
            for kind in ("Organization", "WebSite"):
                entity, where = entities.get(kind, ({}, page.path))
                if entity.get("url") != url or entity.get("name") != "Mystery Class Records":
                    self.error(where, f"Set the {kind} name and homepage URL in JSON-LD.")
            org, where = entities.get("Organization", ({}, page.path))
            if isinstance(org.get("logo"), str) and org["logo"]:
                self.reference(page.path, 1, org["logo"])
            elif org:
                self.warn(where, "Supply the label logo URL in the Organization data.")
        if not (page.product or page.artist):
            return

        section = "Store" if page.product else "Roster"
        expected = "Product" if page.product else "MusicGroup"
        if page.artist and "Person" in entities:
            expected = "Person"
        item, where = entities.get(expected, ({}, page.path))
        if not item:
            label = "Product" if page.product else "MusicGroup or Person"
            self.error(where, f"Missing {label} JSON-LD. Use the matching page template.")
        crumb, at = entities.get("BreadcrumbList", ({}, page.path))
        trail = crumb.get("itemListElement")
        if not (isinstance(trail, list) and len(trail) == 2 and all(isinstance(x, dict) for x in trail)
                and [x.get("position") for x in trail] == [1, 2]
                and all(x.get("@type") == "ListItem" for x in trail)
                and trail[0].get("name") == section
                and trail[0].get("item") == self.origin + "/" + section.lower() + "/"
                and trail[1].get("item", url) == url and trail[1].get("name")):
            self.error(at, f"Missing or incorrect breadcrumbs. Use {section} followed by this page.")
        elif item and words(trail[1]["name"]) != words(item.get("name")):
            self.warn(at, "Match the final breadcrumb to the JSON-LD name.")

        container = page.root.first("product-image") if page.product else page.root
        image = next(container.find("img", None if page.product else "artist-image"), None)
        if not image or not image.get("src"):
            self.error(page.path, "Missing primary photo. Check the page template.")
        else:
            if not image.get("alt").strip() and page.product:
                self.warn(page.where(image), "Describe the product in the image alt text.")
            try:
                primary = urljoin(url, image.get("src"))
            except ValueError:
                return  # The URL was already reported by page_links.
            if page.image != primary or (item and item.get("image") != primary):
                self.error(where, f"Match og:image and JSON-LD image to {primary}.")
            folder = page.url.split("/")[2]
            category = "products" if page.product else "artists"
            if f"/images/{category}/{folder}/" not in primary or "-thumbnail." in primary:
                self.warn(page.where(image), "Check the primary image folder and use a full-size photo.")
        if not item:
            return

        name = item.get("name")
        if not isinstance(name, str) or not words(name) or words(name) not in words(page.title):
            self.warn(where, "Check the JSON-LD name against the page title.")
        if page.artist:
            artist = page.root.first("artist-name").text.strip()
            if not artist or name != artist or item.get("url") != url:
                self.error(where, f"Match the artist name {artist!r} and URL {url} in JSON-LD.")
            if words(artist) != words(page.url.split("/")[2]):
                self.warn(where, "Verify that this artist matches the roster directory.")
            links = {a.get("href").split("?")[0] for a in page.root.first("artist-social-icons").find("a")}
            profiles = item.get("sameAs", [])
            if not isinstance(profiles, list) or any(not isinstance(u, str) or u.split("?")[0] not in links
                                                      for u in profiles):
                self.warn(where, "Check sameAs URLs against this artist's profile links.")
            return

        self.product_data(page, item, where, image)

    def product_data(self, page, item, where, image):
        url = self.origin + page.url
        name = item.get("name")
        if item.get("description") != page.description:
            self.warn(where, "Match the Product description to the meta description.")
        offer = item.get("offers")
        if not isinstance(offer, dict) or offer.get("@type") != "Offer":
            self.error(where, "Add one Product Offer with the displayed price and URL.")
            return
        if offer.get("url") != url or offer.get("priceCurrency") != "USD":
            self.error(where, f"Use USD and {url} for the product offer.")
        shown = page.root.first("product-price").text.strip()
        if price(shown) is None:
            self.error(page.path, "Supply a valid displayed price in .product-price.")
        elif price(shown) != price(offer.get("price")):
            self.error(where, f"Offer price {offer.get('price')!r} should match {shown!r} on the page.")
        fmt = page.url.rstrip("/").split("-")[-1]
        if fmt in FORMATS:
            for label, value in (("title", page.title), ("Product name", name),
                                 ("photo", image.get("src") if image else "")):
                if fmt not in words(value).split():
                    self.warn(where, f"Check the {label} for the {fmt} format.")
        product = page.root.first("product-title").text.strip()
        if not matches_product(product, name):
            self.warn(where, f"Check the Product name against the displayed title {product!r}.")
        folder, slug = page.url.split("/")[2], page.url.split("/")[-2]
        if words(folder) not in words(page.title) or not matches_product(
                page.root.first("product-artist").text, page.title):
            self.warn(page.path, "Check the displayed artist, page title and product directory.")
        if image and slug not in image.get("src"):
            self.warn(page.where(image), f"Check that the main product image shows {slug}.")
        if fmt not in FORMATS and re.search(r"\b(?:CD|Cassette|Vinyl)\b", str(name), re.I):
            self.warn(page.path, "Check whether the release format is missing from the product URL.")

    def product_checks(self, page):
        if not re.fullmatch(f"/store/{SLUG}/{SLUG}/", page.url):
            self.warn(page.path, "Use /store/artist-name/product-name-format/ for products.")
        options = list(page.root.first("product-dropdown").find("option"))
        variants = {re.sub(r"-(cd|cassette|vinyl)/$", f"-{fmt}/", page.url)
                    for fmt in FORMATS} & self.public
        if len(variants) > 1:
            missing = variants - {opt.get("value") or page.url for opt in options}
            for url in sorted(missing):
                self.warn(page.path, f"Missing format dropdown option for {url}.")
        for option in options:
            fmt = option.text.strip().lower()
            if fmt not in FORMATS:
                self.warn(page.where(option), f"Check format label {option.text!r}.")
                continue
            target = re.sub(r"-(cd|cassette|vinyl)/$", f"-{fmt}/", page.url)
            if target not in self.public or (option.get("value") or page.url) != target or (
                    "selected" in option.attrs and target != page.url):
                self.error(page.where(option), f"Wrong format dropdown target. {fmt} should point to {target}.")
        self.shopify(page)

    def shopify(self, page):
        components = []
        for script in page.root.find("script"):
            match = re.search(r"""createComponent\(\s*['"]product['"]\s*,\s*\{""", script.text)
            if match:
                components.append((script, match.end()))
        if len(components) != 1:
            self.warn(page.path, "Expected one inline Shopify product initializer. Check the buy button.")
            return
        script, start = components[0]
        config = script.text[start:]
        where = location(page.path, script.line + script.text.count("\n", 0, start))
        product = re.search(r"""['"]?\bid\b['"]?\s*:\s*['"]?(\d+)['"]?\s*[,}]""", config)
        lookup = re.search(r"""getElementById\(\s*['"]([^'"]+)['"]""", config)
        if product:
            self.unique("Shopify product ID " + product[1], product[1], where)
        else:
            self.error(where, "Check the numeric Shopify product ID.")
        if not lookup or sum(n.get("id") == lookup[1] for n in page.root.find()) != 1:
            self.error(where, "Match Shopify getElementById to exactly one product container.")

    def cards(self, page):
        for card in page.root.find("a"):
            if not (card.has("artist-link") or card.has("merch-link")):
                continue
            where = page.where(card)
            href = card.get("href")
            target = self.pages.get(href)
            if not target or target.private or target.product != card.has("merch-link") or (
                    target.artist != card.has("artist-link")):
                self.error(where, f"Use a public matching directory URL for this card ({href!r}).")
                continue
            images = list(card.find("img"))
            if not images:
                self.warn(where, "Add a card thumbnail.")
            folder = href.split("/")[2]
            if any("/" + folder + "/" not in img.get("src") for img in images):
                self.warn(where, f"Check the card images against {href}.")
            if target.artist:
                artist = target.root.first("artist-name").text
                if words(card.first("artist-block-artist-name").text) != words(artist):
                    self.error(where, f"Roster card name does not match {href}.")
                continue
            shown = target.root.first("product-price").text.strip()
            amount = card.first("merch-block-price")
            if price(shown) is None or price(amount.text) != price(shown):
                self.error(page.where(amount), f"Card price {amount.text.strip()!r} differs from "
                           f"{shown!r} on {href}. Reconcile both prices.")
            title = words(target.root.first("product-title").text)
            label = words(card.first("merch-block-product-name").text)
            fmt = href.rstrip("/").split("-")[-1]
            expected = {title}
            if fmt in FORMATS:
                expected.add(title + " " + fmt)
            if label not in expected:
                self.warn(where, f"Check the card title and format against {href}.")
            artist = words(card.first("merch-block-artist-name").text)
            if artist not in {words(target.root.first("product-artist").text), words(folder)}:
                self.warn(where, f"Check the merchandise artist against {href}.")
            if any(href.split("/")[-2] not in img.get("src") for img in images):
                self.warn(where, f"Check that the card images match the product at {href}.")

    def indexing(self):
        robots = self.read("robots.txt")
        directives = [line.split("#", 1)[0].strip() for line in robots.splitlines()]
        if not any(re.fullmatch(r"(?i:sitemap)\s*:\s*" + re.escape(self.origin + "/sitemap.xml"), line)
                   for line in directives):
            self.error("robots.txt", f"Add Sitemap: {self.origin}/sitemap.xml")
        if not any(re.fullmatch(r"(?i:user-agent)\s*:\s*\*", line) for line in directives):
            self.warn("robots.txt", "Check the default User-agent: * group.")
        for i, line in enumerate(directives, 1):
            if re.match(r"(?i:disallow)\s*:\s*\S", line):
                self.warn(location("robots.txt", i), "Review this crawl restriction. Keep noindex pages crawlable.")

        xml = self.read("sitemap.xml")
        try:
            sitemap = ET.fromstring(xml)
        except ET.ParseError as exc:
            self.error(location("sitemap.xml", exc.position[0]), f"Invalid sitemap XML. {exc}")
            return
        if sitemap.tag != SITEMAP_NS + "urlset":
            self.error("sitemap.xml", "Restore the sitemap urlset namespace. Run GenerateSitemap.")
            return
        expected = {self.origin + url for url in self.public}
        listed = set()
        for entry in sitemap.findall(SITEMAP_NS + "url"):
            url = entry.findtext(SITEMAP_NS + "loc", "").strip()
            if url in listed:
                self.error("sitemap.xml", f"Duplicate URL {url}. Run GenerateSitemap.")
            if url not in expected:
                self.error("sitemap.xml", f"Unexpected, private or stale URL {url!r}. Run GenerateSitemap.")
            listed.add(url)
        for url in sorted(expected - listed):
            self.error("sitemap.xml", f"Missing {url}. Run GenerateSitemap.")

    def report(self, color=False):
        lines = ["Mystery Class Records | SEO validation", ""]
        public = [p for p in self.pages.values() if not p.private]
        lines.append(f"{len(self.pages)} HTML pages, {len(public)} expected public pages, "
                     f"{sum(p.artist for p in public)} artists, {sum(p.product for p in public)} products")
        lines.append(f"{self.references} local references checked")
        for level, code in SEVERITIES.items():
            entries = self.findings[level]
            if not entries:
                continue
            heading = f"{level} ({len(entries)})"
            lines.extend(["", f"\033[{code}m{heading}\033[0m" if color else heading])
            for where, message in entries:
                lines.append(f"  {where}\n    {message}")
        lines.extend(["", " | ".join(f"{k.lower()}s: {len(self.findings[k])}" for k in SEVERITIES)])
        if self.findings["ERROR"]:
            lines.append("Review the errors before publishing.")
        else:
            lines.append("No errors found in the local checks.")
        return "\n".join(lines)


def terminal_color():
    if "NO_COLOR" in os.environ or not sys.stdout.isatty():
        return False
    if os.name != "nt":
        return True
    import ctypes
    import msvcrt
    handle = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdout.fileno()))
    mode = ctypes.c_ulong()
    kernel = ctypes.windll.kernel32
    return bool(kernel.GetConsoleMode(handle, ctypes.byref(mode))
                and kernel.SetConsoleMode(handle, mode.value | 4))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", action="store_true", help="Save a text copy in reports/")
    parser.add_argument("--no-color", action="store_true", help="Disable terminal colors")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")
    audit = Audit(ROOT)
    audit.run()
    print(audit.report(not args.no_color and terminal_color()))
    if args.report:
        folder = Path(__file__).resolve().parent / "reports"
        file = folder / datetime.now().strftime("SEO-%Y%m%d-%H%M%S-%f.txt")
        try:
            folder.mkdir(exist_ok=True)
            with file.open("x", encoding="utf-8") as report:
                print(audit.report(), file=report)
        except OSError as exc:
            sys.exit(f"Unable to save report. {exc}")
        print(f"Saved {file}")
    return int(bool(audit.findings["ERROR"]))


if __name__ == "__main__":
    sys.exit(main())
