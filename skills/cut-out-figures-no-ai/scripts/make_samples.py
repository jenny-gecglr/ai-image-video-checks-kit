#!/usr/bin/env python3
"""Draw sample figures on magenta: two good ones and two that should be refused.

  python scripts/make_samples.py samples
"""
import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True

MAGENTA = "#FF00FF"
TEAL, MUSTARD, INK, VIOLET = "#1F7A7A", "#D4A52C", "#1B1B22", "#8A4FBF"


def figure(size=(600, 800), background=MAGENTA, body=TEAL, dy=0, smooth=2):
    """A simple character, drawn large and shrunk so that edges are anti-aliased."""
    from PIL import Image, ImageDraw
    s = smooth
    im = Image.new("RGB", (size[0] * s, size[1] * s), background)
    d = ImageDraw.Draw(im)

    def box(x0, y0, x1, y1):
        return [x0 * s, (y0 + dy) * s, x1 * s, (y1 + dy) * s]

    d.ellipse(box(220, 90, 380, 250), fill=MUSTARD, outline=INK, width=6 * s)
    d.rounded_rectangle(box(200, 260, 400, 540), radius=60 * s, fill=body, outline=INK, width=6 * s)
    d.rectangle(box(235, 535, 275, 720), fill=INK)
    d.rectangle(box(325, 535, 365, 720), fill=INK)
    d.ellipse(box(120, 300, 210, 390), fill=MUSTARD, outline=INK, width=6 * s)
    return im.resize(size, Image.LANCZOS) if s > 1 else im


def build(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    figure().save(out / "01_teal.jpg", quality=92)
    figure(body=VIOLET).save(out / "02_violet.png")
    figure(dy=140).save(out / "03_feet_cut_off.png")
    figure(background="#F2E9D8").save(out / "04_wrong_background.png")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    a = ap.parse_args()
    try:
        build(a.folder)
    except ImportError:
        print("ERROR: Pillow is required: pip install numpy pillow", file=sys.stderr)
        return 2
    print(f"samples written to {a.folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
