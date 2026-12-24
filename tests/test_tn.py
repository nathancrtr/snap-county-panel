import io
import json
from pathlib import Path

import openpyxl
import pytest

from snap_panel.fetch.tn import archive_filename, discover_reports, report_month
from snap_panel.parse import tn
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.tn import STATE_UNIT_ID, parse_report, parse_reports

FIX = Path(__file__).parent / "fixtures"
TN = FIX / "tn"
COUNTIES = FIX / "census" / "national_county2020_tn.txt"


def _meta(month: str) -> dict:
    return json.loads((TN / f"{month}.json").read_text())


def _reports(*months: str) -> list[tuple[str, bytes, str, str]]:
    return [(m, (TN / f"{m}.xlsx").read_bytes(), _meta(m)["fetch_date"], _meta(m)["raw_sha256"]) for m in months]


def _rows(*months: str, first_month: str = "2023-01"):
    return parse_reports(_reports(*months), county_codes_path=COUNTIES, first_month=first_month)


def _one(rows, unit, measure, month):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def _edited(month: str, edits: dict[str, object]) -> bytes:
    """The workbook with {cell: value} applied (cached values kept, formulas dropped), as xlsx bytes."""
    wb = openpyxl.load_workbook(TN / f"{month}.xlsx", data_only=True)
    for cell, value in edits.items():
        wb.worksheets[0][cell] = value
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _parse(data: bytes, month: str = "2025-07"):
    return parse_report(data, report_month=month, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


@pytest.fixture(scope="module")
def jul25():
    rows, _ = _rows("2025-07")
    return rows


def test_known_cells_july_2025(jul25):
    # Read by eye from 2025-07.xlsx, Sheet1: months May, June, July 2025 over columns B, E, H;
    # Individuals, Caseloads, Issuance under each. Anderson is row 4, Dekalb row 24, Wilson row 98.
    assert _one(jul25, "tn:47001", "persons", "2025-07").value == 7263
    assert _one(jul25, "tn:47001", "households", "2025-07").value == 3784
    assert _one(jul25, "tn:47001", "benefits_usd", "2025-07").value == 1470520
    assert _one(jul25, "tn:47001", "persons", "2025-05").value == 7265  # first column group
    assert _one(jul25, "tn:47001", "benefits_usd", "2025-06").value == 1398847  # middle group
    assert _one(jul25, "tn:47189", "persons", "2025-07").value == 7979
    # The Total row (row 99, repeated as TOTAL in row 103).
    assert _one(jul25, STATE_UNIT_ID, "persons", "2025-07").value == 696791
    assert _one(jul25, STATE_UNIT_ID, "households", "2025-07").value == 345568
    assert _one(jul25, STATE_UNIT_ID, "benefits_usd", "2025-07").value == 145513480


def test_counties_and_state_row(jul25):
    check_unique(jul25)
    units = {r.source_unit_id for r in jul25}
    assert len(units) == 96
    # The report prints "Dekalb"; Census says DeKalb, FIPS 47041.
    dekalb = _one(jul25, "tn:47041", "persons", "2025-07")
    assert dekalb.source_unit_name == "Dekalb" and dekalb.county_fips == "47041" and dekalb.value == 2421
    state = _one(jul25, STATE_UNIT_ID, "persons", "2025-07")
    assert state.county_fips is None and state.flags == ("state_total",)
    assert {r.state_fips for r in jul25} == {"47"}
    assert not [r for r in jul25 if r.flags and r.source_unit_id != STATE_UNIT_ID]


def test_cents_round_half_up():
    # 2023-10.xlsx, column J (October 2023 Issuance): Hardin J39 741793.35, Lawrence J53 918671.16, Sumner J86 2248058.5.
    rows, _ = _rows("2023-10")
    assert _one(rows, "tn:47071", "benefits_usd", "2023-10").value == 741793
    assert _one(rows, "tn:47099", "benefits_usd", "2023-10").value == 918671
    assert _one(rows, "tn:47165", "benefits_usd", "2023-10").value == 2248059
    # Total row prints 138679626.01.
    assert _one(rows, STATE_UNIT_ID, "benefits_usd", "2023-10").value == 138679626


def test_label_misspelling_read_as_february():
    # 2024-04.xlsx row 2 reads "Febuary 2024 | March 2024 | April 2024".
    rows, _ = _rows("2024-04")
    assert _one(rows, STATE_UNIT_ID, "persons", "2024-02").value == 690473
    assert _one(rows, STATE_UNIT_ID, "persons", "2024-04").value == 687395


def test_newest_report_wins_and_revisions_are_counted():
    # State totals read by eye (row 99). August 2023 persons: 708,685 in the August and September
    # reports, 714,507 in the October report. September 2023: 753,214 in September, 698,818 in October.
    rows, rev = _rows("2023-08", "2023-09", "2023-10")
    assert _one(rows, STATE_UNIT_ID, "persons", "2023-08").value == 714507
    assert _one(rows, STATE_UNIT_ID, "persons", "2023-09").value == 698818
    assert _one(rows, STATE_UNIT_ID, "persons", "2023-10").value == 693578
    # June 2023 is in the August report only; July is identical in the August and September reports.
    assert _one(rows, STATE_UNIT_ID, "persons", "2023-06").value == 795059
    assert _one(rows, STATE_UNIT_ID, "persons", "2023-07").value == 721295
    assert _one(rows, STATE_UNIT_ID, "persons", "2023-08").raw_sha256 == _meta("2023-10")["raw_sha256"]
    assert _one(rows, STATE_UNIT_ID, "persons", "2023-06").raw_sha256 == _meta("2023-08")["raw_sha256"]
    state_changes = {(m, r, meas): [(a, b) for u, a, b in v if u == STATE_UNIT_ID] for (m, r, meas), v in rev.cells.items()}
    assert state_changes[("2023-08", "2023-08", "persons")] == [(708685, 714507)]
    assert state_changes[("2023-09", "2023-09", "persons")] == [(753214, 698818)]
    assert not any(m == "2023-07" for m, _, _ in rev.cells)
    assert rev.compared[("2023-07", "2023-08")] == 96
    assert "persons:" in rev.summary()


def test_june_2023_spike_is_on_the_twenty_counties_that_jump_and_no_other():
    # Read from 2023-08.xlsx (June, July, August 2023). Henderson's persons and Montgomery's households are
    # printed without the jump their other measures make.
    rows, _ = _rows("2023-08")
    flagged = {(r.source_unit_name, r.month) for r in rows if "unexplained_spike" in r.flags}
    names = {"Benton", "Cheatham", "Decatur", "Dickson", "Giles", "Hardin", "Henderson", "Henry", "Hickman", "Houston",
             "Humphreys", "Lawrence", "Lewis", "Marshall", "Maury", "Montgomery", "Perry", "Robertson", "Stewart", "Wayne"}
    assert flagged == {(n, "2023-06") for n in names}
    assert all(r.flags == ("unexplained_spike",) for r in rows if (r.source_unit_name, r.month) in flagged)
    # The figures choose the same twenty: dollars fall by more than a fifth from June to July there and by less than 15 percent anywhere else.
    usd = {(r.source_unit_name, r.month): r.value for r in rows if r.measure == "benefits_usd" and r.source_unit_id != STATE_UNIT_ID}
    fall = {n: 1 - usd[n, "2023-07"] / usd[n, "2023-06"] for n, m in usd if m == "2023-06"}
    assert {n for n, f in fall.items() if f > 0.2} == names and max(f for n, f in fall.items() if n not in names) < 0.15
    assert _one(rows, "tn:47077", "persons", "2023-06").value == 4059
    assert _one(rows, "tn:47125", "households", "2023-06").value == 8340
    assert _one(rows, STATE_UNIT_ID, "persons", "2023-06").flags == ("state_total",)


def test_months_before_january_2023_are_dropped():
    # With the default first month, the February 2023 report holds December 2022 too; none is emitted.
    # 2025-07 stands in: its May 2025 column is dropped when first_month is June.
    rows, _ = _rows("2025-07", first_month="2025-06")
    assert {r.month for r in rows} == {"2025-06", "2025-07"}


def test_report_month_must_match_labels():
    with pytest.raises(ParseError, match="not the three months ending 2025-06"):
        _parse((TN / "2025-07.xlsx").read_bytes(), month="2025-06")


def test_refuses_unknown_county():
    with pytest.raises(ParseError, match="not a Tennessee county"):
        _parse(_edited("2025-07", {"A4": "Atlantis"}))


def test_refuses_repeated_county():
    with pytest.raises(ParseError, match="appears twice"):
        _parse(_edited("2025-07", {"A5": "Anderson"}))


def test_refuses_moved_measure_header():
    with pytest.raises(ParseError, match="measure headers changed"):
        _parse(_edited("2025-07", {"C3": "Households"}))


def test_refuses_unknown_month_label():
    with pytest.raises(ParseError, match="unknown month name"):
        _parse(_edited("2025-07", {"B2": "Mya 2025"}))


def test_refuses_non_integer_count():
    with pytest.raises(ParseError, match=r"column B.*not a whole"):
        _parse(_edited("2025-07", {"B4": 7265.5}))


def test_refuses_text_in_a_cell():
    with pytest.raises(ParseError, match="not a number"):
        _parse(_edited("2025-07", {"D4": "n/a"}))


def test_refuses_total_that_differs_from_counties():
    # A county cell edited after the formula was cached: counties no longer sum to Total.
    with pytest.raises(ParseError, match="counties sum to"):
        _parse(_edited("2025-07", {"H4": 7264}))


def test_refuses_total_rows_that_disagree():
    with pytest.raises(ParseError, match="Total and TOTAL rows disagree"):
        _parse(_edited("2025-07", {"H103": 696790}))


def test_refuses_missing_title_header_row():
    with pytest.raises(ParseError, match="no COUNTY header"):
        _parse(_edited("2025-07", {"A2": "County name"}))


def test_discover_reports_from_index():
    html = (TN / "index.html").read_text(encoding="utf-8")
    found = discover_reports(html)
    months = sorted({m for m, _ in found})
    # Read from the page: monthly links January 2023 to August 2026, 44 months, each with a workbook.
    assert months[0] == "2023-01" and months[-1] == "2026-08" and len(months) == 44
    assert all((m, "xlsx") in found for m in months)
    # The page links January 2023's workbook in the PDF line and again in the Excel line; there is no January 2023 PDF.
    assert ("2023-01", "pdf") not in found
    assert found[("2023-02", "pdf")] == "https://www.tn.gov/content/dam/tn/human-services/documents/2023%20-02%20SNAP%20Participation%20Report.pdf"
    assert found[("2023-01", "xlsx")].endswith("/SNAP%20Participation%20Report%202023%20January.xlsx")
    assert found[("2025-07", "xlsx")].endswith("/2025-07%20SNAP%20Participation%20Report%20July%202025.xlsx")
    assert archive_filename("2025-07", "xlsx") == "2025-07.xlsx"


def test_report_month_from_each_name_style():
    base = "https://www.tn.gov/content/dam/tn/human-services/documents/"
    assert report_month(base + "2023%2010%20SNAP%20Participation%20Report%202023%20October.xlsx") == "2023-10"
    assert report_month(base + "2023%20-09%20SNAP%20Participation%20Report.pdf") == "2023-09"
    assert report_month(base + "SNAP%20Participation%20Report%202023%20September.xlsx") == "2023-09"
    with pytest.raises(RuntimeError, match="not understood"):
        report_month(base + "2024%20SNAP%20Participation%20Report%20Q1.pdf")


def test_discover_refuses_unreadable_recent_name_but_skips_old_ones():
    base = "/content/dam/tn/human-services/documents/"
    old = f'<a href="{base}2019_06%20Snap%20Participation%20Report.pdf">x</a>'
    assert discover_reports(old) == {}
    with pytest.raises(RuntimeError, match="not understood"):
        discover_reports(f'<a href="{base}2025%20SNAP%20Participation%20Report%20Q1.pdf">x</a>')


def test_sumners_february_2023_households_are_in_doubt():
    # 2023-04.xlsx, row 86: Sumner 13,166 individuals and 5,374 caseloads in February 2023, 13,125 and 6,320 in March.
    rows, _ = _rows("2023-04")
    assert [_one(rows, "tn:47165", m, "2023-02").value for m in ("persons", "households")] == [13166, 5374]
    assert [_one(rows, "tn:47165", m, "2023-03").value for m in ("persons", "households")] == [13125, 6320]
    assert {(r.source_unit_id, r.month, r.measure, r.flags) for r in rows if "doubtful_value" in r.flags} == {
        ("tn:47165", "2023-02", "households", ("doubtful_value",)),
        (STATE_UNIT_ID, "2023-02", "households", ("state_total", "doubtful_value"))}


def test_march_2025_is_a_series_break_on_persons_and_households_and_not_on_dollars():
    # 2025-04.xlsx, Sheet1: February, March and April 2025. Row 99, Total: 743,940 individuals, 368,435 caseloads and
    # $142,404,471 in February; 688,670, 341,023 and $142,595,599 in March. Row 22, Davidson: 63,577 and 31,737 in
    # February, 58,651 and 29,137 in March, with $12,735,984 and $12,805,687.
    rows, _ = _rows("2025-04")
    three = ("persons", "households", "benefits_usd")
    assert [_one(rows, STATE_UNIT_ID, m, "2025-02").value for m in three] == [743940, 368435, 142404471]
    assert [_one(rows, STATE_UNIT_ID, m, "2025-03").value for m in three] == [688670, 341023, 142595599]
    assert [_one(rows, "tn:47037", m, "2025-02").value for m in three] == [63577, 31737, 12735984]
    assert [_one(rows, "tn:47037", m, "2025-03").value for m in three] == [58651, 29137, 12805687]
    assert {(r.month, r.measure) for r in rows if "series_break" in r.flags} == {("2025-03", "persons"), ("2025-03", "households")}
    assert sum("series_break" in r.flags for r in rows) == 192  # 95 counties and the statewide row, two measures
    assert _one(rows, STATE_UNIT_ID, "persons", "2025-03").flags == ("state_total", "series_break")
    assert _one(rows, "tn:47037", "households", "2025-03").flags == ("series_break",)
    assert _one(rows, "tn:47037", "benefits_usd", "2025-03").flags == ()


def test_a_corrected_figure_in_doubt_stops_the_parse(monkeypatch):
    monkeypatch.setitem(tn.DOUBTFUL_CELLS, ("tn:47165", "2023-02", "households"), 6374)
    with pytest.raises(ParseError, match="prints 5374, and DOUBTFUL_CELLS names 6374"):
        _rows("2023-04")


def test_refuses_a_county_row_left_out():
    wb = openpyxl.load_workbook(TN / "2025-07.xlsx", data_only=True)
    ws = wb.worksheets[0]
    assert ws["A5"].value == "Bedford"
    ws.delete_rows(5)
    buf = io.BytesIO()
    wb.save(buf)
    with pytest.raises(ParseError, match="94 counties, expected the 95 on the Census list"):
        _parse(buf.getvalue())
