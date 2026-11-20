"""Pennsylvania: data.pa.gov SNAP individuals and dollars dataset."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import latest_file, print_records, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.pa import fetch_pa

    print_records(fetch_pa())
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.pa import SOURCE_ID, parse_csv

    rec = latest_file(SOURCE_ID, args.vintage, suffix=".csv")
    if rec is None:
        print("no archived pa CSV; run `snap-panel fetch pa`", file=sys.stderr)
        return 1
    rows = parse_csv((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("pa", help="Pennsylvania data.pa.gov SNAP individuals and dollars dataset").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("pa", help="Pennsylvania SNAP individuals and dollars CSV")).set_defaults(func=parse)
