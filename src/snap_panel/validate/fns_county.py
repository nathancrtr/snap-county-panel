"""Two checks of FNA's county file (parse/fns_county_biannual.py), read as printed.

`state_sums` adds the project areas up by state and sets each sum beside FNA's own state file
(parse/fns_state_monthly.py). A state-month outside TOLERANCE_PCT has a wrong figure in one file
or the other; the sums do not say which.

`find_trades` looks for rows that print one another's figures, which leave every sum right. The
56 rows of RELABELED_ROWS came from a search that saw only trades between areas of quite different
size. Every trade confirmed so far comes of figures out of step with their rows, so this one tests
the ways that happens and nothing else, since a free search among counties of one size finds
chance matches by the hundred:

- the figures follow the areas in alphabetical order of name while the rows are in code order, or
  the other way around ("Mc" after "Ma", "St." or "Saint" after "Sh", La Paz's code last);
- two rows within NEIGHBORS of each other trade;
- each row of a run prints the row above it, or below.

An area's usual level is its median, on a log scale and net of the state's own movement, over the
NEAREST months it prints around the month tested, without the cells the parser already names as
defects. A trade is scored by how much likelier the figures are on the rows they would come from
than on their own, under a t distribution scaled by each area's own month-to-month movement. Each
measure is tested alone, because some trades are of the dollars only. `Search.unseen` counts the
trades that would score too low to be listed if they had happened: areas of about one size, which
no comparison with their own past can tell apart. The states' own counts can. Looked at once, on
2026-12-23, against the panel's counts of people and households from January 2023, they showed no
trade this search had missed.

What is listed is for a person to look at, beside the state's own counts where the panel has them.
Two areas whose codes FNA has swapped for good (Michigan's two Ingham units in July 2018) look the
same in the months before as a trade does.
"""

from __future__ import annotations

import re
import warnings
from collections import Counter
from dataclasses import dataclass, field

import numpy as np
import polars as pl

from snap_panel.parse.fns_county_biannual import MEASURES

SUM_MEASURES = ("persons", "households", "benefits_usd")
TOLERANCE_PCT = 2.0

NEAREST, FEWEST = 12, 3  # months an area's usual level is read from: at most, at least
SMALLEST = 30  # an area whose usual figure is under this is not tested
FLOOR = 0.04  # the least movement allowed an area, about 4 percent
FREEDOM = 3.0  # degrees of freedom of the t distribution
NEIGHBORS = 8  # how many rows apart two trading rows may be
LISTED = 12.0  # the least gain in log likelihood that is listed
FITS = 4.0  # the most an area's movement may be exceeded on the row a figure would come from


def state_sums(county: pl.DataFrame, state: pl.DataFrame) -> pl.DataFrame:
    """state_fips, name, month, measure, `areas` (the county file's sum), `state` (the state file's
    figure) and `ratio`, for every state-month both files give."""
    areas = (county.filter(pl.col("measure").is_in(SUM_MEASURES) & pl.col("value").is_not_null())
             .group_by("state_fips", "month", "measure").agg(pl.col("value").sum().alias("areas")))
    own = (state.filter((pl.col("level") != "region") & pl.col("state_fips").is_not_null() & (pl.col("value") > 0))
           .select("state_fips", "name", "month", "measure", pl.col("value").alias("state")))
    return (areas.join(own, on=["state_fips", "month", "measure"])
            .with_columns((pl.col("areas") / pl.col("state")).alias("ratio"))
            .select("state_fips", "name", "month", "measure", "areas", "state", "ratio").sort("measure", "month", "state_fips"))


def outside(sums: pl.DataFrame, tolerance_pct: float = TOLERANCE_PCT) -> pl.DataFrame:
    return sums.filter((100 * (pl.col("ratio") - 1)).abs() > tolerance_pct)


@dataclass
class Trade:
    state_fips: str
    month: str
    source: dict[tuple[str, str], tuple[str, str]]  # (code, name) of a row -> the area whose figure it seems to print
    gain: dict[str, float] = field(default_factory=dict)  # measure -> gain in log likelihood


@dataclass
class Search:
    trades: list[Trade]
    # Of the trades tested on persons, over every month, how many there were, and how many would not
    # be listed had they happened: "alphabetical" and "neighbors" (each row and the next).
    tested: Counter = field(default_factory=Counter)
    unseen: Counter = field(default_factory=Counter)


def _orders(name: str) -> tuple[str, ...]:
    """The names a list in alphabetical order might have been sorted by."""
    n = re.sub(r"^[A-Z]{2} (EBT|SSI|GRH) ", "", name).upper()
    return n, re.sub(r"^(SAINT|ST\.?) ", "SAINT ", n), re.sub(r"^(SAINT|ST\.?) ", "ST. ", n), re.sub(r"[^A-Z]", "", n)


def _cycles(order: list[int]) -> list[tuple[tuple[int, int], ...]]:
    seen, out = set(), []
    for i in range(len(order)):
        cycle = []
        while i not in seen:
            seen.add(i)
            cycle.append((i, order[i]))
            i = order[i]
        if len(cycle) > 1:
            out.append(tuple(cycle))
    return out


def _alphabetical(names: list[str]) -> set[tuple[tuple[int, int], ...]]:
    """The trades alphabetical order would make, as (row, the row its figure would come from) pairs."""
    out = set()
    for v in range(4):
        order = sorted(range(len(names)), key=lambda i: (_orders(names[i])[v], i))
        for o in (order, [int(i) for i in np.argsort(order)]):
            out.update(tuple(sorted(c)) for c in _cycles(o))
    return out


def _pairs(n: int, within: int) -> set[tuple[tuple[int, int], ...]]:
    return {((i, j), (j, i)) for i in range(n) for j in range(i + 1, min(n, i + within + 1))}


def _cost(z: np.ndarray) -> np.ndarray:
    return (FREEDOM + 1) / 2 * np.log1p(z * z / FREEDOM)


def _usual(levels: np.ndarray, at: int) -> tuple[np.ndarray, np.ndarray]:
    """Each area's usual level and movement, from the NEAREST other months it prints."""
    months = sorted((k for k in range(len(levels)) if k != at), key=lambda k: abs(k - at))
    near = levels[months].copy()
    near[np.cumsum(~np.isnan(near), axis=0) > NEAREST] = np.nan
    usual = np.nanmedian(near, axis=0)
    moves = np.maximum(FLOOR, 1.4826 * np.nanmedian(np.abs(near - usual), axis=0))
    usual[(~np.isnan(near)).sum(axis=0) < FEWEST] = np.nan
    return usual, moves


def _runs(ok: np.ndarray, gain: np.ndarray, step: int) -> tuple[tuple[int, int], ...]:
    """The run of three rows or more whose figures best fit the row `step` before each."""
    best, total, run, found = LISTED, 0.0, [], ()
    for i in range(len(ok)):
        j = i - step
        if not (0 <= j < len(ok)) or not np.isfinite(gain[i, j]):
            total, run = 0.0, []
            continue
        if total <= 0:
            total, run = 0.0, []
        total += gain[i, j]
        run.append((i, j))
        if total >= best and len(run) >= 3:
            best, found = total, tuple(run)
    return found


def find_trades(printed: pl.DataFrame, named: dict[tuple[str, str], frozenset[str]] | None = None) -> Search:
    """printed: the county file parsed with `as_printed`. named: (month, code) -> the measures the
    parser names as defects (`named_defects()`), left out of every area's usual level; the trades
    they are part of are listed all the same, and `unnamed` tells them from the rest."""
    named = named or {}
    months = sorted(printed["month"].unique())
    at = {t: k for k, t in enumerate(months)}
    out = Search([])
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="All-NaN slice|Mean of empty")
        for (state,), rows in printed.group_by("state_fips", maintain_order=True):
            _search_state(state, rows, months, at, named, out)
    return out


def _search_state(state: str, rows: pl.DataFrame, months: list[str], at: dict[str, int], named: dict, out: Search) -> None:
    areas = sorted(set(rows.select("fns_code", "fns_name").iter_rows()))
    if len(areas) < 3:
        return
    col = {a: i for i, a in enumerate(areas)}
    values = {m: np.full((len(months), len(areas)), np.nan) for m in MEASURES}
    clean = {m: np.full((len(months), len(areas)), np.nan) for m in MEASURES}
    there = np.zeros((len(months), len(areas)), dtype=bool)
    for code, name, month, measure, value in rows.select("fns_code", "fns_name", "month", "measure", "value").iter_rows():
        k, i = at[month], col[code, name]
        there[k, i] = True
        if value:
            values[measure][k, i] = np.log(value)
            if measure not in named.get((month, code), ()):
                clean[measure][k, i] = np.log(value)
    level = {}
    for m in MEASURES:
        # Two passes, so an area that leaves or enters does not move the state's level.
        level[m] = clean[m] - np.nanmedian(clean[m] - np.nanmedian(clean[m], axis=0), axis=1)[:, None]
    for k, month in enumerate(months):
        present = np.where(there[k])[0]
        alphabetical = _alphabetical([areas[i][1] for i in present])
        candidates = alphabetical | _pairs(len(present), NEIGHBORS)
        hits: list[tuple[float, str, tuple]] = []
        for m in MEASURES:
            usual, moves = (x[present] for x in _usual(level[m], k))
            y = values[m][k, present]
            ok = ~np.isnan(y) & (usual > np.log(SMALLEST))
            if ok.sum() < 3:
                continue
            y = y - np.median((y - usual)[ok])
            z = np.abs(y[:, None] - usual[None, :]) / moves[None, :]
            own = np.diag(_cost(z))
            gain = np.where(z <= FITS, own[:, None] - _cost(z), -np.inf)
            gain[~ok] = np.nan
            gain[:, ~ok] = np.nan
            found = []
            for trade in (*candidates, _runs(ok, gain, 1), _runs(ok, gain, -1)):
                total = sum(gain[i, j] for i, j in trade)
                if trade and total >= LISTED:  # false where a row is not tested
                    found.append((float(total), m, trade))
            taken: set[int] = set()
            for total, _, trade in sorted(found, key=lambda f: (-f[0], f[2])):
                if not taken & {i for i, _ in trade}:
                    taken |= {i for i, _ in trade}
                    hits.append((total, m, trade))
            if m == "persons":
                for kind, trades in (("alphabetical", alphabetical), ("neighbors", _pairs(len(present), 1))):
                    for trade in trades:
                        if all(ok[i] for i, _ in trade):  # each row as it would print another's usual figure
                            out.tested[kind] += 1
                            out.unseen[kind] += bool(sum(_cost(abs(usual[i] - usual[j]) / moves[i]) for i, j in trade) < LISTED)
        together: dict[tuple, Trade] = {}
        for total, m, trade in hits:
            t = together.setdefault(trade, Trade(state, month, {areas[present[i]]: areas[present[j]] for i, j in trade}))
            t.gain[m] = total
        out.trades += sorted(together.values(), key=lambda t: -max(t.gain.values()))


def unnamed(trades: list[Trade], named: dict[tuple[str, str], frozenset[str]]) -> list[Trade]:
    """The trades with two rows or more the parser does not name for a measure the trade shows in.
    One such row beside named ones is a run that reads a row too far."""
    def loose(t: Trade) -> int:
        return max(sum(m not in named.get((t.month, code), ()) for code, _ in t.source) for m in t.gain)
    return [t for t in trades if loose(t) >= 2]


def recovered(trades: list[Trade], rows: dict[str, dict[str, tuple[int, str]]]) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
    """Of RELABELED_ROWS, those a listed trade gives the named source for, and the rest."""
    right = {(t.month, code) for t in trades for (code, _), (source, _) in t.source.items()
             if rows.get(t.month, {}).get(code, (None, None))[1] == source}
    every = {(month, code) for month, by_code in rows.items() for code in by_code}
    return every & right, every - right
