"""Montana: the DPHHS Public Assistance dashboard on Tableau Server, read through its session API.

The dashboard has no file and no working export (docs/sources/mt.md), so a
fetch makes the calls a browser makes: a GET of the view for its cookies,
`startSession/viewing`, `bootstrapSession`, then commands. For each type of
the "Select Type" parameter it sets the parameter where the session is not
already on it, filters County to each of the 56 Census county names, then
to "State Totals" (re-selecting the value already selected returns nothing,
so State Totals, the default, comes after the counties), then to every
member at once, the check that no other member carries data.

`parse/mt.py` replays the responses in order: a response's values are
indexes into a dictionary the session accumulates, so no response can be
read without the ones before it. A session is therefore archived whole or
not at all. Each response is decoded as it arrives, and one that does not
show the selection asked for (an unknown name answers with no data) stops
the session. A dropped connection or an error status abandons the session,
because the server may have applied the command and a repeat would not be
the same request, and a fresh session starts after a wait. Only a session
that completes is written, through `archive_bytes`, in step order, so its
log lines' `fetched_at` is when it was written, minutes after the first
request.

The session's URLs carry its id, so each response is logged against the
view's VizQL path with a fragment naming the step, the type and the unit
(`.../commands/tabdoc/categorical-filter#step=004&type=Recipients&unit=Big+Horn`),
and its file is named `<HHMMSS>_<step>_<command>_<type>_<unit>` from the
session's start, so a second session the same day never meets the first's
files.
"""

from __future__ import annotations

import datetime as dt
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

from snap_panel.fetch.archive import USER_AGENT, FetchRecord, archive_bytes
from snap_panel.paths import RAW_DIR

SOURCE_ID = "mt"
HOST = "https://tableau-ext.mt.gov"
VIEW = "/t/HHS/views/PublicAssistance/PublicAssistance"
EMBED = "?:embed=y&:showVizHome=no"
VIEW_URL = f"{HOST}{VIEW}{EMBED}"
VIZQL = f"{HOST}/vizql/t/HHS/w/PublicAssistance/v/PublicAssistance"
START_URL = f"{VIZQL}/startSession/viewing{EMBED}"
BOOTSTRAP_URL = f"{VIZQL}/bootstrapSession"
DASHBOARD = "PublicAssistance"
TYPE_FIELD = "[Parameters].[Parameter 1]"
PORT = json.dumps({"w": 1600, "h": 1200})


def step_url(command: str, step: int, type_: str | None = None, unit: str | None = None) -> str:
    """The URL a response is logged against: the view's VizQL path, the command, and a fragment that is never sent."""
    query = {"step": f"{step:03d}"} | ({"type": type_} if type_ else {}) | ({"unit": unit} if unit else {})
    return f"{VIZQL}/commands/{command}#{urlencode(query)}"


def step_of(url: str) -> dict[str, str]:
    """step, type and unit from a logged URL's fragment."""
    return {k: v[0] for k, v in parse_qs(urlparse(url).fragment).items()}


def _filename(stamp: str, step: int, command: str, type_: str | None, unit: str | None, suffix: str = ".json") -> str:
    parts = [stamp, f"{step:03d}", command.split("/")[-1]] + [p.replace(" ", "-").replace("(", "").replace(")", "") for p in (type_, unit) if p]
    return "_".join(parts) + suffix


@dataclass(frozen=True)
class Response:
    """One response held until its session completes."""
    url: str  # as logged
    filename: str
    status: int
    content_type: str | None
    data: bytes


def run_session(client: httpx.Client, counties: list[str], *, pause: float, log: Callable[[str], None]) -> list[Response]:
    """One whole session's responses, each decoded and checked against the selection it asked for."""
    from snap_panel.parse.common import ParseError
    from snap_panel.parse.mt import ALL_MEMBERS, COUNTY, STATE_TOTALS, TYPES, Session

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%H%M%S")
    session = Session()
    out: list[Response] = []

    def keep(url: str, filename: str, resp: httpx.Response, expect: tuple[str, str] | None) -> list:
        resp.raise_for_status()
        views = session.apply(resp.content, label=filename) if not filename.endswith("_startSession.json") else []
        if expect is not None and [(v.type, v.unit) for v in views] != [expect]:
            raise ParseError(f"mt: {filename} asked for {expect}, the response shows {[(v.type, v.unit) for v in views] or 'no data'}")
        out.append(Response(url, filename, resp.status_code, resp.headers.get("content-type"), resp.content))
        return views

    client.get(VIEW_URL).raise_for_status()
    resp = client.post(START_URL)
    keep(START_URL, f"{stamp}_000_startSession.json", resp, None)
    start = resp.json()
    sid, root = start["sessionid"], start["vizql_root"]
    resp = client.post(
        f"{HOST}{root}/bootstrapSession/sessions/{sid}",
        data={"sheet_id": DASHBOARD, "worksheetPortSize": PORT, "dashboardPortSize": PORT, "clientDimension": PORT},
    )
    boot = keep(BOOTSTRAP_URL, f"{stamp}_001_bootstrapSession.txt", resp, None)
    if [v.unit for v in boot] != [STATE_TOTALS]:
        raise ParseError(f"mt: the bootstrap shows {[(v.type, v.unit) for v in boot]}, expected one State Totals view")
    current = (boot[0].type, boot[0].unit)
    step = 1

    def command(name: str, fields: dict[str, str], type_: str, unit: str | None, expect: tuple[str, str]) -> None:
        nonlocal step, current
        step += 1
        time.sleep(pause)
        resp = client.post(f"{HOST}{root}/sessions/{sid}/commands/{name}", files={k: (None, v) for k, v in fields.items()})
        keep(step_url(name, step, type_, unit), _filename(stamp, step, name, type_, unit), resp, expect)
        current = expect

    for type_ in TYPES:
        if current[0] != type_:
            command("tabdoc/set-parameter-value", {"globalFieldName": TYPE_FIELD, "valueString": type_, "useUsLocale": "false"}, type_, None, (type_, current[1]))
        for unit in counties + [STATE_TOTALS, ALL_MEMBERS]:
            fields = {"visualIdPresModel": json.dumps({"worksheet": "Title", "dashboard": DASHBOARD}), "globalFieldName": COUNTY[0], "membershipTarget": "filter"}
            if unit == ALL_MEMBERS:
                fields |= {"filterValues": "[]", "filterUpdateType": "filter-all"}
            else:
                fields |= {"filterValues": json.dumps([unit]), "filterUpdateType": "filter-replace"}
            command("tabdoc/categorical-filter", fields, type_, unit, (type_, unit))
        log(f"{SOURCE_ID}: {type_}: {len(counties)} counties, State Totals and all members read (step {step})")
    return out


def fetch_mt(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    county_codes_path: Path | None = None,
    pause: float = 0.3,
    tries: int = 3,
    wait: float = 60.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Run sessions until one completes (at most `tries`, `wait` seconds apart, growing), then archive it."""
    from snap_panel.parse.mt import county_fips

    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    counties = sorted(county_fips(county_codes_path))
    for attempt in range(tries):
        # A new client per session: the cookies belong to the session.
        c = client or httpx.Client(follow_redirects=True, timeout=120.0, headers={"User-Agent": USER_AGENT})
        try:
            responses = run_session(c, counties, pause=pause, log=log)
            break
        except (httpx.TransportError, httpx.HTTPStatusError) as e:
            if attempt == tries - 1:
                raise
            log(f"{SOURCE_ID}: session abandoned ({type(e).__name__}: {e}); a new one in {wait * (attempt + 1):.0f}s")
            time.sleep(wait * (attempt + 1))
        finally:
            if client is None:
                c.close()
    return [
        archive_bytes(
            SOURCE_ID, r.url, r.data, raw_dir=raw_dir, fetch_date=fetch_date, filename=r.filename, status=r.status,
            content_type=r.content_type, user_agent=USER_AGENT,
        )
        for r in responses
    ]
