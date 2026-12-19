#!/usr/bin/env python3
"""Verify the 2026-12-18 curator patches to SKILL.md and batch-rewrite-safety.md.

Runs the same five assertions the compression scripts use, but read-only:
  1. frontmatter intact + version bumped
  2. no malformed table rows
  3. reference set unchanged (no real loss; sister cross-refs allowed)
  4. snapshot index coverage not shrunk

Also checks the two new blocks actually landed (0.28 step + rule 9 pointer).
"""
import re
import sys
from pathlib import Path

REPO = Path("/home/ecs-user/.hermes/skills/productivity/inexbot-knowledge-base")
SISTER = Path("/home/ecs-user/.hermes/skills/productivity/inexbot-open-knowledge-base")
SKILL = REPO / "SKILL.md"
BRS = REPO / "references/batch-rewrite-safety.md"

fail = []


def check(cond, msg):
    print("  [%s] %s" % ("OK" if cond else "FAIL", msg))
    if not cond:
        fail.append(msg)


text = SKILL.read_text(encoding="utf-8")
lines = text.split("\n")

print("=== SKILL.md ===")
# NOTE (§陷阱 47): do NOT hard-pin version/date here. A date-pinned assertion can
# never pass again once the next round bumps the version -> permanently-red guard.
# Use a MONOTONIC check instead (version must be >= the baseline this script
# verified, and last_verified must be a well-formed ISO date).
BASE_VERSION = (2, 73, 0)


def _ver_tuple(t):
    m = re.search(r"version:\s*(\d+)\.(\d+)\.(\d+)", t)
    return tuple(int(x) for x in m.groups()) if m else None


_v = _ver_tuple(text)
_vstr = ".".join(str(x) for x in _v) if _v else "none"
check(_v is not None and _v >= BASE_VERSION,
      "version >= " + ".".join(str(x) for x in BASE_VERSION) + " (got " + _vstr + ")")
_lv = re.search(r"last_verified:\s*(\d{4}-\d{2}-\d{2})", text)
check(_lv is not None,
      "last_verified is a well-formed ISO date (got " + (_lv.group(1) if _lv else "none") + ")")

for k in ("name:", "description:", "version:", "last_verified:"):
    check(any(l.startswith(k) for l in lines[:12]), "frontmatter has %s" % k)

bad = [i + 1 for i, l in enumerate(lines)
       if l.strip().startswith("|") and not l.strip().endswith("|")]
check(not bad, "table rows well-formed (bad=%s)" % bad[:5])

refs = set(re.findall(r"references/[A-Za-z0-9._\-]+\.md", text))
missing = []
for r in refs:
    base = r.split("/", 1)[1]
    if not base[:-3].lower() or set(base[:-3].lower()) != {"x"}:
        if "references/references/" in r:
            continue
        if not (REPO / r).exists() and not (SISTER / "references" / base).exists():
            missing.append(r)
check(not missing, "all real references exist (missing=%s)" % missing[:5])

snaps = sorted(p.stem for p in (REPO / "references").glob("crawl-state-*.md"))
cov = set()
for line in lines:
    if "crawl-state-" not in line or not line.strip().startswith("|"):
        continue
    cells = line.split("|")
    for grp in re.split(r"\s*\+\s*", cells[1]):
        ds = re.findall(r"(crawl-state-\d{4}-\d{2}-\d{2})", grp)
        if not ds:
            continue
        if len(ds) >= 2 and ds[0] in snaps and ds[-1] in snaps:
            a, b = snaps.index(ds[0]), snaps.index(ds[-1])
            cov |= set(snaps[a:b + 1]) if a <= b else {ds[0], ds[-1]}
        else:
            cov |= set(d for d in ds if d in snaps)
    for d in re.findall(r"(crawl-state-\d{4}-\d{2}-\d{2})", "".join(cells[2:])):
        if d in snaps:
            cov.add(d)
uncov = [s for s in snaps if s not in cov]
check(not uncov, "snapshot coverage %d/%d (uncov=%s)" % (len(cov), len(snaps), uncov[:3]))

print("=== new content landed ===")
check("第 0.28 步" in text, "SKILL.md contains the new 0.28 step")
check("锚点歧义" in text, "SKILL.md 0.28 states the anchor-ambiguity failure mode")
check("规则 9" in text, "references-table pointer mentions rule 9")

print("=== batch-rewrite-safety.md ===")
brs = BRS.read_text(encoding="utf-8")
check("### 规则 9" in brs, "rule 9 section exists")
check("锚点提取" in brs, "rule 9 teaches anchor-based extraction")
check("整段子串恰好出现一次" in brs, "rule 9 gives the multi-line uniqueness criterion")
check("9b" in brs, "rule 9b subsection exists")
brs_lines = brs.split("\n")
brs_bad = [i + 1 for i, l in enumerate(brs_lines)
           if l.strip().startswith("|") and not l.strip().endswith("|")]
check(not brs_bad, "batch-rewrite table rows well-formed (bad=%s)" % brs_bad[:5])

print()
print("SKILL.md chars: %d (limit 100000, margin %d)" % (len(text), 100000 - len(text)))
print("batch-rewrite-safety.md chars: %d" % len(brs))

print()
if fail:
    print("FAILED %d check(s):" % len(fail))
    for f in fail:
        print("  - %s" % f)
    sys.exit(1)
print("ALL_CHECKS_OK")
