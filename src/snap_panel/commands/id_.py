"""Idaho: DHW's SNAP by County PDF, archived only (no parser yet); named id_ to keep clear of the builtin."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import print_records


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.id_ import fetch_id

    print_records(fetch_id(log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("id", help="Idaho: the DHW SNAP by County PDF (one month, overwritten in place) and the page that links it").set_defaults(func=fetch)
