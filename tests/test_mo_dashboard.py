"""Missouri's dashboard: the parser on a session cut from the archive, and the fetcher against a mocked server."""

import argparse
import copy
import datetime as dt
import gzip
import json
import traceback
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
from snap_panel.parse.mo_dashboard import BY_NUMBER, TABLES, TableSession, UnknownRows, check_shared, dashboard_rows, newest_pages, pulls_in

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
        session = TableSession(BY_NUMBER[n], COUNTIES)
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


def _edited(table: int, edit) -> list[dict]:
    docs = copy.deepcopy(DOCS[table][0])
    edit(docs)
    return docs


def _boot(table: int, edit) -> None:
    TableSession(BY_NUMBER[table], COUNTIES).read(_wire(_edited(table, edit)), label="edited")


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
    with pytest.raises(ParseError, match="row 'ADAIR' HOUSEHOLDS: not a count value$"):
        _boot(9, _swap("1,023", "1,02x"))  # ADAIR's households
    with pytest.raises(ParseError, match="row 'ADAIR' HOUSEHOLDS: blank$"):
        _boot(9, _swap("1,023", ""))  # a blank is settled in Table 8 only
    with pytest.raises(ParseError, match="1 of 117 rows have a name that is not known, and \\['%all%'\\] of the 117 expected are missing"):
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


NUMBER = "99999999"  # made up, in the form of the row headings some months of Table 8 have had


def _numbered(docs, table, county="WORTH", steps=None):
    """The fixture with a county's name replaced by NUMBER in one table's responses, so that the table still has 117 rows."""
    assert all(f'"{county}"' in json.dumps(docs[table][i]) for i in steps or ())
    docs = copy.deepcopy(docs)
    for i in range(len(docs[table])) if steps is None else steps:
        docs[table][i] = json.loads(json.dumps(docs[table][i]).replace(f'"{county}"', f'"{NUMBER}"'))
    return docs


def _printed(e) -> str:
    """Everything a traceback of the exception would print, its causes included."""
    return "".join(traceback.format_exception(e.value))


def test_the_rows_expected_are_the_counties_and_two_more():
    for n in BY_NUMBER:
        names = parser.row_names(BY_NUMBER[n], COUNTIES)
        assert len(names) == 117 and {"%all%", "ST LOUIS COUNTY", "ST LOUIS CITY", "DEKALB", "STE GENEVIEVE"} <= names and "ST LOUIS" not in names
        assert ("STATE COUNTY" in names, NOT_AVAILABLE in names) == ((True, False) if n == 8 else (False, True))


def test_dekalb_is_read_in_either_spelling(pages):
    # Table 10 has it as DE KALB in all but one of the months archived, and Tables 8 and 9 as DEKALB.
    assert "DE KALB" in _strings(DOCS[10][0][1]) and "DEKALB" in _strings(DOCS[9][0][1])
    page, _ = TableSession(BY_NUMBER[10], COUNTIES).read(_wire(_edited(10, _swap("DE KALB", "DEKALB"))), label="t")
    assert page.values == pages[(10, "2026-11")].values and "DE KALB" in page.values

    def both(docs):
        texts = _strings(docs[1])
        texts[texts.index("WORTH")] = "DEKALB"
    with pytest.raises(UnknownRows, match="0 of 116 rows have a name that is not known, and \\['WORTH'\\]"):
        _boot(10, both)


def test_a_row_that_is_no_county_is_refused_without_printing_it():
    # Some months of Table 8 before 2026 hold a row headed by a number where a county's name belongs.
    def extra(docs):
        """The last cell given to a 118th row."""
        names = _pane(docs)["paneColumnsList"][0]["vizPaneColumns"][next(
            c["columnIndices"][0] for c in _pane(docs)["vizDataColumns"] if c.get("fieldCaption") == "County")]["valueIndices"]
        texts = _strings(docs[1])
        texts.append(NUMBER)
        names[-1] = len(texts) - 1
    with pytest.raises(UnknownRows, match="1 of 118 rows have a name that is not known, and none of the 117 expected are missing") as e:
        _boot(8, extra)
    assert NUMBER not in _printed(e)
    # In a month when a county has no row, the count is still 117.
    for table in BY_NUMBER:
        with pytest.raises(UnknownRows, match="1 of 117 rows have a name that is not known, and \\['WORTH'\\] of the 117 expected are missing") as e:
            _boot(table, _swap("WORTH", NUMBER))
        assert NUMBER not in _printed(e)


def test_no_other_refusal_prints_what_the_dictionary_holds():
    # Each of these is a different fault in a response whose dictionary holds NUMBER; the names are looked at first,
    # and a string that is no name, field, or figure is not repeated wherever it turns up.
    def bad_cell(docs):
        _swap("WORTH", NUMBER)(docs)
        _swap("1,023", "1,02x")(docs)

    def as_field(docs):
        texts = _strings(docs[1])
        texts[next(i for i, s in enumerate(texts) if s.endswith("[sum:PERSONS:qk]"))] = NUMBER

    def twice(docs):
        _swap("WORTH", NUMBER)(docs)
        for column in _pane(docs)["paneColumnsList"][0]["vizPaneColumns"]:
            for cells in column.values():
                if cells:
                    cells.append(cells[-1])

    def as_month(docs):
        for z in docs[0]["worldUpdate"]["applicationPresModel"]["workbookPresModel"]["dashboardPresModel"]["zones"].values():
            z["presModelHolder"]["quickFilterDisplay"]["quickFilter"]["selectionSummary"] = NUMBER

    def as_segment(docs):
        """An error whose own text would be NUMBER's: the key of a dictionary segment is read as a number."""
        holder = docs[1]["secondaryInfo"]["presModelMap"]["dataDictionary"]["presModelHolder"]["genDataDictionaryPresModel"]
        holder["dataSegments"][NUMBER + "x"] = holder["dataSegments"]["0"]

    for edit, says in {
        bad_cell: "name that is not known", as_field: "unexpected measure \\(not a field name\\)", twice: "name that is not known",
        _swap("1,023", NUMBER): "row 'ADAIR' HOUSEHOLDS: not a count value", _swap("PERSONS", NUMBER): "no longer headed 'PERSONS'",
        as_month: "DATE filter does not show one month", as_segment: "not laid out as expected \\(ValueError\\)",
    }.items():
        with pytest.raises(ParseError, match=says) as e:
            _boot(9, edit)
        assert NUMBER not in _printed(e)


def _beside(value, table, *, place="dictionary"):
    """The fixture's first response of a table with a string added that no row, cell, or heading points to."""
    docs = copy.deepcopy(DOCS)
    first = docs[table][0]
    if place == "dictionary":
        _strings(first[1]).append(value)
    elif place == "later segment":
        segments = first[1]["secondaryInfo"]["presModelMap"]["dataDictionary"]["presModelHolder"]["genDataDictionaryPresModel"]["dataSegments"]
        segments[str(len(segments))] = {"dataColumns": [{"dataType": "cstring", "dataValues": ["a", value]}]}
    else:
        for z in first[0]["worldUpdate"]["applicationPresModel"]["workbookPresModel"]["dashboardPresModel"]["zones"].values():
            z["presModelHolder"]["quickFilterDisplay"]["quickFilter"]["categoricalFilter"]["domainTables"].append({"label": value})
    return docs


@pytest.mark.parametrize("table", BY_NUMBER)
@pytest.mark.parametrize("place", ["dictionary", "later segment", "filter list"])
def test_a_bare_number_outside_the_rows_is_refused_without_printing_it(table, place):
    def read(value):
        return TableSession(BY_NUMBER[table], COUNTIES).read(_wire(_beside(value, table, place=place)[table][0]), label="t")[0]
    for value in (NUMBER, f" {NUMBER}\u00a0", "99999"):
        with pytest.raises(UnknownRows, match=f"t Table {table}: 1 strings outside its rows are a bare number") as e:
            read(value)
        assert value.strip() not in _printed(e)
    for value in ("99,999", "9999", "$99,999", "FY 99999"):  # figures and years are printed so
        assert len(read(value).values) == 117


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
    # Table 8 too, unless the month's pull says it was left out.
    with pytest.raises(ParseError, match="no Table \\[8\\] for 2026-08"):
        dashboard_rows({k: p for k, p in pages.items() if k != (8, "2026-08")}, "2026-05", COUNTIES)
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
    # The county names come from the archive's Census file, which CI does not have.
    monkeypatch.setattr(parser, "county_lookup", lambda path: county_lookup(COUNTIES))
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
    got, revised = newest_pages(pulls_in(read_log(archive / "fetch_log.jsonl")), archive.parents[1])
    assert revised == ["Table 9 2026-11 ADAIR persons: 1962 and 1963 from 2026-12-24 to 2026-12-26"]
    # The newest copy is the one read, and May 2026, which the later pull did not ask for, keeps its first.
    assert got[(9, "2026-11")].values["ADAIR"]["persons"] == 1963
    assert (got[(9, "2026-11")].vintage, got[(9, "2026-05")].vintage) == ("2026-12-26", "2026-12-24")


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


@pytest.mark.parametrize("secret", [MAP_KEY, "sk." + MAP_KEY[3:], "tk." + MAP_KEY[3:], "sk." + "a1" * 15, BODY + "." + BODY + "." + "c2lnbmF0dXJl"], ids=["public", "secret", "temporary", "opaque", "jwt"])
def test_a_key_or_token_under_another_name_stops_the_store(archive, secret):
    # In the last response only, so that a check made file by file would have stored the others.
    with pytest.raises(RuntimeError, match="still holds a Mapbox key or a JSON web token") as e:
        _fetch(archive, Server(_with_key("somethingElse", secret, steps=(6,))))
    assert secret not in str(e.value)
    assert not (archive / "fetch_log.jsonl").exists() and not (archive / "mo").exists()


def test_table_8_is_not_read_before_2026():
    # Its earlier months hold rows headed by numbers that may identify a case.
    assert fetcher.FIRST_READ == {8: "2026-01"}


def _killed(archive, monkeypatch, after, **kw):
    """A fetch stopped once it has stored `after` files."""
    stored = []

    def store(*args, **kwargs):
        if len(stored) == after:
            raise KeyboardInterrupt
        stored.append(archive_bytes(*args, **kwargs))
        return stored[-1]
    with monkeypatch.context() as m, pytest.raises(KeyboardInterrupt):
        m.setattr(fetcher, "archive_bytes", store)
        _fetch(archive, Server(), **kw)


def _pulls(archive, **kw):
    return pulls_in(read_log(archive / "fetch_log.jsonl"), **kw)


@pytest.mark.parametrize("after,holds", [(9, "holds 2 of Table 9's 7 responses and nothing of Tables \\[10\\]"), (7, "holds nothing of Tables \\[9, 10\\]"), (20, "holds 6 of Table 10's 7 responses")])
def test_a_pull_stopped_while_storing_is_passed_over_once_a_later_one_is_whole(archive, monkeypatch, pages, after, holds):
    _killed(archive, monkeypatch, after)
    with pytest.raises(ParseError, match=holds + ", and no later pull is whole"):
        _pulls(archive)
    recs = _fetch(archive, Server(), day=25)  # the fetch the next day, which counts the incomplete pull for nothing
    assert len(recs) == 21
    said = []
    pulls = _pulls(archive, say=said.append)
    got, revised = newest_pages(pulls, archive.parents[1])
    assert [p.fetch_date for p in pulls] == ["2026-12-25"]
    assert {k: p.values for k, p in got.items()} == {k: p.values for k, p in pages.items()} and revised == []
    assert len(said) == 1 and "of 2026-12-24 holds" in said[0] and "passed over" in said[0]


def test_an_incomplete_pull_after_a_whole_one_is_refused_until_the_next_fetch(archive, monkeypatch):
    _fetch(archive, Server())
    # A later pull that found a change and was stopped; then the site prints what it did before, so no figure is new.
    with monkeypatch.context() as m:
        m.setattr(parser, "differences", lambda old, new: ["a change"])
        _killed(archive, m, 3, day=25)
    with pytest.raises(ParseError, match="of 2026-12-25 holds 3 of Table 8's 6 responses"):
        _pulls(archive)
    assert len(_pulls(archive, through="2026-12-24")) == 1 and _pulls(archive, through="2026-12-23") == []
    assert len(_fetch(archive, Server(), day=26)) == 18  # stored all the same, or `parse mo` would go on refusing
    assert [p.fetch_date for p in _pulls(archive, say=lambda m: None)] == ["2026-12-24", "2026-12-26"]
    assert _fetch(archive, Server(), day=27) == []


def test_an_unknown_row_in_table_8_leaves_it_out_and_stores_the_rest(archive, pages):
    said = []
    with pytest.raises(fetcher.TableLeftOut) as e:
        _fetch(archive, Server(_numbered(DOCS, 8)), log=said.append)
    recs = e.value.records
    assert [step_of(r.url)["table"] for r in recs] == ["9"] * 7 + ["10"] * 7 and {step_of(r.url)["without"] for r in recs} == {"8"}
    assert any("Table 8 is left out of this pull" in s and "['WORTH'] of the 117 expected are missing" in s for s in said)
    assert NUMBER not in _printed(e) + "".join(said) + (archive / "fetch_log.jsonl").read_text()
    assert not any(f'"{NUMBER}"'.encode() in b for b in _stored(archive, recs))  # in quotes: the drawing data has 0.99999999s
    # The two tables are read back as a whole pull; the months' application counts are null, and a line says so.
    got, _ = newest_pages(_pulls(archive), archive.parents[1])
    assert {k: p.values for k, p in got.items()} == {k: p.values for k, p in pages.items() if k[0] != 8}
    told = []
    rows = dashboard_rows(got, "2026-05", COUNTIES, say=told.append)
    assert len(rows) == 6 * 117 * 13 and len(told) == 6
    assert told[-1].startswith("mo: 2026-11 has no application counts: the fetch left Table 8 out")
    apps = [r for r in rows if r.measure.startswith("applications_")]
    assert len(apps) == 6 * 117 * 5 and {(r.value, r.raw_sha256) for r in apps} == {(None, None)}
    assert {r.flags for r in apps} == {("not_reported",), ("state_total", "not_reported")}
    assert _one(rows, "2026-11", "mo:29001", "persons").value == 1962
    # The table's own trouble gone, the next fetch stores it from the first month it lacks.
    recs = _fetch(archive, Server(), day=25)
    assert [step_of(r.url)["table"] for r in recs] == ["8"] * 7 + ["9"] * 6 + ["10"] * 6
    got, _ = newest_pages(_pulls(archive), archive.parents[1])
    assert dashboard_rows(got, "2026-05", COUNTIES, say=pytest.fail)[0].value is not None


def test_months_table_8_is_no_longer_asked_for_stay_null(archive, monkeypatch):
    # What a person does about a month whose row stays: moves FIRST_READ past it. The later pulls are then whole, without the month.
    with pytest.raises(fetcher.TableLeftOut):
        _fetch(archive, Server(_numbered(DOCS, 8)))
    monkeypatch.setitem(fetcher.FIRST_READ, 8, "2026-11")
    assert [step_of(r.url)["month"] for r in _fetch(archive, Server(), day=25) if step_of(r.url)["table"] == "8"] == ["2026-11"]
    told = []
    rows = dashboard_rows(newest_pages(_pulls(archive), archive.parents[1])[0], "2026-05", COUNTIES, say=told.append)
    assert [t[4:11] for t in told] == ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10"]
    assert [_one(rows, m, "mo:29001", "applications_received").value for m in ("2026-10", "2026-11")] == [None, 156]


def test_a_table_8_already_archived_is_kept_when_a_later_pull_leaves_it_out(archive):
    _fetch(archive, Server())
    docs = _changed(9, 0, "1,962", "1,963")
    with pytest.raises(fetcher.TableLeftOut) as e:
        _fetch(archive, Server(_numbered(docs, 8, steps=[1])), day=25)  # a month re-read, not the newest
    assert len(e.value.records) == 12
    rows = dashboard_rows(newest_pages(_pulls(archive), archive.parents[1])[0], "2026-05", COUNTIES, say=pytest.fail)
    received, persons = (_one(rows, "2026-11", "mo:29001", m) for m in ("applications_received", "persons"))
    assert (received.value, received.vintage) == (156, "2026-12-24") and (persons.value, persons.vintage) == (1963, "2026-12-25")
    # With nothing new in the other two, nothing is stored, and the run still ends in the error.
    with pytest.raises(fetcher.TableLeftOut) as e:
        _fetch(archive, Server(_numbered(docs, 8, steps=[1])), day=26)
    assert e.value.records == []


@pytest.mark.parametrize("place", ["dictionary", "later segment", "filter list"])
def test_a_bare_number_outside_table_8s_rows_leaves_it_out_too(archive, place):
    said = []
    with pytest.raises(fetcher.TableLeftOut, match="a bare number of five or more digits") as e:
        _fetch(archive, Server(_beside(NUMBER, 8, place=place)), log=said.append)
    assert [step_of(r.url)["table"] for r in e.value.records] == ["9"] * 7 + ["10"] * 7
    assert not any(f'"{NUMBER}"'.encode() in b for b in _stored(archive, e.value.records))
    assert NUMBER not in _printed(e) + "".join(said) + (archive / "fetch_log.jsonl").read_text()


@pytest.mark.parametrize("table", [9, 10])
@pytest.mark.parametrize("eight", ["whole", "left out"])
@pytest.mark.parametrize("edit", [_numbered, lambda docs, table: {**docs, table: _beside(NUMBER, table)[table]}], ids=["row", "beside"])
def test_an_unknown_row_or_number_in_tables_9_and_10_stores_nothing(archive, table, eight, edit):
    with pytest.raises(UnknownRows) as e:
        _fetch(archive, Server(edit(DOCS if eight == "whole" else _numbered(DOCS, 8), table)))
    assert NUMBER not in _printed(e)
    assert not (archive / "fetch_log.jsonl").exists() and not (archive / "mo").exists()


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


def _run(archive, monkeypatch, handler):
    """`fetch mo` against a mocked server -> (exit code, whether the reports were fetched)."""
    ran, real = [], fetcher.fetch_mo_dashboard
    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr("snap_panel.fetch.mo_dashboard.fetch_mo_dashboard", lambda **kw: real(raw_dir=archive, client=client, pause=0, tries=1, **kw))
    monkeypatch.setattr("snap_panel.fetch.mo.fetch_mo", lambda **kw: ran.append("reports") or [])
    return command.fetch(argparse.Namespace(only=None, all_months=False)), ran == ["reports"]


def _replying(url, body):
    """The server, but for one address that answers 200 with something else."""
    server = Server()
    return lambda request: httpx.Response(200, content=body) if url in str(request.url) else server(request)


@pytest.mark.parametrize("url,body,says", [
    (fetcher.TOKEN_URL, b"<html>maintenance 99999999</html>", "the guest token's address answered 200 without jwt"),
    (fetcher.TOKEN_URL, b'{"error": "99999999"}', "answered 200 without jwt"),
    (fetcher.TOKEN_URL, b'{"jwt": null}', "answered 200 without jwt"),
    ("/startSession/", b"<html>99999999</html>", "SNAPT8's session answered 200 without vizql_root and sessionid and workbookLastPublishedAt"),
    ("/startSession/", b'["99999999"]', "SNAPT8's session answered 200 without"),
    ("bootstrapSession", b"<html>99999999</html>", "no frame length at character 0"),
    ("bootstrapSession", b'{"vqlCmdResponse": {"layoutStatus": ["99999999"]}}', "not laid out as expected (AttributeError)"),
])
def test_a_malformed_reply_fails_the_dashboard_and_leaves_the_reports(archive, monkeypatch, capsys, url, body, says):
    assert _run(archive, monkeypatch, _replying(url, body)) == (1, True)
    err = capsys.readouterr().err
    assert "mo: dashboard failed: ParseError" in err and says in err and NUMBER not in err


def test_a_response_of_another_shape_fails_the_dashboard_and_leaves_the_reports(archive, monkeypatch, capsys):
    docs = copy.deepcopy(DOCS)
    docs[8][0] = json.loads(json.dumps(docs[8][0]).replace('"paneColumnsList"', '"panes"'))
    assert _run(archive, monkeypatch, Server(docs)) == (1, True)
    assert "not laid out as expected (KeyError)" in capsys.readouterr().err


def test_the_command_fails_when_table_8_is_left_out_and_prints_what_was_stored(archive, monkeypatch, capsys):
    assert _run(archive, monkeypatch, Server(_numbered(DOCS, 8))) == (1, True)
    out, err = capsys.readouterr()
    assert out.count(" stored\n") == 14 and "dashboard stored 14 files, without Table 8" in err
    assert NUMBER not in out + err
