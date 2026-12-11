"""FNA ABAWD waiver status PDFs and the county-quarter waiver table."""

from __future__ import annotations

import argparse


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.abawd import fetch_abawd

    for rec in fetch_abawd():
        print(f"{rec.status} {rec.source_id:24} {rec.bytes:>10} {rec.sha256[:12]} {'stored' if rec.stored else 'unchanged'} {rec.path}")
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.abawd import build_waivers, write_waivers

    df = build_waivers()
    out = write_waivers(df)
    counts = df.group_by("waiver_status").len().sort("waiver_status")
    print(f"{df.height} rows, {df['state_fips'].n_unique()} states, {df['quarter_start'].n_unique()} quarters -> {out}")
    for status, n in counts.iter_rows():
        print(f"  {status:22} {n}")
    return 0


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("abawd", help="FNA ABAWD waiver status PDFs, letters, memo, termination letter and status update").set_defaults(func=fetch)
    parse_sub.add_parser("abawd", help="ABAWD waiver facts -> county-quarter table").set_defaults(func=parse)
