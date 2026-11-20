"""Michigan: MDHHS Green Book PDFs (Table 24, FAP)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from snap_panel.commands._util import files_in_vintage, latest_file, print_records, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.mi import fetch_mi

    print_records(fetch_mi())
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.mi import SOURCE_ID, parse_pdf

    latest = latest_file(SOURCE_ID, args.vintage, suffix=".pdf")
    if latest is None:
        print("no archived mi PDF; run `snap-panel fetch mi`", file=sys.stderr)
        return 1
    rows = []
    for rec in sorted(files_in_vintage(SOURCE_ID, latest.fetch_date, ".pdf", allow_fewer=args.allow_fewer).values(), key=lambda r: Path(r.path).name):
        # fetch.mi names each file <YYYY-MM>_<original name> from the search result's title.
        # name=: a ParseError names the archive path and the page.
        rows += parse_pdf(REPO_ROOT / rec.path, vintage=stored_date(rec), raw_sha256=rec.sha256, expected_month=Path(rec.path).name[:7], name=rec.path)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("mi", help="Michigan MDHHS Green Book PDFs").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("mi", help="Michigan Green Book PDFs (Table 24, FAP)")).set_defaults(func=parse)
