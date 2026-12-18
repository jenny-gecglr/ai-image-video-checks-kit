# ai-image-video-checks-kit

<img src="assets/banner.jpg" alt="ai-image-video-checks-kit" width="770">

**A kit of 4 Claude Code skills that together check generated images and clips with code: the right prompt, 4x upscaling, clean cut-outs and measured quality, before anything reaches your edit.**

*Collection of Claude Code skills, each with a Python CLI*

A video made from generated media has hundreds of files, and the mistakes look alike: a clip renamed to the wrong number, a background left around a figure, a 720p file among 4K ones, a download that never finished. These skills measure what can be measured, so your eyes can go to what a number cannot judge. Here is flow-prompt-match on its example files, where two items were swapped and one extra attempt was left in the project:

```
$ python scripts/match_prompts.py examples/prompts.txt examples/items.json --prefix P
M3 P003 (image): different prompt; it is the prompt of P004
M3 P004 (image): different prompt; it is the prompt of P003
M2 P005: item without a prompt
RESULT: 2/4 match, 3 problems; do not download yet
```

**Needs:** Python 3 for every skill. numpy and Pillow for cut-out-figures-no-ai and ai-media-qa-gates, ffmpeg for ai-media-qa-gates. The upscaler runs in Google Colab and needs a Google account and a GPU runtime.

**Tested with:** Python 3.12, Pillow and NumPy on Ubuntu (GitHub Actions runs the four self-tests on every push) and on Windows 11.

![License: MIT](https://img.shields.io/badge/License-MIT-green.svg) ![Claude Code skills](https://img.shields.io/badge/Claude%20Code-4%20skills-582377.svg) ![Self-test](https://github.com/jenny-gecglr/ai-image-video-checks-kit/actions/workflows/selftest.yml/badge.svg)

## Try it, one command

```bash
git clone https://github.com/jenny-gecglr/ai-image-video-checks-kit
cd ai-image-video-checks-kit/skills/flow-prompt-match
python scripts/match_prompts.py examples/prompts.txt examples/items.json --prefix P
```

It prints the four lines shown above. Each skill folder has its own README with a sample to try.

## Install as Claude Code skills

```bash
git clone https://github.com/jenny-gecglr/ai-image-video-checks-kit
mkdir -p ~/.claude/skills
cp -r ai-image-video-checks-kit/skills/flow-prompt-match ~/.claude/skills/
```

Change the skill name for another one, or copy all of them with `cp -r ai-image-video-checks-kit/skills/* ~/.claude/skills/`. The commands are written for bash; on Windows use Git Bash.

## The skills

| Skill | What it does | Needs |
|---|---|---|
| [flow-prompt-match](skills/flow-prompt-match/) | Checks that each downloaded item carries the prompt its number says it has | Python 3 |
| [batch-upscale-to-4k-use-google-colab-gpu](skills/batch-upscale-to-4k-use-google-colab-gpu/) | Upscales a zip of images 4x on a Colab GPU, from Drive to Drive | Google account, Colab GPU |
| [cut-out-figures-no-ai](skills/cut-out-figures-no-ai/) | Teaches the magenta method: make a figure on flat magenta, then cut it out to a transparent PNG without an AI model | Python 3, numpy, Pillow |
| [ai-media-qa-gates](skills/ai-media-qa-gates/) | Measures images, clips, downloads, scene timing and the final render | Python 3, numpy, Pillow, ffmpeg |

Every skill folder has its own `README.md` (examples, options, limits) and `SKILL.md`.

## The magenta method in one picture

cut-out-figures-no-ai: a figure generated on flat magenta, cut out to a transparent PNG and shown on cream and on dark.

| The plate | The preview of the cutout |
|---|---|
| <img src="skills/cut-out-figures-no-ai/examples/plate_good.png" width="240" alt="A drawn person on flat magenta"> | <img src="skills/cut-out-figures-no-ai/examples/cutout_preview.png" width="360" alt="The same person cut out, on a cream and on a dark background"> |

```
$ python scripts/cutout.py examples/plate_good.png -o out/figure.png
PLATE OK
cutout:  out/figure.png (230 x 447)
preview: out/figure_preview.png
WARN: 2 see-through hole(s), 2269 px in total. On the preview, check that each is a real gap and not a missing piece of the figure.
Now look at the preview before you use the cutout.
```

## Where each one fits

Each skill works on its own. You do not need the others to use one.

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#311C34","primaryTextColor":"#C7B3A3","primaryBorderColor":"#A3787B","lineColor":"#A3787B","edgeLabelBackground":"#311C34","secondaryColor":"#311C34","tertiaryColor":"#1D0C15","clusterBkg":"#1D0C15","clusterBorder":"#A3787B","titleColor":"#C7B3A3","tertiaryTextColor":"#C7B3A3"}}}%%
flowchart LR
    G["Image or video generator"] --> M["flow-prompt-match"]
    M --> L{"You download"}
    L --> U["batch-upscale-to-4k-use-google-colab-gpu"]
    L --> C["cut-out-figures-no-ai"]
    L --> Q["ai-media-qa-gates"]
    U --> Q
    C --> Q
    Q --> R{"You look at the flagged files"}
    R --> E["Files ready for the edit"]
    class G cBase
    class M,U,C,Q cTool
    class L,R cGate
    class E cOut
    classDef cBase fill:#311C34,stroke:#A3787B,color:#C7B3A3,stroke-width:1.5px
    classDef cGate fill:#77732C,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
    classDef cTool fill:#C7B3A3,stroke:#A3787B,color:#1D0C15,stroke-width:1.5px
    classDef cOut fill:#8F8E66,stroke:#C7B3A3,color:#1D0C15,stroke-width:1.5px
```

## How it works

Claude Code follows the steps in each SKILL.md; the Python scripts check and process the files, and a person decides at the marked gates.

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#311C34","primaryTextColor":"#C7B3A3","primaryBorderColor":"#A3787B","lineColor":"#A3787B","tertiaryTextColor":"#C7B3A3","edgeLabelBackground":"#311C34","secondaryColor":"#311C34","tertiaryColor":"#1D0C15","clusterBkg":"#1D0C15","clusterBorder":"#A3787B","titleColor":"#C7B3A3"}}}%%
flowchart TD
    IN1["Numbered prompt list and the prompt stored on each generated item"]
    IN2["Downloaded images, clips, magenta plates, edit plan and final render"]
    IN3["Zip files of images in a Drive folder"]
    ORCH["Claude Code follows the step order in each SKILL.md"]
    ST{"Self test of the skill ends in SELFTEST OK, also run in CI"}
    MP["match_prompts.py checks names against prompts, rules M1 to M6"]
    AP1{"Human approval: renames, paid regeneration, then download"}
    AP2{"Human approval: Drive consent window before the run, then a look at a 3 image trial"}
    UP["upscale_batch.py runs Real-ESRGAN x4plus on a Colab GPU"]
    CO["cutout.py checks the magenta plate"]
    REF["Exit code 2: plate refused, nothing written, ask the generator again"]
    CUT["cutout.py removes the magenta and writes cutout and preview"]
    AP3{"Human approval: the user looks at the preview"}
    TGT{"Human approval: targets written to qa.json"}
    QA["check_image, check_clip, check_downloads, check_sync, check_render"]
    RES["PASS, FAIL, REVIEW or SKIP per rule; exit 1 on any FAIL, 2 on bad input, else 0"]
    REV{"Human review: open every REVIEW file, approve any paid regeneration"}
    ERR["Error handling: exit 2 or 3 on bad input or file errors, no file overwritten (the upscaler only with --overwrite), a failed image does not stop the batch, finished images skipped on rerun"]
    OUT["Files ready for the edit: matched downloads, 4K JPEGs with previews, transparent PNGs, measured clips and render"]

    IN1 --> ORCH
    IN2 --> ORCH
    IN3 --> ORCH
    ORCH --> ST
    ST -->|"OK"| MP
    ST -->|"OK"| UP
    ST -->|"OK"| CO
    ST -->|"OK"| TGT
    MP --> AP1
    AP1 -.->|"downloaded files"| IN2
    UP --> AP2
    AP2 -->|"full run after yes"| OUT
    CO -->|"exit 2"| REF
    CO -->|"PLATE OK"| CUT
    CUT --> AP3
    AP3 -->|"yes"| OUT
    TGT --> QA
    QA --> RES
    RES --> REV
    REV --> OUT
    MP -.-> ERR
    UP -.-> ERR
    CUT -.-> ERR
    QA -.-> ERR

    class IN1,IN2,IN3,ORCH cBase
    class MP,UP,CO,CUT,QA,RES cTool
    class AP1,AP2,AP3,TGT,REV cGate
    class ST,REF,ERR cBase
    class OUT cOut
    classDef cBase fill:#311C34,stroke:#A3787B,color:#C7B3A3,stroke-width:1.5px
    classDef cGate fill:#77732C,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
    classDef cTool fill:#C7B3A3,stroke:#A3787B,color:#1D0C15,stroke-width:1.5px
    classDef cOut fill:#8F8E66,stroke:#C7B3A3,color:#1D0C15,stroke-width:1.5px
```

## Related repositories

| Repository | How it relates |
|---|---|
| [google-flow-video-image-generator](https://github.com/jenny-gecglr/google-flow-video-image-generator) | Generates numbered images and video in Google Flow: the kind of output these checks are made for. |

## Limits

- No tool here reads text, anatomy or logos in a picture. A person or a vision model still has to look.
- The quality limits come from one project and one style. Change them for yours.

## License

MIT. See [LICENSE](LICENSE).
