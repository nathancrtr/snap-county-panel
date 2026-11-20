"""Parse Montana's SNAP county series from the archived Tableau session (docs/sources/mt.md).

DPHHS publishes one Tableau dashboard and no file. `fetch/mt.py` drives it
as a browser would and archives every response: the bootstrap, then for each
type (Recipients, Households, Benefits) a parameter change where needed and
one county filter per county, "State Totals", and every member at once.

A response is VizQL JSON (the bootstrap is two `<length>;<json>` frames).
The values are not in it as rows. Each visible worksheet lists, per column,
indexes into a data dictionary that the session accumulates: a response's
`dataSegments` adds numbered segments of `integer`, `cstring` and
`datetime` values, a null segment deletes one, and a parameter change sends
segment 0 afresh. A county's counts can therefore point into segments an
earlier response sent, so `Session` replays the responses in the order they
were fetched; one response on its own cannot be read. A value index points
into the column of the field's type; an alias index of -n points at cstring
n - 1, which is how a count's printed form ("11,680") and a month's label
("Jul 2025") arrive.

Only the worksheet for the selected type carries data: `AL300_Recips`
(persons), `AL300_House` (households), `AL300_Expend` (benefits_usd, whole
dollars). Each holds `Program` (SNAP and TANF; SNAP is kept),
`MONTH(Reporting Month)` and `AGG(AdjustedTotals)`, plus the footnote
column `AGG(LessThan5Label_AL300)`. The `Title` worksheet in the same
response names the selected county and type, so a view is identified by the
response itself, never by the request that produced it.

Rows and flags:

- 56 county units `mt:<county FIPS>`, matched by Census name, and the
  "State Totals" member as `mt:state` (county_fips null, `state_total`).
- `suppressed`: a county value equal to FLOOR is null. DPHHS prints every
  county count below 5 as 5 ("*Due to privacy concerns all monthly counts
  for the individual counties will have a minimum of 5 recipients
  reported", and the same for households and, as "minimum of 5 dollars",
  for benefits), so a printed 5 is any value from 0 to 5.
- `component_mismatch` on `mt:state` in every month and measure where the
  counties, suppressed ones left out, do not sum to State Totals. The
  county sum is short of State Totals in every month (docs/sources/mt.md,
  section 3); the state row is the dashboard's own figure, not a sum.

Nothing is derived: every value is a count the dashboard prints.

Refused: a dictionary missing a segment, or an index outside it (a response
read without the ones before it); a worksheet, column or field name that is not the one expected
(EXPECTED_COLUMNS, DATASOURCE), a footnote that is not the one expected for
the type and unit, a type outside TYPES, a program other than SNAP or TANF,
a month label that does not match its date, a month twice or a gap in the
months, a count whose printed form is not its integer, a county value below
the floor, a county Census does not list, a filter that returns no
worksheet data (an unknown name answers "(None)"), the same view twice with
different values, a type missing any county or State Totals, units whose
months differ, and an all-members total that is not State Totals plus the
counties (within the floor for each suppressed county).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "mt"
STATE_FIPS = "30"
STATE_UNIT_ID = "mt:state"
STATE_TOTALS = "State Totals"
ALL_MEMBERS = "(all)"  # the view with every County member selected; never a row
DATASOURCE = "federated.13zj09n1j1g2um1cqzhhq1dfjyf2"
FLOOR = 5

# Select Type value -> (measure, worksheet).
TYPES = {
    "Recipients": ("persons", "AL300_Recips"),
    "Households": ("households", "AL300_House"),
    "Benefits": ("benefits_usd", "AL300_Expend"),
}

_FOOTNOTE = "*Due to privacy concerns all monthly {what} for the individual \r\ncounties will have a minimum of 5 {unit} reported."
FOOTNOTES = {
    "Recipients": _FOOTNOTE.format(what="counts", unit="recipients"),
    "Households": _FOOTNOTE.format(what="counts", unit="households"),
    "Benefits": _FOOTNOTE.format(what="amounts", unit="dollars"),
}

_F = f"[{DATASOURCE}]"
PROGRAM = (f"{_F}.[none:Program:nk]", "Program", "cstring")
MONTH = (f"{_F}.[tmn:ReportingMonth:ok]", "MONTH(Reporting Month)", "datetime")
TOTAL = (f"{_F}.[usr:Calculation_1130966489638748160:qk]", "AGG(AdjustedTotals)", "integer")
FOOTNOTE = (f"{_F}.[usr:LessThan5Label (copy)_181269918529413121:nk]", "AGG(LessThan5Label_AL300)", "cstring")
LABEL_APPS = (f"{_F}.[usr:Calculation_181269918526992384:nk]", "AGG(LessThan5Label)", "cstring")  # the applications footnote
COUNTY = (f"{_F}.[none:County:nk]", "County", "cstring")
TYPE = ("[Parameters].[Parameter 1]", "TypeParameter", "cstring")
COUNTY_LABEL = (f"{_F}.[usr:Calculation_547468833297174528:nk]", "AGG(CountyLabel)", "cstring")
# Worksheet -> its columns (field name, caption, type), the tuple id column aside.
EXPECTED_COLUMNS = {
    "AL300_Recips": (PROGRAM, MONTH, TOTAL, LABEL_APPS, FOOTNOTE),
    "AL300_House": (PROGRAM, MONTH, TOTAL, FOOTNOTE),
    "AL300_Expend": (PROGRAM, MONTH, TOTAL, FOOTNOTE),
    "Title": (COUNTY, TYPE, COUNTY_LABEL),
}
PROGRAMS = ("SNAP", "TANF")
MONTH_ABBR = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_DATETIME = re.compile(r"(\d{4})-(\d{2})-01 00:00:00")
_FRAME = re.compile(r"(\d+);")


@dataclass(frozen=True)
class View:
    """One worksheet's SNAP series for one selection: the type, the unit (a county name, STATE_TOTALS or ALL_MEMBERS)."""
    type: str
    unit: str
    series: dict[str, int]  # YYYY-MM -> AdjustedTotals
    footnote: str
    label: str  # the response it came from
    raw_sha256: str
    members: tuple[str, ...] = ()  # the Title's County values, for the ALL_MEMBERS view


def frames(data: bytes, label: str) -> list[dict]:
    """A command response is one JSON object; the bootstrap is `<length>;<json>` frames, the length in characters."""
    try:
        text = data.decode("utf-8")
        if text.startswith("{"):
            return [json.loads(text)]
        out, i = [], 0
        while i < len(text):
            m = _FRAME.match(text, i)
            if not m:
                raise ParseError(f"{label}: no frame length at character {i}")
            n, j = int(m.group(1)), m.end()
            out.append(json.loads(text[j : j + n]))
            i = j + n
        return out
    except ParseError:
        raise
    except ValueError as e:
        raise ParseError(f"{label}: not VizQL JSON ({e})") from e


def _sheets_and_segments(docs: list[dict], label: str) -> tuple[dict[str, dict], dict[str, dict | None]]:
    """Worksheet name -> paneColumnsData, and the dictionary segments the response sends."""
    if len(docs) == 2 and "secondaryInfo" in docs[1]:
        pm = docs[1]["secondaryInfo"]["presModelMap"]
        segments = pm["dataDictionary"]["presModelHolder"]["genDataDictionaryPresModel"]["dataSegments"]
        sheets = {
            name: v["presModelHolder"]["genVizDataPresModel"]["paneColumnsData"]
            for name, v in pm["vizData"]["presModelHolder"]["genPresModelMapPresModel"]["presModelMap"].items()
        }
        return sheets, segments
    if len(docs) == 1 and "vqlCmdResponse" in docs[0]:
        app = docs[0]["vqlCmdResponse"]["layoutStatus"].get("applicationPresModel", {})
        segments = app.get("dataDictionary", {}).get("dataSegments", {})
        sheets: dict[str, dict] = {}
        for zone in app.get("workbookPresModel", {}).get("dashboardPresModel", {}).get("zones", {}).values():
            vd = zone.get("presModelHolder", {}).get("visual", {}).get("vizData")
            if vd is not None:
                if zone["worksheet"] in sheets:
                    raise ParseError(f"{label}: worksheet {zone['worksheet']} in two zones")
                sheets[zone["worksheet"]] = vd["paneColumnsData"]
        return sheets, segments
    raise ParseError(f"{label}: neither a bootstrap nor a command response")


class Session:
    """The data dictionary of one Tableau session, replayed response by response."""

    def __init__(self) -> None:
        self.segments: dict[int, dict] = {}

    def _columns(self, label: str) -> dict[str, list]:
        keys = sorted(self.segments)
        if keys != list(range(len(keys))):
            raise ParseError(f"{label}: dictionary segments {keys} are not 0..n")
        cols: dict[str, list] = {}
        for k in keys:
            for col in self.segments[k]["dataColumns"]:
                cols.setdefault(col["dataType"], []).extend(col["dataValues"])
        return cols

    def apply(self, data: bytes, *, label: str, raw_sha256: str = "") -> list[View]:
        """Merge the response's dictionary segments and return the SNAP views it carries (none for a response with no data)."""
        sheets, segments = _sheets_and_segments(frames(data, label), label)
        for key, seg in segments.items():
            if seg is None:
                self.segments.pop(int(key), None)
            else:
                self.segments[int(key)] = seg
        cols = self._columns(label)
        decoded = {name: _decode(name, pcd, cols, label) for name, pcd in sheets.items() if name in EXPECTED_COLUMNS}
        with_data = [sheet for _, sheet in TYPES.values() if decoded.get(sheet)]
        if not with_data:
            return []
        title = decoded.get("Title")
        if not title:
            raise ParseError(f"{label}: worksheet data but no Title to name the selection")
        types = {r[TYPE[1]][1] for r in title}
        if len(types) != 1 or next(iter(types)) not in TYPES:
            raise ParseError(f"{label}: Select Type is {sorted(map(str, types))}, not one of {list(TYPES)}")
        type_ = types.pop()
        units = [r[COUNTY[1]][0] for r in title]
        unit = units[0] if len(units) == 1 else ALL_MEMBERS
        if unit == ALL_MEMBERS and len(set(units)) != len(units):
            raise ParseError(f"{label}: Title lists a county twice: {units}")
        sheet = TYPES[type_][1]
        if with_data != [sheet]:
            raise ParseError(f"{label}: Select Type {type_} but data on {with_data}")
        series, footnote = _series(decoded[sheet], f"{label} {type_} {unit}")
        return [View(type_, unit, series, footnote, label, raw_sha256, tuple(units) if unit == ALL_MEMBERS else ())]


def _decode(name: str, pcd: dict, cols: dict[str, list], label: str) -> list[dict[str, tuple]]:
    """Rows of one worksheet as caption -> (value, alias)."""
    columns = [c for c in pcd["vizDataColumns"] if c.get("fieldCaption") is not None]
    got = tuple((c["fn"], c["fieldCaption"], c["dataType"]) for c in columns)
    if got != EXPECTED_COLUMNS[name]:
        raise ParseError(f"{label}: worksheet {name} has columns {got}, expected {EXPECTED_COLUMNS[name]}")
    lists = []
    for c in columns:
        if len(c["paneIndices"]) != 1 or len(c["columnIndices"]) != 1:
            raise ParseError(f"{label}: {name} {c['fieldCaption']} spans panes {c['paneIndices']}")
        vpc = pcd["paneColumnsList"][c["paneIndices"][0]]["vizPaneColumns"][c["columnIndices"][0]]
        lists.append((c, vpc.get("valueIndices", []), vpc.get("aliasIndices", [])))
    n = max((max(len(v), len(a)) for _, v, a in lists), default=0)
    out = []
    try:
        for i in range(n):
            row = {}
            for c, vals, aliases in lists:
                own = cols[c["dataType"]]
                if vals and vals[i] < 0:
                    raise IndexError(vals[i])
                value = own[vals[i]] if vals else None
                alias = None
                if aliases:
                    a = aliases[i]
                    alias = cols["cstring"][-a - 1] if a < 0 else own[a]
                row[c["fieldCaption"]] = (value, alias)
            out.append(row)
    except (IndexError, KeyError) as e:
        raise ParseError(f"{label}: worksheet {name} points outside the session's dictionary ({e!r})") from e
    return out


def _month(value: object, alias: object, where: str) -> str:
    m = _DATETIME.fullmatch(value) if isinstance(value, str) else None
    if not m:
        raise ParseError(f"{where}: month {value!r} is not the first of a month")
    year, month = m.group(1), int(m.group(2))
    if alias != f"{MONTH_ABBR[month - 1]} {year}":
        raise ParseError(f"{where}: month {value} is labeled {alias!r}")
    return f"{year}-{month:02d}"


def _count(value: object, alias: object, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or alias != f"{value:,}":
        raise ParseError(f"{where}: count {value!r} printed as {alias!r} is not a whole number")
    return value


def _series(rows: list[dict[str, tuple]], where: str) -> tuple[dict[str, int], str]:
    """The SNAP rows of a measure worksheet: month -> count, oldest first, and the footnote they share."""
    series: dict[str, int] = {}
    footnotes = set()
    for r in rows:
        program = r[PROGRAM[1]][0]
        if program not in PROGRAMS:
            raise ParseError(f"{where}: program {program!r} is not one of {PROGRAMS}")
        if program != "SNAP":
            continue
        month = _month(*r[MONTH[1]], where)
        if month in series:
            raise ParseError(f"{where}: {month} twice")
        series[month] = _count(*r[TOTAL[1]], f"{where} {month}")
        footnotes.add(r[FOOTNOTE[1]][1])
    if not series:
        raise ParseError(f"{where}: no SNAP rows")
    if len(footnotes) != 1:
        raise ParseError(f"{where}: footnotes differ by month: {sorted(map(repr, footnotes))}")
    months = sorted(series)
    if months != _month_range(months[0], months[-1]):
        raise ParseError(f"{where}: months have a gap between {months[0]} and {months[-1]}")
    return dict(sorted(series.items())), footnotes.pop() or ""


def _month_range(first: str, last: str) -> list[str]:
    y, m = int(first[:4]), int(first[5:])
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def replay(responses: list[tuple[bytes, str, str]]) -> list[View]:
    """Every view in a session's responses (bytes, label, sha256), in fetch order."""
    session = Session()
    out = []
    for data, label, sha in responses:
        out += session.apply(data, label=label, raw_sha256=sha)
    return out


def county_fips(county_codes_path: Path | None) -> dict[str, str]:
    """Census name without ' County' -> five-digit FIPS, for Montana."""
    return {name: c.county_fips for name, c in counties_for_state(STATE_FIPS, county_codes_path).items()}


def assemble(views: list[View], *, vintage: str, county_codes_path: Path | None = None) -> list[StateRow]:
    """The panel rows from a whole session's views: each type's 56 counties and State Totals, checked against the all-members view."""
    counties = county_fips(county_codes_path)
    by_key: dict[tuple[str, str], View] = {}
    for v in views:
        if v.unit == ALL_MEMBERS and set(v.members) != set(counties) | {STATE_TOTALS}:
            odd = sorted(set(v.members) ^ (set(counties) | {STATE_TOTALS}))
            raise ParseError(f"{v.label}: the all-members view's County list differs from the counties and State Totals in {odd}")
        if v.unit not in counties and v.unit not in (STATE_TOTALS, ALL_MEMBERS):
            raise ParseError(f"{v.label}: {v.unit!r} is not a Montana county")
        prior = by_key.setdefault((v.type, v.unit), v)
        if prior.series != v.series:
            diff = sorted(m for m in set(prior.series) | set(v.series) if prior.series.get(m) != v.series.get(m))
            raise ParseError(f"mt: {v.type} {v.unit} differs between {prior.label} and {v.label} in {diff[:6]}")
    months = None
    rows: list[StateRow] = []
    for type_, (measure, _) in TYPES.items():
        missing = sorted(u for u in list(counties) + [STATE_TOTALS, ALL_MEMBERS] if (type_, u) not in by_key)
        if missing:
            raise ParseError(f"mt: {type_} has no view for {missing}")
        for unit in list(counties) + [STATE_TOTALS, ALL_MEMBERS]:
            v = by_key[(type_, unit)]
            if months is None:
                months = list(v.series)
            if list(v.series) != months:
                raise ParseError(f"{v.label}: {type_} {unit} has months {list(v.series)[0]}..{list(v.series)[-1]} ({len(v.series)}), others {months[0]}..{months[-1]} ({len(months)})")
            expected = FOOTNOTES[type_] if unit in counties else ""
            if unit != ALL_MEMBERS and v.footnote != expected:
                raise ParseError(f"{v.label}: {type_} {unit} footnote is {v.footnote!r}, expected {expected!r}")
        state, everything = by_key[(type_, STATE_TOTALS)], by_key[(type_, ALL_MEMBERS)]
        for month in months:
            values = {name: by_key[(type_, name)].series[month] for name in counties}
            low = sorted(name for name, x in values.items() if x < FLOOR)
            if low:
                raise ParseError(f"mt: {type_} {month}: {low} below the floor of {FLOOR}")
            shown = sum(x for x in values.values() if x != FLOOR)
            floored = sum(1 for x in values.values() if x == FLOOR)
            rest = everything.series[month] - state.series[month] - shown
            if not 0 <= rest <= FLOOR * floored:
                raise ParseError(
                    f"{everything.label}: {type_} {month}: all members {everything.series[month]:,} is not State Totals {state.series[month]:,} "
                    f"plus the counties {shown:,} and {floored} suppressed"
                )
            for name, x in values.items():
                fips, v = counties[name], by_key[(type_, name)]
                value, flags = (None, ("suppressed",)) if x == FLOOR else (x, ())
                rows.append(StateRow(STATE_FIPS, fips, f"mt:{fips}", name, month, measure, value, flags, SOURCE_ID, vintage, v.raw_sha256))
            flags = ("state_total",) + (("component_mismatch",) if shown != state.series[month] else ())
            rows.append(StateRow(STATE_FIPS, None, STATE_UNIT_ID, STATE_TOTALS, month, measure, state.series[month], flags, SOURCE_ID, vintage, state.raw_sha256))
    return rows
