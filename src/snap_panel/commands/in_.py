"""Indiana: DFR Monthly Management Report PDFs (named in_ because `in` is a keyword)."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from snap_panel.commands._util import print_records, report, stored_date
from snap_panel.fetch.archive import read_log
from snap_panel.paths import RAW_DIR, REPO_ROOT

# fetch.wayback names a capture <YYYYMMDDhhmmss>_<original name>; live files keep the original name.
_WAYBACK_PREFIX = re.compile(r"^\d{14}_")
_COUNTY_FILE = re.compile(r"^MMR-(.+)-en-us\.pdf$")


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.in_ import fetch_in

    print_records(fetch_in(wayback=args.wayback, log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def expected_unit(path: str) -> str:
    """The cover name an archived file's name implies: "<County> County" or "Statewide"."""
    name = _WAYBACK_PREFIX.sub("", Path(path).name)
    if "statewide" in name.lower():
        return "Statewide"
    m = _COUNTY_FILE.match(name)
    if not m:
        raise ValueError(f"{path}: neither a county nor a statewide report name")
    return f"{m.group(1)} County"


def archived_reports(source_id: str) -> list:
    """The earliest fetch-log record of each distinct PDF archived for the source.

    Every distinct file is one report month, so the parser reads the whole
    archive rather than one fetch date. A file's earliest record (the capture
    date, for a Wayback copy) is its vintage."""
    first = {}
    for rec in read_log(RAW_DIR / "fetch_log.jsonl"):
        if rec.source_id != source_id or not rec.path or not rec.path.endswith(".pdf"):
            continue
        if rec.sha256 not in first or rec.fetch_date < first[rec.sha256].fetch_date:
            first[rec.sha256] = rec
    return sorted(first.values(), key=lambda r: (r.fetch_date, r.path))


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.in_ import SOURCE_ID, read_report, select_rows

    recs = archived_reports(SOURCE_ID)
    if not recs:
        print("no archived in PDF; run `snap-panel fetch in`", file=sys.stderr)
        return 1
    reports = [
        read_report((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256, where=rec.path, expected_unit=expected_unit(rec.path))
        for rec in recs
    ]
    rows, disagreements = select_rows(reports)
    print(f"{len(reports)} distinct reports; {len(disagreements)} cells printed differently by two reports", file=sys.stderr)
    for d in disagreements:
        print(f"  {d}", file=sys.stderr)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    f = fetch_sub.add_parser("in", help="Indiana DFR Monthly Management Report PDFs")
    f.add_argument("--wayback", action="store_true", help="also archive Wayback captures of the county files")
    f.set_defaults(func=fetch)
    parse_sub.add_parser("in", help="every archived Indiana Monthly Management Report").set_defaults(func=parse)
