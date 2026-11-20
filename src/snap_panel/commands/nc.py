"""North Carolina: DSS caseload and ABAWD workbooks and weekly timeliness reports."""

from __future__ import annotations

import argparse
import sys

import datetime as dt
import re
from pathlib import Path

from snap_panel.commands._util import files_in_vintage, print_records, report, stored_date, with_vintage
from snap_panel.fetch.archive import read_log
from snap_panel.paths import RAW_DIR, REPO_ROOT

# fetch.nc names each weekly file <week end>_<served name>.
_WEEK_FILE = re.compile(r"^\d{4}-\d{2}-\d{2}_")


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.nc import fetch_nc

    print_records(fetch_nc())
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.common import mechanism_dataframe, write_mechanism
    from snap_panel.parse.nc import (
        ABAWD_FILE_PREFIX,
        CASELOAD_FILE_PREFIX,
        NOT_TIMELINESS,
        SOURCE_ID,
        parse_abawd,
        parse_caseload,
        parse_timeliness,
    )

    log = read_log(RAW_DIR / "fetch_log.jsonl")
    workbooks = [r for r in log if r.source_id == SOURCE_ID and r.path and Path(r.path).name.startswith(CASELOAD_FILE_PREFIX) and (args.vintage is None or r.fetch_date == args.vintage)]
    if not workbooks:
        print("no archived nc caseload workbook" + (f" for vintage {args.vintage}" if args.vintage else "") + "; run `snap-panel fetch nc`", file=sys.stderr)
        return 1
    caseload = workbooks[-1]
    state_rows = parse_caseload((REPO_ROOT / caseload.path).read_bytes(), vintage=stored_date(caseload), raw_sha256=caseload.sha256)
    # The ABAWD workbook is read from the caseload's fetch; fetches before 2026-10-07 did not archive it.
    abawd = [r for r in log if r.source_id == SOURCE_ID and r.path and Path(r.path).name.startswith(ABAWD_FILE_PREFIX) and r.fetch_date == caseload.fetch_date]
    if abawd:
        abawd_rows = parse_abawd((REPO_ROOT / abawd[-1].path).read_bytes(), vintage=stored_date(abawd[-1]), raw_sha256=abawd[-1].sha256)
        print(f"{len(abawd_rows)} ABAWD rows from {abawd[-1].path}")
        state_rows += abawd_rows
    else:
        print(f"no archived nc ABAWD workbook in vintage {caseload.fetch_date}; caseload rows only", file=sys.stderr)
    rc = report(SOURCE_ID, state_rows)
    weekly = weekly_records(caseload.fetch_date, allow_fewer=args.allow_fewer)
    rows = []
    for rec in weekly.values():
        if rec.sha256 in NOT_TIMELINESS:
            print(f"skipped {rec.path}: {NOT_TIMELINESS[rec.sha256]}", file=sys.stderr)
            continue
        end = dt.date.fromisoformat(Path(rec.path).name[:10])
        rows += parse_timeliness((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256, expected_end=end)
    if not rows:
        print(f"no archived nc weekly timeliness reports in vintage {caseload.fetch_date}", file=sys.stderr)
        return 1
    out = write_mechanism(SOURCE_ID, rows)
    df = mechanism_dataframe(rows)
    print(f"{df.height} mechanism rows, {df['period_end'].n_unique()} weeks ending {df['period_end'].min()}..{df['period_end'].max()}, {df['source_unit_id'].n_unique()} units -> {out}")
    return rc


def weekly_records(fetch_date: str, *, allow_fewer: bool = False, log_path: Path | None = None) -> dict:
    """url -> record for the weekly timeliness reports one fetch logged (unchanged weeks point
    at the earlier vintage's copy), refused when the fetch logged fewer weeks than an earlier
    one did, so a truncated `fetch nc` cannot shorten the weekly series without a word."""
    from snap_panel.parse.nc import SOURCE_ID

    return files_in_vintage(SOURCE_ID, fetch_date, "", allow_fewer=allow_fewer,
                            keep=lambda r: bool(_WEEK_FILE.match(Path(r.path).name)), log_path=log_path)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("nc", help="North Carolina DSS caseload and ABAWD workbooks and weekly timeliness reports").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("nc", help="North Carolina caseload and ABAWD workbooks and weekly timeliness reports")).set_defaults(func=parse)
