"""Georgia: the DHS "Office of Family Independence Data" Power BI report, through its public query endpoint.

DHS publishes no file. The county-by-month SNAP table sits in a Power BI
report embedded on the Office of Family Independence page, and the report's
public `querydata` endpoint returns the whole table in one request
(docs/sources/ga.md). A capture is five responses:

- the DHS page, whose one `app.powerbigov.us/view?r=` iframe carries the
  report's resource key. The key has changed at least three times since 2019
  and a dead key answers 401, so it is read from the page on every run;
- `modelsAndExploration`, the report definition, for the model's id and its
  `LastRefreshTime`;
- `conceptualschema`, which names every table and column of the model. A
  model without the SNAP table or one of the columns queried is refused
  before anything is asked of it;
- the SNAP table, `SRC_TRANS_OFI_SNAP_FS_CASES`, one row per county and
  month, with every named column: the calendar fields, households
  (`CountOfCase_Ct`), issuance, the statewide per-household figure, and the
  six applications and renewals columns, which nothing parses yet (decided
  2026-12-03) and which are queried so that each vintage keeps them. `rows`
  counts the table's rows behind each county-month;
- the "Data updated as of" card (`CURRENT_QUARTER_UPDATE`), a state fiscal
  quarter such as "2026 Q4".

The model is one live dataset that DHS overwrites about quarterly, and the
Wayback Machine holds none of it, so every capture is a vintage of the whole
series. A response carries a job id and a timestamp. Four pulls of the table
over 13 minutes came back with the same bytes (2026-12-04), from a cache
whose lifetime is not known, and South Dakota's responses, from the same
service, differ from pull to pull; so the archiver's dedupe, which compares
bytes, is not what recognizes an unchanged model. A capture is stored only
when the data changed (Kentucky's rule): the rows of the table and the
card's value are compared with the last archived capture's, and a run that
finds them equal stores nothing and logs nothing. A last capture asked for
with other columns than today's query (one added to SELECT_NAMES, or taken
out) is not compared: the new capture is stored, and the run's output and
the table's log line (`note`) say the query changed, so a change to the
query never stops the fetch. The table is archived
last, so a capture whose table is on file is whole, and a rerun on the day
of a capture does nothing.

Both POSTs go to one URL each, so a response is logged against that URL with
a fragment naming what was asked (`#table=...`, `#modelIds=...`), as South
Dakota's are; the fragment is never sent.

Every request names the project's own agent. Nothing here falls back to a
browser's: a host that refuses the project is reported, not worked around.
"""

from __future__ import annotations

import base64
import binascii
import datetime as dt
import hashlib
import json
import re
import time
from pathlib import Path
from typing import Callable

import httpx

from snap_panel.fetch.archive import RETRY_STATUSES, USER_AGENT, FetchRecord, archive_bytes, read_log
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.paths import RAW_DIR

SOURCE_ID = "ga"
PAGE_URL = "https://dhs.georgia.gov/division-family-children-services-office-family-independence"
# Power BI Gov's cluster for the State of Georgia's tenant. The page gives the key, not the
# cluster; the Virginia cluster answered 401 to the same key (2026-12-01).
API_HOST = "https://wabi-us-gov-iowa-api.analysis.usgovcloudapi.net"
QUERY_URL = f"{API_HOST}/public/reports/querydata?synchronous=true"
SCHEMA_URL = f"{API_HOST}/public/reports/conceptualschema"

TABLE = "SRC_TRANS_OFI_SNAP_FS_CASES"
CARD_TABLE, CARD_COLUMN = "SHAREPOINT_COMMON_QUARTER_UPD", "CURRENT_QUARTER_UPDATE"
# (the table's column, the name the query gives it). The first six identify the row; the rest
# are summed over the table's rows for the county-month, of which `rows` is the count.
GROUP_COLUMNS = (
    ("COUNTY", "county"), ("SFY", "sfy"), ("Year", "year"), ("SFY Qtr", "sfy_qtr"), ("Month", "month"), ("MonthYear", "month_year"),
)
SUM_COLUMNS = (
    ("CountOfCase_Ct", "households"), ("Issuance", "benefits_usd"), ("PerHousehold", "per_household"),
    ("SNAP Approved", "snap_approved"), ("SNAP Denied", "snap_denied"), ("SNAP Processed", "snap_processed"),
    ("SNAP Renewals Approved", "snap_renewals_approved"), ("SNAP Renewals Terminated", "snap_renewals_terminated"),
    ("SNAP Renewals Received", "snap_renewals_received"),
)
ROWS_NAME = "rows"
SELECT_NAMES = tuple(n for _, n in GROUP_COLUMNS + SUM_COLUMNS) + (ROWS_NAME,)
CARD_NAME = "current_quarter_update"
SUM, COUNT = 0, 5  # Power BI's aggregation function numbers
WINDOW = 30000  # rows asked for; the table held 16,536 on 2026-12-03, and a cut result says so (`IC` false)

TABLE_URL = f"{QUERY_URL}#table={TABLE}"
CARD_URL = f"{QUERY_URL}#table={CARD_TABLE}"
PAGE_FILE = "division-family-children-services-office-family-independence.html"
REPORT_FILE = "modelsAndExploration.json"
SCHEMA_FILE = "conceptualschema.json"
TABLE_FILE = f"querydata_{TABLE}.json"
CARD_FILE = f"querydata_{CARD_TABLE}.json"

_IFRAME = re.compile(r"""<iframe\b[^>]*\bsrc=["']https://app\.powerbigov\.us/view\?r=([A-Za-z0-9_\-%=]+)["']""")
_UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def resource_key(html: str) -> str:
    """The report's resource key, the `k` in the base64 `r` parameter of the page's Power BI iframe."""
    found = sorted(set(_IFRAME.findall(html)))
    if len(found) != 1:
        raise RefusedBytes(f"{len(found)} app.powerbigov.us/view iframes on the page, expected one")
    r = found[0].replace("%3D", "=")
    try:
        key = json.loads(base64.b64decode(r + "=" * (-len(r) % 4)))["k"]
    except (binascii.Error, ValueError, KeyError, TypeError) as e:
        raise RefusedBytes(f"the iframe's r parameter is not base64 JSON with a key: {r[:80]!r}") from e
    if not isinstance(key, str) or not _UUID.fullmatch(key):
        raise RefusedBytes(f"the iframe's key is not a UUID: {key!r}")
    return key


def report_url(key: str) -> str:
    return f"{API_HOST}/public/reports/{key}/modelsAndExploration?preferReadOnlySession=true"


def schema_url(model_id: int) -> str:
    return f"{SCHEMA_URL}#modelIds={model_id}"


def model(report: bytes) -> tuple[int, str]:
    """(model id, LastRefreshTime) from a modelsAndExploration response; a report with any number of models but one is refused."""
    try:
        models = json.loads(report)["models"]
        if len(models) != 1:
            raise RefusedBytes(f"the report has {len(models)} models, expected one")
        model_id, refreshed = models[0]["id"], models[0]["LastRefreshTime"]
    except (ValueError, KeyError, TypeError) as e:
        raise RefusedBytes(f"not a modelsAndExploration response: {report[:120]!r}") from e
    if isinstance(model_id, bool) or not isinstance(model_id, int) or not isinstance(refreshed, str):
        raise RefusedBytes(f"model id {model_id!r} or LastRefreshTime {refreshed!r} is not as expected")
    return model_id, refreshed


def require_columns(schema: bytes) -> None:
    """Refuse a conceptual schema that lacks the SNAP table, the card's table, or any column the queries name."""
    try:
        schemas = json.loads(schema)["schemas"]
        tables = {e["Name"]: {p["Name"] for p in e.get("Properties", [])} for s in schemas for e in s["schema"]["Entities"]}
    except (ValueError, KeyError, TypeError) as e:
        raise RefusedBytes(f"not a conceptual schema: {schema[:120]!r}") from e
    wanted = {TABLE: {c for c, _ in GROUP_COLUMNS + SUM_COLUMNS}, CARD_TABLE: {CARD_COLUMN}}
    for table, columns in wanted.items():
        if table not in tables:
            raise RefusedBytes(f"the model has no table {table}; it has {sorted(tables)}")
        gone = sorted(columns - tables[table])
        if gone:
            raise RefusedBytes(f"{table} has no column {gone}; it has {sorted(tables[table])}")


def _col(prop: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": prop}}


def _body(model_id: int, table: str, select: list[dict], window: int) -> dict:
    command = {
        "SemanticQueryDataShapeCommand": {
            "Query": {"Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}], "Select": select},
            "Binding": {
                "Primary": {"Groupings": [{"Projections": list(range(len(select)))}]},
                "DataReduction": {"DataVolume": 4, "Primary": {"Window": {"Count": window}}},
                "Version": 1,
            },
            "ExecutionMetricsKind": 1,
        }
    }
    return {"version": "1.0.0", "modelId": model_id, "cancelQueries": [], "queries": [{"Query": {"Commands": [command]}}]}


def table_body(model_id: int) -> dict:
    """The querydata request for the whole SNAP table: one row per county and month, every named column."""
    select = [dict(_col(c), Name=n) for c, n in GROUP_COLUMNS]
    select += [{"Aggregation": {"Expression": _col(c), "Function": SUM}, "Name": n} for c, n in SUM_COLUMNS]
    select.append({"Aggregation": {"Expression": _col(GROUP_COLUMNS[0][0]), "Function": COUNT}, "Name": ROWS_NAME})
    return _body(model_id, TABLE, select, WINDOW)


def card_body(model_id: int) -> dict:
    """The querydata request for the "Data updated as of" card."""
    return _body(model_id, CARD_TABLE, [dict(_col(CARD_COLUMN), Name=CARD_NAME)], 500)


def table_rows(data: bytes, label: str = "ga querydata") -> list[dict[str, object]]:
    """The table response's rows, decoded; refuses an error, an incomplete result or columns other than SELECT_NAMES."""
    from snap_panel.parse.common import ParseError
    from snap_panel.parse.sd import decode_dsr

    try:
        rows = decode_dsr(json.loads(data), label, SELECT_NAMES)
    except (ValueError, KeyError, IndexError, TypeError) as e:  # ParseError is a ValueError
        raise RefusedBytes(str(e) if isinstance(e, ParseError) else f"{label}: not a querydata result: {data[:120]!r}") from e
    if not rows:
        raise RefusedBytes(f"{label}: no rows")
    return rows


def updated_as_of(data: bytes, label: str = "ga card querydata") -> str:
    """The card's one value ("2026 Q4"). A one-row result names its cells by column (`"G0": ...`) and has no `C` list."""
    try:
        d = json.loads(data)["results"][0]["result"]["data"]
        names = {s["Value"]: s["Name"] for s in d["descriptor"]["Select"]}
        (ds,) = d["dsr"]["DS"]
        (row,) = ds["PH"][0]["DM0"]
        (column,) = row["S"]
        value = row[column["N"]]
    except (ValueError, KeyError, IndexError, TypeError) as e:
        raise RefusedBytes(f"{label}: not a one-value querydata result: {data[:200]!r}") from e
    if names.get(column["N"]) != CARD_NAME or not ds.get("IC", False) or not isinstance(value, str) or not value.strip():
        raise RefusedBytes(f"{label}: expected one complete {CARD_NAME} text value, got {value!r} for {names.get(column['N'])!r}")
    return value


def query_columns(table: bytes, label: str = "ga querydata") -> list[str]:
    """The names a table response's query gave its columns, sorted, read from its descriptor without decoding
    the rows, so a capture made under another query can be told apart from one whose data changed."""
    try:
        return sorted(s["Name"] for s in json.loads(table)["results"][0]["result"]["data"]["descriptor"]["Select"])
    except (ValueError, KeyError, IndexError, TypeError) as e:
        raise RefusedBytes(f"{label}: no descriptor of the query's columns: {table[:120]!r}") from e


def changed_query(prior_table: bytes) -> str | None:
    """None when the last capture's table was asked for with today's SELECT_NAMES; otherwise the note the new
    capture's log line carries, naming the columns added to the query and those taken out of it, or saying
    that the last capture's columns cannot be read. Its rows are not compared then: under another query
    they would decode to other keys (a column added) or be refused (one taken out)."""
    try:
        before = set(query_columns(prior_table))
    except RefusedBytes as e:
        return f"the last capture's query columns could not be read ({e}); stored without comparing"
    added, gone = sorted(set(SELECT_NAMES) - before), sorted(before - set(SELECT_NAMES))
    if not added and not gone:
        return None
    return (f"the query's columns changed since the last capture (added {added or 'none'}, taken out {gone or 'none'}); "
            f"stored without comparing rows")


def fingerprint(table: bytes, card: bytes) -> str:
    """A digest of the table's rows and the card's value, which two pulls of an unchanged model share
    though their bytes differ. Rows are sorted, so the order the server returns them in does not matter."""
    rows = sorted(json.dumps([r[n] for n in SELECT_NAMES]) for r in table_rows(table))
    return hashlib.sha256(json.dumps([updated_as_of(card), rows]).encode()).hexdigest()


def last_capture(raw_dir: Path) -> tuple[bytes, bytes] | None:
    """The table and card responses of the most recent archived capture, or None when there is none on disk."""
    log = [r for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path]
    tables = [r for r in log if r.url == TABLE_URL]
    if not tables:
        return None
    cards = [r for r in log if r.url == CARD_URL and r.fetch_date == tables[-1].fetch_date]
    paths = [raw_dir.parents[1] / r.path for r in (tables[-1], *cards[-1:])]
    if len(paths) != 2 or not all(p.exists() for p in paths):
        return None
    return paths[0].read_bytes(), paths[1].read_bytes()


def _send(client: httpx.Client, method: str, url: str, *, headers: dict[str, str] | None = None, body: dict | None = None,
          tries: int = 4, wait: float = 10.0) -> httpx.Response:
    """One request with the project's agent, retried on a rate limit, gateway error or dropped connection; any other status is raised."""
    headers = {**(headers or {}), "User-Agent": USER_AGENT}
    content = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        content = json.dumps(body).encode()
    for attempt in range(tries):
        try:
            resp = client.request(method, url, headers=headers, content=content)
            if resp.status_code not in RETRY_STATUSES or attempt == tries - 1:
                resp.raise_for_status()
                return resp
        except httpx.TransportError:
            if attempt == tries - 1:
                raise
        time.sleep(wait * (attempt + 1))
    raise AssertionError("unreachable")


def fetch_ga(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    pause: float = 1.0,
    wait: float = 10.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Pull the page, the report definition, the schema, the card and the SNAP table, and archive all
    five when the table's rows or the card's value differ from the last archived capture's.

    Nothing is written until every response is in hand and has passed its check. A capture whose
    table is already archived under this fetch date is complete, and the run does nothing; one
    that stopped before the table is resumed, reusing what the day already holds."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    today = {
        r.url: r for r in read_log(raw_dir / "fetch_log.jsonl")
        if r.source_id == SOURCE_ID and r.fetch_date == fetch_date.isoformat() and r.path
    }
    if TABLE_URL in today:
        log(f"{SOURCE_ID}: a capture is already archived on {fetch_date}; nothing stored")
        return []
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=180.0)
    try:
        page = _send(client, "GET", PAGE_URL, wait=wait)
        key = resource_key(page.text)
        auth = {"X-PowerBI-ResourceKey": key}
        time.sleep(pause)
        report = _send(client, "GET", report_url(key), headers=auth, wait=wait)
        model_id, refreshed = model(report.content)
        time.sleep(pause)
        schema = _send(client, "POST", SCHEMA_URL, headers=auth, body={"modelIds": [model_id], "userPreferredLocale": "en-US"}, wait=wait)
        require_columns(schema.content)
        time.sleep(pause)
        card = _send(client, "POST", QUERY_URL, headers=auth, body=card_body(model_id), wait=wait)
        as_of = updated_as_of(card.content)
        time.sleep(pause)
        table = _send(client, "POST", QUERY_URL, headers=auth, body=table_body(model_id), wait=wait)
        rows = table_rows(table.content)
    finally:
        if own:
            client.close()
    log(f"{SOURCE_ID}: key {key}, model {model_id} last refreshed {refreshed}, updated as of {as_of!r}, {len(rows)} rows")

    prior = last_capture(raw_dir)
    note = changed_query(prior[0]) if prior is not None else None
    if note is not None:
        log(f"{SOURCE_ID}: {note}")
    elif prior is not None and fingerprint(*prior) == fingerprint(table.content, card.content):
        log(f"{SOURCE_ID}: the table and the card are unchanged since the last capture; nothing stored")
        return []

    # The table last: its log line is what says the capture is whole.
    files = (
        (PAGE_URL, PAGE_FILE, page), (report_url(key), REPORT_FILE, report), (schema_url(model_id), SCHEMA_FILE, schema),
        (CARD_URL, CARD_FILE, card), (TABLE_URL, TABLE_FILE, table),
    )
    return [
        today.get(url) or archive_bytes(
            SOURCE_ID, url, resp.content, raw_dir=raw_dir, fetch_date=fetch_date, filename=name, status=resp.status_code,
            content_type=resp.headers.get("content-type"), etag=resp.headers.get("etag"),
            last_modified=resp.headers.get("last-modified"), user_agent=USER_AGENT, note=note if url == TABLE_URL else None,
        )
        for url, name, resp in files
    ]
