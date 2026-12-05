"""Hawaii SNAP branches -> county FIPS.

BESSD reports four branches. Three are one county each, by island: the Oahu
Branch is Honolulu County, the Hawaii Branch Hawaii County, the Kauai Branch
Kauai County. The files say which islands a branch covers and name no county
for these three; the mapping is by island and is the panel's. The workbooks
and some of the PDFs title the Maui Branch's totals "MAUI COUNTY TOTALS", and
no file names Kalawao.

The Maui Branch "consists of Maui, Molokai and Lanai" (the files' acronym
key). Those islands make up Maui County and Kalawao County, which lies on
Molokai and has no row of its own. The branch's persons and households sum
with the other three to FNA's state figures exactly, so whoever is counted in
Kalawao is inside a branch, and by island that branch is Maui's. So the Maui
Branch is one unit spanning Maui and Kalawao counties, with county_fips None
and its two members listed here, as New York City's districts are (decided
2026-12-04). The branch's island rows (Maui, Molokai, Lanai) are checked to
sum to it and are not units.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "15"

# branch code -> (name, member county names)
BRANCHES = {
    "OB": ("Oahu Branch", ("Honolulu",)),
    "HB": ("Hawaii Branch", ("Hawaii",)),
    "KB": ("Kauai Branch", ("Kauai",)),
    "MB": ("Maui Branch", ("Maui", "Kalawao")),
}
MAUI_BRANCH_UNIT = "hi:maui_branch"


@dataclass(frozen=True)
class Branch:
    code: str
    name: str
    unit_id: str
    county_fips: str | None  # None for the Maui Branch, which spans two counties
    member_county_fips: tuple[str, ...]


class CrosswalkError(ValueError):
    pass


def build_hi_crosswalk(county_codes_path: Path | None = None) -> dict[str, Branch]:
    """Branch code -> Branch. Every Hawaii county must be some branch's member, once."""
    counties = counties_for_state(STATE_FIPS, county_codes_path)
    out: dict[str, Branch] = {}
    for code, (name, members) in BRANCHES.items():
        missing = [m for m in members if m not in counties]
        if missing:
            raise CrosswalkError(f"{name}: {missing} not a Hawaii county name")
        fips = tuple(counties[m].county_fips for m in members)
        if len(fips) == 1:
            out[code] = Branch(code, name, f"hi:{fips[0]}", fips[0], fips)
        else:
            out[code] = Branch(code, name, MAUI_BRANCH_UNIT, None, fips)
    covered = [f for b in out.values() for f in b.member_county_fips]
    if sorted(covered) != sorted(c.county_fips for c in counties.values()):
        raise CrosswalkError(f"Hawaii counties and branch members differ: {sorted(covered)}")
    return out


def combined_members(county_codes_path: Path | None = None) -> dict[str, tuple[str, ...]]:
    """unit id -> member county FIPS, for the one branch that spans counties."""
    return {b.unit_id: b.member_county_fips for b in build_hi_crosswalk(county_codes_path).values() if b.county_fips is None}
