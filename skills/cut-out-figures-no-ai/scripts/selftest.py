#!/usr/bin/env python3
"""Run the cutter on drawn plates in a temporary folder. Ends with SELFTEST OK n/n."""
import contextlib
import io
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from PIL import Image, ImageDraw

import cutout
import make_samples as samples

results = []


def check(name, condition):
    results.append(bool(condition))
    print("%s  %s" % ("pass" if condition else "FAIL", name))


def run(*args):
    text = io.StringIO()
    with contextlib.redirect_stdout(text):
        code = cutout.main([str(a) for a in args])
    return code, text.getvalue()


def pixel(rgba, colour):
    """Number of fully opaque pixels of exactly this colour."""
    return int(((rgba[..., :3] == colour).all(axis=-1) & (rgba[..., 3] == 255)).sum())


def main():
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)

        def made(name, image):
            image.save(folder / name)
            return folder / name

        good = made("good.png", samples.plate())
        code, text = run(good, "--check-only")
        check("good plate passes the check", code == 0 and "PLATE OK" in text)
        check("--check-only writes nothing", len(list(folder.iterdir())) == 1)

        out = folder / "out" / "figure.png"
        code, text = run(good, "-o", out)
        check("good plate is cut (the two real gaps are reported)", code == 1 and "2 see-through" in text)
        check("no fringe warning", "fringe" not in text)
        with Image.open(out) as image:
            mode, meta = image.mode, dict(image.info)
            rgba = np.array(image)
        check("output is a transparent PNG", mode == "RGBA" and rgba[0, 0, 3] == 0)
        check("output carries no metadata", not meta)
        check("purple inside the figure survives", pixel(rgba, samples.PURPLE) > 1000)
        check("pink inside the figure survives", pixel(rgba, samples.PINK) > 300)
        visible = rgba[..., 3] > 8
        rows, cols = np.nonzero(visible)
        check("crop keeps a 24 px margin",
              rows.min() == 24 and cols.min() == 24
              and rgba.shape[0] - 1 - rows.max() == 24 and rgba.shape[1] - 1 - cols.max() == 24)
        check("edge has soft pixels", ((rgba[..., 3] > 0) & (rgba[..., 3] < 255)).any())
        rgb = rgba[..., :3].astype(np.float32)
        check("no magenta left among solid pixels",
              not (cutout.score(rgb)[rgba[..., 3] > 200] > 0.6).any())
        check("preview is written", (folder / "out" / "figure_preview.png").exists())

        clear = cutout.grow(rgba[..., 3] < 255, 1)
        torso = rgba[..., :3].astype(int)
        edge = (rgba[..., 3] == 255) & clear
        purple = np.abs(torso - samples.PURPLE).max(axis=-1) <= 12
        check("purple keeps its colour at the edge", (edge & purple).sum() > 100)

        before = out.read_bytes()
        code, text = run(good, "-o", out)
        check("existing files are not overwritten", code == 3 and out.read_bytes() == before)

        def refused(name, image, word):
            code, text = run(made(name, image), "-o", folder / ("cut_" + name))
            check("refused: " + name[:-4].replace("_", " "),
                  code == 2 and word in text and not (folder / ("cut_" + name)).exists())

        refused("shadow.png", samples.plate(shadow=True), "off colour")
        refused("touching_edge.png", samples.plate(drop=52), "bottom edge")
        refused("white_background.png", Image.new("RGB", samples.SIZE, "white"), "border is not")
        dull = np.array(samples.plate())
        dull[(dull == samples.MAGENTA).all(axis=-1)] = (200, 40, 200)
        refused("dull_magenta.png", Image.fromarray(dull), "off colour")
        drift = np.array(samples.plate())
        drift[(drift == samples.MAGENTA).all(axis=-1)] = (215, 40, 215)
        run(made("drifted.png", Image.fromarray(drift)), "-o", folder / "cut_drifted.png")
        check("a slightly drifted background is still removed",
              (folder / "cut_drifted.png").exists()
              and np.array(Image.open(folder / "cut_drifted.png"))[0, 0, 3] == 0)
        two = samples.plate(shift=-90, shrink=0.6)
        right = samples.plate(shift=90, shrink=0.6).crop((180, 0, 360, 480))
        two.paste(right, (180, 0))
        refused("two_figures.png", two, "2 large")
        refused("empty.png", Image.new("RGB", samples.SIZE, samples.MAGENTA), "No figure")

        code, text = run(made("small.png", samples.plate(shrink=0.35)), "-o", folder / "s.png")
        check("small figure is warned about", code == 1 and "small" in text)

        dotted = samples.plate()
        ImageDraw.Draw(dotted).rectangle([20, 20, 27, 27], fill=(20, 20, 20))
        code, text = run(made("speck.png", dotted), "--check-only")
        check("small separate bit is noted", code == 0 and "1 small separate" in text)

        drawn = folder / "drawn"
        with contextlib.redirect_stdout(io.StringIO()):
            samples.main(["--out", str(drawn)])
        check("example pictures are drawn", len(list(drawn.glob("*.png"))) == 3)
        code, text = run(drawn / "plate_bad.png", "--check-only")
        check("bad example is refused for both faults",
              code == 2 and "bottom edge" in text and "off colour" in text)

    print("SELFTEST %s %d/%d" % ("OK" if all(results) else "FAILED", sum(results), len(results)))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
