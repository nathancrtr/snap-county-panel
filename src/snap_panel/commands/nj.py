"""New Jersey: DFD Current Program Statistics PDFs."""

from __future__ import annotations

import argparse
import sys

from pathlib import Path

from snap_panel.commands._util import files_in_vintage, latest_file, print_records, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.nj import fetch_nj

    print_records(fetch_nj(log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.nj import FIRST_MONTH, SOURCE_ID, parse_pdf

    latest = latest_file(SOURCE_ID, args.vintage, suffix=".pdf")
    if latest is None:
        print("no archived nj PDF; run `snap-panel fetch nj`", file=sys.stderr)
        return 1
    rows = []
    for rec in files_in_vintage(SOURCE_ID, latest.fetch_date, ".pdf", allow_fewer=args.allow_fewer).values():
        # fetch.nj names each file <YYYY-MM>_<original name> from the index page's year heading and link text.
        label = Path(rec.path).name[:7]
        if label < FIRST_MONTH:
            continue
        rows += parse_pdf((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256, expected_month=label)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("nj", help="New Jersey DFD Current Program Statistics PDFs").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("nj", help="New Jersey Current Program Statistics PDFs")).set_defaults(func=parse)
