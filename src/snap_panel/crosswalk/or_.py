"""Oregon: county FIPS codes.

ODHS prints a five-digit FIPS code with every county, so no name matching is
needed. The crosswalk only checks that the codes and names the dashboard
carries are exactly the Census 2020 counties of Oregon. Oregon reports no
combined or non-county units, so no unit has a null county_fips.
"""

from __future__ import annotations

from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "41"


class CrosswalkError(ValueError):
    pass


def check_counties(printed: dict[str, str], county_codes_path: Path | None = None) -> None:
    """`printed` maps FIPS -> county name as ODHS prints it; refuse any difference from Census."""
    census = {c.county_fips: short for short, c in counties_for_state(STATE_FIPS, county_codes_path).items()}
    if set(printed) != set(census):
        raise CrosswalkError(f"OR county codes differ from Census: extra {sorted(set(printed) - set(census))}, missing {sorted(set(census) - set(printed))}")
    wrong = {f: (printed[f], census[f]) for f in census if printed[f] != census[f]}
    if wrong:
        raise CrosswalkError(f"OR county names differ from Census for their codes: {wrong}")
