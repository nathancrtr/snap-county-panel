"""Which month each county's CF 18 rows count, and the guard on it.

By the form's rule a CF 18 row counts the applications disposed of in the Report
Month it prints (Cell 37) and the renewals due four months earlier. In 22 to 36 of
the 58 counties at a time the rows run one month late: the row printed for a month
holds the month before. The CF 296 prints the same count of applications disposed of,
so Cell 37 shows which. LATE_ROWS records it, and `docs/sources/ca.md` (*The CF 18's
month by county*) gives the evidence. The parser dates every county by the form's rule
(decided 2026-12-09), so the record changes no value; it is what `check_alignment`
holds the files to, because a county that moves changes what its rows mean and loses
or repeats a month.

A row's misfit is the absolute log ratio of Cell 37 to the CF 296's figure, taken for
the same month and for the month before. `check_alignment` sums each over every
WINDOW comparable rows of a county, and refuses when the recorded month's sum is more
than MARGIN above the other month's. Where two neighboring months of the CF 296 are close,
the two misfits differ by little, so a near tie never refuses.

The rows left out are those that cannot tell: a null on either side, a count under
MIN_APPLICATIONS, a Cell 37 equal to the row before's, which is one row printed
twice, and a county's rows from the month CANNOT_PLACE names.

Measured 2026-12-22 over July 2024 to September 2026: the largest excess in 1,267 windows
is 0.125 (Mariposa, November 2024 to February 2025). A window of three comes within 0.03 of
refusing Del Norte's rows of August to October 2024, which are 165 to 186 applications each.

How soon it refuses depends on the direction. With each county's own rows moved a month at
each month of the span, a change from late to the rule is refused by its third printed row 40
percent of the time, by its fourth 80, and by its sixth 94. A change from the rule to late
begins with a repeated row, which is left out, and is refused 17, 40, and 85 percent of the
time. (Each rate is over the changes with that many rows after them in the archive, in the 56
counties compared.)

A count that shifts against the CF 296's with no change of month can refuse too. In a county
recorded by the rule it does when the CF 296 falls month after month and the count is high, or
rises and it is low; in one recorded as late, the reverse. A shift of 10
percent up, made at each month, is refused within six rows 4 percent of the time, and one of
15 percent 9. So the refusal names both causes, and CANNOT_PLACE is the record for the second.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from typing import NamedTuple

from snap_panel.parse.ca_cf18 import _shift
from snap_panel.parse.ca_common import STATE_UNIT_ID
from snap_panel.parse.common import ParseError, StateRow

WINDOW = 4
MARGIN = 0.2
MIN_APPLICATIONS = 25

# County -> the first and last Report Month printed on a run of late rows; None is the start or the
# end of what is archived. A county not named follows the form's rule throughout. Where the rows leave a
# change month open by one or more months, the note gives the range and this holds the likeliest.
_ALWAYS = ((None, None),)
LATE_ROWS: dict[str, tuple[tuple[str | None, str | None], ...]] = {
    **dict.fromkeys(
        ("Alameda", "Amador", "Calaveras", "Colusa", "Humboldt", "Imperial", "Inyo", "Kings", "Lake", "Los Angeles", "Mariposa",
         "Mendocino", "Modoc", "Orange", "San Bernardino", "Santa Cruz", "Shasta", "Solano", "Yolo", "Yuba"), _ALWAYS),
    # Late, then by the rule.
    "Lassen": ((None, "2024-07"),),
    "San Francisco": ((None, "2024-07"),),  # one row, June 2024's printed again; the row before it is in a file the parser refuses
    "San Benito": ((None, "2024-11"),),
    "San Joaquin": ((None, "2024-12"),),
    "Kern": ((None, "2025-04"),),
    "Nevada": ((None, "2025-05"),),
    "Placer": ((None, "2025-05"),),
    "San Luis Obispo": ((None, "2025-05"),),
    "Sutter": ((None, "2025-05"),),
    "San Diego": ((None, "2025-06"),),
    "Santa Barbara": ((None, "2025-06"),),
    "Fresno": ((None, "2025-08"),),
    "Madera": ((None, "2025-08"),),
    "Plumas": ((None, "2026-06"),),
    "Sonoma": ((None, "2026-06"),),  # Cell 37 cannot tell; the expedited approvals can (the note)
    "Butte": ((None, "2026-07"),),  # uncertain: its count may have risen instead (the note)
    # By the rule, then late from a repeated row on; Monterey went back two rows later.
    "Napa": (("2025-02", None),),
    "Alpine": (("2025-04", None),),  # 1 to 14 applications a month, under MIN_APPLICATIONS
    "Monterey": (("2026-01", "2026-02"),),
}

# County -> the first Report Month from which Cell 37 cannot place it, because its count has shifted against the
# CF 296's for both months. The guard skips these rows; LATE_ROWS still says which month they are taken to count.
# Take a county out once its count is back beside the CF 296's.
CANNOT_PLACE: dict[str, str] = {
    "Sutter": "2026-07",  # 7 to 15 percent above the CF 296 for either month
}


class Compared(NamedTuple):
    """One county row: Cell 37 and the CF 296's count for the month it prints and the month before."""

    month: str
    applications: int
    same: int
    before: int

    @property
    def misfits(self) -> tuple[float, float]:
        return abs(math.log(self.applications / self.same)), abs(math.log(self.applications / self.before))


def is_late(county: str, report_month: str) -> bool:
    return any((first or "") <= report_month and (last is None or report_month <= last) for first, last in LATE_ROWS.get(county, ()))


def compared_rows(cf18: Iterable[StateRow], cf296: Iterable[StateRow], *, every: bool = False) -> dict[str, list[Compared]]:
    """County -> its comparable rows in month order; with `every`, small counts and repeated rows too."""

    def series(rows: Iterable[StateRow], measure: str) -> dict[str, dict[str, int]]:
        out: dict[str, dict[str, int]] = defaultdict(dict)
        for r in rows:
            if r.measure == measure and r.source_unit_id != STATE_UNIT_ID and r.value is not None:
                out[r.source_unit_name][r.month] = r.value
        return out

    disposed = series(cf296, "applications_disposed")
    out: dict[str, list[Compared]] = {}
    for county, by_month in sorted(series(cf18, "churn_applications_disposed").items()):
        rows = []
        for m, v in sorted(by_month.items()):
            before = _shift(m, -1)
            same, prior = disposed[county].get(m), disposed[county].get(before)
            if v and same and prior and (every or (v >= MIN_APPLICATIONS and v != by_month.get(before))):
                rows.append(Compared(m, v, same, prior))
        out[county] = rows
    return out


def check_alignment(cf18: Iterable[StateRow], cf296: Iterable[StateRow]) -> int:
    """Raise when a county's rows fit the other month better than the one LATE_ROWS records, by more than
    MARGIN over WINDOW comparable rows, those from its CANNOT_PLACE month on left out. Returns the number of windows compared. Pass every file's rows
    together: a window runs across the fiscal years."""
    windows, moved = 0, []
    for county, rows in compared_rows(cf18, cf296).items():
        if county in CANNOT_PLACE:
            rows = [r for r in rows if r.month < CANNOT_PLACE[county]]
        for i in range(WINDOW, len(rows) + 1):
            run = rows[i - WINDOW : i]
            windows += 1
            recorded = sum(r.misfits[is_late(county, r.month)] for r in run)
            other = sum(r.misfits[not is_late(county, r.month)] for r in run)
            if recorded - other > MARGIN:
                cells = "; ".join(f"{r.month} {'late' if is_late(county, r.month) else 'by the rule'}: {r.applications:,} against {r.same:,} and {r.before:,}" for r in run)
                moved.append(f"{county}, misfit {recorded:.2f} as recorded and {other:.2f} the other way ({cells})")
                break
    if moved:
        raise ParseError(
            f"CF 18: {len(moved)} counties' applications disposed of fit another month of the CF 296 than LATE_ROWS records "
            "(each row's count, then the CF 296's for that month and the month before). Read them with "
            "scripts/ca_cf18_alignment.py. If the log ratio to the other month holds steady at the county's usual level while the ratio "
            "to the recorded month varies, the county moved: correct LATE_ROWS. If the ratio to the recorded month holds steady at a "
            "new level while the other's varies, the count shifted: name the county in CANNOT_PLACE from the first such row, and leave "
            "LATE_ROWS. If both are steady, Cell 37 cannot tell: look at the expedited approvals (Cells 60 to 62) and for a repeated "
            "or skipped month. Either way, correct docs/sources/ca.md:\n  " + "\n  ".join(moved)
        )
    return windows
