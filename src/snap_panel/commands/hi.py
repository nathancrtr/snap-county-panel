"""Hawaii: DHS BESSD's SNAP Monthly Participation summaries, every archived edition."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import print_records, report, stored_date
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.hi import fetch_hi

    print_records(fetch_hi())
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.commands.md import editions
    from snap_panel.fetch.archive import read_log
    from snap_panel.fetch.hi import LISTINGS, modified_dates
    from snap_panel.parse.hi import SOURCE_ID, Edition, parse_editions

    log = [r for r in read_log(RAW_DIR / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path]
    site_of = {url: site for site, url in LISTINGS.items()}
    listings = [(site_of[r.url], (REPO_ROOT / r.path).read_bytes()) for r in log if r.url in site_of]
    files = [r for r in log if r.url not in site_of]
    if not files:
        print("no archived hi summary; run `snap-panel fetch hi`", file=sys.stderr)
        return 1
    modified = modified_dates(listings)
    eds = []
    for r in editions(files):
        if r.url not in modified:
            print(f"hi: {r.path} is in no archived media listing, so when it was posted is unknown", file=sys.stderr)
            return 1
        eds.append(Edition(name=r.path.rsplit("/", 1)[-1], data=(REPO_ROOT / r.path).read_bytes(), posted=modified[r.url],
                           vintage=stored_date(r), sha256=r.sha256))
    rows, revised = parse_editions(eds)
    if revised:
        print(f"hi: months whose archived editions differ (the newest is read): {revised}", file=sys.stderr)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("hi", help="Hawaii: the BESSD media listings and every SNAP participation summary they list from SFY 2020").set_defaults(func=fetch)
    parse_sub.add_parser("hi", help="Hawaii: every archived summary, the newest copy of each month").set_defaults(func=parse)
