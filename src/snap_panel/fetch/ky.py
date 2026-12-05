"""Kentucky: the CHFS/DCBS SNAP Tableau dashboards, captured through the vizql session API.

The dashboards keep a rolling 12 months and have no export, so each capture
is a vintage of the whole window (docs/sources/ky.md). A capture replays one
guest session per view and archives every response of it, in order:

- Household view: `startSession`, `bootstrapSession` (the default month, the
  latest, with its 120-county map), then `set-parameter-value` once for each
  other month the month parameter lists, each answer carrying that month's
  map. Households for all 120 counties and every month.
- Demographic view: the same opening, then `set-parameter-value` once for
  each county the County parameter lists, each answer carrying that county's
  12-month persons trend and the latest month's age tiles.

A session's data dictionary arrives in numbered segments: most responses add
one, a segment sent again replaces the old one, and a segment sent as null is
deleted (docs/sources/ky.md, section 1). So a later response cannot be read
without the ones before it. That is why a
view is archived only after its whole session has succeeded, and why any
failure restarts the session rather than retrying one request: a retried
request whose first answer was lost would leave a gap in the dictionary.
Files are numbered in request order (`household_002_...`) for the replay.

The responses run to 1 to 2.3 MB each, about 117 MB a capture, and their
bytes differ between sessions even when the data has not changed, so the
archiver's dedupe cannot recognize an unchanged dashboard. Two measures keep
the weekly run small. Each response is stored gzipped (`archive.gzip_bytes`, the
LAUS precedent; the fetch log's sha256 and size describe the .gz), about
17 MB a capture. And a capture happens only when the dashboard has changed:
the values in both bootstraps' data dictionaries (months, statewide trends,
the latest month's county map) are compared with the last archived
bootstraps', and an unchanged dashboard stores nothing. `force` captures
regardless.

The workbook and view come from the `<tableau-viz>` embed on each CHFS page,
since the ids change on republication; the parameters come from the
bootstrap. `dashboard.chfs.ky.gov` serves an incomplete certificate chain, so
requests go through `ssl_context()`, which trusts the missing DigiCert
intermediate shipped in `fetch/certs/` alongside the usual roots; nothing
here turns verification off.
"""

from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import re
import ssl
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
from urllib.parse import quote

import certifi
import httpx

from snap_panel.fetch.archive import USER_AGENT, FetchRecord, archive_bytes, download, gzip_bytes, read_log
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.paths import RAW_DIR

SOURCE_ID = "ky"
HOST = "https://dashboard.chfs.ky.gov"
PAGES = "https://www.chfs.ky.gov/agencies/dcbs/dfs/nab/Pages/"
LANDING_URL = f"{PAGES}snapkentuckydata.aspx"

# The intermediate the host leaves out of its chain, fetched once from
# http://cacerts.digicert.com/DigiCertGlobalG2TLSRSASHA2562020CA1-1.crt
# (DER, 1,228 bytes, 2026-10-24) and checked to chain to DigiCert Global Root
# G2 in certifi's bundle. Valid to 2031-03-29.
INTERMEDIATE = Path(__file__).parent / "certs" / "DigiCertGlobalG2TLSRSASHA2562020CA1-1.crt"
INTERMEDIATE_SHA256 = "c8025f9fc65fdfc95b3ca8cc7867b9a587b5277973957917463fc813d0b625a9"

_EMBED = re.compile(r"""<tableau-viz\b[^>]*\bsrc=['"]https://dashboard\.chfs\.ky\.gov/views/([^/'"]+)/([^/'"?]+)""")


@dataclass(frozen=True)
class View:
    key: str  # file name prefix
    page_url: str  # the CHFS page that embeds the view
    workbook: str  # last seen in the embed, used when the page cannot be read
    view: str
    sheet_id: str
    parameter: str  # caption of the parameter the capture steps through


VIEWS = (
    View("household", f"{PAGES}householdsummary.aspx", "SNAPHouseholdSummary_Dashboard_17441192063230", "SNAPHouseholdDashboard",
         "SNAP Household Dashboard", "MonthYear Parameter"),
    View("demographic", f"{PAGES}demographicsummary.aspx", "SNAPDemographicSummary_Dashboard_17441188149910", "SNAPDemographicsDashboard",
         "SNAP Demographics Dashboard", "County Parameter"),
)


def ssl_context() -> ssl.SSLContext:
    """certifi's roots plus the shipped DigiCert intermediate, with verification and hostname checks on."""
    der = INTERMEDIATE.read_bytes()
    if hashlib.sha256(der).hexdigest() != INTERMEDIATE_SHA256:
        raise RuntimeError(f"{INTERMEDIATE} does not have sha256 {INTERMEDIATE_SHA256}")
    ctx = ssl.create_default_context(cafile=certifi.where())
    ctx.load_verify_locations(cadata=der)
    return ctx


def discover_view(html: str) -> tuple[str, str]:
    """(workbook, view) from a CHFS page's `<tableau-viz src=...>` embed."""
    m = _EMBED.search(html)
    if not m:
        raise RefusedBytes("no dashboard.chfs.ky.gov <tableau-viz> embed on the page")
    return m.group(1), m.group(2)


def split_parts(data: bytes) -> list[dict]:
    """The JSON parts of a length-prefixed bootstrap body (`<n>;{...}<n>;{...}`)."""
    text = data.decode("utf-8")
    parts, i = [], 0
    try:
        while i < len(text):
            j = text.index(";", i)
            n = int(text[i:j])
            parts.append(json.loads(text[j + 1 : j + 1 + n]))
            i = j + 1 + n
    except ValueError as e:
        raise RefusedBytes(f"not a length-prefixed bootstrap at offset {i}: {text[i:i + 80]!r}") from e
    if len(parts) < 2 or "secondaryInfo" not in parts[1]:
        raise RefusedBytes(f"bootstrap has {len(parts)} parts and no secondaryInfo")
    return parts


def parameter(bootstrap: bytes, caption: str) -> tuple[str, list[str], str]:
    """(field name, listed values, current value) of the parameter control captioned `caption`."""
    zones = split_parts(bootstrap)[0]["worldUpdate"]["applicationPresModel"]["workbookPresModel"]["dashboardPresModel"]["zones"]
    for zone in zones.values():
        pc = zone.get("presModelHolder", {}).get("parameterControl")
        if pc and pc.get("fieldCaption") == caption:
            return pc["parameterName"], list(pc["formattedValues"]), pc["formattedValue"]
    raise RefusedBytes(f"bootstrap has no parameter control captioned {caption!r}")


def fingerprint(bootstrap: bytes) -> str:
    """A digest of the distinct values in the bootstrap's data dictionary, by type.

    Two sessions of an unchanged dashboard give the same digest although their
    bytes differ (checked 2026-10-24). Values are taken as sets so the way the
    server splits the dictionary into segments does not matter."""
    dd = split_parts(bootstrap)[1]["secondaryInfo"]["presModelMap"]["dataDictionary"]["presModelHolder"]["genDataDictionaryPresModel"]
    values: dict[str, set[str]] = {}
    for segment in dd["dataSegments"].values():
        for col in segment["dataColumns"]:
            values.setdefault(col["dataType"], set()).update(map(str, col["dataValues"]))
    return hashlib.sha256(json.dumps({k: sorted(v) for k, v in sorted(values.items())}).encode()).hexdigest()


@dataclass
class Captured:
    name: str  # file name without the view prefix and sequence number
    url: str
    gz: bytes
    status: int
    content_type: str | None


@dataclass
class Session:
    view: View
    workbook: str
    view_name: str
    session_id: str
    bootstrap: bytes
    captured: list[Captured] = field(default_factory=list)

    @property
    def base(self) -> str:
        return f"{HOST}/vizql/w/{self.workbook}/v/{self.view_name}"


def _post(client: httpx.Client, url: str, **kwargs) -> httpx.Response:
    resp = client.post(url, headers={"User-Agent": USER_AGENT}, **kwargs)
    resp.raise_for_status()
    return resp


def _keep(session: Session, name: str, url: str, resp: httpx.Response) -> None:
    session.captured.append(Captured(name, url, gzip_bytes(resp.content), resp.status_code, resp.headers.get("content-type")))


def open_session(client: httpx.Client, view: View, workbook: str, view_name: str) -> Session:
    """startSession and bootstrapSession for one view."""
    base = f"{HOST}/vizql/w/{workbook}/v/{view_name}"
    start_url = f"{base}/startSession/viewing?:embed=y&:showVizHome=no"
    start = _post(client, start_url)
    session_id = start.headers.get("x-session-id")
    if not session_id:
        raise RefusedBytes(f"{start_url} answered without an X-Session-Id")
    boot_url = f"{base}/bootstrapSession/sessions/{session_id}"
    boot = _post(client, boot_url, data={"sheet_id": view.sheet_id})
    split_parts(boot.content)
    session = Session(view, workbook, view_name, session_id, boot.content)
    _keep(session, "startSession.json", start_url, start)
    _keep(session, "bootstrapSession.txt", boot_url, boot)
    return session


def step_through(client: httpx.Client, session: Session, *, pause: float, log: Callable[[str], None]) -> None:
    """set-parameter-value for every value of the view's parameter but the current one, keeping each answer.

    An answer whose parameter control does not show the value asked for is
    refused: the server answers 200 to a value outside the list."""
    name, values, current = parameter(session.bootstrap, session.view.parameter)
    log(f"{SOURCE_ID}: {session.view.key} {session.view.parameter} lists {len(values)} values {values[0]}..{values[-1]}, current {current}")
    url = f"{session.base}/sessions/{session.session_id}/commands/tabdoc/set-parameter-value"
    for value in values:
        if value == current:
            continue
        time.sleep(pause)
        resp = _post(client, url, files={"globalFieldName": (None, name), "valueString": (None, value), "useUsLocale": (None, "true")})
        try:
            got = json.loads(resp.content)["vqlCmdResponse"]["cmdResultList"][0]["commandReturn"]["parameterControl"]["formattedValue"]
        except (ValueError, KeyError, IndexError, TypeError) as e:
            raise RefusedBytes(f"set-parameter-value {value!r}: no parameter control in the answer: {resp.content[:120]!r}") from e
        if got != value:
            raise RefusedBytes(f"set-parameter-value {value!r}: the answer shows {got!r}")
        _keep(session, re.sub(r"[^A-Za-z0-9]+", "_", value) + ".json", f"{url}#{quote(value)}", resp)


def last_bootstrap(raw_dir: Path, view: View) -> bytes | None:
    """The view's most recently archived bootstrap, decompressed, or None."""
    suffix = f"/{view.key}_001_bootstrapSession.txt.gz"
    recs = [r for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path and r.path.endswith(suffix)]
    if not recs:
        return None
    path = raw_dir.parents[1] / recs[-1].path
    return gzip.decompress(path.read_bytes()) if path.exists() else None


def _archive_session(session: Session, *, raw_dir: Path, fetch_date: dt.date) -> list[FetchRecord]:
    return [
        archive_bytes(
            SOURCE_ID, c.url, c.gz, raw_dir=raw_dir, fetch_date=fetch_date, filename=f"{session.view.key}_{i:03d}_{c.name}.gz",
            status=c.status, content_type=c.content_type, user_agent=USER_AGENT,
        )
        for i, c in enumerate(session.captured)
    ]


def fetch_ky(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    force: bool = False,
    tries: int = 3,
    pause: float = 0.5,
    wait: float = 30.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Capture both views when the dashboard has changed since the last capture (or with `force`).

    A view already archived under this fetch date is skipped, so a rerun the
    same day finishes what a failed run left. A session that fails is begun
    again, up to `tries` times, waiting `wait` seconds and then more; the
    household view is archived before the demographic one starts, and
    survives its failure."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(verify=ssl_context(), follow_redirects=True, timeout=120.0)
    today = [r for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.fetch_date == fetch_date.isoformat() and r.path]
    try:
        pages: dict[str, tuple[httpx.Response, str]] = {}
        targets: dict[str, tuple[str, str]] = {}
        for view in VIEWS:
            try:
                resp, agent = download(view.page_url, client=client)
                resp.raise_for_status()
                pages[view.page_url] = resp, agent
                targets[view.key] = discover_view(resp.text)
            except (httpx.HTTPError, RefusedBytes) as e:
                log(f"{SOURCE_ID}: {view.page_url}: {e}; using the last known view {view.workbook}/{view.view}")
                targets[view.key] = (view.workbook, view.view)

        todo = [v for v in VIEWS if not any(f"/{v.key}_" in r.path for r in today)]
        opened: dict[str, Session | None] = {}
        for v in todo:
            try:
                opened[v.key] = open_session(client, v, *targets[v.key])
            except (httpx.HTTPStatusError, httpx.TransportError, RefusedBytes) as e:
                log(f"{SOURCE_ID}: {v.key} session failed ({e}); counted as changed")
                opened[v.key] = None
        changed = [
            v.key for v in todo
            if opened[v.key] is None or (prior := last_bootstrap(raw_dir, v)) is None or fingerprint(prior) != fingerprint(opened[v.key].bootstrap)
        ]
        if not todo or not (changed or force):
            log(f"{SOURCE_ID}: dashboard unchanged since the last capture; nothing stored" if todo else f"{SOURCE_ID}: both views already archived on {fetch_date}")
            return []
        log(f"{SOURCE_ID}: capturing ({'forced' if force and not changed else 'changed: ' + ', '.join(changed)})")

        records = []
        if LANDING_URL not in {r.url for r in today}:
            try:
                resp, agent = download(LANDING_URL, client=client)
                resp.raise_for_status()
                pages[LANDING_URL] = resp, agent
            except httpx.HTTPError as e:
                log(f"{SOURCE_ID}: {LANDING_URL} not archived: {e}")
        for url, (resp, agent) in pages.items():
            if url not in {r.url for r in today}:
                records.append(archive_bytes(
                    SOURCE_ID, url, resp.content, raw_dir=raw_dir, fetch_date=fetch_date, filename=url.rsplit("/", 1)[1].replace(".aspx", ".html"),
                    status=resp.status_code, content_type=resp.headers.get("content-type"), user_agent=agent,
                ))

        for view in todo:
            session = opened[view.key]
            for attempt in range(tries):
                try:
                    if session is None:
                        session = open_session(client, view, *targets[view.key])
                    step_through(client, session, pause=pause, log=log)
                    break
                except (httpx.HTTPStatusError, httpx.TransportError, RefusedBytes) as e:
                    if attempt == tries - 1:
                        raise
                    log(f"{SOURCE_ID}: {view.key} session failed ({e}); beginning it again")
                    session = None
                    time.sleep(wait * (attempt + 1))
            records += _archive_session(session, raw_dir=raw_dir, fetch_date=fetch_date)
            log(f"{SOURCE_ID}: {view.key} archived, {len(session.captured)} responses")
        return records
    finally:
        if own:
            client.close()
