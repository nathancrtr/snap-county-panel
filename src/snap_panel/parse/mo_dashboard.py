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
measure that is not expected, a repeated cell, and a response whose filter
names no month.

Some months of Table 8 have had a row headed by a number that may identify a
case. So the row names must be exactly the crosswalk's 115 and the table's two
others, which is checked before anything else about a row. A run's output can be
public (docs/hosted-fetch.md), so that refusal counts the names it does not
know and prints none of them, and no message here repeats a string read from the
session's dictionary, where the names are, unless it is a known row's name or has
the form of a Tableau field.

The three tables come from one workbook, so such a number could reach a response
outside its rows. A response is refused in the same way when a string in its
dictionary segments or its filter's list is five or more digits with nothing
else but spaces. A figure of that size is printed with commas ("11,680"), so none
of the figures is such a string.
"""

from __future__ import annotations

import gzip
import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

from snap_panel.crosswalk.mo import AMBIGUOUS, NOT_AVAILABLE, county_lookup
from snap_panel.parse.common import ParseError, StateRow
from snap_panel.parse.mo import CENTS, COUNT, NOT_EMITTED, STATE_ROW_NAME, TABLE_OF, _value, assemble, report_month
from snap_panel.parse.mt import Session as VizqlSession
from snap_panel.parse.mt import _sheets_and_segments, frames

TOTAL_NAME = "%all%"  # the grand-total row; the page draws it as TOTAL
NO_COUNTY = {8: "STATE COUNTY", 9: NOT_AVAILABLE, 10: NOT_AVAILABLE}  # each table's row for no county
APPROVED, REJECTED, PROCESSED, EXPEDITED = "applications_approved", "applications_rejected", "applications_processed", "applications_expedited"
DECIDED = (APPROVED, REJECTED, PROCESSED)
DECIDED_SLACK = 15  # the largest seen in the months archived is 10, in Jefferson County's April 2026
DE_KALB = ("DEKALB", "DE KALB")  # the dashboard's two spellings, both found in Table 10; the report's is the second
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
# The one table a pull may be archived without, when it is refused as UnknownRows: its earlier
# months had such rows, and participation (Tables 9 and 10) must not wait on them.
MAY_BE_LEFT_OUT = 8

_BARE_NUMBER = re.compile(r"\s*\d{5,}\s*")
_FIELD = re.compile(r"\[[^\]]+\]")  # a field as `_bare` leaves it, "[sum:PERSONS:qk]"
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


class UnknownRows(ParseError):
    """A table's rows are not the ones expected, or its response holds a bare number that may identify a case.
    The message prints neither a name that is not known nor the number."""


def row_names(table: Table, county_codes_path: Path | None = None) -> frozenset[str]:
    """The names a table's 117 rows must have, DeKalb's as DE_KALB[0]: 114 counties, St. Louis city, TOTAL, and the row for no county."""
    counties = {f"{name} COUNTY" if name in AMBIGUOUS else name for name in county_lookup(county_codes_path)}
    return frozenset(counties | {TOTAL_NAME, NO_COUNTY[table.number]})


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
    without: frozenset[int] = frozenset()  # the tables its pull, or an earlier one of the same month, was archived without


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
            raise ParseError(f"{label}: {table.worksheet} has {len(found)} filters, expected one on {table.date_field}")
        shown, first = found[0]["selectionSummary"], found[0]["categoricalFilter"]["domainTables"][0]["label"]
    except (KeyError, IndexError) as e:
        raise ParseError(f"{label}: no DATE filter in the response ({e!r})") from e
    try:
        return DateFilter(found[0]["fn"], report_month(shown.upper(), label), report_month(first.upper(), label))
    except ParseError:
        raise ParseError(f"{label}: the DATE filter does not show one month, or its list does not start with one") from None


def bare_numbers(docs: list[dict]) -> int:
    """How many strings of a response's dictionary segments and filter lists are a bare number of five or more digits."""
    def count(node, inside: bool) -> int:
        if isinstance(node, dict):
            return sum(count(v, inside or k in ("dataSegments", "quickFilter")) for k, v in node.items())
        if isinstance(node, list):
            return sum(count(v, inside) for v in node)
        return int(inside and isinstance(node, str) and _BARE_NUMBER.fullmatch(node) is not None)
    return count(docs, False)


class TableSession(VizqlSession):
    """One table's session, replayed response by response from its bootstrap."""

    def __init__(self, table: Table, county_codes_path: Path | None = None) -> None:
        super().__init__()
        self.table = table
        self.names = row_names(table, county_codes_path)

    def read(self, data: bytes, *, label: str, raw_sha256: str = "", vintage: str = "", without: frozenset[int] = frozenset()) -> tuple[Page, DateFilter]:
        """The page a response shows. A response of another shape is refused as any other change is, with
        the kind of error alone, since the error's own text may hold what the response said."""
        try:
            page, shown = self._read(data, label)
        except ParseError:
            raise
        except (KeyError, IndexError, TypeError, AttributeError, ValueError) as e:
            raise ParseError(f"{label}: the response is not laid out as expected ({type(e).__name__})") from None
        return replace(page, raw_sha256=raw_sha256, vintage=vintage, without=without), shown

    def _read(self, data: bytes, label: str) -> tuple[Page, DateFilter]:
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
        values = _values(self.table, self.names, sheets[self.table.worksheet], self._columns(label), label)
        derived = _settle_blanks(values, f"{label} Table 8") if self.table.number == 8 else frozenset()
        if n := bare_numbers(docs):
            raise UnknownRows(f"{label} Table {self.table.number}: {n} strings outside its rows are a bare number of five or more digits, which may identify a case")
        return Page(self.table.number, shown.month, values, label, derived=derived), shown


def _values(table: Table, expected: frozenset[str], pcd: dict, cols: dict[str, list], label: str) -> dict[str, dict[str, int | None]]:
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
    if any(not 0 <= i < len(strings) for i in (*names, *fields)):
        raise ParseError(f"{at}: points outside the session's dictionary")
    # Before any message that names a row, and without printing what is not known (see the module's docstring).
    rows = [DE_KALB[0] if strings[n] == DE_KALB[1] else strings[n] for n in names]
    found = set(rows)
    if found != expected:
        raise UnknownRows(f"{at}: {len(found - expected)} of {len(found)} rows have a name that is not known, and {sorted(expected - found) or 'none'} of the {len(expected)} expected are missing")
    raw: dict[str, dict[str | None, str]] = {}
    for name, f, p, heading in zip(rows, fields, printed, lists[1]["aliasIndices"]):
        field = _bare(strings[f])
        if field not in table.measures:
            raise ParseError(f"{at}: unexpected measure {field if _FIELD.fullmatch(field) else '(not a field name)'}")
        if text(heading, strings) != table.measures[field][0]:
            raise ParseError(f"{at}: {field} is no longer headed {table.measures[field][0]!r}")
        if field in raw.setdefault(name, {}):
            raise ParseError(f"{at}: {name!r} {table.measures[field][0]} twice")
        raw[name][field] = text(p)

    out: dict[str, dict[str, int | None]] = {}
    for name, cells in raw.items():
        if set(cells) != set(table.measures):
            raise ParseError(f"{at}: {name!r} lacks {sorted(set(table.measures) - set(cells))}")
        unit = {TOTAL_NAME: STATE_ROW_NAME, NO_COUNTY[table.number]: NOT_AVAILABLE, DE_KALB[0]: DE_KALB[1]}.get(name, name)
        row = out.setdefault(unit, {})
        for field, cell in cells.items():
            heading, measure, form = table.measures[field]
            if cell == "" and table.number == 8:
                row[measure] = None
                continue
            try:
                value = _value(cell, form, at)
            except ParseError:
                raise ParseError(f"{at} row {name!r} {heading}: {'blank' if cell == '' else 'not a ' + form + ' value'}") from None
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
    without: frozenset[int] = frozenset()  # the table left out as UnknownRows, as the log's addresses say


def sort_pulls(log, *, through: str | None = None) -> tuple[list[Pull], list[tuple[str, str, str]]]:
    """The pulls in the log, oldest first: the whole ones, and (fetch date, pull, what it holds) for each a stopped fetch
    left incomplete. `through` leaves out later fetch dates."""
    from snap_panel.fetch.mo_dashboard import SOURCE_ID, VIZQL, step_of

    found: dict[tuple[str, str], dict[int, list]] = {}
    left_out: dict[tuple[str, str], frozenset[int]] = {}
    for r in log:
        if r.source_id != SOURCE_ID or not r.path or not r.url.startswith(VIZQL) or (through is not None and r.fetch_date > through):
            continue
        s = step_of(r.url)
        found.setdefault((r.fetch_date, s["pull"]), {}).setdefault(int(s["table"]), []).append((int(s["step"]), int(s["of"]), r))
        left_out[(r.fetch_date, s["pull"])] = frozenset({int(s["without"])} if "without" in s else ())
    whole, incomplete = [], []
    for (date, pull), tables in sorted(found.items()):
        for recs in tables.values():
            recs.sort(key=lambda x: x[0])
        short = [f"{len(recs)} of Table {n}'s {recs[0][1]} responses" for n, recs in sorted(tables.items()) if [i for i, _, _ in recs] != list(range(recs[0][1]))]
        absent = sorted(set(BY_NUMBER) - left_out[(date, pull)] - set(tables))
        if short or absent:
            incomplete.append((date, pull, "holds " + " and ".join(short + ([f"nothing of Tables {absent}"] if absent else []))))
        else:
            whole.append(Pull(date, pull, {n: [r for _, _, r in recs] for n, recs in tables.items()}, left_out[(date, pull)]))
    return whole, incomplete


def pulls_in(log, *, through: str | None = None, say: Callable[[str], None] = print) -> list[Pull]:
    """The whole pulls in the log, oldest first. An incomplete one is passed over, and named to `say`, once a later pull
    is whole; the newest is refused, since the archive may lack what it was storing."""
    whole, incomplete = sort_pulls(log, through=through)
    for date, pull, what in incomplete:
        if not whole or (date, pull) > (whole[-1].fetch_date, whole[-1].pull):
            raise ParseError(f"mo: the dashboard pull {pull} of {date} {what}, and no later pull is whole; run `snap-panel fetch mo --only dashboard` again")
        say(f"mo: the dashboard pull {pull} of {date} {what}; passed over, since a later pull is whole")
    return whole


def read_pull(pull: Pull, root: Path) -> dict[tuple[int, str], Page]:
    """(table, month) -> Page, for one archived pull; paths are relative to `root`."""
    from snap_panel.commands._util import stored_date

    out: dict[tuple[int, str], Page] = {}
    for table, recs in pull.steps.items():
        session = TableSession(BY_NUMBER[table])
        for r in recs:
            page, _ = session.read(gzip.decompress((root / r.path).read_bytes()), label=r.path, raw_sha256=r.sha256, vintage=stored_date(r), without=pull.without)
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
                page = replace(page, without=page.without | newest[key].without)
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


def dashboard_rows(
    pages: dict[tuple[int, str], Page], after: str, county_codes_path: Path | None = None, *, say: Callable[[str], None] = print,
) -> list[StateRow]:
    """The panel rows of every month later than `after`, each from its three tables; a month short of a table, or missing, is refused.

    A month whose Table 8 the fetch left out has its other measures, and every application count null, `not_reported`
    and citing no file, which is how the panel writes a month no archived file holds; `say` is told of each."""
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
        left_out = absent == [MAY_BE_LEFT_OUT] and MAY_BE_LEFT_OUT in tables[9].without
        if left_out:
            say(f"mo: {month} has no application counts: the fetch left Table 8 out, for a row name it does not know or a number that may identify a case, and no other pull has it. They are null and `not_reported`")
            unread = [m for m, n in TABLE_OF.items() if n == MAY_BE_LEFT_OUT]
            tables[8] = replace(tables[9], table=8, values={name: dict.fromkeys(unread) for name in tables[9].values}, raw_sha256=None, derived=frozenset())
        elif absent:
            raise ParseError(f"mo: the dashboard archive has no Table {absent} for {month}")
        if len({frozenset(p.values) for p in tables.values()}) != 1:
            raise ParseError(f"mo: the dashboard's tables name different units in {month}")
        values = {name: {k: v for p in tables.values() for k, v in p.values[name].items()} for name in tables[8].values}
        rows += assemble(
            values, month=month, sources={n: (p.vintage, p.raw_sha256) for n, p in tables.items()},
            county_codes_path=county_codes_path, where=f"mo dashboard {month}", derived=tables[8].derived,
        )
    return rows
