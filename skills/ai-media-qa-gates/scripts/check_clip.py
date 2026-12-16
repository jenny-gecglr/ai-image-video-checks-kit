#!/usr/bin/env python3
"""Gate for short generated video clips, measured on evenly spaced frames (first and last included).

  V1  median over frames of the border colour distance to the background
  V2  flat, near-black bars along an edge (a fully dark fade frame is not a bar)
  V3  --subject-color: that colour touching the frame edge is marked REVIEW
  V4  first against last frame: an almost still clip is marked REVIEW
  V5  mean share of pixels far from every palette colour

REVIEW means "look at it yourself"; it does not change the exit code.
Exit codes: 0 no FAIL, 1 at least one FAIL, 2 input error.
"""
import argparse
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as q  # noqa: E402

VIDEO = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def video_frames(path, cfg):
    q.need_tool("ffmpeg")
    info = q.probe(path)
    if info is None:
        raise q.InputError(f"cannot read video: {path}")
    try:
        seconds = float(info["format"]["duration"])
    except (KeyError, ValueError):
        raise q.InputError(f"no duration in video: {path}")
    n = int(cfg["clip"]["frames"])
    frames = []
    with tempfile.TemporaryDirectory(prefix="clip_") as tmp:
        for i in range(n):
            t = max(0.0, min(seconds - 0.05, seconds * i / max(1, n - 1)))
            out = Path(tmp) / f"f{i:02d}.png"
            q.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1", str(out)])
            if out.is_file():
                frames.append(q.load_rgb(out, cfg["clip"]["analysis_size"]))
    if len(frames) < 2:
        raise q.InputError(f"could not extract frames: {path}")
    return frames


def bar_sizes(img, cfg):
    """Fraction of the frame covered by a flat, near-black strip on each side."""
    import numpy as np
    c = cfg["clip"]
    brightest = img.max(-1).astype(float)
    grey = img.astype(float).mean(-1)
    h, w = brightest.shape
    sides = (("top", h, lambda i: (brightest[i], grey[i])),
             ("bottom", h, lambda i: (brightest[h - 1 - i], grey[h - 1 - i])),
             ("left", w, lambda i: (brightest[:, i], grey[:, i])),
             ("right", w, lambda i: (brightest[:, w - 1 - i], grey[:, w - 1 - i])))
    sizes = {}
    for name, n, line in sides:
        k = 0
        while k < n // 2:
            mx, g = line(k)
            if np.percentile(mx, 95) > c["bar_darkness"] or g.std() > c["bar_flatness"]:
                break
            k += 1
        sizes[name] = k / n
    return sizes


def check(frames, cfg, background, subject=None):
    import numpy as np
    c = cfg["clip"]
    out = []
    target = q.resolve_background(cfg, background)

    dist = []
    for img in frames:
        ring = q.border_mask(img.shape[0], img.shape[1], 0.05)
        dist.append(q.distance(np.median(img[ring], 0), q.parse_hex(target)))
    med = float(np.median(dist))
    out.append(q.rule("V1", q.PASS if med <= c["background_max_distance"] else q.FAIL, "background tone (median of frames)",
                      round(med, 2), f"<= {c['background_max_distance']}",
                      f"expected {target}; per frame {[round(x, 1) for x in dist]}"))

    worst, dark, worst_frame = 0.0, [], 1
    for i, img in enumerate(frames):
        s = bar_sizes(img, cfg)
        if min(s["top"], s["left"]) >= 0.49:
            dark.append(i + 1)
            continue
        if max(s.values()) > worst:
            worst, worst_frame = max(s.values()), i + 1
    out.append(q.rule("V2", q.PASS if worst < c["bar_max_ratio"] else q.FAIL, "black bar", round(worst, 4),
                      f"< {c['bar_max_ratio']}", f"frame {worst_frame}; fully dark frames ignored: {dark or 'none'}"))

    if subject:
        colour = q.parse_hex(subject)
        at_edge, where = 0.0, 1
        for i, img in enumerate(frames):
            near = q.palette_distance_map(img, [colour]) <= c["subject_distance"]
            if near.mean() < c["subject_min_ratio"]:
                continue
            share = float(near[q.border_mask(img.shape[0], img.shape[1], 0.02)].mean())
            if share > at_edge:
                at_edge, where = share, i + 1
        out.append(q.rule("V3", q.REVIEW if at_edge >= c["subject_edge_max_ratio"] else q.PASS, "subject colour at the edge",
                          round(at_edge, 4), f"< {c['subject_edge_max_ratio']}",
                          f"frame {where}: check that the subject is fully in frame"))
    else:
        out.append(q.rule("V3", q.SKIP, "subject colour at the edge", "no --subject-color", ""))

    g0, g1 = frames[0].astype(float).mean(-1), frames[-1].astype(float).mean(-1)
    if g0.shape == g1.shape:
        motion = float(np.abs(g0 - g1).mean())
        out.append(q.rule("V4", q.PASS if motion >= c["motion_min"] else q.REVIEW, "motion (first vs last frame)",
                          round(motion, 2), f">= {c['motion_min']}", "almost still: check that the clip really moves"))
    else:
        out.append(q.rule("V4", q.SKIP, "motion (first vs last frame)", "frame sizes differ", ""))

    if cfg["palette"]:
        colours = [q.parse_hex(x) for x in cfg["palette"]]
        shares = [float((q.palette_distance_map(img, colours) > c["palette_distance"]).mean()) for img in frames]
        mean = float(np.mean(shares))
        out.append(q.rule("V5", q.PASS if mean <= c["off_palette_max_ratio"] else q.FAIL, "off-palette share (mean)",
                          round(mean, 4), f"<= {c['off_palette_max_ratio']} (distance > {c['palette_distance']})",
                          f"per frame {[round(x, 3) for x in shares]}"))
    else:
        out.append(q.rule("V5", q.SKIP, "off-palette share (mean)", "no palette in config", ""))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", help="video files or folders of videos")
    ap.add_argument("--frames", help="a folder of already exported frames of ONE clip, instead of videos")
    ap.add_argument("--background", required=True, help="a name from the config, or #RRGGBB")
    ap.add_argument("--subject-color", help="#RRGGBB of a subject that must not be clipped by the edge")
    ap.add_argument("--config", help="JSON file that overrides the defaults")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if bool(a.paths) == bool(a.frames):
        raise q.InputError("give either video paths or --frames DIR")
    q.need_imaging()
    cfg = q.load_config(a.config)
    items = []
    if a.frames:
        folder = Path(a.frames)
        if not folder.is_dir():
            raise q.InputError(f"no such folder: {folder}")
        found = sorted(x for x in folder.iterdir() if x.suffix.lower() in IMAGE)
        if len(found) < 2:
            raise q.InputError("--frames needs at least two images")
        frames = [q.load_rgb(x, cfg["clip"]["analysis_size"]) for x in found]
        items.append((folder.name, check(frames, cfg, a.background, a.subject_color)))
    else:
        for p in map(Path, a.paths):
            if p.is_dir():
                files = sorted(x for x in p.iterdir() if x.suffix.lower() in VIDEO)
                if not files:
                    raise q.InputError(f"no videos in folder: {p}")
            elif p.is_file():
                files = [p]
            else:
                raise q.InputError(f"no such file or folder: {p}")
            items += [(f.name, check(video_frames(f, cfg), cfg, a.background, a.subject_color)) for f in files]
    return q.report_files("CLIP", items, a.json)


if __name__ == "__main__":
    sys.exit(q.main_guard(main))
