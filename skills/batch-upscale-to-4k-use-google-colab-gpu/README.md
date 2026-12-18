# Colab Batch Upscaler

**Drop a zip of images into Drive and get every one back 4x larger, without downloading anything through the browser.**

*Python CLI and Claude Code skill*

The script reads zips from a Drive folder, upscales each image 4x with Real-ESRGAN on a Colab GPU and writes the large file and a small preview straight back to Drive. A dry run on any computer shows the plan first. Here it is on a sample zip holding two scenes, one same-named retry, one earlier `_4K` result and a text file:

```text
$ python scripts/upscale_batch.py --input-dir in --output-dir out --dry-run
scenes.zip: 3 image(s)
  retry/scene_01.png -> scene_01_4K.jpg
  scene_01.png -> scene_01_2_4K.jpg
  scene_02.png -> scene_02_4K.jpg
Dry run: 3 image(s), nothing written.
```

The old `_4K` file and the text file are left out, and the two `scene_01` files do not overwrite each other.

**Needs:** Python 3.8+ for the dry run. The upscaling itself runs only in Google Colab: a Google account, a GPU runtime (free access is not guaranteed, it may use paid compute units) and `pip install spandrel`.

![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg) ![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill-blueviolet) ![Python: torch and spandrel on Colab](https://img.shields.io/badge/python-torch%20and%20spandrel%20on%20Colab-informational)

## Try it, no GPU needed

Clone it, put a zip of images in a folder named `in` next to the `scripts` folder, and run the dry run:

```bash
git clone https://github.com/jenny-gecglr/ai-image-video-checks-kit
cd ai-image-video-checks-kit/skills/batch-upscale-to-4k-use-google-colab-gpu
python scripts/upscale_batch.py --input-dir in --output-dir out --dry-run
```

It prints the plan, as above, and writes nothing.

### Run it on a Colab GPU

This step needs your Google account and a GPU runtime. In Colab, run these two cells:

```
!git clone https://github.com/jenny-gecglr/ai-image-video-checks-kit
!pip -q install spandrel
```

```
%run ai-image-video-checks-kit/skills/batch-upscale-to-4k-use-google-colab-gpu/scripts/upscale_batch.py --input-dir /content/drive/MyDrive/upscale/in --output-dir /content/drive/MyDrive/upscale/out --max-images 3
```

Approve the Drive permission window yourself. Remove `--max-images 3` when the trial looks right. For thumbnails that must be exactly 3840x2160 (16:9 input), add `--target-size 3840x2160 --quality 95`.

### Measured numbers

From runs in November 2026 with an earlier, hard-coded version of this script on a Colab L4 GPU:

| Measure | Value |
|---|---|
| Input and output size | 1376x768 to 5504x3072 |
| Time per image | 4.2 to 4.3 s (first image about 6 s) |
| 37 images | 157 to 159 s |
| Large JPEG, quality 92 | about 2.1 MB per image |

Other GPUs, input sizes and settings will give other numbers.

## Use it as a Claude Code skill

```bash
# skip the clone if you already have it
git clone https://github.com/jenny-gecglr/ai-image-video-checks-kit
mkdir -p ~/.claude/skills
cp -r ai-image-video-checks-kit/skills/batch-upscale-to-4k-use-google-colab-gpu ~/.claude/skills/
```

Then ask to upscale a batch of images. [SKILL.md](SKILL.md) makes the assistant ask before it uses a Drive folder, leave permission windows and payments to you, and run a three-image trial first.

## Why this exists

Image generators often hand out files around 1K wide (for example 1376x768), while a video timeline or a print layout may want much more. Upscaling one image at a time is tedious, and downloading a result set from code was unreliable in the runs behind this project: `files.download` stalled at the second file. This script reads zips from Drive, writes every result straight back to Drive, and makes a small preview of each so you can review without pulling the large files.

## How it works

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#1F3026","primaryTextColor":"#C7B3A3","primaryBorderColor":"#8F8E66","lineColor":"#8F8E66","edgeLabelBackground":"#1F3026","tertiaryTextColor":"#C7B3A3"}}}%%
flowchart LR
    A["Zip of images in Drive"]:::cBase --> G{"You approve<br/>Drive access"}:::cGate
    G --> S["upscale_batch.py<br/>on a Colab GPU"]:::cTool
    S --> L["out/name/4K"]:::cOut
    S --> P["out/name/preview"]:::cOut
    P --> R{"You review<br/>a small trial"}:::cGate
    R --> F["Run the whole set"]:::cBase
    classDef cBase fill:#1F3026,stroke:#8F8E66,color:#C7B3A3,stroke-width:1.5px
    classDef cGate fill:#582377,stroke:#A3787B,color:#E6D9CC,stroke-width:1.5px
    classDef cTool fill:#C7B3A3,stroke:#8F8E66,color:#1D0C15,stroke-width:1.5px
    classDef cOut fill:#77732C,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
```

For each image:

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#1F3026","primaryTextColor":"#C7B3A3","primaryBorderColor":"#8F8E66","lineColor":"#8F8E66","edgeLabelBackground":"#1F3026","tertiaryTextColor":"#C7B3A3"}}}%%
flowchart TD
    I["Next image in the zip"]:::cBase --> E{{"Result and preview<br/>already there?"}}:::cBase
    E -->|yes| K["Skip"]:::cOut
    E -->|no| T["Upscale in overlapping tiles"]:::cTool
    T --> W["Write to a .part file,<br/>then rename"]:::cBase --> D["Finished file"]:::cOut
    classDef cBase fill:#1F3026,stroke:#8F8E66,color:#C7B3A3,stroke-width:1.5px
    classDef cTool fill:#C7B3A3,stroke:#8F8E66,color:#1D0C15,stroke-width:1.5px
    classDef cOut fill:#77732C,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
```

1. Put a zip into your input folder in Drive.
2. Run the script in a GPU runtime and approve the Drive permission window yourself.
3. Review the previews, then use the large files.

## Options

| Option | Default | Use |
|---|---|---|
| `--input-dir`, `--output-dir` | required | Where zips come from and results go |
| `--zip-pattern` | `*.zip` | Process only some zips |
| `--max-images` | `0` (all) | Trial run |
| `--target-size` | off | Resize the 4x result to an exact size |
| `--quality` | `92` | JPEG quality of the large file |
| `--tile`, `--pad` | `384`, `24` | Lower `--tile` if the GPU runs out of memory |
| `--preview-width` | `1920` | Width of the small copy |
| `--model-path` | temporary folder | Reuse a weights file |
| `--overwrite` | off | Redo existing results |
| `--dry-run` | off | List the work, write nothing |

Exit codes: 0 ok, 1 nothing to do or at least one image failed, 2 bad input.

## What makes it different

- Each result is written as soon as it is ready, through a temporary name. If the session drops, finished files remain, and the next run skips them.
- Files ending in `_4K` are ignored, so earlier results are not upscaled again. In one earlier run, leftover outputs in the input folder inflated the image count and the time rose to 73 s per image.
- Duplicate file names inside a zip get a numeric suffix instead of overwriting each other.
- A broken picture is reported and the batch goes on; the exit code says something failed.
- `--dry-run` shows the plan on any computer with Python, without a GPU.

## How it compares

| | This script | A local GPU tool | A hosted upscaling service |
|---|---|---|---|
| Needs your own GPU | No | Yes | No |
| Batch from a zip | Yes | Depends on the tool | Depends on the service |
| Cost | Colab quota or compute units | Your hardware and power | Usually per image or subscription |
| Where images go | Your Drive and a Colab runtime | Stay on your machine | The provider's servers |
| Setup and ease | A notebook and a command | Install drivers and software | Easiest: an account and an upload button |
| Choice of models | One | Often many | Varies |

## Requirements

| Tool | Needed for | How to get it |
|---|---|---|
| Google account | Colab and Drive | [colab.research.google.com](https://colab.research.google.com) |
| Colab GPU runtime | Upscaling | Runtime > Change runtime type; availability depends on your plan and Google's limits |
| `spandrel` | Loading the model | `pip install spandrel` |
| `torch`, `numpy`, `Pillow` | Upscaling | Usually preinstalled in Colab |
| Real-ESRGAN x4plus weights | Upscaling | Downloaded on first run from the [upstream release](https://github.com/xinntao/Real-ESRGAN); check its license |
| Python 3.8+ | Dry run and self-test on your computer | [python.org](https://www.python.org/downloads/); the self-test also needs `Pillow` |

## Test it yourself

```bash
python -m pip install Pillow
python scripts/selftest.py
```

It builds its own zips and ends with `SELFTEST OK 23/23`. The model is replaced by a plain resize, so this checks planning, tile boundaries, files and exit codes, not image quality. Inside Colab the check that Drive paths fail outside Colab is skipped, so the total is 22.

## FAQ

**Is the output really 4K?**
It is 4 times the input width and height. A 1376x768 input becomes 5504x3072, which is larger than 3840x2160. A smaller input gives a smaller result.

**Can I run it for free?**
Possibly. Google does not guarantee free GPU access, and its limits change. The measurements above were made on an L4, which used paid compute units.

**Who approves the Drive access?**
You do. The permission window that `drive.mount` opens is yours to read and approve. It can appear again in a new runtime, and the first mount may fail until you have approved it.

**Can I paste the file into a cell instead?**
Yes. Fill in `CELL_ARGS` near the top with the same arguments.

**Does it add real detail?**
No. A super-resolution model invents plausible detail. Check text, faces and fine line work.

## Limitations

- Colab is a Google service with its own terms of service and usage limits. Read them and stay within them. GPU type, session length and quota can change without notice.
- Runs in half precision on an NVIDIA GPU only.
- Transparency is dropped; output is always JPEG.
- `--target-size` stretches the image if its aspect ratio differs.
- Images only, no video.

## License

MIT. See [LICENSE](LICENSE).
