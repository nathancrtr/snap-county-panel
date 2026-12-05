"""Missouri report rows -> county FIPS.

The Monthly Management Report's county tables print 114 counties and
`ST LOUIS CITY` in upper case without punctuation (`ST CHARLES`,
`STE GENEVIEVE`, `MCDONALD`), which are the 115 Census units for Missouri
once the Census names are upper-cased and stripped of full stops, with two
exceptions in NAME_ALIASES: the report spells DeKalb `DE KALB`, and St. Louis
County needs the word `COUNTY` to tell it from the city (Census: `St. Louis
County` and `St. Louis city`). A bare `ST LOUIS` is refused as ambiguous.

`NOT AVAILABLE` (undefined by the report; read here as cases with no county on
file) is a unit with no county,
`mo:not_available`, inside the STATEWIDE total.
"""

from __future__ import annotations

from pathlib import Path

from snap_panel.crosswalk.counties import County, counties_for_state

STATE_FIPS = "29"
NOT_AVAILABLE = "NOT AVAILABLE"

# printed name -> normalized Census name, where the two differ beyond case and full stops
NAME_ALIASES = {"ST LOUIS COUNTY": "ST LOUIS", "DE KALB": "DEKALB"}
AMBIGUOUS = {"ST LOUIS"}  # city or county; the report always says which


class CrosswalkError(ValueError):
    pass


def _normalise(name: str) -> str:
    return " ".join(name.replace(".", "").upper().split())


def county_lookup(county_codes_path: Path | None = None) -> dict[str, County]:
    """Printed-style name ('ST LOUIS', 'ST LOUIS CITY', 'STE GENEVIEVE') -> County, for Missouri."""
    out = {}
    for name, c in counties_for_state(STATE_FIPS, county_codes_path).items():
        key = _normalise(name)
        if key in out:
            raise CrosswalkError(f"two Missouri counties normalize to {key!r}")
        out[key] = c
    return out


def county_for(printed: str, lookup: dict[str, County]) -> County:
    key = NAME_ALIASES.get(printed, printed)
    if key not in lookup or printed in AMBIGUOUS:
        raise CrosswalkError(f"{printed!r} is not a Missouri county")
    return lookup[key]
