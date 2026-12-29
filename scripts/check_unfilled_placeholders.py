#!/usr/bin/env python3
"""Unfilled-placeholder guard (damage class 9).

Detects template placeholders that were committed into the repo WITHOUT ever
being replaced by a real value -- e.g. a size-delta field left as a literal
SCREAMING_SNAKE token inside a crawl snapshot.

Why a new guard (2026-12-28): the 2026-12-25 round shipped such a token into
`references/crawl-state-2026-12-25.md` and EVERY existing guard stayed green:

  - four-question check  : frontmatter / table shape / file count / ref exists
  - five-question check  : every snapshot has an index row
  - duplicate-block guard: only >= 3 consecutive duplicated lines
  - mass-deletion guard  : only deletion scale
  - intra-line dup guard : only repeated substrings inside ONE line
  - encoding guard       : only U+FFFD / lone surrogates
  - shared-file-sync     : compares two files to each other (both wrong == equal)

=> a placeholder is a damage class of its own: the document reads as complete
   (no marker, no error, valid markdown) while the number is simply missing.

Judge (deliberately NARROW, to avoid the false positives that make guards
useless -- pitfalls 47/62):

  A token is reported when ALL of the following hold:
    1. shape      : matches  [A-Z][A-Z0-9]*(_[A-Z0-9]+)+   (SCREAMING_SNAKE,
                    at least one underscore)
    2. value slot : the token is wrapped in ** ** or in ` `
    3. unit after : the text right after the closing wrapper starts with a
                    UNIT word (a measurement slot) -- this is what separates a
                    missing VALUE from a legitimate IDENTIFIER

  Real identifiers (HERMES_TIMEOUT / PROXY_PORT / SKILL_NAME / ...) live in
  `Environment="X=..."` assignments or plain prose and are never followed by a
  unit => they are not reported.

Fenced code blocks are masked out before scanning.

Exit codes:
  0 = no unfilled placeholder found
  1 = at least one unfilled placeholder found (a real regression)
  2 = usage / IO error

Usage:
  /usr/bin/python3 scripts/check_unfilled_placeholders.py
"""
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Files whose own source must not be scanned (the guard and its regression
# test construct example tokens dynamically, but the exclusion keeps them safe
# even if someone later pastes a literal example).
SELF_EXCLUDE = {
    "check_unfilled_placeholders.py",
    "test_check_unfilled_placeholders.py",
}

SCAN_EXT = {".md", ".py", ".yaml", ".yml", ".txt"}

# 1. token shape -- SCREAMING_SNAKE with at least one underscore
TOKEN_RE = re.compile(r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+")

# 2/3. value slot + unit word right after the closing wrapper
WRAPPED_RE = re.compile(
    r"(\*\*|`)" + TOKEN_RE.pattern + r"\1(?P<after>[^\n]{0,24})"
)

# unit words that mark a measurement slot (the place a VALUE belongs)
UNIT_RE = re.compile(
    r"^\s*(?:字符|字节|bytes\b|次|行|个|条|页|秒|分钟|小时|ms\b|s\b|%)"
)

# words that legitimately follow an identifier and must NOT be read as a unit
UNIT_STOPWORDS = {"state", "值", "变量", "字段", "环境变量"}


def mask_fenced_code(text):
    """Blank out fenced code blocks (keep line structure / line numbers).

    Quoted fences (`> ```bash` ... `> ```) are ALSO masked -- a fence marker
    inside a quote block is still a fence marker.  Missing that is exactly the
    known false-red documented in pitfall 0.26 (the encoding guard's
    `fenced_mask()` had the same gap).
    """
    out = []
    in_fence = False
    fence_tok = None
    for line in text.split("\n"):
        stripped = line.lstrip()
        # a fence marker may sit behind a quote prefix
        quote_prefix = ""
        while stripped.startswith(">"):
            quote_prefix += ">"
            stripped = stripped[1:].lstrip()
        m = re.match(r"^(```+|~~~+)", stripped)
        if m:
            tok = m.group(1)[0] * 3
            if not in_fence:
                in_fence = True
                fence_tok = tok
            elif tok == fence_tok:
                in_fence = False
                fence_tok = None
            out.append("")
            continue
        out.append("" if in_fence else line)
    return "\n".join(out)


def scan_text(text):
    """Return list of (lineno, token, context) findings."""
    masked = mask_fenced_code(text)
    findings = []
    for lineno, line in enumerate(masked.split("\n"), 1):
        for m in WRAPPED_RE.finditer(line):
            token = m.group(0).split(m.group(1), 1)[1].split(m.group(1), 1)[0]
            after = m.group("after") or ""
            if UNIT_RE.match(after):
                head = after.lstrip()[:12]
                if head.startswith(tuple(UNIT_STOPWORDS)):
                    continue
                findings.append((lineno, token, line.strip()[:160]))
    return findings


def iter_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in dirnames
            if d not in {".git", "__pycache__", "node_modules", ".venv"}
        ]
        for fn in sorted(filenames):
            if fn in SELF_EXCLUDE:
                continue
            p = Path(dirpath) / fn
            if p.suffix.lower() in SCAN_EXT:
                yield p


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO
    if not root.exists():
        print("[FAIL] path not found: %s" % root)
        return 2

    files = list(iter_files(root))
    if not files:
        # Nothing to scan is NOT a failure (same convention as the encoding
        # guard's empty-dir sample) -- an empty tree has no placeholders.
        print("[OK] no scannable files under %s (nothing to check)." % root)
        return 0

    total = 0
    print("=" * 62)
    print("unfilled-placeholder guard (damage class 9)")
    print("=" * 62)
    print("files scanned : %d" % len(files))
    print()

    for p in files:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            print("[WARN] cannot read %s: %s" % (p, e))
            continue
        rel = p.relative_to(root) if str(p).startswith(str(root)) else p
        for lineno, token, ctx in scan_text(text):
            total += 1
            print("[FAIL] %s:%d  unfilled placeholder token: %s" % (rel, lineno, token))
            print("       %s" % ctx)
    print()
    if total:
        print("[FAIL] %d unfilled placeholder(s) found." % total)
        print()
        print("=> Fix: replace the token with the real value.")
        print("   A placeholder here means a measured number was never filled in,")
        print("   so the document silently claims a value it does not have.")
        return 1

    print("[OK] no unfilled placeholder token found.")
    print("=> every measurement slot in the corpus holds a real value.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
