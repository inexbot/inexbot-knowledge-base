#!/usr/bin/python3
"""Regression test for check_index_field_dist.py (2-layer: behaviour both ways).

Per section 0.17: a guard's own criterion is unverified code. A "fix" that
makes the probe always-green is just as dangerous as a恒红 probe (trap 47).

We assert:
  layer 1 (behaviour, clean sample)  -> exit 0, and it prints the live basis
  layer 2 (behaviour, broken sample) -> exit 1  (suffix distribution wrong)
  layer 3 (semantics)                -> the live sitemap is the authoritative
                                        expectation; the hardcoded constant is
                                        only a fallback (not asserted when a
                                        live value is available)

Usage: /usr/bin/python3 scripts/test_check_index_field_dist.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROBE = HERE / "check_index_field_dist.py"
KB_ROOT = Path.home() / ".hermes/kb/inexbot"


def build_sample(tmp: Path, n_dir: int, n_html: int) -> Path:
    """Create a fake KB root with a given url_suffix distribution.

    The probe resolves KB_ROOTS from HOME, i.e. $HOME/.hermes/kb/<kb>,
    so the fake tree must live at exactly that layout.
    """
    root = tmp / ".hermes" / "kb" / "inexbot"
    (root / "md").mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    index = {}
    for i in range(n_dir):
        index["/zh/dir%d" % i] = {"title": "d%d" % i, "url_suffix": "/index.html"}
    for i in range(n_html):
        index["/zh/page%d" % i] = {"title": "p%d" % i, "url_suffix": ".html"}
    (root / "index.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    for i in range(n_dir + n_html):
        (root / "md" / ("f%d.md" % i)).write_text("x", encoding="utf-8")
        (root / "raw" / ("f%d.html" % i)).write_text("x", encoding="utf-8")
    return root


def run_probe(kb_root: Path, extra_args):
    """Run the probe against a temp KB root by pointing HOME at a fake tree."""
    env = dict(os.environ)
    env["HOME"] = str(kb_root.parent.parent.parent)
    cmd = [sys.executable, str(PROBE), "--kb", "inexbot", "--no-network"] + extra_args
    p = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return p.returncode, p.stdout + p.stderr


def main() -> int:
    failures = []

    # ---- layer 1: clean sample -> exit 0 -------------------------------
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        root = build_sample(tmp, n_dir=22, n_html=582)
        rc, out = run_probe(root, ["--expect-dir-pages", "22"])
        if rc != 0:
            failures.append("layer 1: clean sample expected exit 0, got %d\n%s" % (rc, out))
        else:
            print("[OK]  layer 1: clean sample -> exit 0")

    # ---- layer 2: broken sample -> exit 1 ------------------------------
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        root = build_sample(tmp, n_dir=10, n_html=594)
        rc, out = run_probe(root, ["--expect-dir-pages", "22"])
        if rc != 1:
            failures.append("layer 2: broken sample expected exit 1, got %d\n%s" % (rc, out))
        else:
            print("[OK]  layer 2: broken sample (wrong suffix dist) -> exit 1")

    # ---- layer 3: semantics -------------------------------------------
    # The live sitemap must be the authoritative expectation. A stale
    # hardcoded baseline must NOT be able to fail an index that agrees with
    # the live upstream.
    src = PROBE.read_text(encoding="utf-8")
    if "expected_dir = live_dir" not in src:
        failures.append("layer 3: probe does not prefer the live sitemap value")
    else:
        print("[OK]  layer 3: live sitemap is the authoritative expectation")

    # The stale-baseline case must still be *reported* (as a note), not crash.
    if "hardcoded baseline" not in src:
        failures.append("layer 3: probe does not report a stale hardcoded baseline")
    else:
        print("[OK]  layer 3: stale hardcoded baseline is surfaced as a note")

    if failures:
        print("\nREGRESSION_FAILED")
        for f in failures:
            print("  - " + f)
        return 1

    print("\nREGRESSION_OK (behaviour both directions + semantics)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
