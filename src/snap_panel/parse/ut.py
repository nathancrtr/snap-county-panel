"""Parse Utah's archived DWS "Public Assistance Recipients" workbook (docs/sources/ut.md).

The file is a Tableau packaged workbook, a zip. Its member
`Data/Public Assistance/Public Assistance (TableauLegislative).hyper` is a
Hyper database with one table, "Extract"."Extract": one row per county, month
and program, for four programs, every month since July 2012. Hyper is
Tableau's own format with no text layer, so the member is copied to a
temporary directory and read with `tableauhyperapi`, which starts the `hyperd`
binary it ships, with telemetry off and no log file. The archived workbook is
never opened in place.

Rows whose BENEFIT_TYPE is `SNAP (Food Stamps)` are kept, from January 2023
(the panel's window): 29 counties and `State of Utah` in every month. The
label is compared without regard to case, as the extract itself compares it:
its text columns carry the collation `en_US_CI`, and a few rows are typed
with the first letter in lower case (`sNAP (Food Stamps)` on the state row
of April 2018, `child Care` on seven rows of 2017 and 2018), which an SQL
`=` or `GROUP BY` on the column treats as the same program.

    NUM_CASES        -> households
    NUM_INDIVIDUALS  -> persons
    NUM_CHILDREN     -> persons_children
    (not printed)    -> persons_adults = NUM_INDIVIDUALS - NUM_CHILDREN,
                        flagged `derived`

DWS prints children and no adults. persons_adults is everyone the extract
does not count as a child. Neither the extract nor the DWS about sheet says
at what age a SNAP recipient stops being a child, so the adults carry the
same undefined line. `Annual Estimate` (county population),
`Percent_Individuals`, `ESA` (the DWS service area, which is not a stable key)
and `Note` are not read.

Counties map to FIPS by name: the 29 printed names are the Census names for
Utah without " County". `State of Utah` is unit `ut:state` with county_fips
None and the flag `state_total`; each of its measures gets
`component_mismatch` where the 29 counties do not sum to it (persons in April
2025, 181,446 against 181,466, and with it the derived adults).

A printed zero would be read as zero: the extract has no suppression and no
SNAP cell in it is zero or null.

Refused, with ParseError: a file that is not a zip or lacks the member; a
database with any table but "Extract"."Extract"; a changed column list or
type; a BENEFIT_TYPE vocabulary other than the four known programs (case
aside); a SNAP row whose MONTH_ID is not a month or whose YEAR or
MONTH_CAPTION disagrees with it; a county name that is not one of the 29 or
`State of Utah`; a repeated county-month; a month without all 30 rows; a
count that is null, negative or not a whole number; more children than
individuals; and a window that does not begin in January 2023 or skips a
month. A county-month whose individuals are all children is read, with
adults 0: children are a subset of individuals, so equal counts are possible
(a county whose every SNAP recipient is on a child-only case), and only more
children than individuals cannot be. A null or impossible cell in any one
county-month stops the whole parse rather than nulling that cell.

`parse ut` (commands/ut.py) also refuses a workbook that lacks a cell an
earlier archived copy holds (`withdrawn`), unless given --allow-fewer.
"""

from __future__ import annotations

import datetime as dt
import io
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "ut"
STATE_FIPS = "49"
STATE_UNIT_ID = "ut:state"
STATE_ROW_NAME = "State of Utah"
FIRST_MONTH = "2023-01"

EXTRACT_MEMBER = "Data/Public Assistance/Public Assistance (TableauLegislative).hyper"
TABLE = ("Extract", "Extract")
EXPECTED_COLUMNS = [
    ("YEAR", "BIG_INT"), ("MONTH_ID", "BIG_INT"), ("MONTH_CAPTION", "DATE"), ("ESA", "TEXT"), ("COUNTY_NAME", "TEXT"),
    ("BENEFIT_TYPE", "TEXT"), ("NUM_CASES", "BIG_INT"), ("NUM_INDIVIDUALS", "BIG_INT"), ("NUM_CHILDREN", "BIG_INT"),
    ("Annual Estimate", "BIG_INT"), ("Percent_Individuals", "DOUBLE"), ("Note", "TEXT"),
]
READ_COLUMNS = ("YEAR", "MONTH_ID", "MONTH_CAPTION", "COUNTY_NAME", "BENEFIT_TYPE", "NUM_CASES", "NUM_INDIVIDUALS", "NUM_CHILDREN")
SNAP = "SNAP (Food Stamps)"
BENEFIT_TYPES = frozenset({"Child Care", "Financial Assistance", "Medical", SNAP})
_SNAP_FOLDED = SNAP.casefold()
_TYPES_FOLDED = frozenset(t.casefold() for t in BENEFIT_TYPES)

MEASURE_COLUMNS = {"NUM_CASES": "households", "NUM_INDIVIDUALS": "persons", "NUM_CHILDREN": "persons_children"}
ADULTS = "persons_adults"  # persons less persons_children; not printed
MEASURES = (*MEASURE_COLUMNS.values(), ADULTS)

Record = tuple  # one row of the extract, in READ_COLUMNS order


def read_extract(data: bytes) -> list[Record]:
    """Every row of "Extract"."Extract" in the workbook's public-assistance extract, READ_COLUMNS only.

    MONTH_CAPTION comes back as a datetime.date; a null is None."""
    from tableauhyperapi import Connection, HyperException, HyperProcess, Telemetry

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            if EXTRACT_MEMBER not in names:
                raise ParseError(f"the workbook has no member {EXTRACT_MEMBER!r}; it has {names}")
            extract = z.read(EXTRACT_MEMBER)
    except zipfile.BadZipFile as e:
        raise ParseError(f"not a packaged workbook (a zip): {data[:40]!r}") from e

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "extract.hyper"
        path.write_bytes(extract)
        try:
            # log_config "" keeps hyperd from writing hyperd.log into the working directory.
            with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_config": ""}) as hyper:
                with Connection(hyper.endpoint, str(path)) as conn:
                    tables = [t for s in conn.catalog.get_schema_names() for t in conn.catalog.get_table_names(s)]
                    found = sorted((t.schema_name.name.unescaped, t.name.unescaped) for t in tables)
                    if found != [TABLE]:
                        raise ParseError(f"{EXTRACT_MEMBER}: tables {found}, expected only {TABLE}")
                    columns = [(c.name.unescaped, str(c.type)) for c in conn.catalog.get_table_definition(tables[0]).columns]
                    if columns != EXPECTED_COLUMNS:
                        raise ParseError(f"{EXTRACT_MEMBER}: columns changed: {columns}")
                    select = ", ".join(f'"{c}"' for c in READ_COLUMNS)
                    rows = conn.execute_list_query(f'SELECT {select} FROM "{TABLE[0]}"."{TABLE[1]}"')
        except HyperException as e:
            raise ParseError(f"{EXTRACT_MEMBER}: Hyper could not read it: {e}") from e
    cap = READ_COLUMNS.index("MONTH_CAPTION")
    return [tuple(v.to_date() if i == cap and v is not None else v for i, v in enumerate(r)) for r in rows]


def _count(value: object, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ParseError(f"{where}: not a non-negative whole number: {value!r}")
    return value


def _next_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y + 1}-01" if m == 12 else f"{y}-{m + 1:02d}"


def parse_records(
    records: list[Record], *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None, first_month: str = FIRST_MONTH
) -> list[StateRow]:
    """Rows of the extract (read_extract) -> StateRows for the SNAP rows from `first_month`."""
    programs = {r[4] for r in records}
    if not all(isinstance(p, str) for p in programs) or {p.casefold() for p in programs} != _TYPES_FOLDED:
        raise ParseError(f"BENEFIT_TYPE values changed: {sorted(map(repr, programs))}, expected {sorted(BENEFIT_TYPES)} (case aside)")

    counties = counties_for_state(STATE_FIPS, county_codes_path)

    # month -> printed name -> {measure: value}
    by_month: dict[str, dict[str, dict[str, int]]] = defaultdict(dict)
    for year, month_id, caption, name, program, *cells in records:
        if program.casefold() != _SNAP_FOLDED:
            continue
        where = f"SNAP row MONTH_ID {month_id!r} {name!r}"
        if isinstance(month_id, bool) or not isinstance(month_id, int) or not 1 <= month_id % 100 <= 12 or not 1000 <= month_id // 100 <= 9999:
            raise ParseError(f"{where}: MONTH_ID is not YYYYMM")
        y, m = divmod(month_id, 100)
        month = f"{y:04d}-{m:02d}"
        if year != y:
            raise ParseError(f"{where}: YEAR {year!r} disagrees with {month}")
        if caption != dt.date(y, m, 1):
            raise ParseError(f"{where}: MONTH_CAPTION {caption!r} is not the first of {month}")
        if month < first_month:
            continue
        if name != STATE_ROW_NAME and name not in counties:
            raise ParseError(f"{where}: not a Utah county in the Census list, nor {STATE_ROW_NAME!r}")
        if name in by_month[month]:
            raise ParseError(f"{where}: duplicate county-month")
        values = {measure: _count(cell, f"{where} {col}") for (col, measure), cell in zip(MEASURE_COLUMNS.items(), cells)}
        if values["persons_children"] > values["persons"]:
            raise ParseError(f"{where}: NUM_CHILDREN {values['persons_children']} exceeds NUM_INDIVIDUALS {values['persons']}")
        values[ADULTS] = values["persons"] - values["persons_children"]
        by_month[month][name] = values

    if not by_month:
        raise ParseError(f"no SNAP rows from {first_month}")
    months = sorted(by_month)
    expected = first_month
    for month in months:
        if month != expected:
            raise ParseError(f"SNAP months skip {expected}: the next is {month}")
        expected = _next_month(month)
    for month in months:
        missing = sorted(({STATE_ROW_NAME} | set(counties)) - set(by_month[month]))
        if missing:
            raise ParseError(f"{month}: {len(by_month[month])} SNAP rows, expected {len(counties) + 1}; missing {missing}")

    rows: list[StateRow] = []
    for month in months:
        units = by_month[month]
        county_sums = {measure: sum(v[measure] for n, v in units.items() if n != STATE_ROW_NAME) for measure in MEASURES}
        for name in sorted(units, key=lambda n: (n != STATE_ROW_NAME, n)):
            is_state = name == STATE_ROW_NAME
            fips = None if is_state else counties[name].county_fips
            for measure in MEASURES:
                value = units[name][measure]
                flags: list[str] = ["state_total"] if is_state else []
                if is_state and value != county_sums[measure]:
                    flags.append("component_mismatch")
                if measure == ADULTS:
                    flags.append("derived")
                rows.append(
                    StateRow(
                        state_fips=STATE_FIPS,
                        county_fips=fips,
                        source_unit_id=STATE_UNIT_ID if is_state else f"{SOURCE_ID}:{fips}",
                        source_unit_name=name,
                        month=month,
                        measure=measure,
                        value=value,
                        flags=tuple(flags),
                        source_id=SOURCE_ID,
                        vintage=vintage,
                        raw_sha256=raw_sha256,
                    )
                )
    return rows


def parse_workbook(data: bytes, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    return parse_records(read_extract(data), vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path)


def revisions(older: list[StateRow], newer: list[StateRow]) -> list[tuple[str, str, str, int | None, int | None]]:
    """(unit, month, measure, older value, newer value) for every printed cell both vintages hold and disagree on.

    DWS republishes the whole history in place, so a revised month replaces the
    old value with nothing to mark it; two archived vintages are the only
    record. Derived adults are left out, since they move with the cells they
    are built from."""
    old = {(r.source_unit_id, r.month, r.measure): r.value for r in older if r.measure != ADULTS}
    return sorted(
        (r.source_unit_id, r.month, r.measure, old[k], r.value)
        for r in newer
        if r.measure != ADULTS and (k := (r.source_unit_id, r.month, r.measure)) in old and old[k] != r.value
    )


def withdrawn(older: list[StateRow], newer: list[StateRow]) -> list[tuple[str, str, str]]:
    """(unit, month, measure) for every cell the older vintage holds and the newer one does not.

    `revisions` compares only the cells both hold, so a republication that ends
    earlier than the copy before it (the last months cut off) would show no
    revision at all, and the panel would lose those months with nothing said."""
    new = {(r.source_unit_id, r.month, r.measure) for r in newer}
    return sorted({(r.source_unit_id, r.month, r.measure) for r in older} - new)
