"""Maryland: DHS's fiscal-year statistical report PDFs, every archived edition."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from snap_panel.commands._util import print_records, report, stored_date
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.md import fetch_md

    print_records(fetch_md())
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
    from snap_panel.fetch.md import sfy_of, through_month
    from snap_panel.parse.md import SOURCE_ID, parse_editions

    records = [r for r in read_log(RAW_DIR / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path and r.path.endswith(".pdf")]
    if not records:
        print("no archived md report; run `snap-panel fetch md`", file=sys.stderr)
        return 1
    files = [(sfy_of(Path(r.path).name), through_month(Path(r.path).name), (REPO_ROOT / r.path).read_bytes(), stored_date(r), r.sha256)
             for r in editions(records)]
    rows, revised = parse_editions(files)
    if revised:
        print(f"md: months whose archived editions differ (the newest is read): {revised}", file=sys.stderr)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("md", help="Maryland: the DHS statistical reports folder and each state fiscal year's report").set_defaults(func=fetch)
    parse_sub.add_parser("md", help="Maryland: every archived edition, the newest copy of each month").set_defaults(func=parse)
