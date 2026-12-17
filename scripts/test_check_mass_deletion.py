#!/usr/bin/env python3
"""Regression tests for scripts/check_mass_deletion.py.

WHY THIS EXISTS
---------------
Per section 0.17 of the skill: a guard script that is used to find OTHER
people's breakage has UNVERIFIED judgement of its own.  It must be validated
with BOTH samples:

  * a healthy sample  -> expected exit 0  (otherwise the guard is CONSTANTLY RED
    => alarm fatigue => real failures get drowned out; section/trap 47)
  * a damaged sample  -> expected exit 1  (otherwise the guard is CONSTANTLY
    GREEN => it would never catch the real thing; section/trap 48)

Running only one sample proves nothing: only-the-healthy sample cannot detect
a FALSE GREEN, only-the-damaged sample cannot detect a CONSTANT RED.

CASES
-----
case1  healthy file, small edit      -> expect exit 0
case2  mass deletion, file intact    -> expect exit 1   (the 6th damage class)
case3  trap count shrank (no diff)   -> expect exit 1
case4  healthy, no changes at all    -> expect exit 0
case5  baseline mode: shrinkage      -> expect exit 1

NOTE: run via file path (the host's security policy blocks `python3 -c`).
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUARD = HERE / "check_mass_deletion.py"
PY = "/usr/bin/python3"

# A minimal but realistic shared-pitfalls file.
HEALTHY = """# shared pitfalls

> header note

---

## 陷阱 1：first trap

body of trap one

---

## 陷阱 2：second trap

body of trap two

---

## 陷阱 3：third trap

body of trap three
"""


def make_repo(tmp):
    """Build a throwaway git repo that looks like the KB repo."""
    repo = tmp / "repo"
    (repo / "references").mkdir(parents=True)
    (repo / "references/shared-proxy-service-pitfalls.md").write_text(
        HEALTHY, encoding="utf-8")
    env = dict(os.environ)
    env.update({
        "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
    })
    subprocess.run(["git", "init", "-q"], cwd=repo, env=env, check=True)
    subprocess.run(["git", "add", "-A"], cwd=repo, env=env, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, env=env, check=True)
    return repo


def run_guard(repo, extra=None):
    """Run the guard against the throwaway repo by faking the KB dir layout."""
    cmd = [PY, str(GUARD), "--kb", "inexbot", "--mode", "git"]
    if extra:
        cmd += extra
    env = dict(os.environ)
    # The guard resolves KB dirs from HOME; point HOME at a temp tree that
    # mirrors the repo so the real skill dirs are never touched.
    env["HOME"] = str(repo.parent)
    link = repo.parent / ".hermes/skills/productivity/inexbot-knowledge-base"
    link.parent.mkdir(parents=True, exist_ok=True)
    if not link.exists():
        link.symlink_to(repo)
    p = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return p.returncode, p.stdout + p.stderr


def case1_healthy_small_edit():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        repo = make_repo(tmp)
        f = repo / "references/shared-proxy-service-pitfalls.md"
        f.write_text(HEALTHY + "\n## 陷阱 4：fourth trap\n\nnew body\n",
                     encoding="utf-8")
        rc, out = run_guard(repo)
        return rc, out


def case2_mass_deletion():
    """The real 12-15 incident: append-one became rewrite-everything."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        repo = make_repo(tmp)
        f = repo / "references/shared-proxy-service-pitfalls.md"
        big = HEALTHY + ("\nfiller line\n" * 400)
        f.write_text(big, encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "big"],
                       check=True)
        # now the damage: keep only the header + one trap
        f.write_text("# shared pitfalls\n\n## 陷阱 1：first trap\n\nbody\n",
                     encoding="utf-8")
        rc, out = run_guard(repo)
        return rc, out


def case3_trap_count_shrank():
    """Traps disappear but the diff is small -- still a real loss."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        repo = make_repo(tmp)
        f = repo / "references/shared-proxy-service-pitfalls.md"
        f.write_text("# shared pitfalls\n\n## 陷阱 1：first trap\n\nbody\n",
                     encoding="utf-8")
        rc, out = run_guard(repo)
        return rc, out


def case4_no_change():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        repo = make_repo(tmp)
        rc, out = run_guard(repo)
        return rc, out


def case5_baseline_shrinkage():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        repo = make_repo(tmp)
        f = repo / "references/shared-proxy-service-pitfalls.md"
        env = dict(os.environ)
        env["HOME"] = str(repo.parent)
        link = repo.parent / ".hermes/skills/productivity/inexbot-knowledge-base"
        link.parent.mkdir(parents=True, exist_ok=True)
        if not link.exists():
            link.symlink_to(repo)

        base = repo / "baseline.json"
        subprocess.run(
            [PY, str(GUARD), "--kb", "inexbot", "--mode", "baseline",
             "--baseline", str(base), "--write-baseline"],
            capture_output=True, text=True, env=env, check=True)

        f.write_text(HEALTHY, encoding="utf-8")
        # shrink a lot
        f.write_text("# shared pitfalls\n", encoding="utf-8")
        p = subprocess.run(
            [PY, str(GUARD), "--kb", "inexbot", "--mode", "baseline",
             "--baseline", str(base)],
            capture_output=True, text=True, env=env)
        return p.returncode, p.stdout + p.stderr


CASES = [
    ("case1 healthy + small edit (expect exit 0)", case1_healthy_small_edit, 0),
    ("case2 mass deletion, file intact  (expect exit 1)", case2_mass_deletion, 1),
    ("case3 trap count shrank          (expect exit 1)", case3_trap_count_shrank, 1),
    ("case4 no changes at all          (expect exit 0)", case4_no_change, 0),
    ("case5 baseline mode shrinkage    (expect exit 1)", case5_baseline_shrinkage, 1),
]


def main():
    print("=== mass-deletion guard regression ===")
    ok = True
    for name, fn, expected in CASES:
        print("--- %s ---" % name)
        try:
            rc, out = fn()
        except Exception as e:  # noqa: BLE001
            print("EXCEPTION: %r" % e)
            ok = False
            continue
        verdict = "OK" if rc == expected else "MISMATCH"
        if rc != expected:
            ok = False
        print("exit: %d (expected %d)  [%s]" % (rc, expected, verdict))
        for line in out.strip().split("\n")[-8:]:
            print("    " + line)
    print()
    if ok:
        print("REGRESSION_OK")
        return 0
    print("REGRESSION_FAILED")
    return 1


if __name__ == "__main__":
    sys.exit(main())
