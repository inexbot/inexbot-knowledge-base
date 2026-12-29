#!/usr/bin/env python3
"""Regression test for the unfilled-placeholder guard (damage class 9).

Per pitfalls 0.17 / 47 / 48 / 62 the guard must be validated on BOTH
directions and at THREE layers:

  layer 1  syntax   : the module imports and runs without raising
  layer 2  behaviour: clean sample -> exit 0 ; corrupted sample -> exit 1
  layer 3  semantics: the RULE DESCRIBED must equal the RULE IMPLEMENTED
           (a guard whose own rule is inverted still passes layers 1+2)

All example tokens are constructed dynamically so that the repository never
contains a literal unfilled placeholder (which would make the guard red on
itself -- the exact trap documented for the encoding guard).

Usage:
  /usr/bin/python3 scripts/test_check_unfilled_placeholders.py
"""
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUARD = HERE / "check_unfilled_placeholders.py"

# Build the example token dynamically -- never write it literally.
TOK = "_".join(["SKILL", "SIZE", "DELTA"])
UNIT_ZH = "字符"          # characters
WRAP = "**"


def run_guard(root):
    proc = subprocess.run(
        [sys.executable, str(GUARD), str(root)],
        capture_output=True, text=True,
    )
    return proc.returncode, proc.stdout + proc.stderr


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main():
    failures = []

    # ---------------- layer 1: syntax / import ----------------
    spec = importlib.util.spec_from_file_location("cup", GUARD)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["cup"] = mod
    try:
        spec.loader.exec_module(mod)
    except Exception as e:  # noqa: BLE001
        print("[FAIL] layer1: guard failed to import: %r" % (e,))
        return 1
    print("[OK]  layer 1: guard imports cleanly")

    # ---------------- layer 3: semantics of the RULE ----------------
    # The documented rule has three conjuncts.  Assert each one individually
    # so that an inverted implementation cannot pass.
    semantics = [
        ("token shape must require an underscore",
         "abc %s def" % TOK, False),
        ("value slot must require a wrapper",
         "plain %s %s" % (TOK, UNIT_ZH), False),
        ("value slot must require a measurement unit after it",
         "%s%s%s prose follows" % (WRAP, TOK, WRAP), False),
        ("a wrapper + unit IS a finding",
         "net %s%s%s %s" % (WRAP, TOK, WRAP, UNIT_ZH), True),
        ("a backtick slot + unit IS a finding",
         "net `%s` %s" % (TOK, UNIT_ZH), True),
        ("a legitimate identifier in an assignment is NOT a finding",
         'Environment="%s=1800"' % TOK, False),
        ("a legitimate identifier in prose is NOT a finding",
         "the %s value must be set" % TOK, False),
        ("a fenced code block is masked out",
         "```bash\nexport %s=%s\n```" % (TOK, UNIT_ZH), False),
        ("a QUOTED fenced code block is masked out too",
         "> ```bash\n> export %s=%s\n> ```" % (TOK, UNIT_ZH), False),
    ]
    for name, text, expect in semantics:
        got = bool(mod.scan_text(text))
        ok = (got == expect)
        print("[%s]  layer 3: %s" % ("OK" if ok else "FAIL", name))
        if not ok:
            failures.append("layer3: %s (expected finding=%s, got %s)"
                            % (name, expect, got))
    if failures:
        print("\nREGRESSION_FAILED")
        for f in failures:
            print("  - %s" % f)
        return 1

    # ---------------- layer 2: behaviour, both directions ----------------
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)

        # clean sample -> expect exit 0
        clean = root / "clean"
        write(clean / "a.md",
              "# Title\n\n"
              "The index row was compressed by %s %s.\n"
              'Environment="%s=1800"\n'
              "\n"
              "```bash\n"
              "export %s=%s\n"
              "```\n" % (TOK, UNIT_ZH, TOK, TOK, UNIT_ZH))
        rc, out = run_guard(clean)
        ok = (rc == 0)
        print("[%s]  layer 2: clean sample -> exit 0 (got %d)" % ("OK" if ok else "FAIL", rc))
        if not ok:
            failures.append("layer2: clean sample should exit 0, got %d\n%s" % (rc, out))

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)

        # corrupted sample -> expect exit 1
        bad = root / "bad"
        write(bad / "crawl-state.md",
              "# Snapshot\n\n"
              "- index row compressed => net %s%s%s %s\n"
              % (WRAP, TOK, WRAP, UNIT_ZH))
        rc, out = run_guard(bad)
        ok = (rc == 1)
        print("[%s]  layer 2: corrupted sample -> exit 1 (got %d)" % ("OK" if ok else "FAIL", rc))
        if not ok:
            failures.append("layer2: corrupted sample should exit 1, got %d\n%s" % (rc, out))
        else:
            ok2 = TOK in out
            print("[%s]  layer 2: corrupted sample reports the token"
                  % ("OK" if ok2 else "FAIL"))
            if not ok2:
                failures.append("layer2: corrupted sample did not report the token\n%s" % out)

    with tempfile.TemporaryDirectory() as td:
        # empty dir -> exit 0 (not a false red)
        rc, out = run_guard(Path(td))
        ok = (rc == 0)
        print("[%s]  layer 2: empty dir -> exit 0 (got %d)" % ("OK" if ok else "FAIL", rc))
        if not ok:
            failures.append("layer2: empty dir should exit 0, got %d\n%s" % (rc, out))

    print()
    if failures:
        print("REGRESSION_FAILED")
        for f in failures:
            print("  - %s" % f)
        return 1

    print("REGRESSION_OK (3 layers: syntax / behaviour both directions / semantics)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
