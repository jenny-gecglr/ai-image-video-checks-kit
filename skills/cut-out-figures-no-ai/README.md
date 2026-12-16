# cut-out-figures-no-ai

**Ask your image generator for a flat magenta background, and get a clean transparent figure without any AI model.**

![License: MIT](https://img.shields.io/badge/License-MIT-green.svg) ![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill-582377.svg) ![Python](https://img.shields.io/badge/Python-3-1F3026.svg)

## See it in ten seconds

Real output on the four synthetic figures that `scripts/make_samples.py` draws.

```
$ python scripts/cutout.py samples cut
OK      01_teal.jpg: 327x677 -> 01_teal.png
OK      02_violet.png: 327x677 -> 02_violet.png
REFUSED 03_feet_cut_off.png: plate: only 96.9% of the border is #FF00FF; edge: figure reaches the bottom edge of the source
REFUSED 04_wrong_background.png: plate: only 0.0% of the border is #FF00FF; edge: figure reaches the left, top, right, bottom edge of the source
CUTOUT: 2/4 written

$ python scripts/check_cutout.py cut
PASS  01_teal.png 327x677 fill 41.6%
PASS  02_violet.png 327x677 fill 41.5%
CHECK: 2/2 pass
```

## Why this exists

Animated videos made from generated images need figures as separate layers. Cutting a figure out of a finished scene leaves bits of background and cut-off legs. Background-removal models struggle when the figure and the background share a colour. What worked in the project this comes from was simpler: generate the figure alone, on flat `#FF00FF`, a colour the character does not use, and remove that colour with arithmetic.

## How it works

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#1F3026","primaryTextColor":"#C7B3A3","primaryBorderColor":"#8F8E66","lineColor":"#8F8E66","edgeLabelBackground":"#1F3026","tertiaryTextColor":"#C7B3A3"}}}%%
flowchart TD
    ask["Generate the figure alone<br/>on flat magenta"] --> plate{"Border ring is key colour<br/>and figure stays off the edge?"}
    plate -->|no| redo["Refused:<br/>generate it again"]
    plate -->|yes| key["cutout.py<br/>colour distance, unmix, despill,<br/>pull in 1 px, crop, pad"]
    key --> check["check_cutout.py<br/>C1 to C4"]
    check --> eye{"Look at it on a<br/>dark and a light ground"}
    eye --> layer["Layer for animation"]
    classDef cBase fill:#1F3026,stroke:#8F8E66,color:#C7B3A3,stroke-width:1.5px
    classDef cGate fill:#582377,stroke:#A3787B,color:#E6D9CC,stroke-width:1.5px
    classDef cTool fill:#C7B3A3,stroke:#8F8E66,color:#1D0C15,stroke-width:1.5px
    classDef cOut fill:#77732C,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
    class ask,redo cBase
    class plate,key,check cTool
    class eye cGate
    class layer cOut
```

How one pixel is treated:

| Colour distance to the key | Result |
|---|---|
| 70 or less | Transparent |
| Between 70 and 140 | Partly transparent; the key colour is subtracted from the mix |
| 140 or more | Opaque |

Distance is measured in plain RGB.

## Quick start

```bash
git clone https://github.com/jenny-gecglr/ai-image-video-checks-kit
cd ai-image-video-checks-kit/skills/cut-out-figures-no-ai
pip install numpy pillow
python scripts/make_samples.py samples
python scripts/cutout.py samples cut
python scripts/check_cutout.py cut
```

A line for your image prompt:

```
Full body, the whole figure inside the frame with space around it, on a completely flat
solid magenta #FF00FF background. No shadow, no floor, no gradient. No magenta, pink or
purple anywhere on the figure.
```

Generators do not always obey. That is what the refusals and the checker are for.

## Options

`cutout.py INPUT OUTPUT_DIR`

| Option | Default | Meaning |
|---|---|---|
| `--key` | `#FF00FF` | Background colour; `#00FF00` works too |
| `--pad` | 24 | Transparent pixels around the figure |
| `--t0`, `--t1` | 70, 140 | Where transparency starts and ends |
| `--despill` | `edge` | Remove key tint near the edge, `all` over the figure, or `none` |
| `--edge-width` | 4 | Width of the despill band |
| `--shrink` | 1 | Pull the matte in, in pixels |
| `--min-plate` | 0.98 | Required key share of the outer 5 percent ring |
| `--force` | off | Write refused plate and edge cases anyway |
| `--model` | none | Fallback through `rembg` for other backgrounds, e.g. `birefnet-general` |

`check_cutout.py PATH`

| Rule | Passes when | Option |
|---|---|---|
| C1 margin | A strip on all four sides is fully transparent | `--margin` (6) |
| C2 fill | Mean opacity is 3 to 95 percent | |
| C3 transparency | The file has transparent pixels | |
| C4 key left over | Key colour on 0.5 percent of the figure or less | `--key` |

Exit codes: `0` all good, `1` something refused or failed, `2` input error.

A note on C1: `cutout.py` adds padding, so its own output always has a margin. C1 is useful for PNG files that come from somewhere else. A figure cut off by the source frame is caught by the `edge` refusal, before cropping.

## Use it as a Claude Code skill

```bash
# skip the clone if you already have it
git clone https://github.com/jenny-gecglr/ai-image-video-checks-kit
mkdir -p ~/.claude/skills
cp -r ai-image-video-checks-kit/skills/cut-out-figures-no-ai ~/.claude/skills/
```

Then ask Claude to cut your figures out. `SKILL.md` has the steps and the two points where it waits for your yes.

## What makes it different

- It refuses bad input instead of producing a bad cut: a background that is not flat key colour, or a figure touching the frame.
- The despill is limited to a band at the edge by default, so pink or violet inside a figure keeps its colour.
- A separate checker looks at the finished PNG files.
- No model download, no GPU, no service. Two small scripts on numpy and Pillow.

## How it compares

| Tool | It is stronger at | This repository adds |
|---|---|---|
| `rembg`, BiRefNet and other matting models | Any background, hair, soft and semi-transparent edges | Predictable results when you control the background, with no model |
| Chroma key in a video editor | Video, manual fine tuning, holdout masks | Batch of stills, refusal rules, a checker |
| ImageMagick `-fuzz -transparent` | Already installed in many places; one line | Soft edges, unmixing, despill, checks |
| Generators with a transparent output option | No keying at all, when the option exists and works | A route for generators without it |

## Requirements

| Tool | Needed for | How to get it |
|---|---|---|
| Python 3 | Everything | python.org |
| numpy, Pillow | Everything | `pip install numpy pillow` |
| rembg (optional) | Only `--model` | `pip install rembg` |

Tested on Windows 11 with Python 3.14.10, Pillow 13.0.0 and numpy 2.5.5.

## Test it yourself

```bash
python -B scripts/selftest.py
```

It ends with `SELFTEST OK 20/20`.

## FAQ

**Why magenta and not green?**
The characters in the source project used teal, mustard, tomato red and cream, but no magenta. Pick a colour your figure does not contain.

**My figure is pink.**
Use `--key "#00FF00"` and ask for a green background.

**Can it take a figure out of a scene?**
No. Generate the figure on its own.

## Limitations

- Any pixel close to the key colour is removed, wherever it is: distance 140 or less becomes partly or fully transparent. Hot pink is inside that range for a magenta key.
- Fine hair, glass, smoke and soft shadows are poor cases for this method.
- The matte is shrunk by one pixel, which can thin very fine lines; use `--shrink 0`.
- JPEG inputs with strong compression can leave a rough edge.
- `--despill edge` leaves reflected magenta light inside the figure; `--despill all` removes it and also shifts pink and violet.
- The selftest and the examples use drawn figures.

## License

MIT. See [LICENSE](LICENSE).
