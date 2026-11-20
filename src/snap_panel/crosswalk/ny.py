"""New York social services districts -> county FIPS.

OTDA reports 58 districts: the 57 counties outside New York City, each its own
district, plus New York City (district code 66) covering five counties. A
district that spans counties gets county_fips None and its members are listed
in MULTI_COUNTY_DISTRICTS so a consumer can allocate or aggregate explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "36"
NYC_CODE = 66
NYC_COUNTIES = ("Bronx", "Kings", "New York", "Queens", "Richmond")


@dataclass(frozen=True)
class District:
    code: int
    name: str
    county_fips: str | None
    member_county_fips: tuple[str, ...]  # one entry for a single-county district


class CrosswalkError(ValueError):
    pass


def normalise_code(raw: str) -> int:
    """OTDA zero-pads inconsistently ('01' and '1' both occur)."""
    raw = raw.strip()
    if not raw.isdigit():
        raise CrosswalkError(f"district code not numeric: {raw!r}")
    return int(raw)


def build_ny_crosswalk(district_names: dict[int, str], county_codes_path: Path | None = None) -> dict[int, District]:
    """Map every (code -> name) pair OTDA uses to a District. Refuses unknown names."""
    counties = counties_for_state(STATE_FIPS, county_codes_path)
    nyc_fips = tuple(counties[n].county_fips for n in NYC_COUNTIES)
    out: dict[int, District] = {}
    for code, name in sorted(district_names.items()):
        if code == NYC_CODE:
            if name != "New York City":
                raise CrosswalkError(f"district 66 is {name!r}, expected New York City")
            out[code] = District(code, name, None, nyc_fips)
            continue
        if name not in counties:
            raise CrosswalkError(f"district {code} {name!r} is not a New York county name")
        if name in NYC_COUNTIES:
            raise CrosswalkError(f"district {code} {name!r} is an NYC borough reported separately; crosswalk assumes NYC is one district")
        fips = counties[name].county_fips
        out[code] = District(code, name, fips, (fips,))
    covered = {f for d in out.values() for f in d.member_county_fips}
    missing = {c.county_fips for c in counties.values()} - covered
    if missing:
        raise CrosswalkError(f"NY counties with no district: {sorted(missing)}")
    return out
