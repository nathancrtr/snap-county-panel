"""Parse the FNA "SNAP Monthly State Participation and Benefit Summary"
fiscal-year workbooks (FY20 onward, .xlsx) into long rows.

Workbook layout, one sheet per FNA region plus "US Summary":

    row 1   title ... F1 = data-as-of date, a date cell or text such as
            "11/13/2026" (FY23-FY26 in the zip of November 2026)
    row 2   "... Fiscal Year 2026"
    rows 5-7 column headers: Household, Persons, Cost, Cost per HH, Cost per person
    then repeated blocks:
        <block name>            e.g. "Connecticut", or the region code as a subtotal
        "Oct 2025"  hh persons cost ...
        ...
        "Sep 2026"  "--" ...      months not yet reported
        "Total"     fiscal-year average / sum   (skipped)

Only the three count columns are kept as measures; per-unit costs are
derived and recomputable. "--" becomes a null value with the flag
"not_reported". FY89-FY19 ship as .xls and are not parsed here; the study
window is FY25 onward.

The fiscal-year workbooks say only "ALL DATA SUBJECT TO REVISION". Which
months FNA itself calls preliminary is printed in the three latest-month
workbooks fetched with the zip (`fns_state_latest_month`: snap-persons-N.xlsx
and its households and benefits twins), whose column headers read e.g.
"June 2026\nPreliminary" and "July 2026\nInitial". `month_status` reads those
headers, `latest_month_workbooks` requires exactly one of each of the three,
`merge_month_status` requires them to mark the same months alike, and
`apply_month_status` puts `fns_preliminary` or `fns_initial` on every reported
row of those months, so a consumer can mark the months FNA will revise.

A cell whose printed value is FNA's own error is named in `DEFECT_CELLS` with
the value it prints, and parses as null with `source_defect`. North Dakota's
October 2025 persons and households are about a seventh of the months on either
side while its benefits for the month are in line with them; the file of
2026-10-02 printed the benefits low too ($1,018,891), and FNA's of 2026-10-23
corrects them ($9,994,701) and not the two counts. A named cell printing any
other value raises, so FNA's correction is noticed and the entry removed.

A state-month whose persons and households both equal another month's of the
same state is FNA printing that month's counts again. Those named in
`KNOWN_REPEATS` stand as printed, with no null and no flag (decided
2026-12-04). `repeated_months` finds every such month in a parsed frame and
`compare_repeats` sets them against `KNOWN_REPEATS`, so that `parse fns` lists
them and names a repeat that is new, or a known pair whose two months no
longer print the same counts. One FNA corrects moves to `CORRECTED_REPEATS`,
so that the older file, read again, is still known to print it.
"""

from __future__ import annotations

import datetime as dt
import io
from collections import Counter
import re
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Iterator

import openpyxl

from snap_panel.crosswalk.states import fips_for, level_for

SOURCE_ID = "fns_state_monthly"
LATEST_MONTH_SOURCE_ID = "fns_state_latest_month"  # the three workbooks whose headers name the preliminary months
MEASURES = ("households", "persons", "benefits_usd")  # columns B, C, D
_MONTHS = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), start=1)}
_MONTH_ROW = re.compile(r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{4})$")
_FY_TITLE = re.compile(r"Fiscal Year (\d{4})")
_AS_OF_TEXT = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")  # month/day/year
_SKIP_BLOCKS = frozenset({"Footnotes:", "ALL DATA SUBJECT TO REVISION"})
MONTH_STATUS_FLAGS = {"Preliminary": "fns_preliminary", "Initial": "fns_initial"}
# (block name, month, measure) -> the wrong value FNA prints there; the cell is null with DEFECT_FLAG.
DEFECT_CELLS = {
    ("North Dakota", "2025-10", "households"): 3273,
    ("North Dakota", "2025-10", "persons"): 7130,
}
DEFECT_FLAG = "source_defect"
# (block name, month) -> (the earlier month whose persons and households FNA prints again there,
# the fetch date of the first archived FNA file that prints the repeat). These are described and
# kept: the values stand as FNA prints them, with no flag and no DEFECT_CELLS entry (decided
# 2026-12-04), and the note `fna-repeated-month` in docs/site/known-issues.yaml names every one
# (tests/test_fns_repeats.py holds the two together). `parse fns` names any repeat not listed here
# as new, and any listed here whose two months no longer print the same counts, so the note can be
# kept true. A new entry carries the date of the file that first printed it.
KNOWN_REPEATS = {
    ("South Carolina", "2021-01"): ("2020-11", "2026-10-02"),
    ("Wyoming", "2021-01"): ("2020-12", "2026-10-02"),
    ("Wyoming", "2022-01"): ("2021-11", "2026-10-02"),
    ("Maine", "2022-07"): ("2022-06", "2026-10-02"),
    ("Hawaii", "2024-07"): ("2023-07", "2026-10-02"),
    ("Rhode Island", "2025-02"): ("2024-12", "2026-10-02"),
    ("Rhode Island", "2025-03"): ("2025-01", "2026-10-02"),
    ("Wyoming", "2025-10"): ("2025-08", "2026-10-02"),
    ("South Dakota", "2025-12"): ("2025-11", "2026-10-02"),
    ("Arkansas", "2026-04"): ("2026-03", "2026-10-02"),
}
# Repeats FNA has since corrected: (block name, month) -> (the month repeated, the fetch date of the
# first archived file that prints the repeat, that of the first after it that does not). An archived
# file read again between the two dates still holds them.
CORRECTED_REPEATS = {
    # 715,674 persons and 373,508 households in the files of 2026-10-02 and 2026-10-23; December's
    # 721,486 and 376,387 in that of 2026-12-03; 780,193 and 419,608 in that of 2026-12-22.
    ("Virginia", "2026-01"): ("2025-12", "2026-12-03", "2026-12-22"),
}
REPEAT_LEVELS = ("state", "territory")  # a region or national sum repeats only if every member does
_FULL_MONTHS = {m: i for i, m in enumerate(("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"), start=1)}
_STATUS_HEADER = re.compile(r"^([A-Z][a-z]+)\s+(\d{4})\s+(Preliminary|Initial)$")
_STATUS_TABLE_HEADER = "State / Territory"
LATEST_MONTH_KINDS = ("persons", "households", "benefits")  # snap-<kind>-N.xlsx, one each per vintage
_LATEST_MONTH_FILE = re.compile(r"snap-(persons|households|benefits)-\d+\.xlsx$")


class ParseError(ValueError):
    pass


@dataclass(frozen=True)
class FnsStateRow:
    state_fips: str | None
    name: str  # as printed by FNA
    level: str  # state, territory, region, national
    region: str  # sheet name
    fiscal_year: int
    month: str  # YYYY-MM
    measure: str
    value: int | None
    flags: tuple[str, ...]
    data_as_of: str  # YYYY-MM-DD from the workbook header
    source_id: str
    vintage: str  # fetch date YYYY-MM-DD
    raw_sha256: str


def _month_key(label: str) -> str:
    m = _MONTH_ROW.match(label.strip())
    if not m:
        raise ParseError(f"not a month label: {label!r}")
    return f"{int(m.group(2)):04d}-{_MONTHS[m.group(1)]:02d}"


def _value(cell) -> tuple[int | None, tuple[str, ...]]:
    if cell is None or (isinstance(cell, str) and cell.strip() in ("--", "")):
        return None, ("not_reported",)
    if isinstance(cell, bool) or not isinstance(cell, (int, float)):
        raise ParseError(f"unexpected cell value {cell!r}")
    if isinstance(cell, float) and not cell.is_integer():
        raise ParseError(f"non-integer count {cell!r}")
    return int(cell), ()


def _as_of(cell, sheet: str) -> str:
    """F1's date as YYYY-MM-DD. Every sheet of the archived workbooks has one, so a blank
    cell is refused like any other shape; a null would drop out of the maximum the page
    prints as "FNA data as of" (site/commands.py `load_inputs`)."""
    if isinstance(cell, dt.datetime):
        return cell.date().isoformat()
    m = _AS_OF_TEXT.match(cell.strip()) if isinstance(cell, str) else None
    if m:
        try:
            return dt.date(int(m.group(3)), int(m.group(1)), int(m.group(2))).isoformat()
        except ValueError:
            pass
    raise ParseError(f"{sheet}: data-as-of cell F1 is not a date or month/day/year text: {cell!r}")


def parse_workbook(data: bytes, *, vintage: str, raw_sha256: str) -> list[FnsStateRow]:
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    rows: list[FnsStateRow] = []
    for ws in wb.worksheets:
        it = ws.iter_rows(values_only=True)
        header = [next(it) for _ in range(7)]
        data_as_of = _as_of(header[0][5] if len(header[0]) > 5 else None, ws.title)
        m = _FY_TITLE.search(str(header[1][0] or ""))
        if not m:
            raise ParseError(f"{ws.title}: fiscal year not found in row 2: {header[1][0]!r}")
        fiscal_year = int(m.group(1))
        if tuple(str(c).strip() for c in header[6][1:3]) != ("Household", "Persons") or str(header[5][3]).strip() != "Cost":
            raise ParseError(f"{ws.title}: column headers moved: {header[5]} / {header[6]}")

        block: str | None = None
        months_of: dict[str, set[str]] = {}
        for r in it:
            a = r[0]
            if not isinstance(a, str) or not a.strip():
                continue
            a = a.strip()
            if _MONTH_ROW.match(a):
                if block is None:
                    raise ParseError(f"{ws.title}: month row {a!r} before any block name")
                month = _month_key(a)
                months_of.setdefault(block, set()).add(month)
                for measure, cell in zip(MEASURES, r[1:4]):
                    value, flags = _value(cell)
                    printed = DEFECT_CELLS.get((block, month, measure))
                    if printed is not None:
                        if value != printed:
                            raise ParseError(f"{ws.title}: {block} {month} {measure} prints {value}, not the {printed} DEFECT_CELLS names; "
                                             "FNA has revised the cell, so check it and remove the entry")
                        value, flags = None, (DEFECT_FLAG,)
                    rows.append(
                        FnsStateRow(
                            state_fips=fips_for(block),
                            name=block,
                            level=level_for(block),
                            region=ws.title,
                            fiscal_year=fiscal_year,
                            month=month,
                            measure=measure,
                            value=value,
                            flags=flags,
                            data_as_of=data_as_of,
                            source_id=SOURCE_ID,
                            vintage=vintage,
                            raw_sha256=raw_sha256,
                        )
                    )
            elif a == "Total" or a in _SKIP_BLOCKS or a[:2] in ("1.", "2."):
                continue
            elif all(c is None for c in r[1:]):
                block = a
                if level_for(block) == "unknown":
                    raise ParseError(f"{ws.title}: unknown block name {block!r}; add it to crosswalk/states.py")
            else:
                raise ParseError(f"{ws.title}: unrecognised row {r!r}")
        # Every block of a sheet prints the fiscal year's months; a block short of one has lost a row.
        # The reference is the month set most blocks print, so one block with a stray extra row is
        # the one named, not every other block.
        if months_of:
            usual = Counter(frozenset(m) for m in months_of.values()).most_common(1)[0][0]
            for name, months in months_of.items():
                if months != usual:
                    what = []
                    if usual - months:
                        what.append(f"lacks {sorted(usual - months)}")
                    if months - usual:
                        what.append(f"has extra {sorted(months - usual)}")
                    raise ParseError(f"{ws.title}: {name} {' and '.join(what)} where the sheet's other blocks print {len(usual)} months")
    if not rows:
        raise ParseError("no rows parsed")
    return rows


def month_status(data: bytes, *, where: str = "latest-month workbook") -> dict[str, str]:
    """Month -> flag from one latest-month workbook's column headers, e.g.
    {"2026-06": "fns_preliminary", "2026-07": "fns_initial"}. Refuses a workbook
    with no "State / Territory" header row in its first six rows, or whose
    headers mark no month, since both mean the layout changed."""
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    ws = wb.worksheets[0]
    header = None
    for r in ws.iter_rows(min_row=1, max_row=6, values_only=True):
        if r and isinstance(r[0], str) and r[0].strip() == _STATUS_TABLE_HEADER:
            header = r
            break
    if header is None:
        raise ParseError(f"{where}: no {_STATUS_TABLE_HEADER!r} header row in the first six rows")
    out: dict[str, str] = {}
    for cell in header[1:]:
        if not isinstance(cell, str):
            continue
        m = _STATUS_HEADER.match(cell.strip())
        if not m:
            continue
        if m.group(1) not in _FULL_MONTHS:
            raise ParseError(f"{where}: unknown month name in header {cell!r}")
        out[f"{int(m.group(2)):04d}-{_FULL_MONTHS[m.group(1)]:02d}"] = MONTH_STATUS_FLAGS[m.group(3)]
    if not out:
        raise ParseError(f"{where}: no month column is marked Preliminary or Initial; the header layout changed")
    return out


def latest_month_workbooks(paths: Iterable[str]) -> dict[str, str]:
    """kind -> path for one vintage's latest-month workbooks. Refuses unless there is
    exactly one each of persons, households and benefits, naming what is missing
    or repeated, since the three together are what says which months FNA marks."""
    found: dict[str, list[str]] = {k: [] for k in LATEST_MONTH_KINDS}
    for path in paths:
        m = _LATEST_MONTH_FILE.search(path)
        if not m:
            raise ParseError(f"{path}: not a latest-month workbook (snap-<persons|households|benefits>-N.xlsx)")
        found[m.group(1)].append(path)
    missing = [k for k, v in found.items() if not v]
    repeated = [k for k, v in found.items() if len(v) > 1]
    if missing or repeated:
        raise ParseError(f"latest-month workbooks: need one each of {', '.join(LATEST_MONTH_KINDS)}; "
                         f"missing {missing or 'none'}, more than one {repeated or 'none'}")
    return {k: v[0] for k, v in found.items()}


def merge_month_status(statuses: Iterable[dict[str, str]]) -> dict[str, str]:
    """The three workbooks' statuses, which must mark the same months and agree on each."""
    merged: dict[str, str] = {}
    first: set[str] | None = None
    for status in statuses:
        if first is None:
            first = set(status)
        elif set(status) != first:
            raise ParseError(f"latest-month workbooks mark different months: {sorted(first)} vs {sorted(status)}")
        for month, flag in status.items():
            if merged.get(month, flag) != flag:
                raise ParseError(f"latest-month workbooks disagree on {month}: {merged[month]} vs {flag}")
            merged[month] = flag
    if not merged:
        raise ParseError("no month status to merge")
    return merged


def apply_month_status(rows: Iterable[FnsStateRow], status: dict[str, str]) -> list[FnsStateRow]:
    """Add the month's status flag to every row of that month that reports a
    value; a `not_reported` row cannot be preliminary and is left alone."""
    out = []
    for r in rows:
        flag = status.get(r.month)
        if flag is not None and r.value is not None and flag not in r.flags:
            r = FnsStateRow(**{**asdict(r), "flags": r.flags + (flag,)})
        out.append(r)
    return out


def iter_fy_workbooks(zip_path: Path, min_fy: int = 2020) -> Iterator[tuple[str, int, bytes]]:
    """Yield (member name, fiscal year, bytes) for FY<yy>.xlsx members, ascending."""
    with zipfile.ZipFile(zip_path) as zf:
        members = []
        for name in zf.namelist():
            m = re.fullmatch(r"(?:.*/)?FY(\d{2})\.xlsx", name)
            if m:
                yy = int(m.group(1))
                fy = 2000 + yy if yy < 69 else 1900 + yy
                if fy >= min_fy:
                    members.append((fy, name))
        for fy, name in sorted(members):
            yield name, fy, zf.read(name)


def parse_zip(zip_path: Path, *, vintage: str, raw_sha256: str, min_fy: int = 2020) -> list[FnsStateRow]:
    rows: list[FnsStateRow] = []
    for name, fy, data in iter_fy_workbooks(zip_path, min_fy=min_fy):
        parsed = parse_workbook(data, vintage=vintage, raw_sha256=raw_sha256)
        bad = {r.fiscal_year for r in parsed} - {fy}
        if bad:
            raise ParseError(f"{name}: workbook says fiscal year {bad}, filename says {fy}")
        rows.extend(parsed)
    return rows


def to_dataframe(rows: Iterable[FnsStateRow]):
    import polars as pl

    records = [asdict(r) for r in rows]
    for rec in records:
        rec["flags"] = list(rec["flags"])
    return pl.DataFrame(
        records,
        schema={
            "state_fips": pl.Utf8, "name": pl.Utf8, "level": pl.Utf8, "region": pl.Utf8,
            "fiscal_year": pl.Int32, "month": pl.Utf8, "measure": pl.Utf8, "value": pl.Int64,
            "flags": pl.List(pl.Utf8), "data_as_of": pl.Utf8, "source_id": pl.Utf8,
            "vintage": pl.Utf8, "raw_sha256": pl.Utf8,
        },
    )


@dataclass(frozen=True)
class RepeatedMonth:
    name: str  # as printed by FNA
    month: str  # the repeat, YYYY-MM
    repeats: str  # the earliest month printing the same persons and households
    persons: int
    households: int


def repeated_months(df) -> list[RepeatedMonth]:
    """Each state- or territory-month of a `to_dataframe` frame whose persons and
    households both equal those of an earlier month of the same state, with the
    earliest such month as the one it repeats. A null never matches, so the
    territories FNA prints only as "--" (Puerto Rico, American Samoa, the Northern
    Mariana Islands) give nothing. Benefits take no part, and none of the known
    repeats prints the earlier month's dollars."""
    counts: dict[tuple[str, str], dict[str, int | None]] = {}
    for name, level, month, measure, value in df.select("name", "level", "month", "measure", "value").iter_rows():
        if level in REPEAT_LEVELS and measure in ("persons", "households"):
            counts.setdefault((name, month), {})[measure] = value
    first: dict[tuple[str, int, int], str] = {}
    out = []
    for (name, month), by_measure in sorted(counts.items()):
        persons, households = by_measure.get("persons"), by_measure.get("households")
        if persons is None or households is None:
            continue
        original = first.setdefault((name, persons, households), month)
        if original != month:
            out.append(RepeatedMonth(name, month, original, persons, households))
    return out


def known_repeats(vintage: str | None = None) -> dict[tuple[str, str], tuple[str, str]]:
    """The repeats the file fetched on `vintage` is known to print, or the newest file when none is given:
    KNOWN_REPEATS, and any of CORRECTED_REPEATS that file came before the correction of."""
    corrected = {k: (month, first) for k, (month, first, gone) in CORRECTED_REPEATS.items() if vintage is not None and vintage < gone}
    return {k: v for k, v in (KNOWN_REPEATS | corrected).items() if vintage is None or v[1] <= vintage}


def compare_repeats(found: Iterable[RepeatedMonth], known: dict[tuple[str, str], tuple[str, str]] | None = None,
                    *, vintage: str | None = None):
    """(known, new, vanished): the found repeats `known` names with the same original
    month, the found repeats it does not, and its entries no found repeat matches, as
    (name, month, repeats). Given the file's `vintage`, an entry first printed in a later
    file is left out, since the file read cannot have printed it. `known` is
    `known_repeats(vintage)` unless given."""
    found = list(found)
    known = known_repeats(vintage) if known is None else known
    known = {k: v for k, v in known.items() if vintage is None or v[1] <= vintage}
    matched = [r for r in found if known.get((r.name, r.month), (None,))[0] == r.repeats]
    new = [r for r in found if known.get((r.name, r.month), (None,))[0] != r.repeats]
    seen = {(r.name, r.month, r.repeats) for r in matched}
    vanished = sorted((name, month, repeats) for (name, month), (repeats, _) in known.items() if (name, month, repeats) not in seen)
    return matched, new, vanished
