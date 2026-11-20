"""Kentucky's fetcher: the TLS context, and the session capture against a mocked Tableau Server."""

import datetime as dt
import gzip
import json
import re
import ssl
from pathlib import Path

import httpx
import pytest

from snap_panel.fetch import ky
from snap_panel.fetch.archive import read_log
from snap_panel.fetch.ky import HOST, LANDING_URL, VIEWS, fetch_ky, fingerprint, parameter, ssl_context
from snap_panel.fetch.wayback import RefusedBytes

FIX = Path(__file__).parent / "fixtures" / "ky"
MONTHS = ["August 2026", "September 2026", "October 2026"]
COUNTIES = ["Statewide", "Adair", "Allen"]
HH, DEMO = VIEWS


def test_ssl_context_trusts_the_shipped_intermediate():
    ctx = ssl_context()
    subjects = [dict(x[0] for x in c["subject"]) for c in ctx.get_ca_certs()]
    assert {"countryName": "US", "organizationName": "DigiCert Inc", "commonName": "DigiCert Global G2 TLS RSA SHA256 2020 CA1"} in subjects
    assert any(s.get("commonName") == "DigiCert Global Root G2" for s in subjects)  # the usual roots are still there
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname


def test_ssl_context_refuses_an_altered_certificate(tmp_path, monkeypatch):
    bad = tmp_path / "ca.crt"
    bad.write_bytes(ky.INTERMEDIATE.read_bytes() + b"\0")
    monkeypatch.setattr(ky, "INTERMEDIATE", bad)
    with pytest.raises(RuntimeError, match="sha256"):
        ssl_context()


def _boot(caption: str, field: str, values: list[str], data: list[int]) -> bytes:
    world = {"worldUpdate": {"applicationPresModel": {"workbookPresModel": {"dashboardPresModel": {"zones": {"7": {"presModelHolder": {
        "parameterControl": {"fieldCaption": caption, "parameterName": field, "formattedValues": values, "formattedValue": values[-1] if caption.startswith("Month") else values[0]}
    }}}}}}}}
    info = {"secondaryInfo": {"presModelMap": {"dataDictionary": {"presModelHolder": {"genDataDictionaryPresModel": {"dataSegments": {
        "0": {"dataColumns": [{"dataType": "integer", "dataValues": data}, {"dataType": "cstring", "dataValues": values}]}
    }}}}}}}
    return "".join(f"{len(s)};{s}" for s in (json.dumps(world), json.dumps(info))).encode()


class Dashboard:
    """A Tableau Server with the two views; `data` sets what the bootstraps hold."""

    def __init__(self, data=(1, 2, 3), wrong_value=False):
        self.data, self.wrong_value = list(data), wrong_value
        self.requested: list[tuple[str, str]] = []
        self.sessions = 0

    def handler(self, req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        self.requested.append((req.method, url))
        if req.method == "GET":
            for v in VIEWS:
                if url == v.page_url:
                    return httpx.Response(200, text=f"<tableau-viz id='tableau-viz' src='{HOST}/views/{v.workbook}/{v.view}' width='950'>")
            if url == LANDING_URL:
                return httpx.Response(200, text="<p>SNAP Participation Data at a Glance</p>")
            return httpx.Response(404)
        view = next(v for v in VIEWS if f"/w/{v.workbook}/v/{v.view}/" in url)
        if "/startSession/viewing" in url:
            self.sessions += 1
            return httpx.Response(200, json={"is_guest": True}, headers={"X-Session-Id": f"S{self.sessions}"})
        if "/bootstrapSession/sessions/" in url:
            assert req.content == f"sheet_id={view.sheet_id.replace(' ', '+')}".encode()
            if view is HH:
                return httpx.Response(200, content=_boot("MonthYear Parameter", "[Parameters].[Parameter 2]", MONTHS, self.data))
            return httpx.Response(200, content=_boot("County Parameter", "[Parameters].[Parameter 2]", COUNTIES, self.data))
        if url.endswith("/commands/tabdoc/set-parameter-value"):
            value = re.search(rb'name="valueString"\r\n\r\n([^\r]*)', req.content).group(1).decode()
            shown = "Elsewhere" if self.wrong_value else value
            return httpx.Response(200, json={"vqlCmdResponse": {"cmdResultList": [{"commandReturn": {"parameterControl": {"formattedValue": shown}}}]}})
        return httpx.Response(404)

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.handler))


def _fetch(raw, server, date=dt.date(2026, 10, 24), **kw):
    return fetch_ky(raw_dir=raw, fetch_date=date, client=server.client(), pause=0, wait=0, **kw)


def test_capture_requests_every_parameter_value_and_archives_the_session_in_order(tmp_path):
    raw = tmp_path / "data" / "raw"
    server = Dashboard()
    recs = _fetch(raw, server)
    hh = f"{HOST}/vizql/w/{HH.workbook}/v/{HH.view}"
    demo = f"{HOST}/vizql/w/{DEMO.workbook}/v/{DEMO.view}"
    assert server.requested == [
        ("GET", HH.page_url), ("GET", DEMO.page_url),
        ("POST", f"{hh}/startSession/viewing?:embed=y&:showVizHome=no"), ("POST", f"{hh}/bootstrapSession/sessions/S1"),
        ("POST", f"{demo}/startSession/viewing?:embed=y&:showVizHome=no"), ("POST", f"{demo}/bootstrapSession/sessions/S2"),
        ("GET", LANDING_URL),
        # Every month but the current (latest) one, then every county but Statewide.
        ("POST", f"{hh}/sessions/S1/commands/tabdoc/set-parameter-value"), ("POST", f"{hh}/sessions/S1/commands/tabdoc/set-parameter-value"),
        ("POST", f"{demo}/sessions/S2/commands/tabdoc/set-parameter-value"), ("POST", f"{demo}/sessions/S2/commands/tabdoc/set-parameter-value"),
    ]
    day = raw / "ky" / "2026-10-24"
    assert sorted(p.name for p in day.iterdir()) == sorted([
        "householdsummary.html", "demographicsummary.html", "snapkentuckydata.html",
        "household_000_startSession.json.gz", "household_001_bootstrapSession.txt.gz", "household_002_August_2026.json.gz", "household_003_September_2026.json.gz",
        "demographic_000_startSession.json.gz", "demographic_001_bootstrapSession.txt.gz", "demographic_002_Adair.json.gz", "demographic_003_Allen.json.gz",
    ])
    # Stored gzipped, the bytes as served inside.
    assert gzip.decompress((day / "household_001_bootstrapSession.txt.gz").read_bytes()) == _boot("MonthYear Parameter", "[Parameters].[Parameter 2]", MONTHS, [1, 2, 3])
    assert json.loads(gzip.decompress((day / "demographic_003_Allen.json.gz").read_bytes()))["vqlCmdResponse"]["cmdResultList"][0]["commandReturn"]["parameterControl"]["formattedValue"] == "Allen"
    by_name = {Path(r.path).name: r for r in recs}
    assert by_name["demographic_002_Adair.json.gz"].url == f"{demo}/sessions/S2/commands/tabdoc/set-parameter-value#Adair"
    assert by_name["household_003_September_2026.json.gz"].url.endswith("#September%202026")
    assert len(read_log(raw / "fetch_log.jsonl")) == 11 == len(recs)


def test_unchanged_dashboard_stores_nothing_and_a_change_is_captured(tmp_path):
    raw = tmp_path / "data" / "raw"
    _fetch(raw, Dashboard())
    server = Dashboard()
    assert _fetch(raw, server, date=dt.date(2026, 10, 31)) == []
    assert not (raw / "ky" / "2026-10-31").exists()
    assert not any(u.endswith("set-parameter-value") for _, u in server.requested)
    # The mock's later answers repeat the first capture's bytes, so the archiver logs them
    # without storing them again; the changed bootstraps are stored.
    recs = _fetch(raw, Dashboard(data=(1, 2, 4)), date=dt.date(2026, 11, 7))
    assert len(recs) == 11 and sum("set-parameter-value" in r.url for r in recs) == 4
    assert (raw / "ky" / "2026-11-07" / "demographic_001_bootstrapSession.txt.gz").exists()
    assert len(_fetch(raw, Dashboard(data=(1, 2, 4)), date=dt.date(2026, 11, 14), force=True)) == 11


def test_same_day_rerun_skips_views_already_archived(tmp_path):
    raw = tmp_path / "data" / "raw"
    _fetch(raw, Dashboard())
    server = Dashboard(data=(9,))
    assert _fetch(raw, server, force=True) == []
    assert not any("startSession" in u for _, u in server.requested)


def test_non_200_raises_and_archives_nothing(tmp_path):
    raw = tmp_path / "data" / "raw"
    server = Dashboard()
    inner = server.handler
    server.handler = lambda req: httpx.Response(500) if "/bootstrapSession/" in str(req.url) else inner(req)
    with pytest.raises(httpx.HTTPStatusError):
        _fetch(raw, server, tries=2)
    assert not (raw / "ky").exists() or not any(p.name.endswith(".gz") for p in (raw / "ky").rglob("*"))


def test_a_value_the_server_did_not_take_is_refused(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes, match="the answer shows 'Elsewhere'"):
        _fetch(raw, Dashboard(wrong_value=True), tries=2)
    assert not any(p.name.startswith("household_") for p in (raw / "ky").rglob("*"))


def test_a_dropped_request_begins_the_session_again(tmp_path):
    raw = tmp_path / "data" / "raw"
    server = Dashboard()
    inner = server.handler
    dropped = []

    def handler(req):
        if str(req.url).endswith("/sessions/S1/commands/tabdoc/set-parameter-value") and len(dropped) == 1:
            dropped.append(req)
            raise httpx.RemoteProtocolError("dropped", request=req)
        if str(req.url).endswith("/sessions/S1/commands/tabdoc/set-parameter-value"):
            dropped.append(None)  # the first set succeeds, the second is dropped
        return inner(req)

    server.handler = handler
    recs = _fetch(raw, server)
    household = [r for r in recs if "/household_" in r.path]
    # The household view is archived from its second session only (S3, after the demographic S2).
    assert [Path(r.path).name for r in household] == [
        "household_000_startSession.json.gz", "household_001_bootstrapSession.txt.gz", "household_002_August_2026.json.gz", "household_003_September_2026.json.gz",
    ]
    assert all("/S1" not in r.url for r in household) and household[1].url.endswith("/bootstrapSession/sessions/S3")


def test_parameters_and_fingerprint_on_the_archived_demographic_bootstrap():
    # The demographic view's bootstrap from the first capture (sidecar names the archive copy).
    boot = gzip.decompress((FIX / "demographic_001_bootstrapSession.txt.gz").read_bytes())
    field, counties, current = parameter(boot, "County Parameter")
    # Read by eye in docs/sources/ky.md, sections 3 and 5: Statewide and the 120 counties, title case.
    assert len(counties) == 121 and counties[:3] == ["Statewide", "Adair", "Allen"] and counties[-1] == "Woodford"
    assert {"Mccracken", "Larue"} <= set(counties) and current == "Statewide"
    assert field == "[Parameters].[Parameter 2]"
    _, months, latest = parameter(boot, "MonthYear Parameter")
    assert months[0] == "October 2025" and months[-1] == "September 2026" and len(months) == 12 and latest == "September 2026"


def _reencode(parts) -> bytes:
    return "".join(f"{len(s)};{s}" for s in map(json.dumps, parts)).encode()


def test_fingerprint_sees_a_changed_value_and_not_a_resegmented_dictionary():
    boot = gzip.decompress((FIX / "demographic_001_bootstrapSession.txt.gz").read_bytes())
    parts = ky.split_parts(boot)
    segments = parts[1]["secondaryInfo"]["presModelMap"]["dataDictionary"]["presModelHolder"]["genDataDictionaryPresModel"]["dataSegments"]
    ints = next(c for c in segments["0"]["dataColumns"] if c["dataType"] == "integer")
    assert 546542 in ints["dataValues"]  # September 2026 statewide persons, docs/sources/ky.md section 5
    same = fingerprint(_reencode(parts))
    assert same == fingerprint(boot)
    # The same values split over two segments, as a later answer in a session would send them.
    moved = ints["dataValues"].pop()
    segments["1"] = {"dataColumns": [{"dataType": "integer", "dataValues": [moved]}]}
    assert fingerprint(_reencode(parts)) == same
    # A restated count is a change.
    ints["dataValues"][ints["dataValues"].index(546542)] = 546543
    assert fingerprint(_reencode(parts)) != same
