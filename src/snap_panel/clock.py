"""The ABAWD time limit's clock: when a lost waiver could first close a case.

A person subject to the time limit gets three countable months of benefits
without meeting the work requirement in a 36-month period; a case can close
in the month after the third. FNA's memo of 2025-11-13 (Benefit Issuance and
the Continuing Appropriations ... Act, 2026)
told every state "to not issue countable months for time limited
participants for November 2025" and to resume counting in December, so
November 2025 is skipped (`NOT_COUNTABLE`).

`waiver_ends` reads the waiver table (`data/interim/abawd_waivers.parquet`,
`docs/abawd/README.md`) for each state whose counties lost a waiver inside a
window: a county-equivalent covered in the baseline month and not in the
end month is lost, and the state's waiver end is the end date shared by the
most of its lost counties (the later date on a tie).

The clock months date the waiver-loss channel only. The people OBBBA's
section 10102 newly brought under the time limit (ages 55 to 64, parents of
children 14 and older, and those the homeless, veteran and foster-youth
exceptions used to cover) start counting when the state screens them, at
application or recertification, so their clock has no single month.
"""

from __future__ import annotations

import polars as pl

CLOCK_MONTHS = 3  # countable months before a case can close
NOT_COUNTABLE = ("2025-11",)  # FNA, 2025-11-13
COVERED = ("statewide", "partial_covered")
# A lost waiver's clock starts no earlier than these months, where the state's own letter says so
# (decided 2026-10-29). California, ACL 25-93: "no countable months may be assigned ... prior to
# June 1, 2026". DC: "DC uses a fixed 36-month clock that has the same start date, June 1, 2026".
# The dates other states give for applying OBBBA's wider rules are not floors: they date the
# widening, and where a waiver ended in September 2025 (Colorado, Delaware, South Dakota,
# Wisconsin) the time limit to 54 applied from October under the old law.
# Keyed by state FIPS. The page (`site/data.py`) reads it.
LOST_FLOOR = {"06": "2026-06", "11": "2026-06"}


def next_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:7])
    return f"{y + m // 12:04d}-{m % 12 + 1:02d}"


def clock_month(waiver_end: str, floor: str | None = None) -> str:
    """The first month a case can close when a waiver ends on `waiver_end`
    (YYYY-MM-DD): the month after the third countable month that follows.
    With a `floor` (YYYY-MM, the state's own first countable month, `LOST_FLOOR`),
    no month before it counts."""
    month, counted = waiver_end[:7], 0
    while counted < CLOCK_MONTHS:
        month = next_month(month)
        if month not in NOT_COUNTABLE and (floor is None or month >= floor):
            counted += 1
    return next_month(month)


def on_the_clock(exposed: list[str], floor: str | None = None) -> int:
    """Of the months a unit had no waiver (YYYY-MM, any order), how many came
    after its third countable one: the months a time limit could close a case.
    With a `floor` (YYYY-MM, the state's own first countable month, `LOST_FLOOR`),
    no month before it counts, as in `clock_month`."""
    counted, after = 0, 0
    for month in sorted(exposed):
        if counted >= CLOCK_MONTHS:
            after += 1
        elif month not in NOT_COUNTABLE and (floor is None or month >= floor):
            counted += 1
    return after


def covered_in(waivers: pl.DataFrame, month: str) -> pl.DataFrame:
    """County rows (state_fips, county_fips, covered, waiver_end) for the quarter
    holding `month`, `covered` when the row's status covers the county and its
    dates hold the month (a covered row with no dates covers its quarter).

    A row gives the county's status on its quarter's first day, so a waiver that
    begins or is renewed later in the quarter is first on the next quarter's row,
    if it still runs on that quarter's first day. (One in the table does not, and is
    missed: the District of Columbia's of December 2024.)
    A county its own row does not cover is therefore covered, with that waiver's
    end, when the next quarter's row covers it and prints dates that hold the month.
    The waiver need not start inside the quarter: seven California counties lost the
    statewide waiver on 2026-01-31 and hold one dated from 2025-11-01, first on the
    row of 2026-04. For a month in the table's last quarter there is no next row to read."""
    y, m = int(month[:4]), int(month[5:7])
    first = (m - 1) // 3 * 3 + 1
    quarter_start = f"{y:04d}-{first:02d}"
    next_quarter = f"{y + first // 10:04d}-{(first + 2) % 12 + 1:02d}"

    def in_quarter(quarter: str) -> pl.DataFrame:
        return waivers.filter(pl.col("county_fips").is_not_null() & (pl.col("quarter_start") == quarter))

    rows = in_quarter(quarter_start)
    if rows.is_empty():
        raise ValueError(f"the waiver table has no quarter holding {month}")
    status = pl.col("waiver_status").is_in(COVERED)
    starts = pl.col("waiver_start").cast(pl.Date).dt.strftime("%Y-%m") <= month
    ends = pl.col("waiver_end").cast(pl.Date).dt.strftime("%Y-%m") >= month
    later = in_quarter(next_quarter).filter(status & starts & ends).select("county_fips", later_end=pl.col("waiver_end").cast(pl.Date))
    own = status & (pl.col("waiver_start").is_null() | starts) & (pl.col("waiver_end").is_null() | ends)
    return rows.with_columns(own=own).join(later, on="county_fips", how="left", maintain_order="left").select(
        "state_fips", "county_fips",
        covered=pl.col("own") | pl.col("later_end").is_not_null(),
        waiver_end=pl.when(~pl.col("own") & pl.col("later_end").is_not_null()).then(pl.col("later_end")).otherwise(pl.col("waiver_end").cast(pl.Date)),
    )


def waiver_ends(waivers: pl.DataFrame, baseline: str, end: str) -> dict[str, str]:
    """state FIPS -> the end date (YYYY-MM-DD) of the waiver its lost counties
    held, for every state with a county covered in `baseline` and not in `end`."""
    before = covered_in(waivers, baseline).filter("covered")
    after = covered_in(waivers, end).filter(~pl.col("covered")).select("county_fips")
    lost = before.join(after, on="county_fips", how="inner").filter(pl.col("waiver_end").is_not_null())
    counts = lost.group_by("state_fips", "waiver_end").agg(n=pl.len()).sort(["state_fips", "n", "waiver_end"], descending=[False, True, True])
    return {r["state_fips"]: r["waiver_end"].isoformat() for r in counts.unique("state_fips", keep="first", maintain_order=True).iter_rows(named=True)}


def clock_months(waivers: pl.DataFrame, baseline: str, end: str, floors: dict[str, str] | None = None) -> tuple[dict[str, str], dict[str, str]]:
    """(state -> waiver end date, state -> clock month) for the window. `floors` is
    state -> the first countable month where the state's own letter sets one
    (default `LOST_FLOOR`, which the page and the forecast read too)."""
    floors = LOST_FLOOR if floors is None else floors
    ends = waiver_ends(waivers, baseline, end)
    return ends, {s: clock_month(e, floors.get(s)) for s, e in ends.items()}
