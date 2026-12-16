#!/usr/bin/env python3
"""Batch 4x upscaling of zipped images on a Google Colab GPU (Real-ESRGAN x4plus).

Run in a Colab cell:

    %run upscale_batch.py --input-dir /content/drive/MyDrive/upscale/in \
                          --output-dir /content/drive/MyDrive/upscale/out

Or paste the whole file into one cell and fill in CELL_ARGS below.

For every <name>.zip in --input-dir the script writes:

    <output-dir>/<name>/4K/<image>_4K.jpg
    <output-dir>/<name>/preview/<image>.jpg

--dry-run lists what would be processed. It needs only the standard library.

Exit codes: 0 ok, 1 nothing to do or at least one image failed, 2 bad input.
"""

import argparse
import os
import shutil
import sys
import tempfile
import time
import urllib.request
import zipfile

# Only used when the file is pasted into a notebook cell, for example:
# CELL_ARGS = ["--input-dir", "/content/drive/MyDrive/in", "--output-dir", "/content/drive/MyDrive/out"]
CELL_ARGS = []

MODEL_URL = (
    "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/"
    "RealESRGAN_x4plus.pth"
)
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")
SCALE = 4


def parse_size(text):
    try:
        width, height = (int(part) for part in text.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError("expected WIDTHxHEIGHT, for example 3840x2160")
    if width <= 0 or height <= 0:
        raise argparse.ArgumentTypeError("width and height must be positive")
    return width, height


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input-dir", required=True, help="folder that holds the .zip files")
    parser.add_argument("--output-dir", required=True, help="folder that receives the results")
    parser.add_argument("--zip-pattern", default="*.zip", help="which zips to read (default: *.zip)")
    parser.add_argument("--model-path", default=None,
                        help="local weights file; downloaded from the upstream release if missing")
    parser.add_argument("--max-images", type=int, default=0,
                        help="limit per zip for a trial run (0 = all)")
    parser.add_argument("--tile", type=int, default=384, help="tile size in input pixels")
    parser.add_argument("--pad", type=int, default=24, help="tile overlap in input pixels")
    parser.add_argument("--quality", type=int, default=92, help="JPEG quality of the large file")
    parser.add_argument("--preview-width", type=int, default=1920)
    parser.add_argument("--target-size", type=parse_size, default=None,
                        help="resize the 4x result to WIDTHxHEIGHT (aspect ratio is not preserved "
                             "unless the values match it)")
    parser.add_argument("--overwrite", action="store_true", help="redo images that already exist")
    parser.add_argument("--dry-run", action="store_true", help="list the work and write nothing")
    return parser


def plan_zip(zip_path, max_images=0):
    """Return [(zip member, output stem)] for the images in one zip.

    Files whose name ends in _4K are skipped so earlier results are never upscaled again.
    Duplicate stems get a numeric suffix so no output overwrites another.
    """
    with zipfile.ZipFile(zip_path) as archive:
        members = sorted(info.filename for info in archive.infolist() if not info.is_dir())
    plan, used = [], set()
    for member in members:
        stem, extension = os.path.splitext(os.path.basename(member))
        if extension.lower() not in IMAGE_EXTENSIONS or stem.startswith("."):
            continue
        if stem.lower().endswith("_4k"):
            continue
        unique, number = stem, 2
        while unique.lower() in used:
            unique = "{}_{}".format(stem, number)
            number += 1
        used.add(unique.lower())
        plan.append((member, unique))
    return plan[:max_images] if max_images > 0 else plan


def find_zips(input_dir, pattern):
    import glob
    return sorted(glob.glob(os.path.join(glob.escape(input_dir), pattern)))


def load_model(model_path):
    import torch
    from spandrel import ImageModelDescriptor, ModelLoader

    if not torch.cuda.is_available():
        raise SystemExit("No GPU found. In Colab: Runtime > Change runtime type > GPU.")
    if not os.path.exists(model_path):
        partial = model_path + ".part"
        urllib.request.urlretrieve(MODEL_URL, partial)
        os.replace(partial, model_path)
    model = ModelLoader().load_from_file(model_path)
    if not isinstance(model, ImageModelDescriptor):
        raise SystemExit("The weights file is not a single-image model.")
    model.cuda().eval().half()
    print("GPU:", torch.cuda.get_device_name(0))
    return model


def tile_boxes(width, height, tile, pad):
    """Return [(tile box, padded crop box)] as (left, top, right, bottom).

    The tile boxes cover the image exactly once; each crop adds up to `pad` pixels of context.
    """
    boxes = []
    for y0 in range(0, height, tile):
        for x0 in range(0, width, tile):
            x1, y1 = min(x0 + tile, width), min(y0 + tile, height)
            crop = (max(x0 - pad, 0), max(y0 - pad, 0), min(x1 + pad, width), min(y1 + pad, height))
            boxes.append(((x0, y0, x1, y1), crop))
    return boxes


def upscale(model, image, tile, pad):
    """4x upscale in overlapping tiles so large inputs fit in GPU memory."""
    import numpy as np
    import torch
    from PIL import Image

    x = torch.from_numpy(np.array(image.convert("RGB"))).permute(2, 0, 1).float().div(255).unsqueeze(0)
    _, _, height, width = x.shape
    out = torch.zeros(1, 3, height * SCALE, width * SCALE)
    for (x0, y0, x1, y1), (left, top, right, bottom) in tile_boxes(width, height, tile, pad):
        with torch.no_grad():
            part = model(x[:, :, top:bottom, left:right].cuda().half()).float().cpu()
        out[:, :, y0 * SCALE:y1 * SCALE, x0 * SCALE:x1 * SCALE] = part[
            :, :,
            (y0 - top) * SCALE:(y1 - top) * SCALE,
            (x0 - left) * SCALE:(x1 - left) * SCALE,
        ]
    array = (out.clamp(0, 1).squeeze(0).permute(1, 2, 0).numpy() * 255).round().astype(np.uint8)
    return Image.fromarray(array)


def save_jpeg(image, path, quality):
    """Write through a temporary name so a dropped session leaves no half-written result."""
    partial = path + ".part"
    image.save(partial, format="JPEG", quality=quality)
    os.replace(partial, path)


def process_zip(model, zip_path, plan, args):
    from PIL import Image

    project = os.path.splitext(os.path.basename(zip_path))[0]
    large_dir = os.path.join(args.output_dir, project, "4K")
    preview_dir = os.path.join(args.output_dir, project, "preview")
    os.makedirs(large_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)
    done = skipped = failed = 0
    work_dir = tempfile.mkdtemp(prefix="upscale_")
    try:
        with zipfile.ZipFile(zip_path) as archive:
            for index, (member, stem) in enumerate(plan, 1):
                large = os.path.join(large_dir, stem + "_4K.jpg")
                preview = os.path.join(preview_dir, stem + ".jpg")
                if not args.overwrite and os.path.exists(large) and os.path.exists(preview):
                    skipped += 1
                    continue
                started = time.time()
                try:
                    source = archive.extract(member, work_dir)
                    with Image.open(source) as image:
                        before = image.size
                        result = upscale(model, image, args.tile, args.pad)
                    if args.target_size:
                        result = result.resize(args.target_size, Image.LANCZOS)
                    save_jpeg(result, large, args.quality)
                    height = round(args.preview_width * result.height / result.width)
                    save_jpeg(result.resize((args.preview_width, height), Image.LANCZOS), preview, 88)
                    os.remove(source)
                    done += 1
                    print("{}/{} {} {} -> {} {:.1f} s".format(
                        index, len(plan), stem, before, result.size, time.time() - started))
                except Exception as error:  # one bad picture must not stop the batch
                    failed += 1
                    print("FAILED {}: {}".format(member, error))
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
    return done, skipped, failed


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.tile <= 0 or args.pad < 0:
        parser.error("--tile must be positive and --pad must not be negative")
    if not 1 <= args.quality <= 100 or args.preview_width <= 0:
        parser.error("--quality must be 1 to 100 and --preview-width positive")

    uses_drive = any(p.startswith("/content/drive") for p in (args.input_dir, args.output_dir))
    if uses_drive and not os.path.isdir("/content/drive/MyDrive"):
        try:
            from google.colab import drive  # you approve the Google permission window yourself
        except ImportError:
            print("ERROR: /content/drive paths only work inside Google Colab.", file=sys.stderr)
            return 2
        drive.mount("/content/drive")

    zips = find_zips(args.input_dir, args.zip_pattern)
    if not zips:
        print("No zip matching {!r} in {}".format(args.zip_pattern, args.input_dir))
        return 1
    plans = []
    for path in zips:
        try:
            plans.append((path, plan_zip(path, args.max_images)))
        except (zipfile.BadZipFile, OSError) as error:
            print("ERROR: cannot read {}: {}".format(path, error), file=sys.stderr)
            return 2
    for path, plan in plans:
        print("{}: {} image(s)".format(os.path.basename(path), len(plan)))
    total = sum(len(plan) for _, plan in plans)
    if args.dry_run:
        for path, plan in plans:
            for member, stem in plan:
                print("  {} -> {}_4K.jpg".format(member, stem))
        print("Dry run: {} image(s), nothing written.".format(total))
        return 0
    if not total:
        print("Nothing to do.")
        return 1

    model = load_model(args.model_path or os.path.join(tempfile.gettempdir(), "RealESRGAN_x4plus.pth"))
    started = time.time()
    done = skipped = failed = 0
    for path, plan in plans:
        new, old, bad = process_zip(model, path, plan, args)
        done += new
        skipped += old
        failed += bad
    elapsed = time.time() - started
    print("Finished: {} upscaled, {} skipped (already present), {} failed, {:.0f} s{}".format(
        done, skipped, failed, elapsed, ", {:.1f} s per image".format(elapsed / done) if done else ""))
    print("Output:", args.output_dir)
    return 1 if failed else 0


if __name__ == "__main__":
    in_notebook_cell = "ipykernel" in os.path.basename(sys.argv[0]) or "colab_kernel" in sys.argv[0]
    status = main(CELL_ARGS if in_notebook_cell else None)
    if status:
        sys.exit(status)
