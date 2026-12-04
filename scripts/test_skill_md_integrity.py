"""check_skill_md_integrity.py 双样本回归测试（§陷阱 47/48：恒红与恒绿同样无用）。

case1 完好样本（占位符 + 真实引用） -> 期望 exit 0
case2 悬空引用样本（真实缺失的 reference） -> 期望 exit 1
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SRC = Path.home() / ".hermes/skills/productivity/inexbot-knowledge-base"
SCRIPT = SRC / "scripts/check_skill_md_integrity.py"
WORK = Path("/tmp/integrity_regress")


def build_case(case_name, dangling):
    d = WORK / case_name
    if d.exists():
        shutil.rmtree(d)
    (d / "references").mkdir(parents=True)
    (d / "scripts").mkdir(parents=True)
    # 复制脚本
    shutil.copy(SCRIPT, d / "scripts/check_skill_md_integrity.py")
    # frontmatter + 一个占位符引用 + 一个真实引用 + 可选的悬空引用
    body = [
        "---",
        "name: sample",
        "description: sample",
        "version: 1.0.0",
        "last_verified: 2026-12-03",
        "---",
        "",
        "See `references/x.md` and `references/xxx.md` as placeholders.",
        "",
        "| a | b |",
        "|---|---|",
        "| real | `references/real-one.md` |",
    ]
    if dangling:
        body.append("")
        body.append("Also see `references/definitely-missing-file.md`.")
    (d / "SKILL.md").write_text("\n".join(body) + "\n", encoding="utf-8")
    (d / "references" / "real-one.md").write_text("ok\n", encoding="utf-8")
    return d


def run(d):
    r = subprocess.run(
        [sys.executable, str(d / "scripts/check_skill_md_integrity.py"), "--skill-dir", str(d)],
        capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


failures = []
for case, dangling, expect in (("case1_good", False, 0), ("case2_dangling", True, 1)):
    d = build_case(case, dangling)
    code, out = run(d)
    summary = [l for l in out.splitlines() if l.startswith("SUMMARY")]
    print("=== %s -> exit %d (expect %d) ===" % (case, code, expect))
    print("  " + (summary[0] if summary else "<no SUMMARY line>"))
    for l in out.splitlines():
        if "[FAIL]" in l:
            print("  " + l.strip())
    if code != expect:
        failures.append("%s: exit %d != expected %d" % (case, code, expect))

print()
if failures:
    print("REGRESSION_FAIL:", failures)
    sys.exit(1)
print("REGRESSION_OK: case1 exit0 + case2 exit1 均为预期")
