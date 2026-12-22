"""South Dakota: DSS monthly SNAP PDFs from the Wayback Machine, and the SNAP Power BI dashboard.

Two routes (docs/sources/sd.md):

- The monthly county PDFs, January 2023 to March 2026. DSS removed every one
  from dss.sd.gov in mid-2026, so they come from Wayback captures only
  (`fetch/wayback.py`), each archived as `<timestamp>_<Month>.pdf` and dated
  by its capture.
- The dashboard, July 2021 to the latest month, through Power BI's public
  query endpoint, since the report's own export is switched off. A fetch
  archives the report definition (it carries the model's `LastRefreshTime`
  and the county page's filters), one statewide query grouped by benefit
  month, which lists the months, then one county query per month. When any
  figure differs from the last pull's, the whole series is stored as a new
  vintage; otherwise nothing is (below). No past month has been seen to
  change (docs/sources/sd.md, In brief).

The query endpoint takes a POST, so a response is archived with
`archive_bytes` and logged against the endpoint's URL with a fragment naming
the query (`#benefit_period=2025-07`, `#benefit_period=all`). The fragment is
never sent; it keeps 64 different queries to one URL apart in the log, which
is what lets the archiver compare a month's bytes with that month's previous
copy. A response carries a job id and timestamps, so its bytes differ on every
pull; `figures` is what two pulls are compared by. A pull is stored whole or not
at all, because the parser reads one pull and refuses one that lacks a month.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import time
from pathlib import Path
from typing import Callable

import httpx

from snap_panel.fetch.archive import RETRY_STATUSES, USER_AGENT, FetchRecord, archive_bytes, archive_with_retries, latest_archived, read_log
from snap_panel.fetch.wayback import PDF, Capture, archive_captures
from snap_panel.paths import RAW_DIR

SOURCE_ID = "sd"
FIRST_PDF_MONTH = "2023-01"
WAYBACK_PREFIX = "dss.sd.gov/docs/statistics/snap_data/"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
_PDF_PATH = re.compile(r"/snap_data/(\d{4})/(" + "|".join(MONTHS) + r")\.pdf$")

API_HOST = "https://wabi-us-gov-iowa-api.analysis.usgovcloudapi.net"
RESOURCE_KEY = "8007edb7-72ca-4923-bfe9-de888e8099ac"  # the `k` in the public view link's `r` parameter
MODEL_ID = 1012807  # model SNAPDashboard
REPORT_URL = f"{API_HOST}/public/reports/{RESOURCE_KEY}/modelsAndExploration?preferReadOnlySession=true"
QUERY_URL = f"{API_HOST}/public/reports/querydata?synchronous=true"
STATE_QUERY = "all"  # the fragment value and file name part of the statewide query

# The county page ("Monthly SNAP Data by County") filters every visual to
# eligible recipients who received a benefit. Households is a distinct count
# of case numbers (aggregation function 2) and Individuals the model's RID
# measure, as on the page. Dollars are the model's "Total Distinct Payment
# Monthly", which counts each case's payment once; a plain sum of
# PAID MTD REG BENEFIT counts it once per person.
PAGE_FILTERS = (("RECEIVED BENEFIT", "'Y'"), ("ELIG STATUS", "'E'"))
SELECT_NAMES = ("benefit_period", "county", "households", "persons", "benefits_usd")


def pdf_month(original: str) -> str | None:
    """YYYY-MM from a PDF's original URL (`.../snap_data/2025/July.pdf`), or None for any other file."""
    m = _PDF_PATH.search(original)
    return f"{m.group(1)}-{MONTHS.index(m.group(2)) + 1:02d}" if m else None


def keep_capture(c: Capture) -> bool:
    month = pdf_month(c.original)
    return month is not None and month >= FIRST_PDF_MONTH


def _col(source: str, prop: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Source": source}}, "Property": prop}}


def _equals(source: str, prop: str, literal: str) -> dict:
    return {"Condition": {"In": {"Expressions": [_col(source, prop)], "Values": [[{"Literal": {"Value": literal}}]]}}}


def query_body(month: str | None) -> dict:
    """The querydata request: households, persons and dollars by benefit month, and by county for one `month` (YYYY-MM).

    With `month` None, the statewide figure for every month, which is also the list of months."""
    select = [dict(_col("a", "BENEFIT PERIOD"), Name=SELECT_NAMES[0])]
    sources = [{"Name": "a", "Entity": "AllSNAPData", "Type": 0}]
    if month is not None:
        select.append(dict(_col("c", "County Name"), Name=SELECT_NAMES[1]))
        sources.append({"Name": "c", "Entity": "County", "Type": 0})
    select += [
        {"Aggregation": {"Expression": _col("a", "CASE NUMBER"), "Function": 2}, "Name": SELECT_NAMES[2]},
        {"Measure": {"Expression": {"SourceRef": {"Source": "a"}}, "Property": "RID"}, "Name": SELECT_NAMES[3]},
        {"Measure": {"Expression": {"SourceRef": {"Source": "a"}}, "Property": "Total Distinct Payment Monthly"}, "Name": SELECT_NAMES[4]},
    ]
    where = [_equals("a", prop, lit) for prop, lit in PAGE_FILTERS]
    if month is not None:
        where.append(_equals("a", "BENEFIT PERIOD", f"datetime'{month}-01T00:00:00'"))
    command = {
        "SemanticQueryDataShapeCommand": {
            "Query": {"Version": 2, "From": sources, "Select": select, "Where": where},
            "Binding": {
                "Primary": {"Groupings": [{"Projections": list(range(len(select)))}]},
                "DataReduction": {"DataVolume": 3, "Primary": {"Window": {"Count": 500}}},
                "Version": 1,
            },
            "ExecutionMetricsKind": 1,
        }
    }
    return {"version": "1.0.0", "queries": [{"Query": {"Commands": [command]}}], "cancelQueries": [], "modelId": MODEL_ID}


def query_url(name: str) -> str:
    return f"{QUERY_URL}#benefit_period={name}"


def query_filename(name: str) -> str:
    return f"querydata_{name}.json"


def months_in_state_response(data: bytes) -> list[str]:
    """The benefit months the statewide response lists, oldest first."""
    from snap_panel.parse.sd import decode_dsr, epoch_month

    return sorted({epoch_month(row["benefit_period"]) for row in decode_dsr(json.loads(data))})


def _require_dsr(data: bytes) -> None:
    from snap_panel.fetch.wayback import RefusedBytes

    try:
        doc = json.loads(data)
        doc["results"][0]["result"]["data"]["dsr"]["DS"][0]
    except (ValueError, KeyError, IndexError, TypeError) as e:
        raise RefusedBytes(f"not a querydata result: {data[:120]!r}") from e


def figures(data: bytes) -> tuple[object, object]:
    """What a querydata response says, without the ids and times of the request that got it."""
    result = json.loads(data)["results"][0]["result"]["data"]
    return result["descriptor"], result["dsr"]


def post_query(month: str | None, *, client: httpx.Client, tries: int = 4, wait: float = 10.0) -> httpx.Response:
    """POST one query, retrying a rate limit, gateway error or dropped connection with a growing wait; refuses an answer with no figures."""
    headers = {"X-PowerBI-ResourceKey": RESOURCE_KEY, "User-Agent": USER_AGENT, "Content-Type": "application/json"}
    body = json.dumps(query_body(month)).encode()
    for attempt in range(tries):
        try:
            resp = client.post(QUERY_URL, content=body, headers=headers)
            if resp.status_code not in RETRY_STATUSES or attempt == tries - 1:
                resp.raise_for_status()
                _require_dsr(resp.content)
                return resp
        except httpx.TransportError:
            if attempt == tries - 1:
                raise
        time.sleep(wait * (attempt + 1))
    raise AssertionError("unreachable")


def unchanged_since(raw_dir: Path, pull: dict[str, httpx.Response]) -> str | None:
    """The fetch date of the last archived pull when it holds every query of `pull` with the same figures, else None."""
    log = read_log(raw_dir / "fetch_log.jsonl")
    state = latest_archived(log, SOURCE_ID, query_url(STATE_QUERY))
    if state is None:
        return None
    last = {r.url: raw_dir.parents[1] / r.path for r in log if r.source_id == SOURCE_ID and r.fetch_date == state.fetch_date and r.path}
    for name, resp in pull.items():
        path = last.get(query_url(name))
        if path is None or not path.exists() or figures(path.read_bytes()) != figures(resp.content):
            return None
    return state.fetch_date


def fetch_dashboard(
    *, raw_dir: Path = RAW_DIR, fetch_date: dt.date, client: httpx.Client, pause: float = 1.0, log: Callable[[str], None] = lambda msg: None
) -> list[FetchRecord]:
    """Pull the statewide query and one county query per month it lists, and archive them with the report definition when any figure changed.

    Nothing is stored until every request has been answered, so a pull that fails leaves nothing behind."""
    pull = {STATE_QUERY: post_query(None, client=client, wait=pause * 10)}
    months = months_in_state_response(pull[STATE_QUERY].content)
    log(f"{SOURCE_ID}: dashboard lists {len(months)} months {months[0]}..{months[-1]}")
    for i, month in enumerate(months, 1):
        time.sleep(pause)
        pull[month] = post_query(month, client=client, wait=pause * 10)
        log(f"{SOURCE_ID}: dashboard {i}/{len(months)} {month}")
    if since := unchanged_since(raw_dir, pull):
        log(f"{SOURCE_ID}: every figure is as in the pull of {since}; nothing stored")
        return []
    records = [archive_with_retries(
        SOURCE_ID, REPORT_URL, wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date,
        filename="modelsAndExploration.json", client=client, headers={"X-PowerBI-ResourceKey": RESOURCE_KEY},
    )]
    for name, resp in pull.items():
        records.append(archive_bytes(
            SOURCE_ID, query_url(name), resp.content, raw_dir=raw_dir, fetch_date=fetch_date,
            filename=query_filename(name), status=resp.status_code, content_type=resp.headers.get("content-type"),
            etag=resp.headers.get("etag"), last_modified=resp.headers.get("last-modified"), user_agent=USER_AGENT,
        ))
    return records


def fetch_sd(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    pause: float = 2.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive every Wayback capture of the monthly PDFs from FIRST_PDF_MONTH, then one pull of the dashboard when it changed.

    Requests run one at a time with `pause` seconds between them; the Wayback
    side backs off a minute and more on a rate limit (`fetch/wayback.py`)."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        # Wayback's CDX index answers 503 now and then (2026-12-21, as for Indiana). Its captures
        # are history, and the dashboard is the series, so a listing that cannot be read is logged
        # and left for the next run rather than costing this one its dashboard pull.
        records = []
        try:
            records += archive_captures(
                SOURCE_ID, WAYBACK_PREFIX, since=FIRST_PDF_MONTH[:4], keep=keep_capture, check=PDF,
                raw_dir=raw_dir, fetch_date=fetch_date, client=client, pause=pause, log=log,
            )
        except (httpx.HTTPStatusError, httpx.TransportError) as e:
            log(f"{SOURCE_ID}: Wayback captures skipped this run: {e}")
        records += fetch_dashboard(raw_dir=raw_dir, fetch_date=fetch_date, client=client, pause=pause / 2, log=log)
        return records
    finally:
        if own:
            client.close()
