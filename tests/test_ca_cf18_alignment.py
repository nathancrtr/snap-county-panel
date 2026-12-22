"""The guard on which month each county's CF 18 rows count. The rows are made here, but for the
tests that say they hold the archive's own figures (docs/sources/ca.md, *The CF 18's month by county*)."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

from snap_panel.commands import ca as command
from snap_panel.crosswalk.ca import build_ca_crosswalk
from snap_panel.parse import ca_cf18_alignment as alignment
from snap_panel.parse.ca_cf18_alignment import check_alignment, compared_rows, is_late
from snap_panel.parse.common import ParseError, StateRow

SCRIPT = Path(__file__).parent.parent / "scripts" / "ca_cf18_alignment.py"
MONTHS = ["2025-06", "2025-07", "2025-08", "2025-09", "2025-10", "2025-11", "2025-12"]
RECORDS = (dict(alignment.LATE_ROWS), dict(alignment.CANNOT_PLACE))  # as shipped; `record` replaces them
COUNTIES = Path(__file__).parent / "fixtures" / "census" / "national_county2020_ca.txt"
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
    monkeypatch.setattr(alignment, "CANNOT_PLACE", {})


@pytest.fixture
def shipped(monkeypatch, record):
    monkeypatch.setattr(alignment, "LATE_ROWS", RECORDS[0])
    monkeypatch.setattr(alignment, "CANNOT_PLACE", RECORDS[1])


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


def test_the_margin_is_a_fifth():
    # Every row holds the month before's count. Four rows are 0.195 apart in log here, and 0.214 below.
    under, over = [1000, 1050] * 3 + [1000], [1000, 1055] * 3 + [1000]
    assert check_alignment(_cf18("Rule", under[:-1]), _cf296("Rule", under)) == 3
    with pytest.raises(ParseError, match=r"misfit 0\.21 as recorded"):
        check_alignment(_cf18("Rule", over[:-1]), _cf296("Rule", over))


def test_counts_under_25_are_left_out():
    small, enough = [24, 18] * 3 + [24], [34, 25] * 3 + [34]
    assert check_alignment(_cf18("Rule", small[:-1]), _cf296("Rule", small)) == 0
    with pytest.raises(ParseError, match="Rule, misfit"):
        check_alignment(_cf18("Rule", enough[:-1]), _cf296("Rule", enough))


def test_a_shifted_count_does_not_refuse_while_the_months_rise_and_fall():
    assert check_alignment(_cf18("Rule", [round(v * 1.1) for v in DISPOSED[1:]]), _cf296("Rule")) == 3


FALLING = [1000, 920, 846, 779, 716, 659, 606]  # 8 percent a month


def test_a_shifted_count_refuses_while_the_months_fall_until_it_is_named(monkeypatch):
    # By the rule to August, then 12 percent above the CF 296, with no change of month.
    cf18 = _cf18("Rule", FALLING[1:3] + [round(v * 1.12) for v in FALLING[3:]])
    with pytest.raises(ParseError, match=r"(?s)the county moved: correct LATE_ROWS.*the count shifted.*CANNOT_PLACE.*\n  Rule, misfit"):
        check_alignment(cf18, _cf296("Rule", FALLING))
    monkeypatch.setitem(alignment.CANNOT_PLACE, "Rule", "2025-09")
    assert check_alignment(cf18, _cf296("Rule", FALLING)) == 0


def test_rows_before_the_named_month_are_still_compared(monkeypatch):
    late = _cf18("Rule", DISPOSED[:-1])
    monkeypatch.setitem(alignment.CANNOT_PLACE, "Rule", "2025-11")  # July to October left: one window
    with pytest.raises(ParseError, match="Rule, misfit"):
        check_alignment(late, _cf296("Rule"))
    assert check_alignment(_cf18("Rule", DISPOSED[1:]), _cf296("Rule")) == 1


def test_naming_one_county_leaves_the_others_compared(monkeypatch):
    monkeypatch.setitem(alignment.CANNOT_PLACE, "Rule", "2025-07")
    with pytest.raises(ParseError, match=r"1 counties' applications.*\n  Late, misfit"):
        check_alignment(_cf18("Rule", DISPOSED[:-1]) + _cf18("Late", DISPOSED[1:]), _cf296("Rule") + _cf296("Late"))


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


def test_the_shipped_records_name_counties():
    names = {name for name, _ in build_ca_crosswalk(COUNTIES).values()}
    assert len(names) == 58 and set(RECORDS[0]) | set(RECORDS[1]) <= names


def test_los_angeles_as_shipped(shipped, monkeypatch):
    # The archive's rows of October 2025 to January 2026, the lapse among them, a month behind.
    months = ["2025-09", "2025-10", "2025-11", "2025-12", "2026-01"]
    cf18 = _cf18("Los Angeles", [47669, 49079, 32130, 43589], months[1:])
    cf296 = _rows("applications_disposed", "Los Angeles", months, [49307, 50253, 32725, 44371, 44856])
    assert check_alignment(cf18, cf296) == 1
    monkeypatch.setattr(alignment, "LATE_ROWS", {})
    with pytest.raises(ParseError, match="Los Angeles, misfit"):
        check_alignment(cf18, cf296)


def test_sutter_as_shipped(shipped, monkeypatch):
    # The archive's rows of July to September 2026, then two made ones: 12 percent high while the CF 296 falls 8 percent a month.
    months = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
    cf18 = _cf18("Sutter", [484, 466, 458, 427, 393], months[1:])
    cf296 = _rows("applications_disposed", "Sutter", months, [422, 436, 427, 414, 381, 351])
    assert check_alignment(cf18, cf296) == 0
    monkeypatch.setattr(alignment, "CANNOT_PLACE", {})
    with pytest.raises(ParseError, match="Sutter, misfit"):
        check_alignment(cf18, cf296)


@pytest.mark.parametrize("moved", [False, True])
def test_parse_ca_runs_the_guard(monkeypatch, tmp_path, moved):
    # The command with every reader and writer replaced; only the two checks across files are its own.
    (tmp_path / "x").write_bytes(b"")
    rec = SimpleNamespace(path="x", sha256="x", fetch_date="2026-12-22")
    names = {"cf256": "a", "dashboard": "b", "cf296": "CF296 July 2025 and Ongoing.xlsx", "cf18": "CF18FY25-26.xlsx"}
    monkeypatch.setattr(command, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(command, "read_log", lambda path: [])
    monkeypatch.setattr(command, "latest_workbooks", lambda log: {k: {n: rec} for k, n in names.items()})
    monkeypatch.setattr(command, "report", lambda source_id, rows: 0)
    monkeypatch.setattr("snap_panel.parse.common.write_mechanism", lambda source_id, rows: tmp_path)
    monkeypatch.setattr("snap_panel.parse.ca.parse_cf256", lambda data, **kw: [])
    monkeypatch.setattr("snap_panel.parse.ca.parse_dashboard", lambda data, **kw: ([], []))
    monkeypatch.setattr("snap_panel.parse.ca_cf296.parse_cf296", lambda data, **kw: _cf296("Rule"))
    monkeypatch.setattr("snap_panel.parse.ca_cf18.parse_cf18", lambda data, **kw: (_cf18("Rule", DISPOSED[:-1] if moved else DISPOSED[1:]), []))
    args = SimpleNamespace(vintage=None)
    if moved:
        with pytest.raises(ParseError, match="Rule, misfit"):
            command.parse(args)
    else:
        assert command.parse(args) == 0


def test_the_script_calls_a_side_and_dates_a_change():
    spec = importlib.util.spec_from_file_location("ca_cf18_alignment_script", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    disposed = [1000, 1300, 1000, 1300, 1000, 1200, 1500]
    rows = compared_rows(_cf18("Late", disposed[:3] + disposed[4:]), _cf296("Late", disposed))["Late"]
    assert (script.side(rows[:3]), script.side(rows[3:])) == ("month before", "same month")
    assert script.last_late(rows)[:2] == ("2025-09", ["2025-09"])
    assert (script.fiscal_year("2026-06"), script.fiscal_year("2026-07")) == ("2025-26", "2026-27")
