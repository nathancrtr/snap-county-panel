"""Indiana Monthly Management Report county names -> county FIPS.

Each county report names its county on the cover and on every page
("Shelby County"). Four of the 92 are spelled differently from Census 2020:
the reports print "Dekalb", "Lagrange", "Laporte" and "Saint Joseph" where
Census has DeKalb, LaGrange, LaPorte and St. Joseph. The Census spellings are
accepted too. Every Indiana county is its own unit; nothing is combined.
"""

from __future__ import annotations

from pathlib import Path

from snap_panel.crosswalk.counties import County, counties_for_state

STATE_FIPS = "18"
N_COUNTIES = 92
COUNTY_SUFFIX = " County"

# printed name -> Census 2020 name (both without " County")
NAME_ALIASES = {
    "Dekalb": "DeKalb",
    "Lagrange": "LaGrange",
    "Laporte": "LaPorte",
    "Saint Joseph": "St. Joseph",
}


class CrosswalkError(ValueError):
    pass


def in_counties(county_codes_path: Path | None = None) -> dict[str, County]:
    """Printed county name, as on a report cover ("Saint Joseph County"), -> Census county.

    Refuses a Census file that does not hold exactly Indiana's 92 counties, or an alias
    whose Census name is missing from it."""
    counties = counties_for_state(STATE_FIPS, county_codes_path)
    if len(counties) != N_COUNTIES:
        raise CrosswalkError(f"Census file lists {len(counties)} Indiana counties, expected {N_COUNTIES}")
    out = {name + COUNTY_SUFFIX: c for name, c in counties.items()}
    for printed, census in NAME_ALIASES.items():
        if census not in counties:
            raise CrosswalkError(f"alias {printed!r} -> {census!r}: no such Indiana county in the Census file")
        out[printed + COUNTY_SUFFIX] = counties[census]
    return out
