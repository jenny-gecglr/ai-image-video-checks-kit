#!/usr/bin/env python3
"""Cut a figure out of a flat key-colour background (magenta by default). No model needed.

  python scripts/cutout.py INPUT OUTPUT_DIR [options]

INPUT is an image or a folder of images. For each one a transparent PNG is written,
cropped to the figure with --pad empty pixels on every side.

A file is refused (nothing written, exit code 1) when:
  plate  the outer 5 percent ring of the image is less than --min-plate key colour
  edge   the figure reaches the edge of the source image, so part of it may be cut off
  empty  no figure is left after keying
Use --force to write plate and edge cases anyway.

Exit codes: 0 all written, 1 at least one refused, 2 input error.
"""
import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True

EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


class InputError(Exception):
    pass


def parse_hex(text):
    t = text.lstrip("#")
    try:
        if len(t) != 6:
            raise ValueError
        return tuple(int(t[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        raise InputError(f"not a #RRGGBB colour: {text}")


def key_like(rgb, key):
    """True where a pixel looks like the key colour, channel by channel."""
    import numpy as np
    mask = np.ones(rgb.shape[:2], bool)
    for i, v in enumerate(key):
        mask &= (rgb[..., i] > v - 85) if v >= 128 else (rgb[..., i] < v + 110)
    return mask


def plate_ratio(image, key_hex):
    """Share of the outer 5 percent ring that is key colour."""
    import numpy as np
    rgb = np.asarray(image.convert("RGB"), dtype=np.float32)
    h, w = rgb.shape[:2]
    k = max(1, int(min(h, w) * 0.05))
    ring = np.zeros((h, w), bool)
    ring[:k] = ring[-k:] = True
    ring[:, :k] = ring[:, -k:] = True
    return float(key_like(rgb, parse_hex(key_hex))[ring].mean())


def key_cut(image, key_hex="#FF00FF", t0=70.0, t1=140.0, despill="edge", edge_width=4, shrink=1):
    """RGBA image.

    Colour distance to the key: up to t0 is background, from t1 on is figure, soft in
    between. Mixed edge pixels are unmixed from the key colour, the remaining tint is
    removed, and the matte is pulled in by `shrink` pixels.
    """
    import numpy as np
    from PIL import Image, ImageFilter
    key = np.array(parse_hex(key_hex), dtype=np.float32)
    rgb = np.asarray(image.convert("RGB"), dtype=np.float32)
    dist = np.sqrt(((rgb - key) ** 2).sum(axis=2))
    alpha = np.clip((dist - t0) / (t1 - t0), 0.0, 1.0)
    a3 = alpha[..., None]
    fg = np.where(a3 > 0.02, (rgb - (1.0 - a3) * key) / np.maximum(a3, 0.02), rgb)
    fg = np.clip(fg, 0, 255)

    high = [i for i in range(3) if key[i] >= 128]
    low = [i for i in range(3) if key[i] < 128]
    if despill != "none" and high and low:
        spill = np.clip(fg[..., high].min(axis=2) - fg[..., low].max(axis=2), 0, None)
        if despill == "edge":
            solid = Image.fromarray(np.where(alpha >= 0.99, 255, 0).astype(np.uint8))
            inner = np.asarray(solid.filter(ImageFilter.MinFilter(2 * edge_width + 1)))
            spill = np.where(inner == 255, 0, spill)
        for i in high:
            fg[..., i] -= spill

    a8 = Image.fromarray((alpha * 255.0).astype(np.uint8))
    for _ in range(shrink):
        a8 = a8.filter(ImageFilter.MinFilter(3))
    out = np.dstack([np.clip(fg, 0, 255), np.asarray(a8, dtype=np.float32)]).astype(np.uint8)
    return Image.fromarray(out)


def model_cut(image, session_box, model):
    try:
        from rembg import new_session, remove
    except ImportError:
        raise InputError("--model needs the rembg package: pip install rembg")
    if not session_box:
        session_box.append(new_session(model))
    return remove(image, session=session_box[0]).convert("RGBA")


def visible_box(rgba):
    return rgba.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()


def place(rgba, pad):
    from PIL import Image
    cut = rgba.crop(visible_box(rgba))
    canvas = Image.new("RGBA", (cut.width + 2 * pad, cut.height + 2 * pad), (0, 0, 0, 0))
    canvas.paste(cut, (pad, pad), cut)
    return canvas


def process(path, out_dir, args, session_box):
    """-> (written: bool, message)."""
    from PIL import Image
    try:
        image = Image.open(path).convert("RGB")
    except Exception as e:
        raise InputError(f"cannot read {path}: {e}")
    notes = []
    if args.model:
        rgba = model_cut(image, session_box, args.model)
    else:
        ratio = plate_ratio(image, args.key)
        if ratio < args.min_plate:
            notes.append(f"plate: only {ratio:.1%} of the border is {args.key}")
        rgba = key_cut(image, args.key, args.t0, args.t1, args.despill, args.edge_width, args.shrink)
    box = visible_box(rgba)
    if not box:
        return False, "empty: no figure found"
    w, h = rgba.size
    margin = 1 + args.shrink
    sides = [name for name, hit in (("left", box[0] <= margin), ("top", box[1] <= margin),
                                    ("right", box[2] >= w - margin), ("bottom", box[3] >= h - margin)) if hit]
    if sides:
        notes.append(f"edge: figure reaches the {', '.join(sides)} edge of the source")
    if notes and not args.force:
        return False, "; ".join(notes)
    canvas = place(rgba, args.pad)
    target = out_dir / f"{path.stem}.png"
    if target.resolve() == path.resolve():
        raise InputError(f"output would overwrite the input: {path}")
    canvas.save(target)
    extra = f"  (forced: {'; '.join(notes)})" if notes else ""
    return True, f"{canvas.width}x{canvas.height} -> {target.name}{extra}"


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help="image or folder")
    ap.add_argument("output", help="folder for the PNG files")
    ap.add_argument("--key", default="#FF00FF", help="background colour (default magenta)")
    ap.add_argument("--pad", type=int, default=24, help="transparent pixels around the figure (default 24)")
    ap.add_argument("--t0", type=float, default=70.0, help="colour distance counted as background (default 70)")
    ap.add_argument("--t1", type=float, default=140.0, help="colour distance counted as figure (default 140)")
    ap.add_argument("--despill", choices=["edge", "all", "none"], default="edge",
                    help="where to remove key tint: near the edge (default), everywhere, or not at all")
    ap.add_argument("--edge-width", type=int, default=4, help="width of the despill band in pixels (default 4)")
    ap.add_argument("--shrink", type=int, default=1, help="pull the matte in by this many pixels (default 1)")
    ap.add_argument("--min-plate", type=float, default=0.98, help="required key share of the border ring (default 0.98)")
    ap.add_argument("--model", help="fallback for non-key backgrounds: a rembg model, e.g. birefnet-general")
    ap.add_argument("--force", action="store_true", help="write plate and edge cases anyway")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        try:
            import numpy  # noqa: F401
            from PIL import Image  # noqa: F401
        except ImportError as e:
            raise InputError(f"numpy and Pillow are required: pip install numpy pillow ({e})")
        parse_hex(args.key)
        if args.t1 <= args.t0 or args.pad < 0 or args.shrink < 0 or args.edge_width < 1:
            raise InputError("need t1 > t0, pad >= 0, shrink >= 0, edge-width >= 1")
        source = Path(args.input)
        if source.is_dir():
            files = sorted(x for x in source.iterdir() if x.suffix.lower() in EXTENSIONS)
        elif source.is_file():
            files = [source]
        else:
            raise InputError(f"no such file or folder: {source}")
        if not files:
            raise InputError(f"no images in {source}")
        stems = [f.stem.lower() for f in files]
        if len(stems) != len(set(stems)):
            raise InputError("two inputs share a name and would write the same PNG")
        out_dir = Path(args.output)
        out_dir.mkdir(parents=True, exist_ok=True)
        session_box, written = [], 0
        for f in files:
            ok, message = process(f, out_dir, args, session_box)
            written += ok
            print(f"{'OK     ' if ok else 'REFUSED'} {f.name}: {message}")
        print(f"CUTOUT: {written}/{len(files)} written")
        return 0 if written == len(files) else 1
    except InputError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
