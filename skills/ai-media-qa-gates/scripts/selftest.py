#!/usr/bin/env python3
"""Self test. Builds its own media in a temporary folder and breaks every rule once.

  python -B scripts/selftest.py      Exit 0 = all cases passed, 1 = at least one failed.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import qa_common as q  # noqa: E402
import check_clip  # noqa: E402
import check_downloads  # noqa: E402
import check_image  # noqa: E402
import check_render  # noqa: E402
import check_sync  # noqa: E402
import make_samples as m  # noqa: E402

CASES = []


def case(name, ok):
    CASES.append((name, bool(ok)))


def status(results, code):
    found = [r["status"] for r in results if r["rule"] == code]
    return q.FAIL if q.FAIL in found else (found[0] if found else None)


def cli(script, *args):
    return subprocess.run([sys.executable, "-B", str(HERE / script), *map(str, args)],
                          capture_output=True, text=True).returncode


def images(tmp, cfg):
    size = (640, 360)

    def run(name, image, **kw):
        path = tmp / f"{name}.png"
        image.save(path)
        kw.setdefault("background", "cream")
        return check_image.check(path, cfg, **kw)

    good = run("good", m.picture(size))
    case("image: good picture passes all four rules", q.overall(good) == q.PASS)
    case("G1 wrong background fails", status(run("g1", m.picture(size, background="#9FB7C9")), "G1") == q.FAIL)
    case("G2 off-palette block fails", status(run("g2", m.picture(size, extra="#8A2BE2")), "G2") == q.FAIL)
    case("G3 pure white fails", status(run("g3w", m.picture(size, extra="#FFFFFF")), "G3") == q.FAIL)
    case("G3 pure black fails", status(run("g3b", m.picture(size, extra="#000000")), "G3") == q.FAIL)
    case("G4 stray key colour fails", status(run("g4", m.picture(size, extra="#FF00FF")), "G4") == q.FAIL)

    from PIL import Image, ImageDraw
    plate = Image.new("RGB", size, "#FF00FF")
    ImageDraw.Draw(plate).ellipse([220, 60, 420, 300], fill=m.TEAL)
    case("G4 clean key plate passes", q.overall(run("plate", plate, key_plate=True, background=None)) == q.PASS)
    bad = plate.copy()
    ImageDraw.Draw(bad).rectangle([0, 300, 640, 360], fill=m.TEAL)
    case("G4 key plate with a covered border fails", status(run("plate_bad", bad, key_plate=True, background=None), "G4") == q.FAIL)

    framed = Image.new("RGB", size, m.INK)
    framed.paste(m.picture((600, 320)), (20, 20))
    case("G1 framed picture fails without --framed", status(run("framed", framed), "G1") == q.FAIL)
    case("G1 framed picture passes with --framed", status(run("framed2", framed, framed=True), "G1") == q.PASS)
    empty = q.load_config()
    case("G2 is SKIP without a palette", status(check_image.check(tmp / "good.png", empty, "#F2E9D8"), "G2") == q.SKIP)


def clips(tmp, cfg):
    size = (320, 180)

    def run(name, frame, subject=None):
        path = tmp / f"{name}.mp4"
        m.movie(path, frame, size=size, seconds=1.5)
        return check_clip.check(check_clip.video_frames(path, cfg), cfg, "cream", subject)

    good = run("cgood", lambda t: m.picture(size, shift=t), subject=m.TEAL)
    case("clip: good clip passes", q.overall(good) == q.PASS)
    case("V1 wrong background fails", status(run("v1", lambda t: m.picture(size, background="#9FB7C9", shift=t)), "V1") == q.FAIL)
    case("V2 black bars fail", status(run("v2", lambda t: m.picture(size, shift=t, bars=20)), "V2") == q.FAIL)

    def clipped(t):
        from PIL import ImageDraw
        im = m.picture(size, shift=t)
        ImageDraw.Draw(im).rectangle([0, 40, 40, 140], fill=m.TEAL)
        return im

    case("V3 subject on the edge is REVIEW", status(run("v3", clipped, subject=m.TEAL), "V3") == q.REVIEW)
    case("V4 still clip is REVIEW", status(run("v4", lambda t: m.picture(size)), "V4") == q.REVIEW)
    case("V5 off-palette clip fails", status(run("v5", lambda t: m.picture(size, shift=t, extra="#8A2BE2")), "V5") == q.FAIL)


def downloads(tmp, cfg):
    cfg = json.loads(json.dumps(cfg))
    cfg["downloads"].update(image_min_long_side=640, image_min_short_side=360, video_sizes=[[640, 360]],
                            video_forbidden_long_side=1280, image_min_bytes=2000, video_min_bytes_per_second=2000)
    pool = tmp / "pool"
    pool.mkdir()
    m.noise((640, 360), 3).save(pool / "img.png")
    m.noise((320, 180), 4).save(pool / "small.png")
    m.movie(pool / "vid.mp4", lambda t: m.picture((640, 360), shift=t), seconds=2.0)
    m.movie(pool / "big.mp4", lambda t: m.picture((1280, 720), shift=t), size=(1280, 720), seconds=2.0)
    items = [(1, "image", None), (2, "video", 2.0)]
    n = [0]

    def run(files, rows=items):
        n[0] += 1
        folder = tmp / f"dl{n[0]}"
        folder.mkdir()
        for name, source in files.items():
            data = (pool / source).read_bytes() if isinstance(source, str) else source
            (folder / name).write_bytes(data)
        results, _ = check_downloads.check(folder, rows, cfg)
        return {r["rule"] for r in results if r["status"] == q.FAIL}, " | ".join(r["text"] for r in results)

    good = {"001_a.png": "img.png", "S002.mp4": "vid.mp4"}
    case("downloads: good folder passes", not run(good)[0])
    case("D1 missing file fails", "missing" in run({"001_a.png": "img.png"})[1])
    case("D1 duplicate fails", "duplicate" in run({**good, "001_b.png": "img.png"})[1])
    case("D1 extra id fails", "extra file" in run({**good, "009.png": "img.png"})[1])
    case("D1 unknown name fails", "unknown file" in run({**good, "cover.png": "img.png"})[1])
    case("D1 unfinished download fails", "unfinished" in run({**good, "x.crdownload": b"x"})[1])
    case("D2 wrong extension fails", "D2" in run({"001_a.mp4": "vid.mp4", "S002.mp4": "vid.mp4"})[0])
    case("D3 small image fails", "D3" in run({"001_a.png": "small.png", "S002.mp4": "vid.mp4"})[0])
    case("D3 too large video fails", "forbidden" in run({"001_a.png": "img.png", "S002.mp4": "big.mp4"})[1])
    case("D4 wrong duration fails", "D4" in run(good, [(1, "image", None), (2, "video", 6.0)])[0])
    case("D5 empty file fails", "D5" in run({"001_a.png": b"", "S002.mp4": "vid.mp4"})[0])
    case("D5 broken file fails", "unreadable" in run({"001_a.png": "img.png", "S002.mp4": b"not a video" * 50})[1])
    cfg["downloads"]["image_min_bytes"] = 10 ** 9
    case("D5 size floor fails", "D5" in run(good)[0])
    case("file names: ids are read", [check_downloads.file_id(x) for x in
                                      ("012_ab_4K.jpg", "HOOK_S001.mp4", "FLOW_F07.mp4", "HOOK_f3a9.mp4")] == [12, 1, 7, None])


def sync(tmp, cfg):
    words, t = [], 0.0
    for sentence in ("One small boat left.", "Nobody saw it go."):
        for w in sentence.split():
            words.append({"word": w, "start": t, "end": t + 0.4})
            t += 0.5
    path = tmp / "words.json"
    path.write_text(json.dumps({"words": words}), encoding="utf-8")
    units = check_sync.read_transcript(path)

    def scene(i, seconds, text, transition=0.0):
        return {"id": i, "duration": seconds, "text": text, "transition": transition}

    good = [scene(1, 2.0, "One small boat left."), scene(2, 2.1, "Nobody saw it go.")]
    audio = 4.0

    def run(scenes, seconds=audio):
        return check_sync.check(scenes, units, seconds, cfg)

    case("sync: good plan passes", q.overall(run(good)[0]) == q.PASS)
    case("SY1 picture shorter than audio fails", status(run(good, 6.0)[0], "SY1") == q.FAIL)
    case("SY1 counts transition overlap",
         status(run([scene(1, 2.0, "One small boat left.", 1.0), good[1]])[0], "SY1") == q.FAIL)
    late = [scene(1, 3.5, "One small boat left."), scene(2, 0.6, "Nobody saw it go.")]
    case("SY2 late scene fails", status(run(late)[0], "SY2") == q.FAIL)
    case("SY2 missing text fails", "not found" in " ".join(run([good[0], scene(2, 2.1, "A whale.")])[1]))
    case("SY2 wrong order fails", "earlier scene" in " ".join(run([good[1], good[0]])[1]))
    case("SY3 long tail fails", status(run([good[0], scene(2, 12.0, "Nobody saw it go.")], 14.0)[0], "SY3") == q.FAIL)
    srt = tmp / "t.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,900\nOne small boat left.\n\n"
                   "2\n00:00:02,000 --> 00:00:03,900\nNobody saw it go.\n", encoding="utf-8")
    case("sync: SRT transcript works", q.overall(check_sync.check(good, check_sync.read_transcript(srt), 4.0, cfg)[0]) == q.PASS)


def render(tmp, cfg):
    cfg = json.loads(json.dumps(cfg))
    cfg["render"].update(sizes=[[320, 180]])
    size = (320, 180)

    def run(name, frame=None, seconds=3.0, gain=2.0, **kw):
        path = tmp / f"{name}.mp4"
        m.movie(path, frame or (lambda t: m.picture(size, shift=t)), size=size, seconds=seconds, gain_db=gain)
        return check_render.check(path, cfg, **kw)

    good = run("rgood")
    case("render: good render passes all seven", q.overall(good) == q.PASS and len(good) == 7)
    path = tmp / "rgood.mp4"
    case("RN1 wrong resolution fails", status(check_render.check(path, cfg, size=(1920, 1080)), "RN1") == q.FAIL)
    case("RN2 wrong frame rate fails", status(check_render.check(path, cfg, fps=25), "RN2") == q.FAIL)
    case("RN3 wrong length fails", status(check_render.check(path, cfg, seconds=30), "RN3") == q.FAIL)

    mono = tmp / "mono.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-c:v", "copy", "-ac", "1", "-c:a", "aac", str(mono)], check=True)
    case("RN4 mono audio fails", status(check_render.check(mono, cfg), "RN4") == q.FAIL)
    case("RN5 quiet audio fails", status(run("quiet", gain=-10.0), "RN5") == q.FAIL)
    from PIL import Image
    black = lambda t: Image.new("RGB", size, "#000000") if t < 0.4 else m.picture(size, shift=t)  # noqa: E731
    case("RN6 black opening fails", status(run("black", black), "RN6") == q.FAIL)
    case("RN6 long freeze fails", status(run("freeze", lambda t: m.picture(size), seconds=8.0), "RN6") == q.FAIL)
    other = tmp / "other.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-c:v", "mpeg4", "-c:a", "copy", str(other)], check=True)
    case("RN7 other codec fails", status(check_render.check(other, cfg), "RN7") == q.FAIL)
    empty = tmp / "empty.mp4"
    empty.write_bytes(b"")
    case("render: empty file fails every rule", all(r["status"] == q.FAIL for r in check_render.check(empty, cfg)))


def config_and_cli(tmp):
    bad = tmp / "bad.json"
    bad.write_text('{"image": {"off_palete_max_ratio": 0.5}}', encoding="utf-8")
    good = tmp / "cfg.json"
    good.write_text('{"image": {"off_palette_max_ratio": 0.9}, "palette": ["#F2E9D8"]}', encoding="utf-8")
    pic = tmp / "good.png"
    case("config: a threshold can be changed",
         q.load_config(good)["image"]["off_palette_max_ratio"] == 0.9)
    case("config: a misspelled key exits 2", cli("check_image.py", pic, "--background", "#F2E9D8", "--config", bad) == 2)
    case("cli: pass exits 0", cli("check_image.py", pic, "--background", "#F2E9D8") == 0)
    case("cli: fail exits 1", cli("check_image.py", pic, "--background", "#1B1B22") == 1)
    case("cli: missing file exits 2", cli("check_render.py", tmp / "nope.mp4") == 2)


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    q.utf8_output()
    try:
        q.need_imaging()
        q.need_tool("ffmpeg")
        q.need_tool("ffprobe")
    except q.InputError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    cfg = q.load_config(HERE.parent / "examples" / "qa.json")
    with tempfile.TemporaryDirectory(prefix="qa_selftest_") as name:
        tmp = Path(name)
        images(tmp, cfg)
        clips(tmp, cfg)
        downloads(tmp, cfg)
        sync(tmp, cfg)
        render(tmp, cfg)
        config_and_cli(tmp)
    for label, ok in CASES:
        if not ok:
            print(f"FAILED: {label}")
    passed = sum(ok for _, ok in CASES)
    print(f"SELFTEST {'OK' if passed == len(CASES) else 'FAILED'} {passed}/{len(CASES)}")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
