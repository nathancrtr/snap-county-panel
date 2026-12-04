"""Massachusetts: DTA's monthly caseload-by-ZIP-code workbooks, every archived month."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from snap_panel.commands._util import print_records, report, stored_date
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.ma import fetch_ma

    print_records(fetch_ma(log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def month_of_archived(name: str) -> str:
    """The month an archived workbook holds, from its archive name, `<YYYY-MM>_<served name>`."""
    if not re.match(r"^\d{4}-(0[1-9]|1[0-2])_", name):
        raise ValueError(f"archived Massachusetts file {name!r} names no month")
    return name[:7]


def newest_per_month(records) -> tuple[dict[str, object], list[str]]:
    """month -> the record seen most recently for it, and the months whose copies differ in bytes."""
    by_month: dict[str, list] = {}
    for r in records:
        by_month.setdefault(month_of_archived(Path(r.path).name), []).append(r)
    newest = {m: max(rs, key=lambda r: (r.fetch_date, r.fetched_at)) for m, rs in by_month.items()}
    revised = sorted(m for m, rs in by_month.items() if len({r.sha256 for r in rs}) > 1)
    return newest, revised


def parse(args: argparse.Namespace) -> int:
    from snap_panel.fetch.archive import read_log
    from snap_panel.parse.ma import SOURCE_ID, parse_files

    records = [r for r in read_log(RAW_DIR / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path and r.path.endswith(".xlsx")]
    if not records:
        print("no archived ma workbook; run `snap-panel fetch ma`", file=sys.stderr)
        return 1
    newest, revised = newest_per_month(records)
    if revised:
        print(f"ma: months whose archived copies differ (the newest is read): {revised}", file=sys.stderr)
    files = [(m, (REPO_ROOT / r.path).read_bytes(), stored_date(r), r.sha256) for m, r in newest.items()]
    return report(SOURCE_ID, parse_files(files))


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("ma", help="Massachusetts: DTA's caseload-by-ZIP-code list page and every monthly workbook it links from January 2023 on").set_defaults(func=fetch)
    parse_sub.add_parser("ma", help="Massachusetts: every archived workbook, the newest copy of each month").set_defaults(func=parse)
