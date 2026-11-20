"""Missouri: FSD / MO HealthNet Monthly Management Report PDFs."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from snap_panel.commands._util import files_in_vintage, latest_file, print_records, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT

DSS_HOST = "https://dss.mo.gov/"


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.mo import fetch_mo

    print_records(fetch_mo(log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def choose_files(recs) -> dict[str, object]:
    """Report month -> the fetch record to parse.

    fetch.mo names each file <YYYY-MM>_<original name>. A month on both routes
    (January and February 2026) is read from dss.mo.gov, the route that
    carried the series until February 2026; the Records Center copy stays in
    the archive. Two files for one month from one route is refused."""
    chosen: dict[str, object] = {}
    for rec in sorted(recs, key=lambda r: r.url):
        month = Path(rec.path).name[:7]
        prior = chosen.get(month)
        if prior is None:
            chosen[month] = rec
            continue
        dss_prior, dss_new = prior.url.startswith(DSS_HOST), rec.url.startswith(DSS_HOST)
        if dss_prior == dss_new:
            raise ValueError(f"mo: two files for {month} from one route: {prior.path} and {rec.path}")
        if dss_new:
            chosen[month] = rec
    return dict(sorted(chosen.items()))


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.mo import SOURCE_ID, parse_pdf

    latest = latest_file(SOURCE_ID, args.vintage, suffix=".pdf")
    if latest is None:
        print("no archived mo PDF; run `snap-panel fetch mo`", file=sys.stderr)
        return 1
    rows = []
    for month, rec in choose_files(files_in_vintage(SOURCE_ID, latest.fetch_date, ".pdf", allow_fewer=args.allow_fewer).values()).items():
        rows += parse_pdf((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256, expected_month=month, where=rec.path)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("mo", help="Missouri FSD monthly management report PDFs (dss.mo.gov and the Records Center)").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("mo", help="Missouri monthly management report PDFs")).set_defaults(func=parse)
