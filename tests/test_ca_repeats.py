import pytest

from snap_panel.commands.ca import print_repeats
from snap_panel.parse import ca_cf296
from snap_panel.parse.ca_cf18 import DEFECT_ROWS, due_month
from snap_panel.parse.ca_repeats import KNOWN_REPEATS, MIN_COUNTS, Repeat, repeated_rows
from snap_panel.parse.common import StateRow

RENEWALS = ("renewals_due_sar7", "renewals_due_rrr", "renewals_timely_eligible_sar7", "renewals_timely_eligible_rrr", "renewals_late_eligible_sar7")


def _rows(month, values, unit="ca:31", name="Placer", measures=None):
    return [StateRow("06", None, unit, name, month, m, v, (), "ca", "x", "x") for m, v in zip(measures or [f"m{i}" for i in range(9)], values)]


def test_a_row_equal_to_an_earlier_month_is_listed_against_the_earliest():
    rows = _rows("2025-03", [1, 2, 3, 4, 5, None]) + _rows("2024-01", [1, 2, 3, 4, 5, None]) + _rows("2025-02", [1, 2, 3, 4, 5, None])
    assert repeated_rows("CF 256", rows) == [Repeat("CF 256", "Placer", "2025-02", "2024-01"), Repeat("CF 256", "Placer", "2025-03", "2024-01")]


@pytest.mark.parametrize("other", [
    _rows("2025-02", [1, 2, 3, 4, 6]),  # one count differs
    _rows("2025-02", [1, 2, 3, 4, 5], unit="ca:32", name="Plumas"),  # another county, which check_copied_rows covers
])
def test_a_row_that_differs_is_not(other):
    assert repeated_rows("CF 256", _rows("2025-01", [1, 2, 3, 4, 5]) + other) == []


@pytest.mark.parametrize("values", [[None] * 9, [0] * 9, [1] * (MIN_COUNTS - 1) + [0] * 4])
def test_a_null_or_nearly_empty_row_is_not(values):
    assert repeated_rows("CF 296", _rows("2025-01", values) + _rows("2025-02", values)) == []


def test_the_statewide_row_is_not():
    rows = [r for m in ("2025-01", "2025-02") for r in _rows(m, [1, 2, 3, 4, 5], unit="ca:state", name="Statewide")]
    assert repeated_rows("CF 256", rows) == []


def test_cf18_is_compared_on_its_renewal_counts_and_named_by_the_month_it_prints():
    # The days to approve differ, as in Mariposa's January 2026 row, and the counts are dated by the due month.
    rows = []
    for month, days in (("2025-01", 2), ("2026-01", 1)):
        rows += _rows(due_month(month), [121, 108, 34, 45, 10], measures=RENEWALS) + _rows(month, [days], measures=["adp_expedited_approved_4_7d"])
    assert repeated_rows("CF 18", rows) == [Repeat("CF 18", "Placer", "2026-01", "2025-01")]


def test_no_row_is_both_kept_and_nulled():
    codes = {"20": "Madera", "22": "Mariposa", "10": "Fresno"}
    nulled = {(codes[c], m) for c, m in DEFECT_ROWS if c in codes}
    assert nulled == {("Madera", "2026-01"), ("Mariposa", "2026-01"), ("Fresno", "2025-01")}
    assert not nulled & {(r.name, r.month) for r in KNOWN_REPEATS if r.report == "CF 18"}
    # Plumas's December 2020 is null, so its December 2021, which it copies, repeats nothing.
    assert set(ca_cf296.DEFECT_ROWS) == {("32", "2020-12")}
    assert not [r for r in KNOWN_REPEATS if (r.report, r.name) == ("CF 296", "Plumas")]


def test_a_new_repeat_and_one_no_longer_printed_are_said(capsys):
    rows = {"CF 256": _rows("2025-01", [1, 2, 3, 4, 5]) + _rows("2025-02", [1, 2, 3, 4, 5])}
    found = Repeat("CF 256", "Placer", "2025-02", "2025-01")
    print_repeats(rows, frozenset({found}))
    out = capsys.readouterr()
    assert "1 county months print an earlier month's counts, 1 of them known" in out.out and out.err == ""
    print_repeats(rows, frozenset({Repeat("CF 18", "Yolo", "2025-02", "2025-01")}))
    err = capsys.readouterr().err
    assert "NEW repeated row, not in KNOWN_REPEATS: CF 256 Placer 2025-02 repeats 2025-01" in err
    assert "NO LONGER REPEATED: KNOWN_REPEATS names CF 18 Yolo 2025-02 as repeating 2025-01" in err
