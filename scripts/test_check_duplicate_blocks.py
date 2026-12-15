#!/usr/bin/env python3
"""Regression test for dup_block_scan.py -- double-sample (S0.17).

case1: intact file      -> expect NO duplicated block (exit 0)
case2: damaged file     -> expect a duplicated block to be reported (exit 1)
Both must behave as expected, otherwise REGRESSION_FAIL.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

SCAN = str(Path(__file__).resolve().parent / "check_duplicate_blocks.py")

INTACT = """# Title

## Section A
This paragraph carries enough characters to count as substantive content.
A second line of prose that is also long enough to be considered substantive.

## Section B
Another paragraph with a reasonable amount of text inside of it here.
Yet another line of prose of a similar length to the ones above it.
"""

DAMAGED = """# Title

## Section A
This paragraph carries enough characters to count as substantive content.
A second line of prose that is also long enough to be considered substantive.

## Section B
Another paragraph with a reasonable amount of text inside of it here.
Yet another line of prose of a similar length to the ones above it.

## Section A
This paragraph carries enough characters to count as substantive content.
A second line of prose that is also long enough to be considered substantive.
"""

BOILERPLATE = """# Title

## Trap 1
Some unique prose for the first trap that is long enough to be substantive.
### 判据 / 修法
| 项 | 内容 |
|---|---|
| A | B |

## Trap 2
Different prose for the second trap, also long enough to be substantive here.
### 判据 / 修法
| 项 | 内容 |
|---|---|
| A | B |
"""

QUOTED_FENCE = """# Title

## Section A
Some prose that is long enough to be considered substantive content here.
> ```bash
> /usr/bin/python3 scripts/check_reload_timer.py
> ```
More prose after the quoted fence that is long enough to count as content.

## Section B
Different prose for the second section, also long enough to be substantive.
> ```bash
> /usr/bin/python3 scripts/check_reload_timer.py
> ```
More prose after the quoted fence that is long enough to count as content.
"""

with tempfile.TemporaryDirectory() as d:
    p1 = Path(d) / "intact.md"
    p2 = Path(d) / "damaged.md"
    p3 = Path(d) / "boilerplate.md"
    p4 = Path(d) / "quoted_fence.md"
    p1.write_text(INTACT, encoding="utf-8")
    p2.write_text(DAMAGED, encoding="utf-8")
    p3.write_text(BOILERPLATE, encoding="utf-8")
    p4.write_text(QUOTED_FENCE, encoding="utf-8")

    r1 = subprocess.run([sys.executable, SCAN, str(p1)], capture_output=True, text=True)
    r2 = subprocess.run([sys.executable, SCAN, str(p2)], capture_output=True, text=True)
    r3 = subprocess.run([sys.executable, SCAN, str(p3)], capture_output=True, text=True)
    r4 = subprocess.run([sys.executable, SCAN, str(p4)], capture_output=True, text=True)

    print("--- case1 (intact, expect exit 0) ---")
    print(r1.stdout.strip())
    print("exit:", r1.returncode)
    print("--- case2 (damaged, expect exit 1) ---")
    print(r2.stdout.strip())
    print("exit:", r2.returncode)
    print("--- case3 (repeated boilerplate heading, expect exit 0) ---")
    print(r3.stdout.strip())
    print("exit:", r3.returncode)
    print("--- case4 (repeated command inside a QUOTED fence, expect exit 0) ---")
    print(r4.stdout.strip())
    print("exit:", r4.returncode)

    ok = True
    if r1.returncode != 0:
        print("FAIL: intact sample should exit 0"); ok = False
    if r2.returncode != 1:
        print("FAIL: damaged sample should exit 1"); ok = False
    if "duplicated block" not in r2.stdout:
        print("FAIL: damaged sample not reported"); ok = False
    if r3.returncode != 0:
        print("FAIL: boilerplate-heading sample should exit 0 (false positive)"); ok = False
    if r4.returncode != 0:
        print("FAIL: quoted-fence sample should exit 0 (false positive)"); ok = False

    print("REGRESSION_OK" if ok else "REGRESSION_FAIL")
    sys.exit(0 if ok else 1)
