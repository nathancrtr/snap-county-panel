"""Louisiana: LDH SNAP program statistics PDFs, one set per state fiscal year."""

from __future__ import annotations

import argparse
import sys

from pathlib import Path

from snap_panel.commands._util import files_in_vintage, latest_file, print_records, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.la import fetch_la

    print_records(fetch_la())
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.la import SOURCE_ID, ReportFile, parse_sfy, read_pages, report_kind

    latest = latest_file(SOURCE_ID, args.vintage, suffix=".pdf")
    if latest is None:
        print("no archived la PDF; run `snap-panel fetch la`", file=sys.stderr)
        return 1
    by_sfy: dict[int, dict] = {}
    for rec in files_in_vintage(SOURCE_ID, latest.fetch_date, ".pdf", allow_fewer=args.allow_fewer).values():
        sfy, kind = report_kind(Path(rec.path).name)
        by_sfy.setdefault(sfy, {})[kind] = ReportFile(read_pages((REPO_ROOT / rec.path).read_bytes()), stored_date(rec), rec.sha256)
    rows = []
    for sfy, files in sorted(by_sfy.items()):
        rows += parse_sfy(files, sfy=sfy)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("la", help="Louisiana LDH SNAP program statistics PDFs").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("la", help="Louisiana LDH SNAP program statistics PDFs")).set_defaults(func=parse)
