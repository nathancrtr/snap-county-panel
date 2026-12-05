"""Vermont: DCF's 3SquaresVT report by county, its SharePoint version history and Wayback captures, every archived copy."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import print_records, report, stored_date
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.vt import fetch_vt

    print_records(fetch_vt(wayback=args.wayback, log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def parse(args: argparse.Namespace) -> int:
    # Not `files_in_vintage`: the captures are archived under their capture dates and the
    # versions and live file under the fetch date, and a weekly rerun logs one line (the live
    # file, unchanged) where the first fetch logged eleven (docs/sources/vt.md, Parser brief).
    # The whole log is read, one record per archived file; a partial fetch is the fetcher's to
    # refuse, which it does by raising on any failed DCF request.
    from snap_panel.commands.md import editions
    from snap_panel.fetch.archive import read_log
    from snap_panel.parse.vt import SOURCE_ID, Copy, created_in_note, parse_copies

    records = [r for r in read_log(RAW_DIR / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path and r.path.endswith(".pdf")]
    if not records:
        print("no archived vt report; run `snap-panel fetch vt --wayback`", file=sys.stderr)
        return 1
    # A copy ranks by when it was the current file (parse/vt.py, ranks): a version by the created
    # time its log note keeps from the feed, the live file by the fetch that stored it (editions
    # keeps the first line for each path).
    copies = []
    for r in editions(records):
        name = r.path.rsplit("/", 1)[-1]
        copies.append(Copy(name=name, data=(REPO_ROOT / r.path).read_bytes(), fetch_date=stored_date(r), sha256=r.sha256,
                           created=created_in_note(name, r.note), fetched_at=r.fetched_at))
    rows, revised = parse_copies(copies)
    if revised:
        print(f"vt: months whose archived copies differ (the newest is read): {revised}", file=sys.stderr)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    p = fetch_sub.add_parser("vt", help="Vermont: the 3SquaresVT county PDF (one month, overwritten in place) and the past versions SharePoint keeps")
    p.add_argument("--wayback", action="store_true", help="also archive the Wayback Machine's captures of the PDF")
    p.set_defaults(func=fetch)
    parse_sub.add_parser("vt", help="Vermont: every archived copy of the county report, the newest copy of each month").set_defaults(func=parse)
