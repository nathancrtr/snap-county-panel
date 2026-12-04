"""Utah: the DWS public assistance workbook on Tableau Public."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import latest_file, print_records, report, stored_date, with_vintage
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.ut import fetch_ut

    print_records(fetch_ut(log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def vintage_before(rec):
    """The archived workbook stored before `rec`'s, or None: the copy a revision is measured against."""
    from snap_panel.fetch.archive import read_log
    from snap_panel.fetch.ut import WORKBOOK_URL

    earlier = [
        r for r in read_log(RAW_DIR / "fetch_log.jsonl")
        if r.source_id == rec.source_id and r.url == WORKBOOK_URL and r.stored and r.path and stored_date(r) < stored_date(rec)
    ]
    return earlier[-1] if earlier else None


def parse(args: argparse.Namespace) -> int:
    from snap_panel.fetch.ut import WORKBOOK_FILENAME
    from snap_panel.parse.ut import SOURCE_ID, parse_workbook, revisions

    rec = latest_file(SOURCE_ID, args.vintage, suffix=WORKBOOK_FILENAME)
    if rec is None:
        print("no archived ut workbook; run `snap-panel fetch ut`", file=sys.stderr)
        return 1
    rows = parse_workbook((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256)
    prior = vintage_before(rec)
    if prior is not None:
        older = parse_workbook((REPO_ROOT / prior.path).read_bytes(), vintage=stored_date(prior), raw_sha256=prior.sha256)
        revised = revisions(older, rows)
        months = sorted({month for _, month, _, _, _ in revised})
        print(f"ut: {len(revised)} cells in {len(months)} months differ from the workbook archived {stored_date(prior)}"
              + (f": {', '.join(months)}" if months else ""), file=sys.stderr)
        for unit, month, measure, was, now in revised[:20]:
            print(f"  {unit} {month} {measure}: {was} -> {now}", file=sys.stderr)
        if len(revised) > 20:
            print(f"  ... and {len(revised) - 20} more", file=sys.stderr)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("ut", help="Utah: the DWS public assistance workbook on Tableau Public, stored when its extract has changed, and the page that embeds it").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("ut", help="Utah: the newest archived workbook's SNAP rows, compared with the workbook before it")).set_defaults(func=parse)
