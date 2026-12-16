#!/usr/bin/env python3
"""Gate for a folder of downloaded generations, compared with a manifest.

Manifest: CSV with a header "id,type,seconds". type is image or video; seconds is
needed for video only.

File name to id: a leading number ("012_a1b2_4K.jpg", "12.mp4"), or S / SCENE / F
followed by a number ("S012.png", "HOOK_S001.mp4"). Sub-folders are searched.

  D1  exactly one file per id (missing, duplicate, extra, unknown and partial files fail)
  D2  extension matches the type
  D3  resolution (ffprobe)
  D4  video duration matches the manifest
  D5  not empty, readable, and above a size floor

Exit codes: 0 all good, 1 at least one FAIL, 2 input error.
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as q  # noqa: E402

IGNORE = {"desktop.ini", "thumbs.db", ".ds_store"}
PARTIAL = {".crdownload", ".tmp", ".part", ".download"}


def file_id(name):
    m = re.match(r"0*(\d+)(?=[_\-. ])", name)
    if m:
        return int(m.group(1))
    m = re.search(r"(?i)(?<![A-Za-z0-9])(?:scene|s|f)[_-]?0*(\d+)(?=[_.\-]|$)", name)
    return int(m.group(1)) if m else None


def read_manifest(path):
    try:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise q.InputError(f"cannot read manifest {path}: {e}")
    items = []
    for n, row in enumerate(rows, start=2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        try:
            number = int(row["id"])
            kind = row["type"].lower()
            seconds = float(row["seconds"]) if row.get("seconds") else None
        except (KeyError, ValueError):
            raise q.InputError(f"manifest line {n}: need id,type,seconds (id a whole number)")
        if kind not in ("image", "video"):
            raise q.InputError(f"manifest line {n}: type must be image or video")
        items.append((number, kind, seconds))
    if not items:
        raise q.InputError("manifest has no rows")
    return items


def media_info(path):
    info = q.probe(path)
    if info is None:
        return None
    video = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    if not video or not video.get("width"):
        return None
    try:
        seconds = float(info.get("format", {}).get("duration"))
    except (TypeError, ValueError):
        seconds = None
    return video["width"], video["height"], seconds


def check(folder, items, cfg):
    c = cfg["downloads"]
    folder = Path(folder)
    if not folder.is_dir():
        raise q.InputError(f"download folder not found: {folder}")
    q.need_tool("ffprobe")
    results, stats = [], {"matched": 0, "bytes": 0}

    def add(code, ok, text):
        results.append({"rule": code, "status": q.PASS if ok else q.FAIL, "text": text})

    files = sorted(p for p in folder.rglob("*") if p.is_file() and p.name.lower() not in IGNORE)
    groups = {}
    for p in files:
        if p.suffix.lower() in PARTIAL:
            add("D1", False, f"unfinished download: {p.name}")
            continue
        number = file_id(p.name)
        if number is None:
            add("D1", False, f"unknown file (no id in the name): {p.name}")
        else:
            groups.setdefault(number, []).append(p)
    wanted = set()
    for number, _, _ in items:
        if number in wanted:
            add("D1", False, f"id {number} appears twice in the manifest")
        wanted.add(number)
    for number in sorted(set(groups) - wanted):
        add("D1", False, f"extra file, id {number} is not in the manifest: " + ", ".join(p.name for p in groups[number]))

    for number, kind, seconds in items:
        label = f"id {number} {kind}"
        found = groups.get(number, [])
        if len(found) != 1:
            add("D1", False, f"{label}: " + ("missing" if not found else "duplicate: " + ", ".join(p.name for p in found)))
            continue
        path = found[0]
        size = path.stat().st_size
        stats["matched"] += 1
        stats["bytes"] += size
        add("D1", True, f"{label}: {path.name} ({size} bytes)")
        allowed = c[f"{kind}_extensions"]
        add("D2", path.suffix.lower() in allowed, f"{label}: extension {path.suffix.lower()} (allowed {', '.join(allowed)})")
        if size == 0:
            add("D5", False, f"{label}: empty file")
            continue
        info = media_info(path)
        if info is None:
            add("D5", False, f"{label}: unreadable (ffprobe)")
            continue
        w, h, duration = info
        if kind == "image":
            ok = max(w, h) >= c["image_min_long_side"] and min(w, h) >= c["image_min_short_side"]
            add("D3", ok, f"{label}: {w}x{h} (need at least {c['image_min_long_side']}x{c['image_min_short_side']}, either way up)")
            add("D5", size >= c["image_min_bytes"], f"{label}: {size} bytes (floor {c['image_min_bytes']})")
            continue
        forbidden = c["video_forbidden_long_side"]
        sizes = [tuple(s) for s in c["video_sizes"]]
        allowed_text = " or ".join(f"{a}x{b}" for a, b in sizes)
        if forbidden and max(w, h) >= forbidden:
            add("D3", False, f"{label}: {w}x{h} is at or above the forbidden long side {forbidden}")
        else:
            add("D3", (w, h) in sizes, f"{label}: {w}x{h} (need {allowed_text})")
        if seconds is None:
            add("D4", False, f"{label}: no seconds in the manifest")
        elif duration is None:
            add("D4", False, f"{label}: file duration unreadable")
        else:
            add("D4", abs(duration - seconds) <= c["duration_tolerance"],
                f"{label}: {duration:.2f} s, manifest {seconds:g} s (+-{c['duration_tolerance']})")
        if duration:
            rate = size / duration
            add("D5", rate >= c["video_min_bytes_per_second"],
                f"{label}: {rate:.0f} bytes/s (floor {c['video_min_bytes_per_second']})")
        else:
            add("D5", False, f"{label}: no duration, bytes/s unknown")
    return results, stats


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--manifest", required=True, help="CSV with id,type,seconds")
    ap.add_argument("--config", help="JSON file that overrides the defaults")
    ap.add_argument("--all", action="store_true", help="also print the lines that passed")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    cfg = q.load_config(a.config)
    items = read_manifest(a.manifest)
    results, stats = check(a.folder, items, cfg)
    failed = [r for r in results if r["status"] == q.FAIL]
    if a.json:
        print(json.dumps({"results": results, "failed": len(failed), **stats}, indent=1))
    else:
        for r in results:
            if a.all or r["status"] == q.FAIL:
                print(f"{r['status']} {r['rule']} {r['text']}")
        print(f"DOWNLOADS: {stats['matched']}/{len(items)} manifest rows have their file, "
              f"{stats['bytes'] / 1e6:.2f} MB; {len(failed)} FAIL")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(q.main_guard(main))
