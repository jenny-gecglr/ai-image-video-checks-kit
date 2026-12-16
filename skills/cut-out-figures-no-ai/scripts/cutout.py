#!/usr/bin/env python3
"""Check a figure drawn on flat #FF00FF, cut it out, check the cutout.

Exit codes: 0 fine, 1 cut made but with warnings, 2 plate refused, 3 file error.
No existing file is ever overwritten.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

KEY = np.array([255, 0, 255], dtype=np.float32)
CREAM = (243, 235, 216)
DARK = (30, 26, 36)

FLAT_TOLERANCE = 40      # largest channel distance from #FF00FF that still counts as flat
FLAT_ALLOWED = 0.005     # share of background pixels allowed outside the tolerance
LARGE_SHARE = 0.08       # a second blob this big, relative to the largest, is a second subject
KEY_HIGH = 0.90          # score from here up is pure background
KEY_LOW = 0.10           # edge pixels within half of this of opaque become opaque


def score(rgb):
    """Chroma measure: how far red and blue both stand above green, 0 to 1."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return np.clip((np.minimum(r, b) - g) / 255.0, 0.0, 1.0)


def grow(mask, steps):
    """Grow a True region by `steps` pixels in all eight directions."""
    out = mask.copy()
    for _ in range(steps):
        tall = out.copy()
        tall[1:] |= out[:-1]
        tall[:-1] |= out[1:]
        out = tall.copy()
        out[:, 1:] |= tall[:, :-1]
        out[:, :-1] |= tall[:, 1:]
    return out


def label(mask):
    """8-connected components of a boolean image. Returns (labels, sizes); label 0 is outside."""
    parent = [0]

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    runs, previous = [], []
    for y in range(mask.shape[0]):
        edges = np.flatnonzero(np.diff(np.concatenate(([0], mask[y].view(np.int8), [0]))))
        current, j = [], 0
        for start, end in zip(edges[::2].tolist(), edges[1::2].tolist()):
            while j < len(previous) and previous[j][1] < start:
                j += 1
            found, k = 0, j
            while k < len(previous) and previous[k][0] <= end:
                root = find(previous[k][2])
                if not found:
                    found = root
                elif root != found:
                    parent[root] = found
                k += 1
            if not found:
                found = len(parent)
                parent.append(found)
            current.append((start, end, found))
            runs.append((y, start, end, found))
        previous = current

    labels = np.zeros(mask.shape, dtype=np.int32)
    names, sizes = {}, [0]
    for y, start, end, raw in runs:
        root = find(raw)
        if root not in names:
            names[root] = len(sizes)
            sizes.append(0)
        labels[y, start:end] = names[root]
        sizes[names[root]] += end - start
    return labels, np.array(sizes)


def border_labels(labels):
    edge = np.concatenate((labels[0], labels[-1], labels[:, 0], labels[:, -1]))
    return np.unique(edge[edge > 0])


def analyse(rgb):
    """Split a plate into outside background and figure, and list what is wrong with it."""
    s = score(rgb)
    # A generator rarely hits pure magenta, so scores are read relative to this plate's own border.
    rim = np.concatenate((s[:2].ravel(), s[-2:].ravel(), s[:, :2].ravel(), s[:, -2:].ravel()))
    level = float(np.median(rim))
    if level >= 0.5:
        s = np.clip(s / level, 0.0, 1.0)
    magentaish = s >= 0.5
    ring = max(2, min(s.shape) // 100)
    edge = np.concatenate((magentaish[:ring].ravel(), magentaish[-ring:].ravel(),
                           magentaish[:, :ring].ravel(), magentaish[:, -ring:].ravel()))
    info = {"score": s, "problems": [], "small_bits": 0}
    if edge.mean() < 0.5:
        info["problems"].append(
            "The border is not flat magenta. Ask again: the background must be one flat pure "
            "#FF00FF, edge to edge, with no scene, frame or border.")
        return info

    bg_labels, _ = label(magentaish)
    outside = np.isin(bg_labels, border_labels(bg_labels))
    figure = ~outside & (s < KEY_HIGH)
    labels, sizes = label(figure)
    specks = max(4, s.size // 50000)
    real = np.flatnonzero(sizes >= specks)
    if real.size == 0:
        info["problems"].append("No figure found. Ask again for one whole figure on flat #FF00FF.")
        return info

    solid = np.isin(labels, real)
    sides = [name for name, strip in (("top", solid[:2]), ("bottom", solid[-2:]),
                                      ("left", solid[:, :2]), ("right", solid[:, -2:]))
             if strip.any()]
    if sides:
        info["problems"].append(
            "The figure touches the %s edge. Ask again: the whole figure inside the frame, "
            "with empty magenta on all four sides." % " and ".join(sides))

    clear = outside & ~grow(figure, 4)
    if clear.any():
        off = np.abs(rgb[clear] - KEY).max(axis=1) > FLAT_TOLERANCE
        if off.mean() > FLAT_ALLOWED:
            info["problems"].append(
                "The background is not flat magenta (%.1f%% of it is off colour). Ask again: "
                "pure flat #FF00FF with no shadow, gradient, glow or texture." % (100 * off.mean()))

    large = int((sizes[real] >= LARGE_SHARE * sizes[real].max()).sum())
    if large > 1:
        info["problems"].append(
            "There are %d large separate subjects. Ask again: one figure alone, with no other "
            "objects and no text." % large)
    info["small_bits"] = int(real.size - large)
    return info


def spread(values, known, steps):
    """Carry values outward from the `known` pixels, averaging neighbours, `steps` pixels far."""
    out = np.where(known, values, 0.0).astype(np.float32)
    known = known.copy()
    height, width = out.shape
    for _ in range(steps):
        have = np.pad(known.astype(np.float32), 1)
        data = np.pad(out * known, 1)
        total, count = np.zeros_like(out), np.zeros_like(out)
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                total += data[dy:dy + height, dx:dx + width]
                count += have[dy:dy + height, dx:dx + width]
        new = ~known & (count > 0)
        out[new] = total[new] / count[new]
        known |= new
    return out


def key_out(rgb, s, band):
    """Return RGBA. Only pixels within `band` of the background are softened and despilled.

    Each edge pixel is read as a mix of magenta and the figure colour just inside it, so a
    purple or pink part keeps its own colour right up to the edge.
    """
    core = s >= KEY_HIGH
    key = np.median(rgb[core], axis=0) if core.any() else KEY   # the plate's real background colour
    near = grow(core, band) & ~core
    own = np.minimum(spread(s, ~core & ~near, band + 1), 0.6)

    alpha = np.ones(s.shape, dtype=np.float32)
    alpha[near] = np.clip((1.0 - s[near]) / (1.0 - own[near]), 0.0, 1.0)
    alpha[near & (alpha > 1.0 - KEY_LOW / 2)] = 1.0
    alpha[core] = 0.0

    colour = rgb.copy()
    mixed = near & (alpha > 0) & (alpha < 1)
    a = alpha[mixed][:, None]
    colour[mixed] = np.clip((rgb[mixed] - (1.0 - a) * key) / a, 0, 255)

    excess = np.minimum(colour[..., 0], colour[..., 2]) - colour[..., 1] - own * 255.0
    excess = np.where(near, np.maximum(excess, 0), 0)
    colour[..., 0] -= excess
    colour[..., 2] -= excess
    colour[alpha == 0] = 0
    return np.dstack((colour, alpha * 255.0)).round().clip(0, 255).astype(np.uint8)


def crop(rgba, pad):
    """Crop to the visible pixels and add `pad` transparent pixels on every side."""
    ys, xs = np.nonzero(rgba[..., 3] > 8)
    box = rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return np.pad(box, ((pad, pad), (pad, pad), (0, 0))), box.shape[:2]


def check_result(rgba, box, plate_size, min_size):
    warnings = []
    alpha = rgba[..., 3]
    rgb = rgba[..., :3].astype(np.float32)
    outside = alpha <= 32
    rim = ~outside & grow(outside, 2)
    if rim.any():
        s = score(rgb)
        own = spread(s, ~outside & ~grow(outside, 3), 6)
        fringe = float((s[rim] > own[rim] + 0.25).mean())
        if fringe > 0.02:
            warnings.append("Magenta fringe on %.1f%% of the edge. Try --band 4, or ask for a "
                            "new plate with no magenta light on the figure." % (100 * fringe))

    padded = np.pad(alpha < 128, 1, constant_values=True)
    labels, sizes = label(padded)
    inner = np.setdiff1d(np.arange(1, sizes.size), border_labels(labels))
    holes = inner[sizes[inner] >= 12]
    if holes.size:
        warnings.append("%d see-through hole(s), %d px in total. On the preview, check that each "
                        "is a real gap and not a missing piece of the figure."
                        % (holes.size, int(sizes[holes].sum())))

    share = max(box[0] / plate_size[0], box[1] / plate_size[1])
    if share < min_size:
        warnings.append("The figure is small: it spans %d%% of the plate. Ask again for a figure "
                        "that fills more of the frame." % round(100 * share))
    return warnings


def preview(rgba, height=600):
    """The cutout on cream and on dark, side by side."""
    cut = Image.fromarray(rgba, "RGBA")
    if cut.height > height:
        cut = cut.resize((max(1, round(cut.width * height / cut.height)), height), Image.LANCZOS)
    sheet = Image.new("RGBA", (cut.width * 2, cut.height), CREAM + (255,))
    sheet.paste(DARK + (255,), (cut.width, 0, cut.width * 2, cut.height))
    sheet.alpha_composite(cut, (0, 0))
    sheet.alpha_composite(cut, (cut.width, 0))
    return sheet.convert("RGB")


def save_new(image, path):
    """Write a PNG only if nothing is at `path` yet."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "xb") as handle:
        image.save(handle, format="PNG", optimize=True)


def load(path):
    with Image.open(path) as image:
        return np.array(image.convert("RGB"), dtype=np.float32)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Cut a figure out of a flat #FF00FF plate.")
    parser.add_argument("plate", type=Path, help="picture of the figure on flat #FF00FF")
    parser.add_argument("-o", "--out", type=Path, help="output PNG (default: <plate>_cutout.png)")
    parser.add_argument("--check-only", action="store_true", help="check the plate, write nothing")
    parser.add_argument("--pad", type=int, default=24, help="transparent margin in px (default 24)")
    parser.add_argument("--band", type=int, default=3,
                        help="width of the soft, despilled edge in px (default 3)")
    parser.add_argument("--min-size", type=float, default=0.5,
                        help="warn if the figure spans less of the plate than this (default 0.5)")
    args = parser.parse_args(argv)
    if args.pad < 0 or args.band < 1:
        parser.error("--pad must be 0 or more and --band 1 or more")

    out = args.out or args.plate.with_name(args.plate.stem + "_cutout.png")
    seen = out.with_name(out.stem + "_preview.png")
    if not args.check_only:
        if out.suffix.lower() != ".png":
            print("ERROR: the output name must end in .png")
            return 3
        taken = [str(p) for p in (out, seen) if p.exists()]
        if taken:
            print("ERROR: already there, nothing overwritten: " + ", ".join(taken))
            return 3
    try:
        rgb = load(args.plate)
    except (OSError, ValueError) as error:
        print("ERROR: cannot read the plate: %s" % error)
        return 3

    info = analyse(rgb)
    if info["problems"]:
        print("PLATE REFUSED, nothing written.")
        for problem in info["problems"]:
            print("- " + problem)
        return 2
    print("PLATE OK")
    if info["small_bits"]:
        print("NOTE: %d small separate bit(s) are kept. Look for stray text or specks."
              % info["small_bits"])
    if args.check_only:
        return 0

    rgba, box = crop(key_out(rgb, info["score"], args.band), args.pad)
    warnings = check_result(rgba, box, rgb.shape[:2], args.min_size)
    try:
        save_new(Image.fromarray(rgba, "RGBA"), out)
        save_new(preview(rgba), seen)
    except OSError as error:
        print("ERROR: could not write: %s" % error)
        return 3
    print("cutout:  %s (%d x %d)" % (out, rgba.shape[1], rgba.shape[0]))
    print("preview: %s" % seen)
    for warning in warnings:
        print("WARN: " + warning)
    print("Now look at the preview before you use the cutout.")
    return 1 if warnings else 0


if __name__ == "__main__":
    sys.exit(main())
