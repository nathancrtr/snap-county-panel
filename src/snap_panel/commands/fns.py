"""FNA national data page: the monthly state series every state reconciles against."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import stored_date, with_vintage
from snap_panel.fetch.archive import read_log
from snap_panel.paths import INTERIM_DIR, RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.fns import fetch_fns

    for rec in fetch_fns():
        mark = "stored" if rec.stored else f"unchanged (same as {rec.same_as})"
        print(f"{rec.status} {rec.source_id:24} {rec.bytes:>10} {rec.sha256[:12]} {mark}")
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.commands._util import files_in_vintage
    from snap_panel.parse.fns_state_monthly import (
        LATEST_MONTH_SOURCE_ID,
        SOURCE_ID,
        ParseError,
        apply_month_status,
        latest_month_workbooks,
        merge_month_status,
        month_status,
        parse_zip,
        repeated_months,
        to_dataframe,
    )

    log = read_log(RAW_DIR / "fetch_log.jsonl")
    candidates = [r for r in log if r.source_id == SOURCE_ID and r.path and (args.vintage is None or r.fetch_date == args.vintage)]
    if not candidates:
        print(f"no archived {SOURCE_ID} file" + (f" for vintage {args.vintage}" if args.vintage else "") + "; run `snap-panel fetch fns`", file=sys.stderr)
        return 1
    rec = candidates[-1]
    zip_path = REPO_ROOT / rec.path
    rows = parse_zip(zip_path, vintage=stored_date(rec), raw_sha256=rec.sha256)
    latest = files_in_vintage(LATEST_MONTH_SOURCE_ID, rec.fetch_date, ".xlsx", allow_fewer=getattr(args, "allow_fewer", False))
    if not latest:
        print(f"no {LATEST_MONTH_SOURCE_ID} workbooks logged for vintage {rec.fetch_date}; they name the preliminary months and are fetched with the zip by `snap-panel fetch fns`", file=sys.stderr)
        return 1
    try:
        workbooks = latest_month_workbooks(r.path for r in latest.values())
        status = merge_month_status(month_status((REPO_ROOT / path).read_bytes(), where=path) for path in workbooks.values())
    except ParseError as e:
        print(f"vintage {rec.fetch_date}: {e}", file=sys.stderr)
        return 1
    rows = apply_month_status(rows, status)
    df = to_dataframe(rows)
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    out = INTERIM_DIR / f"{SOURCE_ID}.parquet"
    df.write_parquet(out)
    months = df.select("month").unique().height
    print(f"month status from {len(latest)} latest-month workbooks: {status}")
    print(f"{len(rows)} rows, {months} months, {df.filter(df['level'] == 'state').select('name').unique().height} states -> {out}")
    print_repeats(repeated_months(df))
    return 0


def print_repeats(found, known=None) -> None:
    """The months FNA prints another month's persons and households in. The known ones go to
    stdout, as `parse ca` prints what it refuses as documented; a new one, or a known one no
    longer printed, goes to stderr, as the parsers that read many editions print the months
    whose editions differ. Neither stops the parse: the values stand as printed."""
    from snap_panel.parse.fns_state_monthly import KNOWN_REPEATS, compare_repeats

    known, new, vanished = compare_repeats(found, KNOWN_REPEATS if known is None else known)
    print(f"repeated months: {len(found)} state-months print the persons and households of another month, "
          f"{len(known)} of them known (KNOWN_REPEATS; kept as printed, docs/site/known-issues.yaml fna-repeated-month)")
    for r in known:
        print(f"  {r.name} {r.month} repeats {r.repeats}: {r.persons:,} persons, {r.households:,} households")
    for r in new:
        print(f"fns: NEW repeated month, not in KNOWN_REPEATS: {r.name} {r.month} repeats {r.repeats}: "
              f"{r.persons:,} persons, {r.households:,} households", file=sys.stderr)
    for name, month, repeats in vanished:
        print(f"fns: NO LONGER PRINTED: KNOWN_REPEATS names {name} {month} as repeating {repeats}, "
              "and this file prints other counts", file=sys.stderr)
    if new or vanished:
        print("fns: the values stand as printed; update KNOWN_REPEATS and the note fna-repeated-month "
              "in docs/site/known-issues.yaml to match", file=sys.stderr)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("fns", help="FNA data page and files").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("fns", help="FNA monthly state workbooks")).set_defaults(func=parse)
