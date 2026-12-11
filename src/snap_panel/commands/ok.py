"""Oklahoma: OKDHS's SFY 2026 SNAP county table (Table 3), archived only (no parser yet)."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import print_records


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.ok import fetch_ok

    print_records(fetch_ok(log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("ok", help="Oklahoma: the OKDHS SFY 2026 SNAP county workbook (Table 3, re-saved in place), after checking the page still links it").set_defaults(func=fetch)
