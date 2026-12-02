"""Alabama Table 19 rows -> units.

Table 19 of DHR's monthly statistical report has one row per county, 67 of
them, printed as Census names them without " County" (`DeKalb`, `St. Clair`).
Two further rows are not counties. `AESAP` holds the cases of the Alabama
Elderly Simplified Application Project (the table's footnote gives only the
name), which the table does not assign to any county. It is unit `al:aesap`
with no county_fips and no member counties, and it counts toward the
statewide row (99,137 of the state's 366,546 households in July 2025). `TOTAL` is the statewide row itself, which the parser emits as
`al:state`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "01"
N_COUNTIES = 67
STATE_UNIT_ID = "al:state"
STATE_ROW_NAME = "TOTAL"
AESAP_UNIT_ID = "al:aesap"
AESAP_ROW_NAME = "AESAP"


class CrosswalkError(ValueError):
    pass


@dataclass(frozen=True)
class AlUnit:
    unit_id: str
    name: str  # as Table 19 prints it
    county_fips: str | None  # None for AESAP


def build_al_crosswalk(county_codes_path: Path | None = None) -> dict[str, AlUnit]:
    """Printed row name -> unit, for the 67 Census 2020 counties and AESAP."""
    census = counties_for_state(STATE_FIPS, county_codes_path)
    if len(census) != N_COUNTIES:
        raise CrosswalkError(f"Census file lists {len(census)} Alabama counties, expected {N_COUNTIES}")
    out = {name: AlUnit(f"al:{c.county_fips}", name, c.county_fips) for name, c in census.items()}
    out[AESAP_ROW_NAME] = AlUnit(AESAP_UNIT_ID, AESAP_ROW_NAME, None)
    return out
