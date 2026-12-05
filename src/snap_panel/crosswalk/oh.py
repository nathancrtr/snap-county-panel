"""Ohio PAMS reporting units -> county FIPS.

The Caseload Summary Report lists 85 geographic units for Ohio's 88 counties:
83 single counties plus two combined units. "South Central" is South Central
Ohio Job and Family Services, the joint agency for Hocking, Ross and Vinton
(the ODJFS local agencies directory names it on each of those counties'
pages). "Def/Paulding" is Defiance and Paulding, which were one agency from
2013, the Defiance/Paulding Consolidated Department of Job and Family
Services, with an office in each county, until the two separated on July 1,
2026; the SNAP table misprints it "Def/Paudling" in some months. A combined
unit gets county_fips None and its members listed in COMBINED_UNITS so a
consumer can allocate or aggregate explicitly.

From the September 2026 report the SNAP table prints Defiance and Paulding as
two rows and no "Def/Paulding" row, with no note saying why; the separation
took effect July 1, 2026 (docs/sources/oh.md, section 3). The panel keeps the
combined unit (decided 2026-12-03): the parser adds the two rows back into
"Def/Paulding" from the month `SPLIT_FROM` names, so the unit keeps its
series from January 2025 and its change from July 2025. The two counties'
own figures stay in the archived reports and are not units.

Two rows are not geographic: "No Caseworker Assigned" (cases with no county
caseworker, counted in the statewide total) and "Statewide".
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "39"
STATE_ROW_NAME = "Statewide"
UNASSIGNED_ROW_NAME = "No Caseworker Assigned"

# printed name -> member county names
COMBINED_UNITS = {
    "Def/Paulding": ("Defiance", "Paulding"),
    "South Central": ("Hocking", "Ross", "Vinton"),
}
# combined unit -> the first report month that prints its members as rows of their own
SPLIT_FROM = {"Def/Paulding": "2026-09"}
# misprints seen in the reports -> the name used for the unit id
NAME_ALIASES = {"Def/Paudling": "Def/Paulding"}


@dataclass(frozen=True)
class Unit:
    unit_id: str  # "oh:<slug>", stable across months and misprints
    county_fips: str | None
    member_county_fips: tuple[str, ...]  # empty for the unassigned row


class CrosswalkError(ValueError):
    pass


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def build_oh_crosswalk(unit_names: list[str], county_codes_path: Path | None = None) -> dict[str, Unit]:
    """Map every printed unit name (except Statewide) to a Unit. Refuses unknown names
    and requires every Ohio county to be covered exactly once."""
    counties = counties_for_state(STATE_FIPS, county_codes_path)
    out: dict[str, Unit] = {}
    for printed in unit_names:
        name = NAME_ALIASES.get(printed, printed)
        if name == UNASSIGNED_ROW_NAME:
            out[printed] = Unit(f"oh:{slug(name)}", None, ())
        elif name in COMBINED_UNITS:
            out[printed] = Unit(f"oh:{slug(name)}", None, tuple(counties[m].county_fips for m in COMBINED_UNITS[name]))
        elif name in counties:
            fips = counties[name].county_fips
            out[printed] = Unit(f"oh:{slug(name)}", fips, (fips,))
        else:
            raise CrosswalkError(f"unit {printed!r} is not an Ohio county or known combined unit")
    covered: dict[str, int] = {}
    for u in {u.unit_id: u for u in out.values()}.values():
        for f in u.member_county_fips:
            covered[f] = covered.get(f, 0) + 1
    missing = {c.county_fips for c in counties.values()} - set(covered)
    if missing:
        raise CrosswalkError(f"OH counties with no unit: {sorted(missing)}")
    twice = sorted(f for f, n in covered.items() if n > 1)
    if twice:
        raise CrosswalkError(f"OH counties in more than one unit: {twice}")
    return out
