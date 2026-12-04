"""Parse South Dakota's SNAP county counts: the Power BI dashboard, and the monthly PDFs that check it.

The dashboard is the panel series (decided 2026-10-15): one live vintage
under one definition, July 2021 to the latest month, so it reaches the
headline months the PDFs stop short of. The PDFs (January 2023 to March
2026, Wayback only) are the archived check: the same count computed when
each month was published. They run about 0.1% below the dashboard
(docs/sources/sd.md), so the two are compared cell by cell and never
spliced, and there is no `series_break`.

Dashboard (fetch/sd.py has the query). A querydata response is Power BI's
compressed DSR: rows in `DS[0].PH[0].DM0`, the first carrying the column
schema `S`; an `R` bitmask marks cells repeated from the row before and a
`Ø` bitmask null cells, and a column with `DN` holds indexes into
`ValueDicts`. Columns are matched to SELECT_NAMES through the response's
own descriptor. One file per month holds the 66 counties; one statewide
file holds every month's state figure, which becomes the `sd:state` row
(`state_total`, `component_mismatch` where the counties do not sum to it).
Measures: households (distinct case numbers), persons (distinct
recipients), benefits_usd (each case's payment once).

PDF, two pages, one table, headers repeated on each page:

    Supplemental Nutrition Assistance Program Data
    Households Participating
    Average Monthly Benefit per Household is $395.94
    July 2025 Data
    Totals Adults Children
    County Households Persons 18 & Over Under 18 Total
    State Totals 37,543 74,956 41,404 33,552 $ 1 4,864,904
    Aurora 33 71 36 35 $ 1 1,951
    ...
    ~SNAP Emergency Allotment & P-EBT expenditures are not included.

pdfplumber splits the dollar column with stray spaces after the `$`; they
are removed before the amount is read. Oglala Lakota sits in Shannon's old
alphabetical place, so rows are matched by name. Measures: households,
persons, persons_adults (18 and over), persons_children (under 18),
benefits_usd (excluding emergency allotments and P-EBT, by the footnote).

The parsed panel table takes households, persons and benefits_usd from the
dashboard for every month, and persons_adults and persons_children from the
PDF for the months a PDF covers, flagged `pdf_series`: the dashboard's own
age split puts the line at 18 and under, not under 18.

Refused: a header line that changed; a title month that is not the month
the file was captured as; a row that is not a South Dakota county or State
Totals, or appears twice; a county missing; adults plus children not equal
to persons; counties not summing to State Totals, or a printed average
benefit the totals do not give; a DSR that is incomplete, carries an error,
names columns other than SELECT_NAMES, holds more than one month, or a
count that is not a whole number.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import re
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

from snap_panel.crosswalk.counties import counties_for_state
from snap_panel.fetch.sd import MONTHS, SELECT_NAMES
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "sd"
STATE_FIPS = "46"
STATE_UNIT_ID = "sd:state"
STATE_ROW_NAME = "State Totals"
DASHBOARD_MEASURES = ("households", "persons", "benefits_usd")
PDF_MEASURES = ("households", "persons", "persons_adults", "persons_children", "benefits_usd")
PDF_ONLY_MEASURES = ("persons_adults", "persons_children")  # carried into the panel table from the PDF
COMPARED_MEASURES = ("households", "persons", "benefits_usd")

HEADER = (
    re.compile(r"Supplemental Nutrition Assistance Program Data"),
    re.compile(r"Households Participating"),
    re.compile(r"Average Monthly Benefit per Household is \$([\d,]+\.\d{2})"),
    re.compile(r"([A-Z][a-z]+) (\d{4}) Data"),  # the month in full, or from August 2024 to April 2025 shortened ("Sept")
    re.compile(r"Totals Adults Children"),
    re.compile(r"County Households Persons 18 & Over Under 18 Total"),
)
FOOTNOTE = "~SNAP Emergency Allotment & P-EBT expenditures are not included."
HYPHENS = str.maketrans({"\u2010": "-"})  # some months print the footnote's hyphen as U+2010
_ROW = re.compile(r"^(?P<name>[A-Za-z][A-Za-z .]*?) (?P<n>(?:[\d,]+ ){4})(?:\$(?P<usd>[\d ,]+)|(?P<blank>a))$")
# (month, county) whose dollar cell is printed as a lone "a" with no amount;
# read as null with `source_defect`. Any other unreadable cell is refused.
PRINTED_WITHOUT_DOLLARS = {("2025-10", "Sully")}
_GROUPED = re.compile(r"^\d{1,3}(?:,\d{3})*$")


def _month_number(word: str, where: str) -> int:
    """1-12 from a month name in full or shortened to three or more letters ("Sept")."""
    hits = [i for i, name in enumerate(MONTHS, 1) if name == word or (len(word) >= 3 and name.startswith(word))]
    if len(hits) != 1:
        raise ParseError(f"{where}: {word!r} is not a month")
    return hits[0]


def _number(text: str, where: str) -> int:
    if not _GROUPED.match(text):
        raise ParseError(f"{where}: not a number: {text!r}")
    return int(text.replace(",", ""))


def _counties(county_codes_path: Path | None) -> dict[str, str]:
    """Census name without ' County' -> five-digit FIPS, for South Dakota."""
    return {name: c.county_fips for name, c in counties_for_state(STATE_FIPS, county_codes_path).items()}


def _row(unit: str, fips: str | None, name: str, month: str, measure: str, value: int, flags: tuple[str, ...], vintage: str, sha: str) -> StateRow:
    return StateRow(STATE_FIPS, fips, unit, name, month, measure, value, flags, SOURCE_ID, vintage, sha)


# --- PDF ---------------------------------------------------------------------------------------


@dataclass(frozen=True)
class PdfMonth:
    month: str
    average_benefit: str  # as printed
    cells: dict[str, tuple[int | None, ...]]  # printed name -> PDF_MEASURES values; State Totals included


def read_pdf(data: bytes, *, label: str = "sd PDF") -> PdfMonth:
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        pages = [(p.extract_text() or "").splitlines() for p in pdf.pages]
    if not pages:
        raise ParseError(f"{label}: no pages")
    month = average = None
    cells: dict[str, tuple[int, ...]] = {}
    footnote = False
    for n, lines in enumerate(pages, 1):
        lines = [ln.strip() for ln in lines if ln.strip()]
        if len(lines) < len(HEADER):
            raise ParseError(f"{label} page {n}: {len(lines)} lines, header missing")
        for i, pat in enumerate(HEADER):
            m = pat.fullmatch(lines[i])
            if not m:
                raise ParseError(f"{label} page {n}: header line {i + 1} is {lines[i]!r}")
            if i == 2:
                if average not in (None, m.group(1)):
                    raise ParseError(f"{label} page {n}: average benefit {m.group(1)} differs from page 1's {average}")
                average = m.group(1)
            if i == 3:
                page_month = f"{m.group(2)}-{_month_number(m.group(1), f'{label} page {n}'):02d}"
                if month not in (None, page_month):
                    raise ParseError(f"{label} page {n}: titled {page_month}, page 1 {month}")
                month = page_month
        for line in lines[len(HEADER) :]:
            if footnote:
                raise ParseError(f"{label} page {n}: a line after the footnote: {line!r}")
            if line.translate(HYPHENS) == FOOTNOTE:
                footnote = True
                continue
            m = _ROW.match(line)
            if not m:
                raise ParseError(f"{label} page {n}: not a county row: {line!r}")
            name = m.group("name")
            where = f"{label} {name}"
            counts = [_number(t, where) for t in m.group("n").split()]
            if m.group("blank"):
                if (month, name) not in PRINTED_WITHOUT_DOLLARS:
                    raise ParseError(f"{where}: dollar cell printed as {m.group('blank')!r}, not an amount")
                usd = None
            else:
                usd = _number(m.group("usd").replace(" ", ""), where)
            if name in cells:
                raise ParseError(f"{where}: appears twice")
            cells[name] = (*counts, usd)
    if not footnote:
        raise ParseError(f"{label}: footnote {FOOTNOTE!r} not found")
    return PdfMonth(month, average, cells)


def parse_pdf(data: bytes, *, vintage: str, raw_sha256: str, expected_month: str | None = None, county_codes_path: Path | None = None, label: str = "sd PDF") -> list[StateRow]:
    """expected_month: YYYY-MM from the captured URL; a PDF titled otherwise is refused."""
    pm = read_pdf(data, label=label)
    if expected_month is not None and pm.month != expected_month:
        raise ParseError(f"{label}: titled {pm.month}, captured as {expected_month}")
    counties = _counties(county_codes_path)
    total = pm.cells.get(STATE_ROW_NAME)
    if total is None:
        raise ParseError(f"{label}: no {STATE_ROW_NAME!r} row")
    unknown = sorted(set(pm.cells) - set(counties) - {STATE_ROW_NAME})
    if unknown:
        raise ParseError(f"{label}: not South Dakota counties: {unknown}")
    missing = sorted(set(counties) - set(pm.cells))
    if missing:
        raise ParseError(f"{label}: counties missing: {missing}")
    for name, v in pm.cells.items():
        if v[2] + v[3] != v[1]:
            raise ParseError(f"{label} {name}: adults {v[2]} + children {v[3]} != persons {v[1]}")
    if None in total:
        raise ParseError(f"{label}: {STATE_ROW_NAME} has no dollar amount")
    sums = tuple(sum(v[i] or 0 for name, v in pm.cells.items() if name != STATE_ROW_NAME) for i in range(len(PDF_MEASURES)))
    blank = any(v[4] is None for v in pm.cells.values())
    if sums[:4] != total[:4] or (sums[4] != total[4] if not blank else sums[4] >= total[4]):
        raise ParseError(f"{label}: counties sum to {sums}, {STATE_ROW_NAME} is {total}")
    if f"{total[4] / total[0]:,.2f}" != pm.average_benefit:
        raise ParseError(f"{label}: ${total[4]:,} over {total[0]:,} households is not the printed average ${pm.average_benefit}")
    rows = []
    for name, values in pm.cells.items():
        unit, fips, flags = (STATE_UNIT_ID, None, ("state_total",)) if name == STATE_ROW_NAME else (f"sd:{counties[name]}", counties[name], ())
        rows += [_row(unit, fips, name, pm.month, m, v, flags + (("source_defect",) if v is None else ()), vintage, raw_sha256) for m, v in zip(PDF_MEASURES, values)]
    return rows


# --- dashboard ---------------------------------------------------------------------------------


def decode_dsr(doc: dict, label: str = "sd querydata", select_names: tuple[str, ...] = SELECT_NAMES) -> list[dict[str, object]]:
    """Rows of a querydata response as dicts keyed by the query's Select names.

    `select_names` are the names the caller's query gave its columns; Georgia's parser decodes its own
    table with this (parse/ga.py)."""
    try:
        result = doc["results"][0]["result"]
        data = result["data"]
    except (KeyError, IndexError, TypeError) as e:
        raise ParseError(f"{label}: no results[0].result.data") from e
    if "error" in result or "error" in data.get("dsr", {}):
        raise ParseError(f"{label}: the query failed: {json.dumps(result)[:300]}")
    names = {s["Value"]: s["Name"] for s in data["descriptor"]["Select"]}
    unknown = sorted(set(names.values()) - set(select_names))
    if unknown:
        raise ParseError(f"{label}: columns {unknown} are not among {select_names}")
    dsr = data["dsr"]
    if len(dsr["DS"]) != 1:
        raise ParseError(f"{label}: {len(dsr['DS'])} data sets, expected one")
    ds = dsr["DS"][0]
    if not ds.get("IC", False):
        raise ParseError(f"{label}: the result is incomplete (IC false); the window cut it short")
    if len(ds["PH"]) != 1 or set(ds["PH"][0]) != {"DM0"}:
        raise ParseError(f"{label}: unexpected shape {list(ds['PH'][0])}")
    value_dicts = ds.get("ValueDicts", {})
    schema: list[dict] | None = None
    prev: list[object] = []
    out = []
    for n, row in enumerate(ds["PH"][0]["DM0"]):
        if "S" in row:
            schema = row["S"]
        if schema is None:
            raise ParseError(f"{label} row {n}: no schema yet")
        repeated, null = row.get("R", 0), row.get("Ø", 0)
        given = list(row.get("C", []))
        vals: list[object] = []
        for i, col in enumerate(schema):
            if repeated >> i & 1:
                vals.append(prev[i])
            elif null >> i & 1:
                vals.append(None)
            else:
                if not given:
                    raise ParseError(f"{label} row {n}: too few cells for the schema")
                v = given.pop(0)
                if "DN" in col and isinstance(v, int):
                    v = value_dicts[col["DN"]][v]
                vals.append(v)
        if given:
            raise ParseError(f"{label} row {n}: {len(given)} cells left over")
        prev = vals
        out.append({names[col["N"]]: v for col, v in zip(schema, vals)})
    return out


def epoch_month(ms: object) -> str:
    """YYYY-MM from a BENEFIT PERIOD value: epoch milliseconds at midnight UTC on the first of a month."""
    if not isinstance(ms, int):
        raise ParseError(f"BENEFIT PERIOD {ms!r} is not epoch milliseconds")
    d = dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc)
    if (d.day, d.hour, d.minute, d.second) != (1, 0, 0, 0):
        raise ParseError(f"BENEFIT PERIOD {d.isoformat()} is not the first of a month")
    return f"{d.year:04d}-{d.month:02d}"


def _whole(v: object, where: str) -> int:
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise ParseError(f"{where}: not a number: {v!r}")
    try:
        f = float(v)
    except ValueError as e:
        raise ParseError(f"{where}: not a number: {v!r}") from e
    if not f.is_integer() or f < 0:
        raise ParseError(f"{where}: not a whole non-negative number: {v!r}")
    return int(f)


def parse_dashboard_state(data: bytes, *, label: str = "sd statewide querydata") -> dict[str, tuple[int, int, int]]:
    """Benefit month -> statewide (households, persons, benefits_usd)."""
    out = {}
    for r in decode_dsr(json.loads(data), label):
        if set(r) != {"benefit_period", "households", "persons", "benefits_usd"}:
            raise ParseError(f"{label}: columns {sorted(r)}")
        month = epoch_month(r["benefit_period"])
        if month in out:
            raise ParseError(f"{label}: {month} twice")
        out[month] = tuple(_whole(r[m], f"{label} {month} {m}") for m in DASHBOARD_MEASURES)
    return dict(sorted(out.items()))


def parse_dashboard_month(
    data: bytes, *, vintage: str, raw_sha256: str, state: tuple[int, int, int] | None = None, state_sha256: str | None = None,
    county_codes_path: Path | None = None, label: str = "sd querydata",
) -> list[StateRow]:
    """One month's 66 county rows; with `state` (that month's statewide figure), also the `sd:state` row."""
    counties = _counties(county_codes_path)
    rows = decode_dsr(json.loads(data), label)
    months = {epoch_month(r.get("benefit_period")) for r in rows}
    if len(months) != 1:
        raise ParseError(f"{label}: months {sorted(months)}, expected one")
    month = months.pop()
    out: list[StateRow] = []
    seen: set[str] = set()
    sums = [0, 0, 0]
    for r in rows:
        name = r.get("county")
        if name not in counties:
            raise ParseError(f"{label} {month}: {name!r} is not a South Dakota county")
        if name in seen:
            raise ParseError(f"{label} {month}: {name} appears twice")
        seen.add(name)
        vals = [_whole(r[m], f"{label} {month} {name} {m}") for m in DASHBOARD_MEASURES]
        for i, v in enumerate(vals):
            sums[i] += v
        fips = counties[name]
        out += [_row(f"sd:{fips}", fips, name, month, m, v, (), vintage, raw_sha256) for m, v in zip(DASHBOARD_MEASURES, vals)]
    missing = sorted(set(counties) - seen)
    if missing:
        raise ParseError(f"{label} {month}: counties missing: {missing}")
    if state is not None:
        flags = ("state_total",) + (("component_mismatch",) if tuple(sums) != tuple(state) else ())
        out += [_row(STATE_UNIT_ID, None, "State", month, m, v, flags, vintage, state_sha256 or raw_sha256) for m, v in zip(DASHBOARD_MEASURES, state)]
    return out


# --- the two together --------------------------------------------------------------------------


def panel_rows(dashboard: list[StateRow], pdf: list[StateRow]) -> list[StateRow]:
    """The dashboard's rows, plus the PDF's adults and children for the months a PDF covers, flagged `pdf_series`."""
    extra = [
        StateRow(r.state_fips, r.county_fips, r.source_unit_id, r.source_unit_name, r.month, r.measure, r.value, r.flags + ("pdf_series",), r.source_id, r.vintage, r.raw_sha256)
        for r in pdf if r.measure in PDF_ONLY_MEASURES
    ]
    return dashboard + extra


@dataclass(frozen=True)
class Comparison:
    """PDF against dashboard, county by county, for each measure both carry."""
    months: int
    pdf_only: list[str]  # months with a PDF and no dashboard month
    by_measure: dict[str, dict[str, float]]  # measure -> cells, median_abs_rel, max_abs_rel, state_min, state_max, dashboard_below, over_1pct
    worst: dict[str, tuple[str, str, int, int]]  # measure -> (month, unit, pdf, dashboard)

    def summary(self) -> str:
        lines = [f"PDF vs dashboard, {self.months} months" + (f"; PDF months with no dashboard month: {self.pdf_only}" if self.pdf_only else "")]
        for m, s in self.by_measure.items():
            w = self.worst[m]
            lines.append(
                f"  {m}, {int(s['cells'])} county-months: |dashboard/PDF - 1| median {s['median_abs_rel']:.4%}, max {s['max_abs_rel']:.4%} ({w[0]} {w[1]}: PDF {w[2]}, dashboard {w[3]}); "
                f"state ratio {s['state_min']:.4f} to {s['state_max']:.4f}; dashboard below PDF in {int(s['dashboard_below'])} cells; over 1% in {int(s['over_1pct'])}"
            )
        return "\n".join(lines)


def compare(dashboard: list[StateRow], pdf: list[StateRow]) -> Comparison:
    dash = {(r.month, r.source_unit_id, r.measure): r.value for r in dashboard}
    pdfc = {(r.month, r.source_unit_id, r.measure): r.value for r in pdf if r.measure in COMPARED_MEASURES and r.value is not None}
    pdf_months = sorted({k[0] for k in pdfc})
    dash_months = {k[0] for k in dash}
    by_measure, worst = {}, {}
    for m in COMPARED_MEASURES:
        rel, below, state = [], 0, []
        best = None
        for (month, unit, measure), pv in pdfc.items():
            if measure != m or month not in dash_months:
                continue
            dv = dash[(month, unit, measure)]
            if unit == STATE_UNIT_ID:
                state.append(dv / pv)
                continue
            r = abs(dv / pv - 1) if pv else (0.0 if dv == 0 else float("inf"))
            rel.append(r)
            below += dv < pv
            if best is None or r > best[0]:
                best = (r, (month, unit, pv, dv))
        rel.sort()
        by_measure[m] = {
            "cells": len(rel), "max_abs_rel": rel[-1], "median_abs_rel": rel[len(rel) // 2], "state_min": min(state), "state_max": max(state),
            "dashboard_below": below, "over_1pct": sum(r > 0.01 for r in rel),
        }
        worst[m] = best[1]
    return Comparison(len([m for m in pdf_months if m in dash_months]), [m for m in pdf_months if m not in dash_months], by_measure, worst)
