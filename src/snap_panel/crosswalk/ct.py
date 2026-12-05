"""Connecticut towns -> planning regions, read from the Census Bureau's own file.

Connecticut's Department of Social Services publishes SNAP by town, with no
county field. The Census Bureau's county equivalents for Connecticut are nine
planning regions (09110 to 09190): its vintage 2025 population estimates and
its 2025 boundary file, both archived, hold the nine and none of the eight
old counties, which the 2020 county codes file still lists. So the panel's
Connecticut units are the nine regions, each the sum of its towns (decided
2026-12-03).

Which town is in which region is never typed in here. It comes from
`ct_cou_to_cousub_crosswalk.txt`, the file Census published for the change
(source `census_ct_cousub_crosswalk`, `snap-panel fetch census-ct`): one
row per county subdivision, giving its old county, its new county equivalent
and its name. The file has 174 rows: the 169 towns, each named "<Name> town"
and each in exactly one region, and five rows named "County subdivisions not
defined" with subdivision code 00000, which are no town and are skipped by
that name and code. A glossary follows a blank line.

`parse_crosswalk` refuses a changed header, a row whose three GEOIDs
disagree with its own codes, a subdivision that is neither a town nor an
undefined row, a town listed twice, a region code with two names, and any
count other than 169 towns in 9 regions. `check_regions` refuses a region
whose code or name differs from another Census file's, and `parse ct` runs
it against the archived boundary file and population estimates, so the unit
a row names, the polygon the map draws and the population it is divided by
are one place.
"""

from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

from snap_panel.fetch.archive import read_log
from snap_panel.fetch.census import CB_COUNTY_SOURCE_ID, CT_COUSUB_SOURCE_ID, POPEST_SOURCE_ID
from snap_panel.paths import RAW_DIR, REPO_ROOT

STATE_FIPS = "09"
N_TOWNS = 169
N_REGIONS = 9

# The header's cells as the file prints them; four carry a line break inside quotes.
EXPECTED_HEADER = [
    "STATEFP\n(INCITS38)", "OLD_COUNTYFP\n(INCITS31)", "OLD_COUNTY_NAMELSAD", "NEW_COUNTYFP\n(INCITS31)", "NEW_COUNTY_NAMELSAD",
    "COUSUBFP", "OLD_COUSUB_GEOID", "NEW_COUSUB_GEOID", "COUSUB_NAMELSAD", "COUSUBNS\n(INCITS446)", "COUSUB_LSAD",
    "COUSUB_FUNCSTAT", "COUSUB_CLASSFP",
]
UNDEFINED_CODE = "00000"
UNDEFINED_NAME = "County subdivisions not defined"
TOWN_SUFFIX = " town"
POPEST_TOTALS_FILE = "co-est2025-alldata.csv"
POPULATION_COLUMN = "POPESTIMATE2025"


class CrosswalkError(ValueError):
    pass


@dataclass(frozen=True)
class Region:
    county_fips: str  # five digits, "09110"
    name: str  # as Census prints it, "Capitol Planning Region"


def parse_crosswalk(data: bytes) -> dict[str, Region]:
    """Town name as Connecticut prints it ("East Hartford") -> its planning region."""
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig")), delimiter="|"))
    if not rows or rows[0] != EXPECTED_HEADER:
        raise CrosswalkError(f"header changed: {rows[0] if rows else None}")
    towns: dict[str, Region] = {}
    names: dict[str, str] = {}
    ended = False
    for n, r in enumerate(rows[1:], start=2):
        where = f"row {n}"
        if not r:
            ended = True
            continue
        if ended:
            # The glossary: one cell a line. A data row down here would be one the loop skipped.
            if len(r) == len(EXPECTED_HEADER):
                raise CrosswalkError(f"{where}: a data row after the blank line that ends the table: {r}")
            continue
        if len(r) != len(EXPECTED_HEADER):
            raise CrosswalkError(f"{where}: {len(r)} cells, expected {len(EXPECTED_HEADER)}: {r}")
        state, old, _, new, region_name, cousub, old_geoid, new_geoid, name = r[:9]
        if state != STATE_FIPS:
            raise CrosswalkError(f"{where}: state {state!r}, expected {STATE_FIPS}")
        if not (len(new) == 3 and new.isdigit() and len(cousub) == 5 and cousub.isdigit()):
            raise CrosswalkError(f"{where}: codes {new!r} {cousub!r} are not three and five digits")
        if old_geoid != state + old + cousub or new_geoid != state + new + cousub:
            raise CrosswalkError(f"{where}: GEOIDs {old_geoid} and {new_geoid} disagree with codes {state} {old} {new} {cousub}")
        fips = state + new
        if names.setdefault(fips, region_name) != region_name:
            raise CrosswalkError(f"{where}: region {fips} is {region_name!r}, elsewhere {names[fips]!r}")
        if cousub == UNDEFINED_CODE or name == UNDEFINED_NAME:
            if (cousub, name) != (UNDEFINED_CODE, UNDEFINED_NAME):
                raise CrosswalkError(f"{where}: subdivision {cousub} {name!r} is half an undefined row")
            continue
        if not name.endswith(TOWN_SUFFIX):
            raise CrosswalkError(f"{where}: subdivision {cousub} {name!r} is not a town")
        town = name[: -len(TOWN_SUFFIX)]
        if town in towns:
            raise CrosswalkError(f"{where}: {name!r} is listed twice ({towns[town].county_fips} and {fips})")
        towns[town] = Region(fips, region_name)
    regions = {t.county_fips for t in towns.values()}
    if len(towns) != N_TOWNS or len(regions) != N_REGIONS:
        raise CrosswalkError(f"{len(towns)} towns in {len(regions)} regions, expected {N_TOWNS} in {N_REGIONS}")
    return towns


def regions_of(towns: dict[str, Region]) -> dict[str, str]:
    """Region county_fips -> name, for the regions the towns are in."""
    return {r.county_fips: r.name for r in towns.values()}


def _latest(source_id: str, suffix: str, raw_dir: Path, command: str) -> Path:
    recs = [r for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == source_id and r.path and r.path.endswith(suffix)]
    if not recs:
        raise FileNotFoundError(f"no archived {source_id} file; run `snap-panel fetch {command}`")
    repo_root = raw_dir.parents[1] if raw_dir.name == "raw" and raw_dir.parent.name == "data" else REPO_ROOT
    return repo_root / recs[-1].path


def latest_crosswalk_path(raw_dir: Path = RAW_DIR) -> Path:
    return _latest(CT_COUSUB_SOURCE_ID, ".txt", raw_dir, "census-ct")


def load_ct_crosswalk(path: Path | None = None) -> dict[str, Region]:
    return parse_crosswalk((path or latest_crosswalk_path()).read_bytes())


def region_names(path: Path | None = None) -> dict[str, str]:
    """Region county_fips -> name from the archived crosswalk file: the names the page prints for
    Connecticut's units, which the 2020 county codes file does not have."""
    return regions_of(load_ct_crosswalk(path))


def boundary_regions(zip_bytes: bytes) -> dict[str, str]:
    """GEOID -> NAMELSAD of every Connecticut county equivalent in the zipped boundary shapefile."""
    import shapefile

    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        dbf = next(n for n in z.namelist() if n.endswith(".dbf"))
        reader = shapefile.Reader(dbf=io.BytesIO(z.read(dbf)), encoding="utf-8")
        return {rec["GEOID"]: rec["NAMELSAD"] for rec in reader.iterRecords() if rec["STATEFP"] == STATE_FIPS}


def popest_regions(csv_bytes: bytes) -> dict[str, str]:
    """County FIPS -> CTYNAME of every Connecticut county row (SUMLEV 050) of the population
    totals file that has a 2025 estimate; a row without one is refused."""
    out = {}
    for row in csv.DictReader(io.StringIO(csv_bytes.decode("latin-1"))):
        if row["STATE"] == STATE_FIPS and row["SUMLEV"] == "050":
            if not row[POPULATION_COLUMN].strip().isdigit():
                raise CrosswalkError(f"population file: {row['CTYNAME']} has no {POPULATION_COLUMN}: {row[POPULATION_COLUMN]!r}")
            out[row["STATE"] + row["COUNTY"]] = row["CTYNAME"]
    return out


def check_regions(regions: dict[str, str], other: dict[str, str], what: str) -> None:
    """Refuse unless `other`, another Census file's Connecticut county equivalents, has the
    same codes under the same names as the crosswalk's regions."""
    if regions != other:
        only_here = sorted(set(regions.items()) - set(other.items()))
        only_there = sorted(set(other.items()) - set(regions.items()))
        raise CrosswalkError(f"the town crosswalk's regions and {what} disagree: crosswalk only {only_here}; {what} only {only_there}")


def check_against_archived_census(towns: dict[str, Region], raw_dir: Path = RAW_DIR) -> None:
    """The crosswalk's nine regions must be the nine the archived boundary file draws and the
    nine the archived 2025 population estimates count, code for code and name for name."""
    regions = regions_of(towns)
    boundary = _latest(CB_COUNTY_SOURCE_ID, ".zip", raw_dir, "census-cb")
    check_regions(regions, boundary_regions(boundary.read_bytes()), f"the boundary file {boundary.name}")
    popest = _latest(POPEST_SOURCE_ID, POPEST_TOTALS_FILE, raw_dir, "popest")
    check_regions(regions, popest_regions(popest.read_bytes()), f"the population file {popest.name}")
