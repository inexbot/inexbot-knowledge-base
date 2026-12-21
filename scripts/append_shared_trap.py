#!/usr/bin/env python3
"""Append a trap entry to the shared proxy-service-pitfalls file.

Why this exists: `references/shared-proxy-service-pitfalls.md` grew past
100,000 characters, so `skill_manage` can no longer write it (it rejects
content over the limit). The documented workaround is to route the append
through a script with write-time assertions instead.

Usage:
    /usr/bin/python3 scripts/append_shared_trap.py <trap_no> <section_file>

where <section_file> is a UTF-8 text file holding the full
"## 陷阱 N：..." markdown section to append (without a trailing newline
requirement).

Safety (see references/batch-rewrite-safety.md):
  rule 1  match uniqueness  -> trap number must not already exist
  rule 3  content-class     -> zero existing content lines lost
  rule 5  writable-class    -> out.encode("utf-8") self-proof
  rule 6  atomic write      -> .tmp -> os.replace()
  rule 8  mass-deletion     -> growth must be >= MIN_GROWTH
  rule 11 exact pairing     -> the appended section must actually land
  abort happens BEFORE any write
"""
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TARGET = REPO / "references/shared-proxy-service-pitfalls.md"
SISTER = Path("/home/ecs-user/.hermes/skills/productivity/inexbot-open-knowledge-base")

MIN_GROWTH = 500


def fail(msg):
    print("ABORT: " + msg)
    sys.exit(1)


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    trap_no = int(sys.argv[1])
    section = Path(sys.argv[2]).read_text(encoding="utf-8").rstrip("\n")

    if not section.lstrip().startswith("## 陷阱 %d" % trap_no):
        fail("section file must start with '## 陷阱 %d'" % trap_no)

    text = TARGET.read_text(encoding="utf-8")
    before_chars = len(text)
    before_lines = [l for l in text.splitlines() if l.strip()]

    # rule 1: trap number must be new; numbering must be contiguous
    nums = [int(x) for x in re.findall(r"^## 陷阱 (\d+)", text, flags=re.M)]
    if trap_no in nums:
        fail("trap %d already present" % trap_no)
    if sorted(nums) != list(range(1, len(nums) + 1)):
        fail("trap numbering not contiguous 1..%d: %s" % (len(nums), nums))

    # rule 11: the section must not already be in the file
    if section.strip() in text:
        fail("section body already present")

    out = text.rstrip("\n") + "\n\n" + section + "\n"

    # rule 3: zero content loss
    after_lines = [l for l in out.splitlines() if l.strip()]
    lost = set(before_lines) - set(after_lines)
    if lost:
        fail("existing content lost (%d lines): %s" % (len(lost), list(lost)[:3]))

    # numbering still contiguous after the append
    after_nums = [int(x) for x in re.findall(r"^## 陷阱 (\d+)", out, flags=re.M)]
    if after_nums != list(range(1, len(after_nums) + 1)):
        fail("trap numbering broken after append: %s" % after_nums)

    # rule 5: encodability before write
    try:
        out.encode("utf-8")
    except UnicodeEncodeError as e:
        fail("output not encodable: %s" % e)

    # rule 8: the append must actually add content
    delta = len(out) - before_chars
    if delta < MIN_GROWTH:
        fail("append did not add expected content (delta=%d < %d)" % (delta, MIN_GROWTH))

    # rule 6: atomic write
    tmp = TARGET.with_suffix(".md.tmp")
    tmp.write_text(out, encoding="utf-8")
    os.replace(tmp, TARGET)

    sister_has = False
    st = SISTER / "references/shared-proxy-service-pitfalls.md"
    if st.exists():
        sister_has = ("陷阱 %d" % trap_no) in st.read_text(encoding="utf-8")

    print("OK: trap %d appended." % trap_no)
    print("  chars: %d -> %d (+%d)" % (before_chars, len(out), delta))
    print("  traps: %d -> %d" % (len(nums), len(after_nums)))
    print("  sister already has trap %d: %s" % (trap_no, sister_has))
    print("  next: sync the sister repo (sister-only diff must be 0 before cp)")


if __name__ == "__main__":
    sys.exit(main())
