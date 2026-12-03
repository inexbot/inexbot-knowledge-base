#!/usr/bin/env python3
"""SKILL.md 四问完整性校验 + 引用文件存在性检查。

背景（§陷阱 41 / §陷阱 53 / §0.14）：
  SKILL.md 有 100,000 字符硬上限，逼近上限时必须压缩历史快照行。
  「压完字符数降了」不是校验 —— 压错了会静默损坏文档。

四问：
  1. frontmatter 完整（name / description / version / last_verified）
  2. Markdown 表格行 0 处畸形（以 | 开头也以 | 结尾）
  3. reference 文件一个没删（快照文件数与基线一致）
  4. 正文引用的 reference 都真实存在（姊妹 KB 的交叉引用不算缺失）

用法：
  /usr/bin/python3 check_skill_md_integrity.py [--skill-dir PATH] [--baseline-snapshots N]

判据：看末尾的 SUMMARY 行 + 退出码
  exit 0 = 四问全过
  exit 1 = 有问题

⚠️ §陷阱 46 提醒：本脚本 2026-12-02 落盘时环境无 terminal，未能当场跑一次。
⇒ **2026-12-03 首次真跑**：四问框架正常，但发现**判据 bug**（§陷阱 47 家族）——
   正文里**举例说明用的占位符**（`references/x.md`、`references/xxx.md`）
   被当成真实引用 ⇒ **恒定 exit 1 的假红灯**。
   已修（新增 `_is_placeholder_ref()` 过滤占位符），并用「完好样本 exit 0」
   +「悬空引用样本 exit 1」双样本回归验证过。
   ⇒ 现已可作为可信守卫使用。

用法:
  /usr/bin/python3 check_skill_md_integrity.py [--skill-dir PATH] [--baseline-snapshots N]
"""
import argparse
import re
import sys
from pathlib import Path

DEFAULT_SKILL_DIR = Path.home() / ".hermes/skills/productivity/inexbot-knowledge-base"
SISTER_SKILL_DIR = Path.home() / ".hermes/skills/productivity/inexbot-open-knowledge-base"

FRONTMATTER_KEYS = ("name", "description", "version", "last_verified")


def parse_frontmatter(lines):
    """返回 (fm_dict, body_start_index)。没有 frontmatter 时返回 ({}, 0)。"""
    if not lines or lines[0].strip() != "---":
        return {}, 0
    fm = {}
    for i, ln in enumerate(lines[1:], start=1):
        if ln.strip() == "---":
            return fm, i + 1
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$", ln)
        if m:
            fm[m.group(1)] = m.group(2)
    return fm, 0


def check_frontmatter(fm):
    problems = []
    for k in FRONTMATTER_KEYS:
        if k not in fm or not fm[k].strip():
            problems.append("frontmatter 缺少或为空: %s" % k)
    return problems


def check_table_rows(lines):
    """表格行畸形：strip 后以 | 开头但不以 | 结尾（压行时最常见的损坏）。"""
    problems = []
    for i, ln in enumerate(lines, start=1):
        s = ln.strip()
        if s.startswith("|") and not s.endswith("|"):
            problems.append("第 %d 行：表格行以 | 开头但结尾缺 |" % i)
    return problems


def check_snapshots(refs_dir):
    """reference 快照文件计数（用于对比压缩前后的基线）。"""
    return len(list(refs_dir.glob("crawl-state-*.md")))


def _is_placeholder_ref(ref):
    """判断一个匹配到的引用是不是「文档里举例用的占位符」而非真实引用。

    §陷阱 47（2026-12-03 实测）：本脚本首版把正文里**举例说明用的占位符**
    （如 `references/x.md`、`references/xxx.md`，出现在「四问校验」自身的说明表里）
    当成真实引用 ⇒ **恒定 exit 1 的假红灯** ⇒ 告警疲劳 ⇒ 真故障被淹没。

    占位符形态有两种：
      ① basename 全是重复的 x（x.md / xx.md / xxx.md）
      ② 前缀重复拼接（references/references/x.md）—— §陷阱 26/40 家族
         的「路径拼接写错」示例，也是在正文里举例出现的
    """
    base = ref.rsplit("/", 1)[-1]
    if base[:-3].lower() and set(base[:-3].lower()) == {"x"}:
        return True
    if "references/references/" in ref:
        return True
    return False


def check_references(text, skill_dir, refs_dir):
    """正文引用的 reference 是否都存在。姊妹 KB 的交叉引用不算缺失。"""
    refs = sorted(set(re.findall(r"references/[A-Za-z0-9._\-]+\.md", text)))
    real_refs = [r for r in refs if not _is_placeholder_ref(r)]
    missing = []
    for r in real_refs:
        # ⚠️ 必须用 os.path.join 风格拼接，且 m 已自带 references/ 前缀
        #    —— 不要再拼一次 "references/"（否则变成 references/references/x.md）
        if (skill_dir / r).exists():
            continue
        name = r.split("/", 1)[1]
        if (SISTER_SKILL_DIR / "references" / name).exists():
            continue  # 姊妹 KB 的合法交叉引用
        missing.append(r)
    return real_refs, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill-dir", default=str(DEFAULT_SKILL_DIR))
    ap.add_argument("--baseline-snapshots", type=int, default=0,
                    help="压缩前的 crawl-state-*.md 数量；给了就做对比")
    args = ap.parse_args()

    skill_dir = Path(args.skill_dir)
    skill_md = skill_dir / "SKILL.md"
    refs_dir = skill_dir / "references"

    if not skill_md.exists():
        print("[FAIL] SKILL.md 不存在: %s" % skill_md)
        return 1

    text = skill_md.read_text(encoding="utf-8")
    lines = text.splitlines()

    all_problems = []

    # ① frontmatter
    fm, _ = parse_frontmatter(lines)
    p1 = check_frontmatter(fm)
    print("=== 1. frontmatter ===")
    print("  keys: %s" % sorted(fm.keys()))
    if p1:
        for x in p1:
            print("  [FAIL] %s" % x)
    else:
        print("  [OK] frontmatter 完整")
    all_problems += p1

    # ② 表格行畸形
    p2 = check_table_rows(lines)
    print("=== 2. 表格行形态 ===")
    if p2:
        for x in p2:
            print("  [FAIL] %s" % x)
    else:
        print("  [OK] 表格行 0 处畸形")
    all_problems += p2

    # ③ 快照文件数
    n_snap = check_snapshots(refs_dir) if refs_dir.exists() else 0
    print("=== 3. reference 快照文件数 ===")
    print("  crawl-state-*.md on disk: %d" % n_snap)
    if args.baseline_snapshots:
        if n_snap != args.baseline_snapshots:
            msg = "快照文件数与基线不一致：期望 %d，实际 %d" % (
                args.baseline_snapshots, n_snap)
            print("  [FAIL] %s" % msg)
            all_problems.append(msg)
        else:
            print("  [OK] 与基线一致（一个没删）")
    else:
        print("  note: 未给 --baseline-snapshots，跳过对比")

    # ④ 引用文件存在性
    refs, missing = check_references(text, skill_dir, refs_dir)
    print("=== 4. 被引用的 reference 文件 ===")
    print("  referenced: %d" % len(refs))
    if missing:
        for m in missing:
            print("  [FAIL] 不存在: %s" % m)
        all_problems.append("%d 个被引用的 reference 不存在" % len(missing))
    else:
        print("  [OK] 全部存在（含姊妹 KB 交叉引用）")

    # 体积
    print("=== 字符数 ===")
    print("  %d 字符（上限 100000，余量 %d）" % (len(text), 100000 - len(text)))
    if len(text) > 95000:
        print("  [WARN] 接近上限，建议按 §0.14 压缩历史快照行")
    if len(text) > 100000:
        print("  [FAIL] 已顶破 100,000 字符上限 —— skill_manage patch 会被直接拒")
        all_problems.append("SKILL.md 顶破 100,000 字符上限")

    print()
    print("=" * 60)
    if all_problems:
        print("SUMMARY: %d 项问题" % len(all_problems))
        for x in all_problems:
            print("  - %s" % x)
        return 1
    print("SUMMARY: 四问全过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
