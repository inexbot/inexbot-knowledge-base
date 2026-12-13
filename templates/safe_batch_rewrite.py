#!/usr/bin/env python3
"""Template: safe batch rewrite of a Markdown file.

Shows the hard rules from references/batch-rewrite-safety.md:

CONTENT rules (2026-12-08):
  1. every replacement target must match EXACTLY ONE line (not "at least one")
  2. DELETIONS must run BEFORE replacements (a new row can share a prefix with
     a row you still have to delete -> ambiguous match -> abort)
  3. assert "nothing lost / nothing broken" BEFORE writing

WRITABLE rules (2026-12-12, trap 60) -- these are what keep the file from
becoming 0 bytes:
  4. repair lone surrogate pairs BEFORE encoding (they are NOT the emoji)
  5. self-certify encodability BEFORE touching the file (out.encode("utf-8"))
  6. write ATOMICALLY: temp file + os.replace()  (Path.write_text() truncates
     BEFORE encoding, so an encode error leaves a 0-byte file)

Rule 3+5 are the ones that save you: the assertion/abort happens before
write_text, so the file is never corrupted.

ALWAYS back the file up before running a rewrite:
    cp SKILL.md /tmp/SKILL.md.bak-$(date +%Y%m%d-%H%M)
Recovery is "restore from backup / git checkout", NOT "re-run the script"
(re-running hits the same bug again).

Copy this file, fill in the REPLACEMENTS / DELETIONS tables, adjust the
assertions to your document, then run:
    /usr/bin/python3 /tmp/my_rewrite.py
"""
import os
import re
import sys
from pathlib import Path

TARGET = Path("/path/to/FILE.md")          # <- change me
LINES_TO_MATCH = None                       # optional: restrict matching to a region

text = TARGET.read_text(encoding="utf-8")
lines = text.split("\n")
before_len = len(text)

# ----------------------------------------------------------------- matching
def find_line(prefix):
    """Assert EXACTLY one match. More than one is a bug, not a warning."""
    hits = [i for i, l in enumerate(lines) if l.startswith(prefix)]
    if len(hits) != 1:
        raise SystemExit(
            "ABORT: expected exactly 1 line starting with %r, got %d\n"
            "       (if >1, a previous replacement introduced a duplicate prefix\n"
            "        -> move deletions before replacements)" % (prefix, len(hits)))
    return hits[0]


def replace(prefix, new_line):
    i = find_line(prefix)
    if not new_line.strip().startswith("|") or not new_line.rstrip().endswith("|"):
        raise SystemExit("ABORT: replacement is not a well-formed table row")
    lines[i] = new_line


def delete(prefix):
    del lines[find_line(prefix)]


# ----------------------------------------------------------------- content
# Example (SKILL.md case): merge two historical index rows into one range row.
OLD_RANGE_ROW = "| **`references/crawl-state-2026-10-31.md`** ... **`crawl-state-2026-11-02.md`** |"
OLD_ROW      = "| **`references/crawl-state-2026-11-03.md`** ... **`crawl-state-2026-11-30.md`** |"
NEW_ROW      = (
    "| **`references/crawl-state-2026-10-31.md`** ... **`references/crawl-state-2026-12-06.md`** |"
    " 历史快照（36 轮）：... |"
)

# ----------------------------------------------------------------- apply
# RULE 2: deletions FIRST, then replacements.
delete(OLD_RANGE_ROW)
delete(OLD_ROW)
replace(OLD_ROW, NEW_ROW)          # (example: replacing the row just deleted
                                   #  would abort -> see note below)
# NOTE: in a real script the row you replace must still EXIST at that point.
# The example above deletes OLD_ROW then tries to replace it -> that aborts on
# purpose. Real usage: delete only the rows that are fully subsumed, and
# replace a DIFFERENT row (the one being rewritten in place).

out = "\n".join(lines)


# ----------------------------------------------------------------- writable
def fix_surrogates(s):
    """Repair lone surrogate pairs into the real astral codepoint.

    Python's "\\ud83d\\udccc" escape produces TWO lone surrogates, not the emoji
    U+1F4CC.  Writing such text raises UnicodeEncodeError, and
    Path.write_text() TRUNCATES THE FILE BEFORE ENCODING -> a 0-byte file.
    """
    res, i, n = [], 0, len(s)
    while i < n:
        o = ord(s[i])
        if 0xD800 <= o <= 0xDBFF and i + 1 < n:
            o2 = ord(s[i + 1])
            if 0xDC00 <= o2 <= 0xDFFF:
                res.append(chr(0x10000 + ((o - 0xD800) << 10) + (o2 - 0xDC00)))
                i += 2
                continue
        res.append(s[i])
        i += 1
    return "".join(res)


# ----------------------------------------------------------------- assertions
def refs(t):
    return set(re.findall(r"references/[A-Za-z0-9_.\-]+\.md", t))


lost = refs(text) - refs(out)
lost_non_target = {r for r in lost if "crawl-state-" not in r}   # adapt to your doc
if lost_non_target:
    raise SystemExit("ABORT: non-target reference name(s) lost: %s"
                     % sorted(lost_non_target))

for i, l in enumerate(out.split("\n")):
    s = l.strip()
    if s.startswith("|") and not s.endswith("|"):
        raise SystemExit("ABORT: malformed table row at new line %d" % (i + 1))

for key in ("name:", "description:", "version:", "last_verified:"):
    if key not in out.split("\n\n")[0]:
        raise SystemExit("ABORT: frontmatter key missing: %s" % key)

# (optional) every target entity still has an index row
# snaps = sorted(p.stem for p in REFS_DIR.glob("crawl-state-*.md"))
# ... expand the "A ... B" ranges in the table and assert full coverage ...


# ----------------------------------------------------------------- write (atomic)
# RULE 4+5+6: repair surrogates, self-certify encodability, then write atomically.
out = fix_surrogates(out)
try:
    out.encode("utf-8")
except UnicodeEncodeError as e:
    raise SystemExit("ABORT: output not encodable (would truncate the file): %s" % e)

print("before chars : %d" % before_len)
print("after  chars : %d  (saved %d)" % (len(out), before_len - len(out)))
print("margin now   : %d" % (100000 - len(out)))

tmp = TARGET.with_suffix(TARGET.suffix + ".tmp")
tmp.write_text(out, encoding="utf-8")
os.replace(tmp, TARGET)          # atomic: on failure the original stays intact
print("WRITTEN OK")
