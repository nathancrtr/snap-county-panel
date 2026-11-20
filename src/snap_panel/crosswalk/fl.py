"""Florida DCF county codes -> county FIPS.

The Caseload workbook's `Data` sheet identifies counties by DCF's code, 1 to
67, alphabetical by the old county names, so Miami-Dade sits at 13 where
"Dade" sorted. The workbook's `Lookup` sheet names each code
(`County | County Name | Circuit`); two of its names drop the Census period
("St Johns", "St Lucie"). Every code is a single county, so no unit spans
counties.

Code 99 appears in the `RFAs Received` block only, after the State row, and
is included in that block's State formula. It is not in `Lookup`; the parser
emits it as `fl:99` with county_fips None. What it holds (requests with no
county assigned, presumably) is not documented.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "12"
N_COUNTIES = 67
UNASSIGNED_CODE = 99

# Lookup name -> Census 2020 name without " County"
NAME_ALIASES = {"St Johns": "St. Johns", "St Lucie": "St. Lucie"}


@dataclass(frozen=True)
class FlCounty:
    code: int  # DCF county code, 1-67
    printed: str  # as the Lookup sheet names it
    county_fips: str

    @property
    def unit_id(self) -> str:
        return f"fl:{self.county_fips}"


class CrosswalkError(ValueError):
    pass


def build_fl_crosswalk(code_names: dict[int, str], county_codes_path: Path | None = None) -> dict[int, FlCounty]:
    """Map DCF codes 1-67 to counties. Refuses a missing or extra code, a name
    that is not a Florida county, and a county named twice."""
    if sorted(code_names) != list(range(1, N_COUNTIES + 1)):
        raise CrosswalkError(f"FL county codes should be 1-{N_COUNTIES}, got {sorted(code_names)}")
    census = counties_for_state(STATE_FIPS, county_codes_path)
    out: dict[int, FlCounty] = {}
    for code, printed in sorted(code_names.items()):
        name = NAME_ALIASES.get(printed, printed)
        if name not in census:
            raise CrosswalkError(f"FL county code {code} {printed!r} is not a Florida county")
        out[code] = FlCounty(code, printed, census[name].county_fips)
    fips = [c.county_fips for c in out.values()]
    if len(set(fips)) != len(fips):
        raise CrosswalkError(f"FL Lookup names a county twice: {sorted(f for f in fips if fips.count(f) > 1)}")
    if set(fips) != {c.county_fips for c in census.values()}:
        raise CrosswalkError(f"FL Lookup does not cover the Census counties: missing {sorted({c.county_fips for c in census.values()} - set(fips))}")
    return out
