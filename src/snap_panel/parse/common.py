"""The row contract every state parser produces, and the interim writer.

A state parser is a function `parse(data: bytes, *, vintage, raw_sha256, **deps)
-> list[StateRow]`. Rows are long: one per (source unit, month, measure).
Measures use the panel vocabulary: persons, households, benefits_usd, plus
state-specific extras suffixed with the component or population, e.g.
persons_ta, persons_adults, applications. Values are null when suppressed or
not reported, never zero.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Iterable

import polars as pl

from snap_panel.paths import INTERIM_DIR

SCHEMA = {
    "state_fips": pl.Utf8,
    "county_fips": pl.Utf8,
    "source_unit_id": pl.Utf8,
    "source_unit_name": pl.Utf8,
    "month": pl.Utf8,
    "measure": pl.Utf8,
    "value": pl.Int64,
    "flags": pl.List(pl.Utf8),
    "source_id": pl.Utf8,
    "vintage": pl.Utf8,
    "raw_sha256": pl.Utf8,
}


@dataclass(frozen=True)
class StateRow:
    state_fips: str
    county_fips: str | None  # five digits; None when the unit spans counties
    source_unit_id: str  # "<source_id>:<unit code>", stable across months
    source_unit_name: str  # as the state prints it
    month: str  # YYYY-MM, benefit month
    measure: str
    value: int | None
    flags: tuple[str, ...]  # suppressed, not_reported, series_break, component_mismatch ...
    source_id: str
    vintage: str  # fetch date YYYY-MM-DD
    raw_sha256: str


class ParseError(ValueError):
    pass


_PRINTED_INT = re.compile(r"[0-9]+|[1-9][0-9]{0,2}(?:,[0-9]{3})+")  # ASCII digits only; \d would take any script's


def printed_int(cell: str, *, dollars: bool = False) -> int | None:
    """The whole number a cell prints, or None when the cell is not one.

    Two shapes are read: bare digits ("16746") and digits grouped in threes by
    commas ("16,746", "1,036,941"). With `dollars`, one leading "$" is allowed
    ("$324,697,292"). A misplaced comma ("16,74"), a sign, a decimal point or a
    "$" where none is expected is not a whole number here, and the caller
    refuses it.
    """
    if dollars and cell.startswith("$"):
        cell = cell[1:]
    if not _PRINTED_INT.fullmatch(cell):
        return None
    return int(cell.replace(",", ""))


def to_dataframe(rows: Iterable[StateRow]) -> pl.DataFrame:
    records = [asdict(r) for r in rows]
    for r in records:
        r["flags"] = list(r["flags"])
    return pl.DataFrame(records, schema=SCHEMA)


def write_interim(source_id: str, rows: Iterable[StateRow], interim_dir: Path | None = None) -> Path:
    interim_dir = interim_dir or INTERIM_DIR  # read at the call, so a test can point every command at a folder of its own
    df = to_dataframe(rows)
    if df.height == 0:
        raise ParseError(f"{source_id}: no rows to write")
    interim_dir.mkdir(parents=True, exist_ok=True)
    out = interim_dir / f"{source_id}.parquet"
    # Written beside and renamed into place: a parse killed mid-write (Indiana takes minutes)
    # would otherwise leave a truncated file that `build` admits and polars cannot read. A rename
    # within one directory is atomic.
    tmp = out.with_name(f".{source_id}.parquet.tmp")
    df.write_parquet(tmp)
    tmp.replace(out)
    return out


def check_unique(rows: list[StateRow]) -> None:
    seen = set()
    for r in rows:
        k = (r.source_unit_id, r.month, r.measure)
        if k in seen:
            raise ParseError(f"duplicate row {k}")
        seen.add(k)


# Mechanism measures (decided 2026-10-03): rates and series that are not
# monthly counts (California churn by quarter and timeliness percentages,
# North Carolina weekly timeliness) do not go in the panel. Monthly counts
# (applications, denials, closures by reason) stay StateRows. These rows go to
# data/interim/<source_id>_mechanism.parquet and are never reconciled
# against FNA.

PERIOD_TYPES = ("week", "month", "quarter")
UNITS = ("count", "percent", "days", "usd")

MECHANISM_SCHEMA = {
    "state_fips": pl.Utf8,
    "county_fips": pl.Utf8,
    "source_unit_id": pl.Utf8,
    "source_unit_name": pl.Utf8,
    "period_type": pl.Utf8,
    "period_start": pl.Date,
    "period_end": pl.Date,
    "measure": pl.Utf8,
    "value": pl.Float64,
    "unit": pl.Utf8,
    "flags": pl.List(pl.Utf8),
    "source_id": pl.Utf8,
    "vintage": pl.Utf8,
    "raw_sha256": pl.Utf8,
}


@dataclass(frozen=True)
class MechanismRow:
    state_fips: str
    county_fips: str | None
    source_unit_id: str
    source_unit_name: str
    period_type: str  # week, month, quarter
    period_start: date  # first day covered, inclusive
    period_end: date  # last day covered, inclusive
    measure: str  # e.g. churn_pct, apps_timely_30d_pct
    value: float | None  # null when suppressed or not reported, never zero
    unit: str  # count, percent (0-100), days, usd
    flags: tuple[str, ...]
    source_id: str
    vintage: str
    raw_sha256: str

    def __post_init__(self) -> None:
        if self.period_type not in PERIOD_TYPES:
            raise ParseError(f"unknown period_type {self.period_type!r}")
        if self.unit not in UNITS:
            raise ParseError(f"unknown unit {self.unit!r}")
        if self.period_end < self.period_start:
            raise ParseError(f"period ends {self.period_end} before it starts {self.period_start}")
        if self.unit == "percent" and self.value is not None and not 0 <= self.value <= 100:
            raise ParseError(f"{self.measure} {self.value} is not a percentage (0-100)")


def mechanism_dataframe(rows: Iterable[MechanismRow]) -> pl.DataFrame:
    records = [asdict(r) for r in rows]
    for r in records:
        r["flags"] = list(r["flags"])
    return pl.DataFrame(records, schema=MECHANISM_SCHEMA)


def write_mechanism(source_id: str, rows: Iterable[MechanismRow], interim_dir: Path | None = None) -> Path:
    interim_dir = interim_dir or INTERIM_DIR
    df = mechanism_dataframe(rows)
    if df.height == 0:
        raise ParseError(f"{source_id}: no mechanism rows to write")
    keys = df.select("source_unit_id", "period_type", "period_start", "measure")
    if keys.is_duplicated().any():
        raise ParseError(f"{source_id}: duplicate mechanism rows {keys.filter(keys.is_duplicated()).head(3).rows()}")
    interim_dir.mkdir(parents=True, exist_ok=True)
    out = interim_dir / f"{source_id}_mechanism.parquet"
    df.write_parquet(out)
    return out
