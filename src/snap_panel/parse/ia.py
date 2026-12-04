"""Parse the archived Iowa data hub export, "Iowa Food Assistance Program
Statistics by Month and County" (dataset 956 on data.iowa.gov).

The archived file is the zip the hub serves at its `rows.csv` address, holding
one CSV: one row per county per month from January 2011, long format, sorted
by month, bare integers, no blank count. "Food Assistance" is Iowa's name for
SNAP. The whole table is replaced each month, so each archived copy is a
vintage of every month (docs/sources/ia.md).

Every row's keys are checked. Rows before October 2019 are then set aside:
that is the first month of FNA's state series in fns_state_monthly, and the
panel's window for Iowa starts there (decided 2026-12-03). Each kept row gives
three measures:

    households  -> households
    recipients  -> persons
    allotments  -> benefits_usd   (whole dollars)

A month has 100 rows: the 99 counties, each with its five-digit Census code,
and one row named `DHS` with no code, which the table does not explain and
the state's F-1 report counts in its total. Counties map to FIPS through
crosswalk.ia, which checks the printed code and name against the Census list;
the unit id is `ia:<FIPS>` and its name the Census one (O'Brien, which the
table prints `O Brien`). `DHS` is unit `ia:dhs` with county_fips None
(decided 2026-12-03). The table has no statewide row and none is made here:
the state's figure is the sum of the 100 units, which is what reconciliation
compares with FNA.

No row carries a flag. Nothing in the table is withheld (the hub's metadata
has `suppressionThreshold` null, and the `DHS` row prints counts as small as
3).

The hub's metadata JSON, archived beside the zip, says how many rows the
table has and which months it covers. `check_metadata` holds an export to
it: the hub's CDN keeps an export for four hours, so a copy fetched just
after a monthly update can be the table before it. The fetcher runs the
check before storing anything, and `parse ia` runs it again on the archived
pair.

Refused: bytes that are not a zip, or a zip holding anything but one `.csv`;
a changed header; a row with other than nine fields; a `report_month` that is
not the first of a month; period labels or a `record_id` that disagree with
the row's month and code; a row with no code that is not `DHS`, or a `DHS`
row with one; a count that is not a bare non-negative integer; a repeated
county-month; a month in the window with other than 100 rows, or missing
between October 2019 and the table's last month; a code or name the Census
list does not know; and, against the metadata, another dataset's id, a row
count other than `numRows`, or first and last months other than its coverage
dates.
"""

from __future__ import annotations

import calendar
import csv
import hashlib
import io
import json
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.ia import DHS_ROW_NAME, DHS_UNIT_ID, N_COUNTIES, STATE_FIPS, CrosswalkError, build_ia_crosswalk
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "ia"
DATASET_ID = 956
FIRST_MONTH = "2019-10"  # the first month of FNA's state series (decided 2026-12-03)
ROWS_PER_MONTH = N_COUNTIES + 1  # the 99 counties and DHS
DHS_RECORD_PREFIX = STATE_FIPS + "000"  # the DHS row's record_id is 19000YYYYMM

EXPECTED_HEADER = [
    "record_id", "report_period_filtering", "report_period_label", "report_month",
    "fips_county_code", "county_name", "households", "recipients", "allotments",
]
MEASURE_COLUMNS = {"households": "households", "recipients": "persons", "allotments": "benefits_usd"}

_REPORT_MONTH = re.compile(r"([0-9]{4})-(0[1-9]|1[0-2])-01")
_FIPS = re.compile(STATE_FIPS + r"[0-9]{3}")
_COUNT = re.compile(r"[0-9]+")  # ASCII digits only; the table prints no separators
_COVERAGE = re.compile(r"([0-9]{4}-[0-9]{2})-01T00:00:00[-+][0-9]{2}:[0-9]{2}")


@dataclass(frozen=True)
class TableRow:
    line: int  # line in the CSV, the header being line 1
    month: str  # YYYY-MM
    fips: str  # five digits, or "" for the DHS row
    name: str
    cells: dict[str, str]  # column -> the count as printed


@dataclass(frozen=True)
class Export:
    member: str  # the CSV's name inside the zip
    csv_sha256: str  # of the CSV, which is what says whether the table changed; the zip's bytes differ on every export
    rows: list[TableRow]  # every row of the table, January 2011 on

    @property
    def first_month(self) -> str:
        return min(r.month for r in self.rows)

    @property
    def last_month(self) -> str:
        return max(r.month for r in self.rows)


def csv_member(data: bytes) -> tuple[str, bytes]:
    """(name, bytes) of the one CSV the zip holds."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            if len(names) != 1 or not names[0].lower().endswith(".csv"):
                raise ParseError(f"the zip holds {names}, expected one .csv")
            return names[0], zf.read(names[0])
    except zipfile.BadZipFile as e:
        raise ParseError(f"not a zip: {data[:40]!r}") from e


def _month_labels(year: str, mon: str) -> tuple[str, str]:
    name = calendar.month_name[int(mon)]
    return f"{year}-{mon} ({name})", f"{name} {year}"


def read_export(data: bytes) -> Export:
    """Unzip the export and read every row, checking the header and each row's keys."""
    member, raw = csv_member(data)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ParseError(f"{member}: not UTF-8: {e}") from e
    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, None)
    if header != EXPECTED_HEADER:
        raise ParseError(f"{member}: header changed: {header}")
    rows: list[TableRow] = []
    for line, fields in enumerate(reader, start=2):
        where = f"{member} line {line}"
        if len(fields) != len(EXPECTED_HEADER):
            raise ParseError(f"{where}: {len(fields)} fields, expected {len(EXPECTED_HEADER)}")
        r = dict(zip(EXPECTED_HEADER, fields))
        m = _REPORT_MONTH.fullmatch(r["report_month"])
        if not m:
            raise ParseError(f"{where}: report_month {r['report_month']!r} is not the first of a month")
        year, mon = m.groups()
        if (r["report_period_filtering"], r["report_period_label"]) != _month_labels(year, mon):
            raise ParseError(
                f"{where}: period labels {r['report_period_filtering']!r} and {r['report_period_label']!r} disagree with report_month {r['report_month']}"
            )
        fips, name = r["fips_county_code"], r["county_name"]
        if fips == "" and name != DHS_ROW_NAME:
            raise ParseError(f"{where}: {name!r} has no fips_county_code; only {DHS_ROW_NAME} has none")
        if fips != "" and (name == DHS_ROW_NAME or not _FIPS.fullmatch(fips)):
            raise ParseError(f"{where}: fips_county_code {fips!r} on {name!r} is not an Iowa county's code")
        if r["record_id"] != (fips or DHS_RECORD_PREFIX) + year + mon:
            raise ParseError(f"{where}: record_id {r['record_id']!r} is not {fips or DHS_RECORD_PREFIX} followed by {year}{mon}")
        rows.append(TableRow(line, f"{year}-{mon}", fips, name, {c: r[c] for c in MEASURE_COLUMNS}))
    if not rows:
        raise ParseError(f"{member}: no rows")
    return Export(member, hashlib.sha256(raw).hexdigest(), rows)


def _coverage_month(meta: dict, key: str) -> str:
    m = _COVERAGE.fullmatch(str(meta.get(key)))
    if not m:
        raise ParseError(f"metadata {key} is {meta.get(key)!r}, expected midnight on the first of a month")
    return m.group(1)


def check_metadata(export: Export, meta: bytes) -> None:
    """Hold the export to the hub's metadata for the dataset: its id, row count and coverage dates."""
    try:
        d = json.loads(meta)["data"]
        dataset_id, n_rows = d["id"], d["numRows"]
    except (ValueError, KeyError, TypeError) as e:
        raise ParseError(f"not the hub's dataset metadata: {meta[:120]!r}") from e
    if dataset_id != DATASET_ID:
        raise ParseError(f"metadata is for dataset {dataset_id!r}, expected {DATASET_ID}")
    if n_rows != len(export.rows):
        raise ParseError(f"the export has {len(export.rows)} rows and the metadata says numRows {n_rows!r}; a cached export from before an update?")
    first, last = _coverage_month(d, "earliestDataCoverageDate"), _coverage_month(d, "latestDataCoverageDate")
    if (export.first_month, export.last_month) != (first, last):
        raise ParseError(
            f"the export runs {export.first_month} to {export.last_month} and the metadata says {first} to {last}; a cached export from before an update?"
        )


def _next_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y + 1}-01" if m == 12 else f"{y}-{m + 1:02d}"


def _count(cell: str, where: str) -> int:
    if not _COUNT.fullmatch(cell):
        raise ParseError(f"{where}: not a non-negative integer: {cell!r}")
    return int(cell)


def parse_zip(data: bytes, *, vintage: str, raw_sha256: str, meta: bytes | None = None, county_codes_path: Path | None = None) -> list[StateRow]:
    """Rows for October 2019 on from the zip as archived. `meta`, the metadata JSON archived with it, is checked when given."""
    export = read_export(data)
    if meta is not None:
        check_metadata(export, meta)

    # month -> fips ("" for DHS) -> (name, {measure: value})
    by_month: dict[str, dict[str, tuple[str, dict[str, int]]]] = {}
    printed: dict[str, str] = {}
    for r in export.rows:
        if r.month < FIRST_MONTH:
            continue
        where = f"{export.member} line {r.line}"
        units = by_month.setdefault(r.month, {})
        if r.fips in units:
            raise ParseError(f"{where}: duplicate county-month ({r.fips or DHS_ROW_NAME} {r.name}, {r.month})")
        if r.fips and printed.setdefault(r.fips, r.name) != r.name:
            raise ParseError(f"{where}: fips_county_code {r.fips} is {r.name!r}, elsewhere {printed[r.fips]!r}")
        units[r.fips] = (r.name, {m: _count(r.cells[col], f"{where} {r.month} {r.name} {col}") for col, m in MEASURE_COLUMNS.items()})

    if not by_month:
        raise ParseError(f"{export.member}: no rows from {FIRST_MONTH}")
    month = FIRST_MONTH
    while month <= export.last_month:
        if month not in by_month:
            raise ParseError(f"{export.member}: no rows for {month}, between {FIRST_MONTH} and {export.last_month}")
        if len(by_month[month]) != ROWS_PER_MONTH:
            raise ParseError(f"{month}: {len(by_month[month])} rows, expected {ROWS_PER_MONTH} ({N_COUNTIES} counties and {DHS_ROW_NAME})")
        month = _next_month(month)
    try:
        xwalk = build_ia_crosswalk(printed, county_codes_path)
    except CrosswalkError as e:
        raise ParseError(str(e)) from e

    rows: list[StateRow] = []
    for month in sorted(by_month):
        units = by_month[month]
        for fips in sorted(units, key=lambda f: (f == "", f)):  # the counties by code, then DHS
            printed_name, values = units[fips]
            for measure in MEASURE_COLUMNS.values():
                rows.append(
                    StateRow(
                        state_fips=STATE_FIPS,
                        county_fips=fips or None,
                        source_unit_id=xwalk[fips].unit_id if fips else DHS_UNIT_ID,
                        source_unit_name=xwalk[fips].name if fips else printed_name,
                        month=month,
                        measure=measure,
                        value=values[measure],
                        flags=(),
                        source_id=SOURCE_ID,
                        vintage=vintage,
                        raw_sha256=raw_sha256,
                    )
                )
    return rows
