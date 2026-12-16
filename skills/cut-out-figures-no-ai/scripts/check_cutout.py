#!/usr/bin/env python3
"""Check transparent cut-out PNGs.

  C1  margin: a strip of --margin pixels on all four sides is fully transparent
  C2  fill: mean opacity is between 3 and 95 percent (not empty, background removed)
  C3  the file really has transparency
  C4  almost no visible key colour is left

Exit codes: 0 all pass, 1 at least one fails, 2 input error.
"""
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cutout  # noqa: E402


def check(path, margin=6, key="#FF00FF", min_fill=0.03, max_fill=0.95, max_key=0.005):
    import numpy as np
    from PIL import Image
    try:
        image = Image.open(path)
        image.load()
    except Exception as e:
        raise cutout.InputError(f"cannot read {path}: {e}")
    rgba = np.asarray(image.convert("RGBA"), dtype=np.float32)
    alpha = rgba[..., 3]
    h, w = alpha.shape
    m = min(margin, h, w)
    strips = {"top": alpha[:m], "bottom": alpha[h - m:], "left": alpha[:, :m], "right": alpha[:, w - m:]}
    touched = [name for name, s in strips.items() if s.max() > 8]
    fill = float(alpha.mean() / 255)
    solid = alpha > 128
    residue = float(cutout.key_like(rgba[..., :3], cutout.parse_hex(key))[solid].mean()) if solid.any() else 0.0
    rules = {
        "C1": (not touched, f"opaque pixels at the {', '.join(touched)} edge" if touched else "clear margin"),
        "C2": (min_fill <= fill <= max_fill, f"fill {fill:.1%} (allowed {min_fill:.0%} to {max_fill:.0%})"),
        "C3": (bool(alpha.min() < 5), "has transparency" if alpha.min() < 5 else "no transparent pixel"),
        "C4": (residue <= max_key, f"key colour on {residue:.2%} of the figure (allowed {max_key:.1%})"),
    }
    return {"file": Path(path).name, "size": f"{w}x{h}", "fill": round(fill, 4),
            "rules": {k: {"pass": v[0], "detail": v[1]} for k, v in rules.items()},
            "pass": all(v[0] for v in rules.values())}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", help="a PNG or a folder of PNG files")
    ap.add_argument("--margin", type=int, default=6, help="clear strip on every side, in pixels (default 6)")
    ap.add_argument("--key", default="#FF00FF", help="key colour for C4 (default magenta)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        try:
            import numpy  # noqa: F401
            from PIL import Image  # noqa: F401
        except ImportError as e:
            raise cutout.InputError(f"numpy and Pillow are required: pip install numpy pillow ({e})")
        if a.margin < 1:
            raise cutout.InputError("--margin must be 1 or more")
        path = Path(a.path)
        if path.is_dir():
            files = sorted(path.glob("*.png"))
        elif path.is_file():
            files = [path]
        else:
            raise cutout.InputError(f"no such file or folder: {path}")
        if not files:
            raise cutout.InputError(f"no PNG files in {path}")
        results = [check(f, a.margin, a.key) for f in files]
    except cutout.InputError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    failed = [r for r in results if not r["pass"]]
    if a.json:
        print(json.dumps(results, indent=1))
    else:
        for r in results:
            bad = "; ".join(f"{k} {v['detail']}" for k, v in r["rules"].items() if not v["pass"])
            print(f"{'PASS' if r['pass'] else 'FAIL'}  {r['file']} {r['size']} fill {r['fill']:.1%}  {bad}".rstrip())
        print(f"CHECK: {len(results) - len(failed)}/{len(results)} pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
