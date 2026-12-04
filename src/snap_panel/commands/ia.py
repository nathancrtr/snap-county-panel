"""Iowa: HHS's Food Assistance table on the state data hub (dataset 956)."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import latest_file, print_records, report, stored_date, with_vintage
from snap_panel.fetch.archive import read_log
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.ia import fetch_ia

    print_records(fetch_ia(log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def metadata_for(zip_rec, log):
    """The metadata line the fetch that archived `zip_rec` logged: the last one before it in the log."""
    from snap_panel.fetch.ia import METADATA_URL, SOURCE_ID

    found = None
    for r in log:
        if r == zip_rec:
            return found
        if r.source_id == SOURCE_ID and r.url == METADATA_URL and r.path:
            found = r
    return None


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.ia import SOURCE_ID, parse_zip

    rec = latest_file(SOURCE_ID, args.vintage, suffix=".zip")
    if rec is None:
        print("no archived ia zip" + (f" fetched on {args.vintage}" if args.vintage else "") + "; run `snap-panel fetch ia`", file=sys.stderr)
        return 1
    meta = metadata_for(rec, read_log(RAW_DIR / "fetch_log.jsonl"))
    if meta is None:
        print(f"no metadata was logged with {rec.path}; `snap-panel fetch ia` archives both", file=sys.stderr)
        return 1
    rows = parse_zip((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256, meta=(REPO_ROOT / meta.path).read_bytes())
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("ia", help="Iowa: the data hub's Food Assistance table (a zip of one CSV) and its metadata; the zip is stored when the table has changed").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("ia", help="Iowa Food Assistance by month and county, October 2019 on")).set_defaults(func=parse)
