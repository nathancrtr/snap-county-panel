"""Oregon: ODHS SNAP dashboard (named or_ because `or` is a keyword)."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import latest_file, print_records, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.or_ import fetch_or

    print_records(fetch_or())
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.or_ import SOURCE_ID, parse_dashboard
    from snap_panel.parse.common import write_mechanism

    latest = latest_file(SOURCE_ID, args.vintage, suffix="_dashboard.html")
    if latest is None:
        print("no archived or dashboard; run `snap-panel fetch or`", file=sys.stderr)
        return 1
    rows, mechanism = parse_dashboard((REPO_ROOT / latest.path).read_text(encoding="utf-8"), vintage=stored_date(latest), raw_sha256=latest.sha256, source_name=latest.path)
    out = write_mechanism(SOURCE_ID, mechanism)
    print(f"{len(mechanism)} mechanism rows -> {out}")
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("or", help="Oregon ODHS SNAP dashboard").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("or", help="Oregon ODHS SNAP dashboard")).set_defaults(func=parse)
