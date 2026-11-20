"""Montana: the DPHHS Public Assistance dashboard, through Tableau's session API."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import print_records, report, stored_date, with_vintage
from snap_panel.fetch.archive import read_log
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.mt import fetch_mt

    print_records(fetch_mt(log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def session_records(log, vintage: str | None) -> list:
    """The records of the last session archived on `vintage` (default the latest fetch date), in step order.

    A session begins at its startSession record; a fetch that failed part way
    leaves a short session, which parse refuses rather than mixing with another."""
    from snap_panel.fetch.mt import SOURCE_ID, START_URL, step_of

    recs = [r for r in log if r.source_id == SOURCE_ID and r.path]
    if vintage is None and recs:
        vintage = recs[-1].fetch_date
    sessions: list[list] = []
    for r in recs:
        if r.fetch_date != vintage:
            continue
        if r.url == START_URL:
            sessions.append([])
        elif sessions:
            sessions[-1].append(r)
    if not sessions:
        return []
    return sorted(sessions[-1], key=lambda r: int(step_of(r.url).get("step", "1")))


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.mt import SOURCE_ID, assemble, replay

    records = session_records(read_log(RAW_DIR / "fetch_log.jsonl"), args.vintage)
    if not records:
        print("no archived mt session; run `snap-panel fetch mt`", file=sys.stderr)
        return 1
    views = replay([((REPO_ROOT / r.path).read_bytes(), r.path, r.sha256) for r in records])
    rows = assemble(views, vintage=stored_date(records[0]))
    mismatched = sum(1 for r in rows if "component_mismatch" in r.flags)
    suppressed = sum(1 for r in rows if "suppressed" in r.flags)
    print(f"session of {len(records)} responses on {records[0].fetch_date}; State Totals differ from the county sum in {mismatched} month-measures; {suppressed} county values suppressed", file=sys.stderr)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("mt", help="Montana: one Tableau session of the DPHHS Public Assistance dashboard").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("mt", help="Montana dashboard session (persons, households, benefits by county)")).set_defaults(func=parse)
