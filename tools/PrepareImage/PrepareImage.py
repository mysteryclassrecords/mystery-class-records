"""Prepare one still image for Mystery Class Records. Requires Pillow."""

import sys
from pathlib import Path

try:
    from PIL import Image, ImageOps, UnidentifiedImageError, features
except ImportError:
    sys.exit("Install Pillow first with: python -m pip install Pillow")


OUTPUT = Path(__file__).resolve().parent / "output"
THUMBNAIL_SIZE = 800
# Label, maximum long edge, include thumbnail
PRESETS = (
    ("Artist photography", 1920, True),
    ("Product image or cover art", 1600, True),
    ("Product hover image", 1200, True),
    ("Featured background", 2560, False),
)


def choose_preset():
    for number, (label, limit, thumbnail) in enumerate(PRESETS, 1):
        extra = f" + {THUMBNAIL_SIZE}px thumbnail" if thumbnail else ""
        print(f"{number}. {label} ({limit}px{extra})")
    while True:
        choice = input("Choose an image type (1-4): ").strip()
        if choice in ("1", "2", "3", "4"):
            return PRESETS[int(choice) - 1]
        print("Enter a number from 1 to 4.")


def output_paths(stem, thumbnail):
    # Keep matching names together even if only one previous file exists.
    number = 1
    while True:
        name = stem if number == 1 else f"{stem}-{number}"
        full = OUTPUT / f"{name}.webp"
        small = OUTPUT / f"{name}-thumbnail.webp"
        if not full.exists() and not small.exists():
            return [full, small] if thumbnail else [full]
        number += 1


def prepare(source, limit, thumbnail):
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

    OUTPUT.mkdir(exist_ok=True)
    paths = output_paths(source.stem, thumbnail)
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
    return paths


def main():
    if len(sys.argv) > 2:
        sys.exit("Please provide one image at a time.")
    raw = sys.argv[1] if len(sys.argv) == 2 else input("Paste the image path here: ")
    source = Path(raw.strip().strip('"').strip("'")).expanduser()
    if not source.is_file():
        sys.exit(f"Image file not found: {source}")
    _, limit, thumbnail = choose_preset()
    paths = prepare(source, limit, thumbnail)
    print(f"\nSaved in {OUTPUT}")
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
