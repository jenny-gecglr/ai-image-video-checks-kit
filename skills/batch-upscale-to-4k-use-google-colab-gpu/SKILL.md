---
name: batch-upscale-to-4k-use-google-colab-gpu
description: Batch upscale zipped images 4x with Real-ESRGAN on a Google Colab GPU, reading from and writing to Drive; use when the user asks to upscale a batch of images to 4K.
---

# batch-upscale-to-4k-use-google-colab-gpu

Turns a zip of images into 4x larger JPEG files plus small previews. The work runs on a Colab GPU; the large files stay in Drive.

## Setup check (first run)

| Tool | Check command | If missing |
|---|---|---|
| Python on this computer | `python --version` | Ask the user to install it |
| Pillow, for the self-test | `python -c "import PIL"` | `python -m pip install Pillow` |
| The script works | `python ~/.claude/skills/batch-upscale-to-4k-use-google-colab-gpu/scripts/selftest.py` ends with `SELFTEST OK` | Stop and report the failing case |
| Google account with Colab | Open colab.research.google.com and create a notebook | The user signs in; never type a password for them |
| Colab terms of service | Shown by Google on first use | The user reads and accepts them; do not accept on their behalf |
| GPU runtime | Runtime > Change runtime type > pick a GPU | Free GPUs may be unavailable; wait, or the user decides whether to buy compute units |
| `spandrel` in the runtime | In a cell: `!pip -q install spandrel` | Restart the runtime and retry |
| Input folder in Drive | A folder that holds one or more `.zip` files of images | Ask the user which folder; do not guess |
| Output folder in Drive | A private folder with enough free space | Ask the user; check its sharing setting with them |
| Plan without a GPU | `python ~/.claude/skills/batch-upscale-to-4k-use-google-colab-gpu/scripts/upscale_batch.py --input-dir <in> --output-dir <out> --dry-run` | Fix the path or zip pattern |

## Rules

1. **The user approves the Drive permission window.** `drive.mount` opens a Google consent dialog. Stop and ask the user to approve it. Do not click it, and never type a password or verification code.
2. **The user decides about money.** Do not buy compute units or change a plan.
3. **Ask before using a Drive folder** that the user has not named.
4. **Images only.** Do not use this for video.
5. **Say what is sensitive.** The images are uploaded to Google. If they show private people or confidential material, confirm first.
6. **Do not redraw faces of real people without telling the user.** A generative upscaler can change fine detail.

## Steps

1. Zip the source images and put the zip into the input folder.
2. Open a Colab notebook, pick a GPU runtime, install `spandrel`.
3. Upload `~/.claude/skills/batch-upscale-to-4k-use-google-colab-gpu/scripts/upscale_batch.py` to the runtime and run:

   ```
   %run upscale_batch.py --input-dir /content/drive/MyDrive/upscale/in --output-dir /content/drive/MyDrive/upscale/out --max-images 3
   ```

4. **Gate:** the user approves the Drive window. If the first mount fails, run the cell again after approval.
5. **Gate:** look at the 3 trial results with the user; after their yes, run again without `--max-images`. Finished images are skipped.
6. Count the files in `<out>/<zip name>/4K` and `preview` and compare with the number of inputs.
7. Remind the user to disconnect the runtime (Runtime > Disconnect and delete runtime) so it stops using quota.

## Options

| Option | Default | Use |
|---|---|---|
| `--zip-pattern` | `*.zip` | Process only some zips |
| `--max-images` | `0` (all) | Trial run |
| `--target-size 3840x2160` | off | Resize the 4x result to an exact size, for example a thumbnail |
| `--quality` | `92` | JPEG quality of the large file |
| `--tile`, `--pad` | `384`, `24` | Lower `--tile` if the GPU runs out of memory |
| `--preview-width` | `1920` | Width of the small copy |
| `--overwrite` | off | Redo existing results |
| `--model-path` | temporary folder | Reuse a weights file |

## Do not

Do not report success without counting the outputs. Do not run a session unattended longer than needed. Do not use Colab in ways its terms do not allow.
