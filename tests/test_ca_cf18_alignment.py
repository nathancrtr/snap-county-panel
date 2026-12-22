"""The guard on which month each county's CF 18 rows count. The rows are made here, but for the last
tests, which read the archive's own figures as the note prints them (docs/sources/ca.md, *The CF 18's
month by county*)."""

import importlib.util
from pathlib import Path

import pytest

from snap_panel.parse import ca_cf18_alignment as alignment
from snap_panel.parse.ca_cf18_alignment import check_alignment, compared_rows, is_late
from snap_panel.parse.common import ParseError, StateRow

SCRIPT = Path(__file__).parent.parent / "scripts" / "ca_cf18_alignment.py"
MONTHS = ["2025-06", "2025-07", "2025-08", "2025-09", "2025-10", "2025-11", "2025-12"]
DISPOSED = [1000, 1300, 1000, 1300, 1000, 1300, 1000]  # neighboring months 0.26 apart in log


def _rows(measure, county, months, values):
    return [StateRow("06", None, f"ca:{county}", county, m, measure, v, (), "ca", "x", "x") for m, v in zip(months, values)]


def _cf296(county, values=DISPOSED):
    return _rows("applications_disposed", county, MONTHS, values)


def _cf18(county, values, months=MONTHS[1:]):
    return _rows("churn_applications_disposed", county, months, values)


@pytest.fixture(autouse=True)
def record(monkeypatch):
    monkeypatch.setattr(alignment, "LATE_ROWS", {"Late": ((None, None),), "Moved": ((None, "2025-08"),)})


def test_counties_on_their_recorded_month_pass():
    cf18 = _cf18("Rule", DISPOSED[1:]) + _cf18("Late", DISPOSED[:-1]) + _cf18("Moved", DISPOSED[:2] + DISPOSED[3:])
    cf296 = _cf296("Rule") + _cf296("Late") + _cf296("Moved")
    # Moved's September row (1,300) repeats August's and is left out, so five of its six rows compare: 3 + 3 + 2 windows.
    assert check_alignment(cf18, cf296) == 8


@pytest.mark.parametrize(("county", "values"), [("Rule", DISPOSED[:-1]), ("Late", DISPOSED[1:])])
def test_a_county_on_the_other_month_refuses(county, values):
    with pytest.raises(ParseError, match=rf"1 counties' applications.*\n  {county}, misfit 1\.05 as recorded and 0\.00 the other way \(2025-07 "):
        check_alignment(_cf18(county, values), _cf296(county))


def test_a_change_inside_a_file_refuses_until_it_is_recorded(monkeypatch):
    disposed = [1000, 1300, 1100, 1400, 1000, 1300, 1000]
    cf18, cf296 = _cf18("Late", disposed[:3] + disposed[4:]), _cf296("Late", disposed)  # by the rule from October
    with pytest.raises(ParseError, match="Late, misfit"):
        check_alignment(cf18, cf296)
    monkeypatch.setitem(alignment.LATE_ROWS, "Late", ((None, "2025-09"),))
    check_alignment(cf18, cf296)


def test_a_near_tie_does_not_refuse():
    # Each row equals the month before's count exactly, on a county recorded by the rule, but the months are 1 percent apart.
    flat = [1000, 1010, 1000, 1010, 1000, 1010, 1000]
    assert check_alignment(_cf18("Rule", flat[:-1]), _cf296("Rule", flat)) == 3


def test_a_level_shift_does_not_refuse():
    # Butte and Sutter from July 2026: Cell 37 a tenth above either month.
    assert check_alignment(_cf18("Rule", [round(v * 1.1) for v in DISPOSED[1:]]), _cf296("Rule")) == 3


def test_three_rows_are_too_few():
    assert check_alignment(_cf18("Rule", DISPOSED[:3], MONTHS[1:4]), _cf296("Rule")) == 0


@pytest.mark.parametrize(("cf18", "cf296"), [
    (_cf18("Rule", DISPOSED[:-1]), []),  # no CF 296, as Alameda before July 2025
    (_cf18("Rule", [v // 100 for v in DISPOSED[:-1]]), _cf296("Rule", [v // 100 for v in DISPOSED])),  # 10 and 13 a month
    (_cf18("Rule", [1000, 1000, 1000, 1000, 1000, 1000]), _cf296("Rule")),  # one row printed six times
    (_cf18("Rule", [1000, None, 1000, None, 1000, None]), _cf296("Rule")),  # not reported
])
def test_rows_that_cannot_tell_are_left_out(cf18, cf296):
    assert check_alignment(cf18, cf296) == 0


def test_the_statewide_row_is_not_a_county():
    rows = [StateRow("06", None, "ca:state", "Statewide", m, "churn_applications_disposed", v, ("state_total",), "ca", "x", "x") for m, v in zip(MONTHS[1:], DISPOSED)]
    assert compared_rows(rows, []) == {}


def test_late_rows_are_read_by_month():
    assert [is_late("Moved", m) for m in ("2024-07", "2025-08", "2025-09")] == [True, True, False]
    assert is_late("Late", "2030-01") and not is_late("Rule", "2024-07")


def test_plumas_from_june_2026(monkeypatch):
    # The archive's rows of June to September 2026: Cell 37, and the CF 296 of May to September.
    months = ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09"]
    cf18 = _cf18("Plumas", [56, 90, 78, 192], months[1:])
    cf296 = _rows("applications_disposed", "Plumas", months, [57, 49, 85, 69, 190])
    monkeypatch.setitem(alignment.LATE_ROWS, "Plumas", ((None, "2026-06"),))
    assert check_alignment(cf18, cf296) == 1
    monkeypatch.setitem(alignment.LATE_ROWS, "Plumas", ((None, None),))
    with pytest.raises(ParseError, match=r"2026-07 late: 90 against 85 and 49"):
        check_alignment(cf18, cf296)


def test_the_script_calls_a_side_and_dates_a_change():
    spec = importlib.util.spec_from_file_location("ca_cf18_alignment_script", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    disposed = [1000, 1300, 1000, 1300, 1000, 1200, 1500]
    rows = compared_rows(_cf18("Late", disposed[:3] + disposed[4:]), _cf296("Late", disposed))["Late"]
    assert (script.side(rows[:3]), script.side(rows[3:])) == ("month before", "same month")
    assert script.last_late(rows)[:2] == ("2025-09", ["2025-09"])
    assert (script.fiscal_year("2026-06"), script.fiscal_year("2026-07")) == ("2025-26", "2026-27")
