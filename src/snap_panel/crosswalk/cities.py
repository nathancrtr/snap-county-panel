"""Which counties a city is in, from the Census population estimates for places.

The home page's finder answers a search for a city with its county's count, so it needs
each city's counties. The Census file (`census_popest_city`) gives every incorporated place's
people in each county it lies in (summary level 157), and so says both which counties and how
much of the city each holds. Towns and townships (level 061) are read only in the states whose
towns govern as cities do elsewhere (STRONG_TOWNS); an Illinois or Ohio township is not a place
a reader looks up, and its name is often a city's.

The file holds one census designated place, Urban Honolulu, and no other large unincorporated
community (Paradise, Nevada; Bethesda, Maryland), so a search for one of those finds nothing.
docs/site/finder.yaml can name one by hand, as it does New York City's boroughs.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from pathlib import Path

from snap_panel.fetch.archive import read_log
from snap_panel.fetch.census import CITY_SOURCE_ID
from snap_panel.paths import RAW_DIR, REPO_ROOT

PLACE, PLACE_PART, TOWN, COUNTY = "162", "157", "061", "050"
POPULATION = "POPESTIMATE2025"
COLUMNS = ("SUMLEV", "STATE", "COUNTY", "PLACE", "COUSUB", "FUNCSTAT", "NAME", "STNAME", POPULATION)

# The twelve states whose towns or townships are general-purpose governments with a city's powers
# (Census Bureau, "strong" minor civil divisions): CT ME MA MI MN NH NJ NY PA RI VT WI.
STRONG_TOWNS = frozenset({"09", "23", "25", "26", "27", "33", "34", "36", "42", "44", "50", "55"})

# The kind of place the Census prints after the name, and never part of it.
_BALANCE = re.compile(r" \(balance\)$")
_SUFFIX = re.compile(
    r" (?:city and borough|consolidated government|metropolitan government|metro government|unified government|urban county|"
    r"charter township|city|town|village|borough|township|municipality|plantation)$")


class CityFileError(ValueError):
    pass


@dataclass(frozen=True)
class City:
    name: str  # without the Census's word for its kind: "Detroit", "Carson City"
    state_fips: str
    population: int
    parts: tuple[tuple[str, int], ...]  # (county_fips, people of the city in it), the largest first
    whole_county: str | None  # the one county whose people are all the city's (Philadelphia), else None


def bare_name(printed: str) -> str:
    """"Detroit city" -> "Detroit". One suffix is taken off, so "Kansas City city" keeps its
    City, and only one in lower case, so "Carson City" does too."""
    return _SUFFIX.sub("", _BALANCE.sub("", printed))


def parse_cities(data: bytes, min_population: int) -> list[City]:
    """The cities and towns of at least min_population people, in the file's order."""
    reader = csv.DictReader(io.StringIO(data.decode("latin-1")))
    missing = [c for c in COLUMNS if c not in (reader.fieldnames or ())]
    if missing:
        raise CityFileError(f"no column {missing} in the Census file of cities: {reader.fieldnames}")
    rows = list(reader)
    county_pop = {r["STATE"] + r["COUNTY"]: int(r[POPULATION]) for r in rows if r["SUMLEV"] == COUNTY}
    parts: dict[tuple[str, str], list[tuple[str, int]]] = {}
    for r in rows:
        if r["SUMLEV"] == PLACE_PART:
            parts.setdefault((r["STATE"], r["PLACE"]), []).append((r["STATE"] + r["COUNTY"], int(r[POPULATION])))

    def city(r: dict, held: list[tuple[str, int]]) -> City:
        people = int(r[POPULATION])
        if sum(n for _, n in held) != people:
            raise CityFileError(f"{r['NAME']}, {r['STNAME']}: its counties hold {sum(n for _, n in held)} people, not {people}")
        held = sorted(((c, n) for c, n in held if n), key=lambda x: (-x[1], x[0]))
        whole = held[0][0] if len(held) == 1 and county_pop.get(held[0][0]) == people else None
        return City(bare_name(r["NAME"]), r["STATE"], people, tuple(held), whole)

    out = [city(r, parts.get((r["STATE"], r["PLACE"]), [])) for r in rows if r["SUMLEV"] == PLACE and int(r[POPULATION]) >= min_population]
    # A town that is the city again (Portland, Maine), or shares its name and county with one
    # (the town of Hempstead, New York, and the village in it), has the same answer.
    known = {(c.name, county) for c in out for county, _ in c.parts}
    for r in rows:
        if r["SUMLEV"] == TOWN and r["STATE"] in STRONG_TOWNS and int(r[POPULATION]) >= min_population:
            county = r["STATE"] + r["COUNTY"]
            if (bare_name(r["NAME"]), county) not in known:
                known.add((bare_name(r["NAME"]), county))
                out.append(city(r, [(county, int(r[POPULATION]))]))
    return out


def load_cities(min_population: int, raw_dir: Path = RAW_DIR) -> list[City]:
    recs = [r for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == CITY_SOURCE_ID and r.path and r.path.endswith(".csv")]
    if not recs:
        raise FileNotFoundError("no archived Census file of cities; run `snap-panel fetch census-cities`")
    return parse_cities((REPO_ROOT / recs[-1].path).read_bytes(), min_population)
