---
name: cut-out-figures-no-ai
description: Get a figure generated on flat pure #FF00FF, refuse a bad plate, cut it to a transparent PNG and check the edges; use when a generated character or object needs a transparent background.
---

# cut-out-figures-no-ai

Run the commands from this skill's folder, or give the full path to `scripts/cutout.py`.

## Setup check (first run)

| Check | Command | If it fails |
|---|---|---|
| Python 3 | `python --version` | Install it from python.org |
| numpy and Pillow | `python -c "import numpy, PIL"` | `pip install numpy pillow` |
| The skill works | `python scripts/selftest.py` | The last line must be `SELFTEST OK`; show the user the `FAIL` lines |

## The magenta method

Make the picture on one flat loud colour, then remove that colour. The image generator draws the figure on pure magenta `#FF00FF`; the script deletes the magenta and what is left is the figure on a transparent background. Pure magenta is rare in skin, wood, sky and plants, so it seldom collides with the figure.

If the user has not heard of this before, explain it in those words first.

Do **not** use it when the figure is mainly pink, magenta or purple, especially a bright one at its outline, or is glass, smoke or anything see-through. Say so and suggest a different tool.

## Steps

### 1. Ask for the plate

Give the image generator your description of the figure, followed by this block, unchanged:

```text
Draw only the figure: one subject, whole, completely inside the frame, with empty space on all four sides.
The background is one flat, uniform, pure magenta #FF00FF from edge to edge.
No floor, no ground line, no shadow, no glow, no gradient and no texture on the background.
No text, letters, logo, watermark, border or other objects.
No magenta, pink or purple light on the figure.
```

### 2. Check the plate before cutting

```
python scripts/cutout.py PLATE.png --check-only
```

Exit code 2 means the plate is refused. Read the reasons to the user and ask the generator again, repeating the prompt block and naming the fault. Do not cut a refused plate and do not repair it by hand.

### 3. Cut

```
python scripts/cutout.py PLATE.png -o out/figure.png
```

This writes `out/figure.png` and `out/figure_preview.png`. Exit code 1 means the cut was made with warnings: report every `WARN` line.

### 4. Gate: the user looks at the preview

Show `figure_preview.png` (the cutout on cream and on dark) and ask whether the edges and the gaps are right. **Stop here until the user says yes.** Passing checks do not replace this look.

If the answer is no: ask for a new plate, or cut again under a new output name with another `--band`.

## Never do

- Never overwrite or delete a plate, a cutout or a preview. Pick a new name.
- Never cut a plate that was refused.
- Never use the cutout before the user has seen the preview.
- Never edit the pixels by hand to make a warning go away.
