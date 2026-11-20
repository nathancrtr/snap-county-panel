"""Kentucky: the CHFS/DCBS SNAP Tableau dashboards, archived only (no parser yet)."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import print_records


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.ky import fetch_ky

    print_records(fetch_ky(force=args.force, log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def register(fetch_sub, parse_sub) -> None:
    p = fetch_sub.add_parser("ky", help="Kentucky: one guest session of each SNAP dashboard view (households by county and month, persons by county), when the dashboard has changed")
    p.add_argument("--force", action="store_true", help="capture even when the bootstraps match the last capture's")
    p.set_defaults(func=fetch)
