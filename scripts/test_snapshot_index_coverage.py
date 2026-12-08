#!/usr/bin/env python3
"""Regression test for check_snapshot_index_coverage.py.

Three synthetic samples (double-sample discipline, skill 0.17 / pitfalls 47+48):

  case1_good       -> a SKILL.md whose ranges cover every snapshot        => exit 0
  case2_missing    -> range start advanced PAST a snapshot (the real bug)  => exit 1
  case3_gap        -> "+"-split range left a hole between two segments    => exit 1

Why three:
  - case1 alone cannot detect a FALSE GREEN (misses real damage)
  - case2 alone cannot detect a PERMANENTLY RED script
  - case3 pins the exact "+"-segment semantics, which is where the naive
    "any two dates in a row form a range" implementation silently passes.

The real-world bug this guards (commit 66983e3, 2026-12-02 round):
  the snapshot index row's range start moved forward from 12-01 to 12-02,
  so crawl-state-2026-12-01.md fell outside every range while the file
  itself stayed on disk - all four existing checks stayed green.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "check_snapshot_index_coverage.py"

GOOD = """---
name: sample
version: 1.0.0
---
| 文件 | 覆盖内容 |
|---|---|
| **`references/crawl-state-2026-12-01.md`** | 快照 |
| **`references/crawl-state-2026-12-02.md`** ... **`references/crawl-state-2026-12-04.md`** | 快照 |
"""

# The real bug: the range now starts at 12-02, so 12-01 is outside every range.
MISSING = """---
name: sample
version: 1.0.0
---
| 文件 | 覆盖内容 |
|---|---|
| **`references/crawl-state-2026-12-02.md`** ... **`references/crawl-state-2026-12-04.md`** | 快照 |
"""

# "+"-split leaves a hole: 12-01..12-02 plus 12-04 -> 12-03 is inside neither range.
GAP = """---
name: sample
version: 1.0.0
---
| 文件 | 覆盖内容 |
|---|---|
| **`references/crawl-state-2026-12-01.md`** ... **`references/crawl-state-2026-12-02.md`** + **`references/crawl-state-2026-12-04.md`** | 快照 |
"""

DATES = ("2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04")


def build(tmp, skill_text):
    scripts = tmp / "scripts"
    refs = tmp / "references"
    scripts.mkdir(parents=True)
    refs.mkdir(parents=True)
    shutil.copy(SCRIPT, scripts / SCRIPT.name)
    for d in DATES:
        (refs / ("crawl-state-%s.md" % d)).write_text("snapshot\n", encoding="utf-8")
    (tmp / "SKILL.md").write_text(skill_text, encoding="utf-8")
    return scripts / SCRIPT.name


def run(script_path):
    p = subprocess.run([sys.executable, str(script_path)], capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr)


def check(name, tmp_root, text, expect_code, must_name=None):
    with tempfile.TemporaryDirectory() as d:
        s = build(Path(d) / tmp_root, text)
        code, out = run(s)
        print("=== %s -> exit %d (expect %d) ===" % (name, code, expect_code))
        tail = [l for l in out.strip().split("\n") if l.strip()][-4:]
        for l in tail:
            print("   " + l)
        print()
        if code != expect_code:
            return ["%s expected exit %d, got %d" % (name, expect_code, code)]
        if must_name and must_name not in out:
            return ["%s did not name %s" % (name, must_name)]
        return []


def main():
    failures = []
    failures += check("case1_good", "c1", GOOD, 0)
    failures += check("case2_missing", "c2", MISSING, 1, "crawl-state-2026-12-01.md")
    failures += check("case3_gap", "c3", GAP, 1, "crawl-state-2026-12-03.md")

    if failures:
        for f in failures:
            print("[FAIL] %s" % f)
        print("REGRESSION_FAILED")
        return 1
    print("REGRESSION_OK: case1 exit0 + case2 exit1 + case3 exit1 均为预期")
    return 0


if __name__ == "__main__":
    sys.exit(main())
