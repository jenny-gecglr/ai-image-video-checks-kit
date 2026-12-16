#!/usr/bin/env python3
"""Gate for generated still images: background tone, palette, pure white or black, key colour.

  G1  median colour of the border ring is close to the background you asked for
  G2  share of pixels far from every palette colour
  G3  share of pure white (all channels >= 245) and pure black (all <= 8) pixels
  G4  key colour (magenta by default): absent in normal images; with --key-plate,
      the border must be flat key colour and the subject must leave enough of it

Exit codes: 0 no FAIL, 1 at least one FAIL, 2 input error.
"""
import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as q  # noqa: E402

EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def check(path, cfg, background=None, framed=False, key_plate=False):
    import numpy as np
    c = cfg["image"]
    img = q.load_rgb(path, c["analysis_size"])
    h, w, _ = img.shape
    ring = q.border_mask(h, w, 0.05)
    out = []

    target = cfg["key_color"] if key_plate else q.resolve_background(cfg, background)
    g1 = ring
    if framed:
        o, t = int(min(h, w) * 0.12), int(min(h, w) * 0.17)
        g1 = np.zeros((h, w), bool)
        g1[o:t, o:w - o] = g1[h - t:h - o, o:w - o] = True
        g1[o:h - o, o:t] = g1[o:h - o, w - t:w - o] = True
    median = tuple(int(v) for v in np.median(img[g1], 0))
    d = q.distance(median, q.parse_hex(target))
    limit = c["key_background_max_distance"] if key_plate else c["background_max_distance"]
    out.append(q.rule("G1", q.PASS if d <= limit else q.FAIL,
                      "background tone" + (" (inner ring)" if framed else ""), round(d, 2), f"<= {limit}",
                      f"border median rgb{median}, expected {target}"))

    if cfg["palette"]:
        colours = [q.parse_hex(x) for x in cfg["palette"]] + ([q.parse_hex(cfg["key_color"])] if key_plate else [])
        ratio = float((q.palette_distance_map(img, colours) > c["palette_distance"]).mean())
        out.append(q.rule("G2", q.PASS if ratio <= c["off_palette_max_ratio"] else q.FAIL, "off-palette pixel share",
                          round(ratio, 4), f"<= {c['off_palette_max_ratio']} (distance > {c['palette_distance']})"))
    else:
        out.append(q.rule("G2", q.SKIP, "off-palette pixel share", "no palette in config", ""))

    white = float((img >= 245).all(-1).mean())
    black = float((img <= 8).all(-1).mean())
    ok = white <= c["pure_white_max_ratio"] and black <= c["pure_black_max_ratio"]
    out.append(q.rule("G3", q.PASS if ok else q.FAIL, "pure white / pure black share",
                      f"white {white:.4f}, black {black:.4f}",
                      f"white <= {c['pure_white_max_ratio']}, black <= {c['pure_black_max_ratio']}"))

    mask = q.key_mask(img, cfg["key_color"])
    area = float(mask.mean())
    if key_plate:
        border = float(mask[ring].mean())
        ok = border >= c["key_border_min_ratio"] and c["key_area_min_ratio"] <= area <= c["key_area_max_ratio"]
        out.append(q.rule("G4", q.PASS if ok else q.FAIL, "key plate (border and area)",
                          f"border {border:.4f}, area {area:.4f}",
                          f"border >= {c['key_border_min_ratio']}, area {c['key_area_min_ratio']}-{c['key_area_max_ratio']}",
                          "the border must be flat key colour and the subject must leave enough of it"))
    else:
        out.append(q.rule("G4", q.PASS if area <= c["stray_key_max_ratio"] else q.FAIL, "stray key colour",
                          round(area, 4), f"<= {c['stray_key_max_ratio']}"))
    return out


def collect(paths):
    files = []
    for p in map(Path, paths):
        if p.is_dir():
            found = sorted(x for x in p.iterdir() if x.suffix.lower() in EXTENSIONS)
            if not found:
                raise q.InputError(f"no images in folder: {p}")
            files += found
        elif p.is_file():
            files.append(p)
        else:
            raise q.InputError(f"no such file or folder: {p}")
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="image files or folders of images")
    ap.add_argument("--background", help="a name from the config, or #RRGGBB")
    ap.add_argument("--framed", action="store_true", help="the image has a deliberate frame: measure G1 inside it")
    ap.add_argument("--key-plate", action="store_true", help="the image is a figure on a flat key colour, to be cut out")
    ap.add_argument("--config", help="JSON file that overrides the defaults")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not a.background and not a.key_plate:
        raise q.InputError("--background is required (or --key-plate)")
    q.need_imaging()
    cfg = q.load_config(a.config)
    items = [(f.name, check(f, cfg, a.background, a.framed, a.key_plate)) for f in collect(a.paths)]
    return q.report_files("IMAGE", items, a.json)


if __name__ == "__main__":
    sys.exit(q.main_guard(main))
