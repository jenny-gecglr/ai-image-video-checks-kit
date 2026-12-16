#!/usr/bin/env python3
"""Does every item in the generation project carry the prompt its name says it should?

  python scripts/match_prompts.py prompts.txt items.json [--prefix P]

items.json is what you collected from the generator, one of:
  {"P001": "prompt text as the item shows it", "P002": "#1a2b3c4d"}
  {"images": {"P001": "..."}, "videos": {"P002": "..."}}
A value starting with "#" is a fingerprint made by scripts/fingerprint.js.

  M1  every prompt has an item with its name
  M2  no item without a prompt (with --prefix: only names that start with it)
  M3  the item's prompt is the one under that number (first --length characters)
  M4  names and fingerprints are unique, so a swap can be seen
  M5  enough prompt text was collected to compare
  M6  every START IMAGE named by a video exists among the images

Exit codes: 0 everything matches, 1 at least one problem, 2 input error.
"""
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prompts as p  # noqa: E402

KINDS = ("image", "video")


def read_items(path):
    """-> {"image": {name_lower: (name, value)}, "video": {...}, "flat": bool}"""
    try:
        data = json.loads(p.read_text(path))
    except ValueError as e:
        raise p.InputError(f"{path} is not valid JSON: {e}")
    if not isinstance(data, dict) or not data:
        raise p.InputError("items JSON must be a non-empty object")
    split = "images" in data or "videos" in data
    out = {"flat": not split}
    for kind in KINDS:
        source = data.get(kind + "s", {}) if split else data
        if not isinstance(source, dict) or not all(isinstance(v, str) for v in source.values()):
            raise p.InputError("item values must be text")
        out[kind] = {str(k).strip().lower(): (str(k).strip(), v) for k, v in source.items()}
        if len(out[kind]) != len(source):
            raise p.InputError("two item names differ only in upper or lower case")
    return out


def match(entries, items, prefix="", video_suffix="", length=400):
    """-> (list of (code, message), number of matching entries)."""
    problems = []
    for e in entries:
        e["name"] = prefix + e["id"] + (video_suffix if e["kind"] == "video" else "")
        e["print"] = p.normalise(e["prompt"])[:length]

    keys = [(None if items["flat"] else e["kind"], e["name"].lower()) for e in entries]
    for key in sorted({k for k in keys if keys.count(k) > 1}, key=str):
        problems.append(("M4", f"name {key[1]} is expected more than once"))
    by_print = {}
    for e in entries:
        by_print.setdefault((e["kind"], e["print"]), []).append(e["name"])
    for names in by_print.values():
        if len(names) > 1:
            problems.append(("M4", f"{', '.join(names)}: the first {length} characters are identical, a swap cannot be seen"))

    good = 0
    for e in entries:
        found = items[e["kind"]].get(e["name"].lower())
        label = f"{e['name']} ({e['kind']})"
        if found is None:
            problems.append(("M1", f"{label}: no item with this name"))
            continue
        value = found[1].strip()
        same_kind = [x for x in entries if x["kind"] == e["kind"]]
        if value.startswith("#"):
            got = value[1:].lower()
            ok = got == p.djb2(e["print"])
            owners = [x["name"] for x in same_kind if p.djb2(x["print"]) == got]
        else:
            got = p.normalise(value)[:length]
            ok = got == e["print"]
            owners = [x["name"] for x in same_kind if x["print"] == got]
            # A cut-off copy of the right prompt is "too short"; a short prompt that is not one is a mismatch.
            if not ok and not owners and e["print"].startswith(got):
                problems.append(("M5", f"{label}: only {len(got)} characters collected, need {len(e['print'])}"))
                continue
        if ok:
            good += 1
        else:
            where = f"it is the prompt of {', '.join(owners)}" if owners else "it is not in the prompt file"
            problems.append(("M3", f"{label}: different prompt; {where}"))

    expected = {kind: {e["name"].lower() for e in entries if e["kind"] == kind} for kind in KINDS}
    if items["flat"]:
        both = expected["image"] | expected["video"]
        extras = [items["image"][k][0] for k in sorted(set(items["image"]) - both)]
    else:
        extras = [items[kind][k][0] for kind in KINDS for k in sorted(set(items[kind]) - expected[kind])]
    for name in extras:
        if name.lower().startswith(prefix.lower()):
            problems.append(("M2", f"{name}: item without a prompt"))

    images = set(items["image"])
    for e in entries:
        if e["kind"] == "video" and e["start"] and e["start"].lower() not in images:
            problems.append(("M6", f"{e['name']}: start image {e['start']} is not among the items"))
    return problems, good


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompts", help="numbered prompt file")
    ap.add_argument("items", help="JSON collected from the generator")
    ap.add_argument("--prefix", default="", help="item name = prefix + number")
    ap.add_argument("--video-suffix", default="", help="added to the name of video entries")
    ap.add_argument("--length", type=int, default=400, help="characters compared (default 400)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    try:
        if a.length < 1:
            raise p.InputError("--length must be 1 or more")
        entries = p.read_prompts(a.prompts)
        items = read_items(a.items)
    except p.InputError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    problems, good = match(entries, items, a.prefix, a.video_suffix, a.length)
    if a.json:
        print(json.dumps({"matched": good, "total": len(entries),
                          "problems": [{"code": c, "message": m} for c, m in problems]}, indent=1))
    else:
        for code, message in problems:
            print(f"{code} {message}")
        print(f"RESULT: {good}/{len(entries)} match, {len(problems)} problems"
              + ("" if not problems else "; do not download yet"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
