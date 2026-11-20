"""Virginia: VDSS monthly SNAP participation workbooks, from the live page and the Wayback Machine."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from snap_panel.commands._util import print_records, report, stored_date
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.va import fetch_va, fetch_va_wayback

    log = lambda m: print(m, file=sys.stderr, flush=True)  # noqa: E731
    print_records(fetch_va(log=log))
    if args.wayback:
        print_records(fetch_va_wayback(log=log))
    return 0


def month_of_archived(name: str) -> str:
    """The month an archived workbook holds, from its archive name: `<YYYY-MM>_...` from the
    live page, `<timestamp>_<original name>` from the Wayback Machine."""
    from snap_panel.fetch.va import month_of

    if re.match(r"^\d{4}-\d{2}_", name):
        return name[:7]
    m = re.match(r"^\d{14}_(.+)$", name)
    month = month_of(m.group(1)) if m else None
    if month is None:
        raise ValueError(f"archived Virginia file {name!r} names no month")
    return month


def newest_per_month(records) -> tuple[dict[str, object], list[str]]:
    """month -> the record seen most recently for it, and the months whose copies differ in bytes."""
    by_month: dict[str, list] = {}
    for r in records:
        by_month.setdefault(month_of_archived(Path(r.path).name), []).append(r)
    newest = {m: max(rs, key=lambda r: (r.fetch_date, r.path)) for m, rs in by_month.items()}
    revised = sorted(m for m, rs in by_month.items() if len({r.sha256 for r in rs}) > 1)
    return newest, revised


def parse(args: argparse.Namespace) -> int:
    from snap_panel.fetch.archive import read_log
    from snap_panel.parse.va import SOURCE_ID, parse_files

    records = [r for r in read_log(RAW_DIR / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path and r.path.endswith(".xls")]
    if not records:
        print("no archived va workbook; run `snap-panel fetch va`", file=sys.stderr)
        return 1
    newest, revised = newest_per_month(records)
    if revised:
        print(f"va: months whose archived copies differ (the newest is read): {revised}", file=sys.stderr)
    files = [(m, (REPO_ROOT / r.path).read_bytes(), stored_date(r), r.sha256) for m, r in newest.items()]
    return report(SOURCE_ID, parse_files(files))


def register(fetch_sub, parse_sub) -> None:
    f = fetch_sub.add_parser("va", help="Virginia: the VDSS SNAP participation reports page and every monthly workbook it links (about three years)")
    f.add_argument("--wayback", action="store_true", help="also archive the old site's Wayback captures from 2023 on (the months the page no longer holds)")
    f.set_defaults(func=fetch)
    parse_sub.add_parser("va", help="Virginia: every archived workbook, the newest copy of each month").set_defaults(func=parse)
