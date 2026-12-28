"""Prepare one still image for Mystery Class Records. Requires Pillow."""

import re
import sys
import unicodedata
from pathlib import Path

try:
    from PIL import Image, ImageOps, UnidentifiedImageError, features
except ImportError:
    sys.exit("Install Pillow first with: python -m pip install Pillow")


ROOT = Path(__file__).resolve().parents[2]
IMAGES = ROOT / "assets" / "images"
THUMBNAIL_SIZE = 800
# Label, maximum long edge, include thumbnail
PRESETS = {
    "artist": ("Artist photo", 1920, True),
    "product": ("Product photo", 1600, True),
    "hover": ("Product hover image", 1200, True),
    "background": ("Featured background", 2560, False),
}


def ask(prompt, help_text, *, folders=()):
    listed = False
    while True:
        answer = input(f"{prompt} ").strip()
        if answer == "?":
            for number, folder in enumerate(folders, 1):
                print(f"{number}. {folder}")
            listed = bool(folders)
            print(help_text)
            continue
        if listed and answer.isdecimal():
            if 1 <= int(answer) <= len(folders):
                return folders[int(answer) - 1]
            print("Choose a number or type a name.")
            continue
        return answer


def choose(prompt, options):
    choices = {str(i): key for i, key in enumerate(options, 1)}
    menu = "\n".join(f"{number}. {options[key]}" for number, key in choices.items())
    print(menu)
    while True:
        choice = ask(prompt, menu)
        if choice in choices:
            return choices[choice]
        print(f"Enter a number from 1 to {len(options)}.")


def ask_name(prompt, *, folders=(), optional_help=None):
    if folders:
        help_text = "Choose a number or type a new name. Use # for a numeric name, like #42."
    else:
        help_text = optional_help or "No existing names. Type a new name."
    while True:
        raw = ask(prompt, help_text, folders=folders)
        if not raw and optional_help:
            return ""
        name = unicodedata.normalize("NFKD", raw).lower()
        name = "".join(char for char in name if not unicodedata.combining(char))
        name = name.replace("&", " and ").replace("'", "").replace("’", "").replace(".", "")
        slug = re.sub("[^a-z0-9]+", "-", name).strip("-")
        if (slug and "/" not in raw and "\\" not in raw
                and not re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", slug)
                and not re.search(r"(^|-)thumbnail$", slug)):
            return slug
        print("Enter a valid name without a folder path or thumbnail suffix.")


def folder_names(parent):
    return {path.name for path in parent.glob("*") if path.is_dir()
            and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", path.name)}


def destination(kind):
    artists = IMAGES / "artists"
    products = IMAGES / "products"
    names = folder_names(artists) | folder_names(products)
    names -= {"mystery-class-records", "accessories"}
    if kind == "artist":
        artist = ask_name("Artist name?", folders=sorted(names))
        category = choose("Type of artist photo?", {
            "portrait": "Portrait",
            "band": "Band",
            "promo": "Promo",
            "live": "Live",
            "press": "Press",
        })
        variant = ask_name(
            "Version? (optional)",
            optional_help="Press Enter to skip, or type a version like 2, v2, or square."
        )
        if variant and not re.fullmatch(r"v?\d+", variant):
            variant = "-" + variant
        return artists / artist, f"{artist}-{category}{variant}", ""

    photo = kind in ("product", "hover")
    owners = ["mystery-class-records"]
    if photo:
        owners.append("accessories")
    owner = ask_name("Artist name?", folders=owners + sorted(names))
    parent = products / owner
    prompt = "Release or item name?" if photo else "Release name?"
    if owner == "accessories":
        prompt = "Item name?"
    item = ask_name(prompt, folders=sorted(folder_names(parent)))
    stem = item if owner == "accessories" else f"{owner}-{item}"
    if photo and owner != "accessories":
        medium = ask_name(
            "Format? (Enter for merch)",
            optional_help="Type cassette, CD, vinyl, or another format. Press Enter for merch."
        )
        if medium:
            stem += f"-{medium}"
    suffix = kind
    if kind == "product":
        suffix = ask_name(
            "View? (Enter for main)",
            optional_help="Press Enter for the main photo, or type full, staged, front, back, or another view."
        )
        if suffix == "main":
            suffix = ""
    return parent / item, stem, suffix


def output_paths(folder, stem, suffix, kind):
    # Keep matching names together even if only one previous file exists.
    ending = f"-{suffix}" if suffix else ""
    name = stem + ending
    number = 1
    while True:
        full = folder / f"{name}.webp"
        small = folder / f"{name}-thumbnail.webp"
        if not full.exists() and not small.exists():
            if number > 1:
                print("That name is in use. A numbered name is available.")
            _, _, thumbnail = PRESETS[kind]
            return [full, small] if thumbnail else [full]
        number += 1
        if kind == "artist":
            digits = re.search(r"\d+$", name)
            if digits:
                name = name[:digits.start()] + str(int(digits[0]) + 1)
            else:
                name += "2"
        else:
            name = f"{stem}-{number}{ending}"


def choose_output():
    labels = {kind: preset[0] for kind, preset in PRESETS.items()}
    while True:
        kind = choose("Type of photo?", labels)
        folder, stem, suffix = destination(kind)
        if not folder.resolve().is_relative_to(IMAGES.resolve()):
            raise ValueError("Destination is outside assets/images.")
        if suffix == "hover":
            kind = "hover"
        paths = output_paths(folder, stem, suffix, kind)
        for path in paths:
            print(f"  {path.relative_to(ROOT).as_posix()}")
        while True:
            answer = ask(
                "Save here? [Y]es / [e]dit / [n]o",
                "Enter or Y saves the files. E restarts the questions. N cancels without saving."
            ).lower()
            if answer in ("", "y", "yes"):
                return PRESETS[kind][1], paths
            if answer in ("e", "edit"):
                break
            if answer in ("n", "no"):
                sys.exit("Cancelled.")


def prepare(source, limit, paths):
    if not features.check("webp"):
        raise ValueError("This Pillow installation lacks WebP support.")
    if source.suffix.lower() in (".heic", ".heif"):
        try:
            from pillow_heif import register_heif_opener
        except ImportError:
            raise ValueError("For HEIC/HEIF, run: python -m pip install pillow-heif")
        register_heif_opener()

    with Image.open(source) as original:
        if getattr(original, "n_frames", 1) != 1:
            raise ValueError("Choose a still image with a single frame or page.")
        image = ImageOps.exif_transpose(original)
        if image.mode == "CMYK" and image.info.get("icc_profile"):
            from io import BytesIO
            from PIL import ImageCms

            profile = ImageCms.ImageCmsProfile(BytesIO(image.info["icc_profile"]))
            image = ImageCms.profileToProfile(image, profile, ImageCms.createProfile("sRGB"),
                                              outputMode="RGB")
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGBA" if image.has_transparency_data else "RGB")
            image.info.pop("icc_profile", None)
        image.thumbnail((limit, limit), Image.Resampling.LANCZOS)

    paths[0].parent.mkdir(parents=True, exist_ok=True)
    created = []
    try:
        for path in paths:
            small = path != paths[0]
            if small:
                image.thumbnail((THUMBNAIL_SIZE, THUMBNAIL_SIZE), Image.Resampling.LANCZOS)
            with path.open("xb") as stream:
                created.append(path)
                image.save(stream, "WEBP", quality=81 if small else 87,
                           icc_profile=image.info.get("icc_profile"))
    except (Exception, KeyboardInterrupt):
        for path in created:
            path.unlink(missing_ok=True)
        raise


def main():
    if len(sys.argv) > 2:
        sys.exit("Please provide one image at a time.")
    print("Type ? at any prompt to see your options.")
    raw = sys.argv[1] if len(sys.argv) == 2 else ask(
        "Image path?",
        "Paste the path to one still image, such as a JPG, PNG, or WebP. HEIC and HEIF require pillow-heif."
    )
    source = Path(raw.strip().strip('"').strip("'")).expanduser()
    if not source.is_file():
        sys.exit(f"Image file not found: {source}")
    limit, paths = choose_output()
    prepare(source, limit, paths)
    print(f"\nSaved in {paths[0].parent}")
    for path in paths:
        print(f"  {path.name} ({path.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    try:
        main()
    except UnidentifiedImageError:
        sys.exit("Cannot read this image. Try exporting it as PNG or JPEG first.")
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        sys.exit(f"Could not prepare image: {error}")
    except (KeyboardInterrupt, EOFError):
        sys.exit("Cancelled.")
