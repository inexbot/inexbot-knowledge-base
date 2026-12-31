#!/usr/bin/env python3
"""Regression test for check_intra_line_dups.py.

§0.17 / §陷阱 47 / §陷阱 48: a guard that DISCOVERS damage is itself
unverified code until it has been run against BOTH kinds of sample:

  - a CLEAN sample  -> must exit 0  (else the guard is permanently red)
  - a DAMAGED sample -> must exit 1  (else the guard is permanently green)

Running only the clean sample cannot detect a false green; running only the
damaged sample cannot detect a constant red.  BOTH must pass.

Three cases are exercised:
  case1  clean SKILL.md-like text with long unique rows      -> expect exit 0
  case2  a row with the SAME clause twice inside one line    -> expect exit 1
  case3  a row whose repeats are periodic ("ababab") or only
         punctuation ("／ ／ ／")                            -> expect exit 0
         (false-positive guards)

Exit codes:
  0 = REGRESSION_OK (all cases behaved as expected)
  1 = REGRESSION_FAILED
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(HERE, "check_intra_line_dups.py")

CLEAN = """---
name: demo
version: 1.0.0
---

| 项目 | 值 |
|---|---|
| 页面总数 | **565** 篇（中文站点；2026-12-03 上游新增 3 页 → 562 → 565） |
| 存储路径 | `~/.hermes/kb/inexbot/` |

这一行是唯一的一段说明文字，用来确认干净的样例不会被误报为重复。
"""

# The damaged clause must be at least MIN_REPEAT (60) characters long, or the
# guard correctly does not flag it -- a short clause repeated twice is normal
# prose, not damage.  The real finding on 2026-12-22 was a 92-char clause.
DAMAGED = """---
name: demo
version: 1.0.0
---

| 索引行 | 内容 |
|---|---|
| 快照总索引 | ⭐ **⭐ 泄漏不等于损坏**（12-19）：用 `git diff --stat` 定性，不是第 6 类损坏就补 commit，盲目 `git checkout` 会丢掉那一轮的知识 ／ ⭐ **⭐ 压缩断言连错 5 次**（12-21）：每次 `git diff --stat` 都为空，全是断言写错 ／ ⭐ **泄漏不等于损坏**（12-19）：用 `git diff --stat` 定性，不是第 6 类损坏就补 commit，盲目 `git checkout` 会丢掉那一轮的知识 |

这一行是唯一的一段说明文字，用来确认损坏的样例一定会被抓到。
"""

FALSE_POSITIVE = """---
name: demo
version: 1.0.0
---

| 索引行 | 内容 |
|---|---|
| 重复分隔符 | ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ ／ |
| 周期字符串 | ababababababababababababababababababababababababababababababababababab |

这一行是唯一的一段说明文字，用来确认假阳性样本不会被误报。
"""

# A markdown link whose LABEL is the target path repeats that path twice on
# one line -- legitimately (label == href).  Found 2026-12-31 on
# references/large-family-kb-navigation.md: the guard reported it as
# intra-line duplication, i.e. a permanently red guard (pitfall 47).
# The guard must mask link targets before looking for repeats.
LINK_LABEL_EQUALS_HREF = """---
name: demo
version: 1.0.0
---

- [`robot-control-systems-rd/references/alarm-triage-playbook.md`](../../../robotics/robot-control-systems-rd/references/alarm-triage-playbook.md)（伺服报错 339 条分库索引 + 星辰二号 Er 码表 + 报警分诊表）

这一行是唯一的一段说明文字，用来确认链接标签与目标相同不会被误报。
"""


def run_guard(text):
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as fh:
        fh.write(text)
        path = fh.name
    try:
        proc = subprocess.run([sys.executable, GUARD, path],
                              capture_output=True, text=True)
        return proc.returncode, proc.stdout
    finally:
        os.unlink(path)


def main():
    failures = []

    rc, out = run_guard(CLEAN)
    if rc != 0:
        failures.append("case1 (clean) expected exit 0, got %d:\n%s" % (rc, out))
    else:
        print("case1 OK  : clean sample -> exit 0")

    rc, out = run_guard(DAMAGED)
    if rc != 1:
        failures.append("case2 (damaged) expected exit 1, got %d:\n%s" % (rc, out))
    else:
        print("case2 OK  : damaged sample -> exit 1")

    rc, out = run_guard(FALSE_POSITIVE)
    if rc != 0:
        failures.append("case3 (false-positive) expected exit 0, got %d:\n%s" % (rc, out))
    else:
        print("case3 OK  : periodic / punctuation sample -> exit 0")

    rc, out = run_guard(LINK_LABEL_EQUALS_HREF)
    if rc != 0:
        failures.append("case4 (link label == href) expected exit 0, got %d:\n%s" % (rc, out))
    else:
        print("case4 OK  : link label == href sample -> exit 0")

    if failures:
        print("\nREGRESSION_FAILED")
        for f in failures:
            print("  - " + f)
        return 1
    print("\nREGRESSION_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
