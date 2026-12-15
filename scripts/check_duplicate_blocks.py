#!/usr/bin/env python3
"""Duplicate-BLOCK guard: find content that appears twice inside one file.

WHY (2026-12-13):
  A rewrite/compression script left a byte-identical 878-character block
  TWICE inside SKILL.md (lines 857-877 == 895-915).  Neither the four-question
  check nor the snapshot-index-coverage check can see this, because
  DUPLICATION IS NOT OMISSION: the extra copy violates none of their
  criteria (frontmatter intact, table rows well-formed, snapshot count
  unchanged, every referenced file still present).

  check_shared_pitfalls_structure.py only understands '## trap N' headings, so
  on SKILL.md it reports [NO_SECTIONS] -- i.e. NOT APPLICABLE, which is easy to
  misread as "passed" (a permanently-green guard is worse than a red one).

  Sister KB note: inexbot-open-knowledge-base has scripts/check_heading_dups.py,
  which compares heading COUNTS in the working tree vs git HEAD.  That is a
  DIFFERENT criterion (duplicated HEADINGS, and only relative to HEAD).
  This script finds duplicated CONTENT BLOCKS anywhere in the file, with no git
  dependency, so it also catches damage that was committed rather than left in
  the working tree.  Use both.

ALGORITHM:
  Find every MAXIMAL duplicated run of >= MIN_RUN consecutive normalized lines.
  A fixed-width sliding window is WRONG: when the duplicated block's length is
  not a multiple of the window size the window never aligns with it, and the
  guard reports a clean file (false green).  That was the first version of this
  script; the regression test caught it immediately.

NORMALIZATION:
  - strip leading '>' quoting, collapse whitespace  =>  "> a" == "a"
  - fenced code blocks are masked out (a repeated command inside a fence is fine)
  - a duplicated run must contain at least one SUBSTANTIVE line (>= 25 chars,
    not a heading, not a table separator) -- otherwise repeated boilerplate
    headings such as '### criterion / fix' (used once per section in the real
    shared-proxy-service-pitfalls.md) would be reported as damage.

Exit codes:
  0 = no duplicated block
  1 = duplicated block found (prints both line ranges)

Usage:
  /usr/bin/python3 scripts/check_duplicate_blocks.py SKILL.md references/*.md
  /usr/bin/python3 scripts/check_duplicate_blocks.py FILE --min-run=4
"""
import re
import sys
from pathlib import Path

MIN_RUN = 3


def fenced_mask(lines):
    """Return a list of bools: True = inside a fenced code block.

    NOTE: the fence marker may be prefixed with a blockquote quote ('> ```bash')
    -- markdown allows quoting a whole fenced block.  Strip the leading '>'
    quoting before testing for the fence marker, otherwise a quoted fence is
    never detected and its content is treated as ordinary prose (which makes a
    repeated command inside it look like a duplicated block -- a false positive
    found on the sibling KB's SKILL.md on 2026-12-15).
    """
    inside = False
    mask = []
    for ln in lines:
        s = ln.strip()
        s = re.sub(r"^>+ ?", "", s)      # strip blockquote prefix
        if s.startswith("```"):
            inside = not inside
            mask.append(True)
            continue
        mask.append(inside)
    return mask


def norm(ln):
    s = ln.strip()
    s = re.sub(r"^>+ ?", "", s)
    return re.sub(r"\s+", " ", s)


def is_substantive(s):
    """True if the normalized line carries real content (not a generic heading
    or a table separator).  Required so that a repeated BOILERPLATE heading
    (e.g. '### criterion / fix' appearing in many sections) is not reported as a
    duplicated block -- that was a false positive found on the real
    shared-proxy-service-pitfalls.md."""
    if not s:
        return False
    if set(s) <= set("-|: "):          # table separator / empty table row
        return False
    if s.startswith("#"):              # heading alone
        return False
    return len(s) >= 25


def scan(path, min_run=MIN_RUN):
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")
    mask = fenced_mask(lines)
    # keep the mapping back to original line numbers
    idx = [i for i in range(len(lines)) if not mask[i] and norm(lines[i])]
    seq = [norm(lines[i]) for i in idx]
    sub = [is_substantive(s) for s in seq]

    # positions of each normalized line
    pos = {}
    for i, s in enumerate(seq):
        pos.setdefault(s, []).append(i)

    hits = []
    reported = set()
    for i in range(len(seq)):
        for j in pos.get(seq[i], []):
            if j >= i:
                break
            # extend the common run forward
            run = 0
            while i + run < len(seq) and j + run < len(seq) and seq[i + run] == seq[j + run]:
                run += 1
            if run < min_run:
                continue
            # extend backwards
            back = 0
            while i - back - 1 >= 0 and j - back - 1 >= 0 and seq[i - back - 1] == seq[j - back - 1]:
                back += 1
            start_i, start_j = i - back, j - back
            total = run + back
            # the run must contain at least one SUBSTANTIVE line, otherwise it is
            # just repeated boilerplate (a heading used in many sections)
            if not any(sub[start_i:start_i + total]):
                continue
            if (start_i, start_j) in reported:
                continue
            reported.add((start_i, start_j))
            hits.append((start_j, start_i, idx[start_j], idx[start_i + total - 1], total))

    # drop hits fully contained in a larger hit
    hits.sort(key=lambda h: -h[4])
    kept = []
    for h in hits:
        if any(h[2] >= k[2] and h[3] <= k[3] for k in kept):
            continue
        kept.append(h)
    kept.sort(key=lambda h: h[2])
    return kept, len(lines)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    min_run = MIN_RUN
    for a in sys.argv[1:]:
        if a.startswith("--min-run"):
            min_run = int(a.split("=", 1)[1]) if "=" in a else MIN_RUN
    rc = 0
    for p in args:
        path = Path(p)
        if not path.exists():
            print("SKIP (missing):", p)
            continue
        hits, n = scan(path, min_run)
        if hits:
            rc = 1
            print("=== %s : %d duplicated block(s) (min-run=%d) ===" % (p, len(hits), min_run))
            lines = path.read_text(encoding="utf-8").split("\n")
            for a, b, la, lb, total in hits[:10]:
                print("   lines %d-%d  ==  lines %d-%d   (%d lines)" % (la + 1, lb + 1, a + 1, b + 1, total))
                print("      %s" % "\n      ".join(lines[la:la + 3]))
        else:
            print("=== %s : OK (no duplicated block, min-run=%d) ===" % (p, min_run))
    return rc


if __name__ == "__main__":
    sys.exit(main())
