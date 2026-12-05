"""Wisconsin DHS FoodShare units -> county FIPS.

DHS reports 80 units: 71 counties by name, then nine tribal units. Menominee
is a tribal unit that is also a county: the Menominee Tribe administers
FoodShare for Menominee County, which DHS does not list as a county, so the
unit maps to 55078 and is the 72nd county. The other eight tribal units are
not counties. Each is the caseload of a tribe's own agency, and DHS does not
publish where its members live: its yearly unduplicated file heads the units
"AGENCY" and says tribal members are counted "in the county that administers
services regardless of their county of residence" (docs/sources/wi.md,
section 3). So their `county_fips` is None and they are listed here without
allocation; an analyst who wants them in a county must choose how.

A tribal unit's recipients may also be counted in a county unit: DHS says
movers are counted in each county or tribe they received benefits in, so the
unit sum exceeds the unduplicated State Total.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "55"
MENOMINEE = "Menominee"
# DHS prints "St.Croix" with no space; Census prints "St. Croix".
COUNTY_ALIASES = {"St.Croix": "St. Croix"}
TRIBES = (
    MENOMINEE, "Red Cliff", "Stockbridge-Munsee", "Potawatomi", "Lac du Flambeau",
    "Bad River", "Sokaogon Tribe", "Oneida Nation", "Lac Courte Oreilles",
)
# Counties a tribal unit's area is known to span, where a source names them.
# DHS names none; Oneida's two are the counties its reservation land spans in
# Census 2020 (docs/sources/wi.md, section 3).
# Empty means not established, not none.
TRIBE_MEMBER_COUNTY_NAMES = {"Oneida Nation": ("Brown", "Outagamie")}


class CrosswalkError(ValueError):
    pass


@dataclass(frozen=True)
class Unit:
    unit_id: str  # "wi:<fips>" for a county, "wi:tribe-<slug>" for a tribal unit
    name: str  # as DHS prints it
    county_fips: str | None
    kind: str  # "county" or "tribe"
    member_county_fips: tuple[str, ...]  # one entry for a county; the known members, possibly none, for a tribe


def _slug(name: str) -> str:
    return name.lower().replace(" ", "-")


def build_wi_crosswalk(county_codes_path: Path | None = None) -> dict[str, Unit]:
    """DHS unit name -> Unit for the 71 listed counties and nine tribal units.

    The county set is the Census 2020 list, so a workbook whose unit names differ
    from it is refused by the parser, which compares names with these keys."""
    census = counties_for_state(STATE_FIPS, county_codes_path)
    out: dict[str, Unit] = {}
    for name in sorted(set(census) - {MENOMINEE}):
        dhs_name = next((k for k, v in COUNTY_ALIASES.items() if v == name), name)
        fips = census[name].county_fips
        out[dhs_name] = Unit(f"wi:{fips}", dhs_name, fips, "county", (fips,))
    if MENOMINEE not in census:
        raise CrosswalkError("Census has no Menominee County")
    for name in TRIBES:
        if name == MENOMINEE:
            fips = census[MENOMINEE].county_fips
            out[name] = Unit(f"wi:{fips}", name, fips, "tribe", (fips,))
            continue
        members = tuple(census[c].county_fips for c in TRIBE_MEMBER_COUNTY_NAMES.get(name, ()))
        out[name] = Unit(f"wi:tribe-{_slug(name)}", name, None, "tribe", members)
    return out
