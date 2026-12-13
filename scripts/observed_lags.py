"""How long each panel source has taken to publish its recent months, as the archive dates them.

    uv run python scripts/observed_lags.py [--months 12]

For each source in the built panel, and for each archived file, the file's newest month is taken
as the month the file published. The month's posting is dated by the earlier of the file's
`Last-Modified` header and the first fetch that stored it, both from data/raw/fetch_log.jsonl,
and the lag is the days from the month's end to that date. A month published by several files
takes the smallest lag. The last `--months` months are printed for each source.

This is the evidence for the inventory's `lag_days` (docs/publication-lags.md), and it is
evidence, not the value. It reads high in three cases that only a person can tell apart:
months already published before the archive started for a source, which are dated by the first
fetch; files re-saved long after they were posted (Alabama, Mississippi, Missouri and Virginia
have re-saved old files), whose Last-Modified is the re-save; and a source the panel reads
only from its newest copy, so every month carries that copy's date. The newest few months,
fetched since archiving began, are the ones that count.
"""

from __future__ import annotations

import argparse
import calendar
import datetime as dt
import email.utils
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]


def month_end(month: str) -> dt.date:
    y, m = int(month[:4]), int(month[5:7])
    return dt.date(y, m, calendar.monthrange(y, m)[1])


def posting_dates(log_path: Path) -> dict[str, dt.date]:
    """sha256 -> the earlier of its Last-Modified and the first fetch that stored it."""
    out: dict[str, dt.date] = {}
    with log_path.open(encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if not r.get("stored"):
                continue
            d = dt.date.fromisoformat(r["fetch_date"])
            if r.get("last_modified"):
                try:
                    d = min(d, email.utils.parsedate_to_datetime(r["last_modified"]).date())
                except (TypeError, ValueError):
                    pass
            if r["sha256"] not in out or d < out[r["sha256"]]:
                out[r["sha256"]] = d
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--months", type=int, default=12, help="the most recent months to print for each source")
    args = ap.parse_args(argv)
    panel_path, log_path = ROOT / "data" / "panel" / "panel.parquet", ROOT / "data" / "raw" / "fetch_log.jsonl"
    for p in (panel_path, log_path):
        if not p.exists():
            print(f"{p} is missing", file=sys.stderr)
            return 1
    posted = posting_dates(log_path)
    files = (
        pl.read_parquet(panel_path, columns=["source_id", "month", "value", "raw_sha256"])
        .filter(pl.col("value").is_not_null())
        .group_by("source_id", "raw_sha256")
        .agg(pl.col("month").max())
    )
    lags: dict[str, dict[str, int]] = {}
    for sid, sha, month in files.iter_rows():
        if sha not in posted:
            continue
        lag = (posted[sha] - month_end(month)).days
        by_month = lags.setdefault(sid, {})
        by_month[month] = min(lag, by_month.get(month, lag))
    for sid in sorted(lags):
        recent = sorted(lags[sid].items())[-args.months :]
        print(f"{sid:18} " + " ".join(f"{m}:{lag}" for m, lag in recent))
    return 0


if __name__ == "__main__":
    sys.exit(main())
