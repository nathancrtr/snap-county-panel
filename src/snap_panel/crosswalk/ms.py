"""Mississippi DHS county offices -> county FIPS.

The FS300A report has 82 rows, one per county, each labeled
`<code> <NAME> COUNTY DHS` and sometimes followed by sub-office codes
(`250 HINDS COUNTY DHS 250+251+252`). Two counties are split into an east and
a west office that the report adds together and prints as
`60 EAST AND WEST BOLIVAR DHS 60+830` and `90 EAST AND WEST CHICKASAW DHS 90+840`.
Those are still one county each (the second code is the other office's), so
they map to a single county and no unit spans counties. The unit id is
`ms:<leading code>`.

The report misspells Itawamba as "ITAWAMBA".
"""

from __future__ import annotations

import re
from pathlib import Path

from snap_panel.crosswalk.counties import County, counties_for_state

STATE_FIPS = "28"
STATE_ROW_NAME = "SO STATE OFFICE"

# printed county name (after stripping the office decoration) -> Census name
NAME_ALIASES = {"ITAWAMBA": "Itawamba"}
_DECORATION = re.compile(r"^(?:EAST AND WEST )?(?P<name>.+?)(?: COUNTY)? DHS(?: \d+(?:\+\d+)*)?$")


class CrosswalkError(ValueError):
    pass


def county_name(label: str) -> str:
    """The county a printed office label names, e.g. 'EAST AND WEST BOLIVAR DHS 60+830' -> 'BOLIVAR'.

    `label` is the row text without its leading code and its three numbers."""
    m = _DECORATION.match(label)
    if not m:
        raise CrosswalkError(f"not a county DHS office label: {label!r}")
    return m.group("name")


def county_lookup(county_codes_path: Path | None = None) -> dict[str, County]:
    """Upper-cased Census county name (without ' County') -> County, for Mississippi."""
    return {name.upper(): c for name, c in counties_for_state(STATE_FIPS, county_codes_path).items()}


def county_for(label: str, lookup: dict[str, County]) -> County:
    printed = county_name(label)
    key = NAME_ALIASES.get(printed, printed).upper()
    if key not in lookup:
        raise CrosswalkError(f"{label!r}: {printed!r} is not a Mississippi county")
    return lookup[key]
