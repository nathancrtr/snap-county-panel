"""Missouri's dashboard: the parser on a session cut from the archive, and the fetcher against a mocked server."""

import argparse
import copy
import datetime as dt
import gzip
import json
from dataclasses import replace
from pathlib import Path

import httpx
import pytest

from snap_panel.commands import mo as command
from snap_panel.crosswalk.mo import NOT_AVAILABLE, county_lookup
from snap_panel.fetch import mo_dashboard as fetcher
from snap_panel.fetch.archive import archive_bytes, gzip_bytes, read_log
from snap_panel.fetch.mo_dashboard import fetch_mo_dashboard, step_of, step_url, walk
from snap_panel.parse import mo_dashboard as parser
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.mo import NOT_AVAILABLE_UNIT_ID, STATE_ROW_NAME, STATE_UNIT_ID, assemble, parse_pdf
from snap_panel.parse.mo_dashboard import BY_NUMBER, TABLES, TableSession, check_shared, dashboard_rows, newest_pages, pulls_in

FIX = Path(__file__).parent / "fixtures"
COUNTIES = FIX / "census" / "national_county2020_mo.txt"
MAY = FIX / "mo" / "2026-05_FSD_MMR_May_2026.pdf"
SIDE = json.loads((FIX / "mo" / "2026-12-24_dashboard.json").read_text())
MONTHS = ["2026-11", "2026-10", "2026-09", "2026-08", "2026-07", "2026-06", "2026-05"]
DOCS = {n: json.loads(gzip.decompress((FIX / "mo" / f"2026-12-24_dashboard_table{n:02d}.json.gz").read_bytes())) for n in BY_NUMBER}


def _wire(docs: list[dict]) -> bytes:
    """A response in the server's form: one object, or the bootstrap's length-prefixed frames."""
    texts = [json.dumps(d) for d in docs]
    return (texts[0] if len(texts) == 1 else "".join(f"{len(t)};{t}" for t in texts)).encode()


def _replay(docs=None, upto: int = len(MONTHS)):
    out = {}
    for n, steps in (docs or DOCS).items():
        session = TableSession(BY_NUMBER[n])
        for i, step in enumerate(steps[:upto]):
            page, _ = session.read(_wire(step), label=f"Table {n} step {i}", raw_sha256=f"t{n}s{i}", vintage="2026-12-24")
            out[(n, page.month)] = page
    return out


@pytest.fixture(scope="module")
def pages():
    return _replay()


@pytest.fixture(scope="module")
def rows(pages):
    return dashboard_rows(pages, "2026-05", COUNTIES)


@pytest.fixture(scope="module")
def may():
    return parse_pdf(MAY.read_bytes(), vintage="2026-10-13", raw_sha256="x", county_codes_path=COUNTIES, expected_month="2026-05", where=MAY.name)


def _one(rows, month, unit, measure):
    (row,) = [r for r in rows if (r.month, r.source_unit_id, r.measure) == (month, unit, measure)]
    return row


def _with(pages, key, unit, **values):
    """A copy of the pages with one row's values changed."""
    page = pages[key]
    changed = {name: dict(row) for name, row in page.values.items()}
    changed[unit].update(values)
    return {**pages, key: replace(page, values=changed)}


# --- the parser ---------------------------------------------------------------------------------


def test_the_fixture_names_the_archived_responses():
    assert [(r["table"], r["month"]) for r in SIDE["responses"]] == [(n, m) for n in (8, 9, 10) for m in MONTHS]
    assert {n: len(steps) for n, steps in DOCS.items()} == {8: 7, 9: 7, 10: 7}


def test_november_2026_as_the_page_shows_it(rows):
    # Read by eye from the dashboard in a browser on 2026-12-23, its DATE list at November 2026.
    def got(unit, *measures):
        return [_one(rows, "2026-11", unit, m).value for m in measures]

    part = ("households", "persons", "benefits_usd")
    assert got(STATE_UNIT_ID, *part) == [288381, 589824, 120976268]  # TOTAL
    assert got("mo:29001", *part) == [1023, 1962, 379644]  # ADAIR
    assert got("mo:29019", *part) == [6244, 12542, 2575956]  # BOONE
    assert got("mo:29047", *part) == [6624, 14196, 2939761]  # CLAY
    people = ("persons_children", "persons_disabled", "persons_age_18_59", "persons_age_60plus")
    assert got(STATE_UNIT_ID, *people) == [247650, 77819, 177994, 86361]
    assert got("mo:29001", *people) == [723, 369, 583, 287]
    apps = ("applications_received", "applications_approved", "applications_rejected", "applications_processed", "applications_expedited")
    assert got(STATE_UNIT_ID, *apps) == [38233, 24572, 18238, 42810, 8094]
    assert got("mo:29001", *apps) == [156, 84, 85, 169, 35]
    # ATCHISON 11, 6, 10, 16 and a blank under Applications Expedited, which is a count of 0.
    assert got("mo:29005", *apps) == [11, 6, 10, 16, 0]
    # Adults: BOONE's 12,542 persons less 5,318 children.
    adults = _one(rows, "2026-11", "mo:29019", "persons_adults")
    assert (adults.value, adults.flags) == (7224, ("derived",))


def test_june_2026_as_the_page_shows_it(rows):
    # Read by eye from the dashboard in a browser on 2026-12-23, its DATE list at June 2026.
    for unit, want in {
        STATE_UNIT_ID: [299938, 613127, 120593811], "mo:29099": [10868, 23955, 4716266],  # TOTAL, JEFFERSON
        "mo:29510": [27932, 50037, 10460053], "mo:29189": [43703, 91337, 19094250],  # ST LOUIS CITY, ST LOUIS COUNTY
        "mo:29186": [551, 1098, 210017], "mo:29119": [1258, 2986, 537946], "mo:29227": [72, 123, 20520],  # STE GENEVIEVE, MCDONALD, WORTH
    }.items():
        assert [_one(rows, "2026-06", unit, m).value for m in ("households", "persons", "benefits_usd")] == want


def test_units_months_and_provenance(rows, may):
    check_unique(rows)
    assert sorted({r.month for r in rows}) == sorted(MONTHS)[1:]
    assert len(rows) == 6 * 117 * 13
    # The same units, names, and counties as the report, NOT AVAILABLE and DE KALB among them.
    assert {(r.source_unit_id, r.source_unit_name, r.county_fips) for r in rows} == {(r.source_unit_id, r.source_unit_name, r.county_fips) for r in may}
    assert _one(rows, "2026-11", NOT_AVAILABLE_UNIT_ID, "persons").value == 518
    # Each measure cites the table it is printed in; adults, computed from two, cites Table 9.
    cited = {m: _one(rows, "2026-10", "mo:29001", m).raw_sha256 for m in ("applications_received", "persons", "persons_adults", "persons_children")}
    assert cited == {"applications_received": "t8s1", "persons": "t9s1", "persons_adults": "t9s1", "persons_children": "t10s1"}


def test_a_blank_processed_is_computed_and_marked(rows):
    # September 2026, WORTH: Received 7, Approved 3, and three blanks (read from the response's own strings).
    # Processed is approved plus rejected, 3 + 0, and TOTAL's 42,260 is reached only with it.
    row = _one(rows, "2026-09", "mo:29227", "applications_processed")
    assert (row.value, row.flags) == (3, ("derived",))
    assert _one(rows, "2026-09", "mo:29227", "applications_rejected").value == 0
    assert _one(rows, "2026-09", STATE_UNIT_ID, "applications_processed").flags == ("state_total",)
    assert [r.source_unit_id for r in rows if r.measure == "applications_processed" and "derived" in r.flags] == ["mo:29227"]


def test_expedited_applications_break_in_november_2024_and_nothing_else_does(pages):
    # The reports print 14,405 for the state in October 2024 and 9,114 in November (docs/sources/mo.md, In brief).
    values = {name: {k: v for n in BY_NUMBER for k, v in pages[(n, "2026-11")].values[name].items()} for name in pages[(8, "2026-11")].values}
    for month in ("2024-10", "2024-11", "2024-12"):
        rows = assemble(values, month=month, sources=dict.fromkeys(BY_NUMBER, ("x", "x")), county_codes_path=COUNTIES)
        broken = [r for r in rows if "series_break" in r.flags]
        assert len(broken) == (117 if month == "2024-11" else 0) and {r.measure for r in broken} <= {"applications_expedited"}


def _settle(values):
    return parser._settle_blanks(values, "t")


def _apps(received, approved, rejected, processed, expedited):
    return dict(zip(("applications_received", "applications_approved", "applications_rejected", "applications_processed", "applications_expedited"),
                    (received, approved, rejected, processed, expedited)))


def test_a_blank_that_is_not_zero_is_refused():
    good = {STATE_ROW_NAME: _apps(10, 6, 2, 8, 1), "A": _apps(10, 3, 2, 5, 1), "B": _apps(None, 3, None, None, None)}
    assert _settle(copy.deepcopy(good)) == frozenset({"B"})
    short = copy.deepcopy(good)
    short[STATE_ROW_NAME]["applications_received"] = 11  # B's blank would have to be 1
    with pytest.raises(ParseError, match="applications_received has a blank cell that is not a count of 0"):
        _settle(short)
    short = copy.deepcopy(good)
    short[STATE_ROW_NAME]["applications_processed"] = 9
    with pytest.raises(ParseError, match="Processed, with \\['B'\\] computed, does not sum to TOTAL 9"):
        _settle(short)


def test_an_expedited_column_not_yet_published_is_null(pages):
    values = {STATE_ROW_NAME: _apps(10, 6, 2, 8, None), "A": _apps(10, 6, 2, 8, None)}
    _settle(values)
    assert values["A"]["applications_expedited"] is None
    key = (8, "2026-11")
    blank = {n: {**v, "applications_expedited": None} for n, v in pages[key].values.items()}
    rows = dashboard_rows({**{k: p for k, p in pages.items() if k[1] >= "2026-11"}, key: replace(pages[key], values=blank)}, "2026-10", COUNTIES)
    state = _one(rows, "2026-11", STATE_UNIT_ID, "applications_expedited")
    assert (state.value, state.flags) == (None, ("state_total", "not_reported"))
    assert _one(rows, "2026-11", "mo:29001", "applications_expedited").flags == ("not_reported",)


def _strings(doc: dict) -> list:
    """The dictionary's text column in a bootstrap frame pair's second frame."""
    segments = doc["secondaryInfo"]["presModelMap"]["dataDictionary"]["presModelHolder"]["genDataDictionaryPresModel"]["dataSegments"]
    (texts,) = [c["dataValues"] for c in segments["0"]["dataColumns"] if c["dataType"] == "cstring"]
    return texts


def _boot(table: int, edit) -> None:
    docs = copy.deepcopy(DOCS[table][0])
    edit(docs)
    TableSession(BY_NUMBER[table]).read(_wire(docs), label="edited")


def _swap(old, new):
    def edit(docs):
        texts = _strings(docs[1])
        texts[texts.index(old)] = new
    return edit


def _pane(docs):
    (sheet,) = docs[1]["secondaryInfo"]["presModelMap"]["vizData"]["presModelHolder"]["genPresModelMapPresModel"]["presModelMap"].values()
    return sheet["presModelHolder"]["genVizDataPresModel"]["paneColumnsData"]


def test_a_changed_table_is_refused():
    _boot(9, lambda docs: None)
    with pytest.raises(ParseError, match="not a count value: '1,02x'"):
        _boot(9, _swap("1,023", "1,02x"))  # ADAIR's households
    with pytest.raises(ParseError, match="not a count value: ''"):
        _boot(9, _swap("1,023", ""))  # a blank is settled in Table 8 only
    with pytest.raises(ParseError, match="117 rows, expected 117 with"):
        _boot(9, _swap("%all%", "%some%"))

    def caption(docs):
        next(c for c in _pane(docs)["vizDataColumns"] if c.get("fieldCaption") == "COUNTY")["fieldCaption"] = "REGION"
    with pytest.raises(ParseError, match="columns changed"):
        _boot(9, caption)

    def heading(docs):
        texts = _strings(docs[1])
        field = next(i for i, t in enumerate(texts) if t.endswith("[sum:PERSONS:qk]"))
        texts[field] = texts[field].replace("PERSONS", "PEOPLE")
    with pytest.raises(ParseError, match="unexpected measure \\[sum:PEOPLE:qk\\]"):
        _boot(9, heading)


def test_a_repeated_or_missing_cell_is_refused():
    def columns(docs):
        """The county and measure columns' indexes, cell by cell."""
        panes = _pane(docs)["paneColumnsList"][0]["vizPaneColumns"]
        return [panes[c["columnIndices"][0]]["valueIndices"] for c in _pane(docs)["vizDataColumns"] if c.get("fieldCaption") in ("COUNTY", "Measure Names")]

    def repeat(docs):
        for column in columns(docs):
            column[1] = column[0]
    with pytest.raises(ParseError, match="twice"):
        _boot(9, repeat)

    def drop(docs):
        for column in _pane(docs)["paneColumnsList"][0]["vizPaneColumns"]:
            for cells in column.values():
                if cells:
                    del cells[0]
    with pytest.raises(ParseError, match="lacks \\["):
        _boot(9, drop)


def test_a_row_that_is_no_county_is_refused_without_printing_it():
    # Some months of Table 8 before 2026 hold a row headed by a number where a county's name belongs.
    # Here the last cell is given to a 118th row; the message must not repeat what the row is called.
    def edit(docs):
        names = _pane(docs)["paneColumnsList"][0]["vizPaneColumns"][next(
            c["columnIndices"][0] for c in _pane(docs)["vizDataColumns"] if c.get("fieldCaption") == "County")]["valueIndices"]
        texts = _strings(docs[1])
        texts.append("99999999")
        names[-1] = len(texts) - 1
    with pytest.raises(ParseError, match="118 rows, expected 117") as e:
        _boot(8, edit)
    assert "99999999" not in str(e.value)


def test_the_month_is_the_one_the_filter_shows():
    def no_month(docs):
        zones = docs[0]["worldUpdate"]["applicationPresModel"]["workbookPresModel"]["dashboardPresModel"]["zones"]
        for z in zones.values():
            z["presModelHolder"]["quickFilterDisplay"]["quickFilter"]["selectionSummary"] = "(Multiple values)"
    with pytest.raises(ParseError, match="DATE filter"):
        _boot(9, no_month)

    def other_field(docs):
        for z in docs[0]["worldUpdate"]["applicationPresModel"]["workbookPresModel"]["dashboardPresModel"]["zones"].values():
            z["presModelHolder"]["quickFilterDisplay"]["quickFilter"]["fn"] = "[federated.0a].[my:Posting Date:ok]"
    with pytest.raises(ParseError, match="expected one on"):
        _boot(9, other_field)


def test_the_shared_month_agrees_with_the_report(pages, may):
    # May 2026: the report prints 41,549 households for JACKSON and 300,721 STATEWIDE; the dashboard now prints one fewer of each.
    line = check_shared(may, pages)
    assert "share 1 months, 2026-05..2026-05" in line and "2 revised by one" in line
    # The row for no county is one of the decided applications that moved: approved 16 and processed 24 in the
    # report, 15 and 23 on the dashboard, with 8 rejected in both.
    report = [_one(may, "2026-05", NOT_AVAILABLE_UNIT_ID, m).value for m in ("applications_approved", "applications_rejected", "applications_processed")]
    page = pages[(8, "2026-05")].values[NOT_AVAILABLE]
    assert report == [16, 8, 24] and [page["applications_approved"], page["applications_rejected"], page["applications_processed"]] == [15, 8, 23]


def test_a_difference_from_the_report_is_refused(pages, may):
    key8, key9 = (8, "2026-05"), (9, "2026-05")
    with pytest.raises(ParseError, match="2026-05 ADAIR persons: report 2145, dashboard 2146"):
        check_shared(may, _with(pages, key9, "ADAIR", persons=2146))
    # A figure on the list of revisions is let through at its two values only.
    with pytest.raises(ParseError, match="JACKSON households: report 41549, dashboard 41547"):
        check_shared(may, _with(pages, key9, "JACKSON", households=41547))
    # A county's decided applications may differ by 15; the state's may not differ at all.
    report = {r.source_unit_name: r.value for r in may if r.measure == "applications_approved"}
    check_shared(may, _with(pages, key8, "ADAIR", applications_approved=report["ADAIR"] + 15))
    with pytest.raises(ParseError, match="ADAIR applications_approved"):
        check_shared(may, _with(pages, key8, "ADAIR", applications_approved=report["ADAIR"] + 16))
    with pytest.raises(ParseError, match="STATEWIDE applications_approved"):
        check_shared(may, _with(pages, key8, STATE_ROW_NAME, applications_approved=report[STATE_ROW_NAME] + 1))


def test_every_month_after_the_reports_needs_all_three_tables(pages):
    with pytest.raises(ParseError, match="has 2026-09 and not 2026-08"):
        dashboard_rows({k: p for k, p in pages.items() if k[1] != "2026-08"}, "2026-05", COUNTIES)
    with pytest.raises(ParseError, match="no Table \\[10\\] for 2026-08"):
        dashboard_rows({k: p for k, p in pages.items() if k != (10, "2026-08")}, "2026-05", COUNTIES)
    assert dashboard_rows(pages, "2026-11", COUNTIES) == []
    key = (10, "2026-11")
    renamed = {("WRITE" if n == "WRIGHT" else n): v for n, v in pages[key].values.items()}
    with pytest.raises(ParseError, match="tables name different units in 2026-11"):
        dashboard_rows({**pages, key: replace(pages[key], values=renamed)}, "2026-10", COUNTIES)


# --- the fetcher --------------------------------------------------------------------------------


def test_walk():
    assert walk("2026-11", "2025-01", set())[0] == "2026-10" and walk("2026-11", "2025-01", set())[-1] == "2025-01"
    assert walk("2026-11", "2025-01", {"2026-11"}) == ["2026-10", "2026-09", "2026-08", "2026-07", "2026-06"]
    # An archive that has fallen behind is caught up without a gap, and overlapped by a month.
    assert walk("2026-11", "2025-01", {"2026-02"})[-1] == "2026-03"
    assert len(walk("2026-11", "2025-01", {"2026-11"}, all_months=True)) == 22


class Server:
    """The guest token, the sign-in, and three sessions that answer from the fixture."""

    def __init__(self, docs=None):
        self.docs, self.calls, self.table, self.start_status, self.wrong_month = docs or DOCS, [], 0, 200, False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.calls.append(url)
        if url == fetcher.TOKEN_URL:
            return httpx.Response(200, json={"jwt": "guest-token"})
        if url == fetcher.SIGNIN_URL:
            assert json.loads(request.content)["jwt"] == "guest-token"
            return httpx.Response(200, json={})
        if "/startSession/" in url:
            if self.start_status != 200:
                return httpx.Response(self.start_status, headers={"location": "https://signin.example/x"})
            assert fetcher.ROUTE not in request.headers  # a new session must not carry the last one's route
            self.table = next(t.number for t in TABLES if f"/{t.view}/" in url)
            return httpx.Response(200, headers={fetcher.ROUTE: f"route-{self.table}"}, json={
                "vizql_root": "/root", "sessionid": "sid", "workbookLastPublishedAt": "2026-12-22T18:38:12.076Z", "guest": "guest-token"})
        assert request.headers[fetcher.ROUTE] == f"route-{self.table}"
        if "bootstrapSession" in url:
            return httpx.Response(200, content=_wire(self.docs[self.table][0]))
        body = request.content.decode()
        (step,) = [i for i, m in enumerate(MONTHS) if f'["{dt.date.fromisoformat(m + "-01"):%B %Y}"]' in body]
        return httpx.Response(200, content=_wire(self.docs[self.table][step - 1 if self.wrong_month else step]))


@pytest.fixture
def archive(tmp_path, monkeypatch):
    raw = tmp_path / "data" / "raw"
    raw.mkdir(parents=True)
    # The fixture's session ends at May 2026, so an empty archive's walk is stopped there.
    monkeypatch.setattr(fetcher, "FIRST_READ", dict.fromkeys(BY_NUMBER, "2026-05"))
    return raw


def _fetch(raw, server, day=24, **kw):
    return fetch_mo_dashboard(raw_dir=raw, fetch_date=dt.date(2026, 12, day), client=httpx.Client(transport=httpx.MockTransport(server)), pause=0, tries=1, **kw)


def _changed(table, step, old, new):
    """The fixture with one printed figure changed where a later response sends it."""
    docs = copy.deepcopy(DOCS)
    text = json.dumps(docs[table][step])
    assert text.count(f'"{old}"') == 1, text.count(f'"{old}"')
    docs[table][step] = json.loads(text.replace(f'"{old}"', f'"{new}"'))
    return docs


def test_a_pull_is_stored_whole_and_read_back(archive, pages):
    recs = _fetch(archive, Server())
    assert len(recs) == 21 and all(r.stored for r in recs)
    assert Path(recs[1].path).name.endswith("_table08_001_2026-10.json.gz")
    s = step_of(recs[1].url)
    assert (s["table"], s["step"], s["of"], s["month"]) == ("8", "001", "7", "2026-10")
    assert recs[0].note == "workbook last published 2026-12-22T18:38:12.076Z"
    assert all(b"guest-token" not in gzip.decompress((archive.parents[1] / r.path).read_bytes()) for r in recs)
    got, revised = newest_pages(pulls_in(read_log(archive / "fetch_log.jsonl")), archive.parents[1])
    assert {k: p.values for k, p in got.items()} == {k: p.values for k, p in pages.items()} and revised == []


def test_a_pull_is_stored_again_only_when_a_figure_changed(archive):
    _fetch(archive, Server())
    log = (archive / "fetch_log.jsonl").read_text()
    server = Server()
    assert _fetch(archive, server, day=25) == []
    assert (archive / "fetch_log.jsonl").read_text() == log
    assert sum("categorical-filter" in u for u in server.calls) == 15  # five earlier months a table
    docs = _changed(9, 0, "1,962", "1,963")  # ADAIR's persons in November 2026
    recs = _fetch(archive, Server(docs), day=26)
    assert len(recs) == 18
    _, revised = newest_pages(pulls_in(read_log(archive / "fetch_log.jsonl")), archive.parents[1])
    assert revised == ["Table 9 2026-11 ADAIR persons: 1962 and 1963 from 2026-12-24 to 2026-12-26"]


def test_a_pull_that_goes_wrong_stores_nothing(archive, monkeypatch):
    server = Server()
    server.start_status = 302
    with pytest.raises(ParseError, match="answered 302 and points to signin.example"):
        _fetch(archive, server)
    server = Server()
    server.wrong_month = True
    with pytest.raises(ParseError, match="asked for 2026-10, the response shows 2026-11"):
        _fetch(archive, server)
    # Table 10's session opens a month behind the others'; only the three openings are read.
    text = json.dumps(DOCS[10][0])
    assert text.count('"selectionSummary": "November 2026"') == 1
    behind = json.loads(text.replace('"selectionSummary": "November 2026"', '"selectionSummary": "October 2026"'))
    with monkeypatch.context() as m, pytest.raises(ParseError, match="open on different months"):
        m.setattr(fetcher, "walk", lambda *a, **kw: [])
        _fetch(archive, Server({**DOCS, 10: [behind]}))
    with pytest.raises(ParseError, match="not a count value"):  # the last table's last month
        _fetch(archive, Server(_changed(10, 6, "614,331", "614,33l")))
    assert not (archive / "fetch_log.jsonl").exists() and not (archive / "mo").exists()


# Made here in pieces, so that no file in the repository holds a string shaped like a key.
BODY = "eyJ" + "1IjoiZXhhbXBsZSJ9"
MAP_KEY = "pk." + BODY + "." + "c2lnbmF0dXJl"


def _with_key(field, value, steps=(0, 1)):
    """The fixture with a field added to the first documents of each table's session, as the server sends its map settings."""
    docs = copy.deepcopy(DOCS)
    for table in docs.values():
        for step in steps:
            table[step][0]["mapSettings"] = {"mapboxMapSource": {field: value}}
    return docs


def _stored(archive, recs):
    return [gzip.decompress((archive.parents[1] / r.path).read_bytes()) for r in recs]


def test_the_map_key_is_redacted_before_a_response_is_stored(archive, pages):
    recs = _fetch(archive, Server(_with_key("mapboxAccessToken", MAP_KEY)))
    stored = _stored(archive, recs)
    assert len(stored) == 21 and not any(b"pk." in b or b"eyJ" in b for b in stored)
    # The first two responses of each table had it; the filler keeps the length a bootstrap's frame states.
    had = [step_of(r.url)["step"] in ("000", "001") for r in recs]
    assert [f'"mapboxAccessToken": "{"x" * len(MAP_KEY)}"'.encode() in b for b in stored] == had
    assert [r.note for r in recs] == ["workbook last published 2026-12-22T18:38:12.076Z" + (f"; {fetcher.REDACTED_NOTE}" if h else "") for h in had]
    got, _ = newest_pages(pulls_in(read_log(archive / "fetch_log.jsonl")), archive.parents[1])
    assert {k: p.values for k, p in got.items()} == {k: p.values for k, p in pages.items()}


def test_redaction_goes_by_the_field_and_always_gives_the_same_bytes():
    for key in (MAP_KEY, "another-form-of-key"):
        for form in ('{"mapboxAccessToken": "%s"}', '{\\"mapboxAccessToken\\":\\"%s\\"}'):
            data = (form % key).encode()
            assert fetcher.redact(data, "t") == ((form % ("x" * len(key))).encode(), True) == fetcher.redact(data, "t")
    assert fetcher.redact(b'{"mapboxAccessToken": ""}', "t") == (b'{"mapboxAccessToken": ""}', False)


@pytest.mark.parametrize("secret", [MAP_KEY, "sk." + MAP_KEY[3:], "sk." + "a1" * 15, BODY + "." + BODY + "." + "c2lnbmF0dXJl"], ids=["public", "secret", "opaque", "jwt"])
def test_a_key_or_token_under_another_name_stops_the_store(archive, secret):
    # In the last response only, so that a check made file by file would have stored the others.
    with pytest.raises(RuntimeError, match="still holds a Mapbox key or a JSON web token") as e:
        _fetch(archive, Server(_with_key("somethingElse", secret, steps=(6,))))
    assert secret not in str(e.value)
    assert not (archive / "fetch_log.jsonl").exists() and not (archive / "mo").exists()


def test_table_8_is_not_read_before_2026():
    # Its earlier months hold rows headed by numbers that may identify a case.
    assert fetcher.FIRST_READ == {8: "2026-01"}


def test_an_incomplete_pull_is_refused(archive):
    _fetch(archive, Server())
    log = read_log(archive / "fetch_log.jsonl")
    with pytest.raises(ParseError, match="holds 6 of Table 9's 7 responses"):
        pulls_in([r for r in log if "table=9&step=003" not in r.url])
    with pytest.raises(ParseError, match="holds Tables \\[8, 9\\]"):
        pulls_in([r for r in log if "table=10" not in r.url])
    assert pulls_in(log, through="2026-12-23") == []


# --- the command --------------------------------------------------------------------------------


def test_parse_takes_reports_first_and_the_dashboard_after(archive, monkeypatch, capsys):
    name = "2026-05_FSD_MMR_May_2026.pdf"
    archive_bytes("mo", "https://dssmo.govqa.us/WEBAPP/_rs/DownloadFile.aspx?aid=1&fid=1", MAY.read_bytes(), raw_dir=archive, fetch_date=dt.date(2026, 10, 13), filename=name)
    _fetch(archive, Server())
    monkeypatch.setattr("snap_panel.parse.mo.county_lookup", lambda path: county_lookup(COUNTIES))
    got = {}
    monkeypatch.setattr(command, "RAW_DIR", archive)
    monkeypatch.setattr(command, "REPO_ROOT", archive.parents[1])
    monkeypatch.setattr(command, "files_in_vintage", lambda sid, day, suffix, allow_fewer: {
        r.url: r for r in read_log(archive / "fetch_log.jsonl") if r.path.endswith(suffix) and r.fetch_date == day})
    monkeypatch.setattr(command, "report", lambda sid, rows: got.update(rows=rows) or 0)
    assert command.parse(argparse.Namespace(vintage=None, allow_fewer=False)) == 0
    assert "share 1 months" in capsys.readouterr().err
    vintages = {(r.month, r.vintage) for r in got["rows"]}
    assert vintages == {("2026-05", "2026-10-13")} | {(m, "2026-12-24") for m in MONTHS[:-1]}
    # Jackson's May households stay as the report prints them, 41,549.
    assert _one(got["rows"], "2026-05", "mo:29095", "households").value == 41549
    # An earlier vintage reads the reports alone.
    assert command.parse(argparse.Namespace(vintage="2026-11-01", allow_fewer=False)) == 0
    assert {r.month for r in got["rows"]} == {"2026-05"}
    assert command.parse(argparse.Namespace(vintage="2026-01-01", allow_fewer=False)) == 1


def test_one_route_failing_leaves_the_other(monkeypatch, capsys):
    ran = []

    def down(**kw):
        raise httpx.ConnectError("no answer")
    monkeypatch.setattr("snap_panel.fetch.mo_dashboard.fetch_mo_dashboard", down)
    monkeypatch.setattr("snap_panel.fetch.mo.fetch_mo", lambda **kw: ran.append("reports") or [])
    assert command.fetch(argparse.Namespace(only=None, all_months=False)) == 1
    assert ran == ["reports"] and "dashboard failed: ConnectError" in capsys.readouterr().err
    assert command.fetch(argparse.Namespace(only="reports", all_months=False)) == 0
