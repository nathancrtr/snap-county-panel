"""Vermont: DCF's 3SquaresVT report by county, its SharePoint version history and Wayback captures, archived only (no parser yet)."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import print_records


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.vt import fetch_vt

    print_records(fetch_vt(wayback=args.wayback, log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def register(fetch_sub, parse_sub) -> None:
    p = fetch_sub.add_parser("vt", help="Vermont: the 3SquaresVT county PDF (one month, overwritten in place) and the past versions SharePoint keeps")
    p.add_argument("--wayback", action="store_true", help="also archive the Wayback Machine's captures of the PDF")
    p.set_defaults(func=fetch)
