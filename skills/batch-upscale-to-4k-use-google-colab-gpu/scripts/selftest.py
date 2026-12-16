#!/usr/bin/env python3
"""Self-test for upscale_batch.py. Run: python selftest.py     prints SELFTEST OK n/n.

Needs Pillow, no GPU. The model is replaced by a plain 4x resize, so this tests
everything around the upscaling (planning, tiling, files, exit codes), not the model.
"""
import contextlib
import io
import os
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import upscale_batch as U  # noqa: E402

try:
    from PIL import Image
except ImportError:
    sys.exit("ERROR: the self-test needs Pillow: python -m pip install Pillow")

CASES = []


def case(name, ok):
    CASES.append((name, bool(ok)))


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            code = U.main([str(a) for a in argv])
        except SystemExit as stop:
            code = stop.code
    return code, out.getvalue()


def picture(size=(40, 24)):
    buffer = io.BytesIO()
    Image.new("RGB", size, (120, 80, 40)).save(buffer, format="PNG")
    return buffer.getvalue()


def make_zip(path, members):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)


def tiling_ok(width, height, tile, pad):
    seen = [0] * (width * height)
    for (x0, y0, x1, y1), (left, top, right, bottom) in U.tile_boxes(width, height, tile, pad):
        if (left, top) != (max(x0 - pad, 0), max(y0 - pad, 0)):
            return False
        if (right, bottom) != (min(x1 + pad, width), min(y1 + pad, height)):
            return False
        for y in range(y0, y1):
            for x in range(x0, x1):
                seen[y * width + x] += 1
    return all(n == 1 for n in seen)


def main():
    for text in ("3840", "0x10", "axb"):
        try:
            U.parse_size(text)
            case("size %r is refused" % text, False)
        except Exception:
            case("size %r is refused" % text, True)
    case("good size is read", U.parse_size("3840X2160") == (3840, 2160))
    case("tiles cover every pixel once", tiling_ok(100, 70, 32, 8))
    case("one tile when the image is small", len(U.tile_boxes(20, 10, 384, 24)) == 1)
    case("tiles without overlap", tiling_ok(64, 64, 32, 0))

    real = U.load_model, U.upscale
    U.load_model = lambda path: None
    U.upscale = lambda model, image, tile, pad: image.resize((image.width * 4, image.height * 4))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            inbox, out = os.path.join(tmp, "in"), os.path.join(tmp, "out")
            make_zip(os.path.join(inbox, "set.zip"), {
                "a.png": picture(), "sub/a.png": picture(), "b.png": picture(),
                "old_4K.png": picture(), "notes.txt": "x", ".hidden.png": picture()})
            plan = U.plan_zip(os.path.join(inbox, "set.zip"))
            case("_4K, hidden and non-image files are left out", len(plan) == 3)
            case("duplicate names get a suffix", sorted(stem for _, stem in plan) == ["a", "a_2", "b"])
            case("--max-images limits the plan", len(U.plan_zip(os.path.join(inbox, "set.zip"), 2)) == 2)
            base = ["--input-dir", inbox, "--output-dir", out, "--preview-width", "80"]
            code, text = run(*base, "--dry-run")
            case("dry run lists and writes nothing", code == 0 and "3 image(s)" in text and not os.path.exists(out))
            code, text = run(*base)
            large = os.path.join(out, "set", "4K", "a_4K.jpg")
            preview = os.path.join(out, "set", "preview", "a.jpg")
            case("run succeeds", code == 0 and "3 upscaled" in text)
            with Image.open(large) as image:
                case("large file is 4x", image.size == (160, 96))
            with Image.open(preview) as image:
                case("preview has the asked width", image.size == (80, 48))
            case("no half-written files remain",
                 not [n for _, _, names in os.walk(out) for n in names if n.endswith(".part")])
            code, text = run(*base)
            case("finished images are skipped", code == 0 and "0 upscaled, 3 skipped" in text)
            code, text = run(*base, "--overwrite", "--target-size", "96x54")
            with Image.open(large) as image:
                case("--overwrite with --target-size", code == 0 and image.size == (96, 54))

            make_zip(os.path.join(inbox, "set.zip"), {"good.png": picture(), "bad.png": b"not an image"})
            code, text = run(*base)
            case("a broken picture gives exit 1 and the rest is done",
                 code == 1 and "FAILED bad.png" in text and "1 upscaled" in text)

            empty = os.path.join(tmp, "empty")
            os.makedirs(empty)
            code, text = run("--input-dir", empty, "--output-dir", out)
            case("no zip gives exit 1", code == 1 and "No zip" in text)
            with open(os.path.join(empty, "x.zip"), "wb") as handle:
                handle.write(b"junk")
            code, text = run("--input-dir", empty, "--output-dir", out)
            case("damaged zip gives exit 2", code == 2 and "cannot read" in text)
            case("--tile 0 is refused", run(*base, "--tile", "0")[0] == 2)
            case("--quality 0 is refused", run(*base, "--quality", "0")[0] == 2)
            if not os.path.isdir("/content/drive/MyDrive"):
                try:
                    import google.colab  # noqa: F401
                except ImportError:
                    code, text = run("--input-dir", "/content/drive/MyDrive/x", "--output-dir", out, "--dry-run")
                    case("Drive paths outside Colab are explained", code == 2 and "inside Google Colab" in text)
    finally:
        U.load_model, U.upscale = real

    passed = sum(ok for _, ok in CASES)
    for name, ok in CASES:
        if not ok:
            print("FAIL: " + name)
    print("SELFTEST %s %d/%d" % ("OK" if passed == len(CASES) else "FAIL", passed, len(CASES)))
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    if sys.argv[1:]:
        print(__doc__)
        sys.exit(0 if sys.argv[1] in ("-h", "--help") else 2)
    sys.exit(main())
