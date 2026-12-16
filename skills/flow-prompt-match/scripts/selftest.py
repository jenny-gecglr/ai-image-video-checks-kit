#!/usr/bin/env python3
"""Self test. Builds its own files in a temporary folder and breaks every rule once.

  python -B scripts/selftest.py      Exit 0 = all cases passed, 1 = at least one failed.
"""
import argparse
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import match_prompts  # noqa: E402
import prompts as p  # noqa: E402
import timing_table  # noqa: E402

CASES = []

PROMPTS = """001 | IMAGE | 0:00.0-0:04.0
A red door in a white wall.

002 | VIDEO | 0:04.0-0:09.0
START IMAGE: P001
The door opens slowly and
light spills out.
---
003 | IMAGE | 0:09.0-0:12.0
The keeper\u2019s hat on a \u201cquiet\u201d chair \U0001F3A9 by the window.
"""
SRT = """1
00:00:00,000 --> 00:00:03,000
Nobody had opened it.

2
00:00:03,500 --> 00:00:08,500
That evening it moved.
"""
ONE = "A red door in a white wall."
TWO = "The door opens slowly and light spills out."
THREE = "The keeper's hat on a \"quiet\" chair \U0001F3A9 by the window."


def case(name, ok):
    CASES.append((name, bool(ok)))


def quiet(func, argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = func([str(x) for x in argv])
    return code, out.getvalue()


def run(tmp):
    pf = tmp / "p.txt"
    pf.write_text(PROMPTS, encoding="utf-8")

    def check(items, *extra, prompts=pf):
        path = tmp / "items.json"
        path.write_text(json.dumps(items), encoding="utf-8")
        code, out = quiet(match_prompts.main, [prompts, path, "--prefix", "P", "--json", *extra])
        if code == 2:
            return code, set(), out
        data = json.loads(out)
        return code, {x["code"] for x in data["problems"]}, " | ".join(x["message"] for x in data["problems"])

    good = {"P001": ONE, "P002": TWO, "P003": THREE}
    case("good set matches, exit 0", check(good)[:2] == (0, set()))
    case("multi-line prompt, curly quotes and separators are normalised", len(p.read_prompts(pf)) == 3)
    case("M1 missing item", check({"P001": ONE, "P002": TWO})[1] == {"M1"})
    case("M2 extra item", check({**good, "P009": "x"})[1] == {"M2"})
    case("M2 ignores names without the prefix", check({**good, "old draft": "x"})[1] == set())
    code, codes, text = check({"P001": THREE, "P002": TWO, "P003": ONE})
    case("M3 swapped prompts name the owner", code == 1 and codes == {"M3"} and "prompt of P003" in text)
    case("M3 unknown prompt", "not in the prompt file" in check({**good, "P001": "A blue door in a white wall."})[2])
    case("M5 collected text too short", check({**good, "P001": "A red door"})[1] == {"M5"})
    case("M6 start image missing", "M6" in check({"images": {"P003": THREE}, "videos": {"P002": TWO}})[1])
    case("split images/videos form works", check({"images": {"P001": ONE, "P003": THREE}, "videos": {"P002": TWO}})[1] == set())
    hashes = {name: "#" + p.djb2(p.normalise(text)[:400]) for name, text in good.items()}
    case("fingerprints match", check(hashes)[1] == set())
    case("a wrong fingerprint fails", check({**hashes, "P001": hashes["P003"]})[1] == {"M3"})

    prefix = "Flat hand-drawn style, wide shot, soft light, same palette as before. " * 3
    shared = tmp / "shared.txt"
    shared.write_text(f"001 | IMAGE |\n{prefix}A door.\n\n002 | IMAGE |\n{prefix}A boat.\n", encoding="utf-8")
    items = {"P001": prefix + "A boat.", "P002": prefix + "A door."}
    case("M4 a shared opening hides a swap at length 120", "M4" in check(items, "--length", "120", prompts=shared)[1])
    case("the default length sees the swap", check(items, prompts=shared)[1] == {"M3"})
    twice = tmp / "twice.txt"
    twice.write_text("001 | IMAGE |\nA door.\n\n001 | IMAGE |\nA boat.\n", encoding="utf-8")
    case("M4 duplicate number", "M4" in check({"P001": "A door."}, prompts=twice)[1])
    case("video suffix is applied", check({"P001": ONE, "P002S": TWO, "P003": THREE}, "--video-suffix", "S")[1] == set())

    case("input: no items file exits 2", quiet(match_prompts.main, [pf, tmp / "nope.json"])[0] == 2)
    empty = tmp / "empty.txt"
    empty.write_text("hello\n", encoding="utf-8")
    case("input: prompt file without entries exits 2", quiet(match_prompts.main, [empty, tmp / "items.json"])[0] == 2)

    srt = tmp / "n.srt"
    srt.write_text(SRT, encoding="utf-8")
    code, out = quiet(timing_table.main, [pf, srt])
    rows = {line.split("|")[1].strip(): line for line in out.splitlines() if line.startswith("| 0")}
    case("table: one row per clip", code == 0 and len(rows) == 3)
    case("table: dominant sentence", rows["001"].rstrip(" |").endswith("Nobody had opened it."))
    case("table: split sentence shares", "That evening it moved. (10% / 12%)" in rows["001"])
    case("table: silent clip", "(silent)" in rows["003"])
    untimed = tmp / "untimed.txt"
    untimed.write_text("001 | IMAGE |\nA door.\n", encoding="utf-8")
    case("table: header without a time range exits 2", quiet(timing_table.main, [untimed, srt])[0] == 2)
    case("table: refuses to overwrite an input", quiet(timing_table.main, [pf, srt, "-o", pf])[0] == 2)

    node = shutil.which("node")
    if node:
        samples = [ONE, "  The keeper\u2019s hat\n on a \u201cquiet\u201d chair \U0001F3A9 ", "\u0130ki \u00dc\u00e7", "x" * 399 + "\U0001F3A9tail"]
        script = ("const f=require(process.argv[1]);const t=JSON.parse(require('fs').readFileSync(0,'utf8'));"
                  "process.stdout.write(JSON.stringify(t.map(x=>f(x))));")
        r = subprocess.run([node, "-e", script, str(HERE / "fingerprint.js")], input=json.dumps(samples),
                           capture_output=True, text=True, encoding="utf-8")
        expected = ["#" + p.djb2(p.normalise(x)[:400]) for x in samples]
        case("fingerprint.js agrees with Python", r.returncode == 0 and json.loads(r.stdout) == expected)
    else:
        print("note: node not found, the fingerprint.js comparison was skipped")


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    with tempfile.TemporaryDirectory(prefix="match_selftest_") as name:
        run(Path(name))
    for label, ok in CASES:
        if not ok:
            print(f"FAILED: {label}")
    passed = sum(ok for _, ok in CASES)
    print(f"SELFTEST {'OK' if passed == len(CASES) else 'FAILED'} {passed}/{len(CASES)}")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
