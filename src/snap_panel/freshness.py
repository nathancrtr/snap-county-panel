"""Which sources have fallen behind: each source's newest month in the built
panel beside the date its next month is due.

A source's next month is due `lag_days` after that month ends, `lag_days`
being the inventory's figure for how long the source usually takes to publish
a month (`docs/publication-lags.md` gives the evidence for each). A source is
overdue when the check's date is past that due date.

The newest month is the latest month with a non-null persons or households
value on a unit row of `data/panel/panel.parquet`: the two measures that are
the reconciliation gate, and not a state's statewide row (`state_total`). A
statewide row or a side series can run ahead of the county counts (Indiana's
statewide reports reached October 2026 while its county reports stopped at
August; Louisiana's closures report runs a month ahead of its caseload), and
counting it would hide the counts the panel exists for. FNA's rows are state
totals by nature and carry no `state_total` flag, so they count. Because the
check reads the panel, a fetch that was never run and a parse that refused look
the same: the panel did not move. A scheduled-fetch pull request not yet merged
is not counted.

Every state source with a `parse` command must have rows in the panel, or the
check stops: a build that skipped one would otherwise make it look current.
State sources with no parser that the archive holds (Kentucky, Idaho, Oklahoma
and Maine, as of 2026-12-12) are listed with the date the archive last stored
a new file for them, from `data/raw/fetch_log.jsonl`, and no due date: a new
file is not a new month, and the archive cannot say which month a file holds
without a parser.

A source with rows in the panel and no `lag_days` stops the check, so a new
state cannot join the panel without one.
"""

from __future__ import annotations

import calendar
import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path

import polars as pl

from snap_panel.registry import Source

GATE_MEASURES = ("persons", "households")


class FreshnessError(ValueError):
    pass


@dataclass(frozen=True)
class Status:
    source_id: str
    jurisdiction: str
    newest: str  # YYYY-MM
    due: dt.date  # when the month after `newest` is due
    days_overdue: int  # > 0 when overdue

    @property
    def overdue(self) -> bool:
        return self.days_overdue > 0


@dataclass(frozen=True)
class ArchiveOnly:
    source_id: str
    jurisdiction: str
    last_stored: dt.date


def month_end(month: str) -> dt.date:
    y, m = int(month[:4]), int(month[5:7])
    return dt.date(y, m, calendar.monthrange(y, m)[1])


def following(month: str) -> str:
    y, m = int(month[:4]), int(month[5:7])
    return f"{y + m // 12:04d}-{m % 12 + 1:02d}"


def due_date(newest: str, lag_days: int) -> dt.date:
    """The date by which the month after `newest` (YYYY-MM) should be published."""
    return month_end(following(newest)) + dt.timedelta(days=lag_days)


def newest_months(panel: pl.DataFrame) -> dict[str, str]:
    """source_id -> the latest month with a non-null persons or households value on a row
    that is not a statewide row. `panel` needs source_id, month, measure, value and flags."""
    rows = (
        panel.filter(
            pl.col("value").is_not_null()
            & pl.col("measure").is_in(GATE_MEASURES)
            & ~pl.col("flags").list.contains("state_total").fill_null(False)
        )
        .group_by("source_id")
        .agg(pl.col("month").max())
    )
    return dict(rows.iter_rows())


def last_stored(log_path: Path) -> dict[str, dt.date]:
    """source_id -> the latest fetch date on which the archive stored a new file."""
    out: dict[str, dt.date] = {}
    with log_path.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            r = json.loads(line)
            if not r.get("stored"):
                continue
            d = dt.date.fromisoformat(r["fetch_date"])
            if r["source_id"] not in out or d > out[r["source_id"]]:
                out[r["source_id"]] = d
    return out


def check(
    as_of: dt.date,
    registry: dict[str, Source],
    panel: pl.DataFrame,
    stored: dict[str, dt.date],
    parsed: set[str],
) -> tuple[list[Status], list[ArchiveOnly]]:
    """Every panel source's status as of `as_of`, overdue first (most days first), then by due
    date; and the state sources the archive holds that have no parser. `parsed` is the set of
    `parse` command names (`snap_panel.commands.parse_commands`)."""
    newest = newest_months(panel)
    unknown = sorted(set(newest) - set(registry))
    if unknown:
        raise FreshnessError(f"panel sources not in the inventory: {', '.join(unknown)}")
    absent = sorted(s for s, src in registry.items() if src.level == "state" and s in parsed and s not in newest)
    if absent:
        raise FreshnessError(f"state sources with a parser and no persons or households in the panel: {', '.join(absent)}; rebuild the panel")
    missing = sorted(s for s in newest if registry[s].lag_days is None)
    if missing:
        raise FreshnessError(f"panel sources with no lag_days in the inventory: {', '.join(missing)}")
    statuses = []
    for sid, month in newest.items():
        due = due_date(month, registry[sid].lag_days)
        statuses.append(Status(sid, registry[sid].jurisdiction, month, due, (as_of - due).days))
    statuses.sort(key=lambda s: (not s.overdue, -s.days_overdue, s.due, s.source_id))
    archive_only = sorted(
        (
            ArchiveOnly(sid, registry[sid].jurisdiction, d)
            for sid, d in stored.items()
            if sid in registry and registry[sid].level == "state" and sid not in parsed
        ),
        key=lambda a: (a.last_stored, a.source_id),
    )
    return statuses, archive_only


PANEL_NOTE = "A month is counted once it is fetched, parsed, built and merged; a scheduled-fetch pull request not yet merged is not counted."


def render_text(as_of: dt.date, statuses: list[Status], archive_only: list[ArchiveOnly], built: str) -> str:
    lines = [f"as of {as_of.isoformat()}; {built}", PANEL_NOTE, ""]
    lines.append(f"{'source':18} {'jurisdiction':16} {'newest':8} {'next due':10}  status")
    for s in statuses:
        state = f"overdue {s.days_overdue} days" if s.overdue else f"due in {-s.days_overdue} days"
        lines.append(f"{s.source_id:18} {s.jurisdiction[:16]:16} {s.newest:8} {s.due.isoformat():10}  {state}")
    if archive_only:
        lines += ["", "archived with no parser (last new file stored):"]
        for a in archive_only:
            lines.append(f"{a.source_id:18} {a.jurisdiction[:16]:16} {a.last_stored.isoformat()}  ({(as_of - a.last_stored).days} days ago)")
    return "\n".join(lines) + "\n"


def render_markdown(as_of: dt.date, statuses: list[Status], archive_only: list[ArchiveOnly], built: str) -> str:
    """The body of the "Sources overdue" issue."""
    overdue = [s for s in statuses if s.overdue]
    out = [f"As of {as_of.isoformat()} (`snap-panel freshness`); {built}. {PANEL_NOTE}", ""]
    if overdue:
        out += ["| Source | Newest month | Next month due | Overdue |", "|---|---|---|---|"]
        out += [f"| {s.jurisdiction} (`{s.source_id}`) | {s.newest} | {s.due.isoformat()} | {s.days_overdue} days |" for s in overdue]
    else:
        out.append("No source is overdue.")
    if archive_only:
        out += ["", "Archived with no parser, so no month is read: "
                + "; ".join(f"{a.jurisdiction} (`{a.source_id}`), last new file {a.last_stored.isoformat()}" for a in archive_only) + "."]
    out += ["", "Each source's lag and its evidence: `docs/publication-lags.md`. The newest month is the latest with persons or households on a unit row."]
    return "\n".join(out) + "\n"


def built_from(panel_path: Path, record_path: Path) -> str:
    """Where the panel came from: the file's write time, and the last refresh from main when its
    record (data/site/built-from.json, written by scripts/refresh-site-data.sh) is on file. A
    manual build after a refresh leaves the record behind; the two times say so."""
    written = dt.datetime.fromtimestamp(panel_path.stat().st_mtime, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = f"panel written {written}"
    if record_path.exists():
        r = json.loads(record_path.read_text(encoding="utf-8"))
        out += f"; last refresh from main: commit {r.get('commit', '?')[:7]} at {r.get('built_at', '?')}"
    return out
