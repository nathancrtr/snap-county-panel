"""FNA bi-annual county file (FNS-388A), archived by `fetch fns`."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import latest_file, stored_date, with_vintage
from snap_panel.paths import INTERIM_DIR, REPO_ROOT


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.fns_county_biannual import SOURCE_ID, parse_zip, to_dataframe

    rec = latest_file(SOURCE_ID, args.vintage, suffix=".zip")
    if rec is None:
        print(f"no archived {SOURCE_ID} zip" + (f" for vintage {args.vintage}" if args.vintage else "") + "; run `snap-panel fetch fns`", file=sys.stderr)
        return 1
    rows = parse_zip(REPO_ROOT / rec.path, vintage=stored_date(rec), raw_sha256=rec.sha256)
    df = to_dataframe(rows)
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    out = INTERIM_DIR / f"{SOURCE_ID}.parquet"
    df.write_parquet(out)
    areas = df.select("fns_code", "fns_name").unique().height
    unmatched = df.filter(df["flags"].list.contains("unmatched_county")).select("fns_code", "fns_name").unique().height
    print(f"{df.height} rows, {df['month'].n_unique()} months {df['month'].min()}..{df['month'].max()}, {areas} project areas ({unmatched} unmatched to a county) -> {out}")
    return 0


def register(fetch_sub, parse_sub) -> None:
    with_vintage(parse_sub.add_parser("fns-county", help="FNA bi-annual county (FNS-388A) workbooks")).set_defaults(func=parse)
