#!/usr/bin/python3
"""Shared-file sync probe -- run this at the END of every cron round.

12-23 实测：姊妹库的 `batch-rewrite-safety.md` 副本**整段缺了规则 11b**
⇒ 两份文件早已漂移，而「内容同步」那句声明**一直写在文件头上没人核**。
⇒ 本探针把那句声明变成**可验证的**。

⚠️ **判据分三态（2026-12-24 实测修正）** ——
本探针首版用「sha12 不等 ⇒ FAIL」，结果在**只差一行「视角措辞」**时恒红
（姊妹的视角写「姊妹 KB（`inexbot`）」、本库写「姊妹 KB（`inexbot-open`）」）
⇒ **真故障被淹没**（§陷阱 47 的镜像）。
⇒ 现在先把两份里出现的**库名归一化**再比：
  - 归一化后**相等** ⇒ **视角措辞差异** ⇒ **[OK]**，不算漂移；
  - 归一化后**不等** ⇒ **真漂移** ⇒ **[FAIL]**（并打印归一化后的 diff 摘要）。

Usage:
    /usr/bin/python3 scripts/check_shared_file_sync.py
    /usr/bin/python3 scripts/check_shared_file_sync.py references/batch-rewrite-safety.md

Exit codes:
    0 = 两库共享文件一致（或仅差视角措辞）
    1 = 存在真漂移
    2 = 找不到仓库 / 文件缺失
"""
import difflib
import hashlib
import re
import sys
from pathlib import Path

# 归一化用的库名 token —— 两个库的名字都归一到同一个占位符
# ⚠️ 必须**按长度降序**排列（Python `re` 的交替是「最左优先」）——
#    否则短 token 会先吃掉长 token 的前缀（`inexbot` 抢走 `inexbot-open` 的开头）。
KB_NAME_TOKENS = sorted(
    ("inexbot-open-knowledge-base", "inexbot-knowledge-base",
     "inexbot-open", "inexbot"),
    key=len, reverse=True)
_NORM_RE = re.compile("|".join(re.escape(n) for n in KB_NAME_TOKENS))


def default_repo():
    return Path(__file__).resolve().parent.parent


def default_sister(repo):
    """从被检仓库推导姊妹仓库目录（**不要写死** —— §陷阱 45 / 移植纪律第 ④ 步）。"""
    home = Path.home() / ".hermes/skills/productivity"
    for name in KB_NAME_TOKENS:
        cand = home / name
        if cand.exists() and cand.resolve() != repo.resolve():
            return cand
    return None


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]


def normalize(text):
    """把库名归一化 —— 只消除「视角措辞」造成的字面差异。"""
    return _NORM_RE.sub("__KB__", text)


def classify(a_text, b_text):
    """返回 (state, detail_lines)。

    state ∈ {"identical", "perspective", "drift"}
    """
    if a_text == b_text:
        return "identical", []
    na, nb = normalize(a_text), normalize(b_text)
    if na == nb:
        return "perspective", []
    diff = list(difflib.unified_diff(
        na.splitlines(), nb.splitlines(),
        fromfile="ours(normalized)", tofile="sister(normalized)",
        lineterm="", n=1))
    return "drift", diff[:40]


def main(argv):
    args = list(argv)
    repo = Path(__file__).resolve().parent.parent
    sister = default_sister(repo)
    targets = []

    # 支持 --repo / --sister 覆盖（回归测试要把目标指到合成样本）
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--repo" and i + 1 < len(args):
            repo = Path(args[i + 1]); i += 2
            sister = default_sister(repo)
            continue
        if a == "--sister" and i + 1 < len(args):
            sister = Path(args[i + 1]); i += 2
            continue
        if a.startswith("--"):
            i += 1
            continue
        targets.append(a)
        i += 1

    if sister is None:
        print("[FAIL] cannot locate sister repo")
        return 2

    if not targets:
        targets = ["references/batch-rewrite-safety.md",
                   "references/shared-proxy-service-pitfalls.md"]

    rc = 0
    for rel in targets:
        a, b = repo / rel, sister / rel
        if not a.exists():
            print("[SKIP] %s : not in this repo" % rel)
            continue
        if not b.exists():
            print("[FAIL] %s : MISSING in sister repo" % rel)
            rc = 1
            continue
        sa, sb = sha(a), sha(b)
        la = len(a.read_text(encoding="utf-8"))
        lb = len(b.read_text(encoding="utf-8"))
        state, diff = classify(a.read_text(encoding="utf-8"), b.read_text(encoding="utf-8"))
        if state == "identical":
            print("[OK  ] %-46s sha12=%s  %d chars" % (rel, sa, la))
        elif state == "perspective":
            print("[OK  ] %-46s sha12=%s/%s  %d chars  (perspective-wording only, NOT drift)"
                  % (rel, sa, sb, la))
        else:
            print("[FAIL] %-46s ours=%s(%d) sister=%s(%d)  delta=%+d  (REAL drift)"
                  % (rel, sa, la, sb, lb, la - lb))
            for ln in diff:
                print("      " + ln)
            rc = 1
    if rc:
        print("=> shared files DRIFTED -- sync them before finishing the round")
    else:
        print("=> shared files in sync")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
