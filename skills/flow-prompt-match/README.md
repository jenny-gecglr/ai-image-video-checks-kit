# flow-prompt-match

**Before you download a few hundred generated files, check that each item carries the prompt its number says it has.**

*Python CLI and Claude Code skill*

![License: MIT](https://img.shields.io/badge/License-MIT-green.svg) ![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill-582377.svg) ![Python](https://img.shields.io/badge/Python-3-1F3026.svg)

## See it in ten seconds

Real output on the files in `examples/`, where two items were swapped and one extra attempt was left in the project.

```
$ python scripts/match_prompts.py examples/prompts.txt examples/items.json --prefix P
M3 P003 (image): different prompt; it is the prompt of P004
M3 P004 (image): different prompt; it is the prompt of P003
M2 P005: item without a prompt
RESULT: 2/4 match, 3 problems; do not download yet
```

## Why this exists

A long video is planned as numbered prompts: 001, 002, 003. The generator (Google Flow in the project this comes from) holds items that you, or an agent, renamed to those numbers. One wrong rename and clip 41 lands where clip 14 belongs, and you find out in the edit, or your viewers do. The item's stored prompt is evidence of what it really is. This tool compares that evidence with the prompt file.

It was designed around one lesson: comparing only the first 120 characters is useless when every prompt opens with the same style sentence. The default is 400, and the tool tells you when two prompts are still identical at the length you chose.

## How it works

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#1F3026","primaryTextColor":"#C7B3A3","primaryBorderColor":"#8F8E66","lineColor":"#8F8E66","edgeLabelBackground":"#1F3026","tertiaryTextColor":"#C7B3A3"}}}%%
flowchart TD
    file["Numbered prompt file"] --> match["match_prompts.py<br/>M1 to M6"]
    project["Items in the generator:<br/>name and stored prompt"] --> collect["Collect into items.json<br/>text or fingerprint"]
    collect --> match
    match -->|problems| fix["Rename or regenerate"]
    fix --> collect
    match -->|all match| ok{"Your yes"}
    ok --> down["Download"]
    classDef cBase fill:#1F3026,stroke:#8F8E66,color:#C7B3A3,stroke-width:1.5px
    classDef cGate fill:#582377,stroke:#A3787B,color:#E6D9CC,stroke-width:1.5px
    classDef cTool fill:#C7B3A3,stroke:#8F8E66,color:#1D0C15,stroke-width:1.5px
    classDef cOut fill:#77732C,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
    class file,project,collect,fix cBase
    class match cTool
    class ok cGate
    class down cOut
```

The second tool, `timing_table.py`, answers a different question: during each clip, which sentence is the narrator saying? Read it beside the prompts to find pictures that belong to another sentence.

## Quick start

```bash
git clone https://github.com/jenny-gecglr/ai-image-video-checks-kit
cd ai-image-video-checks-kit/skills/flow-prompt-match
python scripts/match_prompts.py examples/prompts.txt examples/items.json --prefix P
python scripts/timing_table.py examples/prompts.txt examples/narration.srt -o table.md
```

The first command reports problems on purpose.

### The prompt file

```
001 | IMAGE | 0:00.0-0:04.0
Flat hand-drawn style, wide shot. A lighthouse on a dark cliff at dawn.

002 | VIDEO | 0:04.0-0:09.0
START IMAGE: P001
The camera moves slowly towards the lit window.
```

The header is number, type and, for the timing table, a time range. The prompt runs to the next header.

### Collecting items.json

This repository does not read the generator's page. Collect name and prompt yourself, or let an agent that can see the page write the file:

```json
{"P001": "the prompt the item shows", "P002": "#1a2b3c4d"}
```

A value may be the text (at least as many characters as you compare) or a fingerprint. `scripts/fingerprint.js` computes the same fingerprint in a browser console, which keeps the file short: `promptFingerprint(text)`. If images and videos share names, use `{"images": {...}, "videos": {...}}`.

## Options

`match_prompts.py prompts.txt items.json`

| Option | Default | Meaning |
|---|---|---|
| `--prefix` | empty | Item name is prefix plus number; extras are only counted if they start with it |
| `--video-suffix` | empty | Added to the names of video entries |
| `--length` | 400 | Characters compared |
| `--json` | off | Machine-readable output |

| Code | Meaning |
|---|---|
| M1 | A prompt has no item |
| M2 | An item has no prompt |
| M3 | The item carries another prompt; the owner is named when it is in the file |
| M4 | A name is used twice, or two prompts look identical at this length |
| M5 | The collected text is cut off too early to compare |
| M6 | A video's `START IMAGE` is not among the items |

`timing_table.py prompts.txt narration.srt [-o table.md]`

Exit codes: `0` everything matches or the table was written, `1` problems found, `2` input error.

## Use it as a Claude Code skill

```bash
# skip the clone if you already have it
git clone https://github.com/jenny-gecglr/ai-image-video-checks-kit
mkdir -p ~/.claude/skills
cp -r ai-image-video-checks-kit/skills/flow-prompt-match ~/.claude/skills/
```

Then ask Claude to check the project before downloading.

## What makes it different

- It checks identity by the stored prompt, not by looking at the picture, so it costs no vision tokens and gives the same answer every time.
- A mismatch says whose prompt it is, which usually is the rename you need.
- It warns when the comparison itself cannot work (M4).
- The fingerprint is the same in Python and JavaScript; the selftest compares them when Node is installed.

## How it compares

| Way | It is stronger at | This repository adds |
|---|---|---|
| Looking through the thumbnails | Catching a picture that is wrong although its prompt is right | Finds swaps between similar pictures without looking |
| A vision model describing each file | Judging the content itself | Free, exact and fast, but only about the prompt |
| Scripts or extensions that download by prompt order | Fetching the files | A check before the download, independent of the tool that fetched |

## Requirements

| Tool | Needed for | How to get it |
|---|---|---|
| Python 3 | Both tools | python.org |
| A browser console or Node (optional) | `fingerprint.js` | Your browser; nodejs.org |

No third-party packages. Tested on Windows 11 with Python 3.12.10 and 3.14.10, and Node 26.13.1 for the fingerprint comparison.

## Test it yourself

```bash
python -B scripts/selftest.py
```

It ends with `SELFTEST OK 25/25` (24/24 without Node, with a note).

## FAQ

**Does it work with generators other than Flow?**
The comparison only needs a name and a prompt text per item. Nothing in it is specific to Flow.

**The generator rewrites my prompt.**
Then the text will not match. Compare what you submitted, if the page keeps it.

**Why 400 characters and not the whole prompt?**
Some pages show only the start. Raise `--length` if yours shows everything and your prompts share a long opening.

## Limitations

- It proves which prompt an item was made from, not that the picture follows the prompt.
- Two items made from the same prompt cannot be told apart.
- Differences after the compared length are not seen.
- No page scraper is included. The method comes from scripts used on real Flow projects.
- The timing table measures overlap in time only.

## License

MIT. See [LICENSE](LICENSE).
