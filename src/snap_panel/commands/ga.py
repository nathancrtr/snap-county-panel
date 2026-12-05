"""Georgia: the DHS Office of Family Independence Power BI report's SNAP table."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import print_records, report, stored_date
from snap_panel.fetch.archive import read_log
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.ga import fetch_ga

    print_records(fetch_ga(log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def table_record(log, vintage: str | None):
    """The archived table response to parse: the latest capture's, or the one fetched on `vintage`."""
    from snap_panel.fetch.ga import SOURCE_ID, TABLE_URL

    recs = [r for r in log if r.source_id == SOURCE_ID and r.path and r.url == TABLE_URL and (vintage is None or r.fetch_date == vintage)]
    return recs[-1] if recs else None


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.ga import SOURCE_ID, parse as parse_table

    rec = table_record(read_log(RAW_DIR / "fetch_log.jsonl"), args.vintage)
    if rec is None:
        print("no archived ga table; run `snap-panel fetch ga`", file=sys.stderr)
        return 1
    # The parse prints what two checks find, or that they found none: months that repeat the month before in many
    # counties, and months outside the named pairs whose dollars do not fit the per-household figure.
    rows = parse_table((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256, label=rec.path, log=print)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("ga", help="Georgia: the DHS Power BI report's SNAP county table, the page and definition it was found through, "
                                    "stored when the table changed").set_defaults(func=fetch)
    p = parse_sub.add_parser("ga", help="Georgia county households and issuance, from the latest archived capture")
    p.add_argument("--vintage", help="fetch date YYYY-MM-DD; default latest")
    p.set_defaults(func=parse)
