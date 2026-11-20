"""Helpers shared by the command modules."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Callable

from snap_panel.fetch.archive import read_log
from snap_panel.parse.common import ParseError
from snap_panel.paths import RAW_DIR


def with_vintage(p: argparse.ArgumentParser) -> argparse.ArgumentParser:
    p.add_argument("--vintage", help="fetch date YYYY-MM-DD; default latest")
    p.add_argument("--allow-fewer", action="store_true",
                   help="read a vintage that logged fewer files than the one before it (the source dropped files); refused otherwise")
    return p


def stored_date(rec) -> str:
    """The vintage a row carries: the date that names the directory of the archived copy the row
    was read from (data/raw/<source_id>/<date>/...), which is what the page's
    dictionary defines. A refetch that found the same bytes logs a line with that day's
    `fetch_date` and `stored: false`, pointing at the earlier copy; stamping `fetch_date` from
    such a line would name a directory that does not hold the file. A path outside the archive
    layout keeps the log line's date."""
    parts = (rec.path or "").split("/")
    if len(parts) >= 5 and parts[:2] == ["data", "raw"] and re.fullmatch(r"\d{4}-\d{2}-\d{2}", parts[3]):
        return parts[3]
    return rec.fetch_date


def latest_file(source_id: str, vintage: str | None, suffix: str | None = None):
    log = read_log(RAW_DIR / "fetch_log.jsonl")
    c = [r for r in log if r.source_id == source_id and r.path and (suffix is None or r.path.endswith(suffix)) and (vintage is None or r.fetch_date == vintage)]
    return c[-1] if c else None


class IncompleteVintageError(ParseError):
    """The chosen fetch date logged fewer of a source's files than the fetch before it."""


def files_in_vintage(source_id: str, fetch_date: str, suffix: str | tuple[str, ...], *, allow_fewer: bool = False,
                     keep: Callable[[object], bool] | None = None, log_path: Path | None = None) -> dict:
    """url -> record for every file one fetch logged; unchanged files point at the earlier vintage's copy.

    A fetch that stops partway (a 503 on the fourth file) leaves a shorter list under its date,
    and nothing else says the run was cut short: the log has no run marker, and a parser given
    three months would write three months with exit 0. So a vintage is refused when it logged fewer distinct URLs (same source, same
    suffix, after `keep`) than the largest earlier vintage did, unless `allow_fewer` says the
    source dropped files on purpose. Every earlier vintage, not only the last: a refused fetch
    that nobody reran would otherwise become the baseline for the next short one. Counts, not
    URL sets: FNA names its three latest-month workbooks anew each month. `keep` narrows every
    vintage to the files the caller reads, so a fetch option that archived extra pages one week
    (Illinois's office locator) does not count. A source's first vintage has nothing to compare
    with."""
    log = read_log(log_path or RAW_DIR / "fetch_log.jsonl")
    ok = lambda r: r.source_id == source_id and r.path and r.path.endswith(suffix) and (keep is None or keep(r))  # noqa: E731
    recs = [r for r in log if ok(r)]
    chosen = {r.url: r for r in recs if r.fetch_date == fetch_date}
    earlier: dict[str, set[str]] = {}
    for r in recs:
        if r.fetch_date < fetch_date:
            earlier.setdefault(r.fetch_date, set()).add(r.url)
    if earlier and not allow_fewer:
        largest = max(earlier, key=lambda d: (len(earlier[d]), d))
        before = earlier[largest]
        if len(chosen) < len(before):
            gone = sorted(before - set(chosen))
            shown = ", ".join(Path(m).name or m for m in gone[:5]) + (" ..." if len(gone) > 5 else "")
            raise IncompleteVintageError(
                f"{source_id}: the fetch of {fetch_date} logged {len(chosen)} file(s) where {largest} logged "
                f"{len(before)} (not in it: {shown}); the fetch may have stopped partway. Refetch, or pass "
                f"--allow-fewer if the source dropped them.")
    return chosen


def print_records(records) -> None:
    for rec in records:
        print(f"{rec.status} {rec.source_id:24} {rec.bytes:>10} {rec.sha256[:12]} {rec.path} {'stored' if rec.stored else 'unchanged'}")


def report(source_id: str, rows) -> int:
    from snap_panel.parse.common import check_unique, to_dataframe, write_interim

    check_unique(rows)
    out = write_interim(source_id, rows)
    df = to_dataframe(rows)
    print(f"{df.height} rows, {df['month'].n_unique()} months {df['month'].min()}..{df['month'].max()}, {df['source_unit_id'].n_unique()} units -> {out}")
    return 0
