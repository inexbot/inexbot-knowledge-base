#!/usr/bin/python3
"""Index field-distribution reconciliation (KB index hygiene).

WHY (2026-11-29, shared pitfalls trap 51):
    `refresh_drift.py` rebuilds index.json from raw/ cache. Its rebuild path was
    NOT source-aligned with `crawler.py`'s incremental path -- it omitted
    `page["url_suffix"]`, so `build_search_index()`'s `page.get("url_suffix",
    ".html")` always fell back to the default. Result: the 15 directory pages'
    "/index.html" suffix was SILENTLY DROPPED => directory-page citation links
    404, while THREE surface checks stayed green:
        - verify_kb.py              -> PASS (it does not check field distribution)
        - check_crawl_state.py      -> HEALTHY (entry count unchanged)
        - check_citation_links.py   -> random sample of 60 all 200
          (directory pages are only ~2.7% of the CJK pool => rarely sampled;
           only the FORCED-IN directory-page sample catches it)

    Already fixed in refresh_drift.py (commit aa0297d), but the same class of
    bug can recur for any field. This probe makes the check cheap and
    mechanical: reconcile FIELD DISTRIBUTIONS, not just entry counts.

USAGE:
    /usr/bin/python3 scripts/check_index_field_dist.py
    /usr/bin/python3 scripts/check_index_field_dist.py --kb inexbot-open
    /usr/bin/python3 scripts/check_index_field_dist.py --expect-dir-pages 15

EXIT CODES:
    0 = all reconciled
    1 = a distribution does NOT match the expectation (real regression)
    2 = index/sitemap unreadable (environmental problem)
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

HOME = Path.home()
KB_ROOTS = {
    "inexbot": HOME / ".hermes/kb/inexbot",
    "inexbot-open": HOME / ".hermes/kb/inexbot-open",
}
SITEMAP_URLS = {
    "inexbot": "https://doc.inexbot.com/sitemap.xml",
    "inexbot-open": "https://open.inexbot.com/sitemap.xml",
}

# Directory pages = sitemap <loc> entries whose URL ends with "/".
# For these the correct suffix is "/index.html" (not ".html").
EXPECTED_DIR_PAGES = {
    "inexbot": 15,
    "inexbot-open": None,   # upstream still uses bare-path routing -> no suffix field
}


def count_sitemap_dir_pages(base_url: str) -> int:
    """Count zh <loc> entries ending with "/" (directory pages)."""
    import urllib.request
    req = urllib.request.Request(base_url, headers={"User-Agent": "kb-hygiene-probe"})
    with urllib.request.urlopen(req, timeout=30) as r:
        xml = r.read().decode("utf-8", "replace")
    from html import unescape
    locs = [unescape(u) for u in re.findall(r"<loc>([^<]+)</loc>", xml)]
    zh = [u for u in locs if "/zh/" in u]
    return sum(1 for u in zh if u.rstrip().endswith("/"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kb", default="inexbot", choices=sorted(KB_ROOTS))
    ap.add_argument("--expect-dir-pages", type=int, default=None,
                    help="override the expected number of '/index.html' entries")
    ap.add_argument("--no-network", action="store_true",
                    help="skip the live sitemap cross-check (use the hardcoded baseline)")
    args = ap.parse_args()

    kb = args.kb
    root = KB_ROOTS[kb]
    idx_f = root / "index.json"

    if not idx_f.exists():
        print(f"[FAIL] index not found: {idx_f}")
        return 2

    index = json.loads(idx_f.read_text(encoding="utf-8"))
    dist = Counter(v.get("url_suffix", "<none>") for v in index.values())
    n_entries = len(index)
    md_files = len(list((root / "md").glob("*.md"))) if (root / "md").is_dir() else -1
    raw_files = len(list((root / "raw").glob("*.html"))) if (root / "raw").is_dir() else -1

    print("=" * 70)
    print(f"index field-distribution reconciliation -- {kb}")
    print("=" * 70)
    print(f"index entries   : {n_entries}")
    print(f"md / raw files  : {md_files} / {raw_files}")
    print(f"url_suffix dist : {dict(dist)}")

    problems = []

    # 1) entry count vs md/raw count (classic reconciliation)
    if md_files >= 0 and md_files != n_entries:
        problems.append(f"md file count {md_files} != index entries {n_entries}")
    if raw_files >= 0 and raw_files != n_entries:
        problems.append(f"raw file count {raw_files} != index entries {n_entries}")

    # 2) url_suffix distribution
    #
    # The authoritative expectation is the LIVE upstream sitemap count of
    # directory pages. A hardcoded constant goes stale the moment upstream
    # adds or removes a section (2026-12-29: 15 -> 22) and the probe then
    # reports a FAIL that is really just a stale baseline. Section 0.30:
    # fix the criterion, not the data.
    hardcoded = EXPECTED_DIR_PAGES.get(kb)
    live_dir = None
    if "--no-network" not in sys.argv:
        try:
            live_dir = count_sitemap_dir_pages(SITEMAP_URLS[kb])
            print(f"sitemap dir pages (live)         : {live_dir}")
        except Exception as e:
            print(f"sitemap cross-check skipped: {e}")

    if args.expect_dir_pages is not None:
        expected_dir = args.expect_dir_pages
        basis = "--expect-dir-pages (explicit)"
    elif live_dir is not None:
        expected_dir = live_dir
        basis = "live upstream sitemap (authoritative)"
    else:
        expected_dir = hardcoded
        basis = "hardcoded baseline (sitemap unreachable)"

    if hardcoded is not None and live_dir is not None and hardcoded != live_dir:
        print(f"note: hardcoded baseline {hardcoded} != live sitemap {live_dir} "
              f"-- upstream section count changed; using the live value")

    if expected_dir is not None:
        got_dir = dist.get("/index.html", 0)
        got_html = dist.get(".html", 0)
        print(f"expected dir pages ('/index.html'): {expected_dir}   got: {got_dir}"
              f"   [basis: {basis}]")
        if got_dir != expected_dir:
            problems.append(
                f"url_suffix: expected {expected_dir} '/index.html' entries, "
                f"got {got_dir}  (dist={dict(dist)})"
            )
        # nothing else should be carrying a suffix we do not know about
        unknown = {k: v for k, v in dist.items() if k not in (".html", "/index.html")}
        if unknown:
            problems.append(f"unexpected url_suffix values: {unknown}")
        if got_dir + got_html != n_entries:
            problems.append(
                f"suffix coverage: {got_dir} + {got_html} != {n_entries} entries"
            )
    else:
        print("expected dir pages: (not asserted for this KB)")

    # 3) live cross-check: only meaningful when the expectation did NOT come
    #    from the live sitemap itself.
    if live_dir is not None and expected_dir is not None and live_dir != expected_dir:
        problems.append(
            f"sitemap reports {live_dir} directory pages but "
            f"index expects {expected_dir} -- upstream may have added/removed a section"
        )

    print("-" * 70)
    if problems:
        print(f"[FAIL] {len(problems)} problem(s):")
        for p in problems:
            print(f"  - {p}")
        print()
        print("If url_suffix is wrong, the likely cause is a rebuild script that")
        print("omits page['url_suffix'] -- see shared pitfalls trap 51.")
        print("Fix: take the suffix from meta['suffix_map'] on BOTH the raw path")
        print("and the md-fallback path (same source as crawler.py).")
        return 1

    print("[OK] field distributions reconciled.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
