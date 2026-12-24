"""Maine's enrollment workbook: values read from the sheet's own XML (2026-12-23), the refusals, its
hand import, and where it takes over from the monthly reports."""

import copy
import datetime as dt
from pathlib import Path

import openpyxl
import pytest
from openpyxl.worksheet.table import Table

from snap_panel import cli, paths
from snap_panel.commands import _util, me as me_command
from snap_panel.fetch.archive import archive_bytes, read_log
from snap_panel.fetch.me import FILES_BASE, INDEX_FILENAME, INDEX_URL, WORKBOOK_NAME, WORKBOOK_URL, archived_index_pages, import_me, links_workbook, workbook_records
from snap_panel.parse import me
from snap_panel.parse.common import ParseError
from snap_panel.parse.me_workbook import parse_tables, parse_workbook, read_tables

FIX = Path(__file__).parent / "fixtures"
CODES = FIX / "census" / "national_county2020_me.txt"
BOOK = FIX / "me" / WORKBOOK_NAME
PAGE = (FIX / "me" / "data-reports_2026-12-23.html").read_bytes()
OLD_PAGE = (FIX / "me" / "data-reports.html").read_bytes()
SEPTEMBER = FIX / "me" / "2026-09_SepGEOReport2026.pdf"
DAY = dt.date(2026, 12, 23)


@pytest.fixture(scope="module")
def tables():
    return read_tables(BOOK.read_bytes())


def _parse(tables):
    return parse_tables(tables, vintage="2026-12-23", raw_sha256="sha", county_codes_path=CODES)


@pytest.fixture(scope="module")
def parsed(tables):
    return {(r.source_unit_id, r.month, r.measure): r for r in _parse(tables)}


# (month, unit) -> (persons, households, dollars), read from the cells of worksheets/sheet7.xml in the
# archived file. The dashboard's first page also prints September 2026's 151,788.
READ = {
    ("2024-06", "23001"): (21589, 11746, 4468441),
    ("2024-06", "23005"): (27509, 16703, 5626151),
    ("2024-06", "unknown"): (1262, 757, 15141),
    ("2024-06", "state"): (186744, 107754, 36331974),
    ("2024-11", "23003"): (13934, 8129, 2261502),  # the cell holds 2261501.92
    ("2024-11", "state"): (184911, 107181, 31484915),  # 31484914.9
    ("2025-07", "23001"): (20243, 10818, 3555170),
    ("2025-07", "23031"): (17752, 10507, 2978704),
    ("2025-07", "state"): (174571, 101362, 29689985),
    ("2026-09", "23003"): (12010, 7093, 2072231),
    ("2026-09", "unknown"): (677, 441, 13944),
    ("2026-09", "state"): (151788, 89659, 27548596),
}


def test_values_read_from_the_files_cells(parsed):
    for (month, unit), want in READ.items():
        assert tuple(parsed[f"me:{unit}", month, m].value for m in ("persons", "households", "benefits_usd")) == want, (month, unit)


def test_months_units_and_flags(parsed):
    rows = parsed.values()
    assert len(rows) == 28 * 18 * 3
    assert (min(r.month for r in rows), max(r.month for r in rows)) == ("2024-06", "2026-09")
    assert {(r.source_unit_id, r.source_unit_name) for r in rows if r.county_fips is None} == {("me:unknown", "Other"), ("me:state", "Maine")}
    assert all(r.source_unit_id == f"me:{r.county_fips}" for r in rows if r.county_fips)
    assert all("includes_state_funded" in r.flags for r in rows)
    assert all(("state_total" in r.flags) == (r.source_unit_id == "me:state") for r in rows)
    # Households shift between counties where the workbook takes over; persons and dollars do not.
    assert {(r.month, r.measure) for r in rows if "series_break" in r.flags} == {("2024-06", "households")}
    assert sum("series_break" in r.flags for r in rows) == 18
    assert {(r.source_unit_id, r.month, r.measure) for r in rows if "cents_rounded" in r.flags} == {
        ("me:23003", "2024-11", "benefits_usd"), ("me:state", "2024-11", "benefits_usd")}


# --- refusals ------------------------------------------------------------------------------------


def _row(tables, kind, month, county=None):
    [row] = [r for r in tables[kind] if r["month"] == month and (county is None or r["COUNTY"] == county)]
    return row


@pytest.mark.parametrize("kind, county, column, value, match", [
    ("county", "Knox", "MEMBER_COUNT", 9999, "Knox in 2025-07: 9999 persons of .* is not the rate beside them"),
    ("county", "Knox", "MEMBER_COUNT", None, "Knox in 2025-07: not a count: None"),
    ("county", "Knox", "MEMBER_COUNT", 4070.5, "not a count: 4070.5"),
    ("county", "Other", "MEMBER_COUNT", 1400, "2025-07: the rows sum to 174966 persons, and the state's figure is 174571"),
    ("county", "Knox", "SNAP_ISSUANCE", 727855, "the rows sum to 29689987 benefits_usd"),
    ("county", "Knox", "SNAP_ISSUANCE", 727853.123, "not an amount in dollars: 727853.123"),
    ("county", "Knox", "COUNTY", "Knoxx", "'Knoxx' in 2025-07 is not a Maine county"),
    ("county", "Knox", "COUNTY", "Waldo", "county table: Waldo appears twice in 2025-07"),
    ("households", "Knox", "TOTAL_HOUSEHOLDS", 2437, "the rows sum to 101363 households, and the state's figure is 101362"),
    ("households", "Knox", "TOTAL_HOUSEHOLDS", "2,436", "not a count: '2,436'"),
    ("monthly", None, "TOTAL_HOUSEHOLDS", 101361, "the rows sum to 101362 households"),
    ("totals", None, "SNAP_ISSUANCE", -1, "statewide dollars in 2025-07: not an amount"),
])
def test_a_figure_that_does_not_fit_is_refused(tables, kind, county, column, value, match):
    edited = copy.deepcopy(tables)
    _row(edited, kind, "2025-07", county)[column] = value
    with pytest.raises(ParseError, match=match):
        _parse(edited)


def test_a_statewide_month_given_twice_is_refused(tables):
    for kind in ("monthly", "totals"):
        with pytest.raises(ParseError, match=f"{kind} table: 2025-07 appears twice"):
            _parse({**tables, kind: [*tables[kind], _row(tables, kind, "2025-07")]})


def test_months_missing_or_out_of_step_are_refused(tables):
    def without(month, kinds):
        return {k: [r for r in rows if not (k in kinds and r["month"] == month)] for k, rows in tables.items()}

    with pytest.raises(ParseError, match=r"the totals table's months are not the county table's: \['2026-09'\]"):
        _parse(without("2026-09", ["totals"]))
    with pytest.raises(ParseError, match="no month between 2025-01 and 2025-03"):
        _parse(without("2025-02", tables))
    with pytest.raises(ParseError, match="the first month is 2024-07, expected 2024-06"):
        _parse(without("2024-06", tables))
    assert len(_parse(without("2026-09", tables))) == 27 * 18 * 3
    short = {**tables, "households": [r for r in tables["households"] if (r["month"], r["COUNTY"]) != ("2025-07", "York")]}
    with pytest.raises(ParseError, match="households table: no row for York in 2025-07"):
        _parse(short)


def _edited_book(tmp_path, edit) -> bytes:
    wb = openpyxl.load_workbook(BOOK)
    edit(wb)
    wb.save(tmp_path / "edited.xlsx")
    return (tmp_path / "edited.xlsx").read_bytes()


def _set(sheet, cell, value):
    return lambda wb: wb[sheet].__setitem__(cell, value)


def _redefine(wb):
    for row in wb["Data Dictionary"].iter_rows():
        for c in row:
            if c.value and str(c.value).startswith("Includes all OFI members"):
                c.value = "Includes members open on Federal SNAP benefits."


def _repeat_a_table(wb):
    ws = wb["SNAP Source"]
    ref = next(t.ref for t in ws.tables.values() if [c.value for c in ws[t.ref][0]][1:3] == ["COUNTY", "TOTAL_HOUSEHOLDS"])
    for i, row in enumerate(ws[ref][:3]):
        for j, c in enumerate(row):
            ws.cell(600 + i, 1 + j, c.value)
    ws.add_table(Table(displayName="AGAIN", ref="A600:E602"))


@pytest.mark.parametrize("edit, match", [
    (lambda wb: wb.remove(wb["SNAP Source"]), "no sheet 'SNAP Source'"),
    (_redefine, "read what it counts now"),
    (_repeat_a_table, "a second table with the header of the households table"),
    (_set("SNAP Source", "AA5", "MEMBERS"), "no table with the header of the county table"),
    (_set("SNAP Source", "W6", dt.datetime(2024, 6, 2)), "is not the first of a month"),
    (_set("SNAP Source", "A34", dt.datetime(2026, 10, 1)), "a row under the table is not part of it"),
])
def test_a_workbook_that_has_changed_is_refused(tmp_path, edit, match):
    with pytest.raises(ParseError, match=match):
        read_tables(_edited_book(tmp_path, edit))


# --- the import ----------------------------------------------------------------------------------


def _drop(tmp_path, files):
    drop, raw = tmp_path / "data" / "import" / "me", tmp_path / "data" / "raw"
    drop.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (drop / name).write_bytes(data)
    return drop, raw


def test_the_page_that_replaced_the_reports_is_told_from_the_one_that_listed_them():
    assert links_workbook(PAGE.decode()) and not links_workbook(OLD_PAGE.decode())
    with pytest.raises(ValueError, match="no Geographic Distribution .* table, and no link to OFI Monthly Enrollment Summary.xlsx"):
        links_workbook(PAGE.decode().replace("OFI%20Monthly%20Enrollment", "Other"))


def test_the_page_and_the_workbook_are_archived_and_the_reports_index_stands(tmp_path):
    drop, raw = _drop(tmp_path, {"Data & Reports.html": OLD_PAGE})
    import_me(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 9))
    _drop(tmp_path, {"Data Reporting.html": PAGE, WORKBOOK_NAME: BOOK.read_bytes()})
    recs = import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert [(r.url, Path(r.path).name) for r in recs] == [(INDEX_URL, INDEX_FILENAME), (WORKBOOK_URL, WORKBOOK_NAME)]
    assert WORKBOOK_URL == FILES_BASE + "OFI%20Monthly%20Enrollment%20Summary.xlsx" and list(drop.iterdir()) == []
    assert archived_index_pages(raw) == [OLD_PAGE.decode()]
    assert [r.fetch_date for r in workbook_records(raw)] == ["2026-12-23"]
    # A later workbook alone is taken on the archived page's link, and so is a report the old page links.
    _drop(tmp_path, {WORKBOOK_NAME: _edited_book(tmp_path, _set("SNAP Source", "A1", "later")), "SepGEOReport2026.pdf": b"%PDF"})
    assert len(import_me(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2027, 1, 12))) == 2
    assert [r.fetch_date for r in workbook_records(raw)] == ["2026-12-23", "2027-01-12"]


@pytest.mark.parametrize("files, match", [
    ({WORKBOOK_NAME: BOOK.read_bytes()}, "no saved or archived copy of the Data & Reports page links it"),
    ({"p.html": OLD_PAGE, WORKBOOK_NAME: BOOK.read_bytes()}, "no saved or archived copy of the Data & Reports page links it"),
    ({"p.html": PAGE, WORKBOOK_NAME: b"<html>Request blocked</html>"}, "not an xlsx"),
    ({"p.html": PAGE, "OFI Monthly Enrollment Summary (1).xlsx": BOOK.read_bytes()}, "not the name of a report the index page links, nor 'OFI Monthly"),
    ({"p.html": PAGE, "November 2026 Summary Counts By County.xlsx": BOOK.read_bytes()}, "not the name of a report"),
])
def test_the_import_refuses_what_it_cannot_place(tmp_path, files, match):
    drop, raw = _drop(tmp_path, files)
    with pytest.raises(ValueError, match=match):
        import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert sorted(p.name for p in drop.iterdir()) == sorted(files) and read_log(raw / "fetch_log.jsonl") == []


# --- the parse command ---------------------------------------------------------------------------


@pytest.fixture
def archive(tmp_path, monkeypatch):
    """An archive with September 2026's report and the workbook, and the rows `parse me` writes."""
    from snap_panel.crosswalk.counties import counties_for_state
    from snap_panel.parse import common

    raw = tmp_path / "data" / "raw"
    for mod in (paths, me_command, _util):
        monkeypatch.setattr(mod, "RAW_DIR", raw, raising=False)
        monkeypatch.setattr(mod, "REPO_ROOT", tmp_path, raising=False)
    monkeypatch.setattr("snap_panel.fetch.me.FIRST_MONTH", "2026-09")
    monkeypatch.setattr(me, "counties_for_state", lambda st, path=None: counties_for_state(st, CODES))
    written = {}
    monkeypatch.setattr(common, "write_interim", lambda source_id, rows: written.update({source_id: rows}) or tmp_path / "me.parquet")
    page = (f'<html><head><link rel="canonical" href="{INDEX_URL}"></head><body><h2>Geographic Distribution of Programs and Benefits</h2>'
            "<table><tr><th>Year</th><th>Month</th><th>Overflow A</th></tr><tr><td>2026</td><td>"
            '<a href="/dhhs/sites/maine.gov.dhhs/files/inline-files/Sep.pdf">September (PDF)</a></td><td></td></tr></table></body></html>').encode()

    def store(day, name, data, url=None):
        archive_bytes("me", url or FILES_BASE + name, data, raw_dir=raw, fetch_date=dt.date(2026, 12, day), filename=name, status=0)

    store(5, INDEX_FILENAME, page, INDEX_URL)
    store(5, "Sep.pdf", SEPTEMBER.read_bytes())
    return store, written


def test_the_workbook_is_read_for_every_month_it_holds(archive, capsys):
    store, written = archive
    assert cli.main(["parse", "me"]) == 1
    assert "no archived me workbook" in capsys.readouterr().err
    store(23, WORKBOOK_NAME, BOOK.read_bytes(), WORKBOOK_URL)
    assert cli.main(["parse", "me"]) == 0
    out = capsys.readouterr()
    assert "1512 rows, 28 months 2024-06..2026-09, 18 units" in out.out
    assert {r.vintage for r in written["me"]} == {"2026-12-23"}  # September is the workbook's, not the report's
    # September 2026: 151,788 persons in the workbook and 148,810 in the report.
    assert "the workbook beside the reports, 2026-09 to 2026-09" in out.err and "persons: workbook/report, state 1.0200 to 1.0200; 16 county-months" in out.err


def test_a_newer_workbook_is_measured_against_the_one_before(archive, tmp_path, capsys):
    store, written = archive
    store(23, WORKBOOK_NAME, BOOK.read_bytes(), WORKBOOK_URL)

    def revise(wb):  # Knox and Lincoln, September 2026: one household moves
        ws = wb["SNAP Source"]
        for row in ws["AF6:AH525"]:
            if row[0].value == dt.datetime(2026, 9, 1) and row[1].value in ("Knox", "Lincoln"):
                row[2].value += 1 if row[1].value == "Knox" else -1

    store(24, WORKBOOK_NAME, _edited_book(tmp_path, revise), WORKBOOK_URL)
    assert cli.main(["parse", "me"]) == 0
    assert "me: 2 cells differ from the workbook archived 2026-12-23, in 2026-09" in capsys.readouterr().err
    assert {r.vintage for r in written["me"]} == {"2026-12-24"}

    def cut(wb):
        ws = wb["SNAP Source"]
        for t in ws.tables.values():
            for row in ws[t.ref][1:]:
                if row[0].value == dt.datetime(2026, 9, 1):
                    for c in row:
                        c.value = None

    store(25, WORKBOOK_NAME, _edited_book(tmp_path, cut), WORKBOOK_URL)
    with pytest.raises(ParseError, match="2026-12-25/OFI Monthly Enrollment Summary.xlsx lacks 2026-09, which data/raw/me/2026-12-23/"):
        cli.main(["parse", "me"])


def test_the_reports_are_read_up_to_the_month_before(archive, monkeypatch):
    # The report's month is a stand-in for May 2024's: what matters is which side of June 2024 it is on.
    store, written = archive
    store(23, WORKBOOK_NAME, BOOK.read_bytes(), WORKBOOK_URL)
    from snap_panel.fetch import me as fetch_me

    [rec] = fetch_me.reports_by_month(paths.RAW_DIR).values()
    monkeypatch.setattr(fetch_me, "reports_by_month", lambda raw: {"2024-05": rec})
    real = me.parse_pdf
    monkeypatch.setattr(me, "parse_pdf", lambda data, *, expected_month, **kw: [
        type(r)(**{**r.__dict__, "month": expected_month}) for r in real(data, expected_month="2026-09", **kw)])
    assert cli.main(["parse", "me"]) == 0
    by = {(r.source_unit_id, r.month, r.measure): r for r in written["me"]}
    assert len(by) == 1512 + 54 and by["me:unknown", "2024-05", "persons"].value == 52 and by["me:unknown", "2024-06", "persons"].value == 1262
    assert "includes_state_funded" not in by["me:state", "2024-05", "persons"].flags
    monkeypatch.setattr(fetch_me, "reports_by_month", lambda raw: {"2024-04": rec})
    with pytest.raises(ParseError, match="the reports end at 2024-04, and the workbook begins at 2024-06"):
        cli.main(["parse", "me"])
