"""Sources registry, loaded from docs/snap_county_data_inventory.csv.

The CSV is the canonical source list. Each row becomes a frozen
Source; source_id is the key that panel rows carry. Loading is strict: an
unknown column, a duplicate id, or a bad status raises rather than guesses.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from snap_panel.paths import INVENTORY_CSV

COLUMNS = (
    "source_id",
    "jurisdiction",
    "state_fips",
    "level",
    "status",
    "unit",
    "geography",
    "format",
    "latest_seen",
    "extra_measures",
    "url",
    "notes",
    "verified",
    "lag_days",
)

STATUSES = frozenset(
    {
        "confirmed",
        "confirmed_no_pre_period",
        "format_confirmed",
        "partial",
        "likely_unverified",
        "archived_or_unclear",
        "annual_only",
        "unverified",
    }
)

LEVELS = frozenset({"state", "federal"})


class RegistryError(ValueError):
    pass


@dataclass(frozen=True)
class Source:
    source_id: str
    jurisdiction: str
    state_fips: str | None
    level: str
    status: str
    units: tuple[str, ...]
    geography: str
    format: str
    latest_seen: str | None
    extra_measures: tuple[str, ...]
    url: str | None
    notes: str
    verified: bool
    lag_days: int | None  # days after a month ends by which the source usually publishes it (freshness.py)

    @property
    def monthly_county_confirmed(self) -> bool:
        return self.level == "state" and self.status in ("confirmed", "confirmed_no_pre_period")


def _split(value: str) -> tuple[str, ...]:
    return tuple(v.strip() for v in value.split(";") if v.strip())


def _parse_row(row: dict[str, str], line: int) -> Source:
    fips = row["state_fips"].strip() or None
    if fips is not None and not (len(fips) == 2 and fips.isdigit()):
        raise RegistryError(f"line {line}: state_fips must be two digits, got {fips!r}")
    status = row["status"].strip()
    if status not in STATUSES:
        raise RegistryError(f"line {line}: unknown status {status!r}")
    level = row["level"].strip()
    if level not in LEVELS:
        raise RegistryError(f"line {line}: unknown level {level!r}")
    verified_raw = row["verified"].strip().lower()
    if verified_raw not in ("true", "false"):
        raise RegistryError(f"line {line}: verified must be true or false, got {verified_raw!r}")
    lag_raw = row["lag_days"].strip()
    if lag_raw and not (lag_raw.isdigit() and int(lag_raw) > 0):
        raise RegistryError(f"line {line}: lag_days must be a positive whole number of days, got {lag_raw!r}")
    return Source(
        source_id=row["source_id"].strip(),
        jurisdiction=row["jurisdiction"].strip(),
        state_fips=fips,
        level=level,
        status=status,
        units=_split(row["unit"]),
        geography=row["geography"].strip(),
        format=row["format"].strip(),
        latest_seen=row["latest_seen"].strip() or None,
        extra_measures=_split(row["extra_measures"]),
        url=row["url"].strip() or None,
        notes=row["notes"].strip(),
        verified=verified_raw == "true",
        lag_days=int(lag_raw) if lag_raw else None,
    )


def load_registry(path: Path = INVENTORY_CSV) -> dict[str, Source]:
    """Return sources keyed by source_id, in file order."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise RegistryError(f"{path}: columns must be exactly {COLUMNS}, got {reader.fieldnames}")
        sources: dict[str, Source] = {}
        for line, row in enumerate(reader, start=2):
            src = _parse_row(row, line)
            if not src.source_id:
                raise RegistryError(f"line {line}: empty source_id")
            if src.source_id in sources:
                raise RegistryError(f"line {line}: duplicate source_id {src.source_id!r}")
            sources[src.source_id] = src
    return sources
