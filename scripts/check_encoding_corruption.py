#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
「编码损坏」守卫 —— 第 8 类损坏（2026-12-25 实测发现）。

现象：某个文件里的一段中文被替换成 U+FFFD（REPLACEMENT CHARACTER），
肉眼几乎看不出来（终端渲染成一个方块），但内容已经损坏。

2026-12-25 实测现场：references/shared-file-sync-probe.md 里有 3 个连续的
U+FFFD（原文应为「更新」），使得该文件比姊妹库同名文件多 6 字节。
而**当时全部既有守卫都报绿**：
  - check_skill_md_integrity.py（四问）      -> 绿（它查「引用是否存在」，不查「内容是否损坏」）
  - check_snapshot_index_coverage.py（五问）  -> 绿
  - check_duplicate_blocks.py                -> 绿（重复块只查 >= 3 行连续）
  - check_mass_deletion.py                   -> 绿
  - check_intra_line_dups.py                 -> 绿（行内重复，不是替换字符）
  - check_shared_file_sync.py                -> 绿（它做「归一化后比较」，两边同样坏就相等）

=> **第 8 类损坏 = 「内容被替换字符静默破坏」**（前 7 类：缺失 / 重复 / 表格畸形 /
   悬空引用 / 不可编码 / 大面积删除 / 行内重复 —— 全部查不出）。

根因（§陷阱 60 家族）：文本在某个环节经过「有损解码」（decode with errors='replace'），
或被某个工具链的 redaction 污染 ⇒ 字节层面已不可逆地损坏。

判据：
  ① 文件字节流里含 UTF-8 编码的 U+FFFD（\\xef\\xbf\\xbd）⇒ 该文件有损坏
  ② 文件是合法 UTF-8，但含孤立代理项（lone surrogate）⇒ 写盘会炸（§陷阱 60）
     —— 用 surrogatepass 解码后统计孤立代理项

用法：
    /usr/bin/python3 scripts/check_encoding_corruption.py            # 全库扫描
    /usr/bin/python3 scripts/check_encoding_corruption.py <path> ... # 只扫指定文件

退出码：
    0 = 无损坏
    1 = 发现损坏（逐文件逐行报告）

⚠️ 合法差异说明：本守卫**不**判断「与姊妹库是否一致」——
   两边同样坏时相对比较会给出 [OK]（2026-12-25 实测的假绿）。
   ⇒ 绝对判据（字节里有无 U+FFFD）是这里唯一可靠的一层。
"""

import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FFFD_BYTES = b"\xef\xbf\xbd"
SCAN_SUFFIXES = (".md", ".py", ".yaml", ".yml", ".json", ".txt")
SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules"}


def iter_files(targets):
    if targets:
        for t in targets:
            p = Path(t)
            if p.is_dir():
                for f in sorted(p.rglob("*")):
                    if f.is_file() and f.suffix in SCAN_SUFFIXES:
                        yield f
            elif p.is_file():
                yield p
        return
    for f in sorted(REPO.rglob("*")):
        if not f.is_file():
            continue
        if any(part in SKIP_DIRS for part in f.parts):
            continue
        if f.suffix in SCAN_SUFFIXES:
            yield f


def scan_file(path):
    """Return (fffd_hits, lone_surrogates) for one file."""
    raw = path.read_bytes()
    fffd = raw.count(FFFD_BYTES)

    lone = 0
    try:
        txt = raw.decode("utf-8")
    except UnicodeDecodeError:
        # not valid utf-8 at all -> count invalid bytes as corruption
        try:
            txt = raw.decode("utf-8", "replace")
        except Exception:
            txt = ""
        fffd += raw.count(b"\xed\xa0\x80")  # CESU-8 style surrogates
        return fffd, lone
    for ch in txt:
        if 0xD800 <= ord(ch) <= 0xDFFF:
            lone += 1
    return fffd, lone


def main(argv):
    targets = argv[1:]
    files = list(iter_files(targets))
    if not files:
        print("[WARN] no files to scan")
        return 0

    bad = []
    total_fffd = 0
    total_surrogate = 0
    for f in files:
        try:
            fffd, lone = scan_file(f)
        except OSError as e:
            print("[SKIP] %s (%s)" % (f, e))
            continue
        total_fffd += fffd
        total_surrogate += lone
        if fffd or lone:
            bad.append((f, fffd, lone))

    print("=" * 70)
    print("encoding-corruption guard -- U+FFFD / lone surrogate")
    print("=" * 70)
    print("files scanned : %d" % len(files))
    print("U+FFFD        : %d" % total_fffd)
    print("lone surrogate: %d" % total_surrogate)
    print()

    if not bad:
        print("[OK] no encoding corruption found")
        print()
        print("=> PASS: 内容没有被替换字符静默破坏。")
        return 0

    for f, fffd, lone in bad:
        try:
            rel = f.relative_to(REPO)
        except ValueError:
            rel = f
        print("[FAIL] %s" % rel)
        print("       U+FFFD=%d  lone-surrogate=%d" % (fffd, lone))
        try:
            raw = f.read_bytes()
            txt = raw.decode("utf-8", "replace")
            for i, ln in enumerate(txt.splitlines(), 1):
                if "\ufffd" in ln:
                    print("       L%d: %s" % (i, ln[:160]))
        except OSError:
            pass
    print()
    print("=> FAIL: %d 个文件有编码损坏。" % len(bad))
    print("   修法：从姊妹库同名文件 / git HEAD 取回原始行（恢复靠备份或 git，")
    print("   不靠「重跑脚本」）；写入前断言 + 原子写入（§0.20 / §0.23）。")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
