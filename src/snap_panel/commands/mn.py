"""Minnesota: DHS SNAP yearly workbooks, discovered from a landing page saved by hand."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import files_in_vintage, latest_file, print_records, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.mn import fetch_mn

    print_records(fetch_mn(urls=args.url or None))
    return 0


def import_(args: argparse.Namespace) -> int:
    from snap_panel.fetch.importer import ImportError_, import_folder
    from snap_panel.fetch.mn import SOURCE_ID, check_import, url_for_import

    try:
        records = import_folder(SOURCE_ID, url_for=url_for_import, check=check_import, log=lambda m: print(m, file=sys.stderr))
    except (ImportError_, ValueError) as e:
        print(f"import mn: {e}; nothing was archived", file=sys.stderr)
        return 1
    if not records:
        print("nothing in data/import/mn/; save the DHS landing page there from a browser", file=sys.stderr)
        return 1
    print_records(records)
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.mn import SOURCE_ID, parse_archived

    latest = latest_file(SOURCE_ID, args.vintage, suffix=".xlsx")
    if latest is None:
        print("no archived mn workbook; run `snap-panel fetch mn`", file=sys.stderr)
        return 1
    rows = []
    for rec in files_in_vintage(SOURCE_ID, latest.fetch_date, ".xlsx", allow_fewer=args.allow_fewer).values():
        rows += parse_archived(REPO_ROOT / rec.path, vintage=stored_date(rec), raw_sha256=rec.sha256)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub, import_sub=None) -> None:
    f = fetch_sub.add_parser("mn", help="Minnesota DHS SNAP yearly workbooks, from the newest archived landing page")
    f.add_argument("--url", action="append", help="archive this workbook URL instead of reading the landing page (repeatable)")
    f.set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("mn", help="Minnesota DHS SNAP yearly workbooks")).set_defaults(func=parse)
    if import_sub is not None:
        import_sub.add_parser("mn", help="the DHS landing page (or a workbook) saved into data/import/mn/").set_defaults(func=import_)
