#!/usr/bin/env python3
"""Self test. Draws its own figures in a temporary folder and breaks every rule once.

  python -B scripts/selftest.py      Exit 0 = all cases passed, 1 = at least one failed.
"""
import argparse
import contextlib
import io
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_cutout  # noqa: E402
import cutout  # noqa: E402
import make_samples as m  # noqa: E402

CASES = []


def case(name, ok):
    CASES.append((name, bool(ok)))


def quiet(func, argv):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return func([str(x) for x in argv])


def run(tmp):
    from PIL import Image, ImageDraw
    src, out = tmp / "src", tmp / "out"
    m.build(src)
    code = quiet(cutout.main, [src, out])
    written = sorted(p.name for p in out.glob("*.png"))
    case("good figures are written, bad ones refused", code == 1 and written == ["01_teal.png", "02_violet.png"])
    case("cut-outs pass C1 to C4", quiet(check_cutout.main, [out]) == 0)

    teal = Image.open(out / "01_teal.png")
    case("corner is transparent", teal.getpixel((0, 0))[3] == 0)
    case("body is opaque", teal.getpixel((teal.width // 2 + 10, teal.height // 2 - 60))[3] == 255)

    def centre(image):
        return image.getpixel((image.width // 2 + 10, image.height // 2 - 60))[:3]

    violet = cutout.parse_hex(m.VIOLET)
    case("despill edge keeps a violet body", centre(Image.open(out / "02_violet.png")) == violet)
    quiet(cutout.main, [src / "02_violet.png", tmp / "all", "--despill", "all"])
    case("despill all changes a violet body", centre(Image.open(tmp / "all" / "02_violet.png")) != violet)

    raw = Image.open(src / "02_violet.png")

    def magenta_tint(image):
        pixels = [image.getpixel((x, y)) for x in range(image.width) for y in range(0, image.height, 4)]
        return sum(1 for r, g, b, a in pixels if a > 40 and r > 150 and b > 150 and g < 80)

    case("no magenta fringe after keying", magenta_tint(cutout.key_cut(raw)) == 0)

    feet = src / "03_feet_cut_off.png"
    case("edge: cut-off feet are refused", quiet(cutout.main, [feet, tmp / "e"]) == 1 and not list((tmp / "e").glob("*.png")))
    case("edge: --force writes it", quiet(cutout.main, [feet, tmp / "f", "--force"]) == 0)
    case("plate: beige background is refused", quiet(cutout.main, [src / "04_wrong_background.png", tmp / "p"]) == 1)
    Image.new("RGB", (100, 100), m.MAGENTA).save(tmp / "blank.png")
    case("empty: plain magenta is refused", quiet(cutout.main, [tmp / "blank.png", tmp / "b"]) == 1)
    green = m.figure(background="#00FF00", body=m.VIOLET)
    green.save(tmp / "green.png")
    case("another key colour works", quiet(cutout.main, [tmp / "green.png", tmp / "g", "--key", "#00FF00"]) == 0
         and quiet(check_cutout.main, [tmp / "g", "--key", "#00FF00"]) == 0)

    def rules(image):
        path = tmp / "case.png"
        image.save(path)
        return {k for k, v in check_cutout.check(path)["rules"].items() if not v["pass"]}

    def canvas():
        return Image.new("RGBA", (200, 200), (0, 0, 0, 0))

    def block(box, colour=(31, 122, 122, 255)):
        im = canvas()
        ImageDraw.Draw(im).rectangle(box, fill=colour)
        return im

    case("check: clean block passes", rules(block([50, 50, 149, 149])) == set())
    case("C1 figure at the edge fails", "C1" in rules(block([0, 50, 100, 150])))
    case("C2 almost empty fails", "C2" in rules(block([100, 100, 103, 103])))
    case("C3 opaque image fails", "C3" in rules(Image.new("RGB", (200, 200), m.TEAL)))
    case("C4 left-over key colour fails", rules(block([50, 50, 149, 149], (255, 0, 255, 255))) == {"C4"})

    case("cli: missing input exits 2", quiet(cutout.main, [tmp / "nope", tmp / "x"]) == 2)
    case("cli: bad colour exits 2", quiet(cutout.main, [feet, tmp / "x", "--key", "pink"]) == 2)
    case("cli: no PNG to check exits 2", quiet(check_cutout.main, [tmp / "nope"]) == 2)


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    try:
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        print("ERROR: numpy and Pillow are required: pip install numpy pillow", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="cutout_selftest_") as name:
        run(Path(name))
    for label, ok in CASES:
        if not ok:
            print(f"FAILED: {label}")
    passed = sum(ok for _, ok in CASES)
    print(f"SELFTEST {'OK' if passed == len(CASES) else 'FAILED'} {passed}/{len(CASES)}")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
