"""Indiana: the monthly FSSA table on STATS Indiana, one POST a month.

"FSSA Monthly Reports" on www.stats.indiana.edu is a form whose answer is an HTML
table. Asked for every county and every item of one month, it returns the state and
the 92 counties in one page of about 530 KB (docs/sources/in.md, *STATS Indiana*). The site
keeps every month since October 2002; the project reads from January 2023.

A page prints the time it was produced, so its bytes differ on every request. It is
stored, gzipped as served, only when a row of its table differs from the last archived
copy of that month. Every month is asked for at one address, so each is logged against
that address with a fragment naming the month (`#year=2026&month=11`), which is never
sent.

A run asks for the last RECENT months, to catch a figure revised after it was
published, and for any month since January 2023 that the archive does not hold;
`all_months` asks for all of them. The site answers a month it has not published with
status 200 and a page with no table. That is expected after the newest published month
and refused anywhere else.

Requests name the project's own agent and nothing else: a refusal is reported, and is
not retried as a browser.
"""

from __future__ import annotations

import datetime as dt
import gzip
import re
import time
from pathlib import Path
from typing import Callable

import httpx

from snap_panel.fetch.archive import USER_AGENT, FetchRecord, archive_bytes, gzip_bytes, read_log, with_retries
from snap_panel.parse.common import ParseError
from snap_panel.parse.in_stats import FIRST_MONTH, SOURCE_ID, months_between, read_table
from snap_panel.paths import RAW_DIR

FORM_URL = "https://www.stats.indiana.edu/fssa_m/simple_fssa_m.asp"
# The form's own fields for "All Counties" and every item.
FORM = {"geotype": "a", "geo": "S18;CL___", "datacode": "All", "geo_label": "All Counties"}
# A county report prints its own month, the month before and the same month a year earlier, and
# `parse in` refuses a report that differs from the page on file, so a run asks again for every
# month a report found that week can print. The slowest so far, July 2026's statewide report, was
# found in December, five months on; one more is room. The oldest month such a report prints is
# YEAR_AGO + REPORT_DELAY months before the month of the run.
YEAR_AGO, REPORT_DELAY = 12, 6
RECENT = YEAR_AGO + REPORT_DELAY
_MONTH_URL = re.compile(re.escape(FORM_URL) + r"#year=(\d{4})&month=(\d{2})")
GZIP_NOTE = "gzip of the page as served (archive.gzip_bytes); sha256 and bytes describe the .gz"


def month_url(month: str) -> str:
    """The address a month's page is logged against."""
    return f"{FORM_URL}#year={month[:4]}&month={month[5:]}"


def archived_copies(log: list[FetchRecord]) -> dict[str, list[FetchRecord]]:
    """month -> every archived page of it, oldest first."""
    out: dict[str, list[FetchRecord]] = {}
    for r in log:
        if r.source_id == SOURCE_ID and r.path and (m := _MONTH_URL.fullmatch(r.url)):
            out.setdefault("-".join(m.groups()), []).append(r)
    return out


def newest_pages(log: list[FetchRecord]) -> dict[str, FetchRecord]:
    """month -> the newest archived page of it."""
    return {month: recs[-1] for month, recs in archived_copies(log).items()}


def fetch_stats(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    all_months: bool = False,
    pause: float = 1.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive the pages whose table is new or has changed, among the months a run asks for."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    last = (fetch_date.replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")
    window = months_between(FIRST_MONTH, last)
    held = {m: r for m, r in newest_pages(read_log(raw_dir / "fetch_log.jsonl")).items() if (raw_dir.parents[1] / r.path).exists()}
    asked = [m for m in window if all_months or m in window[-RECENT:] or m not in held]

    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    records: list[FetchRecord] = []
    published, empty = set(held), []
    try:
        for i, month in enumerate(asked):
            if i and pause:
                time.sleep(pause)
            resp = with_retries(lambda: _post(client, month), wait=pause * 10)
            table = read_table(resp.content, month, f"{month_url(month)} as served")
            if table is None:
                empty.append(month)
                continue
            published.add(month)
            if month in held and _held_table(raw_dir, held[month], month) == table:
                continue
            records.append(archive_bytes(
                SOURCE_ID, month_url(month), gzip_bytes(resp.content), raw_dir=raw_dir, fetch_date=fetch_date,
                filename=f"stats-indiana-fssa_{month}.html.gz", status=resp.status_code,
                content_type=resp.headers.get("content-type"), user_agent=USER_AGENT, note=GZIP_NOTE,
            ))
    finally:
        if own:
            client.close()
    newest = max(published, default=FIRST_MONTH)
    log(f"{SOURCE_ID}: STATS Indiana: {len(asked)} months asked for, {len(records)} new or changed, newest published {newest}")
    if gone := [m for m in empty if m <= newest]:
        raise ParseError(f"{SOURCE_ID}: STATS Indiana has no data for {', '.join(gone)}, and has published {newest}")
    return records


def _post(client: httpx.Client, month: str) -> httpx.Response:
    resp = client.post(FORM_URL, data={**FORM, "year": month[:4], "month": month[5:]}, headers={"User-Agent": USER_AGENT})
    resp.raise_for_status()
    return resp


def _held_table(raw_dir: Path, rec: FetchRecord, month: str) -> list[tuple[str, str, str]] | None:
    """The table of an archived page; None for a page today's reader refuses, which is no copy to compare with."""
    try:
        return read_table(gzip.decompress((raw_dir.parents[1] / rec.path).read_bytes()), month, rec.path)
    except ParseError:
        return None
