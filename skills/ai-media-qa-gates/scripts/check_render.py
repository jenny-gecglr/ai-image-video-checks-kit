#!/usr/bin/env python3
"""Gate for the finished render, before it is uploaded.

  RN1  resolution, no rotation metadata
  RN2  constant frame rate at the expected value
  RN3  video length equals audio length (and --seconds, if given)
  RN4  exactly one audio stream: codec, channels, sample rate
  RN5  integrated loudness and true peak (ffmpeg ebur128)
  RN6  decodes without errors, frame count, black start or end, long frozen stretch
  RN7  video codec, pixel format, mp4 container

Exit codes: 0 all good, 1 at least one FAIL, 2 input error.
"""
import argparse
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as q  # noqa: E402

NAMES = {"RN1": "resolution", "RN2": "frame rate", "RN3": "video and audio length", "RN4": "audio stream",
         "RN5": "loudness", "RN6": "decode, frames, black, freeze", "RN7": "video codec and container"}


def number(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def rate(text):
    try:
        return float(Fraction(text))
    except (ValueError, ZeroDivisionError, TypeError):
        return None


def black_ratio(video, start, seconds, luma):
    r = q.run(["ffmpeg", "-nostats", "-v", "info", "-ss", f"{start:.3f}", "-t", f"{seconds:.3f}", "-i", str(video),
               "-map", "0:v:0", "-vf", "signalstats,metadata=print:key=lavfi.signalstats.YMAX", "-an", "-f", "null", "-"])
    ys = [float(x) for x in re.findall(r"YMAX=([\d.]+)", r.stderr)]
    return sum(1 for y in ys if y < luma) / len(ys) if ys else None


def check(video, cfg, preview=False, seconds=None, fps=None, size=None):
    c = cfg["render"]
    video = Path(video)
    if not video.is_file():
        raise q.InputError(f"video not found: {video}")
    q.need_tool("ffmpeg")
    q.need_tool("ffprobe")
    fps = fps or c["fps"]
    out = []

    def add(code, ok, value, limit):
        out.append(q.rule(code, q.PASS if ok else q.FAIL, NAMES[code], value, limit))

    info = q.probe(video) if video.stat().st_size > 0 else None
    if info is None:
        why = "empty file" if video.stat().st_size == 0 else "ffprobe cannot read the file"
        for code in NAMES:
            add(code, False, why, "a readable, non-empty file")
        return out
    streams = info["streams"]
    vs = next((s for s in streams if s.get("codec_type") == "video"), None)
    au = next((s for s in streams if s.get("codec_type") == "audio"), None)
    audio_count = sum(1 for s in streams if s.get("codec_type") == "audio")
    fmt = info.get("format", {})
    if vs is None:
        for code in ("RN1", "RN2", "RN3", "RN6", "RN7"):
            add(code, False, "no video stream", "a video stream")
    vd = (number(vs.get("duration")) or number(fmt.get("duration"))) if vs else None
    ad = number(au.get("duration")) if au else None

    if vs:
        w, h = vs.get("width"), vs.get("height")
        turns = [number((vs.get("tags") or {}).get("rotate")) or 0.0]
        turns += [number(x.get("rotation")) or 0.0 for x in vs.get("side_data_list") or []]
        rotation = max(turns, key=abs)
        allowed = [tuple(size)] if size else [tuple(s) for s in (c["preview_sizes"] if preview else c["sizes"])]
        text = " or ".join(f"{a}x{b}" for a, b in allowed)
        if abs(rotation) > 0.01:
            add("RN1", False, f"{w}x{h}, rotation {rotation:g}", "rotation 0")
        else:
            add("RN1", (w, h) in allowed, f"{w}x{h}", text)

        rf, af = rate(vs.get("r_frame_rate")), rate(vs.get("avg_frame_rate"))
        ok = rf is not None and af is not None and abs(rf - fps) < 0.01 and abs(af - fps) < 0.05
        add("RN2", ok, f"base {vs.get('r_frame_rate')}, average {vs.get('avg_frame_rate')}", f"{fps:g} fps, constant")

        tol = c["duration_tolerance"]
        if au is None:
            add("RN3", False, f"video {vd} s, no audio stream", f"+-{tol} s")
        elif vd is None or ad is None:
            add("RN3", False, f"video {vd}, audio {ad}: length unreadable", f"+-{tol} s")
        else:
            ok = abs(vd - ad) <= tol
            text = f"video {vd:.2f} s, audio {ad:.2f} s"
            if seconds is not None:
                ok = ok and abs(vd - seconds) <= tol and abs(ad - seconds) <= tol
                text += f", expected {seconds:g} s"
            add("RN3", ok, text, f"+-{tol} s")

    need = f"one {c['audio_codec']} stream, {c['audio_channels']} channels, {c['audio_sample_rate']} Hz"
    loud = f"{c['loudness_lufs']} +-{c['loudness_tolerance']} LUFS, peak <= {c['true_peak_max']} dBTP"
    if au is None:
        add("RN4", False, "no audio stream", need)
        add("RN5", False, "no audio stream, not measured", loud)
    else:
        ok = (audio_count == 1 and au.get("codec_name") == c["audio_codec"] and au.get("channels") == c["audio_channels"]
              and str(au.get("sample_rate")) == str(c["audio_sample_rate"]))
        add("RN4", ok, f"{audio_count} stream(s), {au.get('codec_name')}, {au.get('channels')} ch, {au.get('sample_rate')} Hz", need)
        r = q.run(["ffmpeg", "-nostats", "-i", str(video), "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"])
        summary = r.stderr.split("Summary:")[-1] if "Summary:" in r.stderr else ""
        mi = re.search(r"\bI:\s+(-?[\d.]+) LUFS", summary)
        mp = re.search(r"\bPeak:\s+(-?[\d.]+) dBFS", summary)
        if not mi or not mp:
            add("RN5", False, "loudness not readable (silent audio?)", loud)
        else:
            lufs, peak = float(mi.group(1)), float(mp.group(1))
            ok = abs(lufs - c["loudness_lufs"]) <= c["loudness_tolerance"] and peak <= c["true_peak_max"]
            add("RN5", ok, f"{lufs} LUFS, peak {peak} dBTP", loud)

    if vs:
        errors = q.run(["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:v:0", "-f", "null", "-"])
        r = q.run(["ffmpeg", "-v", "info", "-i", str(video), "-map", "0:v:0", "-vf", "freezedetect=n=-60dB:d=0.5",
                   "-an", "-f", "null", "-"])
        counted = [int(x) for x in re.findall(r"frame=\s*(\d+)", r.stderr)]
        frozen = [float(x) for x in re.findall(r"freeze_duration:\s*([\d.]+)", r.stderr)]
        starts = re.findall(r"freeze_start:\s*([\d.]+)", r.stderr)
        if len(starts) > len(frozen) and vd is not None:
            frozen.append(vd - float(starts[-1]))  # a freeze that lasts to the end reports no duration
        longest = max(frozen, default=0.0)
        expected = vd * fps if vd is not None else None
        frames_ok = bool(counted) and expected is not None and abs(counted[-1] - expected) <= c["frame_count_tolerance"]
        first = black_ratio(video, 0, 1.0, c["black_luma"])
        last = black_ratio(video, max(0.0, (vd or 1.0) - 1.0), 1.0, c["black_luma"])
        black_ok = first is not None and last is not None and max(first, last) <= c["black_max_ratio"]
        broken = errors.returncode != 0 or bool(errors.stderr.strip())
        ok = not broken and frames_ok and black_ok and longest <= c["freeze_max_seconds"]
        text = (f"decode errors {'yes' if broken else 'none'}, frames {counted[-1] if counted else '?'}"
                f"/{round(expected) if expected is not None else '?'}, black first/last second "
                f"{'?' if first is None else round(first, 2)}/{'?' if last is None else round(last, 2)}, "
                f"longest freeze {longest:.2f} s")
        add("RN6", ok, text, f"frames +-{c['frame_count_tolerance']}, black <= {c['black_max_ratio']}, "
                             f"freeze <= {c['freeze_max_seconds']:g} s")

        ok = (vs.get("codec_name") in c["video_codecs"] and vs.get("pix_fmt") == c["pix_fmt"]
              and "mp4" in str(fmt.get("format_name")))
        add("RN7", ok, f"{vs.get('codec_name')}, {vs.get('pix_fmt')}, {fmt.get('format_name')}",
            f"{'/'.join(c['video_codecs'])}, {c['pix_fmt']}, mp4")
    return sorted(out, key=lambda x: x["rule"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--preview", action="store_true", help="expect the preview sizes instead of the final ones")
    ap.add_argument("--seconds", type=float, help="expected length (usually the narration length)")
    ap.add_argument("--fps", type=float)
    ap.add_argument("--size", help="WxH: accept only this resolution")
    ap.add_argument("--config", help="JSON file that overrides the defaults")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    size = None
    if a.size:
        m = re.fullmatch(r"(\d+)[xX](\d+)", a.size)
        if not m:
            raise q.InputError("--size must look like 1920x1080")
        size = (int(m.group(1)), int(m.group(2)))
    results = check(a.video, q.load_config(a.config), a.preview, a.seconds, a.fps, size)
    failed = [r["rule"] for r in results if r["status"] == q.FAIL]
    if a.json:
        print(json.dumps(results, indent=1))
    else:
        print(f"RENDER ({'preview' if a.preview else 'final'}): {Path(a.video).name}")
        q.print_rules(results)
        print(f"RESULT: {len(results) - len(failed)}/{len(results)}; FAIL: {', '.join(failed) or 'none'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(q.main_guard(main))
