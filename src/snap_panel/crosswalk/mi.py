"""Michigan Green Book units -> county FIPS.

Table 24 has one row per county, 83 of them, printed exactly as Census names
them without " County" (`St. Clair` and `St. Joseph` keep the period; Wayne,
Detroit included, is one row). Two further rows are not counties:
`x-Unassigned`, cases with no residential address on file at the time of the
report ("Cases listed in Unassigned county may not have a residential address
available at time of report"), which is unit `mi:unassigned` with no
county_fips and counts toward the statewide row; and `Entire State`, the
statewide row itself, which the parser emits as `mi:state`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "26"
N_COUNTIES = 83
STATE_UNIT_ID = "mi:state"
STATE_ROW_NAME = "Entire State"
UNASSIGNED_UNIT_ID = "mi:unassigned"
UNASSIGNED_ROW_NAME = "x-Unassigned"


class CrosswalkError(ValueError):
    pass


@dataclass(frozen=True)
class MiUnit:
    unit_id: str
    name: str  # as Table 24 prints it
    county_fips: str | None  # None for x-Unassigned


def build_mi_crosswalk(county_codes_path: Path | None = None) -> dict[str, MiUnit]:
    """Printed row name -> unit, for the 83 Census 2020 counties and x-Unassigned."""
    census = counties_for_state(STATE_FIPS, county_codes_path)
    if len(census) != N_COUNTIES:
        raise CrosswalkError(f"Census file lists {len(census)} Michigan counties, expected {N_COUNTIES}")
    out = {name: MiUnit(f"mi:{c.county_fips}", name, c.county_fips) for name, c in census.items()}
    out[UNASSIGNED_ROW_NAME] = MiUnit(UNASSIGNED_UNIT_ID, UNASSIGNED_ROW_NAME, None)
    return out
