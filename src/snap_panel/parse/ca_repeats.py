"""California county rows that print the same county's row of another month.

A report prints some county rows twice, in two months. The parsers' guard
against copies (`ca_common.check_copied_rows`) compares different counties and
does not look for them. `parse ca` lists them with this module and stops for
none (#93). A repeat of the month before or after is kept as printed, because
the files seldom say which month is the copy, if either is; one a person has
read and judged a copy is named in `ca.CF256_DEFECT_ROWS` or
`ca_cf18.DEFECT_ROWS`, is null there, and so is not listed here.

Rows are compared on the counts the panel carries: every count of the CF 256
and the CF 296, and the CF 18's renewal counts (Items 1 to 16). The CF 18's
other items are left out so that a row copied except for its days to approve
is seen, as Mariposa's January 2026 was. Every file `parse ca` reads is
compared with every other, so a copy from an earlier fiscal year is seen; a
copy from a file that is refused is not, as Madera's January 2026 was not.
Nor is a row copied only in part, or a CF 296 row copied across July 2025, when
its new form added counts.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from snap_panel.parse.ca_cf18 import RENEWAL_MEASURES, printed_month
from snap_panel.parse.ca_common import STATE_UNIT_ID
from snap_panel.parse.common import StateRow

MIN_COUNTS = 5  # counts neither null nor zero a row needs; fewer agree by chance in the smallest counties


@dataclass(frozen=True, order=True)
class Repeat:
    report: str
    name: str
    month: str  # as the report prints it
    repeats: str  # the earliest earlier month with the same counts


# Those in the files archived by 2026-12-22, read and kept as printed (docs/sources/ca.md, Flags and refusals).
KNOWN_REPEATS = frozenset({
    Repeat("CF 256", "Alpine", "2024-06", "2024-05"),
    Repeat("CF 256", "Monterey", "2024-06", "2024-05"),
    Repeat("CF 256", "Tulare", "2025-11", "2025-10"),
    Repeat("CF 256", "Yolo", "2024-09", "2024-08"),
    Repeat("CF 296", "Glenn", "2021-12", "2021-11"),
    Repeat("CF 296", "Marin", "2020-10", "2020-09"),
    Repeat("CF 296", "Napa", "2022-06", "2022-05"),
    Repeat("CF 296", "Plumas", "2021-12", "2020-12"),
    Repeat("CF 296", "Tehama", "2024-10", "2024-09"),
    Repeat("CF 296", "Trinity", "2023-03", "2023-02"),
    Repeat("CF 296", "Tuolumne", "2022-06", "2022-05"),
    Repeat("CF 18", "Alameda", "2024-12", "2024-11"),
    Repeat("CF 18", "Alameda", "2026-05", "2026-04"),
    Repeat("CF 18", "Alpine", "2024-11", "2024-10"),
    Repeat("CF 18", "Calaveras", "2025-12", "2025-11"),
    Repeat("CF 18", "Glenn", "2024-10", "2024-09"),
    Repeat("CF 18", "Glenn", "2025-10", "2025-09"),
    Repeat("CF 18", "Kings", "2026-05", "2026-04"),
    Repeat("CF 18", "Mendocino", "2026-03", "2026-02"),
    Repeat("CF 18", "Monterey", "2026-01", "2025-12"),
    Repeat("CF 18", "Napa", "2024-09", "2024-08"),
    Repeat("CF 18", "Napa", "2025-02", "2025-01"),
    Repeat("CF 18", "Napa", "2025-08", "2025-07"),
    Repeat("CF 18", "San Francisco", "2024-10", "2024-09"),
    Repeat("CF 18", "San Joaquin", "2025-05", "2025-04"),
    Repeat("CF 18", "Santa Barbara", "2025-03", "2025-02"),
    Repeat("CF 18", "Shasta", "2026-09", "2026-08"),
    Repeat("CF 18", "Sierra", "2025-09", "2025-08"),
    Repeat("CF 18", "Siskiyou", "2025-08", "2025-07"),
    Repeat("CF 18", "Siskiyou", "2026-02", "2026-01"),
    Repeat("CF 18", "Sonoma", "2026-08", "2026-07"),
    Repeat("CF 18", "Trinity", "2025-09", "2025-08"),
    Repeat("CF 18", "Trinity", "2026-02", "2026-01"),
})


def repeated_rows(report: str, rows: Iterable[StateRow]) -> list[Repeat]:
    """Each county month of one report's rows whose counts all equal an earlier month's of the same county."""
    counts: dict[tuple[str, str], dict[str, int | None]] = defaultdict(dict)
    names = {}
    for r in rows:
        if r.source_unit_id == STATE_UNIT_ID or (report == "CF 18" and r.measure not in RENEWAL_MEASURES):
            continue
        month = printed_month(r.measure, r.month) if report == "CF 18" else r.month
        counts[(r.source_unit_id, month)][r.measure] = r.value
        names[r.source_unit_id] = r.source_unit_name
    first: dict[tuple, str] = {}
    out = []
    for (unit, month), by_measure in sorted(counts.items()):
        if sum(1 for v in by_measure.values() if v) < MIN_COUNTS:
            continue
        original = first.setdefault((unit, tuple(sorted(by_measure.items()))), month)
        if original != month:
            out.append(Repeat(report, names[unit], month, original))
    return sorted(out)
