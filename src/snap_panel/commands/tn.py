"""Tennessee: DHS monthly SNAP participation reports (PDF and workbook)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from snap_panel.commands._util import files_in_vintage, latest_file, print_records, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.tn import fetch_tn

    print_records(fetch_tn())
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.tn import SOURCE_ID, parse_reports

    latest = latest_file(SOURCE_ID, args.vintage, suffix=".xlsx")
    if latest is None:
        print("no archived tn workbook; run `snap-panel fetch tn`", file=sys.stderr)
        return 1
    reports = []
    for rec in files_in_vintage(SOURCE_ID, latest.fetch_date, ".xlsx", allow_fewer=args.allow_fewer).values():
        # fetch.tn names each file <YYYY-MM>.xlsx after the report month.
        reports.append((Path(rec.path).stem, (REPO_ROOT / rec.path).read_bytes(), stored_date(rec), rec.sha256))
    rows, revisions = parse_reports(reports)
    print(revisions.summary())
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("tn", help="Tennessee DHS monthly SNAP participation reports").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("tn", help="Tennessee monthly SNAP participation workbooks")).set_defaults(func=parse)
