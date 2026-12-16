#!/usr/bin/env python3
"""List, for every timed clip in the prompt file, the subtitle sentences spoken during it.

  python scripts/timing_table.py prompts.txt narration.srt [-o table.md]

Headers need a time range: "001 | VIDEO | 0:00.0-0:05.0". For each sentence the table
shows how much of the sentence falls inside the clip, and how much of the clip it fills.
A sentence that fills more than half of the clip is named as the dominant one.
It does not judge meaning; you do, reading the prompt next to the sentence.

Exit codes: 0 table written, 2 input error.
"""
import argparse
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prompts as p  # noqa: E402

RANGE = re.compile(r"(\d+):(\d+(?:\.\d+)?)\s*-\s*(\d+):(\d+(?:\.\d+)?)")
SRT_TIME = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")


def read_srt(path):
    cues = []
    for block in re.split(r"\n\s*\n", p.read_text(path).strip()):
        lines = [x for x in block.splitlines() if x.strip()]
        for i, line in enumerate(lines):
            m = SRT_TIME.search(line)
            if m:
                g = m.groups()
                start = int(g[0]) * 3600 + int(g[1]) * 60 + int(g[2]) + float("0." + g[3])
                end = int(g[4]) * 3600 + int(g[5]) * 60 + int(g[6]) + float("0." + g[7])
                cues.append((start, end, " ".join(lines[i + 1:]).strip()))
                break
    if not cues:
        raise p.InputError(f"no subtitle cues in {path}")
    return cues


def timed_clips(entries):
    clips = []
    for e in entries:
        m = RANGE.search(e["fields"])
        if not m:
            raise p.InputError(f"entry {e['id']} has no time range like 0:00.0-0:05.0 in its header")
        start = int(m.group(1)) * 60 + float(m.group(2))
        end = int(m.group(3)) * 60 + float(m.group(4))
        if end <= start:
            raise p.InputError(f"entry {e['id']}: the range ends before it starts")
        clips.append((e["id"], e["kind"], start, end))
    return clips


def clock(t):
    tenths = int(round(t * 10))
    return f"{tenths // 600:02d}:{(tenths % 600) / 10:04.1f}"


def table(clips, cues):
    out = ["# Clip timing table", "",
           "Each sentence shows (share of the sentence inside the clip / share of the clip it fills). "
           "Dominant = a sentence filling more than half of the clip. Meaning is not judged here.", "",
           "| No | Type | Range | Sentences during the clip | Dominant sentence |",
           "|---|---|---|---|---|"]
    for number, kind, begin, end in clips:
        length = end - begin
        parts = []
        for start, stop, text in cues:
            overlap = min(end, stop) - max(begin, start)
            if overlap <= 0.0005:
                continue
            parts.append((text.replace("|", "/"), overlap / max(stop - start, 1e-6), overlap / length, start))
        cell = "<br>".join(f"[{clock(at)}] {text} ({a:.0%} / {b:.0%})" for text, a, b, at in parts) or "(silent)"
        leading = [x[0] for x in parts if x[2] > 0.5]
        if leading:
            dominant = "<br>".join(leading)
        elif parts:
            largest = max(parts, key=lambda x: x[2])
            dominant = f"none (largest {largest[2]:.0%}): {largest[0]}"
        else:
            dominant = "(silent)"
        out.append(f"| {number} | {kind.upper()} | {clock(begin)}-{clock(end)} | {cell} | {dominant} |")
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompts")
    ap.add_argument("srt")
    ap.add_argument("-o", "--out", help="write the Markdown here instead of printing it")
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    try:
        clips = timed_clips(p.read_prompts(a.prompts))
        cues = read_srt(a.srt)
        text = table(clips, cues)
        if a.out:
            if Path(a.out).resolve() in (Path(a.prompts).resolve(), Path(a.srt).resolve()):
                raise p.InputError("--out would overwrite an input file")
            try:
                Path(a.out).write_text(text, encoding="utf-8")
            except OSError as e:
                raise p.InputError(f"cannot write {a.out}: {e}")
            print(f"{len(clips)} clips, {len(cues)} cues -> {a.out}")
        else:
            print(text, end="")
    except p.InputError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
