"""Parse the Oregon ODHS SNAP dashboard (named or_ because `or` is a keyword).

`snap_2071_dashboard.html` embeds one JSON object in
`<script type="application/json" id="snap-data">`. Four keys are read:

    meta      months (YYYYMM), monthLbls, latest, suppress
    metrics   one entry per measure id, with its aggregation rule
    cty       columnar county series: parallel arrays, one entry per county and month
    sw        the same measures statewide, one entry per month

The county measures become StateRows:

    households (hh), persons (ind), benefits_usd (ben_sum)
    persons_age_0_4, persons_age_5_17, persons_age_18_59, persons_age_60plus,
    persons_students, persons_homeless, persons_disabled

The age bands do not always add to `ind`: in the 2026-10-07 file they sum to
more than it in 131 of 468 county-months (by 1 to 18) and in 12 of 13
statewide months (by 1 to 92), and never to less, as if a person whose age
crossed a band boundary in the month were counted in both. They are carried as
published. The dashboard has no adults or children column, so two more
measures are built from it, each flagged `derived`:

    persons_children    age0_4 + age5_17
    persons_adults      ind less persons_children

so that adults and children add to `ind`. Where the four bands do not add to
`ind`, both carry `component_mismatch`, since persons_adults is then not
age18_59 + age60p. `ben_avg` is a ratio (statewide it
is total benefits over total households), so it goes to MechanismRow as
`benefit_avg_per_household_usd`, never into the panel.

`ben_sum` carries cents in some months (August and December 2025, February
2026); benefits_usd is rounded to whole dollars.

The statewide series is emitted as unit "or:state" with county_fips None and
the flag `state_total`. County sums must equal it exactly for the count
measures and to the cent for benefits, or the parse raises, so
`component_mismatch` never marks a county sum. Rounding to dollars is done per
row, so the rounded county benefits can differ from the rounded state figure
by a dollar or two in the months that carry cents.

The series starts in August 2025, so there is no July 2025 baseline. That is
a fact of coverage, visible in the rows, and not a break: nothing in the file
says the definitions changed, so no row carries `series_break` (decided
2026-10-12; the rows did carry it before, as a stand-in for "no pre-period").

From the build of 2026-11-13 the dashboard also carries `unemp`, the monthly
unemployment rate from the Bureau of Labor Statistics, in `cty`, `sw` and
`metrics`. It is not SNAP data and is not read (`UNREAD_COLUMNS`).

Refused: a missing or repeated script block, keys other than those expected,
`meta.suppress` other than 0, a null or non-numeric cell, a non-integer count,
arrays of unequal length, months that disagree with `meta.months` or
`monthLbls`, a county list that is not Oregon's 36 Census counties, and a
county-and-month combination that is missing or repeated.
"""

from __future__ import annotations

import calendar
import json
import re
from datetime import date

from snap_panel.crosswalk.or_ import STATE_FIPS, CrosswalkError, check_counties
from snap_panel.parse.common import MechanismRow, ParseError, StateRow

SOURCE_ID = "or"
STATE_UNIT_ID = "or:state"
STATE_NAME = "Oregon"

_SCRIPT = re.compile(r'<script\s+type="application/json"\s+id="snap-data"\s*>(.*?)</script>', re.S)
_MONTH_LABEL = re.compile(r"^([A-Z][a-z]+) (\d{4})$")

CTY_KEYS = ["YYYYMM", "FIPS_Code", "CountyName", "hh", "ind", "age0_4", "age5_17", "age18_59", "age60p", "students", "homeless", "disabled", "ben_avg", "ben_sum"]
SW_KEYS = ["YYYYMM", "hh", "ind", "age0_4", "age5_17", "age18_59", "age60p", "students", "homeless", "disabled", "ben_avg", "ben_sum"]
META_KEYS = {"agency", "subtitle", "contact", "months", "monthLbls", "latest", "generated", "build", "suppress"}
TOP_KEYS = {"meta", "groups", "metrics", "counties", "sw", "cty", "map"}
# Keys the page may carry that hold no counts and are not read: `events`, a list of
# dated policy notes written for readers (work rules in six counties from October
# 2025, the November 2025 eligibility changes), added by 2026-10-24.
UNREAD_KEYS = {"events"}
# Columns the page may carry that are not SNAP data and are not read, each with the
# aggregation rule its `metrics` entry must give: `unemp`, the monthly unemployment rate
# "from the U.S. Bureau of Labor Statistics via FRED" (the metric's own tip), added to
# `cty`, `sw` and `metrics` by the build of 2026-11-13, with nulls in the months BLS has
# not published. Its rule is "ext", external; a column marked "sum" would be a count the
# parser does not know, and is refused.
UNREAD_COLUMNS = {"unemp": "ext"}

# JSON column -> StateRow measure; counts are integers, ben_sum is dollars.
COUNT_MEASURES = {
    "hh": "households",
    "ind": "persons",
    "age0_4": "persons_age_0_4",
    "age5_17": "persons_age_5_17",
    "age18_59": "persons_age_18_59",
    "age60p": "persons_age_60plus",
    "students": "persons_students",
    "homeless": "persons_homeless",
    "disabled": "persons_disabled",
}
BENEFITS_COLUMN = "ben_sum"
RATIO_COLUMN = "ben_avg"
RATIO_MEASURE = "benefit_avg_per_household_usd"

CHILD_BANDS = ("age0_4", "age5_17")
ADULT_BANDS = ("age18_59", "age60p")

N_COUNTIES = 36
FLAGS: tuple[str, ...] = ()
CENT_TOLERANCE = 0.005


def extract_json(html: str, source_name: str = "dashboard") -> dict:
    blocks = _SCRIPT.findall(html)
    if len(blocks) != 1:
        raise ParseError(f"{source_name}: {len(blocks)} snap-data script blocks, expected 1")
    try:
        data = json.loads(blocks[0])
    except json.JSONDecodeError as e:
        raise ParseError(f"{source_name}: snap-data is not JSON: {e}") from e
    if not isinstance(data, dict) or not TOP_KEYS <= set(data) <= TOP_KEYS | UNREAD_KEYS:
        raise ParseError(f"{source_name}: snap-data keys {sorted(data) if isinstance(data, dict) else type(data).__name__}, expected {sorted(TOP_KEYS)}")
    return data


def _columns(table, keys: list[str], what: str, source_name: str) -> dict[str, list]:
    if not isinstance(table, dict) or [k for k in table if k not in UNREAD_COLUMNS] != keys:
        raise ParseError(f"{source_name}: {what} columns {list(table) if isinstance(table, dict) else type(table).__name__}, expected {keys}")
    lengths = {len(v) for v in table.values() if isinstance(v, list)}
    if len(lengths) != 1 or not all(isinstance(v, list) for v in table.values()):
        raise ParseError(f"{source_name}: {what} arrays are not all lists of one length")
    return table


def _number(v, what: str, source_name: str, *, integer: bool):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ParseError(f"{source_name}: {what} is {v!r}, not a number")
    if integer:
        if isinstance(v, float) and not v.is_integer():
            raise ParseError(f"{source_name}: {what} is {v!r}, not an integer count")
        v = int(v)
        if v < 0:
            raise ParseError(f"{source_name}: {what} is negative ({v})")
    return v


def _month(yyyymm, source_name: str) -> str:
    s = str(yyyymm)
    if not re.fullmatch(r"\d{6}", s) or not 1 <= int(s[4:]) <= 12:
        raise ParseError(f"{source_name}: month {yyyymm!r} is not YYYYMM")
    return f"{s[:4]}-{s[4:]}"


def _check_meta(meta, source_name: str) -> list[str]:
    if not isinstance(meta, dict) or set(meta) != META_KEYS:
        raise ParseError(f"{source_name}: meta keys {sorted(meta) if isinstance(meta, dict) else type(meta).__name__}, expected {sorted(META_KEYS)}")
    if meta["suppress"] != 0:
        raise ParseError(f"{source_name}: meta.suppress is {meta['suppress']!r}; suppressed cells need handling this parser does not have")
    months = [_month(m, source_name) for m in meta["months"]]
    if months != sorted(set(months)) or not months:
        raise ParseError(f"{source_name}: meta.months is not strictly ascending: {meta['months']}")
    if _month(meta["latest"], source_name) != months[-1]:
        raise ParseError(f"{source_name}: meta.latest {meta['latest']} is not the last of meta.months")
    names = {n.lower(): i for i, n in enumerate(calendar.month_name) if n}
    labels = meta["monthLbls"]
    if len(labels) != len(months):
        raise ParseError(f"{source_name}: {len(labels)} monthLbls for {len(months)} months")
    for month, label in zip(months, labels):
        m = _MONTH_LABEL.match(label) if isinstance(label, str) else None
        if not m or names.get(m.group(1).lower()) != int(month[5:]) or m.group(2) != month[:4]:
            raise ParseError(f"{source_name}: monthLbls {label!r} does not match month {month}")
    return months


def _check_metrics(metrics, source_name: str) -> None:
    ids = [m.get("id") for m in metrics] if isinstance(metrics, list) else None
    expected = [k for k in CTY_KEYS[3:]]
    if ids is None or sorted(i for i in ids if i not in UNREAD_COLUMNS) != sorted(expected):
        raise ParseError(f"{source_name}: metrics ids {ids}, expected {sorted(expected)}")
    agg = {m["id"]: m.get("agg") for m in metrics}
    for col, rule in UNREAD_COLUMNS.items():
        if col in agg and agg[col] != rule:
            raise ParseError(f"{source_name}: metric {col} aggregates by {agg[col]!r}, expected {rule!r}; it is read past only as an external series")
    if agg[RATIO_COLUMN] != "ratio_sw" or any(agg[k] != "sum" for k in expected if k != RATIO_COLUMN):
        raise ParseError(f"{source_name}: metric aggregation rules changed: {agg}")


def _check_unread(data: dict, source_name: str) -> None:
    """Raise unless a column that is read past is in `cty`, `sw` and `metrics` together, or in none."""
    ids = {m.get("id") for m in data["metrics"]}
    for col in UNREAD_COLUMNS:
        where = {"cty": col in data["cty"], "sw": col in data["sw"], "metrics": col in ids}
        if len(set(where.values())) != 1:
            raise ParseError(
                f"{source_name}: {col} is in {[k for k, v in where.items() if v]} and not in {[k for k, v in where.items() if not v]}; "
                "it is read past only where all three carry it"
            )


def _period(month: str) -> tuple[date, date]:
    y, m = int(month[:4]), int(month[5:])
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


def parse_dashboard(html: str, *, vintage: str, raw_sha256: str, source_name: str = "dashboard", county_codes_path=None) -> tuple[list[StateRow], list[MechanismRow]]:
    data = extract_json(html, source_name)
    months = _check_meta(data["meta"], source_name)
    _check_metrics(data["metrics"], source_name)
    cty = _columns(data["cty"], CTY_KEYS, "cty", source_name)
    sw = _columns(data["sw"], SW_KEYS, "sw", source_name)
    _check_unread(data, source_name)

    printed = {c.get("fips"): c.get("name") for c in data["counties"]}
    if len(printed) != len(data["counties"]) or len(printed) != N_COUNTIES:
        raise ParseError(f"{source_name}: counties lists {len(data['counties'])} entries ({len(printed)} distinct), expected {N_COUNTIES}")
    try:
        check_counties(printed, county_codes_path)
    except CrosswalkError as e:
        raise ParseError(f"{source_name}: {e}") from e

    # Statewide series: one entry per month, in meta.months order.
    if [_month(m, source_name) for m in sw["YYYYMM"]] != months:
        raise ParseError(f"{source_name}: sw months differ from meta.months")
    state: dict[str, dict[str, float]] = {col: {} for col in SW_KEYS[1:]}
    for col in SW_KEYS[1:]:
        for month, v in zip(months, sw[col]):
            state[col][month] = _number(v, f"sw {col} {month}", source_name, integer=col in COUNT_MEASURES)

    # County series.
    n = len(cty["YYYYMM"])
    seen: set[tuple[str, str]] = set()
    county: dict[str, dict[tuple[str, str], float]] = {col: {} for col in CTY_KEYS[3:]}
    for i in range(n):
        month = _month(cty["YYYYMM"][i], source_name)
        fips, name = cty["FIPS_Code"][i], cty["CountyName"][i]
        if printed.get(fips) != name:
            raise ParseError(f"{source_name}: cty entry {i} is {fips!r} {name!r}, not in the counties list")
        if month not in months:
            raise ParseError(f"{source_name}: cty entry {i} month {month} is not in meta.months")
        if (month, fips) in seen:
            raise ParseError(f"{source_name}: cty repeats {fips} {name} for {month}")
        seen.add((month, fips))
        for col in CTY_KEYS[3:]:
            county[col][(month, fips)] = _number(cty[col][i], f"cty {col} {fips} {month}", source_name, integer=col in COUNT_MEASURES)
    if len(seen) != N_COUNTIES * len(months):
        missing = sorted({(m, f) for m in months for f in printed} - seen)[:3]
        raise ParseError(f"{source_name}: cty has {len(seen)} county-months, expected {N_COUNTIES * len(months)}; missing e.g. {missing}")

    # County sums must equal the state series.
    for col in COUNT_MEASURES.keys() | {BENEFITS_COLUMN}:
        for month in months:
            total = sum(county[col][(month, f)] for f in printed)
            tol = CENT_TOLERANCE if col == BENEFITS_COLUMN else 0
            if abs(total - state[col][month]) > tol:
                raise ParseError(f"{source_name}: {col} {month} counties sum to {total} but the statewide series says {state[col][month]}")

    rows: list[StateRow] = []

    def add(fips, unit, name, month, measure, value, flags=FLAGS):
        rows.append(StateRow(STATE_FIPS, fips, unit, name, month, measure, value, flags, SOURCE_ID, vintage, raw_sha256))

    def add_split(fips, unit, name, month, cell, flags=FLAGS):
        """persons_children and persons_adults from the bands and ind; cell(col) is the value."""
        children = sum(cell(c) for c in CHILD_BANDS)
        if children + sum(cell(c) for c in ADULT_BANDS) != cell("ind"):
            flags = flags + ("component_mismatch",)
        flags = flags + ("derived",)
        add(fips, unit, name, month, "persons_children", children, flags)
        add(fips, unit, name, month, "persons_adults", cell("ind") - children, flags)

    mech: list[MechanismRow] = []

    def add_ratio(fips, unit, name, month, value, flags=FLAGS):
        start, end = _period(month)
        mech.append(MechanismRow(STATE_FIPS, fips, unit, name, "month", start, end, RATIO_MEASURE, float(value), "usd", flags, SOURCE_ID, vintage, raw_sha256))

    for month in months:
        for fips in sorted(printed):
            unit, name = f"{SOURCE_ID}:{fips}", printed[fips]
            for col, measure in COUNT_MEASURES.items():
                add(fips, unit, name, month, measure, county[col][(month, fips)])
            add_split(fips, unit, name, month, lambda col: county[col][(month, fips)])
            dollars = round(county[BENEFITS_COLUMN][(month, fips)])
            add(fips, unit, name, month, "benefits_usd", dollars)
            add_ratio(fips, unit, name, month, county[RATIO_COLUMN][(month, fips)])
        for col, measure in COUNT_MEASURES.items():
            add(None, STATE_UNIT_ID, STATE_NAME, month, measure, state[col][month], ("state_total",))
        add_split(None, STATE_UNIT_ID, STATE_NAME, month, lambda col: state[col][month], ("state_total",))
        dollars = round(state[BENEFITS_COLUMN][month])
        add(None, STATE_UNIT_ID, STATE_NAME, month, "benefits_usd", dollars, ("state_total",))
        add_ratio(None, STATE_UNIT_ID, STATE_NAME, month, state[RATIO_COLUMN][month], ("state_total",))
    return rows, mech
