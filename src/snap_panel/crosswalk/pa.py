"""Pennsylvania DHS counties -> county FIPS.

The data.pa.gov dataset prints each county three ways: DHS's own alphabetical
`County Code` (01 Adams to 67 York), the three-digit Census `FIPS County Code`
(001 to 133) and the `County Name`, which is the Census name without
" County". All 67 equal the Census 2020 list exactly; there are no combined
units. Code 00 is the Statewide row, which is not a county and is not mapped
here. The unit id is `pa:<DHS county code>`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "42"
N_COUNTIES = 67


class CrosswalkError(ValueError):
    pass


@dataclass(frozen=True)
class PaCounty:
    code: str  # DHS county code as printed, "01" to "67"
    name: str  # Census name without " County"
    county_fips: str  # five digits


def build_pa_crosswalk(printed: dict[str, tuple[str, str]], county_codes_path: Path | None = None) -> dict[str, PaCounty]:
    """DHS county code -> county, from code -> (FIPS County Code, County Name) as printed.

    Refuses a FIPS code that is not a Pennsylvania county, a name that is not
    the Census name for that code, two codes on one county, and any Census
    county left uncovered."""
    census = {c.county_fips: (name, c) for name, c in counties_for_state(STATE_FIPS, county_codes_path).items()}
    if len(census) != N_COUNTIES:
        raise CrosswalkError(f"Census file lists {len(census)} Pennsylvania counties, expected {N_COUNTIES}")
    out: dict[str, PaCounty] = {}
    for code, (fips3, name) in sorted(printed.items()):
        fips = STATE_FIPS + fips3
        if fips not in census:
            raise CrosswalkError(f"county code {code}: FIPS {fips3!r} is not a Pennsylvania county")
        if census[fips][0] != name:
            raise CrosswalkError(f"county code {code}: FIPS {fips3} is {census[fips][0]!r} in the Census file, printed {name!r}")
        out[code] = PaCounty(code, name, fips)
    fips_used = [c.county_fips for c in out.values()]
    if len(set(fips_used)) != len(fips_used):
        raise CrosswalkError("two county codes share a FIPS code")
    missing = sorted(set(census) - set(fips_used))
    if missing:
        raise CrosswalkError(f"Pennsylvania counties with no row: {missing}")
    return out
