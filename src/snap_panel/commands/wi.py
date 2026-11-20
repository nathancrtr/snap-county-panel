"""Wisconsin: DHS FoodShare yearly workbooks (recipients, assistance groups, benefits)."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import files_in_vintage, latest_file, print_records, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.wi import fetch_wi

    print_records(fetch_wi())
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.wi import SOURCE_ID, parse_archived

    latest = latest_file(SOURCE_ID, args.vintage, suffix=(".xls", ".xlsx"))
    if latest is None:
        print("no archived wi workbook; run `snap-panel fetch wi`", file=sys.stderr)
        return 1
    rows = []
    for suffix in (".xls", ".xlsx"):
        for rec in files_in_vintage(SOURCE_ID, latest.fetch_date, suffix, allow_fewer=args.allow_fewer).values():
            rows += parse_archived(REPO_ROOT / rec.path, vintage=stored_date(rec), raw_sha256=rec.sha256)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("wi", help="Wisconsin DHS FoodShare yearly workbooks").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("wi", help="Wisconsin DHS FoodShare yearly workbooks")).set_defaults(func=parse)
