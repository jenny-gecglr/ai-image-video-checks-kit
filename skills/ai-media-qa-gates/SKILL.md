---
name: ai-media-qa-gates
description: Use when generated images, video clips, downloaded generations, an edit plan or a final render need a measured pass/fail check before the next step (background tone, palette, black bars, resolution, file count, narration sync, loudness).
---

# ai-media-qa-gates

The principle: what can be measured is measured by a script. What cannot (anatomy, lettering, taste) goes to a person.

## Setup check (first run)

| Tool | Check | If missing |
|---|---|---|
| Python 3 | `python --version` | Install Python 3 |
| numpy, Pillow | `python -c "import numpy, PIL"` | `pip install numpy pillow` |
| ffmpeg, ffprobe | `ffmpeg -version` and `ffprobe -version` | Install ffmpeg |
| The gates work here | `python -B ~/.claude/skills/ai-media-qa-gates/scripts/selftest.py` ends with `SELFTEST OK` | Do not use the gates until it does |

## Steps

1. **Ask for the targets** before the first check: the background colour or colours, the palette, the expected video resolution, the loudness target. Write them into a project `qa.json` (start from `examples/qa.json`). Approval gate: show the file and wait for a yes.
2. **Stills**, before animating them:
   `python -B ~/.claude/skills/ai-media-qa-gates/scripts/check_image.py IMAGES --background NAME --config qa.json`
   Use `--key-plate` for cut-out figures and `--framed` for pictures with a deliberate frame.
3. **Clips**:
   `python -B ~/.claude/skills/ai-media-qa-gates/scripts/check_clip.py CLIPS --background NAME --config qa.json`
   Open every REVIEW file and say what you saw.
4. **Downloads**: write `manifest.csv` (`id,type,seconds`) from the shot list, then
   `python -B ~/.claude/skills/ai-media-qa-gates/scripts/check_downloads.py FOLDER --manifest manifest.csv --config qa.json`
5. **Edit plan against narration**:
   `python -B ~/.claude/skills/ai-media-qa-gates/scripts/check_sync.py scenes.json --transcript words.json --audio narration.mp3 --config qa.json`
6. **Final render**:
   `python -B ~/.claude/skills/ai-media-qa-gates/scripts/check_render.py final.mp4 --seconds N --config qa.json`
7. **Report** the result lines as printed. Approval gate: before regenerating anything that costs money or credits, list the failing files and wait for a yes.

## Never do

- Never change a limit to make a file pass without telling the user and getting approval.
- Never report PASS as "looks good". Say which things were measured.
- Never delete or overwrite a generated file because it failed.
- Never use a gate whose selftest fails.
