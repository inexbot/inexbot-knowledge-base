#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_encoding_corruption.py 的回归测试 —— 双样本（§0.17）。

为什么必须双样本：
  - 只跑完好样本 => 查不出**假绿**（漏报真损坏）
  - 只跑损坏样本 => 查不出**恒红**（§陷阱 47 / §陷阱 48）
两个都要跑 => 「恒绿」与「恒红」同样无用。

样本：
  case1 完好样本（纯 UTF-8，无 U+FFFD）      -> 期望 exit 0
  case2 U+FFFD 损坏样本（3 个连续 FFFD）      -> 期望 exit 1
  case3 孤立代理项样本（lone surrogate）      -> 期望 exit 1
  case4 空目录/无文件                        -> 期望 exit 0（不恒红）

判读：
  REGRESSION_OK n/n  => 守卫可信
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUARD = HERE / "check_encoding_corruption.py"
PY = "/usr/bin/python3"

FFFD = "\ufffd"


def build_cases(root):
    """Create sample files; returns list of (name, path_to_scan, expected_rc)."""
    cases = []

    # case1: clean file
    d1 = root / "clean"
    d1.mkdir(parents=True, exist_ok=True)
    (d1 / "good.md").write_text(
        "# 正常文件\n\n> 「更新」不等于「正确」。\n\n正文内容。\n", encoding="utf-8")
    cases.append(("clean-file", d1, 0))

    # case2: 3 consecutive U+FFFD (the real 12-25 field case)
    d2 = root / "corrupt_fffd"
    d2.mkdir(parents=True, exist_ok=True)
    (d2 / "bad.md").write_text(
        "# 损坏文件\n\n> 「声明」不等于「约束」；「更" + FFFD * 3 + "」不等于「更对」。\n",
        encoding="utf-8")
    cases.append(("fffd-corruption", d2, 1))

    # case3: lone surrogate (surrogatepass can encode it, normal utf-8 cannot)
    d3 = root / "lone_surrogate"
    d3.mkdir(parents=True, exist_ok=True)
    (d3 / "sur.md").write_bytes(
        "# 孤立代理项\n".encode("utf-8") + b"\xed\xa0\x80" + b"\n")
    cases.append(("lone-surrogate", d3, 1))

    # case4: empty dir -> must not be a false red
    d4 = root / "empty"
    d4.mkdir(parents=True, exist_ok=True)
    cases.append(("empty-dir", d4, 0))

    return cases


def main():
    if not GUARD.exists():
        print("[FAIL] guard script missing: %s" % GUARD)
        return 1

    root = Path(tempfile.mkdtemp(prefix="enc_corrupt_reg_"))
    passed = 0
    total = 0
    try:
        cases = build_cases(root)
        for name, target, expect in cases:
            total += 1
            r = subprocess.run([PY, str(GUARD), str(target)],
                               capture_output=True, text=True)
            rc = r.returncode
            ok = (rc == expect)
            if ok:
                passed += 1
            print("[%s] case=%-20s rc=%d (expect %d)"
                  % ("PASS" if ok else "FAIL", name, rc, expect))
            if not ok:
                print(r.stdout[-1500:])
                print(r.stderr[-800:])
    finally:
        shutil.rmtree(root, ignore_errors=True)

    print()
    if passed == total:
        print("REGRESSION_OK %d/%d" % (passed, total))
        return 0
    print("REGRESSION_FAIL %d/%d" % (passed, total))
    return 1


if __name__ == "__main__":
    sys.exit(main())
