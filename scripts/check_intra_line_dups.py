#!/usr/bin/env python3
"""INTRA-LINE duplication guard: find a clause repeated INSIDE one single line.

WHY (2026-12-22):
  The sibling guard `check_duplicate_blocks.py` finds duplicated BLOCKS, i.e.
  runs of >= MIN_RUN (3) consecutive lines.  It cannot see duplication that
  happens WITHIN one line -- and the longest lines in SKILL.md are the
  references-table rows, exactly where a compressed index row is edited.

  Real finding on 2026-12-22: the snapshot-index row (SKILL.md line 1077,
  1,281 chars) carried the SAME clause twice, separated by other text:

      ... ⭐ **⭐ 泄漏 != 损坏**（12-19）：<clause> ／ ... ／ ⭐ **泄漏 != 损坏**（12-19）：<clause> ／ ...

  Every existing guard stayed green:
    - four-question check  : duplication is not omission / not a malformed row
    - snapshot coverage   : the row exists and is well-formed
    - duplicate-block guard: the repeat is INSIDE one line, not >= 3 lines
    - mass-deletion guard : nothing was deleted, only added
  So this is a 7th damage class: "duplication inside a single line".

ALGORITHM:
  Longest repeated substring of the line, with the two occurrences NOT
  overlapping (gap >= segment length).  Binary search over the segment length
  (the predicate "a non-overlapping repeat of length L exists" is monotone
  decreasing in L, so binary search is valid).

  Two guards against false positives:
    1. the segment must carry >= MIN_CONTENT characters of real word/CJK
       content -- repeated punctuation ("／ ／ ／") never qualifies;
    2. the segment must not be PERIODIC ("abababab..."): a weak period p with
       len/p >= 4 is rejected, because a periodic string trivially has
       "repeats" that carry no meaning.

  NOTE (2026-12-22, first implementation was WRONG): matching fixed-length
  windows at the SAME offset cannot find a repeat whose two copies have
  different prefixes -- the regression test caught that false green.

Exit codes:
  0 = no intra-line duplication
  1 = intra-line duplication found (prints file, line number and the segment)

Usage:
  /usr/bin/python3 scripts/check_intra_line_dups.py SKILL.md references/*.md
  /usr/bin/python3 scripts/check_intra_line_dups.py SKILL.md --min-repeat=80
"""
import re
import sys
from pathlib import Path

MIN_REPEAT = 60     # shortest repeated segment considered damage
MIN_CONTENT = 30    # real word/CJK characters the repeated segment must carry

# A markdown link whose LABEL is the target path (the usual form for relative
# links) repeats that path twice on one line:
#
#   - [`robot-control-systems-rd/references/alarm-triage-playbook.md`](../../../robotics/robot-control-systems-rd/references/alarm-triage-playbook.md)
#
# The label and the href legitimately carry the same path => the guard used to
# report it as intra-line duplication (false positive, found 2026-12-31 on
# references/large-family-kb-navigation.md).  A permanently red guard is worse
# than no guard (pitfall 47): it drowns real findings.
#
# Fix: mask the link TARGET before looking for repeats -- the label alone
# cannot form a duplicate.  Damage inside prose/code spans is unaffected.
_LINK_TARGET_RE = re.compile(r"\]\([^)]*\)")


def mask_link_targets(line):
    """Blank out markdown link targets so label==href is not seen as a repeat."""
    return _LINK_TARGET_RE.sub("]()", line)


def normalise(s):
    """Strip markdown emphasis / code markers so '**a**' == 'a'."""
    return re.sub(r"[*`]+", "", s)


def _content_len(s):
    return len(re.sub(r"[^\w\u4e00-\u9fff]+", "", s))


def _weak_period(s):
    """Smallest p such that s[i] == s[i-p] for every i >= p (KMP prefix fn)."""
    n = len(s)
    if n == 0:
        return n
    pi = [0] * n
    for i in range(1, n):
        j = pi[i - 1]
        while j > 0 and s[i] != s[j]:
            j = pi[j - 1]
        if s[i] == s[j]:
            j += 1
        pi[i] = j
    return n - pi[n - 1]


def _find_pair(s, length):
    """Return (p, i) with s[p:p+length] == s[i:i+length] and i-p >= length."""
    seen = {}
    for i in range(len(s) - length + 1):
        w = s[i:i + length]
        p = seen.get(w)
        if p is None:
            seen[w] = i          # keep the EARLIEST occurrence -> maximal gap
        elif i - p >= length:
            return (p, i)
    return None


def longest_repeat(s, min_repeat=MIN_REPEAT):
    """Return (length, start, segment) of the longest non-overlapping repeat."""
    n = len(s)
    if n < 2 * min_repeat:
        return None
    lo, hi = min_repeat, n // 2
    best = None
    while lo <= hi:
        mid = (lo + hi) // 2
        pair = _find_pair(s, mid)
        if pair:
            best = (mid, pair)
            lo = mid + 1
        else:
            hi = mid - 1
    if best is None:
        return None
    length, (p, _i) = best
    return (length, p, s[p:p + length])


def find_intra_line_dups(line, min_repeat=MIN_REPEAT, min_content=MIN_CONTENT):
    norm = normalise(line)
    found = longest_repeat(norm, min_repeat)
    if not found:
        return None
    length, start, seg = found
    if _content_len(seg) < min_content:
        return None
    period = _weak_period(seg)
    if period < length and length // period >= 4:
        return None               # periodic junk, not a duplicated clause
    return (length, start, seg)


def scan(path, min_repeat=MIN_REPEAT):
    text = path.read_text(encoding="utf-8")
    hits = []
    inside_fence = False
    for idx, line in enumerate(text.split("\n"), 1):
        s = line.strip()
        if s.startswith("```"):
            inside_fence = not inside_fence
            continue
        if inside_fence or not s:
            continue
        found = find_intra_line_dups(mask_link_targets(line), min_repeat)
        if found:
            hits.append((idx, found))
    return hits


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    min_repeat = MIN_REPEAT
    for a in sys.argv[1:]:
        if a.startswith("--min-repeat"):
            min_repeat = int(a.split("=", 1)[1]) if "=" in a else MIN_REPEAT
    rc = 0
    for p in args:
        path = Path(p)
        if not path.exists():
            print("SKIP (missing):", p)
            continue
        hits = scan(path, min_repeat)
        if hits:
            rc = 1
            print("=== %s : %d line(s) with intra-line duplication (min-repeat=%d) ==="
                  % (p, len(hits), min_repeat))
            for ln, (length, start, seg) in hits:
                print("   line %d : repeated %d chars -> %s" % (ln, length, seg[:200]))
        else:
            print("=== %s : OK (no intra-line duplication, min-repeat=%d) ===" % (p, min_repeat))
    return rc


if __name__ == "__main__":
    sys.exit(main())
