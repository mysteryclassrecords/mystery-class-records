"""Refresh local stylesheet and script URLs using staged Git blob IDs."""

import argparse
import io
import posixpath
import re
import subprocess
from pathlib import Path


ASSET_URL = re.compile(
    rb'(<(?:link\b[^>]*?\shref|script\b[^>]*?\ssrc)\s*=\s*["\'])'
    rb'(?!https?:|//)([^"\'?#]+\.(?:css|js))(?:\?v=[\w.-]+)?(["\'])',
    re.IGNORECASE,
)


def git(*args, data=None):
    return subprocess.check_output(["git", *args], input=data)


def refresh(page, source, versions):
    def replace(match):
        url = match[2].decode()
        path = posixpath.normpath(posixpath.join(posixpath.dirname(page), url)).lstrip("/")
        if path not in versions:
            return match[0]
        return match[1] + match[2] + b"?v=" + versions[path] + match[3]

    return ASSET_URL.sub(replace, source)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true", help="Update the Git index too")
    args = parser.parse_args()
    versions = {}
    pages = {}
    for row in git("ls-files", "--stage", "-z", "--", "*.css", "*.js", "*.html").split(b"\0"):
        if not row:
            continue
        meta, name = row.split(b"\t", 1)
        mode, blob, stage = meta.split()
        path = name.decode()
        if stage != b"0":
            raise SystemExit(f"Resolve conflicts in {path} first.")
        if path.endswith((".css", ".js")):
            versions[path] = blob[:12]
        else:
            pages[path] = (mode, blob)

    # Read staged pages together. Never stage whole files from the working tree.
    requests = b"".join(blob + b"\n" for _, blob in pages.values())
    blobs = io.BytesIO(git("cat-file", "--batch", data=requests))
    updates = []
    for page, (mode, _) in pages.items():
        size = int(blobs.readline().split()[-1])
        source = blobs.read(size)
        blobs.read(1)  # Newline after each blob
        updated = refresh(page, source, versions)
        if args.staged:
            if source == updated:
                continue
            new_blob = git("hash-object", "-w", "--stdin", data=updated).strip()
            updates.append(mode + b" " + new_blob + b"\t" + page.encode() + b"\0")

        file = Path(page)
        if file.is_file() and not file.is_symlink():
            original = file.read_bytes()
            revised = refresh(page, original, versions)
            if revised != original:
                file.write_bytes(revised)

    if updates:
        git("update-index", "-z", "--index-info", data=b"".join(updates))
        print(f"Updated asset versions in {len(updates)} staged pages.")


if __name__ == "__main__":
    main()
