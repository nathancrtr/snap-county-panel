"""Iowa HHS rows -> county FIPS.

The data hub's table prints each county with its five-digit Census code
(`fips_county_code`, 19001 Adair to 19197 Wright) and a name that is the
Census 2020 name without " County", except O'Brien, which it prints with a
space for the apostrophe (`O Brien`, 19141). Either spelling is accepted for
that code, and the county's name is the Census one, so the page says
O'Brien. All 99 counties are there in every month and none is combined with
another. The unit id is `ia:<five-digit FIPS>`.

One row a month from January 2017 has no code and the name `DHS`. HHS's F-1
report lists it as "Area 0 - DHS", ahead of its five service areas, and
counts it in the state's total; neither says what cases it holds. It is unit
`ia:dhs` with no county (docs/sources/ia.md, section 3).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "19"
N_COUNTIES = 99
DHS_UNIT_ID = "ia:dhs"
DHS_ROW_NAME = "DHS"

# FIPS -> the name the table prints where it is not the Census name.
PRINTED_NAMES = {"19141": "O Brien"}  # Census: O'Brien County


class CrosswalkError(ValueError):
    pass


@dataclass(frozen=True)
class IaCounty:
    unit_id: str
    name: str  # the Census name without " County", whichever spelling the table prints
    county_fips: str  # five digits


def build_ia_crosswalk(printed: dict[str, str], county_codes_path: Path | None = None) -> dict[str, IaCounty]:
    """`fips_county_code` -> county, from code -> `county_name` as printed.

    Refuses a code that is not an Iowa county, a name that is neither the
    Census name for that code nor its entry in PRINTED_NAMES, and any Census
    county left without a row."""
    census = {c.county_fips: name for name, c in counties_for_state(STATE_FIPS, county_codes_path).items()}
    if len(census) != N_COUNTIES:
        raise CrosswalkError(f"Census file lists {len(census)} Iowa counties, expected {N_COUNTIES}")
    out: dict[str, IaCounty] = {}
    for fips, name in sorted(printed.items()):
        if fips not in census:
            raise CrosswalkError(f"fips_county_code {fips!r} ({name!r}) is not an Iowa county")
        if name not in (census[fips], PRINTED_NAMES.get(fips)):
            raise CrosswalkError(f"fips_county_code {fips} is {census[fips]!r} in the Census file, printed {name!r}")
        out[fips] = IaCounty(f"ia:{fips}", census[fips], fips)
    missing = sorted(set(census) - set(out))
    if missing:
        raise CrosswalkError(f"Iowa counties with no row: {missing}")
    return out
