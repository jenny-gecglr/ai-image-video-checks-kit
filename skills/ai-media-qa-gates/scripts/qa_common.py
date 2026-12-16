"""Shared code for the QA gates: configuration, colour maths, ffmpeg helpers, reports.

Every number a gate compares against lives in DEFAULTS and can be replaced by a JSON
file (--config). An unknown key is an error, so a typo never silently keeps a default.
"""
import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

PASS, FAIL, REVIEW, SKIP = "PASS", "FAIL", "REVIEW", "SKIP"

DEFAULTS = {
    "palette": [],
    "backgrounds": {},
    "key_color": "#FF00FF",
    "image": {
        "analysis_size": 384,
        "background_max_distance": 25.0,
        "key_background_max_distance": 12.0,
        "palette_distance": 25.0,
        "off_palette_max_ratio": 0.15,
        "pure_white_max_ratio": 0.01,
        "pure_black_max_ratio": 0.01,
        "stray_key_max_ratio": 0.005,
        "key_border_min_ratio": 0.98,
        "key_area_min_ratio": 0.30,
        "key_area_max_ratio": 0.98,
    },
    "clip": {
        "frames": 6,
        "analysis_size": 384,
        "background_max_distance": 25.0,
        "bar_max_ratio": 0.02,
        "bar_darkness": 14,
        "bar_flatness": 3.0,
        "subject_distance": 22.0,
        "subject_min_ratio": 0.003,
        "subject_edge_max_ratio": 0.02,
        "motion_min": 5.0,
        "palette_distance": 25.0,
        "off_palette_max_ratio": 0.20,
    },
    "downloads": {
        "image_extensions": [".png", ".jpg", ".jpeg", ".webp"],
        "video_extensions": [".mp4"],
        "image_min_long_side": 3840,
        "image_min_short_side": 2160,
        "video_sizes": [[1920, 1080]],
        "video_forbidden_long_side": 3840,
        "duration_tolerance": 1.0,
        "image_min_bytes": 500000,
        "video_min_bytes_per_second": 200000,
    },
    "sync": {
        "video_longer_max": 1.5,
        "video_shorter_max": 0.25,
        "start_tolerance": 0.75,
        "end_tolerance": 0.75,
        "long_scene_warning": 10.0,
        "tail_max": 5.0,
    },
    "render": {
        "sizes": [[1920, 1080], [3840, 2160]],
        "preview_sizes": [[854, 480], [854, 476]],
        "fps": 30.0,
        "duration_tolerance": 1.5,
        "video_codecs": ["h264", "hevc"],
        "pix_fmt": "yuv420p",
        "audio_codec": "aac",
        "audio_channels": 2,
        "audio_sample_rate": 48000,
        "loudness_lufs": -16.0,
        "loudness_tolerance": 1.5,
        "true_peak_max": -1.0,
        "frame_count_tolerance": 2,
        "black_luma": 40,
        "black_max_ratio": 0.50,
        "freeze_max_seconds": 6.0,
    },
}


class InputError(Exception):
    """A missing file, a bad argument or a missing tool. Exit code 2."""


def utf8_output():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def _merge(base, extra, path):
    for key, value in extra.items():
        if key.startswith("_"):
            continue
        where = f"{path}{key}"
        if path == "backgrounds.":
            base[key] = value
            continue
        if key not in base:
            raise InputError(f"unknown config key: {where}")
        if isinstance(base[key], dict):
            if not isinstance(value, dict):
                raise InputError(f"config key {where} must be an object")
            _merge(base[key], value, where + ".")
        elif isinstance(base[key], (int, float)) and base[key] is not None:
            if value is None and key == "video_forbidden_long_side":
                base[key] = None
            elif isinstance(value, bool) or not isinstance(value, (int, float)):
                raise InputError(f"config key {where} must be a number")
            else:
                base[key] = value
        elif isinstance(base[key], list):
            if not isinstance(value, list):
                raise InputError(f"config key {where} must be a list")
            base[key] = value
        else:
            base[key] = value


def load_config(path=None):
    cfg = copy.deepcopy(DEFAULTS)
    if path:
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            raise InputError(f"cannot read config {path}: {e}")
        if not isinstance(data, dict):
            raise InputError("config must be a JSON object")
        _merge(cfg, data, "")
    for h in list(cfg["palette"]) + list(cfg["backgrounds"].values()) + [cfg["key_color"]]:
        parse_hex(h)
    return cfg


def parse_hex(text):
    t = str(text).lstrip("#")
    if len(t) != 6:
        raise InputError(f"not a #RRGGBB colour: {text}")
    try:
        return tuple(int(t[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        raise InputError(f"not a #RRGGBB colour: {text}")


def resolve_background(cfg, name):
    if name in cfg["backgrounds"]:
        return cfg["backgrounds"][name]
    if str(name).startswith("#"):
        parse_hex(name)
        return name
    known = ", ".join(cfg["backgrounds"]) or "none defined"
    raise InputError(f"unknown background '{name}' (config names: {known}; or pass #RRGGBB)")


def need_imaging():
    try:
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError as e:
        raise InputError(f"numpy and Pillow are required: pip install numpy pillow ({e})")


def need_tool(name):
    if not shutil.which(name):
        raise InputError(f"{name} not found on PATH (install ffmpeg)")


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def probe(path):
    """ffprobe as a dict, or None when the file cannot be read."""
    need_tool("ffprobe")
    r = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    if r.returncode != 0:
        return None
    try:
        data = json.loads(r.stdout)
    except ValueError:
        return None
    return data if data.get("streams") else None


def lab(rgb):
    """sRGB (0-255) to CIELAB, D65."""
    import numpy as np
    x = np.asarray(rgb, float) / 255
    x = np.where(x > 0.04045, ((x + 0.055) / 1.055) ** 2.4, x / 12.92)
    m = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]])
    xyz = x @ m.T / np.array([.95047, 1, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def distance(rgb_a, rgb_b):
    import numpy as np
    return float(np.sqrt(((lab(rgb_a) - lab(rgb_b)) ** 2).sum()))


def palette_distance_map(img, colours):
    """Per pixel: Lab distance to the nearest palette colour."""
    import numpy as np
    pixels = lab(img)
    best = None
    for c in colours:
        d = np.sqrt(((pixels - lab(c)) ** 2).sum(-1))
        best = d if best is None else np.minimum(best, d)
    return best


def key_mask(img, key_hex):
    """True where a pixel looks like the key colour (per channel: near on the high side, near on the low side)."""
    import numpy as np
    mask = np.ones(img.shape[:2], bool)
    for i, v in enumerate(parse_hex(key_hex)):
        mask &= (img[..., i] > v - 85) if v >= 128 else (img[..., i] < v + 110)
    return mask


def border_mask(h, w, fraction):
    import numpy as np
    k = max(1, int(min(h, w) * fraction))
    m = np.zeros((h, w), bool)
    m[:k] = m[-k:] = True
    m[:, :k] = m[:, -k:] = True
    return m


def load_rgb(path, size):
    import numpy as np
    from PIL import Image
    try:
        im = Image.open(path).convert("RGB")
        im.thumbnail((size, size), Image.BOX)
        return np.asarray(im)
    except Exception as e:
        raise InputError(f"cannot read image {path}: {e}")


def rule(code, status, name, value, limit, note=""):
    return {"rule": code, "status": status, "name": name, "value": value, "limit": limit, "note": note}


def overall(results):
    states = {r["status"] for r in results}
    return FAIL if FAIL in states else (REVIEW if REVIEW in states else PASS)


def print_rules(results):
    for r in results:
        line = f"{r['rule']:<4} {r['status']:<6} {r['name']}: {r['value']}"
        if r["limit"]:
            line += f"  (limit {r['limit']})"
        print(line)
        if r["note"] and r["status"] != PASS:
            print(f"            {r['note']}")


def report_files(title, items, as_json):
    """items: list of (name, results). Returns the exit code."""
    failed = [n for n, r in items if overall(r) == FAIL]
    review = [n for n, r in items if overall(r) == REVIEW]
    if as_json:
        print(json.dumps([{"file": n, "status": overall(r), "rules": r} for n, r in items], indent=1))
        return 1 if failed else 0
    if len(items) == 1:
        print(f"{title}: {items[0][0]}")
        print_rules(items[0][1])
        print(f"RESULT: {overall(items[0][1])}")
    else:
        for name, results in items:
            print(f"{overall(results):<6} {name}")
            for r in results:
                if r["status"] in (FAIL, REVIEW):
                    print(f"         {r['rule']} {r['name']}: {r['value']}  (limit {r['limit']})")
        print(f"\n{title}: {len(items) - len(failed)}/{len(items)} without FAIL; "
              f"{len(failed)} FAIL, {len(review)} to review by eye")
    return 1 if failed else 0


def main_guard(func):
    """Run a gate's main(); turn input problems into exit code 2 with one clear line."""
    utf8_output()
    try:
        return func()
    except InputError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
