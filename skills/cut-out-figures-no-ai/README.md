# cut-out-figures-no-ai

**The magenta method: draw your figure on flat magenta, remove that colour, and get a clean transparent PNG. A bad picture is refused before it is cut.**

*Python CLI and Claude Code skill*

You ask your image generator for the figure on pure `#FF00FF`, and one command checks that picture, cuts the magenta away and writes a transparent PNG plus a preview on cream and on dark. No AI model runs here, only a colour rule you can read.

| The plate | The preview of the cutout, on cream and on dark |
|---|---|
| <img src="examples/plate_good.png" width="240" alt="A drawn person on flat magenta"> | <img src="examples/cutout_preview.png" width="360" alt="The same person cut out, on a cream and on a dark background"> |

```
PLATE OK
cutout:  out/figure.png (230 x 447)
preview: out/figure_preview.png
WARN: 2 see-through hole(s), 2269 px in total. On the preview, check that each is a real gap and not a missing piece of the figure.
Now look at the preview before you use the cutout.
```

Here the two holes are real: they are the gaps between the arms and the body. The purple shirt and the pink scarf stay. The sample figure is drawn by `scripts/make_samples.py` from simple shapes.

**Needs:** Python 3 with numpy and Pillow. Any image generator makes the plate; the script does not call one.

![License: MIT](https://img.shields.io/badge/License-MIT-green) ![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill-8A2BE2) ![Language: Python](https://img.shields.io/badge/language-Python-blue)

## Try it on the sample plate

```
git clone https://github.com/jenny-gecglr/ai-image-video-checks-kit
cd ai-image-video-checks-kit/skills/cut-out-figures-no-ai
pip install numpy pillow
python scripts/cutout.py examples/plate_good.png -o out/figure.png
```

It prints the lines shown above and writes `out/figure.png` and `out/figure_preview.png`.

## Use it as a Claude Code skill

```
# skip the clone if you already have it
git clone https://github.com/jenny-gecglr/ai-image-video-checks-kit
mkdir -p ~/.claude/skills
cp -r ai-image-video-checks-kit/skills/cut-out-figures-no-ai ~/.claude/skills/
```

Then ask Claude Code for a character or object with a transparent background. `SKILL.md` gives it the prompt block, makes it check the plate first and makes it wait for your yes on the preview.

## The magenta method

**What it is.** Image generators usually hand you a picture with a background. Instead of trying to guess where the figure ends and the scenery begins, you decide the background in advance: make the picture on one flat loud colour, then remove that colour. What is left is your figure, ready to place on a thumbnail, a slide or a video.

**Why pure magenta `#FF00FF`.** It is a very loud pink-violet: full red, no green, full blue. It is rarely found in skin, hair, wood, sky or plants, so the computer can tell background and figure apart by colour alone.

**When not to use it.** Do not use it for pink, magenta or purple figures (a purple dress, a pink flamingo, a violet flower), because parts close to the background colour can be removed with it. Also skip it for glass, smoke and other see-through things.

### Step 1: copy this prompt block

Write what you want to see, then paste this under it in your image generator:

```text
Draw only the figure: one subject, whole, completely inside the frame, with empty space on all four sides.
The background is one flat, uniform, pure magenta #FF00FF from edge to edge.
No floor, no ground line, no shadow, no glow, no gradient and no texture on the background.
No text, letters, logo, watermark, border or other objects.
No magenta, pink or purple light on the figure.
```

### Step 2: look at what came back

A picture like this is called a plate.

| Good plate | Bad plate |
|---|---|
| <img src="examples/plate_good.png" width="240" alt="Good plate: the whole figure on flat magenta"> | <img src="examples/plate_bad.png" width="240" alt="Bad plate: feet at the bottom edge and a shadow under them"> |
| Whole figure, space all around, one flat colour | The feet run off the bottom and there is a shadow under them |

What the script says about the bad one, with `python scripts/cutout.py examples/plate_bad.png --check-only`:

```
PLATE REFUSED, nothing written.
- The figure touches the bottom edge. Ask again: the whole figure inside the frame, with empty magenta on all four sides.
- The background is not flat magenta (0.8% of it is off colour). Ask again: pure flat #FF00FF with no shadow, gradient, glow or texture.
```

| Fault | Fix: ask the generator again and add |
|---|---|
| A shadow, gradient or glow on the background | "No shadow at all. The background is one single flat colour, like a paint fill." |
| The figure touches an edge | "Zoom out. Show the whole figure, with a wide empty margin on every side." |
| The background is another colour, a scene or a frame | "Replace the whole background with flat pure #FF00FF, no frame and no border." |
| A second large object or large text | "Only the one figure. Remove every other object and all writing." |

### Step 3: one command

```
python scripts/cutout.py my_picture.png
```

You get `my_picture_cutout.png` and `my_picture_cutout_preview.png` next to your picture. Open the preview and look.

## Why this exists

A cutout often looks fine on the white page of an image viewer and then shows a pink rim on a dark thumbnail, or has lost a hand to a shadow. Those faults usually start in the plate, so checking it first saves you from polishing a picture that should have been generated again. And a colour key that removes pink everywhere would also eat a pink scarf.

## How it works

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#1F3026","primaryTextColor":"#E6D9CC","primaryBorderColor":"#8F8E66","lineColor":"#8F8E66","edgeLabelBackground":"#1F3026","tertiaryTextColor":"#E6D9CC"}}}%%
flowchart TD
    P["Prompt block"]:::cBase --> I["Image generator makes the plate"]:::cBase
    I --> C["cutout.py checks the plate"]:::cTool
    C --> G{"Plate OK?"}:::cGate
    G -->|"no, with reasons"| I
    G -->|"yes"| K["Colour key, soft edge, spill removal, crop"]:::cTool
    K --> R["Result checks: fringe, holes, size"]:::cTool
    R --> O["Transparent PNG and preview"]:::cOut
    O --> U{"You like the preview?"}:::cGate
    U -->|"no"| I
    U -->|"yes"| D["Use the cutout"]:::cOut
    classDef cBase fill:#1F3026,stroke:#8F8E66,color:#E6D9CC,stroke-width:1.5px
    classDef cGate fill:#4A1F5E,stroke:#A3787B,color:#F2E8DD,stroke-width:1.5px
    classDef cTool fill:#2E4A38,stroke:#8F8E66,color:#F2E8DD,stroke-width:1.5px
    classDef cOut fill:#5B2A55,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
```

**The measure.** Each pixel gets a score: the smaller of red and blue, minus green, divided by 255. Pure magenta scores 1; grey, brown and most skin tones score 0.

**The cut.** Pixels scoring 0.9 or more are removed, wherever they are, so gaps inside the figure open up. Only a narrow band next to them (3 px by default) is softened. There, each pixel is read as a mix of magenta and the figure colour just inside the edge, and the magenta part is taken out. Pixels further inside are not touched.

## Options

| Option | Meaning | Default |
|---|---|---|
| `PLATE` | The picture to cut | required |
| `-o OUT`, `--out OUT` | Output PNG; the preview gets `_preview` added to its name | `<plate>_cutout.png` |
| `--check-only` | Check the plate and write nothing | off |
| `--pad N` | Transparent margin around the figure, in pixels | 24 |
| `--band N` | Width of the soft, despilled edge, in pixels | 3 |
| `--min-size X` | Warn if the figure spans less than this share of the plate's width and height | 0.5 |

| Exit code | Meaning |
|---|---|
| 0 | Fine |
| 1 | Cut made, read the warnings |
| 2 | Plate refused, nothing written |
| 3 | File problem, for example the output already exists |

An existing file is never overwritten.

## What makes it different

- It teaches the whole method, from the prompt to the final look, not only the cutting.
- A bad plate is refused with a sentence you can send back to the generator.
- Pink and purple areas inside the figure are not despilled.
- The result is checked for fringe, holes and a figure that is too small.
- You get a preview on a light and a dark background, where edge faults are easier to see.

## How it compares

| Alternative | Where it is stronger | What this adds |
|---|---|---|
| AI background removers | Work on any background, including photos, and handle hair better | Runs locally with two libraries, and the rule for what gets removed is a few lines you can read |
| Magic wand or colour range in an image editor | Full control by hand | The same steps every time, plus checks before and after |
| Chroma key in a video editor | Works on moving footage | Made for still pictures: crop, margin, transparent PNG, preview |

## Requirements

| Tool | Needed for | How to get it |
|---|---|---|
| Python 3 | Everything | python.org |
| numpy, Pillow | Reading and cutting pictures | `pip install numpy pillow` |
| An image generator | Making the plate | Your choice; the script does not call one |
| Claude Code | Only the skill use | Anthropic |

## Test it yourself

```
python scripts/selftest.py
```

It draws good and bad plates in a temporary folder, cuts them and ends with `SELFTEST OK 25/25`.

To draw the example pictures into a new folder:

```
python scripts/make_samples.py --out my_samples
```

## FAQ

**My generator does not give exact `#FF00FF`. Is that a problem?**
A small drift is fine: each colour channel may be off by up to 40 on almost all of the background. A clearly duller or shaded magenta is refused.

**Why am I warned about holes?**
A gap between an arm and the body is a hole, and so is a piece of the figure that happened to be magenta. Only you can tell them apart, on the preview.

**Can I cut two characters?**
Make one plate for each. Two large subjects on one plate are refused.

## Limitations

- Not for pink, magenta or purple figures at or near the background colour.
- Glass, smoke, motion blur and fine loose hair do not come out well.
- Very thin parts have no inside colour to compare with, so purple ones may lose colour.
- Small stray marks are kept and counted in a note; they are not erased.
- The script cannot read: small text is only noticed as a small separate bit.
- Still pictures only, one at a time.

## License

MIT. See [LICENSE](LICENSE).
