"""Virginia VDSS localities -> county FIPS.

The participation workbooks print each locality's name and its three-digit
Census FIPS code: 95 counties and 37 of the 38 independent cities, as
"Amelia County" or "Roanoke City" where Census writes "Amelia County" and
"Roanoke city". Salem city (51775) has no row of its own. Roanoke County's
department of social services serves Salem: its office is in Salem, and
Virginia Navigator's listing gives its service area as "Roanoke County" and
"Salem City" (checked 2026-10-29). In VDSS's 2005-2020 cumulative workbook a
"Salem" row appears in 78 months with 1 to 5 persons, never Salem's caseload.
So Roanoke County (unit `va:161`) is a combined unit of 51161 and 51775 with
`county_fips` null, as Ohio's combined units are (docs/sources/va.md, §3).

One locality is printed under another name: Richmond County (159) is
"WARSAW AREA -Richmond County" in every workbook archived on 2026-10-29
(January 2023 to July 2026; Warsaw is its county seat). ALIASES maps it to
the Census name, so the unit carries that, and any other variant is still
refused.

The workbook's "Multi FIPS" rows (Alleghany/Covington and eight more) are sums
of member rows that are printed too, not units, and are not mapped here.
The unit id is `va:<three-digit FIPS>`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import load_counties

STATE_FIPS = "51"
N_LOCALITIES = 132
COMBINED_UNITS: dict[str, tuple[str, ...]] = {"161": ("51161", "51775")}  # Roanoke County with Salem city
ALIASES: dict[str, tuple[str, ...]] = {"159": ("WARSAW AREA -Richmond County",)}  # FIPS -> other printed names


class CrosswalkError(ValueError):
    pass


@dataclass(frozen=True)
class VaLocality:
    code: str  # three-digit FIPS as printed
    name: str  # as VDSS prints it
    county_fips: str | None  # five digits; None for a combined unit
    member_county_fips: tuple[str, ...]

    @property
    def unit_id(self) -> str:
        return f"va:{self.code}"


def build_va_crosswalk(printed: dict[str, str], county_codes_path: Path | None = None) -> dict[str, VaLocality]:
    """Three-digit FIPS -> locality, from FIPS -> name as printed.

    Refuses a FIPS that is not a Virginia county-equivalent, a name that is
    not the Census name for that code (ignoring case), and any Census
    locality left uncovered by a row or a combined unit."""
    census = {c.county_fips: c.name for c in load_counties(county_codes_path) if c.state_fips == STATE_FIPS}
    out: dict[str, VaLocality] = {}
    for code, name in sorted(printed.items()):
        fips = STATE_FIPS + code
        if fips not in census:
            raise CrosswalkError(f"FIPS {code!r} ({name!r}) is not a Virginia county or city")
        name = " ".join(name.split())
        if name in ALIASES.get(code, ()):
            name = census[fips]
        if census[fips].lower() != name.lower():
            raise CrosswalkError(f"FIPS {code} is {census[fips]!r} in the Census file, printed {name!r}")
        members = COMBINED_UNITS.get(code, (fips,))
        out[code] = VaLocality(code, name, None if len(members) > 1 else fips, members)
    covered = {m for loc in out.values() for m in loc.member_county_fips}
    missing = sorted(set(census) - covered)
    if missing:
        raise CrosswalkError(f"Virginia localities with no row: {[(f, census[f]) for f in missing]}")
    return out


def combined_members() -> dict[str, tuple[str, ...]]:
    """source_unit_id -> member county FIPS for Virginia's combined units."""
    return {f"va:{code}": members for code, members in COMBINED_UNITS.items()}
