#!/usr/bin/env python3
"""Create a small set of sample media, some good and some deliberately broken.

  python scripts/make_samples.py samples

Everything is drawn with Pillow and encoded with ffmpeg at run time, so you can try
every gate without your own files. Colours match examples/qa.json.
"""
import argparse
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as q  # noqa: E402

INK, CREAM, TEAL, ORANGE, MUSTARD = "#1B1B22", "#F2E9D8", "#1F7A7A", "#E36B3A", "#D4A52C"


def picture(size, background=CREAM, shift=0.0, bars=0, extra=None):
    """A simple 'generated scene': background, a figure and a shape. shift moves them (0..1)."""
    from PIL import Image, ImageDraw
    w, h = size
    im = Image.new("RGB", size, background)
    d = ImageDraw.Draw(im)
    x = int(w * (0.20 + 0.35 * shift))
    d.ellipse([x, h * 0.25, x + h * 0.4, h * 0.65], fill=TEAL)
    d.rectangle([w * 0.55, h * 0.55, w * 0.80, h * 0.80], fill=ORANGE)
    d.rectangle([w * 0.30, h * 0.72, w * 0.50, h * 0.82], fill=MUSTARD)
    if extra:
        d.rectangle([w * 0.10, h * 0.10, w * 0.90, h * 0.62], fill=extra)
    if bars:
        d.rectangle([0, 0, w, bars], fill="#000000")
        d.rectangle([0, h - bars, w, h], fill="#000000")
    return im


def audio_args(seconds, gain_db):
    return ["-f", "lavfi", "-i", f"sine=frequency=330:sample_rate=48000:duration={seconds}",
            "-af", f"volume={gain_db}dB,pan=stereo|c0=c0|c1=c0", "-c:a", "aac", "-b:a", "192k"]


def movie(path, frame, size=(640, 360), seconds=3.0, fps=30, gain_db=None, crf=23):
    """Encode frames from frame(progress) with libx264; add a tone when gain_db is given."""
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}",
           "-r", str(fps), "-i", "-"]
    if gain_db is not None:
        cmd += audio_args(seconds, gain_db)
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p", str(path)]
    n = int(round(seconds * fps))
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        proc.stdin.write(frame(i / max(1, n - 1)).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise q.InputError(f"ffmpeg failed while writing {path}")


def noise(size, seed):
    """Noise does not compress, so sample files clear the size floors like real media does."""
    from PIL import Image
    rnd = random.Random(seed)
    return Image.frombytes("RGB", size, rnd.randbytes(size[0] * size[1] * 3))


def build(out):
    out = Path(out)
    size = (1280, 720)
    images = out / "images"
    images.mkdir(parents=True, exist_ok=True)
    picture(size).save(images / "01_good.png")
    picture(size, background="#9FB7C9").save(images / "02_wrong_background.png")
    picture(size, extra="#8A2BE2").save(images / "03_off_palette.png")
    picture(size, extra="#FFFFFF").save(images / "04_pure_white.png")

    clips = out / "clips"
    clips.mkdir(exist_ok=True)
    movie(clips / "01_good.mp4", lambda t: picture((640, 360), shift=t))
    movie(clips / "02_black_bars.mp4", lambda t: picture((640, 360), shift=t, bars=40))
    movie(clips / "03_almost_still.mp4", lambda t: picture((640, 360)))

    downloads = out / "downloads"
    if downloads.exists():
        shutil.rmtree(downloads)
    downloads.mkdir()
    noise((3840, 2160), 1).save(downloads / "001_scene.jpg", quality=80)
    noise((1280, 720), 2).save(downloads / "002_scene.jpg", quality=90)
    (downloads / "003_scene.mp4.crdownload").write_bytes(b"partial")
    movie(downloads / "004_scene.mp4", lambda t: picture((1920, 1080), shift=t), size=(1920, 1080), seconds=2.0)
    (out / "manifest.csv").write_text("id,type,seconds\n1,image,\n2,image,\n3,video,4\n4,video,6\n", encoding="utf-8")

    words, t = [], 0.0
    for sentence in ("The river starts high in the hills.", "By autumn it is almost dry.", "Then the rain returns."):
        for w in sentence.split():
            words.append({"word": w, "start": round(t, 2), "end": round(t + 0.35, 2)})
            t += 0.4
        t += 0.6
    (out / "words.json").write_text(json.dumps({"words": words}, indent=1), encoding="utf-8")
    scenes = [{"id": 1, "duration": 3.4, "text": "The river starts high in the hills."},
              {"id": 2, "duration": 2.0, "text": "By autumn it is almost dry."},
              {"id": 3, "duration": 2.8, "text": "Then the rain returns."}]
    (out / "scenes.json").write_text(json.dumps({"scenes": scenes}, indent=1), encoding="utf-8")

    movie(out / "render.mp4", lambda t: picture((1920, 1080), shift=t), size=(1920, 1080), seconds=5.0, gain_db=5.0)
    movie(out / "render_quiet.mp4", lambda t: picture((1920, 1080), shift=t), size=(1920, 1080), seconds=5.0, gain_db=-10.0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", help="where to write the samples")
    a = ap.parse_args()
    q.need_imaging()
    q.need_tool("ffmpeg")
    build(a.folder)
    print(f"samples written to {a.folder}")
    return 0


if __name__ == "__main__":
    sys.exit(q.main_guard(main))
