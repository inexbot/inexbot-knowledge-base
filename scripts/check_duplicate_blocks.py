#!/usr/bin/env python3
"""Generic duplicate-block detector for Markdown files.

Catches the 12-12 damage class: a rewrite script left a byte-identical block
twice inside the same file (S-trap 31 family).  Complements
check_shared_pitfalls_structure.py, which only understands '## trap N' headings
and therefore reports a meaningless NO_SECTIONS verdict on SKILL.md.

Algorithm: find every MAXIMAL duplicated run of >= MIN_RUN consecutive
normalized lines (not a fixed-width sliding window -- a fixed window cannot
align with a block whose length is not a multiple of the window size, which is
exactly the case the first version of this script got wrong).

Normalized = strip leading '>' quoting + collapse whitespace.
Fenced code blocks are masked out (a repeated command inside a fence is fine).

Usage: /usr/bin/python3 dup_block_scan.py FILE [FILE...] [--min-run N]
"""
import re
import sys
from pathlib import Path

MIN_RUN = 3


def fenced_mask(lines):
    """Return a list of bools: True = inside a fenced code block."""
    inside = False
    mask = []
    for ln in lines:
        s = ln.strip()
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
    (e.g. '### 判据 / 修法' appearing in many sections) is not reported as a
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
