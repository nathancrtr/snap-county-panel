"""Parse Census Population Estimates Program county files into long rows.

Three archived files feed one table of July 1 resident population by county
and year (layouts are the PDFs archived beside each file):

    co-est2025-alldata.csv        vintage 2025 totals, one wide row per county:
                                  POPESTIMATE2020 .. POPESTIMATE2025
    cc-est2025-agesex-all.csv     vintage 2025 age groups, one row per county
                                  and YEAR code (2 = 7/1/2020 .. 7 = 7/1/2025)
    cc-est2020int-agesex-all.csv  2010-2020 intercensal age groups, YEAR code
                                  2 = 7/1/2010 .. 11 = 7/1/2019; its codes are
                                  not zero-padded ("50", "9", "1")

Measures are `population` and `population_18_64` (the OBBBA ABAWD age range),
the latter as AGE18PLUS_TOT - AGE65PLUS_TOT. Population comes from the totals
file where one exists for that vintage; the age file's own total must equal it
or the parse fails. Intercensal population comes from the age file.

Only county rows (SUMLEV 050) are kept; state rows (040) are dropped because
they are the sum of their counties.

Connecticut changed geography. The intercensal series uses the eight legacy
counties (09001-09015); vintage 2025 uses the nine planning regions
(09110-09190) for every year from 2020, not just from 2022. Both code sets are
kept as published and flagged `ct_legacy_county` or `ct_planning_region`, so
Connecticut's county series breaks between 2019 and 2020 in this table.

Every year of every file must hold the counties of the 50 states and D.C. on the
Census 2020 county codes file (`fetch census`), no fewer and no others, with
Connecticut's planning regions in place of its counties in vintage 2025; a file
cut short is refused by the name of a county it lacks.
"""

from __future__ import annotations

import csv
import io
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Mapping

import polars as pl

from snap_panel.crosswalk.counties import load_counties
from snap_panel.crosswalk.states import TERRITORY_FIPS
from snap_panel.parse.common import ParseError

SOURCE_ID = "census_popest_county"
MIN_YEAR = 2019
MEASURES = ("population", "population_18_64")


@dataclass(frozen=True)
class AgeSexLayout:
    estimate_vintage: int
    years: Mapping[int, int]  # YEAR code -> July 1 estimate year
    skip: frozenset[int]  # April 1 census and base rows
    flags: tuple[str, ...]


# File name -> estimate vintage. A new vintage needs its layout PDF read and an entry here.
TOTALS_FILES = {"co-est2025-alldata.csv": 2025}
AGESEX_FILES = {
    "cc-est2025-agesex-all.csv": AgeSexLayout(2025, {c: 2018 + c for c in range(2, 8)}, frozenset({1}), ()),
    "cc-est2020int-agesex-all.csv": AgeSexLayout(2020, {c: 2008 + c for c in range(2, 12)}, frozenset({1, 12}), ("intercensal",)),
}

TOTALS_PREFIX = ("SUMLEV", "REGION", "DIVISION", "STATE", "COUNTY", "STNAME", "CTYNAME", "ESTIMATESBASE2020")
AGESEX_PREFIX = ("SUMLEV", "STATE", "COUNTY", "STNAME", "CTYNAME", "YEAR", "POPESTIMATE")
AGE_COLUMNS = ("AGE18PLUS_TOT", "AGE65PLUS_TOT", "AGE1824_TOT", "AGE2544_TOT", "AGE4564_TOT")

CT_LEGACY_COUNTIES = frozenset(f"09{c:03d}" for c in range(1, 16, 2))
CT_PLANNING_REGIONS = frozenset(f"09{c}" for c in range(110, 200, 10))
INTERCENSAL_VINTAGE = 2020  # the series that counts Connecticut by its legacy counties
ISLAND_AREAS = frozenset(TERRITORY_FIPS.values()) | {"74"}  # on the codes file (74 is the Minor Outlying Islands), in none of the estimates files

SCHEMA = {
    "county_fips": pl.Utf8,
    "state_fips": pl.Utf8,
    "year": pl.Int32,
    "measure": pl.Utf8,
    "value": pl.Int64,
    "estimate_vintage": pl.Int32,
    "flags": pl.List(pl.Utf8),
    "source_id": pl.Utf8,
    "vintage": pl.Utf8,
    "raw_sha256": pl.Utf8,
}


@dataclass(frozen=True)
class PopRow:
    county_fips: str  # five digits
    state_fips: str
    year: int  # July 1 of this year
    measure: str
    value: int
    estimate_vintage: int  # Census vintage, e.g. 2025; 2020 for the intercensal series
    flags: tuple[str, ...]
    source_id: str
    vintage: str  # fetch date YYYY-MM-DD
    raw_sha256: str


def _reader(data: bytes, name: str) -> csv.DictReader:
    # Census writes these files in Latin-1 ("Do\xf1a Ana County").
    reader = csv.DictReader(io.StringIO(data.decode("latin-1")))
    if reader.fieldnames is None:
        raise ParseError(f"{name}: empty file")
    return reader


def _int(cell: str, where: str) -> int:
    cell = cell.strip()
    if not cell.isdigit():
        raise ParseError(f"{where}: non-integer value {cell!r}")
    return int(cell)


def _fips(state: str, county: str, where: str) -> tuple[str, str]:
    state, county = state.strip(), county.strip()
    if not (state.isdigit() and county.isdigit() and len(state) <= 2 and len(county) <= 3):
        raise ParseError(f"{where}: bad FIPS {state!r} {county!r}")
    st = state.zfill(2)
    return st, st + county.zfill(3)


def _geo_flags(county_fips: str, where: str) -> tuple[str, ...]:
    if not county_fips.startswith("09"):
        return ()
    if county_fips in CT_LEGACY_COUNTIES:
        return ("ct_legacy_county",)
    if county_fips in CT_PLANNING_REGIONS:
        return ("ct_planning_region",)
    raise ParseError(f"{where}: unknown Connecticut code {county_fips}")


def parse_totals(data: bytes, *, estimate_vintage: int, vintage: str, raw_sha256: str, name: str = "totals", min_year: int = MIN_YEAR) -> list[PopRow]:
    reader = _reader(data, name)
    years = range(2020, estimate_vintage + 1)
    expected = TOTALS_PREFIX + tuple(f"POPESTIMATE{y}" for y in years)
    if tuple(reader.fieldnames[: len(expected)]) != expected or f"POPESTIMATE{estimate_vintage + 1}" in reader.fieldnames:
        raise ParseError(f"{name}: header changed: {reader.fieldnames[: len(expected) + 1]}")
    rows: list[PopRow] = []
    for i, r in enumerate(reader, start=2):
        where = f"{name} line {i}"
        sumlev = r["SUMLEV"].strip()
        if sumlev == "040":
            continue
        if sumlev != "050":
            raise ParseError(f"{where}: unknown SUMLEV {sumlev!r}")
        state_fips, county_fips = _fips(r["STATE"], r["COUNTY"], where)
        flags = _geo_flags(county_fips, where)
        for y in years:
            if y < min_year:
                continue
            rows.append(PopRow(county_fips, state_fips, y, "population", _int(r[f"POPESTIMATE{y}"], f"{where} POPESTIMATE{y}"), estimate_vintage, flags, SOURCE_ID, vintage, raw_sha256))
    if not rows:
        raise ParseError(f"{name}: no county rows")
    return rows


def parse_agesex(data: bytes, *, layout: AgeSexLayout, vintage: str, raw_sha256: str, name: str = "agesex", min_year: int = MIN_YEAR) -> list[PopRow]:
    """Rows for both measures; `population` here is the age file's POPESTIMATE."""
    reader = _reader(data, name)
    missing = [c for c in AGE_COLUMNS if c not in reader.fieldnames]
    if tuple(reader.fieldnames[: len(AGESEX_PREFIX)]) != AGESEX_PREFIX or missing:
        raise ParseError(f"{name}: header changed: {reader.fieldnames[: len(AGESEX_PREFIX)]}, missing {missing}")
    rows: list[PopRow] = []
    for i, r in enumerate(reader, start=2):
        where = f"{name} line {i}"
        sumlev = r["SUMLEV"].strip()
        if sumlev not in ("050", "50"):
            raise ParseError(f"{where}: unknown SUMLEV {sumlev!r}")
        code = _int(r["YEAR"], f"{where} YEAR")
        if code in layout.skip:
            continue
        if code not in layout.years:
            raise ParseError(f"{where}: unknown YEAR code {code}; check the file layout PDF")
        year = layout.years[code]
        if year < min_year:
            continue
        state_fips, county_fips = _fips(r["STATE"], r["COUNTY"], where)
        flags = layout.flags + _geo_flags(county_fips, where)
        a = {c: _int(r[c], f"{where} {c}") for c in AGE_COLUMNS + ("POPESTIMATE",)}
        working_age = a["AGE18PLUS_TOT"] - a["AGE65PLUS_TOT"]
        if working_age != a["AGE1824_TOT"] + a["AGE2544_TOT"] + a["AGE4564_TOT"]:
            raise ParseError(f"{where}: 18+ minus 65+ ({working_age}) differs from 18-24 + 25-44 + 45-64")
        for measure, value in (("population", a["POPESTIMATE"]), ("population_18_64", working_age)):
            rows.append(PopRow(county_fips, state_fips, year, measure, value, layout.estimate_vintage, flags, SOURCE_ID, vintage, raw_sha256))
    if not rows:
        raise ParseError(f"{name}: no rows from {min_year}")
    return rows


def combine(totals: Iterable[PopRow], agesex: Iterable[PopRow]) -> list[PopRow]:
    """Totals-file population wins; an age-file population of the same county,
    year and vintage must equal it and is dropped. Every vintage is kept."""
    out = list(totals)
    by_key = {(r.county_fips, r.year, r.estimate_vintage): r.value for r in out}
    for r in agesex:
        if r.measure == "population" and (k := (r.county_fips, r.year, r.estimate_vintage)) in by_key:
            if by_key[k] != r.value:
                raise ParseError(f"{k}: age file population {r.value} differs from totals file {by_key[k]}")
            continue
        out.append(r)
    seen: set[tuple] = set()
    for r in out:
        k = (r.county_fips, r.year, r.measure, r.estimate_vintage)
        if k in seen:
            raise ParseError(f"duplicate row {k}")
        seen.add(k)
    return out


def check_counties(rows: Iterable[PopRow], names: Mapping[str, str], name: str) -> None:
    """Refuse a file whose counties, in any year, are not the ones `names` (FIPS -> name, from the Census codes file) lists."""
    held: dict[tuple[int, int], set[str]] = {}
    for r in rows:
        held.setdefault((r.estimate_vintage, r.year), set()).add(r.county_fips)
    for (estimate_vintage, year), codes in sorted(held.items()):
        expected = set(names)
        if estimate_vintage != INTERCENSAL_VINTAGE and expected & CT_LEGACY_COUNTIES:
            expected = expected - CT_LEGACY_COUNTIES | CT_PLANNING_REGIONS
        missing, extra = sorted(expected - codes), sorted(codes - expected)
        if missing:
            said = ", ".join(f"{c} {names[c]}" if c in names else c for c in missing[:5]) + (" ..." if len(missing) > 5 else "")
            raise ParseError(f"{name} {year}: no row for {len(missing)} of {len(expected)} counties: {said}")
        if extra:
            raise ParseError(f"{name} {year}: counties not on the Census codes file: {extra[:5]}")


def parse_files(files: Mapping[str, tuple[bytes, str, str]], min_year: int = MIN_YEAR, *, county_codes_path: Path | None = None) -> list[PopRow]:
    """files: archived file name -> (bytes, fetch date, sha256). Every name in
    TOTALS_FILES and AGESEX_FILES is required."""
    names = {c.county_fips: c.name for c in load_counties(county_codes_path) if c.state_fips not in ISLAND_AREAS}
    missing = sorted((TOTALS_FILES.keys() | AGESEX_FILES.keys()) - files.keys())
    if missing:
        raise ParseError(f"missing archived files: {missing}")
    totals: list[PopRow] = []
    for name, ev in TOTALS_FILES.items():
        data, fetch_date, sha = files[name]
        rows = parse_totals(data, estimate_vintage=ev, vintage=fetch_date, raw_sha256=sha, name=name, min_year=min_year)
        check_counties(rows, names, name)
        totals += rows
    agesex: list[PopRow] = []
    for name, layout in AGESEX_FILES.items():
        data, fetch_date, sha = files[name]
        rows = parse_agesex(data, layout=layout, vintage=fetch_date, raw_sha256=sha, name=name, min_year=min_year)
        check_counties(rows, names, name)
        agesex += rows
    return combine(totals, agesex)


def to_dataframe(rows: Iterable[PopRow]) -> pl.DataFrame:
    records = [asdict(r) for r in rows]
    for r in records:
        r["flags"] = list(r["flags"])
    return pl.DataFrame(records, schema=SCHEMA)
