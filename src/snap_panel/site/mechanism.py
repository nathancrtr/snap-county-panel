"""The v1.1 mechanism panels' data (docs/site/design.md, *Applications
and closures*): one block per panel in the state file of Louisiana, California and
North Carolina, statewide only. Python computes every share, rate and net; the
page draws the rows.

A panel's rows run from the page's axis start (January 2025, or March 2024
for California's renewal cohorts) to the page's axis end, wherever the
source has the month; its chart starts at `axis_start`, the month of its
first drawn row (decided 2026-10-23). Each row carries:

- `values`: the counts the panel draws and tabulates, as the source prints
  them, and the computed shares (in percent), rates and nets, each null when
  any input is null or its denominator is zero;
- `flags`: the row's own flags, union over the panel's inputs; the flags every
  row carries (`state_total`, `closure_effective_month`, `cohort_month`,
  `includes_state_funded`) are said once in the panel's `flags`;
- `drawn`: false when a drawn input carries one of NOT_DRAWN (a partial month,
  whose Statewide figure is the sum of the units that reported; a source
  defect; a month outside the comparable series) or every drawn value is
  null. A row that is not drawn has every value null, as a partial month has
  no state value on the rest of the page, and keeps its flags. In a panel of
  lines, a month held back by a source defect alone is drawn for the lines the
  defect does not reach (decided 2026-12-22): every value computed from a wrong
  input is null, so its line has a gap, and the row is drawn while one line has
  a value. A stack is a sum, so a stacked panel still drops the whole month;
- `missing_units`: for a partial month, the units flagged `not_reported` on the
  panel's inputs, for the note under the panel;
- `segment`: as on the rest of the page, `series`, `before_series_break` or
  `after_series_break`. A break (`series_break` on a drawn input) at or before
  July 2025 puts the months before it `before_series_break`, never drawn;
  one after July 2025 puts the months from it
  `after_series_break`, drawn as a segment of their own. A panel has at most
  one break.

California's renewal cohorts are dated by the month the reports fell due
by the form's rule, four months before the CF 18's Report Month
(parse/ca_cf18.py, which says where the rule does not hold), and a cohort's
outcomes are counted through that Report Month, so every cohort published
has all four months of outcomes counted.

North Carolina's timeliness is read from the interim mechanism table
`nc_mechanism`, the one exception to the data contract's rule that every
number is a panel value or a difference or ratio of two (decided
2026-10-23): its weekly share computed from its timely and untimely counts,
which equals the share it publishes. California's two timeliness rates are
computed from the CF 296 rows in the panel (decided 2026-12-04); the
dashboard that prints them is no longer read.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Callable

import polars as pl

from snap_panel.parse.ca_cf18 import CA_RENEWAL_KINDS, CA_SUBMITTED
from snap_panel.parse.la import LA_CATEGORIES, LA_PROCEDURAL
from snap_panel.panel import BASELINE_MONTH

STATE_TOTAL = "state_total"
NOT_DRAWN = ("partial_month", "source_defect", "before_series_break", "suppressed")


def _share(num: str, den: str | tuple[str, ...]) -> Callable[[dict], float | None]:
    dens = (den,) if isinstance(den, str) else den

    def f(v: dict) -> float | None:
        if v.get(num) is None or any(v.get(d) is None for d in dens):
            return None
        total = sum(v[d] for d in dens)
        return 100.0 * v[num] / total if total else None
    return f


def _rest_share(part: str, whole: str) -> Callable[[dict], float | None]:
    """100 * (whole - part) / whole: the share of the whole that is not the part."""
    def f(v: dict) -> float | None:
        if v.get(part) is None or v.get(whole) is None:
            return None
        return 100.0 * (v[whole] - v[part]) / v[whole] if v[whole] else None
    return f


def _sum(*keys: str) -> Callable[[dict], int | None]:
    return lambda v: None if any(v.get(k) is None for k in keys) else sum(v[k] for k in keys)


def _diff(a: str, b: str) -> Callable[[dict], int | None]:
    return lambda v: None if v.get(a) is None or v.get(b) is None else v[a] - v[b]


@dataclass(frozen=True)
class Computed:
    key: str
    inputs: tuple[str, ...]
    fn: Callable[[dict], float | int | None]


@dataclass(frozen=True)
class PanelSpec:
    id: str
    source: str  # "panel" or "nc_mechanism"
    kind: str  # "stacked" or "lines"
    unit: str  # "count" or "percent"
    period: str  # "month" or "week"
    month_meaning: str  # "effective", "report" or "cohort"
    series: tuple[str, ...]  # drawn, in order (a stacked panel's base first)
    table: tuple[str, ...]  # tabulated, in order, after the series
    computed: tuple[Computed, ...] = ()
    every_row: tuple[str, ...] = (STATE_TOTAL,)
    axis_start: str | None = None  # the page's axis start when None
    counts: tuple[str, ...] = field(default=())  # mechanism-table measures that are whole counts

    def inputs(self) -> list[str]:
        """The source measures the panel reads, in a stable order."""
        made = {c.key: c for c in self.computed}
        out: list[str] = []
        for k in (*self.series, *self.table):
            for m in (made[k].inputs if k in made else (k,)):
                if m not in out and m not in made:
                    out.append(m)
        return out

    def drawn_inputs(self) -> list[str]:
        made = {c.key: c for c in self.computed}
        out: list[str] = []
        for k in self.series:
            for m in (made[k].inputs if k in made else (k,)):
                if m not in out:
                    out.append(m)
        return out


_LA_CATEGORY_KEYS = tuple(f"closures_{c}_total" for c in ("procedural", *(c for c in LA_CATEGORIES if c != "procedural")))
_SUBMITTED = {k: tuple(f"renewals_{c}_{k}" for c in CA_SUBMITTED) for k in CA_RENEWAL_KINDS}
_INELIGIBLE = {k: tuple(f"renewals_{c}_{k}" for c in CA_SUBMITTED if c.endswith("_ineligible")) for k in CA_RENEWAL_KINDS}
_DUE = tuple(f"renewals_due_{k}" for k in CA_RENEWAL_KINDS)
_ALL_SUBMITTED = tuple(m for k in CA_RENEWAL_KINDS for m in _SUBMITTED[k])
_ALL_INELIGIBLE = tuple(m for k in CA_RENEWAL_KINDS for m in _INELIGIBLE[k])


def _not_submitted_share(due: tuple[str, ...], submitted: tuple[str, ...]) -> Callable[[dict], float | None]:
    def f(v: dict) -> float | None:
        if any(v.get(k) is None for k in (*due, *submitted)):
            return None
        d = sum(v[k] for k in due)
        return 100.0 * (d - sum(v[k] for k in submitted)) / d if d else None
    return f


def _ineligible_share(ineligible: tuple[str, ...], submitted: tuple[str, ...]) -> Callable[[dict], float | None]:
    def f(v: dict) -> float | None:
        if any(v.get(k) is None for k in (*ineligible, *submitted)):
            return None
        s = sum(v[k] for k in submitted)
        return 100.0 * sum(v[k] for k in ineligible) / s if s else None
    return f


PANELS: dict[str, tuple[PanelSpec, ...]] = {
    "la": (
        PanelSpec(
            id="la_closures", source="panel", kind="stacked", unit="count", period="month", month_meaning="effective",
            series=_LA_CATEGORY_KEYS,
            table=("closures_total", "procedural_share_pct", *LA_PROCEDURAL, "closures_abawd_work_requirement"),
            computed=(Computed("procedural_share_pct", ("closures_procedural_total", "closures_total"),
                               _share("closures_procedural_total", "closures_total")),),
            every_row=(STATE_TOTAL, "closure_effective_month"),
        ),
        PanelSpec(
            id="la_applications", source="panel", kind="lines", unit="count", period="month", month_meaning="report",
            series=("applications_certified", "applications_rejected"),
            table=("applications", "certification_rate_pct"),
            computed=(Computed("certification_rate_pct", ("applications_certified", "applications_rejected"),
                               _share("applications_certified", ("applications_certified", "applications_rejected"))),),
        ),
    ),
    "ca": (
        PanelSpec(
            id="ca_applications", source="panel", kind="lines", unit="count", period="month", month_meaning="report",
            series=("applications", "applications_approved", "denials"),
            table=("denials_procedural", "approval_rate_pct", "procedural_denial_share_pct"),
            computed=(
                Computed("approval_rate_pct", ("applications_approved", "denials"), _share("applications_approved", ("applications_approved", "denials"))),
                Computed("procedural_denial_share_pct", ("denials_procedural", "denials"), _share("denials_procedural", "denials")),
            ),
            every_row=(STATE_TOTAL, "includes_state_funded"),
        ),
        PanelSpec(
            id="ca_flows", source="panel", kind="lines", unit="count", period="month", month_meaning="report",
            series=("cases_added", "closures"),
            table=("net_flow",),
            computed=(Computed("net_flow", ("cases_added", "closures"), _diff("cases_added", "closures")),),
            every_row=(STATE_TOTAL, "includes_state_funded"),
        ),
        PanelSpec(
            id="ca_renewals", source="panel", kind="lines", unit="percent", period="month", month_meaning="cohort",
            series=("not_submitted_share_pct", "ineligible_share_pct"),
            table=("renewals_due", "renewals_not_submitted", "renewals_ineligible",
                   "sar7_not_submitted_share_pct", "rrr_not_submitted_share_pct"),
            computed=(
                Computed("not_submitted_share_pct", (*_DUE, *_ALL_SUBMITTED), _not_submitted_share(_DUE, _ALL_SUBMITTED)),
                Computed("ineligible_share_pct", (*_ALL_INELIGIBLE, *_ALL_SUBMITTED), _ineligible_share(_ALL_INELIGIBLE, _ALL_SUBMITTED)),
                Computed("renewals_due", _DUE, _sum(*_DUE)),
                Computed("renewals_not_submitted", (*_DUE, *_ALL_SUBMITTED),
                         lambda v: None if any(v.get(k) is None for k in (*_DUE, *_ALL_SUBMITTED))
                         else sum(v[k] for k in _DUE) - sum(v[k] for k in _ALL_SUBMITTED)),
                Computed("renewals_ineligible", _ALL_INELIGIBLE, _sum(*_ALL_INELIGIBLE)),
                Computed("sar7_not_submitted_share_pct", ("renewals_due_sar7", *_SUBMITTED["sar7"]),
                         _not_submitted_share(("renewals_due_sar7",), _SUBMITTED["sar7"])),
                Computed("rrr_not_submitted_share_pct", ("renewals_due_rrr", *_SUBMITTED["rrr"]),
                         _not_submitted_share(("renewals_due_rrr",), _SUBMITTED["rrr"])),
            ),
            every_row=(STATE_TOTAL, "cohort_month", "includes_state_funded"),
            axis_start="2024-03",  # the cohort of the FY 2024-25 file's first Report Month, July 2024
        ),
        # The two rates CDSS's dashboard prints, computed from the CF 296 cells they are
        # ratios of (decided 2026-12-04), so the panel's flags hold: Item 2.a.1 over 2.a
        # and Item 3.a.1 over 3.a.
        PanelSpec(
            id="ca_timeliness", source="panel", kind="lines", unit="percent", period="month", month_meaning="report",
            series=("approved_timely_30d_pct", "expedited_issued_1_3d_pct"),
            table=(),
            computed=(
                Computed("approved_timely_30d_pct", ("applications_approved", "applications_approved_over_30d"),
                         _rest_share("applications_approved_over_30d", "applications_approved")),
                Computed("expedited_issued_1_3d_pct", ("applications_expedited_issued_1_3d", "applications_expedited_entitled"),
                         _share("applications_expedited_issued_1_3d", "applications_expedited_entitled")),
            ),
        ),
    ),
    "nc": (
        PanelSpec(
            id="nc_timeliness", source="nc_mechanism", kind="lines", unit="percent", period="week", month_meaning="report",
            series=("timely_share_pct",),
            table=("apps_timely_all", "apps_untimely_all", "timely_expedited_share_pct", "timely_not_expedited_share_pct"),
            computed=(
                Computed("timely_share_pct", ("apps_timely_all", "apps_untimely_all"),
                         _share("apps_timely_all", ("apps_timely_all", "apps_untimely_all"))),
                Computed("timely_expedited_share_pct", ("apps_timely_expedited", "apps_untimely_expedited"),
                         _share("apps_timely_expedited", ("apps_timely_expedited", "apps_untimely_expedited"))),
                Computed("timely_not_expedited_share_pct", ("apps_timely_not_expedited", "apps_untimely_not_expedited"),
                         _share("apps_timely_not_expedited", ("apps_timely_not_expedited", "apps_untimely_not_expedited"))),
            ),
            counts=("apps_timely_all", "apps_untimely_all", "apps_timely_expedited", "apps_untimely_expedited",
                    "apps_timely_not_expedited", "apps_untimely_not_expedited"),
        ),
    ),
}


class MechanismError(ValueError):
    pass


@dataclass
class _Cell:
    value: int | float | None
    flags: list[str]
    raw: tuple[str, str] | None = None  # the hash and vintage of the archived file it was read from


def _month_end(month: str) -> date:
    y, m = int(month[:4]), int(month[5:])
    return date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)


def _cells_from_panel(panel: pl.DataFrame, st: str, measures: list[str]) -> tuple[dict[str, dict[str, _Cell]], pl.DataFrame]:
    src = panel.filter((pl.col("source_id") == st) & pl.col("measure").is_in(measures))
    state = src.filter(pl.col("source_unit_id") == f"{st}:state")
    cells: dict[str, dict[str, _Cell]] = {}
    for r in state.iter_rows(named=True):
        cells.setdefault(r["month"], {})[r["measure"]] = _Cell(r["value"], list(r["flags"]), (r["raw_sha256"], r["vintage"]))
    return cells, src.filter(pl.col("source_unit_id") != f"{st}:state")


def _cells_from_table(table: pl.DataFrame, st: str, spec: PanelSpec, measures: list[str]) -> tuple[dict[str, dict[str, _Cell]], dict[str, str]]:
    rows = table.filter((pl.col("source_unit_id") == f"{st}:state") & pl.col("measure").is_in(measures)
                        & (pl.col("period_type") == spec.period))
    cells: dict[str, dict[str, _Cell]] = {}
    ends: dict[str, str] = {}
    for r in rows.iter_rows(named=True):
        key = r["period_start"].isoformat() if spec.period == "week" else r["period_start"].strftime("%Y-%m")
        value = r["value"]
        if value is not None and r["measure"] in spec.counts:
            if value != int(value):
                raise MechanismError(f"[{st}] {spec.id}: {r['measure']} {key} is not a whole count: {value}")
            value = int(value)
        cells.setdefault(key, {})[r["measure"]] = _Cell(value, list(r["flags"] or []), (r["raw_sha256"], r["vintage"]))
        ends[key] = r["period_end"].isoformat()
    return cells, ends


def build_panel(spec: PanelSpec, st: str, cells: dict[str, dict[str, _Cell]], axis: dict,
                units: pl.DataFrame | None = None, ends: dict[str, str] | None = None) -> dict:
    """One panel's block from the statewide cells (period -> measure -> cell)."""
    start = spec.axis_start or axis["start"]
    made = {c.key: c for c in spec.computed}
    inputs, drawn_inputs = spec.inputs(), spec.drawn_inputs()
    if spec.period == "week":
        lo, hi = date.fromisoformat(f"{start}-01"), _month_end(axis["end"])
        periods = sorted(p for p in cells if (ends or {}).get(p) and date.fromisoformat(ends[p]) >= lo and date.fromisoformat(p) <= hi)
    else:
        periods = sorted(p for p in cells if start <= p <= axis["end"])
    every = set(spec.every_row)
    breaks = sorted({p for p in periods for m in drawn_inputs if "series_break" in (cells[p].get(m) or _Cell(None, [])).flags})
    if len(breaks) > 1:
        raise MechanismError(f"[{st}] {spec.id}: more than one series break {breaks}")

    def segment(p: str) -> str:
        if not breaks:
            return "series"
        b = breaks[0]
        if b <= BASELINE_MONTH:
            return "before_series_break" if p < b else "series"
        return "after_series_break" if p >= b else "series"

    rows = []
    for p in periods:
        c = cells[p]
        raw = {m: (c[m].value if m in c else None) for m in inputs}
        flags = sorted({f for m in inputs if m in c for f in c[m].flags} - every)
        drawn_flags = {f for m in drawn_inputs if m in c for f in c[m].flags}
        values = {**raw, **{k: made[k].fn(raw) for k in made}}
        keep = (*spec.series, *spec.table)
        values = {k: values[k] for k in keep}
        blocking = drawn_flags & set(NOT_DRAWN)
        if spec.kind == "lines" and blocking == {"source_defect"}:
            wrong = {m for m in drawn_inputs if m in c and "source_defect" in c[m].flags}
            values = {k: None if wrong & set(made[k].inputs if k in made else (k,)) else v for k, v in values.items()}
            blocking = set()
        drawn = (not blocking and segment(p) != "before_series_break"
                 and any(values[k] is not None for k in spec.series))
        missing: list[str] = []
        if "partial_month" in drawn_flags and units is not None:
            missing = sorted(units.filter((pl.col("month") == p) & pl.col("measure").is_in(drawn_inputs)
                                          & pl.col("flags").list.contains("not_reported"))["source_unit_id"].unique().to_list())
        rows.append({
            "period": p,
            "period_end": (ends or {}).get(p) if spec.period == "week" else None,
            "values": values if drawn else dict.fromkeys(keep),
            "flags": flags,
            "drawn": drawn,
            "missing_units": missing,
            "segment": segment(p),
            "raw": sorted({c[m].raw for m in inputs if m in c and c[m].raw}),  # site/data.py puts the files' paths in its place
        })
    seen_every = sorted({f for p in periods for m in inputs if m in cells[p] for f in cells[p][m].flags} & every)
    return {
        "id": spec.id,
        "kind": spec.kind,
        "unit": spec.unit,
        "period": spec.period,
        "month_meaning": spec.month_meaning,
        "source": f"{spec.source}:{st}:state" if spec.source != "panel" else f"{st}:state",
        # The chart starts at the first drawn month (decided 2026-10-23); the rows before it
        # stay, for the table and the note on the months not drawn.
        "axis_start": next(((r["period_end"] or r["period"])[:7] for r in rows if r["drawn"]), start),
        "series": list(spec.series),
        "table": list(spec.table),
        "breaks": breaks,
        "flags": seen_every,
        "rows": rows,
    }


def build_mechanism(st: str, panel: pl.DataFrame, tables: dict[str, pl.DataFrame], axis: dict,
                    notes: dict[str, list[str]] | None = None) -> list[dict]:
    """Every mechanism panel of state st, in the order the page draws them; [] for a state
    with none. notes: state-notes.yaml's `panels` for the state, panel id -> sentences,
    carried into each block as `notes`. Raises when a panel's source table is missing or
    holds none of its measures, or a note names a panel the state does not have."""
    notes = notes or {}
    unknown = sorted(set(notes) - {s.id for s in PANELS.get(st, ())})
    if unknown:
        raise MechanismError(f"[{st}] state-notes.yaml has notes for panels it does not have: {unknown}")
    out = []
    for spec in PANELS.get(st, ()):
        measures = spec.inputs()
        if spec.source == "panel":
            cells, units = _cells_from_panel(panel, st, measures)
            ends = None
        else:
            if spec.source not in tables:
                raise MechanismError(f"[{st}] {spec.id} needs data/interim/{spec.source}.parquet")
            cells, ends = _cells_from_table(tables[spec.source], st, spec, measures)
            units = None
        if not cells:
            raise MechanismError(f"[{st}] {spec.id}: no statewide rows for {measures}")
        found = {m for c in cells.values() for m in c}
        absent = sorted(set(measures) - found)
        if absent:
            raise MechanismError(f"[{st}] {spec.id}: the source has no {absent}")
        out.append({**build_panel(spec, st, cells, axis, units, ends), "notes": list(notes.get(spec.id, []))})
    return out


def value_keys() -> set[str]:
    """Every key a panel's `values` can hold, for the dictionary check."""
    return {k for specs in PANELS.values() for s in specs for k in (*s.series, *s.table)}
