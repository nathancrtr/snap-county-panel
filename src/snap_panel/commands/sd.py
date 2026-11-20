"""South Dakota: the DSS SNAP dashboard (the panel series) and the Wayback PDFs that check it."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import print_records, report, stored_date, with_vintage
from snap_panel.fetch.archive import read_log
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.sd import fetch_sd

    print_records(fetch_sd(log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def pdf_records(log) -> dict[str, object]:
    """Benefit month -> the archived PDF, from every Wayback capture in the log.

    A month captured with two different files is refused: DSS never revised
    one in the captures seen, and choosing between them is a decision."""
    from snap_panel.fetch.sd import SOURCE_ID, pdf_month

    by_month: dict[str, dict[str, object]] = {}
    for rec in log:
        if rec.source_id != SOURCE_ID or not rec.path or not rec.path.endswith(".pdf"):
            continue
        month = pdf_month(rec.url)
        if month is None:
            raise ValueError(f"sd: archived PDF {rec.path} has no <YYYY>/<Month>.pdf in its URL {rec.url}")
        by_month.setdefault(month, {}).setdefault(rec.sha256, rec)
    for month, recs in by_month.items():
        if len(recs) > 1:
            raise ValueError(f"sd: {month} has {len(recs)} different PDFs: {[r.path for r in recs.values()]}")
    return {m: next(iter(recs.values())) for m, recs in sorted(by_month.items())}


def dashboard_records(log, vintage: str | None) -> tuple[object, dict[str, object]]:
    """The statewide record and month -> county record, for one dashboard pull (the latest, or `vintage`)."""
    from snap_panel.fetch.sd import QUERY_URL, SOURCE_ID, STATE_QUERY, query_url

    pulls = [r for r in log if r.source_id == SOURCE_ID and r.path and r.url == query_url(STATE_QUERY) and (vintage is None or r.fetch_date == vintage)]
    if not pulls:
        return None, {}
    state = pulls[-1]
    prefix = query_url("")
    months = {
        r.url[len(prefix) :]: r for r in log
        if r.source_id == SOURCE_ID and r.path and r.fetch_date == state.fetch_date and r.url.startswith(QUERY_URL) and r.url != state.url
    }
    return state, dict(sorted(months.items()))


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.common import ParseError
    from snap_panel.parse.sd import SOURCE_ID, compare, panel_rows, parse_dashboard_month, parse_dashboard_state, parse_pdf

    log = read_log(RAW_DIR / "fetch_log.jsonl")
    state, months = dashboard_records(log, args.vintage)
    if state is None:
        print("no archived sd dashboard pull; run `snap-panel fetch sd`", file=sys.stderr)
        return 1
    totals = parse_dashboard_state((REPO_ROOT / state.path).read_bytes(), label=state.path)
    absent = sorted(set(totals) - set(months))
    if absent:
        raise ParseError(f"sd: the {state.fetch_date} pull lists {len(totals)} months but has no county file for {absent}; rerun `snap-panel fetch sd`")
    dashboard = []
    for month, rec in months.items():
        # Each month's rows carry the date of the directory holding that month's own response:
        # a pull where the statewide query changed but a month's bytes did not logs the month's
        # line as unstored, pointing at the earlier copy.
        rows = parse_dashboard_month(
            (REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256,
            state=totals.get(month), state_sha256=state.sha256, label=rec.path,
        )
        if rows[0].month != month:
            raise ParseError(f"{rec.path}: holds {rows[0].month}, logged as {month}")
        dashboard += rows
    pdf = []
    for month, rec in pdf_records(log).items():
        pdf += parse_pdf((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256, expected_month=month, label=rec.path)
    mismatched = sorted({r.month for r in dashboard if "component_mismatch" in r.flags})
    print(f"dashboard pull {state.fetch_date}: {len(months)} months {min(months)}..{max(months)}; counties differ from the statewide query in {mismatched or 'no month'}", file=sys.stderr)
    print(f"{len({r.month for r in pdf})} PDF months", file=sys.stderr)
    if pdf:
        print(compare(dashboard, pdf).summary(), file=sys.stderr)
    return report(SOURCE_ID, panel_rows(dashboard, pdf))


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("sd", help="South Dakota: Wayback captures of the DSS SNAP PDFs, and one pull of the Power BI dashboard").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("sd", help="South Dakota dashboard (the series) and PDFs (the check)")).set_defaults(func=parse)
