"""New York: data.ny.gov caseload dataset."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import latest_file, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.ny import fetch_ny

    for rec in fetch_ny():
        print(f"{rec.status} {rec.source_id:24} {rec.bytes:>10} {rec.sha256[:12]} {'stored' if rec.stored else 'unchanged'}")
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.ny import SOURCE_ID, parse_csv

    rec = latest_file(SOURCE_ID, args.vintage, suffix=".csv")
    if rec is None:
        print("no archived ny CSV; run `snap-panel fetch ny`", file=sys.stderr)
        return 1
    rows = parse_csv((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("ny", help="New York data.ny.gov caseload dataset").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("ny", help="New York caseload CSV")).set_defaults(func=parse)
