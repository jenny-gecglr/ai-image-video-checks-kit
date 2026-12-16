#!/usr/bin/env python3
"""Gate for the edit plan: do scene durations fit the narration?

Scenes (JSON): {"scenes": [{"id": 1, "duration": 4.0, "transition": 0.5, "text": "..."}]}
"transition" is the overlap in seconds with the next scene (default 0). "text" is the
narration that scene should show.

Transcript: an .srt file, or JSON {"words": [{"word": "...", "start": 0.0, "end": 0.3}]}.
Word timestamps are exact; with SRT, positions inside a cue are estimated in proportion.

  SY1  total picture length against audio length
  SY2  every scene's sentence starts near the scene start and ends before the scene ends
  SY3  the last scene does not run long after (or stop before) the last word

Exit codes: 0 all good, 1 at least one FAIL, 2 input error.
"""
import argparse
import bisect
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as q  # noqa: E402

WORD_RE = re.compile(r"[^\W_]+(?:['\u2019\-][^\W_]+)*")
SRT_TIME = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")
EPS = 1e-6


def squash(text):
    return re.sub(r"[\W_]+", "", text.lower().replace("\u2019", "'"))


def read_transcript(path):
    """-> list of (squashed text, start, end, [word lengths])."""
    try:
        raw = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise q.InputError(f"cannot read transcript: {e}")
    units = []
    if Path(path).suffix.lower() == ".srt":
        for block in re.split(r"\n\s*\n", raw.strip()):
            lines = [x for x in block.splitlines() if x.strip()]
            for i, line in enumerate(lines):
                m = SRT_TIME.search(line)
                if m:
                    g = [int(x) for x in m.groups()]
                    start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
                    end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
                    text = " ".join(lines[i + 1:])
                    units.append((squash(text), start, end, [len(squash(w)) for w in WORD_RE.findall(text)]))
                    break
    else:
        try:
            for x in json.loads(raw)["words"]:
                word = squash(str(x["word"]))
                units.append((word, float(x["start"]), float(x["end"]), [len(word)]))
        except (ValueError, KeyError, TypeError) as e:
            raise q.InputError(f'transcript JSON must be {{"words": [{{"word","start","end"}}]}}: {e!r}')
    units = [u for u in units if u[0]]
    if not units:
        raise q.InputError("no words in the transcript")
    return units


class Stream:
    """The transcript as one string that keeps word boundaries and times."""

    def __init__(self, units):
        self.units = units
        self.text = "".join(u[0] for u in units)
        self.offsets, self.starts, self.ends = [], set(), set()
        n = 0
        for u in units:
            self.offsets.append(n)
            k = n
            for length in u[3]:
                self.starts.add(k)
                k += length
                self.ends.add(k)
            n += len(u[0])

    def time(self, pos, end=False):
        p = pos - 1 if end else pos
        i = bisect.bisect_right(self.offsets, p) - 1
        word, start, stop = self.units[i][:3]
        f = (p - self.offsets[i] + (1 if end else 0)) / max(1, len(word))
        return start + f * (stop - start)

    def find(self, needle, pos):
        """First match at or after pos that begins and ends on word boundaries."""
        i = self.text.find(needle, pos)
        while i >= 0:
            if i in self.starts and i + len(needle) in self.ends:
                return i
            i = self.text.find(needle, i + 1)
        return -1

    def position_at(self, t):
        for i, u in enumerate(self.units):
            if u[2] > t:
                return self.offsets[i]
        return len(self.text)


def read_scenes(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        scenes = [{"id": s["id"], "duration": float(s["duration"]), "transition": float(s.get("transition", 0)),
                   "text": str(s.get("text", ""))} for s in data["scenes"]]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise q.InputError(f'scenes JSON must be {{"scenes": [{{"id","duration","text"}}]}}: {e!r}')
    if not scenes:
        raise q.InputError("no scenes")
    return scenes


def check(scenes, units, audio_seconds, cfg, start=0.0, end=None):
    c = cfg["sync"]
    stream = Stream(units)
    begins, t = [], 0.0
    for i, s in enumerate(scenes):
        begins.append(t)
        t += s["duration"] - (s["transition"] if i < len(scenes) - 1 else 0.0)
    total = t
    target = (end if end is not None else audio_seconds) - start
    out, warnings = [], []

    ok = target - c["video_shorter_max"] - EPS <= total <= target + c["video_longer_max"] + EPS
    out.append(q.rule("SY1", q.PASS if ok else q.FAIL, "picture length minus audio length",
                      f"picture {total:.2f} s, audio {target:.2f} s, difference {total - target:+.2f} s",
                      f"-{c['video_shorter_max']} to +{c['video_longer_max']} s"))

    problems, found = [], 0
    pos = stream.position_at(start - 1.0) if start > 0 else 0
    for i, s in enumerate(scenes):
        name = f"scene {s['id']}"
        if not s["duration"] > 0:
            problems.append(f"{name}: duration is not above 0")
            continue
        needle = squash(s["text"])
        if not needle:
            problems.append(f"{name}: no text")
            continue
        at = stream.find(needle, pos)
        out_of_order = False
        if at < 0:
            at = stream.find(needle, 0)
            out_of_order = at >= 0
        if at < 0:
            problems.append(f"{name}: text not found in the transcript: {s['text'][:60]!r}")
            continue
        if out_of_order:
            problems.append(f"{name}: text is spoken before an earlier scene's text: {s['text'][:50]!r}")
        else:
            pos = at + len(needle)
        found += 1
        said_from, said_to = stream.time(at), stream.time(at + len(needle), end=True)
        s0 = start + begins[i]
        s1 = s0 + s["duration"]
        if abs(said_from - s0) > c["start_tolerance"] + EPS:
            problems.append(f"{name}: speech starts {said_from - s0:+.2f} s from the scene start "
                            f"(scene {s0:.2f}, speech {said_from:.2f})")
        if said_to > s1 + c["end_tolerance"] + EPS:
            problems.append(f"{name}: speech ends {said_to - s1:.2f} s after the scene ends "
                            f"(scene end {s1:.2f}, speech end {said_to:.2f})")
        if s["duration"] - (said_to - said_from) > c["long_scene_warning"]:
            warnings.append(f"{name}: scene is {s['duration'] - (said_to - said_from):.1f} s longer than its text")
    out.append(q.rule("SY2", q.FAIL if problems else q.PASS, "scene text inside its scene",
                      f"{len(scenes)} scenes, {found} texts located, {len(problems)} problems",
                      f"start +-{c['start_tolerance']} s, end <= scene end + {c['end_tolerance']} s"))

    last_word = end if end is not None else max(u[2] for u in units)
    finish = start + total
    ok = last_word - c["video_shorter_max"] - EPS <= finish <= last_word + c["tail_max"] + EPS
    out.append(q.rule("SY3", q.PASS if ok else q.FAIL, "tail after the last word",
                      f"picture ends {finish:.2f}, speech ends {last_word:.2f}, tail {finish - last_word:+.2f} s",
                      f"-{c['video_shorter_max']} to +{c['tail_max']} s"))
    return out, problems, warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenes", help="scenes JSON")
    ap.add_argument("--transcript", required=True, help=".srt or word-timestamp .json")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--audio", help="narration file (length read with ffprobe)")
    group.add_argument("--audio-seconds", type=float)
    ap.add_argument("--start", type=float, default=0.0, help="section check: audio second of the first scene")
    ap.add_argument("--end", type=float, help="section check: audio second where the section ends")
    ap.add_argument("--config", help="JSON file that overrides the defaults")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    cfg = q.load_config(a.config)
    scenes = read_scenes(a.scenes)
    units = read_transcript(a.transcript)
    seconds = a.audio_seconds
    if a.audio:
        info = q.probe(a.audio)
        if info is None:
            raise q.InputError(f"cannot read audio: {a.audio}")
        seconds = float(info["format"]["duration"])
    results, problems, warnings = check(scenes, units, seconds, cfg, a.start, a.end)
    if a.json:
        print(json.dumps({"rules": results, "problems": problems, "warnings": warnings}, indent=1))
    else:
        print(f"SYNC: {Path(a.scenes).name}")
        for r in results:
            q.print_rules([r])
            if r["rule"] == "SY2":
                for p in problems[:8]:
                    print(f"       - {p}")
                if len(problems) > 8:
                    print(f"       ... and {len(problems) - 8} more (use --json)")
        for w in warnings[:8]:
            print(f"note: {w}")
        print(f"RESULT: {q.overall(results)}")
    return 1 if q.overall(results) == q.FAIL else 0


if __name__ == "__main__":
    sys.exit(q.main_guard(main))
