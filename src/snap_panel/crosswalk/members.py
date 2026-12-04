"""The member counties of every source unit that spans more than one county.

Six sources report a unit that is not a county and is made of counties:
Illinois offices (32 of 53 serve several counties), New York City (one
district, five counties), Minnesota's joint agencies, Ohio's two combined
units, Virginia's Roanoke County, which carries Salem city, and Hawaii's
Maui Branch (Maui and Kalawao counties). Each crosswalk module lists its own members; this module
pools them under the `source_unit_id` the panel carries, so the analysis can
sum a county input (unemployment, population) to the unit.

Wisconsin's tribal units are not here, Oneida Nation included though its
crosswalk names Brown and Outagamie: a tribe's members are counted outside
the county rows, which are units themselves, so pooling would give the
tribe two counties' labor market and population twice over (decided
2026-10-13). A unit absent from the map is its own county (`county_fips` on
its panel rows), or no place at all (`county_fips` null and no entry here).
"""

from __future__ import annotations

from pathlib import Path

from snap_panel.crosswalk import hi, il, mn, ny, oh, va
from snap_panel.crosswalk.counties import counties_for_state


def unit_members(county_codes_path: Path | None = None) -> dict[str, tuple[str, ...]]:
    """source_unit_id -> member county FIPS, for every unit with more than one."""
    out: dict[str, tuple[str, ...]] = {}
    for number, office in il.OFFICES.items():
        if len(office.member_county_fips) > 1:
            out[f"il:{number}"] = office.member_county_fips
    nyc = counties_for_state(ny.STATE_FIPS, county_codes_path)
    out[f"ny:{ny.NYC_CODE}"] = tuple(nyc[n].county_fips for n in ny.NYC_COUNTIES)
    ohio = counties_for_state(oh.STATE_FIPS, county_codes_path)
    for name, members in oh.COMBINED_UNITS.items():
        out[f"oh:{oh.slug(name)}"] = tuple(ohio[m].county_fips for m in members)
    for unit in mn.build_mn_crosswalk(county_codes_path).values():
        if len(unit.member_county_fips) > 1:
            out[unit.unit_id] = unit.member_county_fips
    out.update(va.combined_members())
    out.update(hi.combined_members(county_codes_path))
    return out
