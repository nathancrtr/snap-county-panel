"""Texas HHSC county names -> county FIPS.

The workbooks print title-case names ("De Witt", "La Salle") and the
dashboard upper-case ones ("DE WITT"); Census prints "DeWitt County" and "La
Salle County". Names are matched after dropping case and everything but
letters, which makes those one name. Two rows are not counties and carry no
geography: "Call Centers" (dashboard: "CALL CENTER"), cases not assigned to
a county, and "State Office" (workbooks only). "State Total" (dashboard:
"All") is the statewide row.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "48"
N_COUNTIES = 254
CALL_CENTER_UNIT_ID = "tx:call-centers"
STATE_OFFICE_UNIT_ID = "tx:state-office"
NON_COUNTY = {"callcenters": CALL_CENTER_UNIT_ID, "callcenter": CALL_CENTER_UNIT_ID, "stateoffice": STATE_OFFICE_UNIT_ID}
STATE_ROW_KEYS = {"statetotal", "all", "total"}  # workbooks, the dashboard CSV, the dashboard crosstab


class CrosswalkError(ValueError):
    pass


@dataclass(frozen=True)
class TxCounty:
    unit_id: str
    name: str  # Census spelling without " County"
    county_fips: str


def name_key(name: str) -> str:
    return "".join(ch for ch in name.lower() if ch.isalpha())


def build_tx_crosswalk(county_codes_path: Path | None = None) -> dict[str, TxCounty]:
    """name_key(printed name) -> county, for the 254 Census 2020 counties."""
    census = counties_for_state(STATE_FIPS, county_codes_path)
    if len(census) != N_COUNTIES:
        raise CrosswalkError(f"Census file lists {len(census)} Texas counties, expected {N_COUNTIES}")
    out = {name_key(n): TxCounty(f"tx:{c.county_fips}", n, c.county_fips) for n, c in census.items()}
    if len(out) != N_COUNTIES:
        raise CrosswalkError("two Texas counties share a name key")
    return out
