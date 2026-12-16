---
name: cut-out-figures-no-ai
description: Use when a generated figure or object has to become a transparent PNG layer, or when a prompt is being written for an image that will be cut out later.
---

# cut-out-figures-no-ai

The principle: do not guess where the figure ends. Generate it alone on a flat colour it does not use, then remove that colour.

## Setup check (first run)

| Tool | Check | If missing |
|---|---|---|
| Python 3 | `python --version` | Install Python 3 |
| numpy, Pillow | `python -c "import numpy, PIL"` | `pip install numpy pillow` |
| The scripts work here | `python -B ~/.claude/skills/cut-out-figures-no-ai/scripts/selftest.py` ends with `SELFTEST OK` | Do not use them until it does |

## Steps

1. **Pick the key colour.** Magenta `#FF00FF` unless the figure has magenta, pink or purple; then green `#00FF00`.
2. **Write the image prompt**: the whole figure inside the frame with space around it, completely flat background in the key colour, no shadow, no floor, no gradient, the key colour nowhere on the figure. Approval gate: if generating costs credits, show the prompt and the count first and wait for a yes.
3. **Cut**: `python -B ~/.claude/skills/cut-out-figures-no-ai/scripts/cutout.py INPUT OUTPUT_DIR` (add `--key` for another colour).
4. **For each REFUSED line**, tell the user which file and why. Usual fix: generate it again. Use `--force` only when the user has seen the file and asks for it.
5. **Check**: `python -B ~/.claude/skills/cut-out-figures-no-ai/scripts/check_cutout.py OUTPUT_DIR`
6. **Look** at the results on a dark and on a light ground. Approval gate: the user confirms the cuts before they go into the edit.

## Never do

- Never cut a figure out of a finished scene with this; generate it separately.
- Never overwrite or delete the source images.
- Never use `--force` on a whole folder without the user's approval.
- Never call a cut clean because the checker passed; the checker does not see a missing hand.
