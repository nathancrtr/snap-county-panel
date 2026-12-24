"""Missouri: DSS's "FSD/MHD Monthly Published Reports" Tableau dashboard, read through its session API.

The monthly PDF (fetch/mo.py) stops at May 2026. The dashboard embedded at
PAGE_URL carries the same tables on. The page's own script asks TOKEN_URL for
a guest token, which that address gives every visitor and any origin
(`access-control-allow-origin: *`), and signs the visitor in with it; without
the token the server answers 401 and points to a sign-in page. A fetch makes
the same calls with the project's agent and no credential of its own: the
token, `auth/embed/signin`, then for each of the three county tables
`startSession/viewing`, `bootstrapSession` (the latest month, all 117 rows),
and one `categorical-filter` command per earlier month. The routing header
`Global-Session-Header` from a session's start goes with its later calls, as
the page sends it; without it the server answers 410.

The walk goes back from the latest month to the first the table offers when
nothing is archived (January 2025 for Tables 9 and 10, and for Table 8 January
2026, later than the table's own first month: FIRST_READ), and otherwise
RECENT months, or further when the archive is further behind. `all_months` walks the whole list. A response whose DATE filter does
not show the month asked for stops the run.

A table's responses can only be read in order from its bootstrap, so a pull is
archived whole or not at all, and only when a figure in it differs from the
newest archived copy of that table and month, or is of a month not archived.
Each response is stored gzipped, some 0.3 MB of 1.2, most of it drawing data.
It is logged against its VizQL address with a fragment, never sent, that names
the pull, the table, the step, the number of steps, and the month, and its
`note` gives the time the workbook was last published. Two things are left out:
the token and its sign-in, and the `startSession` reply, which holds no figure
and names the guest account and the workbook's owner.

A session's first two responses carry a Mapbox key, Tableau's own, which it
sends every visitor for drawing maps. `redact` puts filler in its place before
a response is stored, and the log line's `note` says so. A response that still
holds a Mapbox key or a JSON web token after that stops the run before
anything is stored.

A table whose rows are not the 117 known names, or whose response holds a bare
number of five or more digits elsewhere in its dictionary or its filter's list,
stops the run, except Table 8, whose earlier months had rows headed by a number
that may identify a case. It is
left out of the pull, Tables 9 and 10 are stored with `without=8` in their
addresses, and the run ends in `TableLeftOut`, so that a person looks. Nothing
printed or stored gives the name or the number.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

from snap_panel.fetch.archive import USER_AGENT, FetchRecord, archive_bytes, gzip_bytes, read_log
from snap_panel.paths import RAW_DIR

SOURCE_ID = "mo"
PAGE_URL = "https://dss.mo.gov/press/fsd-monthlypublishedreports"
TOKEN_URL = "https://webservices.mo.gov/oa/tableau-jwt"
HOST = "https://dataviz.mo.gov"
SITE = "missouri"
SIGNIN_URL = f"{HOST}/vizportal/api/web/v1/auth/embed/signin"
VIZQL = f"{HOST}/vizql/t/{SITE}/w/MonthlyPublishedReporting-FSDMHD/v/"
EMBED = "?:embed=y&:showVizHome=no"
ROUTE = "Global-Session-Header"
PORT = json.dumps({"w": 1600, "h": 1200})
# The first month asked for, where it is later than the first the table offers. Before January 2026
# Table 8 has, in several months, a row headed by an eight-digit number where a county's name
# belongs, with one application in it (seen 2026-12-24). The number may identify a case, so those
# months are kept out of the public archive; the PDF reports carry them.
FIRST_READ = {8: "2026-01"}
RECENT = 6  # months re-read on every run, for a revision or the expedited column that arrives mid-month


# The map key by its field's name, so that a new key is redacted as this one is; the quotes may be
# escaped, where a response carries JSON inside a string.
_MAP_KEY = re.compile(rb'(mapboxAccessToken\\*"\s*:\s*\\*")([^"\\]+)')
_FILLER = b"x"
# A Mapbox key (public, secret, or temporary) or a JSON web token, wherever it is.
_SECRET = re.compile(rb"(?<![A-Za-z0-9])[pst]k\.[\w-]{20,}|eyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}")
REDACTED_NOTE = "Tableau's Mapbox key (mapboxAccessToken) replaced with filler of its length before archiving"


def redact(data: bytes, label: str) -> tuple[bytes, bool]:
    """(the response without its map key, whether it had one). The filler is as long as the key, since a
    bootstrap's frames state their length; the same response always gives the same bytes. Refuses, without
    printing it, a key or token the field's name does not find."""
    out, n = _MAP_KEY.subn(lambda m: m[1] + _FILLER * len(m[2]), data)
    if _SECRET.search(out):
        raise RuntimeError(f"{label}: the response still holds a Mapbox key or a JSON web token after redaction; nothing is stored")
    return out, n > 0


def previous(month: str) -> str:
    y, m = map(int, month.split("-"))
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


def label_of(month: str) -> str:
    """'2026-06' -> 'June 2026', the form the DATE filter takes."""
    return dt.date.fromisoformat(f"{month}-01").strftime("%B %Y")


def walk(latest: str, first: str, archived: set[str], *, all_months: bool = False) -> list[str]:
    """The months to ask for after `latest`, newest first."""
    out, month = [], latest
    newest = max(archived, default="")
    while month > first:
        month = previous(month)
        if not all_months and newest and len(out) >= RECENT - 1 and month <= newest:
            break
        out.append(month)
    return out


def step_url(view: str, command: str, **fragment: str) -> str:
    return f"{VIZQL}{view}/{command}#{urlencode(fragment)}"


def step_of(url: str) -> dict[str, str]:
    """pull, table, step, of, month, and `without` where a table was left out, from a logged URL's fragment."""
    return {k: v[0] for k, v in parse_qs(urlparse(url).fragment).items()}


@dataclass(frozen=True)
class Response:
    """One response held until its pull completes."""
    view: str
    table: int
    command: str
    month: str
    status: int
    content_type: str | None
    data: bytes
    published: str  # when the workbook was last published, from the session's start


class TableLeftOut(RuntimeError):
    """The pull was stored without Table 8. `records` are the ones stored."""

    def __init__(self, message: str, records: list[FetchRecord]) -> None:
        super().__init__(message)
        self.records = records


def named(resp: httpx.Response, what: str, *keys: str) -> list[str]:
    """The named strings of a JSON reply. A reply without them (a maintenance page, an error) is refused, and
    its text is not printed, since it may hold the token."""
    from snap_panel.parse.common import ParseError

    try:
        got = [resp.json()[k] for k in keys]
    except (ValueError, KeyError, TypeError):
        got = []
    if not got or not all(isinstance(v, str) and v for v in got):
        raise ParseError(f"mo: {what} answered {resp.status_code} without {' and '.join(keys)}")
    return got


def sign_in(client: httpx.Client) -> None:
    """The guest token the public page gives every visitor, traded for the session cookie."""
    resp = client.get(TOKEN_URL)
    resp.raise_for_status()
    (token,) = named(resp, "the guest token's address", "jwt")
    client.post(SIGNIN_URL, json={"siteName": SITE, "jwt": token}).raise_for_status()


def read_table(client: httpx.Client, table, archived: set[str], *, all_months: bool, pause: float, log: Callable[[str], None]) -> tuple[list[Response], list]:
    """One table's session: its responses in order, and the page each shows."""
    from snap_panel.parse.common import ParseError
    from snap_panel.parse.mo_dashboard import TableSession

    client.headers.pop(ROUTE, None)
    start = client.post(f"{VIZQL}{table.view}/startSession/viewing{EMBED}", headers={"Accept": "application/json"})
    if start.status_code in (301, 302, 303, 401, 403):
        raise ParseError(f"mo: {table.view} answered {start.status_code} and points to {urlparse(start.headers.get('location', '')).netloc or 'no page'}; the guest token no longer opens it")
    start.raise_for_status()
    client.headers[ROUTE] = start.headers.get(ROUTE, "")
    root, sid, published = named(start, f"{table.view}'s session", "vizql_root", "sessionid", "workbookLastPublishedAt")
    session = TableSession(table)
    responses, pages = [], []

    def keep(resp: httpx.Response, command: str, asked: str | None):
        resp.raise_for_status()
        page, shown = session.read(resp.content, label=f"mo dashboard {table.view} {asked or 'bootstrap'}")
        if asked is not None and page.month != asked:
            raise ParseError(f"mo: {table.view} asked for {asked}, the response shows {page.month}")
        responses.append(Response(table.view, table.number, command, page.month, resp.status_code, resp.headers.get("content-type"), resp.content, published))
        pages.append(page)
        return shown

    time.sleep(pause)
    shown = keep(client.post(
        f"{HOST}{root}/bootstrapSession/sessions/{sid}",
        data={"sheet_id": table.dashboard, "worksheetPortSize": PORT, "dashboardPortSize": PORT, "clientDimension": PORT},
    ), "bootstrapSession", None)
    months = walk(shown.month, max(shown.first_month, FIRST_READ.get(table.number, "")), archived, all_months=all_months)
    for month in months:
        time.sleep(pause)
        fields = {
            "visualIdPresModel": json.dumps({"worksheet": table.worksheet, "dashboard": table.dashboard}),
            "globalFieldName": shown.field, "membershipTarget": "filter",
            "filterValues": json.dumps([label_of(month)]), "filterUpdateType": "filter-replace",
        }
        keep(client.post(f"{HOST}{root}/sessions/{sid}/commands/tabdoc/categorical-filter", files={k: (None, v) for k, v in fields.items()}),
             "commands/tabdoc/categorical-filter", month)
    log(f"{SOURCE_ID}: Table {table.number}: {len(pages)} months, {pages[-1].month} to {pages[0].month} (the list starts {shown.first_month})")
    return responses, pages


def fetch_mo_dashboard(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    all_months: bool = False,
    pause: float = 1.5,
    tries: int = 3,
    wait: float = 60.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """One pull of the three county tables, archived when a figure in it is new or changed.

    Raises TableLeftOut, once the other two are archived, when Table 8 is refused as UnknownRows."""
    from snap_panel.parse.common import ParseError
    from snap_panel.parse.mo_dashboard import MAY_BE_LEFT_OUT, TABLES, UnknownRows, differences, newest_pages, sort_pulls

    now = dt.datetime.now(dt.timezone.utc)
    fetch_date = fetch_date or now.date()
    whole, incomplete = sort_pulls(read_log(raw_dir / "fetch_log.jsonl"))
    archived, _ = newest_pages(whole, raw_dir.parents[1])
    # A pull that a stopped fetch left incomplete counts for nothing here, and `parse mo` passes over it once a later one is whole.
    owed = [i for i in incomplete if not whole or i[:2] > (whole[-1].fetch_date, whole[-1].pull)]
    for attempt in range(tries):
        # A new client per try: the cookies belong to one sign-in.
        c = client or httpx.Client(timeout=120.0, headers={"User-Agent": USER_AGENT})
        try:
            sign_in(c)
            read, left_out = [], None
            for t in TABLES:
                try:
                    read.append(read_table(c, t, {m for n, m in archived if n == t.number}, all_months=all_months, pause=pause, log=log))
                except UnknownRows as e:
                    if t.number != MAY_BE_LEFT_OUT:
                        raise
                    left_out = f"Table {t.number} is left out of this pull, for a person to look at: {e}"
                    log(f"{SOURCE_ID}: {left_out}")
            break
        except (httpx.TransportError, httpx.HTTPStatusError) as e:
            if attempt == tries - 1:
                raise
            log(f"{SOURCE_ID}: pull abandoned ({type(e).__name__}: {e}); a new one in {wait * (attempt + 1):.0f}s")
            time.sleep(wait * (attempt + 1))
        finally:
            if client is None:
                c.close()
    latest = {pages[0].month for _, pages in read}
    if len(latest) != 1:
        raise ParseError(f"mo: the dashboard's tables open on different months, {sorted(latest)}")
    changed = [p for _, pages in read for p in pages
               if (p.table, p.month) not in archived or differences(archived[(p.table, p.month)].values, p.values)]
    if not changed and not owed:
        log(f"{SOURCE_ID}: dashboard unchanged since the last pull; nothing stored")
        if left_out:
            raise TableLeftOut(left_out, [])
        return []
    log(f"{SOURCE_ID}: {len(changed)} table-months are new or changed" + (f"; the pull of {owed[-1][0]} was left incomplete, so this one is stored whole" if owed else ""))
    pull = now.strftime("%H%M%S")
    # Every response is redacted, or refused, before the first is stored.
    clean = {(r.table, r.month): redact(r.data, f"mo: Table {r.table} {r.month}") for responses, _ in read for r in responses}
    without = {"without": str(MAY_BE_LEFT_OUT)} if left_out else {}
    records = [
        archive_bytes(
            SOURCE_ID, step_url(r.view, r.command, pull=pull, table=str(r.table), step=f"{i:03d}", of=str(len(responses)), month=r.month, **without),
            gzip_bytes(clean[(r.table, r.month)][0]), raw_dir=raw_dir, fetch_date=fetch_date, filename=f"{pull}_table{r.table:02d}_{i:03d}_{r.month}.json.gz",
            status=r.status, content_type=r.content_type, user_agent=USER_AGENT,
            note=f"workbook last published {r.published}" + (f"; {REDACTED_NOTE}" if clean[(r.table, r.month)][1] else ""),
        )
        for responses, _ in read for i, r in enumerate(responses)
    ]
    if left_out:
        raise TableLeftOut(left_out, records)
    return records
