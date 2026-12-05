"""Kansas: DCF's Caseload Detail Report PDFs, every archived edition."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from snap_panel.commands._util import print_records, report, stored_date
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.ks import fetch_ks

    print_records(fetch_ks())
    return 0


def editions(records) -> list:
    """One record per distinct archived file, oldest fetch first. A refetch that found the same
    bytes logs the earlier copy's path again, so paths, not log lines, name the editions."""
    by_path: dict[str, object] = {}
    for r in sorted(records, key=lambda r: (r.fetch_date, r.path)):
        by_path.setdefault(r.path, r)
    return list(by_path.values())


def parse(args: argparse.Namespace) -> int:
    from snap_panel.fetch.archive import read_log
    from snap_panel.fetch.ks import sfy_of
    from snap_panel.parse.ks import SOURCE_ID, parse_editions

    records = [r for r in read_log(RAW_DIR / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path and r.path.endswith(".pdf")]
    if not records:
        print("no archived ks report; run `snap-panel fetch ks`", file=sys.stderr)
        return 1
    files = [(sfy_of(Path(r.path).name), (REPO_ROOT / r.path).read_bytes(), stored_date(r), r.sha256) for r in editions(records)]
    rows, revised, layouts = parse_editions(files)
    by_layout: dict[str, int] = {}
    for layout in layouts.values():
        by_layout[layout] = by_layout.get(layout, 0) + 1
    print(f"ks: {len(files)} editions read, by layout {by_layout}", file=sys.stderr)
    if revised:
        print(f"ks: months whose archived editions differ (the newest is read): {revised}", file=sys.stderr)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("ks", help="Kansas: the DCF Reports & Policies page and each state fiscal year's Caseload Detail Report").set_defaults(func=fetch)
    parse_sub.add_parser("ks", help="Kansas: every archived edition, the newest copy of each month").set_defaults(func=parse)
