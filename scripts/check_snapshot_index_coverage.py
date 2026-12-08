#!/usr/bin/env python3
"""SKILL.md snapshot-index coverage guard (the real "5th question").

The four-question integrity check (check_skill_md_integrity.py) verifies:
  1. frontmatter intact
  2. no malformed table rows
  3. crawl-state-*.md file COUNT unchanged (nothing deleted from references/)
  4. every referenced references/*.md exists on disk

It CANNOT detect: a snapshot file that still exists on disk but has LOST its
index line in SKILL.md's references table (question 4 checks "referenced but
missing", not "present but unreferenced").

That failure mode is real: it happened in commit 66983e3 (2026-12-02 round),
where compressing the historical snapshot rows silently dropped
`references/crawl-state-2026-12-01.md` from the table. The file itself was
never deleted, so check 3 stayed green and check 4 stayed green.

This script closes that gap:
  - enumerate every crawl-state-*.md in references/
  - expand the "A ... B" ranges written in the SKILL.md references table
  - assert every snapshot on disk is covered by at least one index row

Exit codes:
  0 = every snapshot on disk has an index row
  1 = at least one snapshot has no index row (a real regression)

Usage:
  /usr/bin/python3 scripts/check_snapshot_index_coverage.py
"""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "SKILL.md"
REFS_DIR = REPO / "references"

# A crawl-state file name, e.g. crawl-state-2026-12-01
SNAP_RE = re.compile(r"(crawl-state-\d{4}-\d{2}-\d{2})")


def covered_snaps(text, snaps):
    """Snapshots reachable from the references table.

    Range semantics (the part that is easy to get wrong):
      - The label cell holds file names joined by "..." (U+2026) and "+".
      - "+" separates independent RANGE GROUPS: "A ... B + C ... D" means
        the inclusive range A..B plus the inclusive range C..D.
      - Within a group, the FIRST and LAST date are the range endpoints and
        every snapshot between them is covered, even if never named literally:
        "A ... D" covers A, A+1, ..., D.
      - A group naming a single date covers just that date.

    So a snapshot is missing when no range spans it - e.g. when the range start
    moved forward past it (the 12-01 bug), or when a "+" split left a gap.
    """
    cov = set()
    for line in text.split("\n"):
        if "crawl-state-" not in line or not line.strip().startswith("|"):
            continue
        cells = line.split("|")
        # split the label into independent range groups on "+"
        groups = re.split(r"\s*\+\s*", cells[1])
        for grp in groups:
            ds = re.findall(r"(crawl-state-\d{4}-\d{2}-\d{2})", grp)
            if not ds:
                continue
            if len(ds) >= 2 and ds[0] in snaps and ds[-1] in snaps:
                i, j = snaps.index(ds[0]), snaps.index(ds[-1])
                if i <= j:
                    cov |= set(snaps[i:j + 1])
                else:
                    cov |= {ds[0], ds[-1]}
            else:
                cov |= set(d for d in ds if d in snaps)
        # dates named in the row body count as explicit mentions
        for d in re.findall(r"(crawl-state-\d{4}-\d{2}-\d{2})", "".join(cells[2:])):
            if d in snaps:
                cov.add(d)
    return cov


def main():
    if not SKILL.exists():
        print("[FAIL] SKILL.md not found: %s" % SKILL)
        return 2
    if not REFS_DIR.is_dir():
        print("[FAIL] references/ not found: %s" % REFS_DIR)
        return 2

    snaps = sorted(p.stem for p in REFS_DIR.glob("crawl-state-*.md"))
    if not snaps:
        print("[FAIL] no crawl-state-*.md in references/")
        return 2

    text = SKILL.read_text(encoding="utf-8")
    cov = covered_snaps(text, snaps)
    missing = [s for s in snaps if s not in cov]

    print("=" * 62)
    print("SKILL.md snapshot-index coverage guard")
    print("=" * 62)
    print("snapshot files on disk : %d" % len(snaps))
    print("covered by index rows  : %d" % len(cov))
    print()

    if missing:
        print("[FAIL] %d snapshot(s) have NO index row in SKILL.md:" % len(missing))
        for s in missing:
            print("  - references/%s.md" % s)
        print()
        print("=> Fix: add the file name into the references table row that")
        print("   covers that date range (keep range endpoints contiguous).")
        return 1

    print("[OK] every crawl-state-*.md has an index row in SKILL.md")
    print("     (this is the '5th question' - not covered by the four-question check)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
