"""The page's numbers (docs/site/data.md): every value the
page draws or prints, computed here from the panel, so the page computes
nothing but pixel positions. Pure: `Inputs` in, plain dicts out, and `dumps`
writes them with sorted keys and floats rounded to six places, so unchanged
inputs give identical bytes.

Changes are cumulative percent changes, 100 * (value / base - 1). Units are
read from the panel; a state's `state_total` row is not a unit and is never
summed.

One rule for every change. The files refuse a change wherever the page
does: `pages.change_or_reason`, the function the pages' own changes come
from, gives every change in national.json, a state's file and a unit's
file. The page's rule is `pages.py`'s (*A
change*): a dash where either month has no complete count or is a one-month
event (`periods.BAD_END_FLAGS`: the shutdown month, a late issuance, an
unexplained spike, a disaster period), or where a series break falls
between the two. There the change is null, and `change_reason`
(`state_change_reason` for a state's own, `fns_change_reason` for FNA's)
says why in the page's words. A unit file's copies of its state's change
and the country's carry no reason of their own; `dictionary.json` says
where each one's is.

Usable months. A state month is usable for a
measure when none of its unit rows carries `partial_month` or
`before_series_break`, not every one is `not_reported`, and their sum is not
null; a month that passes all but the break test is complete, and only a
complete month carries a ratio to FNA. `usable` governs drawing; a
`partial_month` month has no state value at all, since its sum is of the
units present. A unit's month is usable when its own row is, whether or not
its state's month is complete (`_unit_month_usable`). An FNA month is usable
when its value is not null.

A unit's `persons_base`, `rate_base` and `small` are at its state's segment
base (`base_month`), July 2025 wherever the current segment has it.

Segments. A source with a series break (`panel.SERIES_BREAKS`) is cut at it:
`before_series_break` months are never usable; `after_series_break` months
are a new series, usable within it and drawn from their own first usable
month; every other month is in `series`, drawn from July 2025
(`panel.BASELINE_MONTH`) when that month is usable and otherwise from the
first usable month after it (Oregon's series starts in August 2025). Every
month's change is from the base of its own segment, so the page can draw
each segment without rebasing anything. FNA and the national path are
always from July 2025.

The headline is about the segment holding the state's latest usable month:
its `latest_month` is the latest month in that segment where the state and
FNA are both usable and neither carries a HEADLINE_SKIP_FLAGS flag, and the
two changes are printed only when the segment's base is July 2025. A state
whose current series starts after a break (Alabama), and one whose series
starts after July 2025 (Oregon), carry `baseline_is_2025_07: false` and no
change; the baseline is never moved otherwise.

Unit files carry the rows of PAGE_MEASURES only; the other measures are in
the panel Parquet the page links.

A unit carries its own flags only (decided 2026-10-23). The panel stamps a
reconciliation flag (`fns_gap`, `fns_partial`, ...) on every unit row of a state
month, but it describes the state's series against FNA's, not the unit: a flag
whose dictionary channel is `pair` is dropped from every unit record and unit
row, and stays in the state's series and headline.

The restructured pages (decided 2026-12-03). Beside all of the above, which
the current page reads and which is unchanged, a state file carries `page`
and `flows`, a unit file `page`, national.json `home`, and a full build
writes notes.json: every count, change and sentence the pages in
docs/site/design.md show. `site/pages.py` holds their rules and
`site/words.py` their words; this module hands them the series and unit rows
it has built, so no figure is summed twice.

Combined features. A geo feature with `combined: true` (Illinois's two office
pairs sharing a county) draws several units as one polygon; the state file
carries one `combined` record per such feature, the units' persons summed at
the headline's base and latest months and the change and deviation from the
sums, for the map to shade by. The units stay apart in `units`.
"""

from __future__ import annotations

import datetime

import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Collection

import polars as pl

from snap_panel.clock import LOST_FLOOR, clock_month
from snap_panel.periods import BAD_END_FLAGS, PRE_MONTHS, STEP_FROM, STEP_TO
from snap_panel.units import members_table, unit_population
from snap_panel.crosswalk.cities import City
from snap_panel.crosswalk.states import STATE_FIPS
from snap_panel.panel import BASELINE_MONTH, PERIOD_FLAGS
from snap_panel.site.dictionary import CHANNELS, COLUMNS, FIELDS, FLAGS, measure_gloss
from snap_panel.site import pages
from snap_panel.site.finder import build_finder
from snap_panel.site.fna_county import FnaCounties, FnaCountyError, county_checks
from snap_panel.site.mechanism import MechanismError, build_mechanism, value_keys
from snap_panel.site.screens import state_screen, unit_screen
from snap_panel.site.words import DISPLAY_NAMES, MEASURE_WORDS, NAME_HISTORY, WordsError, check_words, date_name, flag_phrase, page_name

FNS = "fns_state_monthly"
STATE_TOTAL = "state_total"
# The measures the page draws (docs/site/design.md), each where the source has it:
# the state files' series and the unit files' rows. Everything else is in the Parquet download.
PAGE_MEASURES = ("persons", "households", "persons_adults", "persons_children")
# A month carrying one of these in the state's series or FNA's is never the headline's latest
# month (decided 2026-10-23).
HEADLINE_SKIP_FLAGS = BAD_END_FLAGS
FNS_MEASURES = ("persons", "households")  # the measures FNA publishes beside the state's
SMALL_PERSONS = 500  # a unit under this many persons at the base is marked `small`
POPULATION_YEAR = int(BASELINE_MONTH[:4])
AXIS_START = PRE_MONTHS[0]  # the page's axis starts in January 2025
# A unit's month is out of its path when its own row carries one of these.
UNIT_UNUSABLE = ("partial_month", "before_series_break", "not_reported", "suppressed")
BEFORE, SERIES, AFTER = "before_series_break", "series", "after_series_break"
NAME_OF = {fips: name for name, fips in STATE_FIPS.items()}
PAIR_FLAGS = frozenset(f for f, (channel, _) in FLAGS.items() if channel == "pair")
# Panel sources the page leaves out, by name, each with the reason `site data` prints (decided
# 2026-12-03). The headline, the strip, the map, each unit's share of residents and the
# known-issues section are all of persons, and Georgia's source has no count of persons
# (docs/sources/ga.md): its rows are in panel.parquet, the download, and it has no state file,
# unit files, search entries or link from the tile grid. Named, never detected: any other source
# without persons rows still stops the build in `build_state`.
NO_PAGE = {"ga": "its source has no count of persons"}


class SiteDataError(ValueError):
    pass


@dataclass(frozen=True)
class Inputs:
    panel: pl.DataFrame  # panel.SCHEMA
    reconciliation: dict[str, pl.DataFrame]  # source_id -> reconcile.Reconciliation.table
    state_fips: dict[str, str]  # source_id -> state FIPS, every state source in the panel that the page carries
    unit_names: dict[str, str | None]  # source_unit_id -> name as the source prints it
    popest: pl.DataFrame  # census_popest_county: county_fips, year, measure, value
    members: dict[str, tuple[str, ...]]  # crosswalk.members.unit_members()
    notes: dict[str, dict]  # docs/site/state-notes.yaml: source_id -> checked, source, ratio, series
    county_names: dict[str, str]  # county_fips -> name as Census prints it (crosswalk.counties.load_counties)
    combined: dict[str, list[dict]]  # source_id -> its geo features with `combined: true`: units, name, member_county_fips
    archive_paths: dict[str, list[str]]  # raw_sha256 -> repo-relative paths the fetch log stores it under
    built_from: dict
    # The interim mechanism tables a panel reads (site/mechanism.py; North Carolina's timeliness): name -> frame.
    mechanism_tables: dict[str, pl.DataFrame] = field(default_factory=dict)
    # state FIPS -> the end date of the waiver its counties lost in the headline window
    # (clock.waiver_ends over data/interim/abawd_waivers.parquet).
    waiver_ends: dict[str, str] = field(default_factory=dict)
    # docs/site/known-issues.yaml's `general` entries, each with id, title and text.
    known_issues: list[dict] = field(default_factory=list)
    # docs/site/known-issues.yaml's `notes` entries: the notes page's notes for every state.
    notes_general: list[dict] = field(default_factory=list)
    # source_id -> one {"url", "fetched_at", "fetch_date", "path", "stored"} per line of the fetch
    # log, for the day each archived file was fetched (and captured, where it is a Wayback
    # Machine capture) and the notes page's sentence on when a state's files were fetched.
    fetches: dict[str, list[dict]] = field(default_factory=dict)
    # The panel's state sources left out of `state_fips` and everything built from it: source_id ->
    # the reason (`no_page`).
    no_page: dict[str, str] = field(default_factory=dict)
    # For the home page's finder (site/finder.py): the Census's cities, docs/site/finder.yaml and
    # the outlines of `site geo`'s us-places.json. None where a test builds a site without one.
    cities: list[City] | None = None
    finder: dict | None = None
    outlines: dict[str, dict] = field(default_factory=dict)
    # FNA's county file as parsed (data/interim/fns_county_biannual.parquet), for each place's
    # count beside FNA's (site/fna_county.py). None where a test builds a site without one.
    fna_county: pl.DataFrame | None = None
    # docs/site/source-example.json, the report *Where the numbers come from* shows
    # (scripts/source_example.py). None where a test builds a site without one.
    source_example: dict | None = None


def no_page(panel: pl.DataFrame, sources: list[str]) -> dict[str, str]:
    """The sources among `sources` that NO_PAGE names, each with its reason. One of them that has
    a persons row in the panel is refused: its entry is out of date, and the source should get its
    page."""
    out = {}
    for st in sources:
        if st not in NO_PAGE:
            continue
        if panel.filter((pl.col("source_id") == st) & (pl.col("measure") == "persons")).height:
            raise SiteDataError(f"[{st}] is left off the page because {NO_PAGE[st]}, and the panel has persons rows for it; "
                                f"take it out of site/data.py NO_PAGE")
        out[st] = NO_PAGE[st]
    return out


def own_flags(flags: list[str]) -> list[str]:
    """A unit row's flags without the state-pair ones, sorted."""
    return sorted(f for f in flags if f not in PAIR_FLAGS)


def pct(value: int | None, base: int | None) -> float | None:
    if value is None or base is None or base == 0:
        return None
    return 100.0 * (value / base - 1.0)


def ratio(a: int | None, b: int | None) -> float | None:
    if a is None or b is None or b == 0:
        return None
    return a / b


def _round(obj: Any) -> Any:
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise SiteDataError(f"not a finite number: {obj}")
        return round(obj, 6)
    if isinstance(obj, dict):
        return {k: _round(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_round(v) for v in obj]
    return obj


def dumps(obj: Any) -> str:
    """The bytes a file holds: sorted keys, floats to six places, compact, one trailing newline."""
    return json.dumps(_round(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n"


def built_from_block(panel: pl.DataFrame, panel_sha256: str, fns_data_as_of: str | None, notes: dict[str, dict]) -> dict:
    """`sources` is source_id -> the vintages its panel rows carry (one for most;
    Indiana, South Dakota and Texas carry several)."""
    vintages = panel.group_by("source_id").agg(pl.col("vintage").drop_nulls().unique().sort())
    return {
        "panel_sha256": panel_sha256,
        "sources": {sid: v for sid, v in vintages.sort("source_id").iter_rows()},
        "fns_data_as_of": fns_data_as_of,
        "notes_checked": {st: str(n["checked"]) for st, n in sorted(notes.items())},
    }


def citation_block(cff: dict, built_from: dict | None = None, today: datetime.date | None = None) -> dict:
    """The how-to-cite line every page's footer prints, from CITATION.cff, so the DOI
    appears on the page once it is added there. `text` is author(s), year of release,
    title, version, then the DOI link where one exists, else the repository.

    Until the first release, CITATION.cff carries no `version` or `date-released`
    (the release PR adds them; `scripts/release.sh` refuses to run without them), and
    the line says "Unreleased, build <hash>" with the year of the build, so nobody
    cites a version nothing resolves to."""
    authors = cff.get("authors") or []
    names = [f"{a['family-names']}, {a['given-names']}" if i == 0 else f"{a['given-names']} {a['family-names']}"
             for i, a in enumerate(authors)]
    who = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    doi = cff.get("doi")
    url = f"https://doi.org/{doi}" if doi else cff["repository-code"]
    version = cff.get("version")
    if version is not None:
        year = str(cff["date-released"])[:4]
        edition = f"Version {version}"
    else:
        year = str((today or datetime.date.today()).year)
        sha = (built_from or {}).get("panel_sha256") or ""
        edition = f"Unreleased, build {sha[:12]}" if sha else "Unreleased"
    text = f"{who}. {year}. {cff['title']}. {edition}. {url}"
    return {"text": text, "url": url, "doi": doi, "version": None if version is None else str(version)}


# The licenses CITATION.cff lists, as the footer names them.
LICENSE_NAMES = {"CC-BY-4.0": ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"), "MIT": ("the MIT License", None)}


def license_block(cff: dict) -> dict:
    """The license sentence every page's footer prints, and the link in it: the data and
    the documentation under CC BY 4.0, the code under the MIT License, as CITATION.cff lists
    them. A license listed there that the sentence does not name stops the build, so the
    footer cannot go on saying less than the file."""
    listed = set(cff.get("license") or [])
    if listed != set(LICENSE_NAMES):
        raise SiteDataError(f"CITATION.cff lists the licenses {sorted(listed)} and the footer's sentence names {sorted(LICENSE_NAMES)}")
    name, url = LICENSE_NAMES["CC-BY-4.0"]
    text = (f"The data and the documentation are under {name}, free to use for anything with attribution. "
            f"The code is under {LICENSE_NAMES['MIT'][0]}, and the archived state files are as the agencies published them.")
    return {"text": text, "link": name, "url": url}


def axis(panel: pl.DataFrame) -> dict:
    """The x axis every chart shares: January 2025 to the latest month any persons series holds a value."""
    end = panel.filter((pl.col("measure") == "persons") & pl.col("value").is_not_null())["month"].max()
    return {"start": AXIS_START, "end": end, "baseline": BASELINE_MONTH,
            "band": {"from": STEP_FROM, "to": STEP_TO, "flag": PERIOD_FLAGS["2025-11"]}}


# --- the dictionary -----------------------------------------------------------


def build_dictionary(panel: pl.DataFrame) -> dict:
    """Every column, measure and flag the panel uses, glossed. Raises on any without an entry."""
    flags = sorted(panel["flags"].explode(empty_as_null=True).drop_nulls().unique().to_list())
    measures = sorted(panel["measure"].unique().to_list())
    unglossed = [f for f in flags if f not in FLAGS]
    if unglossed:
        raise SiteDataError(f"flags with no entry in site/dictionary.py: {unglossed}")
    missing = [m for m in measures if measure_gloss(m) is None]
    if missing:
        raise SiteDataError(f"measures with no entry in site/dictionary.py: {missing}")
    # A mechanism panel's value is a panel measure or a field glossed in FIELDS.
    unglossed_values = sorted(k for k in value_keys() if measure_gloss(k) is None and k not in FIELDS)
    if unglossed_values:
        raise SiteDataError(f"mechanism values with no entry in site/dictionary.py: {unglossed_values}")
    bad = sorted({c for c, _ in FLAGS.values()} - set(CHANNELS))
    if bad:
        raise SiteDataError(f"unknown channels in site/dictionary.py: {bad}")
    unglossed_columns = [c for c in panel.columns if c not in COLUMNS]
    if unglossed_columns:
        raise SiteDataError(f"panel columns with no entry in site/dictionary.py: {unglossed_columns}")
    return {
        "columns": {c: COLUMNS[c] for c in panel.columns},
        "measures": {m: measure_gloss(m) for m in measures},
        "flags": {f: {"channel": FLAGS[f][0], "gloss": FLAGS[f][1]} for f in flags},
        "channels": list(CHANNELS),
        "page_measures": list(PAGE_MEASURES),
        "fields": dict(FIELDS),
    }


# --- the national level ---------------------------------------------------------


def _status(flags: list[str]) -> str | None:
    if "fns_preliminary" in flags:
        return "preliminary"
    if "fns_initial" in flags:
        return "initial"
    return None


def build_national(inp: Inputs) -> dict:
    fns = inp.panel.filter((pl.col("source_id") == FNS) & (pl.col("measure") == "persons"))
    jurisdictions = sorted(fns["state_fips"].unique().to_list())
    if jurisdictions != sorted(STATE_FIPS.values()):
        raise SiteDataError(f"FNA persons rows cover {len(jurisdictions)} jurisdictions, not the 51: {sorted(set(STATE_FIPS.values()) ^ set(jurisdictions))}")
    months = sorted(fns["month"].unique().to_list())
    cell = {(r["state_fips"], r["month"]): (r["value"], sorted(r["flags"])) for r in fns.iter_rows(named=True)}

    totals: dict[str, int | None] = {}
    for m in months:
        vals = [cell.get((s, m), (None, []))[0] for s in jurisdictions]
        totals[m] = None if any(v is None for v in vals) else sum(vals)
    # Every change is the page's rule for one (`pages.change_or_reason`): null, with the reason,
    # where either month has no count or is a one-month event. The country's month carries every
    # flag any jurisdiction's does, as the page's own rows for it do (`pages.national_rows`).
    flags_of = {m: frozenset(f for s in jurisdictions for f in cell.get((s, m), (None, []))[1]) for m in months}
    whole = {m: pages.Row(totals[m], flags_of[m], SERIES, totals[m] is not None) for m in months}
    path = []
    for m in months:
        change, why = pages.change_or_reason(whole, BASELINE_MONTH, m)
        path.append({"month": m, "persons": totals[m], "change_pct": change, "change_reason": why,
                     "preliminary": "fns_preliminary" in flags_of[m], "initial": "fns_initial" in flags_of[m]})

    panel_source = {fips: sid for sid, fips in inp.state_fips.items()}
    records = []
    for s in jurisdictions:
        own = {m: pages.Row(v, frozenset(f), SERIES, v is not None) for m in months for v, f in (cell.get((s, m), (None, [])),)}
        rows = []
        for m in months:
            v, f = cell.get((s, m), (None, []))
            change, why = pages.change_or_reason(own, BASELINE_MONTH, m)
            rows.append({"month": m, "persons": v, "flags": f, "change_pct": change, "change_reason": why, "usable": v is not None})
        usable = [r for r in rows if r["usable"]]
        latest = usable[-1] if usable else None
        records.append({
            "state_fips": s,
            "name": NAME_OF[s],
            "months": rows,
            "latest_month": latest["month"] if latest else None,
            "change_pct": latest["change_pct"] if latest else None,
            "latest_status": _status(latest["flags"]) if latest else None,
            "has_panel_series": s in panel_source,
            "panel_source_id": panel_source.get(s),
        })
    return {"axis": axis(inp.panel), "path": path, "jurisdictions": records, "built_from": inp.built_from}


def national_change(national: dict) -> dict[str, float | None]:
    return {r["month"]: r["change_pct"] for r in national["path"]}


# --- a state ------------------------------------------------------------------------


@dataclass
class _Month:
    value: int | None
    flags: list[str]
    segment: str
    complete: bool  # every unit present: the sum is a whole-state figure and can be compared with FNA
    usable: bool  # complete and comparable with its segment's base


def _state_months(units: pl.DataFrame, measure: str) -> dict[str, _Month]:
    """month -> the state's own value (the sum of its units), the union of their flags (less a
    placeholder's not_reported when the figure is whole), segment and usability."""
    rows = units.filter(pl.col("measure") == measure)
    if rows.height == 0:
        return {}
    # A unit's placeholder months are the ones before it first reports (Illinois's specialty
    # office before July 2025, written null so the grid is whole): their not_reported says
    # nothing about the state's figure. A not_reported row after a unit's first reported month
    # is a gap in the figure (North Carolina's blank caseload cell, Colorado's, Louisiana's),
    # and the state month keeps the flag.
    first = rows.filter(pl.col("value").is_not_null()).group_by("source_unit_id").agg(first_reported=pl.col("month").min())
    rows = rows.join(first, on="source_unit_id", how="left").with_columns(
        gap=pl.col("flags").list.contains("not_reported") & pl.col("first_reported").is_not_null() & (pl.col("month") > pl.col("first_reported")))
    agg = rows.group_by("month").agg(
        value=pl.col("value").sum(),
        nulls=pl.col("value").null_count(),
        n=pl.len(),
        not_reported=pl.col("flags").list.contains("not_reported").sum(),
        gaps=pl.col("gap").sum(),
        flags=pl.col("flags").explode(empty_as_null=True).drop_nulls().unique().sort(),
    )
    out = {}
    for r in agg.sort("month").iter_rows(named=True):
        flags = r["flags"] or []
        value = None if r["nulls"] == r["n"] else r["value"]  # polars sums a column of nulls to 0
        segment = BEFORE if BEFORE in flags else AFTER if AFTER in flags else SERIES
        complete = value is not None and "partial_month" not in flags and r["not_reported"] < r["n"]
        if complete and r["gaps"] == 0:
            flags = [f for f in flags if f != "not_reported"]
        out[r["month"]] = _Month(value, flags, segment, complete, complete and segment != BEFORE)
    return out


def _state_rows(months: dict[str, _Month], unfiled: Collection[str] = frozenset()) -> dict[str, pages.Row]:
    """A state's months as the rows the page's rule for a change reads (`pages.change`). A
    partial month's sum is of the units present, so it has no value here. unfiled: the months
    no archived file holds (`pages.unit_rows_unfiled`)."""
    return {m: pages.Row(x.value if "partial_month" not in x.flags else None, frozenset(x.flags), x.segment, x.usable, m in unfiled)
            for m, x in months.items()}


def _fns_page_rows(fns: dict[str, int | None], fns_flags: dict[str, list[str]] | None) -> dict[str, pages.Row]:
    return {m: pages.Row(v, frozenset((fns_flags or {}).get(m, ())), SERIES, v is not None) for m, v in fns.items()}


def _segment_bases(months: dict[str, _Month]) -> dict[str, str | None]:
    """segment -> the month its changes are from."""
    bases: dict[str, str | None] = {BEFORE: None}
    series = sorted(m for m, x in months.items() if x.segment == SERIES and x.usable)
    after = sorted(m for m, x in months.items() if x.segment == AFTER and x.usable)
    if BASELINE_MONTH in series:
        bases[SERIES] = BASELINE_MONTH
    else:
        later = [m for m in series if m > BASELINE_MONTH]
        bases[SERIES] = later[0] if later else None
    bases[AFTER] = after[0] if after else None
    return bases


def _check_reconciliation(st: str, measure: str, months: dict[str, _Month], rec: pl.DataFrame, fns: dict[str, int | None]) -> dict[str, dict]:
    """month -> the reconciliation row, after checking its state_sum is the units' sum and its FNA value the panel's."""
    by_month = {r["month"]: r for r in rec.filter(pl.col("measure") == measure).iter_rows(named=True)}
    for m, x in months.items():
        r = by_month.get(m)
        if r is None:
            raise SiteDataError(f"[{st}] {measure} {m}: no reconciliation row")
        if r["state_sum"] != x.value:
            raise SiteDataError(f"[{st}] {measure} {m}: units sum to {x.value}, reconciliation's state_sum is {r['state_sum']}")
        if r["fns_value"] != fns.get(m):
            raise SiteDataError(f"[{st}] {measure} {m}: FNA row {fns.get(m)}, reconciliation's fns_value {r['fns_value']}")
    return by_month


def no_fna_series(measure: str) -> str:
    """Why a measure FNA does not publish by state has no FNA change, for `fns_change_reason`."""
    return f"FNA publishes no monthly count of {pages.MEASURE_WORDS[measure]['noun']} by state"


def _series(measure: str, months: dict[str, _Month], fns: dict[str, int | None] | None,
            rec: dict[str, dict] | None, national: dict[str, float | None],
            fns_flags: dict[str, list[str]] | None = None, partly: set[str] = frozenset(), unfiled: Collection[str] = frozenset()) -> dict:
    """`fns_flags` carries FNA's own flags for the month (fns_preliminary, fns_initial) onto the
    row as `fns_flags`, so the page can mark a figure FNA will revise on every measure's view, not
    only persons. partly: the months only some rows carry a jump or dip (`pages.partly_months`),
    in which the state's reason keeps both words, as its page does."""
    bases = _segment_bases(months)
    if fns is not None:
        first = min(months)
        all_months = sorted(set(months) | {m for m in fns if m >= first})
    else:
        all_months = sorted(months)
    own = _state_rows(months, unfiled)
    fna = _fns_page_rows(fns, fns_flags) if fns is not None else {}
    rows = []
    for m in all_months:
        x = months.get(m)
        # A partial month's sum is of the units present, not the state: null is empty.
        state_value = x.value if x and "partial_month" not in x.flags else None
        fns_value = fns.get(m) if fns is not None else None
        # From the base of the month's own segment; a month in a segment with no base (one before
        # a break) is measured from the series' base, which the rule refuses, saying why.
        state_change, why = pages.change_or_reason(own, (bases.get(x.segment) if x else None) or bases.get(SERIES), m,
                                                   pages.state_direction(own, partly))
        fns_change, fns_why = pages.change_or_reason(fna, BASELINE_MONTH, m) if fns is not None else (None, no_fna_series(measure))
        rows.append({
            "month": m,
            "state_value": state_value,
            "state_change_pct": state_change,
            "state_change_reason": why,
            "fns_value": fns_value,
            "fns_change_pct": fns_change,
            "fns_change_reason": fns_why,
            "national_change_pct": national.get(m),
            "ratio": ratio(state_value, fns_value) if x and x.complete and fns is not None else None,
            "gap_flag": (rec or {}).get(m, {}).get("gap_flag"),
            "flags": x.flags if x else [],
            "fns_flags": sorted(f for f in (fns_flags or {}).get(m, ()) if f in ("fns_preliminary", "fns_initial")) if fns is not None else [],
            "segment": x.segment if x else None,
            "usable": bool(x and x.usable),
            "fns_usable": fns_value is not None,
        })
    return {"measure": measure, "bases": {k: v for k, v in bases.items() if k != BEFORE}, "months": rows}


def _headline(months: dict[str, _Month], fns: dict[str, int | None], fns_flags: dict[str, list[str]],
              partly: set[str] = frozenset(), unfiled: Collection[str] = frozenset()) -> dict:
    usable = sorted(m for m, x in months.items() if x.usable)
    if not usable:
        raise SiteDataError("no usable persons month")
    segment = months[usable[-1]].segment
    base = _segment_bases(months)[segment]

    def clean(m: str) -> bool:
        return not any(f in HEADLINE_SKIP_FLAGS for f in (*months[m].flags, *fns_flags.get(m, ())))

    both = [m for m in usable if base is not None and months[m].segment == segment and fns.get(m) is not None
            and m >= base and clean(m)]
    latest = both[-1] if both else None
    fixed = base == BASELINE_MONTH
    # The page's rule for a change, from July 2025 to the latest month: null, with the reason,
    # where the current series has no July 2025 or either month is a one-month event.
    own = _state_rows(months, unfiled)
    state_change, reason = (pages.change_or_reason(own, BASELINE_MONTH, latest, pages.state_direction(own, partly)) if latest
                            else (None, pages.NO_SHARED_MONTH))
    # FNA's change is given only beside the state's own, so where the state's is refused its reason is FNA's too.
    fns_change, fns_reason = (pages.change_or_reason(_fns_page_rows(fns, fns_flags), BASELINE_MONTH, latest) if state_change is not None
                              else (None, reason))
    # The usable months after the headline month, and why each is not it: FNA has no figure yet
    # (fns_missing), or a flag HEADLINE_SKIP_FLAGS names on either series; the page's note under the
    # units table says which.
    past = []
    for m in usable:
        if latest is None or m <= latest:
            continue
        if fns.get(m) is None:
            why = ["fns_missing"]
        else:
            why = sorted({f for f in (*months[m].flags, *fns_flags.get(m, ())) if f in HEADLINE_SKIP_FLAGS}) or ["other_segment"]
        past.append({"month": m, "why": why})
    return {
        "baseline_month": base,
        "baseline_is_2025_07": fixed,
        "segment": segment,
        "latest_month": latest,
        "state_change_pct": state_change,
        "state_change_reason": reason,
        "fns_change_pct": fns_change,
        "fns_change_reason": fns_reason,
        "ratio_at_latest": ratio(months[latest].value, fns[latest]) if latest else None,
        # FNA's revision status of the headline month itself, not of FNA's latest month for the
        # state, which moves past the headline when FNA publishes a month the state has not.
        "latest_status": _status(fns_flags.get(latest, [])) if latest else None,
        "after_latest": past,
    }


def _unit_rows(units: pl.DataFrame) -> dict[str, dict[tuple[str, str], tuple[int | None, list[str]]]]:
    out: dict[str, dict] = {}
    for r in units.select("source_unit_id", "measure", "month", "value", "flags").iter_rows():
        out.setdefault(r[0], {})[(r[1], r[2])] = (r[3], own_flags(r[4]))
    return out


def _unit_usable(cell: tuple[int | None, list[str]] | None) -> bool:
    return cell is not None and cell[0] is not None and not any(f in UNIT_UNUSABLE for f in cell[1])


def _unit_month_usable(x: _Month | None, cell: tuple[int | None, list[str]] | None) -> bool:
    """A unit's month is usable when its own row is and its state has the month (a month before a
    break carries `before_series_break` on every row). It does not wait on the state's month
    being complete: where a parser nulls one unit's
    count as a copy and marks only that unit's row and the state's `partial_month` (California's
    April and June 2025, decided 2026-12-08), the other units keep their point and their change.
    Every other source marks every unit row of a partial month, so this is the state's rule there."""
    return x is not None and _unit_usable(cell)


def _unit_page_rows(own: dict[str, tuple[int | None, list[str]]], state: dict[str, _Month],
                    unfiled: Collection[str] = frozenset()) -> dict[str, pages.Row]:
    """A unit's months of one measure as the rows the page's rule for a change reads: its own
    value and flags, its state's segment, and usable as its path is. unfiled: the unit's months
    no archived file holds (`pages.unfiled_months`)."""
    return {m: pages.Row(cell[0], frozenset(cell[1]), state[m].segment if m in state else None,
                         _unit_month_usable(state.get(m), cell), m in unfiled) for m, cell in own.items()}


def _population(inp: Inputs, units: pl.DataFrame) -> dict[str, int | None]:
    ids = units.select("source_unit_id", "county_fips").unique()
    mt = members_table(ids, inp.members)
    pop = unit_population(inp.popest, mt, POPULATION_YEAR)
    return dict(zip(pop["source_unit_id"], pop["population"]))


def check_name_history(panel: pl.DataFrame, st: str) -> None:
    """Stop the build where a state's notes would say something false of a row words.NAME_HISTORY
    names: the row the parser builds from two rows printed apart carries `derived` on every row
    in every month from the history's month to the row's latest, and on none before. A source
    that prints the row as one again, or splits it in another month, stops here."""
    for uid, (since, _) in NAME_HISTORY.items():
        rows = panel.filter(pl.col("source_unit_id") == uid)
        if not rows.height or rows["source_id"][0] != st:
            continue
        by_month = (rows.group_by("month").agg(pl.col("flags").list.contains("derived").all().alias("all"),
                                               pl.col("flags").list.contains("derived").any().alias("any")).sort("month"))
        latest = by_month["month"][-1]
        wrong = [m for m, all_, any_ in by_month.iter_rows() if (all_, any_) != ((True, True) if m >= since else (False, False))]
        if latest < since or wrong:
            raise SiteDataError(f"[{st}] site/words.py NAME_HISTORY says {uid} is built from two printed rows from {since} on, "
                                f"and its rows carry `derived` otherwise (latest month {latest}; months that differ: {wrong}); "
                                f"update the entry and the state's note")


def build_state(inp: Inputs, st: str, national: dict) -> tuple[dict, dict[str, dict]]:
    """states/<st>.json and units/<st>/<unit>.json, keyed by the id after the colon."""
    if st not in inp.notes:
        raise SiteDataError(f"[{st}] no entry in docs/site/state-notes.yaml")
    check_name_history(inp.panel, st)
    fips = inp.state_fips[st]
    src = inp.panel.filter(pl.col("source_id") == st)
    total_units = set(src.filter(pl.col("flags").list.contains(STATE_TOTAL))["source_unit_id"].unique())
    units = src.filter(~pl.col("source_unit_id").is_in(list(total_units)))
    twice = units.select("source_unit_id", "county_fips").unique().group_by("source_unit_id").len().filter(pl.col("len") > 1)
    if twice.height:
        raise SiteDataError(f"[{st}] units with more than one county_fips: {twice['source_unit_id'].to_list()}")
    nat = national_change(national)
    fns_rows = inp.panel.filter((pl.col("source_id") == FNS) & (pl.col("state_fips") == fips))
    rec = inp.reconciliation[st]
    fp = fns_rows.filter(pl.col("measure") == "persons")
    fns_flags_of = dict(zip(fp["month"], fp["flags"].to_list()))  # FNA's own flags by month (the same on every measure's row)

    cells = _unit_rows(units)
    # Each row's panel rows, for the months no archived file holds (`pages.unfiled_months`), which
    # the reason beside a dash says apart from a month the source did not publish.
    raw_of = {uid: g.to_dicts() for (uid,), g in units.select("source_unit_id", "measure", "month", "value", "flags", "raw_sha256")
              .partition_by("source_unit_id", as_dict=True).items()}
    unfiled_of = pages.unit_rows_unfiled(raw_of.values())
    series, months_of, partly_of = {}, {}, {}
    for measure in PAGE_MEASURES:
        months = _state_months(units, measure)
        if not months:
            continue
        months_of[measure] = months
        # The months only some rows carry a jump or dip, in which the state's reason keeps both
        # words (`pages.state_direction`).
        partly = partly_of[measure] = pages.partly_months(
            {uid: _unit_page_rows({k[1]: v for k, v in c.items() if k[0] == measure}, months) for uid, c in cells.items()})
        if measure in FNS_MEASURES:
            fm = fns_rows.filter(pl.col("measure") == measure)
            fns = dict(zip(fm["month"], fm["value"]))
            by_month = _check_reconciliation(st, measure, months, rec, fns)
            series[measure] = _series(measure, months, fns, by_month, nat, fns_flags_of, partly, unfiled_of.get(measure, ()))
        else:
            series[measure] = _series(measure, months, None, None, nat, partly=partly, unfiled=unfiled_of.get(measure, ()))
    if "persons" not in months_of:
        raise SiteDataError(f"[{st}] no persons rows")
    persons = months_of["persons"]
    try:
        headline = _headline(persons, dict(zip(fp["month"], fp["value"])), fns_flags_of, partly_of["persons"],
                             unfiled_of.get("persons", ()))
    except SiteDataError as e:
        raise SiteDataError(f"[{st}] {e}") from None
    base, latest = headline["baseline_month"], headline["latest_month"]
    bases_of = {m: _segment_bases(x) for m, x in months_of.items()}
    state_paths = {m: {r["month"]: r["state_change_pct"] for r in s["months"]} for m, s in series.items()}

    # Per measure, the months whose jump or dip every row carries, which each row's path says
    # from the state's count, as its page does (`pages.wide_months`).
    wide = {measure: pages.wide_months({uid: _unit_page_rows({k[1]: v for k, v in c.items() if k[0] == measure}, months)
                                        for uid, c in cells.items()})
            for measure, months in months_of.items()}
    rows_of = units.filter(pl.col("measure").is_in(PAGE_MEASURES)).sort("month", "measure").partition_by("source_unit_id", as_dict=True)
    population = _population(inp, units)
    county_of = dict(units.select("source_unit_id", "county_fips").unique().iter_rows())
    # How many rows cover each county: a row is one whole county where it alone covers its county.
    covering = Counter(c for uid in county_of for c in ((county_of[uid],) if county_of[uid] else inp.members.get(uid, ())))
    unit_records, off_map, unit_docs, usable_ends = [], [], {}, {}
    for uid in sorted(cells):
        if (uid,) not in rows_of:
            # No row of a page measure (Florida's code 99 holds applications alone): the unit is
            # in the Parquet and has no record, page, search entry or map listing here.
            continue
        c = cells[uid]
        county = county_of[uid]
        members = sorted(inp.members.get(uid, ()))
        is_place = county is not None or bool(members)
        at_base = c.get(("persons", base)) if base else None
        at_latest = c.get(("persons", latest)) if latest else None
        p_base = at_base[0] if at_base else None
        p_latest = at_latest[0] if at_latest else None
        ends = _unit_page_rows({m: cell for m, cell in ((base, at_base), (latest, at_latest)) if cell is not None}, persons,
                               pages.unfiled_months(raw_of.get(uid, []), "persons"))
        # No change for a row where the state's own is not printed, and the state's reason for it,
        # unless the reason is an event only some rows carry (New Jersey's July 2025): then a row
        # without it keeps its change, or its own reason for having none, as on the page.
        change, why = pages.change_or_reason(ends, base, latest) if latest else (None, headline["state_change_reason"])
        if headline["state_change_pct"] is None and not partly_of["persons"] & {base, latest}:
            change, why = None, headline["state_change_reason"]
        pop = population.get(uid) if is_place else None
        rec_u = {
            "source_unit_id": uid,
            # The page's name for the row: a source's capitals are not printed (words.page_name).
            "name": page_name(inp.unit_names.get(uid),
                              _county_name(inp, st, county) if county and covering[county] == 1 else None, uid),
            "county_fips": county,
            "county_name": _county_name(inp, st, county) if county else None,
            "member_county_fips": members,
            "member_counties": [{"fips": f, "name": _county_name(inp, st, f)} for f in members],
            "is_place": is_place,
            "base_month": base,
            "persons_base": p_base,
            "persons_latest": p_latest,
            "change_pct": change,
            "change_reason": why,
            "deviation_pts": change - headline["state_change_pct"] if None not in (change, headline["state_change_pct"]) else None,
            "population_2025": pop,
            # No rate where the page gives no share: another row serves the county, or holds its people.
            "rate_base": None if pages.names_other_row(inp.notes.get(st) or {}, uid) or any(covering[c] > 1 for c in ([county] if county else members))
            else ratio(p_base, pop),
            "small": p_base < SMALL_PERSONS if p_base is not None else None,
            "flags_latest": at_latest[1] if at_latest else None,
        }
        unit_records.append(rec_u)
        usable_ends[uid] = why
        if not is_place:
            off_map.append({"source_unit_id": uid, "name": rec_u["name"], "persons_base": p_base})
        key = uid.split(":", 1)[1]
        if "/" in key or key in ("", ".", ".."):
            raise SiteDataError(f"[{st}] unit id {uid} cannot name a file")
        unit_docs[key] = _unit_doc(inp, st, fips, rec_u, rows_of.get((uid,), units.clear()), c, months_of, bases_of, state_paths, nat, base,
                                   wide, unfiled_of)

    try:
        mechanism = build_mechanism(st, inp.panel, inp.mechanism_tables, national["axis"], inp.notes[st].get("panels"))
    except MechanismError as e:
        raise SiteDataError(str(e)) from None
    unglossed = sorted({f for p in mechanism for f in (*p["flags"], *(f for r in p["rows"] for f in r["flags"]))} - set(FLAGS))
    if unglossed:
        raise SiteDataError(f"[{st}] mechanism flags with no entry in site/dictionary.py: {unglossed}")

    waiver_end = inp.waiver_ends.get(fips)
    doc = {
        "source_id": st,
        "state_fips": fips,
        "name": NAME_OF[fips],
        "axis": national["axis"],
        "headline": headline,
        "series": series,
        "waiver": {"end_date": waiver_end, "end_month": waiver_end[:7] if waiver_end else None, "clock_month": clock_month(waiver_end, LOST_FLOOR.get(fips)) if waiver_end else None},
        "units": unit_records,
        "combined": _combined(inp, st, unit_records, usable_ends, headline),
        "off_map": off_map,
        "mechanism": mechanism,
        "built_from": inp.built_from,
    }
    return doc, unit_docs


def archive_path(paths: list[str] | None, source_id: str, vintage: str | None) -> str | None:
    """The archived file a row was read from: the copy under the row's own source and vintage
    when the same bytes are stored twice, else the first path in order."""
    if not paths:
        return None
    own = [p for p in paths if f"/{source_id}/{vintage}/" in p]
    return sorted(own or paths)[0]


def stored_vintage(path: str | None, source_id: str, vintage: str | None) -> str | None:
    """The vintage the page prints for a row: the date in the linked file's directory
    (data/raw/<source_id>/<date>/...), which is what the dictionary defines. A row's own
    `vintage` is its fetch-log line's date, and when a later fetch logged the same bytes
    without storing them (`stored: false`) that date is later than the copy's directory."""
    if path:
        parts = path.split("/")
        if len(parts) >= 5 and parts[:2] == ["data", "raw"] and parts[2] == source_id:
            return parts[3]
    return vintage


def _county_name(inp: Inputs, st: str, fips: str) -> str:
    name = inp.county_names.get(fips)
    if name is None:
        raise SiteDataError(f"[{st}] county {fips} is not in the Census county codes file")
    return name


def _combined(inp: Inputs, st: str, unit_records: list[dict], usable_ends: dict[str, str | None], headline: dict) -> list[dict]:
    """One record per geo feature that draws several units as one polygon, the figures from the sums
    of its units' persons at the headline's base and latest months. A figure a unit lacks is null for
    the whole, and so is the change where any unit's own is not printed (`usable_ends`: each unit's
    reason, None where its change is a number)."""
    by_id = {u["source_unit_id"]: u for u in unit_records}
    out = []
    for feature in inp.combined.get(st, ()):
        ids = list(feature["units"])
        absent = [i for i in ids if i not in by_id]
        if absent:
            raise SiteDataError(f"[{st}] combined feature {feature['name']!r} names units the state does not have: {absent}")
        us = [by_id[i] for i in ids]

        def total(key: str) -> int | None:
            vals = [u[key] for u in us]
            return None if any(v is None for v in vals) else sum(vals)

        p_base, p_latest = total("persons_base"), total("persons_latest")
        why = next((usable_ends[i] for i in ids if usable_ends[i]), None)
        change = pct(p_latest, p_base) if why is None else None
        flags = [u["flags_latest"] for u in us]
        members = sorted(feature["member_county_fips"])
        out.append({
            "units": ids,
            "name": page_name(_feature_name(feature["name"], ids), None),
            "member_county_fips": members,
            "member_counties": [{"fips": f, "name": _county_name(inp, st, f)} for f in members],
            "base_month": headline["baseline_month"],
            "persons_base": p_base,
            "persons_latest": p_latest,
            "change_pct": change,
            "change_reason": why,
            "deviation_pts": change - headline["state_change_pct"] if None not in (change, headline["state_change_pct"]) else None,
            "small": p_base < SMALL_PERSONS if p_base is not None else None,
            "flags_latest": sorted({x for f in flags if f for x in f}),
        })
    return out


def _unit_doc(inp: Inputs, st: str, fips: str, rec_u: dict, raw: pl.DataFrame, cells: dict, months_of: dict[str, dict[str, _Month]],
              bases_of: dict[str, dict[str, str | None]], state_paths: dict[str, dict[str, float | None]],
              nat: dict[str, float | None], base: str | None, wide: dict[str, set[str]],
              units_unfiled: dict[str, set[str]] | None = None) -> dict:
    """The unit's panel rows for the page's measures with their archive paths, and a path for each
    page measure it has, beside its state's and (for persons) the nation's. wide: per measure,
    the months whose jump or dip every row of the state carries; units_unfiled: per measure, the
    state's months no archived file holds."""
    months = []
    for r in raw.iter_rows(named=True):
        path = archive_path(inp.archive_paths.get(r["raw_sha256"]), st, r["vintage"])
        months.append({
            "month": r["month"], "measure": r["measure"], "value": r["value"], "flags": own_flags(r["flags"]),
            "vintage": stored_vintage(path, st, r["vintage"]), "raw_sha256": r["raw_sha256"],
            "archive_path": path,
        })
    paths = {}
    # The unit's months left out as copies (state-notes.yaml `copied_rows`): a change to or from
    # one says so, where it would say the count is incomplete.
    copied = pages.own_copied_rows(st, inp.notes.get(st) or {}, rec_u["source_unit_id"], rec_u["county_name"] or rec_u["name"])
    for measure in PAGE_MEASURES:
        state = months_of.get(measure)
        own = {k[1]: v for k, v in cells.items() if k[0] == measure}
        if not own:
            continue
        rows = []
        mine = _unit_page_rows(own, state or {}, pages.unfiled_months(months, measure))
        direction = pages.unit_direction(mine, _state_rows(state or {}, (units_unfiled or {}).get(measure, ())), wide.get(measure, set()),
                                         NAME_OF[fips])
        for m in sorted(set(state or ()) | set(own)):
            x = (state or {}).get(m)
            here = own.get(m)
            usable = _unit_month_usable(x, here)
            # The page's rule, from the base of the month's own segment, as the state's series is.
            change, why = pages.change_or_reason(mine, (bases_of[measure].get(x.segment) if x else None) or bases_of[measure].get(SERIES), m,
                                                 direction, copied)
            rows.append({
                "month": m,
                "value": here[0] if here else None,
                "change_pct": change,
                "change_reason": why,
                "state_change_pct": state_paths[measure].get(m),
                "national_change_pct": nat.get(m) if measure == "persons" else None,
                "segment": x.segment if x else None,
                "usable": usable,
                "flags": here[1] if here else [],
            })
        paths[measure] = rows
    return {
        "source_unit_id": rec_u["source_unit_id"],
        "source_id": st,
        "state_fips": fips,
        "name": rec_u["name"],
        "county_fips": rec_u["county_fips"],
        "county_name": rec_u["county_name"],
        "member_county_fips": rec_u["member_county_fips"],
        "member_counties": rec_u["member_counties"],
        "is_place": rec_u["is_place"],
        "population_2025": rec_u["population_2025"],
        "rate_base": rec_u["rate_base"],
        "base_month": base,
        "months": months,
        "paths": paths,
        "built_from": inp.built_from,
    }


def missing_archive_paths(unit_docs: dict[str, dict]) -> int:
    """Unit-month rows whose raw file the fetch log does not name."""
    return sum(1 for d in unit_docs.values() for r in d["months"] if r["archive_path"] is None)


# --- links out of the page ---------------------------------------------------------------
# A file the page links (an archived source file, docs/methods.md) is a path of the checkout.
# Served from a checkout, the page links the local copy; on the deploy, an archived file on
# GitHub at the archive commit this build read, and the methods in the code repository at the
# commit the build was made from (docs/site/data.md, *Links out of the site*).

ARCHIVE_ROOT = "data/raw/"  # the archive submodule's place in the checkout; archive paths start with it
_GITHUB_REPO = re.compile(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")


def github_repository(url: str | None) -> str | None:
    """`https://github.com/<owner>/<repo>`, from an address with or without ".git" or a
    trailing slash, or None for anything not on GitHub over https."""
    if not url:
        return None
    repo = url.removesuffix("/").removesuffix(".git")
    return repo if _GITHUB_REPO.match(repo) else None


def linked_archive_paths(docs: dict[str, Any]) -> set[str]:
    """Every archived file the page's JSON names: each string under data/raw/, anywhere."""
    out: set[str] = set()

    def walk(o: Any) -> None:
        if isinstance(o, str):
            if o.startswith(ARCHIVE_ROOT):
                out.add(o)
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, (list, tuple)):
            for v in o:
                walk(v)

    walk(docs)
    return out


def links_block(*, code_repository: str | None, code_commit: str | None, code_changed: Collection[str] | None,
                archive_repository: str | None, archive_commit: str | None, archive_files: Collection[str] | None,
                linked: Collection[str], archive_note: str | None) -> tuple[dict, list[str]]:
    """manifest.json's `links`: `archive`, the GitHub address a path under data/raw/ is added
    to (less that prefix), `/blob/<archive commit>/`; `code`, the one a path of this repository
    is added to, `/blob/<code commit>/`, the commit the build was made from, so the methods
    linked are the ones that describe the numbers built (decided 2026-12-11); and
    `archive_note`, the line the page prints beside archive links that go to GitHub
    (`words.ARCHIVE_NOTE`), refused with a banned word like any sentence. Returns it with the
    linked paths the archive commit does not hold as committed (`archive_files`: the commit's
    files, less any changed in the working tree). Any such path, or no archive commit, makes
    `archive` null: the page then links an archived file only where it is served beside a local
    copy, never to an address that would not hold it. `code` is null in the same way where the
    build was made from no commit, because git gives no code commit or tracked files differ
    from it (`code_changed`, None where git could not say). The deploy adds `deployed` to its own copy
    (scripts/deploy-site.sh); the build never writes it."""
    if archive_note is not None:
        try:
            check_words(archive_note, "manifest.json links.archive_note")
        except WordsError as e:
            raise SiteDataError(str(e)) from e
    repo = github_repository(archive_repository)
    archive = f"{repo}/blob/{archive_commit}/" if repo and archive_commit and _COMMIT.match(archive_commit) else None
    held = set(archive_files or ())
    missing = sorted(p for p in linked if p.removeprefix(ARCHIVE_ROOT) not in held)
    if missing:
        archive = None
    code = github_repository(code_repository)
    at_commit = bool(code_commit and _COMMIT.match(code_commit)) and code_changed is not None and not code_changed
    return ({"archive": archive, "code": f"{code}/blob/{code_commit}/" if code and at_commit else None,
             "archive_note": archive_note if archive else None}, missing)


def check_geo(st: str, doc: dict, features: list[dict] | None, sidecar: dict | None) -> None:
    """Every place unit is in some map feature (features: each one's properties, as
    `site/geo.py` `feature_properties` reads them) and every off-map unit in the sidecar, and
    the reverse; `site geo`'s files are optional, and a state without them is not checked.
    The sidecar also lists the state's own `<st>:state` row, which is not a unit here."""
    place = {u["source_unit_id"] for u in doc["units"] if u["is_place"]}
    off = {u["source_unit_id"] for u in doc["off_map"]}
    if features is not None:
        drawn = {u for p in features for u in p["units"]}
        if drawn != place:
            raise SiteDataError(f"[{st}] map features and place units differ: not drawn {sorted(place - drawn)}, drawn but not places {sorted(drawn - place)}")
    if sidecar is not None:
        listed = {u["source_unit_id"] for u in sidecar["off_map"]} - {f"{st}:state"}
        if listed != off:
            raise SiteDataError(f"[{st}] off-map units and the geo sidecar differ: {sorted(off ^ listed)}")


def build_search(national: dict, state_docs: list[dict], built_from: dict) -> dict:
    """The header search's index: one entry per jurisdiction and one per unit
    of every panel state, with the names a reader might type. A jurisdiction's
    `source_id` is null when the panel has no series for it, so it has no page. A unit's
    `counties` are the Census names of the county it is or the counties it serves, so
    "Kendall" finds the Illinois office that serves Kendall County. The page filters this
    list by what is typed and computes nothing from the panel."""
    entries = [{"kind": "state", "name": j["name"], "source_id": j["panel_source_id"]}
               for j in sorted(national["jurisdictions"], key=lambda j: j["name"])]
    for doc in sorted(state_docs, key=lambda d: d["name"]):
        for u in doc["units"]:
            counties = [u["county_name"]] if u["county_name"] else [c["name"] for c in u["member_counties"]]
            entries.append({"kind": "unit", "name": u["name"], "source_unit_id": u["source_unit_id"],
                            "state": doc["name"], "counties": counties})
    return {"entries": entries, "built_from": built_from}


GENERAL_FIELDS = ("id", "title", "text")


def _general_entries(entries: Any, dictionary: dict) -> list[dict]:
    """docs/site/known-issues.yaml's entries, checked: each has exactly GENERAL_FIELDS, all
    non-empty text, ids are unique slugs, and a backticked word in a text is a flag the
    dictionary glosses (the page draws it as a flag and glosses it in its legend)."""
    if not isinstance(entries, list):
        raise SiteDataError("known-issues.yaml: `general` is not a list")
    seen = set()
    for i, e in enumerate(entries):
        where = f"known-issues.yaml general[{i}]"
        if not isinstance(e, dict):
            raise SiteDataError(f"{where}: not a mapping")
        missing = [k for k in GENERAL_FIELDS if not isinstance(e.get(k), str) or not e[k].strip()]
        if missing:
            raise SiteDataError(f"{where}: missing {missing}")
        extra = sorted(set(e) - set(GENERAL_FIELDS))
        if extra:
            raise SiteDataError(f"{where}: unknown fields {extra}")
        if not re.fullmatch(r"[a-z][a-z0-9-]{2,}", e["id"]) or e["id"] in seen:
            raise SiteDataError(f"{where}: id {e['id']!r} is not a unique lower-case slug of three or more characters")
        seen.add(e["id"])
        unglossed = sorted(set(re.findall(r"`([^`]+)`", e["text"])) - set(dictionary["flags"]))
        if unglossed:
            raise SiteDataError(f"{where}: backticked words that are not flags in the dictionary: {unglossed}")
    return [{k: e[k] for k in GENERAL_FIELDS} for e in entries]


def _known_issues_state(doc: dict, dictionary: dict, checked: str) -> dict:
    """One state's section, read from its state file: what the state page prints beside
    its numbers. The pair flags are per measure, each flag with the months inside the
    page's axis that carry it; the series flags are those of the series' months inside
    the axis and of the units' latest months, as the state page's standing note collects
    them; `breaks` are the months carrying `series_break` with the segment they open."""
    channel = {f: v["channel"] for f, v in dictionary["flags"].items()}
    ax = doc["axis"]
    pair: dict[str, dict[str, list[str]]] = {}
    series_flags: set[str] = set()
    for measure, s in doc["series"].items():
        runs: dict[str, list[str]] = {}
        for r in s["months"]:
            if not ax["start"] <= r["month"] <= ax["end"]:
                continue
            for f in r["flags"]:
                if channel.get(f) == "pair":
                    runs.setdefault(f, []).append(r["month"])
                elif channel.get(f) == "series":
                    series_flags.add(f)
        if runs:
            pair[measure] = {f: sorted(ms) for f, ms in sorted(runs.items())}
    for u in doc["units"]:
        series_flags |= {f for f in u["flags_latest"] or () if channel.get(f) == "series"}
    h = doc["headline"]
    breaks = [{"month": r["month"], "segment": r["segment"]} for r in doc["series"]["persons"]["months"] if "series_break" in r["flags"]]
    return {
        "source_id": doc["source_id"],
        "name": doc["name"],
        "checked": checked,
        "pair_flags": pair,
        "series_flags": sorted(series_flags),
        "segment": {
            "segment": h["segment"],
            "baseline_month": h["baseline_month"],
            "baseline_is_2025_07": h["baseline_is_2025_07"],
            "change_printed": h["baseline_is_2025_07"] and h["state_change_pct"] is not None,
            "breaks": breaks,
        },
    }


def build_known_issues(state_docs: list[dict], dictionary: dict, notes: dict[str, dict], general: Any, built_from: dict) -> dict:
    """known-issues.json: the hand-written general entries, then one section per panel
    state in order of name, each read from the state file `build_state` wrote, so the page
    of caveats says what the state pages say and computes no flag of its own."""
    return {
        "general": _general_entries(general, dictionary),
        "states": [_known_issues_state(d, dictionary, str(notes[d["source_id"]]["checked"]))
                   for d in sorted(state_docs, key=lambda d: d["name"])],
        "built_from": built_from,
    }


# --- the restructured pages (site/pages.py) -------------------------------------------


def _panel_units(inp: Inputs, st: str) -> pl.DataFrame:
    """A state's unit rows: its panel rows less its own statewide row."""
    src = inp.panel.filter(pl.col("source_id") == st)
    total_units = set(src.filter(pl.col("flags").list.contains(STATE_TOTAL))["source_unit_id"].unique())
    return src.filter(~pl.col("source_unit_id").is_in(list(total_units)))


def county_population(inp: Inputs) -> dict[str, int | None]:
    """county FIPS -> its Census population in POPULATION_YEAR."""
    pop = inp.popest.filter((pl.col("year") == POPULATION_YEAR) & (pl.col("measure") == "population"))
    return dict(zip(pop["county_fips"], pop["value"]))


def statewide_figures(inp: Inputs, st: str) -> dict[str, dict[str, int | None]]:
    """measure -> month -> the state's own statewide figure (its `state_total` row)."""
    rows = inp.panel.filter((pl.col("source_id") == st) & pl.col("flags").list.contains(STATE_TOTAL))
    out: dict[str, dict[str, int | None]] = {}
    for measure, month, value in rows.select("measure", "month", "value").iter_rows():
        out.setdefault(measure, {})[month] = value
    return out


def fna_files(inp: Inputs) -> tuple[list[dict], dict[tuple[str, str], list[int]]]:
    """FNA's archived files, and (state FIPS, month) -> the indexes of those its persons and
    households for the month were read from."""
    rows = inp.panel.filter((pl.col("source_id") == FNS) & pl.col("measure").is_in(list(FNS_MEASURES)) & pl.col("value").is_not_null())
    facts = pages.file_facts(inp.fetches.get(FNS, []))
    by_cell: dict[tuple[str, str], set[str]] = {}
    for fips, month, sha, vintage in rows.select("state_fips", "month", "raw_sha256", "vintage").iter_rows():
        path = archive_path(inp.archive_paths.get(sha), FNS, vintage)
        if path:
            by_cell.setdefault((fips, month), set()).add(path)
    paths = sorted({p for ps in by_cell.values() for p in ps})
    index = {p: i for i, p in enumerate(paths)}
    try:
        files = [pages.file_entry("[fns_state_monthly]", p, facts) for p in paths]
    except pages.PageError as e:
        raise SiteDataError(str(e)) from None
    return files, {cell: sorted(index[p] for p in ps) for cell, ps in by_cell.items()}


def add_pages(inp: Inputs, st: str, doc: dict, unit_docs: dict[str, dict],
              fna: tuple[list[dict], dict[tuple[str, str], list[int]]] | None = None, counties: FnaCounties | None = None) -> pages.StateFacts:
    """Add `page` and `flows` to a state file and `page` to each of its unit files, each with the
    `screen` of its redesigned page (site/screens.py) where the build has FNA's county counts, each
    refused if a sentence in it carries a word the pages do not use; return what the notes
    page needs of the state beside them."""
    notes = inp.notes[st]
    files, of = fna if fna is not None else fna_files(inp)
    fips = inp.state_fips[st]
    try:
        page, facts = pages.build_state_page(
            doc, unit_docs, notes, PAGE_MEASURES, POPULATION_YEAR, county_population=county_population(inp),
            statewide=statewide_figures(inp, st), fetches=inp.fetches.get(st, []), fna_files=files,
            fna_file_of={m: ix for (f, m), ix in of.items() if f == fips})
        doc["page"] = pages.checked(page, f"[{st}] page")
        doc["flows"] = pages.checked(pages.build_flows(doc, notes, page["row_words"]), f"[{st}] flows")
        rows = {r["source_unit_id"]: r for r in page["rows"]}
        wide, partly, unfiled = pages.source_wide(unit_docs), pages.source_partly(unit_docs), pages.source_unit_rows_unfiled(unit_docs)
        unit_docs_by_id = {u["source_unit_id"]: u for u in unit_docs.values()}
        for u in unit_docs.values():
            u["page"] = pages.checked(pages.build_unit_page(doc, page, u, rows[u["source_unit_id"]], notes, POPULATION_YEAR, wide, partly,
                                                            unfiled, unit_docs_by_id),
                                      f"[{st}] {u['source_unit_id']} page")
        if counties is not None:
            checks = county_checks(st, doc["name"], fips, unit_docs_by_id, [r["source_unit_id"] for r in page["rows"] if r["shares"]], notes, counties)
            page["screen"] = pages.checked(state_screen(doc, unit_docs_by_id, checks, notes), f"[{st}] page.screen")
            for uid, u in unit_docs_by_id.items():
                u["page"]["screen"] = pages.checked(unit_screen(doc, u, u["page"], checks[uid], notes, page["row_words"]["one"]), f"[{st}] {uid} page.screen")
    except (pages.PageError, WordsError, FnaCountyError) as e:
        raise SiteDataError(str(e) if str(e).startswith("[") else f"[{st}] {e}") from None
    return facts


def home_state(inp: Inputs, st: str, national: dict, doc: dict | None = None) -> dict:
    """What the home page's table needs of a panel state: the series of the measure its page
    opens on, how many places it has and its word for them. Read from the state file when
    this build made one, and otherwise built by the same functions (`_state_months`,
    `_series`), so national.json is the same whichever states a build names."""
    notes = inp.notes.get(st)
    if notes is None:
        raise SiteDataError(f"[{st}] no entry in docs/site/state-notes.yaml")
    try:
        words = pages.row_words(notes)
    except pages.PageError as e:
        raise SiteDataError(f"[{st}] {e}") from None
    if doc is not None:
        measure = doc["page"]["opens_on"]
        return {"source_id": st, "measure": measure, "months": doc["series"][measure]["months"],
                "places": doc["page"]["places"], "places_single": doc["page"]["places_single"], "row_words": words,
                "places_text": doc["page"]["places_text"]}
    fips = inp.state_fips[st]
    units = _panel_units(inp, st)
    present = [m for m in PAGE_MEASURES if units.filter(pl.col("measure") == m).height]
    if not present:
        raise SiteDataError(f"[{st}] no rows of a measure the page draws")
    measure = pages.opening_measure(present)
    months = _state_months(units, measure)
    fns = fns_flags = None
    if measure in FNS_MEASURES:
        fm = inp.panel.filter((pl.col("source_id") == FNS) & (pl.col("state_fips") == fips) & (pl.col("measure") == measure))
        fns, fns_flags = dict(zip(fm["month"], fm["value"])), dict(zip(fm["month"], fm["flags"].to_list()))
    series = _series(measure, months, fns, None, national_change(national), fns_flags)
    ids = units.filter(pl.col("measure").is_in(PAGE_MEASURES)).select("source_unit_id", "county_fips").unique()
    places = sum(1 for uid, county in ids.iter_rows() if county is not None or inp.members.get(uid))
    single = sum(1 for _, county in ids.iter_rows() if county is not None)
    rows = [{"source_unit_id": uid, "county_fips": county, "is_place": True, "county_name": inp.county_names.get(county)}
            for uid, county in sorted(ids.iter_rows()) if county is not None]
    try:
        cities = pages.independent_cities(rows, notes, words)
    except pages.PageError as e:
        raise SiteDataError(f"[{st}] {e}") from None
    return {"source_id": st, "measure": measure, "months": series["months"], "places": places, "places_single": single,
            "row_words": words, "places_text": pages.places_text(places, single, words, cities)}


def no_page_sources(inp: Inputs) -> dict[str, dict]:
    """source_id -> what the panel holds for each source left off the page, read from its county
    rows: its state, its name, the reason, how many counties, every measure it has in the panel,
    its first and last month with a count on a page measure, and the home table's county-data
    words ("159 counties' households in the download; no page yet"). The home page's
    table has a row for each, with no link, and `manifest.json` lists them as
    `no_page`, so a release's notes can name them."""
    out = {}
    for st in sorted(inp.no_page):
        mine = inp.panel.filter((pl.col("source_id") == st) & pl.col("county_fips").is_not_null())
        rows = mine.filter(pl.col("measure").is_in(PAGE_MEASURES))
        fips = rows["state_fips"].unique().to_list()
        if rows.height == 0 or len(fips) != 1:
            raise SiteDataError(f"[{st}] is left off the page and the panel has no county rows of one state for it")
        held = rows.filter(pl.col("value").is_not_null())["month"]
        if held.len() == 0:
            raise SiteDataError(f"[{st}] is left off the page and the panel has no count for it on {list(PAGE_MEASURES)}")
        measures = [m for m in PAGE_MEASURES if m in set(rows["measure"].to_list())]
        nouns = " and ".join(MEASURE_WORDS[m]["noun"] for m in measures)
        counties = rows["county_fips"].n_unique()
        out[st] = {"state_fips": fips[0], "name": NAME_OF[fips[0]], "reason": inp.no_page[st], "counties": counties,
                   "measures": sorted(mine["measure"].unique().to_list()), "first_month": held.min(), "latest_month": held.max(),
                   "county_data": f"{counties:,} counties' {nouns} in the download; no page yet"}
    return out


def _report_rows(inp: Inputs, st: str, source: dict) -> dict:
    """For the report form, a source with no page whose counties are in the download
    (`no_page_sources`, `source`): each county's id and name, by name, the months it has a
    count on a page measure, and the form's note under the county field."""
    rows = inp.panel.filter((pl.col("source_id") == st) & pl.col("county_fips").is_not_null() & pl.col("measure").is_in(PAGE_MEASURES))
    ids = rows.select("source_unit_id", "county_fips").unique()
    units = sorted(({"source_unit_id": u, "name": page_name(inp.unit_names.get(u), inp.county_names.get(c), u) or inp.county_names.get(c) or u}
                    for u, c in ids.iter_rows()), key=lambda x: x["name"])
    nouns = " and ".join(MEASURE_WORDS[m]["noun"] for m in PAGE_MEASURES if m in set(rows["measure"].to_list()))
    return {"units": units, "months": sorted(rows.filter(pl.col("value").is_not_null())["month"].unique().to_list()),
            "note": f"The site has no page for {source['name']} yet; its {source['counties']:,} counties' {nouns} are in the download."}


def _feature_name(name: str, ids: list[str]) -> str:
    """A combined map feature's name, its units' names joined (site/geo.py), with each unit's
    name corrected where words.DISPLAY_NAMES corrects it."""
    parts = name.split(" / ")
    if len(parts) != len(ids):
        return name
    return " / ".join(DISPLAY_NAMES[u][1] if u in DISPLAY_NAMES and p == DISPLAY_NAMES[u][0] else p for p, u in zip(parts, ids))


def _coverage(inp: Inputs, st: str, measure: str) -> list[dict]:
    """The runs of months a source has county counts of a measure for (`pages.coverage_runs`)."""
    units = inp.panel.filter((pl.col("source_id") == st) & (pl.col("measure") == measure) & ~pl.col("flags").list.contains(STATE_TOTAL))
    months = _state_months(units, measure)
    held = {m for m, x in months.items() if x.value is not None}
    return pages.coverage_runs({m for m in held if "partial_month" not in months[m].flags}, held)


def _check_example(inp: Inputs, ex: dict) -> None:
    """The report the home page shows still says what the panel says: its marked count and its
    total are the panel's for that month, read from that file."""
    rows = inp.panel.filter((pl.col("source_id") == ex["source_id"]) & (pl.col("month") == ex["month"]) & (pl.col("measure") == "persons")
                            & (pl.col("raw_sha256") == ex["sha256"]))
    counties = rows.filter(~pl.col("flags").list.contains(STATE_TOTAL))
    value = counties.filter(pl.col("source_unit_id") == ex["source_unit_id"])["value"].to_list()
    if value != [ex["value"]] or counties["value"].null_count() or counties["value"].sum() != ex["state_total"]:
        raise SiteDataError(f"docs/site/source-example.json: the panel's {ex['place']} is {value} and its counties sum to {counties['value'].sum()} "
                            f"for {ex['month']} from that file, and the picture shows {ex['value']} and {ex['state_total']}; "
                            "run scripts/source_example.py on the report the panel reads")


def build_home(inp: Inputs, national: dict, state_docs: dict[str, dict],
               fna: tuple[list[dict], dict[tuple[str, str], list[int]]] | None = None) -> dict:
    """The `home` block of national.json, for every panel state whichever the build names."""
    try:
        states = {inp.state_fips[st]: home_state(inp, st, national, state_docs.get(st)) for st in sorted(inp.state_fips)}
        fna_rows = inp.panel.filter(pl.col("source_id") == FNS).height
        statewide = inp.panel.filter(pl.col("flags").list.contains(STATE_TOTAL)).height
        rest = inp.panel.filter((pl.col("source_id") != FNS) & ~pl.col("flags").list.contains(STATE_TOTAL))
        shape = {"rows": inp.panel.height, "columns": inp.panel.width, "measures": inp.panel["measure"].n_unique(),
                 "fna_rows": fna_rows, "statewide_rows": statewide, "unit_rows": rest.height,
                 "unit_rows_empty": rest.filter(pl.col("value").is_null()).height}
        if fna_rows + statewide + rest.height != inp.panel.height:
            raise SiteDataError("the Parquet's rows do not split into FNA's, the statewide figures and the rest")
        files, of = fna if fna is not None else fna_files(inp)
        for st, fips in inp.state_fips.items():
            states[fips]["coverage"] = _coverage(inp, st, states[fips]["measure"])
        no_page = {}
        for st, s in no_page_sources(inp).items():
            measure = pages.opening_measure([m for m in PAGE_MEASURES if m in s["measures"]])
            units = inp.panel.filter((pl.col("source_id") == st) & ~pl.col("flags").list.contains(STATE_TOTAL))
            no_page[s["state_fips"]] = {"county_data": s["county_data"], "places": s["counties"], "report": _report_rows(inp, st, s),
                                        "measure": measure, "coverage": _coverage(inp, st, measure),
                                        "months": _series(measure, _state_months(units, measure), None, None, national_change(national), None)["months"]}
        home = pages.build_home(national, states, shape, files, of, no_page=no_page)
        # A month some of whose counties are missing has a ratio and is not compared (`fns_partial`).
        compared = pl.concat([t.filter((pl.col("measure") == "persons") & pl.col("ratio").is_not_null()
                                       & pl.col("gap_flag").ne_missing("fns_partial")).select("ratio")
                              for st, t in sorted(inp.reconciliation.items()) if st in inp.state_fips])
        within = compared.filter((pl.col("ratio") - 1).abs() <= pages.TOLERANCE_PCT / 100).height
        home["agreement"] = {"within": within, "months": compared.height, "text": pages.agreement_sentence(within, compared.height)}
        ex = inp.source_example
        home["source_example"] = pages.source_example(ex, home["agreement"], date_name(ex["path"].split("/")[3])) if ex else None
        if ex:
            _check_example(inp, ex)
        return pages.checked(home, "national.json home")
    except (pages.PageError, WordsError) as e:
        raise SiteDataError(str(e)) from None


def flags_on_the_pages(state_docs: list[dict], unit_docs: list[dict]) -> list[str]:
    """Every flag a row the pages print can carry: the states' series and FNA's, the unit
    rows and the extra panels' rows. The notes page's glossary covers exactly these."""
    seen: set[str] = set()
    for d in state_docs:
        for s in d["series"].values():
            for r in s["months"]:
                seen.update(r["flags"])
                seen.update(r["fns_flags"])
        for p in d["mechanism"]:
            seen.update(p["flags"])
            for r in p["rows"]:
                seen.update(r["flags"])
    for u in unit_docs:
        for r in u["months"]:
            seen.update(r["flags"])
    return sorted(seen)


def build_site(inp: Inputs, states: list[str]) -> dict[str, dict]:
    """Every file the page reads, keyed by its path under data/site/: national.json,
    dictionary.json, states/<st>.json and units/<st>/<unit>.json for each state named,
    and search.json, known-issues.json and notes.json when the states named are every
    panel state (a partial build leaves them alone, as it leaves the manifest)."""
    national = build_national(inp)
    files = {"national.json": national, "dictionary.json": build_dictionary(inp.panel)}
    try:
        for f in files["dictionary.json"]["flags"]:
            flag_phrase(f)  # a flag the panel uses and site/words.py has no phrase for stops the build
    except WordsError as e:
        raise SiteDataError(str(e)) from None
    fna = fna_files(inp)
    try:
        counties = FnaCounties(inp.fna_county) if inp.fna_county is not None else None
    except FnaCountyError as e:
        raise SiteDataError(str(e)) from None
    facts = {}
    for st in states:
        doc, units = build_state(inp, st, national)
        facts[st] = add_pages(inp, st, doc, units, fna, counties)
        files[f"states/{st}.json"] = doc
        for key, u in units.items():
            files[f"units/{st}/{key}.json"] = u
    national["home"] = build_home(inp, national, {st: files[f"states/{st}.json"] for st in states}, fna)
    if set(states) == set(inp.state_fips):
        docs = [files[f"states/{st}.json"] for st in states]
        files["search.json"] = build_search(national, docs, inp.built_from)
        if inp.finder is not None:
            try:
                files |= build_finder(home=national["home"], state_docs={d["source_id"]: d for d in docs},
                                      unit_docs={rel: d for rel, d in files.items() if rel.startswith("units/")}, state_fips=inp.state_fips,
                                      no_page={s["state_fips"]: st for st, s in no_page_sources(inp).items()}, panel=inp.panel,
                                      county_names=inp.county_names, archive_paths=inp.archive_paths, cities=inp.cities or [],
                                      config=inp.finder, outlines=inp.outlines, built_from=inp.built_from)
            except pages.PageError as e:
                raise SiteDataError(str(e)) from None
        files["known-issues.json"] = build_known_issues(docs, files["dictionary.json"], inp.notes, inp.known_issues, inp.built_from)
        try:
            flags = flags_on_the_pages(docs, [d for rel, d in files.items() if rel.startswith("units/")])
            files["notes.json"] = pages.build_notes(docs, inp.notes, inp.notes_general, inp.fetches, flags, inp.built_from, facts,
                                                     national["home"])
        except (pages.PageError, WordsError) as e:
            raise SiteDataError(str(e)) from None
    return files
