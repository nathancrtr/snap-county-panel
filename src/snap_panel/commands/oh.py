"""Ohio: PAMS Caseload Summary Report PDFs."""

from __future__ import annotations

import argparse
import sys

from pathlib import Path

from snap_panel.commands._util import files_in_vintage, latest_file, print_records, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.oh import fetch_oh

    print_records(fetch_oh())
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.oh import SOURCE_ID, parse_pdf

    latest = latest_file(SOURCE_ID, args.vintage, suffix=".pdf")
    if latest is None:
        print("no archived oh PDF; run `snap-panel fetch oh`", file=sys.stderr)
        return 1
    rows = []
    for rec in files_in_vintage(SOURCE_ID, latest.fetch_date, ".pdf", allow_fewer=args.allow_fewer).values():
        # fetch.oh names each file <YYYY-MM>_<original name> from the report list's Date column.
        rows += parse_pdf((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256, expected_month=Path(rec.path).name[:7])
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("oh", help="Ohio PAMS Caseload Summary Report PDFs").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("oh", help="Ohio PAMS Caseload Summary Report PDFs")).set_defaults(func=parse)
