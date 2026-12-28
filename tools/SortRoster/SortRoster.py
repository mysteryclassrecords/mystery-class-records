"""Sort the static artist cards by Spotify monthly listeners."""

import argparse
import csv
from datetime import date
from html import unescape
import json
import os
from pathlib import Path
import re
from urllib.request import Request, urlopen


ROSTER = Path(__file__).resolve().parents[2] / "roster"
REPORT = Path(__file__).with_name("Report.md")
CARD = re.compile(r'<a href="/roster/([a-z0-9-]+)/" class="artist-link">.*?</a>', re.S)
PRIORITY = re.compile(r'fetchpriority="high"|loading="lazy"')
SPOTIFY = re.compile(r'https://open\.spotify\.com/artist/([a-zA-Z0-9]{22})/?(?:\?.*)?')


def spotify_id(slug):
    html = (ROSTER / slug / "index.html").read_text(encoding="utf-8")
    # The artist's structured data excludes commented-out placeholder links.
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        profile = json.loads(block)
        if profile.get("@type") in {"MusicGroup", "Person"}:
            for link in profile.get("sameAs", []):
                match = SPOTIFY.fullmatch(link)
                if match:
                    return match[1]
    return None


def fetch_counts(artists, key_file):
    key = (key_file.read_text(encoding="utf-8-sig") if key_file
           else os.environ.get("STREAMCLOUT_API_KEY", "")).strip()
    if not key:
        raise ValueError("Supply --key-file, set STREAMCLOUT_API_KEY or use --csv.")
    if not re.fullmatch(r"sc_[A-Za-z0-9_-]+", key):
        raise ValueError("Unexpected Streamclout key format.")

    counts = {}
    for slug, artist_id in artists.items():
        if not artist_id:
            continue
        request = Request(
            f"https://apiv2.streamclout.io/api/v1/artists/{artist_id}",
            headers={
                "User-Agent": "MysteryClassRecords/1.0 (+https://mysteryclassrecords.com/roster/)",
                "Accept": "application/json",
                "Authorization": f"Bearer {key}",
            },
        )
        try:
            with urlopen(request, timeout=30) as response:
                artist = json.load(response)
        except (OSError, ValueError) as error:
            raise ValueError(f"Could not load {slug}. {error}") from error
        if not isinstance(artist, dict) or artist.get("artist_id") != artist_id:
            raise ValueError(f"Unexpected artist response for {slug}.")
        count = artist.get("monthly_listeners")
        if type(count) is not int or count < 0:
            raise ValueError(f"Missing or invalid monthly listeners for {slug}.")
        counts[slug] = count
    return counts


def read_counts(path, artists):
    counts = {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = csv.DictReader(file)
        if not {"artist", "monthly_listeners"}.issubset(rows.fieldnames or []):
            raise ValueError("Expected artist and monthly_listeners columns in CSV.")
        for row in rows:
            if None in row or row["artist"] is None or row["monthly_listeners"] is None:
                raise ValueError(f"Malformed CSV row {rows.line_num}.")
            slug = row["artist"].strip()
            value = row["monthly_listeners"].strip()
            if slug not in artists or slug in counts:
                raise ValueError(f"Unknown or duplicate artist in CSV: {slug}")
            if value and not value.isdecimal():
                raise ValueError(f"Expected a whole listener count for {slug}.")
            counts[slug] = int(value) if value else None
    missing = artists.keys() - counts.keys()
    if missing:
        raise ValueError(f"Missing CSV rows for {', '.join(sorted(missing))}.")
    return {slug: count for slug, count in counts.items() if count is not None}


def write_report(order, cards, artists, counts, source):
    lines = [
        "# Spotify monthly listeners",
        "",
        f"Run date **{date.today().isoformat()}** · Source **{source}**",
        "",
        "| Rank | Artist | Monthly listeners | Spotify profile |",
        "| ---: | --- | ---: | --- |",
    ]
    for position, slug in enumerate(order, 1):
        match = re.search(r'<p class="artist-block-artist-name">([^<]+)</p>', cards[slug])
        name = unescape(match[1]).strip().replace("|", "\\|") if match else slug
        artist_id = artists[slug]
        profile = f"[Open](https://open.spotify.com/artist/{artist_id})" if artist_id else "No link"
        rank = position if slug in counts else "Unranked"
        listeners = f"{counts[slug]:,}" if slug in counts else "—"
        lines.append(f"| {rank} | {name} | {listeners} | {profile} |")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Updated tools/SortRoster/Report.md")


def sort_roster(args):
    page = ROSTER / "index.html"
    html = page.read_bytes().decode("utf-8")
    cards = {m[1]: m[0] for m in CARD.finditer(html)}
    if not cards or len(cards) != html.count('class="artist-link"'):
        raise ValueError("Check the roster for duplicate or unrecognized cards.")
    artists = {slug: spotify_id(slug) for slug in cards}
    ids = [artist_id for artist_id in artists.values() if artist_id]
    if len(ids) != len(set(ids)):
        raise ValueError("Multiple artists share a Spotify ID. Check their sameAs links.")

    if args.template:
        with args.template.open("x", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["artist", "monthly_listeners", "spotify_url"])
            for slug, artist_id in sorted(artists.items()):
                url = f"https://open.spotify.com/artist/{artist_id}" if artist_id else ""
                writer.writerow([slug, "", url])
        return

    counts = read_counts(args.csv, artists) if args.csv else fetch_counts(artists, args.key_file)
    if not counts:
        raise ValueError("No listener counts available.")
    order = sorted(cards, key=lambda slug: (-counts.get(slug, -1), slug))
    replacements = []
    for index, slug in enumerate(order):
        priority = 'fetchpriority="high"' if index < 2 else 'loading="lazy"'
        card, changes = PRIORITY.subn(priority, cards[slug])
        if changes != 1:
            raise ValueError(f"Check the image priority on the {slug} card.")
        replacements.append(card)
        print(f"{slug}: {counts.get(slug, 'unranked')}")

    # Replace whole links in place to preserve surrounding whitespace and line endings.
    ordered = iter(replacements)
    updated = CARD.sub(lambda match: next(ordered), html)
    if updated == html:
        print("Roster already in order.")
    elif not args.dry_run:
        page.write_bytes(updated.encode("utf-8"))
        print("Updated roster/index.html")
    if not args.dry_run:
        write_report(order, cards, artists, counts, "CSV" if args.csv else "Streamclout")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--key-file", type=Path, help="Read a Streamclout API key from a local file.")
    source.add_argument("--template", type=Path, help="Create a blank listener CSV and exit.")
    source.add_argument("--csv", type=Path, help="Use a completed CSV instead of Streamclout.")
    parser.add_argument("--dry-run", action="store_true", help="Preview the order without writing files.")
    try:
        sort_roster(parser.parse_args())
    except (OSError, ValueError, csv.Error) as error:
        raise SystemExit(f"Could not sort roster. {error}") from error


if __name__ == "__main__":
    main()
