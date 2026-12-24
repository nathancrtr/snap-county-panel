"""Missouri: the FSD / MO HealthNet Monthly Management Report PDFs, and the DSS dashboard that carries their tables on."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from snap_panel.commands._util import files_in_vintage, print_records, report, stored_date, with_vintage
from snap_panel.paths import RAW_DIR, REPO_ROOT

DSS_HOST = "https://dss.mo.gov/"


def fetch(args: argparse.Namespace) -> int:
    """The dashboard, then the reports; a failure of one does not keep the other from being archived."""
    import httpx

    from snap_panel.fetch.mo import fetch_mo
    from snap_panel.fetch.mo_dashboard import TableLeftOut, fetch_mo_dashboard
    from snap_panel.parse.common import ParseError

    def log(message: str) -> None:
        print(message, file=sys.stderr, flush=True)

    routes = {"dashboard": lambda: fetch_mo_dashboard(all_months=args.all_months, log=log), "reports": lambda: fetch_mo(log=log)}
    failed = []
    for name, route in routes.items():
        if args.only not in (None, name):
            continue
        try:
            print_records(route())
        except TableLeftOut as e:  # already in the log above; the other tables are archived
            failed.append(name)
            print_records(e.records)
            log(f"mo: {name} stored {len(e.records)} files, without Table 8")
        except (httpx.HTTPError, ParseError, RuntimeError) as e:
            failed.append(name)
            log(f"mo: {name} failed: {type(e).__name__}: {e}")
    return 1 if failed else 0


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
    """The reports' months, then the dashboard's months after the last report; the months both hold are compared."""
    from snap_panel.fetch.archive import read_log
    from snap_panel.parse.mo import SOURCE_ID, parse_pdf
    from snap_panel.parse.mo_dashboard import check_shared, dashboard_rows, newest_pages, pulls_in

    def say(message: str) -> None:
        print(message, file=sys.stderr)

    log = read_log(RAW_DIR / "fetch_log.jsonl")
    # A vintage reads each source as it stood on that date: the two are fetched apart.
    dates = [r.fetch_date for r in log if r.source_id == SOURCE_ID and r.path and r.path.endswith(".pdf") and (args.vintage is None or r.fetch_date <= args.vintage)]
    if not dates:
        print("no archived mo PDF; run `snap-panel fetch mo`", file=sys.stderr)
        return 1
    rows = []
    for month, rec in choose_files(files_in_vintage(SOURCE_ID, max(dates), ".pdf", allow_fewer=args.allow_fewer).values()).items():
        rows += parse_pdf((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256, expected_month=month, where=rec.path)
    pages, revised = newest_pages(pulls_in(log, through=args.vintage, say=say), REPO_ROOT)
    if pages:
        for line in revised:
            print(f"revised on the dashboard: {line}", file=sys.stderr)
        print(check_shared(rows, pages), file=sys.stderr)
        rows += dashboard_rows(pages, max(r.month for r in rows), say=say)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    p = fetch_sub.add_parser("mo", help="Missouri: the DSS dashboard of monthly published reports, and the monthly management report PDFs it replaced")
    p.add_argument("--only", choices=("dashboard", "reports"), help="fetch one of the two")
    p.add_argument("--all-months", action="store_true", help="read every month the dashboard lists, not the latest six")
    p.set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("mo", help="Missouri: the monthly report PDFs, then the dashboard's later months")).set_defaults(func=parse)
