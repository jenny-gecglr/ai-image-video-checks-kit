# ai-media-qa-gates

**Measure generated images, clips and renders with code, so your eyes only go to the files that need them.**

*Python CLI and Claude Code skill*

![License: MIT](https://img.shields.io/badge/License-MIT-green.svg) ![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill-582377.svg) ![Python](https://img.shields.io/badge/Python-3-1F3026.svg)

## See it in ten seconds

Real output on the synthetic samples that `scripts/make_samples.py` draws (folder paths shortened).

```
$ python scripts/check_image.py samples/images --background cream --config examples/qa.json
PASS   01_good.png
FAIL   02_wrong_background.png
         G1 background tone: 29.09  (limit <= 25.0)
         G2 off-palette pixel share: 0.844  (limit <= 0.15 (distance > 25.0))
FAIL   03_off_palette.png
         G2 off-palette pixel share: 0.4201  (limit <= 0.15 (distance > 25.0))
FAIL   04_pure_white.png
         G3 pure white / pure black share: white 0.4145, black 0.0000  (limit white <= 0.01, black <= 0.01)

IMAGE: 1/4 without FAIL; 3 FAIL, 0 to review by eye
```

```
$ python scripts/check_downloads.py samples/downloads --manifest samples/manifest.csv
FAIL D1 unfinished download: 003_scene.mp4.crdownload
FAIL D3 id 2 image: 1280x720 (need at least 3840x2160, either way up)
FAIL D1 id 3 video: missing
FAIL D4 id 4 video: 2.00 s, manifest 6 s (+-1.0)
FAIL D5 id 4 video: 11151 bytes/s (floor 200000)
DOWNLOADS: 3/4 manifest rows have their file, 6.38 MB; 5 FAIL
```

## Why this exists

A video made from generated media has hundreds of files. A grey background instead of charcoal, a black bar, a 720p file among 1080p files, a sentence that lands on the wrong scene: each is easy to miss when you have looked at a hundred similar pictures. These things can be measured. The gates here came out of one video project, where they were written so that a person only had to look at what a number could not decide.

## How it works

Five gates, one per point where a mistake gets expensive.

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#1F3026","primaryTextColor":"#C7B3A3","primaryBorderColor":"#8F8E66","lineColor":"#8F8E66","edgeLabelBackground":"#1F3026","tertiaryTextColor":"#C7B3A3"}}}%%
flowchart LR
    gen["Generate images<br/>and clips"] --> img["check_image<br/>G1 to G4"]
    gen --> clip["check_clip<br/>V1 to V5"]
    img --> down["check_downloads<br/>D1 to D5"]
    clip --> down
    down --> sync["check_sync<br/>SY1 to SY3"]
    sync --> edit["Edit and render"]
    edit --> render["check_render<br/>RN1 to RN7"]
    render --> eye{"Watch it,<br/>then upload"}
    classDef cBase fill:#1F3026,stroke:#8F8E66,color:#C7B3A3,stroke-width:1.5px
    classDef cGate fill:#582377,stroke:#A3787B,color:#E6D9CC,stroke-width:1.5px
    classDef cTool fill:#C7B3A3,stroke:#8F8E66,color:#1D0C15,stroke-width:1.5px
    classDef cOut fill:#77732C,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
    class gen,edit cBase
    class img,clip,down,sync,render cTool
    class eye cGate
```

What happens to a result:

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#1F3026","primaryTextColor":"#C7B3A3","primaryBorderColor":"#8F8E66","lineColor":"#8F8E66","edgeLabelBackground":"#1F3026","tertiaryTextColor":"#C7B3A3"}}}%%
flowchart TD
    m["Measure the file"] --> r{"Status"}
    r -->|PASS| next["Next step"]
    r -->|REVIEW| look{"A person looks"}
    r -->|FAIL| redo["Make it again<br/>or change the limit on purpose"]
    look --> next
    look --> redo
    classDef cBase fill:#1F3026,stroke:#8F8E66,color:#C7B3A3,stroke-width:1.5px
    classDef cGate fill:#582377,stroke:#A3787B,color:#E6D9CC,stroke-width:1.5px
    classDef cTool fill:#C7B3A3,stroke:#8F8E66,color:#1D0C15,stroke-width:1.5px
    classDef cOut fill:#77732C,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
    class m cTool
    class r,redo cBase
    class look cGate
    class next cOut
```

| Gate | What it measures |
|---|---|
| `check_image.py` | G1 background tone at the border, G2 off-palette share, G3 pure white and pure black, G4 key colour |
| `check_clip.py` | V1 background tone, V2 black bars, V3 subject touching the edge, V4 almost no motion, V5 off-palette share |
| `check_downloads.py` | D1 one file per id, D2 type, D3 resolution, D4 duration, D5 empty, broken or too small |
| `check_sync.py` | SY1 picture length against audio, SY2 each sentence inside its scene, SY3 tail after the last word |
| `check_render.py` | RN1 resolution, RN2 frame rate, RN3 length, RN4 audio format, RN6 decode, black and freeze, RN7 codec |

Colour distance is measured in CIELAB (the simple 1976 formula), on a copy shrunk to 384 pixels on the long side.

## Quick start

```bash
git clone https://github.com/jenny-gecglr/ai-image-video-checks-kit
cd ai-image-video-checks-kit/skills/ai-media-qa-gates
pip install numpy pillow
python scripts/make_samples.py samples
python scripts/check_image.py samples/images --background cream --config examples/qa.json
python scripts/check_clip.py samples/clips --background cream --config examples/qa.json --subject-color "#1F7A7A"
python scripts/check_downloads.py samples/downloads --manifest samples/manifest.csv
python scripts/check_sync.py samples/scenes.json --transcript samples/words.json --audio-seconds 8.2
python scripts/check_render.py samples/render.mp4
```

The samples contain faults on purpose, so the first four gates report findings.

## Options

| Gate | Option | Meaning |
|---|---|---|
| all | `--config file.json` | Override any default; an unknown key is an error |
| all | `--json` | Machine-readable output |
| image, clip | `--background NAME` or `#RRGGBB` | The background you asked the generator for |
| image | `--framed` | The picture has a deliberate frame; measure the background inside it |
| image | `--key-plate` | A figure on a flat key colour, to be cut out later |
| clip | `--subject-color #RRGGBB` | Flag frames where this colour touches the edge |
| clip | `--frames DIR` | Measure exported frames of one clip instead of a video |
| downloads | `--manifest file.csv` | `id,type,seconds` (type is `image` or `video`) |
| downloads | `--all` | Also print the passing lines |
| sync | `--audio FILE` or `--audio-seconds N` | Narration length |
| sync | `--start`, `--end` | Check one section of a long edit |
| render | `--preview` | Expect preview sizes (854x480 or 854x476) |
| render | `--seconds`, `--fps`, `--size` | Expected length, frame rate, single allowed resolution |

Exit codes: `0` no FAIL, `1` at least one FAIL, `2` input error.

### The default limits and where they come from

All of them are in `scripts/qa_common.py` and can be changed in a config file. They were set in **one project** with one flat, hand-drawn visual style. Treat them as a starting point.

| Limit | Default | Source in that project |
|---|---|---|
| Background distance (still) | 25 | 102 images taken as approved: median 5.7, 95th percentile 13.4, max 31.8 (nearest background colour) |
| Off-palette share (still) | 0.15 | Same set: 95th percentile 0.078, max 0.094 |
| Motion, first vs last frame | 8.0 | 24 example clips: minimum 16.7, median 43.7; set to about half the smallest value measured (16.7) |
| Off-palette share (clip) | 0.20 | Same clips: 95th percentile 0.171, max 0.268 |
| Video size floor | 200,000 bytes/s | 77 clips at 720p: the smallest was 402,256 bytes/s, floor is about half |
| Image size floor | 500,000 bytes | Only two real 4K samples; set low to catch empty files |
| Sentence against scene | 0.75 s | 124 scene starts in one old edit plan: median 0.03 s, 90th percentile 0.75 s |
| Longest freeze | 6 s | The longest intended hold in real clips was 2.43 s |
| Tail after last word | 5 s | A choice, not a measurement |

The video resolution default is exactly 1920x1080, with anything 3840 wide or tall refused, because that project did not upscale video. Change `video_sizes` and `video_forbidden_long_side` if yours does.

## Use it as a Claude Code skill

```bash
# skip the clone if you already have it
git clone https://github.com/jenny-gecglr/ai-image-video-checks-kit
mkdir -p ~/.claude/skills
cp -r ai-image-video-checks-kit/skills/ai-media-qa-gates ~/.claude/skills/
```

Then ask Claude to check your generated media. `SKILL.md` tells it which gate to run and when to stop and ask you.

## What makes it different

- It checks the whole path from a single picture to the finished render, including whether the narration lands on the right scene.
- It compares with what you asked for (this background, this palette, this manifest), not with a general idea of quality.
- A dark fade frame is not counted as a black bar, and a frame you drew on purpose is handled with `--framed`.
- REVIEW is a separate status: where a number cannot decide, the tool says so.
- The selftest makes its own media and breaks every rule.

## How it compares

| Tool | It is stronger at | This repository adds |
|---|---|---|
| `ffprobe` and `ffmpeg` filters by hand | Full control; these gates are built on them | Pass or fail against stated limits, in one command |
| Perceptual quality metrics such as VMAF or SSIM | Measuring quality against a reference file | Nothing for that; generated media has no reference |
| Vision models that look at the picture | Wrong anatomy, wrong text, wrong object | Cheap, repeatable numbers for colour, size, length and audio |
| Broadcast QC products | Formal delivery standards | A small, readable script you can change |

## Requirements

| Tool | Needed for | How to get it |
|---|---|---|
| Python 3 | Everything | python.org |
| numpy, Pillow | image and clip gates, samples, selftest | `pip install numpy pillow` |
| ffmpeg and ffprobe | clip, downloads, render, sample videos | `winget install Gyan.FFmpeg`, `brew install ffmpeg`, or your package manager |

Tested on Windows 11 with Python 3.14.10, Pillow 13.0.0, numpy 2.5.5 and ffmpeg 9.1.

## Test it yourself

```bash
python -B scripts/selftest.py
```

It ends with `SELFTEST OK 54/54`.

## FAQ

**Does a PASS mean the picture is good?**
No. It means the measured things are within limits. Wrong hands, wrong lettering and a wrong idea all pass.

**My style uses white.**
Raise `image.pure_white_max_ratio` in a config file.

**I have no fixed palette.**
Leave `palette` out; G2 and V5 report SKIP.

**Where does the word list for `check_sync` come from?**
From your text-to-speech service or a speech-to-text tool. An `.srt` file also works.

## Limitations

- No OCR and no object detection. Text, logos and anatomy need a person or a vision model.
- The limits come from one project and one style. Photographic material will likely need different ones.
- The original scripts these gates are based on were run on real generated footage.
- V4 compares only the first and last frame, so a perfect loop is marked REVIEW.
- V1 is affected by black bars, so a bar usually fails V1 and V2 together.
- With SRT input, the time of a sentence inside a cue is estimated.
- `check_sync` does not know your editor: you give it scene durations and transition overlaps.
- The D5 image floor will reject a very flat, well compressed picture; lower `image_min_bytes` if that happens.

## License

MIT. See [LICENSE](LICENSE).
