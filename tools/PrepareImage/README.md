# PrepareImage

Convert one still image to WebP and save it directly under `assets/images/`.
PrepareImage creates missing folders and matching grid thumbnails where needed.
It keeps the original file untouched, preserves the aspect ratio, and never
enlarges small images.

## Setup

Install Python 3.9+ and run `python -m pip install Pillow`. For HEIC or HEIF
photos, also run `python -m pip install pillow-heif`.

## Usage

Type `?` at any prompt to see the choices or examples. The tool repeats
the question and keeps your previous answers.

1. On Windows, drag an image onto `PrepareImage.bat`. Alternatively, run
   `python tools/PrepareImage/PrepareImage.py` from the repository root and
   paste the image path when prompted.
2. Enter the number for your image type. Sizes are maximum long-edge lengths.

   | Option | Image type | Full size | Thumbnail |
   | --- | --- | ---: | ---: |
   | 1 | Artist photo | 1920 px | 800 px |
   | 2 | Product photo | 1600 px | 800 px |
   | 3 | Product hover image | 1200 px | 800 px |
   | 4 | Featured background | 2560 px | None |

3. Type the artist, release, or item name when asked. Type `?` to see
   existing names and pick one by number. The tool converts names like
   `Garden Ants` to `garden-ants`.
4. Review the proposed paths. Press Enter to save, `e` to edit your answers,
   or `n` to cancel. If either file already exists, the tool proposes a
   numbered name for the pair. It never overwrites existing files.

## Naming and placement

- **Artist photos** go in `artists/<artist>/`. Choose portrait, band, promo,
  live, or press. Leave the version blank for `garden-ants-band.webp`, or
  enter a number or description for names like `garden-ants-band2.webp` or
  `donovan-funk-portrait-square.webp`.
- **Product photos** go in `products/<artist>/<release-or-item>/`. Enter the
  title alone, then the format (cassette, CD, or vinyl). Leave it blank for merchandise such
  as shirts. For the main photo, leave the view blank. Enter `full`, `staged`,
  or another description for an alternate view. Choose option 3 for hover.
- **Label items** use `mystery-class-records` as the artist. For unbranded
  gear, choose `accessories`. Its filenames start with the item name.
- **Featured backgrounds** go in the release folder and end in `-background.webp`.

For example, choose option 3, Garden Ants, Workhorse, and vinyl to save
these files in `assets/images/products/garden-ants/workhorse/` on the first run.

- `garden-ants-workhorse-vinyl-hover.webp`
- `garden-ants-workhorse-vinyl-hover-thumbnail.webp`
