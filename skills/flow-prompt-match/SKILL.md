---
name: flow-prompt-match
description: Use after generating a numbered batch of images or videos (Google Flow or similar) and before downloading, to check that each named item carries the matching prompt, or to lay narration sentences beside timed clips.
---

# flow-prompt-match

The principle: a file name is a claim; the prompt stored with the item is the evidence. Compare them before downloading.

## Setup check (first run)

| Tool | Check | If missing |
|---|---|---|
| Python 3 | `python --version` | Install Python 3 |
| The tools work here | `python -B ~/.claude/skills/flow-prompt-match/scripts/selftest.py` ends with `SELFTEST OK` | Do not rely on the result until it does |
| A numbered prompt file | Lines like `001 \| IMAGE \| 0:00.0-0:04.0` followed by the prompt | Put the prompt list in that form and show it to the user |
| Access to the item list | The user's browser, or a list the user provides | Ask the user for names and prompts |

## Steps

1. **Agree on the names**: which prefix, whether videos have a suffix, whether images and videos share numbers.
2. **Collect** every item's name and stored prompt into `items.json`. Read only: do not press generate, delete or download. On the page, `scripts/fingerprint.js` can hash each prompt so that long texts are not copied.
3. **Run** `python -B ~/.claude/skills/flow-prompt-match/scripts/match_prompts.py prompts.txt items.json --prefix P`
4. **Report** the lines as printed, then propose the fixes (renames, regenerations). Approval gate: rename only after a yes; regenerate only after a yes that names the credit cost.
5. **Run again** until it says every item matches.
6. **Approval gate:** ask before starting the download.
7. Optional: `python -B ~/.claude/skills/flow-prompt-match/scripts/timing_table.py prompts.txt narration.srt -o table.md`, then list the clips whose prompt does not fit the dominant sentence. That judgement is yours, not the tool's; say so.

## Never do

- Never download while a problem line is left, unless the user decides it after seeing the line.
- Never invent a prompt text for an item you could not read; leave it out so it is reported as missing.
- Never treat a match as proof that the picture is good.
- Never spend generation credits or delete items without approval.
