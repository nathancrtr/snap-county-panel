"""Utah: the parser against the archived workbook, each refusal, and the fetcher against a mocked DWS and Tableau Public."""

import datetime as dt
import io
import itertools
import json
import tempfile
import zipfile
from pathlib import Path

import httpx
import pytest

from snap_panel.fetch.archive import read_log, sha256_of
from snap_panel.fetch.ut import INFO_URL, LANDING_URL, WORKBOOK_URL, LinkMoved, extract_bytes, fetch_ut
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.ut import EXPECTED_COLUMNS, EXTRACT_MEMBER, READ_COLUMNS, STATE_UNIT_ID, parse_records, parse_workbook, read_extract, revisions, withdrawn

FIX = Path(__file__).parent / "fixtures"
WORKBOOK = FIX / "ut" / "PublicAssist_extended.twbx"
META = json.loads(WORKBOOK.with_suffix(".json").read_text())
COUNTIES = FIX / "census" / "national_county2020_ut.txt"
SNAP = "SNAP (Food Stamps)"


@pytest.fixture(scope="module")
def records():
    return read_extract(WORKBOOK.read_bytes())


@pytest.fixture(scope="module")
def rows(records):
    return parse_records(records, vintage=META["fetch_date"], raw_sha256=META["raw_sha256"], county_codes_path=COUNTIES)


def _parse(records, **kw):
    return parse_records(records, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, **kw)


def _one(rows, unit, month, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def _is(record, month_id: int, name: str, program: str = SNAP) -> bool:
    return record[1] == month_id and record[3] == name and record[4] == program


def _edit(records, month_id: int, name: str, **changes) -> list[tuple]:
    """The records with one SNAP row's columns replaced, {column name: value}."""
    hits = [i for i, r in enumerate(records) if _is(r, month_id, name)]
    assert len(hits) == 1, (month_id, name, hits)
    row = list(records[hits[0]])
    for col, value in changes.items():
        row[READ_COLUMNS.index(col)] = value
    return [*records[: hits[0]], tuple(row), *records[hits[0] + 1 :]]


def _without(records, month_id: int, name: str | None = None) -> list[tuple]:
    kept = [r for r in records if not (r[1] == month_id and r[4] == SNAP and (name is None or r[3] == name))]
    assert len(kept) < len(records)
    return kept


# ---- Values read by eye from a `SELECT *` over the archived extract (docs/sources/ut.md, section 7), not from the parser


def test_the_sidecar_names_the_fixture():
    data = WORKBOOK.read_bytes()
    assert sha256_of(data) == META["raw_sha256"]
    assert sha256_of(extract_bytes(data)) == META["extract_sha256"]


def test_known_cells(rows):
    # July 2025, the baseline: Beaver 215 cases, 506 individuals, 234 children; Daggett 14, 29, 14;
    # Salt Lake 36,355, 70,799, 30,083; Weber 9,726, 18,618, 7,733; State of Utah 86,962, 179,172, 79,188.
    assert [_one(rows, "ut:49001", "2025-07", m).value for m in ("households", "persons", "persons_children")] == [215, 506, 234]
    assert [_one(rows, "ut:49009", "2025-07", m).value for m in ("households", "persons", "persons_children")] == [14, 29, 14]
    assert [_one(rows, "ut:49035", "2025-07", m).value for m in ("households", "persons", "persons_children")] == [36355, 70799, 30083]
    assert [_one(rows, "ut:49057", "2025-07", m).value for m in ("households", "persons", "persons_children")] == [9726, 18618, 7733]
    assert [_one(rows, STATE_UNIT_ID, "2025-07", m).value for m in ("households", "persons", "persons_children")] == [86962, 179172, 79188]
    # The window's first month and the file's last: January 2023 Beaver 214, 499, 237 and the state
    # 77,508, 163,947, 75,392; October 2026 Daggett 19, 27, 7, Utah County 9,800, 22,652, 10,901, the
    # state 72,008, 148,635, 65,736.
    assert [_one(rows, "ut:49001", "2023-01", m).value for m in ("households", "persons", "persons_children")] == [214, 499, 237]
    assert [_one(rows, STATE_UNIT_ID, "2023-01", m).value for m in ("households", "persons", "persons_children")] == [77508, 163947, 75392]
    assert [_one(rows, "ut:49009", "2026-10", m).value for m in ("households", "persons", "persons_children")] == [19, 27, 7]
    assert [_one(rows, "ut:49049", "2026-10", m).value for m in ("households", "persons", "persons_children")] == [9800, 22652, 10901]
    assert [_one(rows, STATE_UNIT_ID, "2026-10", m).value for m in ("households", "persons", "persons_children")] == [72008, 148635, 65736]


def test_adults_are_persons_less_children_and_flagged_derived(rows):
    # Salt Lake, July 2025: 70,799 - 30,083 = 40,716. Daggett: 29 - 14 = 15. The state: 179,172 - 79,188 = 99,984.
    adults = _one(rows, "ut:49035", "2025-07", "persons_adults")
    assert adults.value == 40716 and adults.flags == ("derived",)
    assert _one(rows, "ut:49009", "2025-07", "persons_adults").value == 15
    state = _one(rows, STATE_UNIT_ID, "2025-07", "persons_adults")
    assert state.value == 99984 and state.flags == ("state_total", "derived")
    # Nothing the extract prints is flagged derived.
    assert {r.measure for r in rows if "derived" in r.flags} == {"persons_adults"}
    assert all("derived" in r.flags for r in rows if r.measure == "persons_adults")


def test_geography(rows):
    beaver = _one(rows, "ut:49001", "2025-07", "persons")
    assert beaver.county_fips == "49001" and beaver.source_unit_name == "Beaver" and beaver.state_fips == "49" and beaver.flags == ()
    assert _one(rows, "ut:49035", "2025-07", "persons").source_unit_name == "Salt Lake"
    assert _one(rows, "ut:49049", "2025-07", "persons").source_unit_name == "Utah"  # the county, not the state row
    assert _one(rows, "ut:49057", "2025-07", "persons").source_unit_name == "Weber"
    state = _one(rows, STATE_UNIT_ID, "2025-07", "persons")
    assert state.county_fips is None and state.source_unit_name == "State of Utah" and state.flags == ("state_total",)
    assert len({r.county_fips for r in rows if r.county_fips}) == 29
    assert len({r.source_unit_id for r in rows}) == 30


def test_window_and_shape(rows):
    months = sorted({r.month for r in rows})
    assert months[0] == "2023-01" and months[-1] == "2026-10" and len(months) == 46
    assert len(rows) == 46 * 30 * 4
    assert {r.measure for r in rows} == {"households", "persons", "persons_children", "persons_adults"}
    assert {r.vintage for r in rows} == {"2026-12-04"} and {r.raw_sha256 for r in rows} == {META["raw_sha256"]}
    check_unique(rows)


def test_april_2025_state_persons_disagree_with_the_counties(rows):
    # The state row prints 181,446 individuals; the 29 counties add to 181,466. Cases (88,162) and
    # children (80,104) agree. The derived adults inherit the disagreement.
    state = _one(rows, STATE_UNIT_ID, "2025-04", "persons")
    assert state.value == 181446 and state.flags == ("state_total", "component_mismatch")
    assert sum(r.value for r in rows if r.month == "2025-04" and r.measure == "persons" and r.county_fips) == 181466
    assert _one(rows, STATE_UNIT_ID, "2025-04", "households").flags == ("state_total",)
    assert _one(rows, STATE_UNIT_ID, "2025-04", "persons_children").flags == ("state_total",)
    assert _one(rows, STATE_UNIT_ID, "2025-04", "persons_adults").flags == ("state_total", "component_mismatch", "derived")
    assert {(r.month, r.measure) for r in rows if "component_mismatch" in r.flags} == {("2025-04", "persons"), ("2025-04", "persons_adults")}


def test_a_program_label_in_another_case_is_the_same_program(records):
    # April 2018's state row is typed `sNAP (Food Stamps)`: 79,934 cases, 193,732 individuals, 100,966
    # children. The extract's own collation ignores case, so it is that month's SNAP state row.
    assert sum(r[4] == "sNAP (Food Stamps)" for r in records) == 1 and sum(r[4] == "child Care" for r in records) == 7
    out = _parse(records, first_month="2018-04")
    assert [_one(out, STATE_UNIT_ID, "2018-04", m).value for m in ("households", "persons", "persons_children")] == [79934, 193732, 100966]
    assert len([r for r in out if r.month == "2018-04"]) == 30 * 4


# ---- Refusals in the rows


@pytest.mark.parametrize("label", ["SNAP", "WIC", None])
def test_changed_program_vocabulary_rejected(records, label):
    with pytest.raises(ParseError, match="BENEFIT_TYPE values changed"):
        _parse(_edit(records, 202507, "Beaver", BENEFIT_TYPE=label))


def test_every_snap_label_renamed_rejected(records):
    renamed = [(*r[:4], "SNAP", *r[5:]) if r[4].casefold() == SNAP.casefold() else r for r in records]
    with pytest.raises(ParseError, match="BENEFIT_TYPE values changed"):
        _parse(renamed)


@pytest.mark.parametrize("month_id", [202513, 202500, 2507, "202507", None, True])
def test_month_id_that_is_not_a_month_rejected(records, month_id):
    with pytest.raises(ParseError, match="MONTH_ID is not YYYYMM"):
        _parse(_edit(records, 202507, "Beaver", MONTH_ID=month_id))


def test_year_disagreeing_with_month_rejected(records):
    with pytest.raises(ParseError, match="YEAR 2024 disagrees with 2025-07"):
        _parse(_edit(records, 202507, "Beaver", YEAR=2024))


@pytest.mark.parametrize("caption", [dt.date(2025, 7, 2), dt.date(2025, 8, 1), None])
def test_caption_that_is_not_the_first_of_the_month_rejected(records, caption):
    with pytest.raises(ParseError, match="MONTH_CAPTION .* is not the first of 2025-07"):
        _parse(_edit(records, 202507, "Beaver", MONTH_CAPTION=caption))


@pytest.mark.parametrize("name", ["Salt Lake City", "beaver", "Beaver County", None])
def test_unknown_county_rejected(records, name):
    with pytest.raises(ParseError, match="not a Utah county in the Census list"):
        _parse(_edit(records, 202507, "Beaver", COUNTY_NAME=name))


def test_duplicate_county_month_rejected(records):
    dup = next(r for r in records if _is(r, 202507, "Weber"))
    with pytest.raises(ParseError, match="'Weber': duplicate county-month"):
        _parse([*records, dup])


def test_month_short_a_county_or_the_state_row_rejected(records):
    with pytest.raises(ParseError, match=r"2025-07: 29 SNAP rows, expected 30; missing \['Daggett'\]"):
        _parse(_without(records, 202507, "Daggett"))
    with pytest.raises(ParseError, match=r"2025-07: 29 SNAP rows, expected 30; missing \['State of Utah'\]"):
        _parse(_without(records, 202507, "State of Utah"))


@pytest.mark.parametrize("column", ["NUM_CASES", "NUM_INDIVIDUALS", "NUM_CHILDREN"])
@pytest.mark.parametrize("cell", [None, -1, 215.0, "215", True])
def test_count_that_is_not_a_whole_number_rejected(records, column, cell):
    with pytest.raises(ParseError, match=f"{column}: not a non-negative whole number"):
        _parse(_edit(records, 202507, "Beaver", **{column: cell}))


def test_more_children_than_individuals_rejected(records):
    with pytest.raises(ParseError, match="NUM_CHILDREN 507 exceeds NUM_INDIVIDUALS 506"):
        _parse(_edit(records, 202507, "Beaver", NUM_CHILDREN=507))


def test_a_skipped_month_or_a_late_start_rejected(records):
    with pytest.raises(ParseError, match="SNAP months skip 2024-03: the next is 2024-04"):
        _parse(_without(records, 202403))
    with pytest.raises(ParseError, match="SNAP months skip 2023-01: the next is 2023-02"):
        _parse(_without(records, 202301))


def test_no_rows_in_the_window_rejected(records):
    with pytest.raises(ParseError, match="no SNAP rows from 2030-01"):
        _parse(records, first_month="2030-01")


def test_children_equal_to_individuals_is_read_with_no_adults(records):
    # Children are a subset of individuals, so a county-month whose every recipient is a child
    # (Daggett, July 2025, 29 individuals) is a possible count; only more children than that is not.
    out = _parse(_edit(records, 202507, "Daggett", NUM_CHILDREN=29))
    assert _one(out, "ut:49009", "2025-07", "persons_children").value == 29
    assert _one(out, "ut:49009", "2025-07", "persons_adults").value == 0


def test_a_zero_is_read_as_zero(records):
    out = _parse(_edit(records, 202507, "Daggett", NUM_CHILDREN=0))
    assert _one(out, "ut:49009", "2025-07", "persons_children").value == 0
    assert _one(out, "ut:49009", "2025-07", "persons_adults").value == 29


def test_rows_before_the_window_are_not_read(records):
    # A broken count in December 2022 does not stop the parse; the same count in January 2023 does.
    _parse(_edit(records, 202212, "Beaver", NUM_CASES=None))
    with pytest.raises(ParseError):
        _parse(_edit(records, 202301, "Beaver", NUM_CASES=None))


# ---- Refusals in the file, on workbooks built here


def _zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            # A fixed time, so the same members always make the same bytes.
            z.writestr(zipfile.ZipInfo(name, date_time=(2026, 12, 1, 9, 55, 38)), data, zipfile.ZIP_DEFLATED)
    return buf.getvalue()


ROW = (2025, 202507, dt.date(2025, 7, 1), "Southwest", "Beaver", SNAP, 215, 506, 234, 6710, 0.0754, None)


def _hyper(columns=EXPECTED_COLUMNS, row=ROW, extra_table: bool = False) -> bytes:
    """A Hyper database with "Extract"."Extract" of the given columns and one row."""
    from tableauhyperapi import Connection, CreateMode, HyperProcess, Inserter, SqlType, TableDefinition, TableName, Telemetry

    types = {"BIG_INT": SqlType.big_int, "DATE": SqlType.date, "TEXT": SqlType.text, "DOUBLE": SqlType.double}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "built.hyper"
        with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_config": ""}) as hyper:
            with Connection(hyper.endpoint, str(path), CreateMode.CREATE) as conn:
                conn.catalog.create_schema("Extract")
                table = TableDefinition(TableName("Extract", "Extract"), [TableDefinition.Column(n, types[t]()) for n, t in columns])
                conn.catalog.create_table(table)
                with Inserter(conn, table) as ins:
                    ins.add_row(row)
                    ins.execute()
                if extra_table:
                    conn.catalog.create_table(TableDefinition(TableName("Extract", "Other"), [TableDefinition.Column("X", SqlType.big_int())]))
        return path.read_bytes()


def test_a_built_workbook_reads_back():
    assert read_extract(_zip({EXTRACT_MEMBER: _hyper()})) == [(2025, 202507, dt.date(2025, 7, 1), "Beaver", SNAP, 215, 506, 234)]


def test_not_a_zip_rejected():
    with pytest.raises(ParseError, match="not a packaged workbook"):
        parse_workbook(b"<!DOCTYPE html><html>captcha</html>", vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_zip_without_the_extract_rejected():
    with pytest.raises(ParseError, match="no member 'Data/Public Assistance/Public Assistance"):
        read_extract(_zip({"Data/Public Assistance/HEAT (TableauLegislative).hyper": _hyper(), "PublicAssist_extended.twb": b"<workbook/>"}))


def test_member_that_is_not_a_hyper_database_rejected():
    with pytest.raises(ParseError, match="Hyper could not read it"):
        read_extract(_zip({EXTRACT_MEMBER: b"not a database"}))


def test_renamed_column_rejected():
    columns = [("NUM_HOUSEHOLDS", t) if n == "NUM_CASES" else (n, t) for n, t in EXPECTED_COLUMNS]
    with pytest.raises(ParseError, match="columns changed"):
        read_extract(_zip({EXTRACT_MEMBER: _hyper(columns)}))


def test_retyped_column_rejected():
    columns = [(n, "DOUBLE") if n == "NUM_CASES" else (n, t) for n, t in EXPECTED_COLUMNS]
    with pytest.raises(ParseError, match="columns changed"):
        read_extract(_zip({EXTRACT_MEMBER: _hyper(columns, row=(*ROW[:6], 215.0, *ROW[7:]))}))


def test_added_column_rejected():
    with pytest.raises(ParseError, match="columns changed"):
        read_extract(_zip({EXTRACT_MEMBER: _hyper([*EXPECTED_COLUMNS, ("NUM_ADULTS", "BIG_INT")], row=(*ROW, 272))}))


def test_second_table_rejected():
    with pytest.raises(ParseError, match="tables .* expected only"):
        read_extract(_zip({EXTRACT_MEMBER: _hyper(extra_table=True)}))


def test_reading_leaves_no_log_in_the_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    read_extract(_zip({EXTRACT_MEMBER: _hyper()}))
    assert list(tmp_path.iterdir()) == []


# ---- Revisions between two vintages


def test_revisions_name_each_printed_cell_that_differs(records):
    older = _parse(records)
    # Beaver, July 2025: 506 individuals. Weber, January 2023: 9,052 cases.
    newer = _parse(_edit(_edit(records, 202507, "Beaver", NUM_INDIVIDUALS=510), 202301, "Weber", NUM_CASES=1))
    assert revisions(older, newer) == [("ut:49001", "2025-07", "persons", 506, 510), ("ut:49057", "2023-01", "households", 9052, 1)]
    assert revisions(older, older) == []
    # A month only the newer vintage holds is not a revision.
    assert revisions([r for r in older if r.month < "2026-10"], older) == []


def _short(records):
    """The records with every SNAP row from July 2026 on removed: a republication four months shorter."""
    return [r for r in records if not (r[1] >= 202607 and r[4].casefold() == SNAP.casefold())]


def test_a_shorter_republication_shows_no_revision_but_withdrawn_names_its_cells(records):
    older, newer = _parse(records), _parse(_short(records))
    assert max(r.month for r in newer) == "2026-06"
    assert revisions(older, newer) == []
    gone = withdrawn(older, newer)
    assert len(gone) == 4 * 30 * 4
    assert sorted({m for _, m, _ in gone}) == ["2026-07", "2026-08", "2026-09", "2026-10"]
    assert withdrawn(older, older) == [] and withdrawn(newer, older) == []


# ---- The fetcher

PAGE = b"""<object class="tableauViz"><param name="host_url" value="https%3A%2F%2Fpublic.tableau.com%2F" />
     <param name="name" value="PublicAssist_extended/PublicAssistance" /></object>
   <param name="name" value="PublicAssist_extended_tablet/PublicAssistance" />"""
EXTRACT_A, EXTRACT_B = b"extract published in November", b"extract published in December"


def _info(views: int, workbook: str = "PublicAssist_extended") -> bytes:
    # Every real answer can carry a different view count.
    return json.dumps({"workbookRepoUrl": workbook, "lastPublishDate": 1796145886621, "viewCount": views}).encode()


def _packaged(extract: bytes, request: int) -> bytes:
    """A packaged workbook as Tableau Public serves it: the same members, the XML one written anew on each request."""
    return _zip({"Data/Public Assistance/HEAT (TableauLegislative).hyper": b"heat", EXTRACT_MEMBER: extract, "PublicAssist_extended.twb": f"<workbook request='{request}'/>".encode()})


_REQUESTS = itertools.count(1)  # across every mocked server, so no two packaged workbooks are the same bytes


def _client(extract=EXTRACT_A, page=PAGE, workbook=None, workbook_status=200, info=None, requested=None, served=None):
    seen = requested if requested is not None else []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append((req.method, str(req.url)))
        if str(req.url) == LANDING_URL:
            return httpx.Response(200, content=page, headers={"content-type": "text/html"})
        if str(req.url) == WORKBOOK_URL:
            body = workbook if workbook is not None else _packaged(extract, next(_REQUESTS))
            if served is not None:
                served.append(body)
            return httpx.Response(workbook_status, content=body, headers={"content-type": "application/x-twb"})
        if str(req.url) == INFO_URL:
            return httpx.Response(200, content=info if info is not None else _info(len(seen)), headers={"content-type": "application/json"})
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


def _fetch(raw, date, **kw):
    return fetch_ut(raw_dir=raw, fetch_date=date, client=_client(**kw), pause=0)


def test_fetch_archives_page_workbook_and_record(tmp_path):
    raw = tmp_path / "data" / "raw"
    requested, served = [], []
    recs = _fetch(raw, dt.date(2026, 12, 4), requested=requested, served=served)
    assert requested == [("GET", LANDING_URL), ("GET", WORKBOOK_URL), ("GET", INFO_URL)]
    day = raw / "ut" / "2026-12-04"
    assert sorted(p.name for p in day.iterdir()) == ["PublicAssist_extended.twbx", "pubassist.html", "single_workbook.json"]
    # The workbook is stored as served, whole.
    stored = (day / "PublicAssist_extended.twbx").read_bytes()
    assert [stored] == served and extract_bytes(stored) == EXTRACT_A
    assert [r.path for r in recs] == [f"data/raw/ut/2026-12-04/{n}" for n in ("pubassist.html", "PublicAssist_extended.twbx", "single_workbook.json")]
    assert recs[1].sha256 == sha256_of(stored) and recs[1].url == WORKBOOK_URL
    assert len(read_log(raw / "fetch_log.jsonl")) == 3


def test_a_repackaged_workbook_with_the_same_extract_stores_nothing(tmp_path):
    raw = tmp_path / "data" / "raw"
    _fetch(raw, dt.date(2026, 12, 4))
    requested, served = [], []
    recs = _fetch(raw, dt.date(2026, 12, 7), requested=requested, served=served)
    # The zip's bytes differ from the stored copy's; the extract's do not. The record is not asked for again.
    assert requested == [("GET", LANDING_URL), ("GET", WORKBOOK_URL)]
    assert served[0] != (raw / "ut" / "2026-12-04" / "PublicAssist_extended.twbx").read_bytes() and extract_bytes(served[0]) == EXTRACT_A
    assert not (raw / "ut" / "2026-12-07").exists()
    assert [(r.url, r.stored) for r in recs] == [(LANDING_URL, False)]
    assert [r.url for r in read_log(raw / "fetch_log.jsonl")].count(WORKBOOK_URL) == 1


def test_a_new_extract_is_stored_under_its_own_date_with_its_record(tmp_path):
    raw = tmp_path / "data" / "raw"
    _fetch(raw, dt.date(2026, 12, 4))
    recs = _fetch(raw, dt.date(2027, 1, 4), extract=EXTRACT_B, info=_info(8604))
    assert sorted(p.name for p in (raw / "ut" / "2027-01-04").iterdir()) == ["PublicAssist_extended.twbx", "single_workbook.json"]
    assert extract_bytes((raw / "ut" / "2027-01-04" / "PublicAssist_extended.twbx").read_bytes()) == EXTRACT_B
    assert extract_bytes((raw / "ut" / "2026-12-04" / "PublicAssist_extended.twbx").read_bytes()) == EXTRACT_A
    assert [r.stored for r in recs] == [False, True, True]
    # And the week after, nothing.
    assert [r.stored for r in _fetch(raw, dt.date(2027, 1, 11), extract=EXTRACT_B)] == [False]


def test_a_record_that_failed_is_fetched_on_the_next_run(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes, match="not a Tableau Public workbook record"):
        _fetch(raw, dt.date(2026, 12, 4), info=b"<html>busy</html>")
    assert sorted(p.name for p in (raw / "ut" / "2026-12-04").iterdir()) == ["PublicAssist_extended.twbx", "pubassist.html"]
    recs = _fetch(raw, dt.date(2026, 12, 7))
    assert [Path(r.path).name for r in recs] == ["pubassist.html", "single_workbook.json"]
    assert (raw / "ut" / "2026-12-07" / "single_workbook.json").exists()


def test_a_record_for_another_workbook_is_refused(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes, match="the workbook record is for 'Other'"):
        _fetch(raw, dt.date(2026, 12, 4), info=_info(1, workbook="Other"))
    assert not (raw / "ut" / "2026-12-04" / "single_workbook.json").exists()


@pytest.mark.parametrize("body, message", [
    (b"<!DOCTYPE html><html>captcha</html>", "expected a packaged workbook"),
    (_zip({"PublicAssist_extended.twb": b"<workbook/>"}), "no member 'Data/Public Assistance/Public Assistance"),
])
def test_a_download_that_is_not_the_workbook_is_refused_and_not_stored(tmp_path, body, message):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes, match=message):
        _fetch(raw, dt.date(2026, 12, 4), workbook=body)
    assert [p.name for p in (raw / "ut" / "2026-12-04").iterdir()] == ["pubassist.html"]


def test_non_200_workbook_raises_and_stores_no_workbook(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(httpx.HTTPStatusError):
        _fetch(raw, dt.date(2026, 12, 4), workbook_status=500)
    assert [p.name for p in (raw / "ut" / "2026-12-04").iterdir()] == ["pubassist.html"]


def test_page_that_stops_embedding_the_workbook_raises_after_the_workbook_is_kept(tmp_path):
    raw = tmp_path / "data" / "raw"
    # The tablet workbook's name begins with this one's; it is not this one.
    page = b'<param name="name" value="PublicAssist_extended_tablet/PublicAssistance" /><param name="name" value="PublicAssist_2027/PublicAssistance" />'
    with pytest.raises(LinkMoved):
        _fetch(raw, dt.date(2026, 12, 4), page=page)
    assert extract_bytes((raw / "ut" / "2026-12-04" / "PublicAssist_extended.twbx").read_bytes()) == EXTRACT_A
    assert (raw / "ut" / "2026-12-04" / "single_workbook.json").exists()


def test_the_archived_page_embeds_the_workbook():
    # The embed as the DWS page writes it (docs/sources/ut.md, section 1), which the fetcher looks for.
    from snap_panel.fetch.ut import _EMBED

    assert _EMBED.search('     <param name="name" value="PublicAssist_extended/PublicAssistance" />')
    assert not _EMBED.search('   <param name="name" value="PublicAssist_extended_phone/ShareofCounty_Assistance" />')


# ---- The parse command's choice of the vintage to compare with


def test_the_vintage_before_is_the_last_stored_workbook_of_an_earlier_date(tmp_path, monkeypatch):
    from snap_panel.commands import ut as command

    raw = tmp_path / "data" / "raw"
    monkeypatch.setattr(command, "RAW_DIR", raw)
    _fetch(raw, dt.date(2026, 12, 4))
    _fetch(raw, dt.date(2026, 12, 7))  # unchanged: nothing stored
    _fetch(raw, dt.date(2027, 1, 4), extract=EXTRACT_B, info=_info(8604))
    first, second = [r for r in read_log(raw / "fetch_log.jsonl") if r.url == WORKBOOK_URL]
    assert command.vintage_before(first) is None
    assert command.vintage_before(second) == first


def _run_parse(tmp_path, monkeypatch, extracts: list[tuple[dt.date, bytes, list]], allow_fewer: bool = False):
    """`parse ut` over workbooks archived on the given dates, each read as the given rows; the rows it would write, or the refusal."""
    import argparse

    from snap_panel.commands import _util
    from snap_panel.commands import ut as command
    from snap_panel.parse import ut as parser

    raw = tmp_path / "data" / "raw"
    for date, extract, _ in extracts:
        _fetch(raw, date, extract=extract, info=_info(1))
    as_read = {extract: rows for _, extract, rows in extracts}
    monkeypatch.setattr(command, "RAW_DIR", raw)
    monkeypatch.setattr(_util, "RAW_DIR", raw)
    monkeypatch.setattr(command, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(parser, "parse_workbook", lambda data, **kw: as_read[extract_bytes(data)])
    written = []
    monkeypatch.setattr(command, "report", lambda source_id, rows: written.append(rows) or 0)
    assert command.parse(argparse.Namespace(vintage=None, allow_fewer=allow_fewer)) == 0
    return written[0]


def test_parse_refuses_a_workbook_that_lacks_months_an_earlier_one_holds(tmp_path, monkeypatch, records):
    full, short = _parse(records), _parse(_short(records))
    archived = [(dt.date(2026, 12, 4), EXTRACT_A, full), (dt.date(2027, 1, 4), EXTRACT_B, short)]
    with pytest.raises(ParseError, match=r"archived 2027-01-04 lacks 480 cells in 4 months that the one archived 2026-12-04 holds: "
                                         r"2026-07, 2026-08, 2026-09, 2026-10\. .*--allow-fewer"):
        _run_parse(tmp_path / "refused", monkeypatch, archived)
    assert _run_parse(tmp_path / "allowed", monkeypatch, archived, allow_fewer=True) is short


def test_parse_measures_against_every_earlier_workbook_not_only_the_last(tmp_path, monkeypatch, records):
    # A short copy that was refused and never replaced does not become the measure of the next one.
    full, short = _parse(records), _parse(_short(records))
    archived = [(dt.date(2026, 12, 4), EXTRACT_A, full), (dt.date(2027, 1, 4), EXTRACT_B, short), (dt.date(2027, 2, 1), b"third", short)]
    with pytest.raises(ParseError, match="archived 2027-02-01 lacks 480 cells .* archived 2026-12-04 holds"):
        _run_parse(tmp_path, monkeypatch, archived)


def test_parse_reads_a_workbook_that_holds_every_earlier_cell(tmp_path, monkeypatch, records):
    full, short = _parse(records), _parse(_short(records))
    assert _run_parse(tmp_path, monkeypatch, [(dt.date(2026, 12, 4), EXTRACT_A, short), (dt.date(2027, 1, 4), EXTRACT_B, full)]) is full
