#!/usr/bin/env python3
"""Guard against the 6th damage class: MASS DELETION with the file still present.

WHAT IT CATCHES
----------------
On 2026-12-15 a script that meant to "append one trap" to
references/shared-proxy-service-pitfalls.md instead REWROTE the whole file:

    git diff --stat  ->  40 insertions(+), 3,471 deletions(-)
    3,538 lines / 60 traps  ->  107 lines / 3 traps

The file still existed, was still valid Markdown, still had well-formed
sections, and every existing guard stayed GREEN:

    check_skill_md_integrity.py (4 questions)  -> PASS  (file exists, tables ok)
    check_snapshot_index_coverage.py (5th)     -> PASS  (snapshot rows intact)
    check_duplicate_blocks.py                  -> PASS  (absence != duplication)
    check_shared_pitfalls_structure.py         -> PASS  (3 whole sections = self-consistent)

WHY `git status --short` IS NOT ENOUGH
--------------------------------------
It only says "dirty".  It cannot say "badly damaged".  The 12-15 leak sat in
the working tree for a FULL DAY with 3,471 deletions and nobody noticed.

=> The judgement must be on the SCALE of the diff:
       changed lines >> expected change  =>  READ THE DIFF BEFORE COMMITTING.

MODES
-----
--git        compare the working tree against git HEAD (default)
             catches the leak BEFORE it is committed
--baseline   compare against a recorded baseline file
             catches it even outside a git repo
--write-baseline  record the current state as the baseline

EXIT CODES
----------
0 = OK (no suspicious scale)
1 = FAIL (suspicious mass deletion)
2 = error (missing file / bad usage)

NOTE: run via file path (the host's security policy blocks `python3 -c`).
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
KB_DIRS = {
    "inexbot": HOME / ".hermes/skills/productivity/inexbot-knowledge-base",
    "inexbot-open": HOME / ".hermes/skills/productivity/inexbot-open-knowledge-base",
}

# The shared file is the one that has been damaged in the wild.
DEFAULT_TARGET = "references/shared-proxy-service-pitfalls.md"

# A deletion ratio above this, with a non-trivial absolute deletion count,
# means "this is not a normal edit".
DELETE_RATIO_THRESHOLD = 0.10
MIN_ABSOLUTE_DELETIONS = 200


def run_git(repo, args):
    return subprocess.run(
        ["git", "-C", str(repo)] + args,
        capture_output=True, text=True, check=False,
    )


def diff_numstat(repo, rel_path):
    """Return (added, deleted) for the working tree vs HEAD."""
    r = run_git(repo, ["diff", "--numstat", "--", rel_path])
    if r.returncode != 0:
        return None
    out = r.stdout.strip()
    if not out:
        return (0, 0)
    # format: <added>\t<deleted>\t<path>
    parts = out.split("\n")[-1].split("\t")
    if len(parts) < 2:
        return (0, 0)
    try:
        added, deleted = int(parts[0]), int(parts[1])
    except ValueError:
        return (0, 0)
    return (added, deleted)


def count_units(text):
    """Count comparable units: numbered '## 陷阱 N' headings + total lines."""
    traps = len(re.findall(r"^## 陷阱 \d+", text, re.M))
    lines = len(text.split("\n"))
    return {"traps": traps, "lines": lines, "chars": len(text)}


def read_file(p):
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--kb", default="inexbot", choices=sorted(KB_DIRS))
    ap.add_argument("--target", default=DEFAULT_TARGET)
    ap.add_argument("--mode", default="git", choices=["git", "baseline"])
    ap.add_argument("--baseline", default=None,
                    help="baseline json path (default: <target>.massdel-baseline.json)")
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    repo = KB_DIRS[args.kb]
    target = repo / args.target
    if not target.exists():
        print("[FAIL] target not found: %s" % target)
        return 2

    current = read_file(target)
    if current is None:
        print("[FAIL] cannot read %s" % target)
        return 2
    cur_units = count_units(current)

    baseline_path = Path(args.baseline) if args.baseline else \
        target.with_suffix(target.suffix + ".massdel-baseline.json")

    # ---------------- write baseline ----------------
    if args.write_baseline:
        payload = {
            "target": args.target,
            "kb": args.kb,
            "units": cur_units,
            "sha256": hashlib.sha256(current.encode("utf-8")).hexdigest(),
        }
        baseline_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                                 encoding="utf-8")
        print("[OK] baseline written: %s" % baseline_path)
        print("     units=%s" % cur_units)
        return 0

    # ---------------- git mode ----------------
    if args.mode == "git":
        nd = diff_numstat(repo, args.target)
        if nd is None:
            print("[FAIL] git diff failed for %s" % args.target)
            return 2
        added, deleted = nd

        # HEAD copy of the target (what the committed baseline looks like)
        r = run_git(repo, ["show", "HEAD:%s" % args.target])
        head_text = r.stdout if r.returncode == 0 else None
        head_units = count_units(head_text) if head_text is not None else None

        total_changed = added + deleted
        print("=== mass-deletion guard -- %s (%s) ===" % (args.kb, args.target))
        print("working tree vs HEAD : +%d / -%d lines" % (added, deleted))
        print("working tree units   : %s" % cur_units)
        if head_units:
            print("HEAD units           : %s" % head_units)

        failures = []

        # (a) scale check on the diff itself
        if deleted >= MIN_ABSOLUTE_DELETIONS:
            ratio = deleted / max(total_changed, 1)
            if ratio >= DELETE_RATIO_THRESHOLD:
                failures.append(
                    "MASS DELETION in working tree: -%d / +%d lines "
                    "(%.1f%% deletions) >= threshold (%d lines, %.0f%%)"
                    % (deleted, added, ratio * 100,
                       MIN_ABSOLUTE_DELETIONS, DELETE_RATIO_THRESHOLD * 100))

        # (b) unit shrinkage: the file lost traps / lines versus HEAD
        if head_units:
            if head_units["traps"] > 0:
                lost_traps = head_units["traps"] - cur_units["traps"]
                if lost_traps > 0:
                    failures.append(
                        "TRAP COUNT SHRANK: %d -> %d (lost %d numbered sections)"
                        % (head_units["traps"], cur_units["traps"], lost_traps))
            lost_lines = head_units["lines"] - cur_units["lines"]
            if lost_lines > MIN_ABSOLUTE_DELETIONS:
                failures.append(
                    "LINE COUNT SHRANK: %d -> %d (lost %d lines)"
                    % (head_units["lines"], cur_units["lines"], lost_lines))

        if failures:
            print()
            for f in failures:
                print("[FAIL] %s" % f)
            print()
            print("=> This is the 6th damage class (mass deletion, file still present).")
            print("   Every other guard stays GREEN here -- do NOT trust them.")
            print()
            print("   RECOVERY (see references/crawl-state-2026-12-16.md section 2.4):")
            print("     1. cp the damaged file to /tmp  -- the new content you meant")
            print("        to add usually survives ONLY in the damaged copy")
            print("     2. git checkout -- <file>       -- restore from HEAD")
            print("     3. redo the edit with a guarded script (see")
            print("        references/batch-rewrite-safety.md): assert no existing")
            print("        trap numbers lost, no duplicates, no body lines lost,")
            print("        out.encode('utf-8') passes; write atomically")
            print("     4. re-run the structure + duplicate-block guards")
            if args.json:
                print(json.dumps({"failures": failures, "head": head_units,
                                  "current": cur_units}, ensure_ascii=False))
            return 1

        print()
        print("=> PASS: no suspicious deletion scale.")
        return 0

    # ---------------- baseline mode ----------------
    if not baseline_path.exists():
        print("[FAIL] baseline not found: %s" % baseline_path)
        print("       run with --write-baseline first")
        return 2
    try:
        payload = json.loads(baseline_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print("[FAIL] cannot parse baseline: %s" % e)
        return 2

    base_units = payload.get("units", {})
    print("=== mass-deletion guard -- %s (%s) ===" % (args.kb, args.target))
    print("baseline units : %s" % base_units)
    print("current  units : %s" % cur_units)

    failures = []
    for key, minimum in (("traps", 1), ("lines", MIN_ABSOLUTE_DELETIONS)):
        b = base_units.get(key)
        c = cur_units.get(key)
        if b is None or c is None:
            continue
        if key == "traps" and c < b:
            failures.append("TRAP COUNT SHRANK: %d -> %d" % (b, c))
        if key == "lines" and (b - c) > minimum:
            failures.append("LINE COUNT SHRANK: %d -> %d (lost %d lines)"
                            % (b, c, b - c))

    if failures:
        for f in failures:
            print("[FAIL] %s" % f)
        return 1
    print()
    print("=> PASS: no shrinkage versus baseline.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
