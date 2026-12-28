# PrepareImage

Convert one still image into a WebP for the website and, where needed, a
matching grid thumbnail. The tool keeps the original file untouched, preserves
the aspect ratio, and never enlarges small images.

## Setup

Install Python 3 and run `python -m pip install Pillow`. For HEIC or HEIF
photos, also run `python -m pip install pillow-heif`.

## Usage

1. On Windows, drag an image onto `PrepareImage.bat`. Alternatively, run
   `python tools/PrepareImage/PrepareImage.py` from the repository root and
   paste the image path when prompted.
2. Enter the number for your image type. Sizes are maximum long-edge lengths.

   | Option | Image type | Full size | Thumbnail |
   | --- | --- | ---: | ---: |
   | 1 | Artist photography | 1920 px | 800 px |
   | 2 | Product image or cover art | 1600 px | 800 px |
   | 3 | Product hover image | 1200 px | 800 px |
   | 4 | Featured background | 2560 px | None |

3. Open the `output/` folder beside the script and move the files into the
   appropriate website asset folder. Git ignores the output folder.

For example, choosing option 2 for `garden-ants-workhorse-vinyl.jpg` creates
`garden-ants-workhorse-vinyl.webp` for the product page and
`garden-ants-workhorse-vinyl-thumbnail.webp` for merchandise grids.
