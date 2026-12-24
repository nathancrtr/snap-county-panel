"""Parse Louisiana's LDH SNAP program statistics PDFs into long rows.

One state fiscal year (SFY, July to June) has four files, each cumulative and
newest month first (see `snap_panel.fetch.la`):

    part_reg  "REGIONAL SNAP PARTICIPATION REPORT" / "JULY 2025"
              PARISH SNAP LACAP TOTAL HH RECIPIENTS BENEFITS BENEFITS-REINSTATED
              BENEFITS-MINUS-REINSTATED
    age       "SNAP RECIPIENTS BY CHILDREN AND ADULTS" / "July 2025"
              PARISH CHILDREN (UNDER AGE 18) ADULTS TOTAL RECIPIENTS
    apps      "SNAP APPLICATIONS PROCESSED" / "JULY 2025"
              received, certifications, rejections (each SNAP, LaCAP, Total),
              % certified, % rejected
    closures  "SNAP - Cases Closed by Reason" /
              "June Report - Closures Effective July 2026", state level only

The three parish reports print each month over two pages: "Region <n> -
<name>" headings, the region's parishes, "<name> Region Totals", and after
Region 9 the rows Other, Virtual 1-3, their subtotal (printed "Other/Virtual
Totals" or "Others Totals", varying by month within one file) and STATE
TOTALS. Row labels are
matched whole against the fixed parish list in `snap_panel.crosswalk.la`;
anything else raises, as does a parish under the wrong region, a missing or
repeated row, or a row with the wrong number of values.

Measures, per parish, per month (LaCAP is the Louisiana Combined Application
Project for elderly and disabled households; SNAP plus LaCAP is the total):

    part_reg  households (TOTAL HH), households_snap, households_lacap,
              persons (RECIPIENTS), benefits_usd (BENEFITS)
    age       persons_children (under 18), persons_adults
    apps      applications, applications_certified, applications_rejected,
              each also _snap and _lacap. Certifications and rejections are
              decisions made in the month, not outcomes of that month's
              applications, so they do not sum to applications. The two
              percentage columns are checked and dropped.

The Other/Virtual subtotal becomes the non-county unit `la:other_virtual`
(Virtual rows have been zero in every month seen), and STATE TOTALS the unit
`la:state` with county_fips None and the flag `state_total`. Region totals
are checked, not emitted.

Every printed total is checked against its parts, and the parse fails if one
differs: children + adults = recipients, benefits minus reinstated = the last
column, the application percentages against certifications and rejections,
each region total against its parishes, Other/Virtual against its rows,
STATE TOTALS against the regions plus Other/Virtual, and the age report's
TOTAL RECIPIENTS against the participation report's RECIPIENTS for every unit
and month. These all held in SFY 2026 and 2027, so a failure means a layout
change or a misread. The one exception is a total that differs from its SNAP
and LaCAP parts: LDH prints January 2026 certifications for Other as 34 + 1
= 36 (and STATE TOTALS as 11,605 + 462 = 12,068), so such a total is kept
and its row flagged `component_mismatch`.

Benefits are printed in dollars and cents ("$8,944,944.80"). Sums are checked
in cents; the emitted value is rounded half-up to whole dollars and the row
flagged `cents_rounded` when the cents were not zero. A dollar cell printed as
a bare integer is read as whole dollars: February 2026 prints the Shreveport
region's BENEFITS as "19,064,931" beside "$19,064,931.00" in the last column,
and the row and region checks still apply to it. Such a cell cannot show
cents (decided 2026-10-24): SFY 2025's January 2025 page prints Shreveport
as "17,739,340" beside "$17,739,340.49". Where BENEFITS is bare and within
a dollar of reinstated plus the net, it takes that sum's cents, so the
region and state sums are checked to the cent as everywhere else; a bare
cell a dollar or more out, or a printed one out by a cent, raises. The
emitted whole-dollar value is the same either way.

Two text-layer artifacts:

- A stray space glyph drawn over the first digit of a number splits it into
  two words that touch ("4" ending at x 320.89, "6,541" starting at 320.83, in
  July 2025's "Shreveport Region Totals"). Value words closer than JOIN_GAP
  are joined back into one, and the long row for that cell is flagged
  `split_number_joined`. A split with a visible gap is not joined; the row
  then has a value too many and the parse fails.
- None of these reports has blank or suppressed cells; a blank changes the
  value count and fails the parse rather than becoming a null.

Closures: one page per report month. The month stored is the effective month
(the first month the closed cases receive nothing), so "June Report -
Closures Effective July 2026" is 2026-07; the report month must be the month
before. Rows are flagged `closure_effective_month`. Each reason in
CLOSURE_REASONS becomes `closures_<slug>` on `la:state`; an unknown reason
raises. Category totals ("Procedural Reasons Total") are checked against
their reasons and State Total against the categories. A known reason printed
with no figures (May 2026's "Failure to comply with SIEVS") is null and
flagged `not_reported`. A footnote must be one of CLOSURE_NOTES, whose flag
goes on that month's closure rows; any other footnote raises.

A repeated closures page is a source defect (decided 2026-10-23).
The SFY 2026 report prints the November Report (effective December 2025)
twice: the January Report (effective February 2026) has the same State
Total, category totals and reasons, except that "Program Requirement" and
"Other" trade 2,334 cases. The PDF does not say which page is the misprint,
so when two months of one report share the State Total and every category
total (`repeated_closure_months`), every closure count of both is null and
flagged `source_defect`.

Two parish tables print some parishes' figures on the wrong rows, and SLIPPED_ROWS
names them (decided 2026-12-22). In February 2026's participation report the
BENEFITS from Plaquemines to the end of the alphabet are each the amount of the
row before: Plaquemines has Other's $255, Tensas has Tangipahoa's $4,617,381,
and Other has Winn's. In January 2026's applications report the SNAP columns
slip the same way from Ouachita on, and the LaCAP columns do not, so each Total
adds two parishes. The state totals are right, because the same amounts are
added. Every slipped cell is null with `source_defect`; the page is not
reordered here, though each row's own amount is the one printed on the next.
The slipped benefits rows carry `partial_month` too, so that the sum of the
parishes left is not compared with FNA's dollars.

A parish whose applications row is zero in all nine columns did not have its
applications counted (decided 2026-12-22). ZERO_ROWS names the nine: eight in
November 2024, Jefferson among them, and East Feliciana in June 2025. Each is
null with `source_defect`. STATE TOTALS adds the printed rows, so November 2024's
leaves out parishes that hold about 18 percent of the state's applications in
the months beside it, and it is null too. June 2025's leaves out about 50 of
36,817 and is kept. An all-zero parish row not named raises, and so does a named
row, slipped or zero, that prints anything else.

Three parishes' people and households are in doubt in every month (SHORT_PARISHES;
decided 2026-12-22). Cameron, East Feliciana and St. Helena print $302 to $557 of
benefits for each recipient, and no other parish reaches $220 in any month to
November 2026. FNA's county file has the same dollars for the three and far more
people (docs/sources/la.md, section 12), so it is the people that look short. The
counts are kept as printed with `doubtful_value`; the dollars are not in doubt. The
report's own dollars say which rows these are, so no month is named: the parse stops
if a named parish falls to DOUBT_ABOVE times the state's dollars a person or another
rises above it. The line moves with the state's, so a cut in everyone's benefits
crosses no one over it.

SNAP moved from the Department of Children and Family Services (DCFS) to the
Louisiana Department of Health (LDH) on October 1, 2025. The move left the
count unchanged, so no row carries `series_break`: DCFS's site went on
serving the participation, age and applications files after the move, its
copies of those three equal LDH's in every cell for July to October 2025, and
no parish shifts between September and October (docs/sources/la.md, section
11). The November 2025 shutdown flag is the panel builder's.

The closures file is the exception: LDH has published three of its months
two ways. Its file of December 2025 (a Wayback capture, `fetch la --wayback`)
heads its pages as DCFS's copies did. Its file of July 2026, the file read,
heads two of the same pages a month later, as closures effective October and
November 2025; its September 2025 figures are in no earlier copy, and the
December file's November figures are in no month of it (docs/sources/la.md,
section 11). Which dating is right is not known,
so every closure row of the three months named in EFFECTIVE_MONTH_DISPUTED
keeps its printed value and carries `effective_month_disputed`. Each entry
holds the State Total its page prints; a named month printing any other total
raises, so a changed file stops the parse and the flag is revisited.
`compare_closure_editions` sets an archived earlier edition beside the file
read; it changes no row, and a month the panel publishes that the two print
differently and that carries no flag raises.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from decimal import Decimal

import pdfplumber

from snap_panel.crosswalk.la import BY_PRINTED, OTHER_UNIT_ID, PARISHES, REGIONS, STATE_FIPS, STATE_UNIT_ID
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "la"
# The closure reason categories (`closures_<category>_total`) and the procedural reasons the
# page reads, as the parser names them.
LA_CATEGORIES = ("earned_income", "unearned_income", "other_eligibility", "procedural", "sanction", "other_reasons")
LA_PROCEDURAL = ("closures_failed_to_provide_information", "closures_failed_redetermination", "closures_failed_simplified_report", "closures_failed_interview")
JOIN_GAP = 0.5  # points; words closer than this are one number split by a stray space glyph

MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]


@dataclass(frozen=True)
class TableSpec:
    title: str
    header: tuple[str, ...]  # header lines after the month line
    columns: tuple[str, ...]  # value kinds: count, usd, pct
    names: tuple[str | None, ...]  # emitted measure per column, None = checked only


SPECS = {
    "part_reg": TableSpec(
        title="REGIONAL SNAP PARTICIPATION REPORT",
        header=("BENEFITS", "REINSTATED MINUS", "PARISH SNAP LACAP TOTAL HH RECIPIENTS BENEFITS BENEFITS REINSTATED"),
        columns=("count", "count", "count", "count", "usd", "usd", "usd"),
        names=("households_snap", "households_lacap", "households", "persons", "benefits_usd", None, None),
    ),
    "age": TableSpec(
        title="SNAP RECIPIENTS BY CHILDREN AND ADULTS",
        header=("PARISH CHILDREN (UNDER AGE 18) ADULTS TOTAL RECIPIENTS",),
        columns=("count", "count", "count"),
        names=("persons_children", "persons_adults", None),
    ),
    "apps": TableSpec(
        title="SNAP APPLICATIONS PROCESSED",
        header=(
            "Applications Received Certifications Rejections % %",
            "PARISH SNAP LaCAP Total SNAP LaCAP Total SNAP LaCAP Total Certified Rejected",
        ),
        columns=("count",) * 9 + ("pct", "pct"),
        names=(
            "applications_snap", "applications_lacap", "applications",
            "applications_certified_snap", "applications_certified_lacap", "applications_certified",
            "applications_rejected_snap", "applications_rejected_lacap", "applications_rejected",
            None, None,
        ),
    ),
}

STATE_LABEL = "STATE TOTALS"
OTHER_ROWS = ("Other", "Virtual 1", "Virtual 2", "Virtual 3")
OTHERS_TOTAL = ("Other/Virtual Totals", "Others Totals")

CLOSURES_TITLE = "SNAP - Cases Closed by Reason"
CLOSURES_HEADER = ("PERCENTAGE", "REASON TOTAL OF TOTAL")
CLOSURES_STATE = "State Total"
# Printed label -> slug, grouped by the category total each follows on the page.
CLOSURE_REASONS: dict[str, dict[str, str]] = {
    "Earned Income Total": {
        "Failed Net Income Test": "failed_net_income_test",
    },
    "Unearned Income Total": {
        "Failed Gross Income Test": "failed_gross_income_test",
        "Individual is Not receiving SSI": "not_receiving_ssi",
    },
    "Other Eligibility Total": {
        "Failed Resource Test": "failed_resource_test",
        "Failed due to Resource Transfer": "failed_resource_transfer",
        "Failure due to Voluntary Withdrawal": "voluntary_withdrawal",
        "Failed Residency Requirement": "failed_residency",
        "Individual is Out of Home": "out_of_home",
        "Failed due to Incarcerated Applicant": "incarcerated",
        "No Eligible Children": "no_eligible_children",
        "Case Name Deceased": "case_name_deceased",
        "Failed Citizenship Requirement": "failed_citizenship",
        "Individual does not Purchase and Prepare Meals Together": "not_purchase_prepare_together",
        "Disqualified due to an IPV": "ipv_disqualified",
        "Individual does not meet Program Requirement": "program_requirement",
        "Other": "other_eligibility_other",
        "Individual does not meet Age Requirement": "age_requirement",
        "Individual is Receiving Benefits in Another Case": "benefits_in_another_case",
        "ABAWD Individual Failed to Meet Requirements to Work 20 Hrs/Week": "abawd_work_requirement",
        "Not a One Person Household Ineligible for LaCAP": "lacap_not_one_person",
    },
    "Procedural Reasons Total": {
        "Failed to Provide required information within specific timeframe": "failed_to_provide_information",
        "Failure to complete redet": "failed_redetermination",
        "Failed to complete interview": "failed_interview",
        "Failure to complete SR": "failed_simplified_report",
    },
    "Sanction Reasons Total": {
        "Failure due to E&T Sanction": "et_sanction",
        "Failure due to non cooperation with Quality Control": "qc_noncooperation",
        "Fail to register for Work - HiRE": "work_registration",
        "Failure to comply with SIEVS": "sievs_noncompliance",
        "Application Withdrawal": "application_withdrawal",
    },
    "Other Reasons Total": {
        "Client Request": "client_request",
    },
}
CLOSURE_CATEGORIES = {
    "Earned Income Total": "earned_income_total",
    "Unearned Income Total": "unearned_income_total",
    "Other Eligibility Total": "other_eligibility_total",
    "Procedural Reasons Total": "procedural_total",
    "Sanction Reasons Total": "sanction_total",
    "Other Reasons Total": "other_reasons_total",
}
# Footnote text (without the asterisks) -> flag on that month's closure rows.
CLOSURE_NOTES = {
    "August REDETS & SRs were extended one month due to Tropical Storm Arthur": "redets_extended_storm",
}
# Effective month -> the State Total its page prints in LDH's SFY 2026 closures report as read,
# for the three months LDH has published two ways: its file of December 2025, like DCFS's copies,
# prints other figures for each of them (docs/sources/la.md, section 11). Every closure row of
# these months keeps its value and carries DISPUTED_FLAG.
EFFECTIVE_MONTH_DISPUTED = {"2025-09": 26468, "2025-10": 23539, "2025-11": 23254}
DISPUTED_FLAG = "effective_month_disputed"

DEFECT_FLAG = "source_defect"
PARTIAL_FLAG = "partial_month"  # validate/reconcile.py reads it
OTHERS = "Other/Virtual"  # the Other/Virtual subtotal's row in the tables below, whatever its label that month


@dataclass(frozen=True)
class Slip:
    """Cells printed one row down the alphabet: `first` and every parish after it hold the row
    before's, and the Other row, which the slip puts before `first`, holds the last parish's."""
    first: str  # printed parish name
    measures: tuple[str, ...]
    printed: dict[str, tuple[int, ...]]  # row -> the measures' values as printed (whole dollars), checked
    partial: bool = False  # the measure is compared with FNA, so the rows carry PARTIAL_FLAG


SLIPPED_ROWS = {  # (report, month) -> the slip; docs/sources/la.md, section 12
    ("part_reg", "2026-02"): Slip(
        first="Plaquemines", measures=("benefits_usd",), partial=True,
        printed={"Plaquemines": (255,), "Tensas": (4617381,), "Winn": (186136,), OTHERS: (397032,)},
    ),
    ("apps", "2026-01"): Slip(
        first="Ouachita",
        measures=("applications_snap", "applications", "applications_certified_snap", "applications_certified",
                  "applications_rejected_snap", "applications_rejected"),
        printed={"Ouachita": (10, 18, 6, 18, 17, 22), "Tensas": (1068, 1069, 447, 448, 556, 556),
                 "Winn": (27, 28, 21, 23, 19, 20), OTHERS: (69, 70, 34, 36, 47, 47)},
    ),
}
# Applications report month -> the parishes whose row is zero in every column.
ZERO_ROWS = {
    "2024-11": ("Allen", "Ascension", "East Carroll", "Jefferson", "Pointe Coupee", "St. Landry", "Tangipahoa", "Vermilion"),
    "2025-06": ("East Feliciana",),
}
ZERO_ROWS_NULL_STATE = ("2024-11",)  # the months whose STATE TOTALS the zero rows leave far short

# The parishes whose people and households are far too few for their benefit dollars, in every
# month held, and how many times STATE TOTALS' dollars a person tells them from the rest: the
# three print 1.6 to 2.9 times it, the other 61 0.8 to 1.2 times (docs/sources/la.md, section 12).
DOUBT_FLAG = "doubtful_value"
SHORT_PARISHES = ("Cameron", "East Feliciana", "St. Helena")
DOUBT_ABOVE = 1.4

_MONTH = re.compile(r"^(" + "|".join(MONTHS) + r") (\d{4})$", re.I)
_CLOSURE_MONTH = re.compile(r"^(" + "|".join(MONTHS) + r") Report - Closures Effective (" + "|".join(MONTHS) + r") (\d{4})$", re.I)
_REGION = re.compile(r"^Region (\d) - (.+)$")
_COUNT = re.compile(r"^\d{1,3}(,\d{3})*$")
_USD = re.compile(r"^\$\d{1,3}(,\d{3})*\.\d{2}$")
_PCT = re.compile(r"^\d{1,3}\.\d{2}%$")


def read_pages(data: bytes) -> list[list[dict]]:
    """pdfplumber words, one list per page."""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return [p.extract_words() for p in pdf.pages]


def _lines(words: list[dict]) -> list[list[dict]]:
    """Words grouped into lines by their top edge, each line sorted left to right."""
    lines: list[list[dict]] = []
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        if lines and abs(lines[-1][0]["top"] - w["top"]) < 3:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def _text(line: list[dict]) -> str:
    return " ".join(w["text"] for w in line)


def _month(text: str) -> str | None:
    m = _MONTH.match(text)
    return f"{m[2]}-{MONTHS.index(m[1].upper()) + 1:02d}" if m else None


def _prev_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


def sfy_months(sfy: int) -> list[str]:
    """July of sfy-1 through June of sfy."""
    return [f"{sfy - 1}-{m:02d}" for m in range(7, 13)] + [f"{sfy}-{m:02d}" for m in range(1, 7)]


def _joined_values(words: list[dict]) -> tuple[list[str], set[int]]:
    """Value words with touching neighbors joined; returns texts and the indexes that were joined."""
    texts: list[str] = []
    joined: set[int] = set()
    prev = None
    for w in words:
        if prev is not None and w["x0"] - prev["x1"] < JOIN_GAP:
            texts[-1] += w["text"]
            joined.add(len(texts) - 1)
        else:
            texts.append(w["text"])
        prev = w
    return texts, joined


def _value(kind: str, cell: str, where: str) -> int | Decimal | None:
    if kind == "count":
        if not _COUNT.match(cell):
            raise ParseError(f"{where}: not a count: {cell!r}")
        return int(cell.replace(",", ""))
    if kind == "usd":
        if _COUNT.match(cell):  # whole dollars printed without "$" or cents
            return int(cell.replace(",", "")) * 100
        if not _USD.match(cell):
            raise ParseError(f"{where}: not a dollar amount: {cell!r}")
        return int(cell[1:].replace(",", "").replace(".", ""))  # cents
    if cell == "-":
        return None
    if not _PCT.match(cell):
        raise ParseError(f"{where}: not a percentage: {cell!r}")
    return Decimal(cell[:-1])


@dataclass
class Row:
    label: str
    values: list  # per TableSpec.columns: int counts, int cents, Decimal or None percents
    joined: set[int]
    page: int  # 1-based
    mismatch: set[int] = field(default_factory=set)  # total columns that differ from SNAP + LaCAP
    bare: set[int] = field(default_factory=set)  # dollar columns printed as a bare integer, without cents


@dataclass
class MonthTable:
    month: str
    printed: str
    parishes: dict[str, Row] = field(default_factory=dict)  # by printed name
    regions: dict[int, Row] = field(default_factory=dict)
    others: dict[str, Row] = field(default_factory=dict)  # Other, Virtual n
    others_total: Row | None = None
    state: Row | None = None


def _labels() -> list[str]:
    """Every row label, longest first so "Jefferson Davis" wins over "Jefferson"."""
    labels = list(BY_PRINTED) + [f"{n} Region Totals" for n in REGIONS.values()] + list(OTHER_ROWS) + list(OTHERS_TOTAL) + [STATE_LABEL]
    return sorted(labels, key=lambda s: -len(s.split()))


def _check_row(kind: str, row: Row, where: str) -> None:
    """Raise on a row whose figures disagree, except a SNAP + LaCAP split that misses
    its total: that total's column goes in row.mismatch."""
    v = row.values
    if kind == "part_reg":
        if v[0] + v[1] != v[2]:
            row.mismatch.add(2)
        gap = v[4] - v[5] - v[6]
        if gap and 4 in row.bare and abs(gap) < 100:  # a bare BENEFITS cell shows no cents: take them from the identity
            v[4] = v[5] + v[6]
        elif gap:
            raise ParseError(f"{where}: benefits minus reinstated {v[4]} - {v[5]} != {v[6]} (cents)")
    elif kind == "age":
        if v[0] + v[1] != v[2]:
            raise ParseError(f"{where}: children {v[0]} + adults {v[1]} != total recipients {v[2]}")
    elif kind == "apps":
        for k in (0, 3, 6):
            if v[k] + v[k + 1] != v[k + 2]:
                row.mismatch.add(k + 2)
        cert, rej = v[5], v[8]
        if cert + rej == 0:
            if v[9] is not None or v[10] is not None:
                raise ParseError(f"{where}: percentages printed with no decisions")
        else:
            for pct, part in ((v[9], cert), (v[10], rej)):
                # A percentage printed "-" beside decisions is not checked (decided 2026-10-24:
                # SFY 2025's July 2024 prints Pointe Coupee as 83 certified, 92 rejected, "- -");
                # the percentages are dropped, so no emitted value depends on it.
                if pct is not None and abs(pct - Decimal(100 * part) / (cert + rej)) > Decimal("0.01"):
                    raise ParseError(f"{where}: percentage {pct} disagrees with {cert} certified and {rej} rejected")


def _sum_check(kind: str, total: Row, parts: list[Row], what: str, month: str) -> None:
    for k, col in enumerate(SPECS[kind].columns):
        if col == "pct":
            continue
        s = sum(p.values[k] for p in parts)
        if s != total.values[k]:
            raise ParseError(f"{kind} {month}: {what} column {k + 1} is {total.values[k]}, its parts sum to {s}")


def parse_table(kind: str, pages_words: list[list[dict]]) -> dict[str, MonthTable]:
    """One parish report -> month -> MonthTable, with every total checked."""
    spec = SPECS[kind]
    labels = _labels()
    tables: dict[str, MonthTable] = {}
    order: list[str] = []
    cur: MonthTable | None = None
    region: int | None = None
    for i, words in enumerate(pages_words, start=1):
        lines = _lines(words)
        texts = [_text(line) for line in lines]
        if not texts or texts[0] != spec.title:
            raise ParseError(f"{kind} page {i}: expected title {spec.title!r}, got {texts[:1]}")
        month = _month(texts[1]) if len(texts) > 1 else None
        if month is None:
            raise ParseError(f"{kind} page {i}: no month under the title, got {texts[1:2]}")
        head = tuple(texts[2 : 2 + len(spec.header)])
        if head != spec.header:
            raise ParseError(f"{kind} page {i}: header changed: {head}")
        if cur is None or cur.month != month:
            if cur is not None and cur.state is None:
                raise ParseError(f"{kind} {cur.month}: month ends on page {i - 1} before {STATE_LABEL}")
            if month in tables:
                raise ParseError(f"{kind} page {i}: {month} appears again after another month")
            cur = tables[month] = MonthTable(month, texts[1])
            order.append(month)
            region = None
        elif texts[1] != cur.printed:
            raise ParseError(f"{kind} page {i}: month printed {texts[1]!r}, previous page {cur.printed!r}")
        for line in lines[2 + len(spec.header) :]:
            text = _text(line)
            where = f"{kind} {month} page {i}"
            if cur.state is not None:
                raise ParseError(f"{where}: line after {STATE_LABEL}: {text!r}")
            m = _REGION.match(text)
            if m:
                n = int(m[1])
                if REGIONS.get(n) != m[2]:
                    raise ParseError(f"{where}: unknown region heading {text!r}")
                if region is not None or n != len(cur.regions) + 1:
                    raise ParseError(f"{where}: region heading {text!r} out of order")
                region = n
                continue
            label = next((lab for lab in labels if [w["text"] for w in line[: len(lab.split())]] == lab.split()), None)
            if label is None:
                raise ParseError(f"{where}: unknown row {text!r}")
            texts_v, joined = _joined_values(line[len(label.split()) :])
            if len(texts_v) != len(spec.columns):
                raise ParseError(f"{where} {label}: expected {len(spec.columns)} values, got {len(texts_v)}: {texts_v}")
            row = Row(label, [_value(k, c, f"{where} {label}") for k, c in zip(spec.columns, texts_v)], joined, i,
                      bare={j for j, (k, c) in enumerate(zip(spec.columns, texts_v)) if k == "usd" and _COUNT.match(c)})
            _check_row(kind, row, f"{where} {label}")
            if label in BY_PRINTED:
                p = BY_PRINTED[label]
                if region != p.region:
                    raise ParseError(f"{where}: {label} listed under region {region}, expected {p.region}")
                if label in cur.parishes:
                    raise ParseError(f"{where}: {label} listed twice")
                cur.parishes[label] = row
            elif label.endswith(" Region Totals"):
                if region is None or label != f"{REGIONS[region]} Region Totals":
                    raise ParseError(f"{where}: {label!r} outside its region")
                members = [cur.parishes[p.printed] for p in PARISHES if p.region == region and p.printed in cur.parishes]
                if len(members) != sum(1 for p in PARISHES if p.region == region):
                    raise ParseError(f"{where}: {label} before all its parishes")
                _sum_check(kind, row, members, label, month)
                cur.regions[region] = row
                region = None
            elif label in OTHER_ROWS:
                if len(cur.regions) != len(REGIONS) or label in cur.others:
                    raise ParseError(f"{where}: {label!r} out of place")
                cur.others[label] = row
            elif label in OTHERS_TOTAL:
                if cur.others_total is not None or list(cur.others) != list(OTHER_ROWS):
                    raise ParseError(f"{where}: {label} before {OTHER_ROWS}")
                _sum_check(kind, row, list(cur.others.values()), label, month)
                cur.others_total = row
            else:  # STATE TOTALS
                if cur.others_total is None:
                    raise ParseError(f"{where}: {STATE_LABEL} before {OTHERS_TOTAL[0]}")
                _sum_check(kind, row, list(cur.regions.values()) + [cur.others_total], STATE_LABEL, month)
                cur.state = row
    if cur is None:
        raise ParseError(f"{kind}: empty report")
    if cur.state is None:
        raise ParseError(f"{kind} {cur.month}: report ends before {STATE_LABEL}")
    if order != sorted(order, reverse=True):
        raise ParseError(f"{kind}: months not newest first: {order}")
    return tables


@dataclass
class ClosureMonth:
    month: str  # effective month
    values: dict[str, int | None]  # measure -> count
    flags: tuple[str, ...]
    page: int


def parse_closures(pages_words: list[list[dict]]) -> dict[str, ClosureMonth]:
    """Closures by reason -> effective month -> counts, with every total checked."""
    known = {lab: (cat, slug) for cat, reasons in CLOSURE_REASONS.items() for lab, slug in reasons.items()}
    out: dict[str, ClosureMonth] = {}
    for i, words in enumerate(pages_words, start=1):
        lines = _lines(words)
        texts = [_text(line) for line in lines]
        if not texts or texts[0] != CLOSURES_TITLE:
            raise ParseError(f"closures page {i}: expected title {CLOSURES_TITLE!r}, got {texts[:1]}")
        m = _CLOSURE_MONTH.match(texts[1]) if len(texts) > 1 else None
        if not m:
            raise ParseError(f"closures page {i}: no report and effective month, got {texts[1:2]}")
        month = f"{m[3]}-{MONTHS.index(m[2].upper()) + 1:02d}"
        report = MONTHS.index(m[1].upper()) + 1
        if int(_prev_month(month)[5:]) != report:
            raise ParseError(f"closures page {i}: {texts[1]!r} is not a report on the month before closures take effect")
        if month in out:
            raise ParseError(f"closures page {i}: effective month {month} appears twice")
        if tuple(texts[2:4]) != CLOSURES_HEADER:
            raise ParseError(f"closures page {i}: header changed: {texts[2:4]}")
        where = f"closures {month} page {i}"
        values: dict[str, int | None] = {}
        pcts: dict[str, Decimal] = {}
        state: int | None = None
        category: str | None = None
        cats: dict[str, int] = {}
        members: dict[str, list[int | None]] = {}
        flags: list[str] = []
        for line in lines[4:]:
            text = _text(line)
            if text.startswith("*"):
                note = text.strip("*").strip()
                if note not in CLOSURE_NOTES:
                    raise ParseError(f"{where}: unrecognised note {text!r}")
                flags.append(CLOSURE_NOTES[note])
                continue
            if flags:
                raise ParseError(f"{where}: row after the footnote: {text!r}")
            # A label can hold a number ("...to Work 20 Hrs/Week"), so the label is
            # everything before a trailing count and percentage.
            tokens, joined = _joined_values(line)
            if len(tokens) >= 3 and _COUNT.match(tokens[-2]) and _PCT.match(tokens[-1]):
                label = " ".join(tokens[:-2])
                count, pct = int(tokens[-2].replace(",", "")), Decimal(tokens[-1][:-1])
            elif " ".join(tokens) in known:
                label, count, pct = " ".join(tokens), None, None
            else:
                raise ParseError(f"{where}: unreadable row {text!r}")
            if label == CLOSURES_STATE:
                if state is not None or values:
                    raise ParseError(f"{where}: {CLOSURES_STATE} out of place")
                state = count
                measure = "closures_total"
            elif label in CLOSURE_CATEGORIES:
                category = label
                if count is None or label in cats:
                    raise ParseError(f"{where}: category {label!r} blank or repeated")
                cats[label] = count
                members[label] = []
                measure = f"closures_{CLOSURE_CATEGORIES[label]}"
            elif label in known:
                cat, slug = known[label]
                if cat != category:
                    raise ParseError(f"{where}: {label!r} printed under {category!r}, expected {cat!r}")
                members[cat].append(count)
                measure = f"closures_{slug}"
            else:
                raise ParseError(f"{where}: unknown closure reason {label!r}")
            if measure in values:
                raise ParseError(f"{where}: {label!r} printed twice")
            values[measure] = count
            if count is not None:
                pcts[measure] = pct
        if state is None:
            raise ParseError(f"{where}: no {CLOSURES_STATE} row")
        if set(cats) != set(CLOSURE_CATEGORIES):
            raise ParseError(f"{where}: categories {sorted(set(CLOSURE_CATEGORIES) - set(cats))} missing")
        for cat, parts in members.items():
            known_parts = [p for p in parts if p is not None]
            if sum(known_parts) != cats[cat]:
                raise ParseError(f"{where}: {cat} is {cats[cat]}, its reasons sum to {sum(known_parts)}")
        if sum(cats.values()) != state:
            raise ParseError(f"{where}: {CLOSURES_STATE} is {state}, categories sum to {sum(cats.values())}")
        for measure, pct in pcts.items():
            share = Decimal(100 * values[measure]) / state if state else Decimal(0)
            if abs(pct - share) > Decimal("0.01"):
                raise ParseError(f"{where}: {measure} printed {pct}%, count gives {share:.2f}%")
        out[month] = ClosureMonth(month, values, tuple(flags), i)
    if not out:
        raise ParseError("closures: empty report")
    return out


def repeated_closure_months(closures: dict[str, ClosureMonth]) -> set[str]:
    """Effective months whose State Total and every category total equal another month's
    of the same report: a page printed twice, which month's figures it holds unknown."""
    keys = {m: (c.values["closures_total"], *(c.values[f"closures_{slug}"] for slug in CLOSURE_CATEGORIES.values()))
            for m, c in closures.items()}
    return {m for m, k in keys.items() if sum(1 for k2 in keys.values() if k2 == k) > 1}


@dataclass(frozen=True)
class EditionDifference:
    month: str  # effective month
    earlier: int  # State Total the earlier edition prints for the month
    current: int  # State Total the file read prints for it
    same_page_as: str | None  # the month whose page in the file read equals the earlier edition's, reason by reason


def compare_closure_editions(earlier: dict[str, ClosureMonth], current: dict[str, ClosureMonth], *,
                             earlier_name: str = "the earlier edition", current_name: str = "the file read") -> list[EditionDifference]:
    """The effective months an earlier edition of a closures report prints differently from the
    file read, oldest first, each with the month of the file read that prints the earlier page.

    Only months the panel publishes a value for are compared: a month both files hold, and not
    one of the file read's repeated pages, whose closures are null (`repeated_closure_months`).
    An earlier edition stops sooner. A compared month that differs and is not in
    EFFECTIVE_MONTH_DISPUTED raises, because its rows would carry printed values that LDH has
    also printed otherwise, with no mark."""
    nulled = repeated_closure_months(current)
    out = []
    for month, page in sorted(earlier.items()):
        now = current.get(month)
        if now is None or month in nulled or now.values == page.values:
            continue
        before, after = page.values["closures_total"], now.values["closures_total"]
        if month not in EFFECTIVE_MONTH_DISPUTED:
            what = (f"the same State Total as {current_name}, {after:,}, with different reasons" if before == after
                    else f"State Total {before:,} where {current_name} prints {after:,}")
            raise ParseError(f"closures {month}: {earlier_name} prints {what}, and the month is not in EFFECTIVE_MONTH_DISPUTED; "
                             "add the month to EFFECTIVE_MONTH_DISPUTED after opening both pages")
        same = [m for m, c in sorted(current.items()) if c.values == page.values]
        out.append(EditionDifference(month, before, after, same[0] if same else None))
    return out


def check_age_against_part_reg(age: dict[str, MonthTable], part: dict[str, MonthTable]) -> None:
    """The age report's TOTAL RECIPIENTS equals the participation report's RECIPIENTS for every unit."""
    if set(age) != set(part):
        raise ParseError(f"age months {sorted(age)} differ from participation months {sorted(part)}")
    for month, a in age.items():
        p = part[month]
        pairs = [(name, a.parishes[name], p.parishes[name]) for name in BY_PRINTED]
        pairs += [("Other/Virtual", a.others_total, p.others_total), (STATE_LABEL, a.state, p.state)]
        for name, ar, pr in pairs:
            if ar.values[2] != pr.values[3]:
                raise ParseError(f"{month} {name}: age report total recipients {ar.values[2]} != participation recipients {pr.values[3]}")


@dataclass(frozen=True)
class ReportFile:
    pages: list[list[dict]]  # pdfplumber words per page
    vintage: str
    raw_sha256: str


_FILE = re.compile(r"^fy(\d{4})_fs_(part_reg|age|apps|closures)\.pdf$", re.I)


def report_kind(filename: str) -> tuple[int, str]:
    """(SFY, report key) from an LDH file name such as fy2026_FS_Part_Reg.pdf."""
    m = _FILE.match(filename)
    if not m:
        raise ParseError(f"{filename}: not an LDH SNAP report file name")
    return int(m[1]), m[2].lower()


def _dollars(cents: int) -> int:
    return (cents + 50) // 100


def _printed(kind: str, row: Row) -> dict[str, int]:
    """The row's emitted measures as printed, dollars whole."""
    spec = SPECS[kind]
    return {m: _dollars(v) if col == "usd" else v for col, m, v in zip(spec.columns, spec.names, row.values) if m is not None}


def defect_cells(kind: str, t: MonthTable) -> dict[tuple[str, str], tuple[str, ...]]:
    """(row, measure) -> flags, for each cell of a month's table that SLIPPED_ROWS or ZERO_ROWS
    makes null. A row is a printed parish name, OTHERS or STATE_LABEL. Raises when a named row
    prints anything but what the entry says, and on an all-zero applications row not named."""
    out: dict[tuple[str, str], tuple[str, ...]] = {}
    slip = SLIPPED_ROWS.get((kind, t.month))
    if slip is not None:
        for name, expected in slip.printed.items():
            values = _printed(kind, t.others_total if name == OTHERS else t.parishes[name])
            got = tuple(values[m] for m in slip.measures)
            if got != expected:
                raise ParseError(f"{kind} {t.month} {name}: prints {got}, not the {expected} SLIPPED_ROWS names; "
                                 "LDH may have corrected the page, so check it and the entry")
        flags = (DEFECT_FLAG, PARTIAL_FLAG) if slip.partial else (DEFECT_FLAG,)
        for name in [n for n in sorted(BY_PRINTED) if n >= slip.first] + [OTHERS]:
            out.update({(name, m): flags for m in slip.measures})
    if kind == "apps":
        measures = [m for m in SPECS[kind].names if m is not None]
        zero = {n for n, row in t.parishes.items() if not any(_printed(kind, row).values())}
        named = set(ZERO_ROWS.get(t.month, ()))
        if zero != named:
            raise ParseError(f"apps {t.month}: parishes printing zero in every column are {sorted(zero)}, and ZERO_ROWS names {sorted(named)}; "
                             "open the page and correct the entry")
        rows = sorted(named) + ([STATE_LABEL] if t.month in ZERO_ROWS_NULL_STATE else [])
        out.update({(name, m): (DEFECT_FLAG,) for name in rows for m in measures})
    return out


def check_short_parishes(t: MonthTable, defects: dict[tuple[str, str], tuple[str, ...]]) -> None:
    """The parishes whose dollars a recipient are over DOUBT_ABOVE times the state's are
    SHORT_PARISHES. A parish whose dollars are another's that month (`defects`) is not tested."""
    state = _printed("part_reg", t.state)
    line = DOUBT_ABOVE * state["benefits_usd"] / state["persons"]
    for name, row in t.parishes.items():
        v = _printed("part_reg", row)
        if (name, "benefits_usd") in defects or (v["benefits_usd"] > line * v["persons"]) == (name in SHORT_PARISHES):
            continue
        raise ParseError(f"part_reg {t.month} {name}: ${v['benefits_usd']:,} for {v['persons']:,} recipients is "
                         f"{'not ' if name in SHORT_PARISHES else ''}over ${line:.0f} each, {DOUBT_ABOVE} times the state's, and SHORT_PARISHES says otherwise; "
                         "see whether its count of people is still in doubt and correct the entry (docs/sources/la.md, section 12)")


def table_rows(kind: str, tables: dict[str, MonthTable], src: ReportFile) -> list[StateRow]:
    """One parish report's tables -> rows, the cells `defect_cells` names null."""
    spec = SPECS[kind]
    rows: list[StateRow] = []
    for month, t in sorted(tables.items()):
        defects = defect_cells(kind, t)
        if kind == "part_reg":
            check_short_parishes(t, defects)
        units = [(BY_PRINTED[p.printed].unit_id, p.county_fips, p.printed, p.printed, t.parishes[p.printed], []) for p in PARISHES]
        units.append((OTHER_UNIT_ID, None, t.others_total.label, OTHERS, t.others_total, []))
        units.append((STATE_UNIT_ID, None, STATE_LABEL, STATE_LABEL, t.state, ["state_total"]))
        for unit_id, fips, name, key, row, base in units:
            for k, (col, measure) in enumerate(zip(spec.columns, spec.names)):
                if measure is None:
                    continue
                flags = list(base)
                value = row.values[k]
                if (key, measure) in defects:
                    value = None
                    flags += defects[key, measure]
                else:
                    if k in row.joined:
                        flags.append("split_number_joined")
                    if k in row.mismatch:
                        flags.append("component_mismatch")
                    if col == "usd":
                        if value % 100:
                            flags.append("cents_rounded")
                        value = _dollars(value)
                    if key in SHORT_PARISHES and measure.startswith(("persons", "households")):
                        flags.append(DOUBT_FLAG)
                rows.append(_row(src, unit_id, fips, name, month, measure, value, flags))
    return rows


def _row(src: ReportFile, unit_id: str, fips: str | None, name: str, month: str, measure: str, value: int | None, flags: list[str]) -> StateRow:
    return StateRow(
        state_fips=STATE_FIPS, county_fips=fips, source_unit_id=unit_id, source_unit_name=name,
        month=month, measure=measure, value=value, flags=tuple(flags),
        source_id=SOURCE_ID, vintage=src.vintage, raw_sha256=src.raw_sha256,
    )


def parse_sfy(files: dict[str, ReportFile], *, sfy: int) -> list[StateRow]:
    """All four reports of one SFY -> rows. `sfy` is the year the SFY ends (2026 = July 2025 to June 2026)."""
    missing = sorted((set(SPECS) | {"closures"}) - set(files))
    if missing:
        raise ParseError(f"SFY {sfy}: no {missing} report")
    tables = {kind: parse_table(kind, files[kind].pages) for kind in SPECS}
    closures = parse_closures(files["closures"].pages)
    allowed = sfy_months(sfy)
    months = sorted(tables["part_reg"])
    if months != allowed[: len(months)]:
        raise ParseError(f"SFY {sfy}: participation months {months} are not July {sfy - 1} onward without gaps")
    for kind in ("age", "apps"):
        if sorted(tables[kind]) != months:
            raise ParseError(f"SFY {sfy}: {kind} months {sorted(tables[kind])} differ from participation months {months}")
    effective = [m for m in allowed[1:]] + [f"{sfy}-07"]
    if sorted(closures) != effective[: len(closures)]:
        raise ParseError(f"SFY {sfy}: closures effective months {sorted(closures)} are not August {sfy - 1} onward without gaps")
    check_age_against_part_reg(tables["age"], tables["part_reg"])

    rows = [r for kind in SPECS for r in table_rows(kind, tables[kind], files[kind])]
    repeated = repeated_closure_months(closures)
    for month, c in sorted(closures.items()):
        disputed = EFFECTIVE_MONTH_DISPUTED.get(month)
        if disputed is not None and c.values["closures_total"] != disputed:
            raise ParseError(f"closures {month} page {c.page}: State Total prints {c.values['closures_total']}, not the {disputed} "
                             "EFFECTIVE_MONTH_DISPUTED names; LDH has changed the page, so check its heading and the entry")
        for measure, value in c.values.items():
            flags = ["state_total", "closure_effective_month", *c.flags, *([DISPUTED_FLAG] if disputed is not None else [])]
            if month in repeated:
                value = None
                flags.append(DEFECT_FLAG)
            elif value is None:
                flags.append("not_reported")
            rows.append(_row(files["closures"], STATE_UNIT_ID, None, STATE_LABEL, month, measure, value, flags))
    return rows
