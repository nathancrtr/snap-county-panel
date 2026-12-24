"""Read Missouri's SNAP county tables from the archived sessions of DSS's Tableau dashboard (docs/sources/mo.md).

"FSD/MHD Monthly Published Reports" replaced the monthly PDF in 2026 and keeps
its table numbers. `fetch/mo_dashboard.py` opens each of the three county
tables, reads the latest month from the bootstrap, and sets the DATE filter to
each earlier month in turn, archiving every response:

    Table 8, SNAP Applications     applications_received, _approved, _rejected,
                                   _processed, _expedited
    Table 9, SNAP Participations   households, persons, benefits_usd; the two
                                   averages are dropped
    Table 10, SNAP Persons         persons_children, persons_disabled,
                                   persons_age_18_59, persons_age_60plus and
                                   the total persons_table10, which parse/mo.py
                                   checks and does not emit

A response is VizQL JSON, and its figures are indexes into a dictionary the
session accumulates (parse/mt.py describes the format), so a table's responses
are replayed in order from its bootstrap. The month is the one the response's
own DATE filter shows, never the one the request asked for. Each table has 117
rows: `%all%` (drawn as TOTAL), the 114 counties, ST LOUIS CITY, and the row
for no county, which is NOT AVAILABLE in Tables 9 and 10 and STATE COUNTY in
Table 8. The values are read as the dashboard prints them ("11,680").

Table 8 leaves a cell blank where the monthly PDF prints 0, and the blanks are
settled against the printed TOTAL. In Received, Approved, Rejected and
Applications Expedited a blank is a count of 0 where the printed cells already
sum to TOTAL, and is refused where they do not. Processed is approved plus
rejected, which Tableau leaves blank when either is, so a blank there is that
sum (the unit is listed in `Page.derived`), and the column must then sum to its
TOTAL. Where TOTAL itself is blank or 0 in Applications Expedited, the column
is not yet published ("Expedited data not available until mid-month") and every
value is None. A blank in Tables 9 and 10 is refused, as is a changed column, a
name or a measure that is not expected, a repeated cell, and a response whose
filter names no month.
"""

from __future__ import annotations

import gzip
import re
from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.mo import NOT_AVAILABLE
from snap_panel.parse.common import ParseError, StateRow
from snap_panel.parse.mo import CENTS, COUNT, NOT_EMITTED, STATE_ROW_NAME, _value, assemble, report_month
from snap_panel.parse.mt import Session as VizqlSession
from snap_panel.parse.mt import _sheets_and_segments, frames

TOTAL_NAME = "%all%"  # the grand-total row; the page draws it as TOTAL
NO_COUNTY = {8: "STATE COUNTY", 9: NOT_AVAILABLE, 10: NOT_AVAILABLE}  # each table's row for no county
APPROVED, REJECTED, PROCESSED, EXPEDITED = "applications_approved", "applications_rejected", "applications_processed", "applications_expedited"
DECIDED = (APPROVED, REJECTED, PROCESSED)
DECIDED_SLACK = 15  # the largest seen in the months archived is 10, in Jefferson County's April 2026
# Figures the dashboard has revised since the report: (month, unit, measure) -> (report, dashboard).
# Each moves the state's total with it. Any other difference stops the parse.
REVISED = {
    ("2025-04", "PHELPS", "persons"): (4754, 4755),
    ("2025-04", STATE_ROW_NAME, "persons"): (652427, 652428),
    ("2026-04", "JACKSON", "households"): (41757, 41756),
    ("2026-04", STATE_ROW_NAME, "households"): (300971, 300970),
    ("2026-05", "JACKSON", "households"): (41549, 41548),
    ("2026-05", STATE_ROW_NAME, "households"): (300721, 300720),
}
UNITS = 117  # TOTAL, 114 counties, St. Louis city, and the row for no county

_DATASOURCE = re.compile(r"^\[federated\.[0-9a-z]+\]\.")  # the id changes when the workbook is republished


@dataclass(frozen=True)
class Table:
    number: int
    view: str  # the view's name in the URL
    dashboard: str
    worksheet: str
    date_field: str  # the DATE filter's field, datasource aside
    county: tuple[str, str]  # field and caption of the county column
    measures: dict[str, tuple[str, str | None, str]]  # field -> (printed heading, measure or None to drop, printed form)


TABLES = (
    Table(8, "SNAPT8", "SNAP T8", "SNAP APPS", "[my:Calculation_2113877140862869504:ok]", ("[none:TX_RES_CNTY_DESC:nk]", "County"), {
        "[sum:Received:qk]": ("Received", "applications_received", COUNT),
        "[sum:Approved:qk]": ("Approved", APPROVED, COUNT),
        "[sum:Rejected:qk]": ("Rejected", REJECTED, COUNT),
        "[usr:Calculation_2113877140863750145:qk]": ("Processed", PROCESSED, COUNT),
        "[sum:Applications Expedited:qk]": ("Applications Expedited*", EXPEDITED, COUNT),
    }),
    Table(9, "SNAP9Participations", "SNAP 9 Participations", "SNAP Table 9", "[my:Report Date:ok]", ("[none:COUNTY:nk]", "COUNTY"), {
        "[sum:HOUSEHOLDS:qk]": ("HOUSEHOLDS", "households", COUNT),
        "[sum:PERSONS:qk]": ("PERSONS", "persons", COUNT),
        "[sum:Benefits Issued:qk]": ("BENEFITS ISSUED", "benefits_usd", COUNT),
        "[usr:Households (copy)_1782299612624498689:qk]": ("HOUSEHOLDS AVG BENEFITS", None, CENTS),
        "[usr:Persons (copy)_1782299612625522690:qk]": ("PERSONS AVG BENEFITS", None, CENTS),
    }),
    Table(10, "SNAP10Persons", "SNAP 10 Persons", "SNAP Table 10", "[my:Report Date:ok]", ("[none:COUNTY:nk]", "County"), {
        "[sum:CHILDREN:qk]": ("CHILDREN", "persons_children", COUNT),
        "[sum:DISABLED:qk]": ("DISABLED", "persons_disabled", COUNT),
        "[sum:ADULTS AGE 18-59:qk]": ("ADULTS AGE 18-59", "persons_age_18_59", COUNT),
        "[sum:ADULTS AGE 60+:qk]": ("ADULTS AGE 60+", "persons_age_60plus", COUNT),
        "[sum:TOTAL PERSONS:qk]": ("TOTAL PERSONS", "persons_table10", COUNT),
    }),
)
BY_NUMBER = {t.number: t for t in TABLES}


@dataclass(frozen=True)
class Page:
    """One table for one month: printed unit name (STATEWIDE and NOT AVAILABLE as the PDF has them) -> measure -> value."""
    table: int
    month: str
    values: dict[str, dict[str, int | None]]
    label: str
    raw_sha256: str = ""
    vintage: str = ""
    derived: frozenset[str] = frozenset()  # units whose Processed is blank and read as approved plus rejected


@dataclass(frozen=True)
class DateFilter:
    field: str  # as the server names it, datasource and all; what a filter command must send
    month: str  # the month shown
    first_month: str  # the first month its list offers


def _bare(field: str) -> str:
    return _DATASOURCE.sub("", field)


def date_filter(docs: list[dict], table: Table, label: str) -> DateFilter:
    """The table's DATE filter as a response shows it."""
    try:
        app = docs[0]["worldUpdate"]["applicationPresModel"] if "worldUpdate" in docs[0] else docs[0]["vqlCmdResponse"]["layoutStatus"]["applicationPresModel"]
        zones = app["workbookPresModel"]["dashboardPresModel"]["zones"].values()
        found = [z["presModelHolder"]["quickFilterDisplay"]["quickFilter"] for z in zones
                 if z.get("worksheet") == table.worksheet and "quickFilterDisplay" in (z.get("presModelHolder") or {})]
        if len(found) != 1 or _bare(found[0]["fn"]) != table.date_field:
            raise ParseError(f"{label}: {table.worksheet} has filters {[f['fn'] for f in found]}, expected one on {table.date_field}")
        shown, first = found[0]["selectionSummary"], found[0]["categoricalFilter"]["domainTables"][0]["label"]
    except (KeyError, IndexError) as e:
        raise ParseError(f"{label}: no DATE filter in the response ({e!r})") from e
    return DateFilter(found[0]["fn"], report_month(shown.upper(), f"{label} DATE filter"), report_month(first.upper(), f"{label} DATE list"))


class TableSession(VizqlSession):
    """One table's session, replayed response by response from its bootstrap."""

    def __init__(self, table: Table) -> None:
        super().__init__()
        self.table = table

    def read(self, data: bytes, *, label: str, raw_sha256: str = "", vintage: str = "") -> tuple[Page, DateFilter]:
        docs = frames(data, label)
        try:
            sheets, segments = _sheets_and_segments(docs, label)
        except KeyError as e:
            raise ParseError(f"{label}: the response carries no worksheet data ({e!r})") from e
        for key, seg in segments.items():
            if seg is None:
                self.segments.pop(int(key), None)
            else:
                self.segments[int(key)] = seg
        if self.table.worksheet not in sheets:
            raise ParseError(f"{label}: no worksheet {self.table.worksheet!r}; the response has {sorted(sheets)}")
        shown = date_filter(docs, self.table, label)
        values = _values(self.table, sheets[self.table.worksheet], self._columns(label), label)
        derived = _settle_blanks(values, f"{label} Table 8") if self.table.number == 8 else frozenset()
        return Page(self.table.number, shown.month, values, label, raw_sha256, vintage, derived), shown


def _values(table: Table, pcd: dict, cols: dict[str, list], label: str) -> dict[str, dict[str, int | None]]:
    at = f"{label} Table {table.number}"
    columns = [c for c in pcd["vizDataColumns"] if c.get("fieldCaption") is not None]
    got = [(_bare(c["fn"]), c["fieldCaption"]) for c in columns]
    if got != [table.county, ("[:Measure Names]", "Measure Names"), ("[Multiple Values]", "Measure Values")]:
        raise ParseError(f"{at}: columns changed: {got}")
    if len(pcd["paneColumnsList"]) != 1 or any(c["paneIndices"] != [0] or len(c["columnIndices"]) != 1 for c in columns):
        raise ParseError(f"{at}: the table is not one pane")
    lists = [pcd["paneColumnsList"][0]["vizPaneColumns"][c["columnIndices"][0]] for c in columns]
    strings = cols.get("cstring", [])

    def text(alias: int, own: list | None = None) -> str:
        """A cell as drawn: -n is string n - 1, and n is entry n of the column's own type, which is text only for `own`."""
        if alias >= 0 and own is None:
            raise ParseError(f"{at}: a cell has no printed form (alias {alias})")
        try:
            return strings[-alias - 1] if alias < 0 else own[alias]
        except IndexError:
            raise ParseError(f"{at}: points outside the session's dictionary") from None

    names, fields, printed = lists[0]["valueIndices"], lists[1]["valueIndices"], lists[2]["aliasIndices"]
    if not len(names) == len(fields) == len(printed):
        raise ParseError(f"{at}: columns of {len(names)}, {len(fields)} and {len(printed)} cells")
    raw: dict[str, dict[str | None, str]] = {}
    for n, f, p, heading in zip(names, fields, printed, lists[1]["aliasIndices"]):
        try:
            if n < 0 or f < 0:
                raise IndexError(min(n, f))
            name, field = strings[n], _bare(strings[f])
        except IndexError:
            raise ParseError(f"{at}: points outside the session's dictionary") from None
        if field not in table.measures or text(heading, strings) != table.measures[field][0]:
            raise ParseError(f"{at}: unexpected measure {field} headed {text(heading, strings)!r}")
        if field in raw.setdefault(name, {}):
            raise ParseError(f"{at}: {name!r} {table.measures[field][0]} twice")
        raw[name][field] = text(p)

    if len(raw) != UNITS or not {TOTAL_NAME, NO_COUNTY[table.number]} <= set(raw):
        raise ParseError(f"{at}: {len(raw)} rows, expected {UNITS} with {TOTAL_NAME!r} and {NO_COUNTY[table.number]!r}")
    out: dict[str, dict[str, int | None]] = {}
    for name, cells in raw.items():
        if set(cells) != set(table.measures):
            raise ParseError(f"{at}: {name!r} lacks {sorted(set(table.measures) - set(cells))}")
        unit = {TOTAL_NAME: STATE_ROW_NAME, NO_COUNTY[table.number]: NOT_AVAILABLE, "DEKALB": "DE KALB"}.get(name, name)
        row = out.setdefault(unit, {})
        for field, cell in cells.items():
            heading, measure, form = table.measures[field]
            if cell == "" and table.number == 8:
                row[measure] = None
                continue
            value = _value(cell, form, f"{at} row {name!r} {heading}")
            if measure is not None:
                row[measure] = value
    return out


def _settle_blanks(values: dict[str, dict[str, int | None]], at: str) -> frozenset[str]:
    """Give Table 8's blank cells their values in place, against the printed TOTAL -> the units whose Processed was computed."""
    state = values[STATE_ROW_NAME]
    units = {name: v for name, v in values.items() if name != STATE_ROW_NAME}
    for measure in state:
        printed = sum(v[measure] or 0 for v in units.values())
        if measure == PROCESSED:
            continue
        if measure == EXPEDITED and not state[measure] and not printed:
            for v in values.values():
                v[measure] = None
            continue
        if any(v[measure] is None for v in values.values()) and state[measure] != printed:
            raise ParseError(f"{at}: {measure} has a blank cell that is not a count of 0: the units print {printed}, TOTAL prints {state[measure]}")
        for v in units.values():
            v[measure] = v[measure] or 0
    derived = frozenset(name for name, v in units.items() if v[PROCESSED] is None)
    for name in derived:
        units[name][PROCESSED] = units[name][APPROVED] + units[name][REJECTED]
    if derived and sum(v[PROCESSED] for v in units.values()) != state[PROCESSED]:
        raise ParseError(f"{at}: Processed, with {sorted(derived)} computed, does not sum to TOTAL {state[PROCESSED]}")
    return derived


@dataclass(frozen=True)
class Pull:
    """The records of one run of the fetcher: table -> its responses in the order they came."""
    fetch_date: str
    pull: str
    steps: dict[int, list]


def pulls_in(log, *, through: str | None = None) -> list[Pull]:
    """Every pull in the log, oldest first, whole or refused; `through` leaves out later fetch dates."""
    from snap_panel.fetch.mo_dashboard import SOURCE_ID, VIZQL, step_of

    found: dict[tuple[str, str], dict[int, list]] = {}
    for r in log:
        if r.source_id != SOURCE_ID or not r.path or not r.url.startswith(VIZQL) or (through is not None and r.fetch_date > through):
            continue
        s = step_of(r.url)
        found.setdefault((r.fetch_date, s["pull"]), {}).setdefault(int(s["table"]), []).append((int(s["step"]), int(s["of"]), r))
    out = []
    for (date, pull), tables in sorted(found.items()):
        steps = {}
        for table, recs in tables.items():
            recs.sort(key=lambda x: x[0])
            if [n for n, _, _ in recs] != list(range(recs[0][1])):
                raise ParseError(f"mo: the dashboard pull {pull} of {date} holds {len(recs)} of Table {table}'s {recs[0][1]} responses")
            steps[table] = [r for _, _, r in recs]
        if set(steps) != set(BY_NUMBER):
            raise ParseError(f"mo: the dashboard pull {pull} of {date} holds Tables {sorted(steps)}, expected {sorted(BY_NUMBER)}")
        out.append(Pull(date, pull, steps))
    return out


def read_pull(pull: Pull, root: Path) -> dict[tuple[int, str], Page]:
    """(table, month) -> Page, for one archived pull; paths are relative to `root`."""
    from snap_panel.commands._util import stored_date

    out: dict[tuple[int, str], Page] = {}
    for table, recs in pull.steps.items():
        session = TableSession(BY_NUMBER[table])
        for r in recs:
            page, _ = session.read(gzip.decompress((root / r.path).read_bytes()), label=r.path, raw_sha256=r.sha256, vintage=stored_date(r))
            if (table, page.month) in out:
                raise ParseError(f"{r.path}: Table {table} for {page.month} twice in one pull")
            out[(table, page.month)] = page
    return out


def newest_pages(pulls: list[Pull], root: Path) -> tuple[dict[tuple[int, str], Page], list[str]]:
    """The newest archived copy of each table and month, and a line for each cell a later pull changed."""
    newest: dict[tuple[int, str], Page] = {}
    revised = []
    for pull in pulls:
        for key, page in read_pull(pull, root).items():
            if key in newest:
                revised += [f"Table {key[0]} {key[1]} {d} from {newest[key].vintage} to {page.vintage}" for d in differences(newest[key].values, page.values)]
            newest[key] = page
    return newest, revised


def differences(old: dict[str, dict[str, int | None]], new: dict[str, dict[str, int | None]]) -> list[str]:
    """Each cell the two hold with different values, and each unit or measure only one holds."""
    out = []
    for name in sorted(set(old) | set(new)):
        a, b = old.get(name, {}), new.get(name, {})
        out += [f"{name} {m}: {a.get(m)} and {b.get(m)}" for m in sorted(set(a) | set(b)) if a.get(m) != b.get(m) or (m in a) != (m in b)]
    return out


def check_shared(reports: list[StateRow], pages: dict[tuple[int, str], Page]) -> str:
    """Compare every figure the reports and the dashboard both print -> one line saying what was found.

    The two must be equal, but for REVISED and for the units' decided applications (DECIDED), a few of which
    the dashboard places in other counties than the report does: there a unit may differ by DECIDED_SLACK,
    and the state's figure must still be equal."""
    printed = {(r.month, r.source_unit_name, r.measure): r.value for r in reports}
    months = {r.month for r in reports}
    same, revised, moved, wrong, shared = 0, 0, 0, [], set()
    for (_, month), page in sorted(pages.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        if month not in months:
            continue
        shared.add(month)
        for name, row in page.values.items():
            for measure, value in row.items():
                if measure in NOT_EMITTED:
                    continue
                key = (month, name, measure)
                if key not in printed:
                    raise ParseError(f"{page.label}: {name!r} {measure} is not in the report for {month}")
                report = printed[key]
                if report == value:
                    same += 1
                elif REVISED.get(key) == (report, value):
                    revised += 1
                elif measure in DECIDED and name != STATE_ROW_NAME and abs(value - report) <= DECIDED_SLACK:
                    moved += 1
                else:
                    wrong.append(f"{month} {name} {measure}: report {report}, dashboard {value}")
    if wrong:
        raise ParseError(f"mo: the dashboard and the reports differ in {len(wrong)} figures: {'; '.join(wrong[:5])}")
    if not shared:
        return "the dashboard archive shares no month with the reports"
    return (f"the dashboard and the reports share {len(shared)} months, {min(shared)}..{max(shared)}: {same:,} figures equal, "
            f"{revised} revised by one since the report (REVISED), and {moved:,} county counts of applications decided that differ by {DECIDED_SLACK} or less")


def dashboard_rows(pages: dict[tuple[int, str], Page], after: str, county_codes_path: Path | None = None) -> list[StateRow]:
    """The panel rows of every month later than `after`, each from its three tables; a month short of a table, or missing, is refused."""
    months = sorted({m for _, m in pages if m > after})
    rows: list[StateRow] = []
    expected = after
    for month in months:
        y, m = map(int, expected.split("-"))
        expected = f"{y + 1}-01" if m == 12 else f"{y}-{m + 1:02d}"
        if month != expected:
            raise ParseError(f"mo: the dashboard archive has {month} and not {expected}; run `snap-panel fetch mo --only dashboard --all-months`")
        tables = {n: pages.get((n, month)) for n in BY_NUMBER}
        absent = [n for n, p in tables.items() if p is None]
        if absent:
            raise ParseError(f"mo: the dashboard archive has no Table {absent} for {month}")
        if len({frozenset(p.values) for p in tables.values()}) != 1:
            raise ParseError(f"mo: the dashboard's tables name different units in {month}")
        values = {name: {k: v for p in tables.values() for k, v in p.values[name].items()} for name in tables[8].values}
        rows += assemble(
            values, month=month, sources={n: (p.vintage, p.raw_sha256) for n, p in tables.items()},
            county_codes_path=county_codes_path, where=f"mo dashboard {month}", derived=tables[8].derived,
        )
    return rows
