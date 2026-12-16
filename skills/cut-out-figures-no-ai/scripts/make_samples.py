#!/usr/bin/env python3
"""Draw the example plates (simple shapes only) and the preview of the good one.

Usage: python scripts/make_samples.py [--out DIR]     (default: examples)
Files that already exist are left as they are.
"""
import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cutout

SIZE = (360, 480)
SCALE = 4
MAGENTA = (255, 0, 255)
SKIN = (222, 170, 132)
HAIR = (74, 46, 34)
PURPLE = (112, 52, 140)
PINK = (236, 132, 170)
BLUE = (48, 74, 112)
SHOE = (38, 34, 36)
SHADOW = (158, 0, 160)


def plate(shadow=False, drop=0, shift=0, shrink=1.0):
    """A drawn person. The arms leave two gaps where the background shows through."""
    big = Image.new("RGB", (SIZE[0] * SCALE, SIZE[1] * SCALE), MAGENTA)
    draw = ImageDraw.Draw(big)

    def point(x, y):
        x = 180 + (x - 180) * shrink + shift
        y = 240 + (y - 240) * shrink + drop
        return (x * SCALE, y * SCALE)

    def oval(box, fill):
        draw.ellipse([point(*box[:2]), point(*box[2:])], fill=fill)

    def shape(points, fill):
        draw.polygon([point(*p) for p in points], fill=fill)

    def limb(points, width, fill):
        w = width * shrink * SCALE
        draw.line([point(*p) for p in points], fill=fill, width=round(w), joint="curve")
        for p in (points[0], points[-1]):
            x, y = point(*p)
            draw.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=fill)

    if shadow:
        oval((70, 412, 300, 452), SHADOW)
    limb([(162, 290), (150, 420)], 30, BLUE)
    limb([(198, 290), (212, 420)], 30, BLUE)
    oval((122, 412, 168, 436), SHOE)
    oval((194, 412, 240, 436), SHOE)
    shape([(140, 140), (220, 140), (212, 300), (148, 300)], PURPLE)
    limb([(146, 156), (100, 225), (152, 280)], 22, PURPLE)
    limb([(214, 156), (260, 225), (208, 280)], 22, PURPLE)
    oval((141, 269, 163, 291), SKIN)
    oval((197, 269, 219, 291), SKIN)
    oval((143, 46, 217, 132), SKIN)
    oval((140, 38, 220, 86), HAIR)
    shape([(150, 126), (210, 126), (204, 150), (156, 150)], PINK)
    shape([(186, 140), (204, 140), (212, 214), (192, 218)], PINK)
    oval((162, 88, 170, 98), SHOE)
    oval((190, 88, 198, 98), SHOE)
    return big.resize(SIZE, Image.LANCZOS)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Draw the example pictures.")
    parser.add_argument("--out", type=Path, default=Path("examples"))
    args = parser.parse_args(argv)

    good = plate()
    rgb = cutout.np.array(good, dtype=cutout.np.float32)
    info = cutout.analyse(rgb)
    rgba, _ = cutout.crop(cutout.key_out(rgb, info["score"], 3), 24)
    pictures = {
        "plate_good.png": good,
        "plate_bad.png": plate(shadow=True, drop=52),
        "cutout_preview.png": cutout.preview(rgba),
    }
    for name, picture in pictures.items():
        path = args.out / name
        if path.exists():
            print("kept, already there: %s" % path)
            continue
        cutout.save_new(picture, path)
        print("wrote %s" % path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
