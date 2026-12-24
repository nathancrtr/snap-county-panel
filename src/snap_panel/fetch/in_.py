"""Indiana: FSSA Division of Family Resources Monthly Management Reports (MMR), and with them
the STATS Indiana tables (fetch/in_stats.py), which `fetch_in` asks for first.

The panel reads applications from the reports and checks STATS Indiana's persons,
households and dollars against them.

The DFR statistics page links one PDF per county (`MMR-<County>-en-us.pdf`) and
a statewide archive with irregular names. County files carry no month in the URL
and are overwritten in place, so each fetch keeps only the month on the site
that day; the archiver stores a new copy only when the bytes change. Hrefs are
taken from the page, never synthesized (`Saint%20Joseph`, `Dekalb`); the page is
stored only when a document it links or a date it prints changes
(`archive_page`).

History before the project began exists only in Wayback captures of the county
files. `fetch_in(wayback=True)` adds every county capture from WAYBACK_SINCE on,
which covers the July 2025 baseline (captured 2025-08-31). WAYBACK_SINCE is a
capture date, not a report month: Wayback also captured about 180 statewide
reports for 2012 to 2024 in February 2025, so statewide captures are left out
(the live page lists statewide reports from January 2024). See docs/sources/in.md.
"""

from __future__ import annotations

import datetime as dt
import re
import time
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_page, archive_with_retries
from snap_panel.fetch.in_stats import fetch_stats
from snap_panel.fetch.wayback import PDF, Capture, RefusedBytes, archive_captures
from snap_panel.parse.common import ParseError
from snap_panel.paths import RAW_DIR

SOURCE_ID = "in"
INDEX_URL = "https://www.in.gov/fssa/dfr/forms-documents-and-tools/statistics/"
N_COUNTIES = 92
WAYBACK_PREFIX = "in.gov/fssa/dfr/files/MMR-"
WAYBACK_SINCE = "2025"  # Nathan, 2026-10-03: older captures (to 2020, ~400 MB more) stay on Wayback

_PDF_HREF = re.compile(r'href="([^"]+\.pdf)"', re.IGNORECASE)
_COUNTY = re.compile(r"/fssa/dfr/files/MMR-([^/]+)-en-us\.pdf")


class FetchIncomplete(RuntimeError):
    """Some files were archived and some were not."""


def sort_links(index_html: str, base: str = INDEX_URL) -> tuple[list[str], list[str], list[str]]:
    """(county, statewide, unrecognized) report URLs linked from the statistics page.

    The file name decides, by the rule `parse in` uses (parse/in_.py,
    unit_from_file_name); a folder name does not. A county report is taken only
    from the county folder: a county-shaped name anywhere else would be stored
    beside the county's own file of the same name, so it is unrecognized."""
    from snap_panel.parse.in_ import STATE_NAME, unit_from_file_name

    county, statewide, other = [], [], []
    for h in sorted(set(_PDF_HREF.findall(index_html))):
        try:
            unit = unit_from_file_name(h)
        except ParseError:
            other.append(h)
            continue
        if unit == STATE_NAME:
            statewide.append(h)
        elif _COUNTY.fullmatch(h):
            county.append(h)
        else:
            other.append(h)
    if len(county) != N_COUNTIES:
        raise RuntimeError(f"IN statistics page links {len(county)} county reports, expected {N_COUNTIES}")
    if not statewide:
        raise RuntimeError("IN statistics page links no statewide reports")
    return [urljoin(base, h) for h in county], [urljoin(base, h) for h in statewide], [urljoin(base, h) for h in other]


def discover(index_html: str, base: str = INDEX_URL) -> tuple[list[str], list[str]]:
    """(county report URLs, statewide report URLs); a link of neither kind raises."""
    county, statewide, other = sort_links(index_html, base)
    if other:
        raise RuntimeError(f"IN statistics page links PDFs that are neither county nor statewide reports: {other}")
    return county, statewide


def is_county_capture(c: Capture) -> bool:
    """A Wayback capture of a county report; statewide captures are left out (module
    docstring), and a name of neither kind raises, as it would in `parse in`."""
    from snap_panel.parse.in_ import STATE_NAME, unit_from_file_name

    return unit_from_file_name(c.name) != STATE_NAME


def fetch_in(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
    wayback: bool = False,
    all_months: bool = False,
    pause: float = 1.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive STATS Indiana's new and changed months (`all_months`: asking for every one since January
    2023), the 92 county reports, the statewide reports, and the statistics page when it changed;
    with `wayback`, also every Wayback capture of the county files from WAYBACK_SINCE."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    problems = []
    records = []
    try:
        # The two sites fail apart: STATS Indiana keeps its months, and in.gov overwrites its county
        # reports, so a refusal at the first must not cost the second. The run still fails at the end.
        try:
            records += fetch_stats(raw_dir=raw_dir, fetch_date=fetch_date, client=client, all_months=all_months, pause=pause, log=log)
        except (ParseError, httpx.HTTPStatusError, httpx.TransportError) as e:
            problems.append(f"STATS Indiana: {e}")
            log(f"{SOURCE_ID}: STATS Indiana failed: {e}")
        (county, statewide, unrecognized), page = archive_page(
            SOURCE_ID, index_url, lambda t: sort_links(t, base=index_url), wait=pause * 10,
            raw_dir=raw_dir, fetch_date=fetch_date, filename="index.html", client=client,
        )
        records += page
        # in.gov dropped the connection after 38 back-to-back requests (2026-10-05).
        # A report that still fails after retries is passed over so the rest are
        # archived this week; the run then raises, naming it.
        failed = []
        for url in county + statewide:
            if pause:
                time.sleep(pause)
            try:
                records.append(archive_with_retries(
                    SOURCE_ID, url, wait=pause * 10,
                    raw_dir=raw_dir, fetch_date=fetch_date, client=client, check=PDF,
                ))
            except (RefusedBytes, httpx.HTTPStatusError, httpx.TransportError) as e:
                failed.append(url)
                log(f"{SOURCE_ID}: {url} failed: {e}")
        log(f"{SOURCE_ID}: {len(county)} county and {len(statewide)} statewide reports, {len(failed)} failed")
        odd_captures = []
        if wayback:
            def keep(c: Capture) -> bool:
                try:
                    return is_county_capture(c)
                except ParseError:
                    odd_captures.append(c.original)
                    return False

            # Wayback's CDX index answers 503 now and then (2026-10-26). Its captures are
            # history, not this week's reports, so a listing that cannot be read is logged
            # and left for the next run rather than failing the fetch. A capture whose name
            # the rule does not know is left out, the rest archived, and the run fails below.
            try:
                records += archive_captures(
                    SOURCE_ID, WAYBACK_PREFIX, since=WAYBACK_SINCE, keep=keep, check=PDF,
                    raw_dir=raw_dir, fetch_date=fetch_date, client=client, pause=pause, log=log,
                )
            except (httpx.HTTPStatusError, httpx.TransportError) as e:
                log(f"{SOURCE_ID}: Wayback captures skipped this run: {e}")
        # A link the rule does not know is not archived, since `parse in` would refuse it,
        # but the county reports, overwritten in place, are still archived first.
        if failed:
            problems.append(f"{len(failed)} reports not archived: {failed}")
        if unrecognized:
            problems.append(
                f"{len(unrecognized)} linked PDFs not archived, neither a county nor a statewide report name: "
                f"{unrecognized}; if one is a Monthly Management Report, add its name to "
                "unit_from_file_name in parse/in_.py and fetch again"
            )
        if odd_captures:
            problems.append(
                f"{len(odd_captures)} Wayback captures listed but not fetched, neither a county nor a statewide "
                f"report name: {sorted(set(odd_captures))}; look at one on web.archive.org, and if it is a Monthly "
                "Management Report, add its name to unit_from_file_name in parse/in_.py and fetch again with --wayback"
            )
        if problems:
            raise FetchIncomplete(f"{SOURCE_ID}: " + "; ".join(problems))
        return records
    finally:
        if own:
            client.close()
