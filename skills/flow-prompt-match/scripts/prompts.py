"""Read the numbered prompt file, and normalise and fingerprint prompt text.

Format:

    001 | IMAGE | 0:00.0-0:04.0
    A lighthouse on a cliff at dawn, ...

    002 | VIDEO | 0:04.0-0:10.0
    START IMAGE: P001
    The camera moves slowly towards the door, ...

A header line starts an entry: number, "|", IMAGE or VIDEO, then any further fields.
Everything up to the next header is the prompt. "START IMAGE:" lines name the image a
video starts from and are not part of the prompt. Lines of dashes or "=" are ignored.
"""
import re

HEADER = re.compile(r"^\s*(\d+)\s*\|\s*(IMAGE|VIDEO)\b(.*)$", re.I)
START = re.compile(r"^\s*START IMAGE\s*:\s*(\S+)\s*$", re.I)
SEPARATOR = re.compile(r"^\s*[=\-_*~]{3,}\s*$")


class InputError(Exception):
    pass


def read_text(path):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return fh.read()
    except (OSError, UnicodeDecodeError) as e:
        raise InputError(f"cannot read {path}: {e}")


def read_prompts(path):
    entries, current = [], None
    for line in read_text(path).split("\n"):
        m = HEADER.match(line)
        if m:
            current = {"id": m.group(1), "kind": m.group(2).lower(), "fields": m.group(3), "lines": [], "start": None}
            entries.append(current)
            continue
        if current is None or SEPARATOR.match(line):
            continue
        s = START.match(line)
        if s:
            current["start"] = s.group(1)
        else:
            current["lines"].append(line)
    if not entries:
        raise InputError("no entries found (expected lines like '001 | IMAGE | ...')")
    for e in entries:
        e["prompt"] = "\n".join(e.pop("lines")).strip()
        if not e["prompt"]:
            raise InputError(f"entry {e['id']} ({e['kind']}) has no prompt text")
    return entries


def normalise(text):
    """Straight quotes, single spaces, trimmed, lower case. fingerprint.js does the same."""
    text = text.replace("\u201c", '"').replace("\u201d", '"').replace("\u2018", "'").replace("\u2019", "'")
    return re.sub(r"[\s\ufeff]+", " ", text).strip().lower()


def djb2(text):
    """h = 5381; h = h*33 + code, 32 bit, over UTF-16 code units (JavaScript charCodeAt)."""
    h = 5381
    data = text.encode("utf-16-le", "surrogatepass")
    for i in range(0, len(data), 2):
        h = (h * 33 + (data[i] | (data[i + 1] << 8))) & 0xFFFFFFFF
    return format(h, "x")
