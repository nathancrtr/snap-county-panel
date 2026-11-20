"""North Carolina county names -> county FIPS.

NCDHHS prints all 100 counties by their Census names without " County"
("McDowell", "New Hanover"), and reports no combined or non-county units
other than its statewide row, so the map is one to one.
"""

from __future__ import annotations

import re
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "37"


class CrosswalkError(ValueError):
    pass


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def build_nc_crosswalk(names: list[str], county_codes_path: Path | None = None) -> dict[str, tuple[str, str]]:
    """Map each printed county name to (unit id "nc:<slug>", county FIPS).

    Refuses an unknown or repeated name, and requires all 100 counties."""
    counties = counties_for_state(STATE_FIPS, county_codes_path)
    out: dict[str, tuple[str, str]] = {}
    for name in names:
        if name not in counties:
            raise CrosswalkError(f"{name!r} is not a North Carolina county")
        if name in out:
            raise CrosswalkError(f"{name!r} listed twice")
        out[name] = (f"nc:{slug(name)}", counties[name].county_fips)
    missing = sorted(set(counties) - set(out))
    if missing:
        raise CrosswalkError(f"NC counties missing: {missing}")
    return out
