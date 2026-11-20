"""Florida: DCF ESS Caseload workbook."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import latest_file, print_records, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.fl import fetch_fl

    print_records(fetch_fl())
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.fl import SOURCE_ID, parse_workbook

    rec = latest_file(SOURCE_ID, args.vintage, suffix=".xlsx")
    if rec is None:
        print("no archived fl workbook; run `snap-panel fetch fl`", file=sys.stderr)
        return 1
    rows = parse_workbook((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256, label=rec.path)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("fl", help="Florida DCF ESS Caseload workbook").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("fl", help="Florida DCF ESS Caseload workbook")).set_defaults(func=parse)
