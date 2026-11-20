"""Arizona DES Statistical Bulletin counties -> county FIPS.

Fifteen counties in four DES regions. The bulletin's text layer prints
names without internal spaces ("LaPaz", "SantaCruz"); both spellings are
accepted. The region labels are the bulletin's own grouping and carry no
geography of their own.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "04"
N_COUNTIES = 15
REGIONS: dict[str, tuple[str, ...]] = {
    "Maricopa": ("Maricopa",),
    "Northern": ("Apache", "Coconino", "Mohave", "Navajo"),
    "Central": ("Gila", "La Paz", "Pinal", "Yavapai", "Yuma"),
    "Southern": ("Cochise", "Graham", "Greenlee", "Pima", "Santa Cruz"),
}
PRINTED = {"LaPaz": "La Paz", "SantaCruz": "Santa Cruz"}


class CrosswalkError(ValueError):
    pass


@dataclass(frozen=True)
class AzCounty:
    unit_id: str
    name: str  # Census spelling
    county_fips: str
    region: str


def build_az_crosswalk(county_codes_path: Path | None = None) -> dict[str, AzCounty]:
    """Name as the bulletin prints it (spaceless) and as Census prints it -> county."""
    census = counties_for_state(STATE_FIPS, county_codes_path)
    if len(census) != N_COUNTIES:
        raise CrosswalkError(f"Census file lists {len(census)} Arizona counties, expected {N_COUNTIES}")
    out: dict[str, AzCounty] = {}
    for region, names in REGIONS.items():
        for name in names:
            if name not in census:
                raise CrosswalkError(f"{name}: not an Arizona county in the Census file")
            c = AzCounty(f"az:{census[name].county_fips}", name, census[name].county_fips, region)
            out[name] = c
            out[name.replace(" ", "")] = c
    if {c.name for c in out.values()} != set(census):
        raise CrosswalkError("REGIONS do not cover the Census county list exactly")
    return out
