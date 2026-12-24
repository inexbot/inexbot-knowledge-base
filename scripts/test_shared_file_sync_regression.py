#!/usr/bin/python3
"""Regression test for scripts/check_shared_file_sync.py.

Why: §陷阱 47 —— a guard that never FAILs is worse than no guard (假绿);
a guard that always FAILs is equally useless (恒红 ⇒ 真故障被淹没).

This test covers FOUR directions:
  1. 完好（两边逐字节相同）      -> exit 0   (不误报)
  2. 视角措辞差异（只差库名）    -> exit 0   (§陷阱 49：不算漂移)
  3. 真漂移（缺一整段）          -> exit 1   (能真的抓到)
  4. 文件缺失                    -> exit 1   (能真的抓到)

Usage:
    /usr/bin/python3 scripts/test_shared_file_sync_regression.py
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check_shared_file_sync.py"
PY = "/usr/bin/python3"


def build(tmp, ours_text, sister_text, fname="references/sample.md"):
    """建两棵合成仓库树，返回 (ours_dir, sister_dir)。"""
    ours = tmp / "inexbot-open-knowledge-base"
    sister = tmp / "inexbot-knowledge-base"
    for root, text in ((ours, ours_text), (sister, sister_text)):
        f = root / fname
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    return ours, sister


def run(ours, sister, rel="references/sample.md"):
    p = subprocess.run(
        [PY, str(SCRIPT), "--repo", str(ours), "--sister", str(sister), rel],
        capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


CASES = []


def case(name, ours_text, sister_text, expect_rc, expect_substr=None):
    CASES.append((name, ours_text, sister_text, expect_rc, expect_substr))


# 1. 完好：逐字节相同
case("identical", "line A\nline B\n", "line A\nline B\n", 0, "[OK  ]")

# 2. 视角措辞：只差库名 token（姊妹写「姊妹 KB（inexbot）」、本库写「inexbot-open」）
case("perspective-wording",
     "> 姊妹 KB（`inexbot-open`）的视角\nbody\n",
     "> 姊妹 KB（`inexbot`）的视角\nbody\n",
     0, "perspective-wording only")

# 3. 真漂移：姊妹副本整段缺失（12-23 现场）
case("real-drift-missing-section",
     "header\n\n### 规则 11b：完整内容\nbody of 11b\n",
     "header\n",
     1, "REAL drift")

# 4. 真漂移：内容不同但长度相同（sha 相同不可能，但保险）
case("real-drift-different-body",
     "alpha beta gamma\n", "delta epsilon zeta\n", 1, "REAL drift")

# 5. 文件缺失（姊妹侧没有）
case("missing-in-sister", "x\n", None, 1, "MISSING in sister repo")


def main():
    if not SCRIPT.exists():
        print("[FAIL] script not found: %s" % SCRIPT)
        return 1
    failures = 0
    for name, ours_text, sister_text, expect_rc, expect_substr in CASES:
        tmp = Path(tempfile.mkdtemp(prefix="sfsync-"))
        try:
            if sister_text is None:
                ours, sister = build(tmp, ours_text, "")
                (sister / "references" / "sample.md").unlink()
            else:
                ours, sister = build(tmp, ours_text, sister_text)
            rc, out = run(ours, sister)
            ok = (rc == expect_rc) and (expect_substr in out if expect_substr else True)
            print("[%s] case=%-30s rc=%d (expect %d)" %
                  ("PASS" if ok else "FAIL", name, rc, expect_rc))
            if not ok:
                failures += 1
                print("      ---- output ----")
                for ln in out.splitlines()[:25]:
                    print("      " + ln)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    total = len(CASES)
    if failures:
        print("REGRESSION_FAIL %d/%d" % (failures, total))
        return 1
    print("REGRESSION_OK %d/%d" % (total, total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
