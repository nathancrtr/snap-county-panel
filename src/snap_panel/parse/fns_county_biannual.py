"""Parse the FNA bi-annual project-area file (FNS-388A, "snap-zip-fns388a")
into long rows.

The zip holds one workbook per January and July since 1989: .xls through
July 2019 and for January 2021, .xlsx for the other months from January 2020.
Names are inconsistent ("Jan 2017.xls", "JUL 2025.xlsx"). Each member from 2015
has one populated sheet ("Sheet1" or "Page"):

    row 1   "NATIONAL DATA BANK VERSION 8.2 ..."  I1 = data-as-of date, MM/DD/YYYY text
    row 2   "SS7 - CHOOSE UP TO 99 VARIABLES ..."
    row 3   "Jul 2025"  H3 = revision note on some vintages
    row 4   header: Substate/Region, then seven measures in B, D, F, H, J, L, N
            with empty spacer columns between
    then    one row per project area, "0100101 AL EBT AUTAUGA CO FS OFF"
    then    "U.S. Summary", then footnotes

The 7-digit code is state (2) + county (3) + project-area suffix (2). County
000 is a statewide row (New York, Massachusetts, ...). Some codes have a county
part that is not a Census county: tribal areas and FNA-only numbers. Those get
county_fips None and the flag "unmatched_county".

Some codes name a county by a number that is not its FIPS code: a code FIPS has
retired (Dade 12025), a number of FNA's own (Colorado's Adams 127), or, in
Delaware, 1 to 3 in alphabetical order. RECODED_COUNTIES gives each its Census
code. A row of those codes printing another name raises, and so does any other
Delaware code, rather than be read as FIPS. Other rows carry a real county's
code and are not that county: Alaska's one statewide row, a caseload the
state counts apart, an office of several counties, and Illinois's administrative
units. NOT_THAT_COUNTY names them, and they are unmatched. Any other code that
matches a Census county is taken at face value; tests/test_fns_county.py checks
that each prints that county's name, in every archived file.

One code can carry several rows that differ only in name (Utah's EBT and SSI
lines share 4992509), so a row is keyed by (fns_code, fns_name). Several
project areas in one county stay separate rows. Blank cells ("  ") become null
with "not_reported". A total whose PA and non-PA parts are both present but do
not add up is flagged "component_mismatch". The column sums must equal the
"U.S. Summary" row exactly, which proves every project-area row was read.

Some rows print another project area's values: the whole row, persons,
households and issuance together, so the state's sum is right and its counties
are not. RELABELED_ROWS names each one; every measure of it is null with
"source_defect". DEFECT_CELLS names the other cells shown to be wrong, by measure:
another area's figure in some measures only, counts cut short, and a total missing
one of its parts. They are null with the same flag, and the row's other measures
stand. `as_printed` reads the file without nulling either, for the checks in
validate/fns_county.py, which looks for rows like these that are not named yet.
"""

from __future__ import annotations

import datetime as dt
import io
import re
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Iterator

import openpyxl
import xlrd

from snap_panel.crosswalk.counties import load_counties

SOURCE_ID = "fns_county_biannual"

# header text -> measure, for columns B, D, F, H, J, L, N
HEADER = (
    ("SNAP All Persons Public Assistance Participation", "persons_pa"),
    ("SNAP All Persons Non-Public Assistance Participation", "persons_non_pa"),
    ("Calc: SNAP Total PA and Non-PA People", "persons"),
    ("SNAP All Households Public Assistance Participation", "households_pa"),
    ("SNAP All Households Non-Public Assistance Participation", "households_non_pa"),
    ("Calc: SNAP Total PA and Non-PA Households", "households"),
    ("SNAP All Total Actual PA & Non-PA Issuance", "benefits_usd"),
)
MEASURES = tuple(m for _, m in HEADER)
_VALUE_COLS = (1, 3, 5, 7, 9, 11, 13)
_COMPONENTS = {"persons": ("persons_pa", "persons_non_pa"), "households": ("households_pa", "households_non_pa")}

_MONTHS = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), start=1)}
_MONTH_LABEL = re.compile(r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{4})$", re.IGNORECASE)
_MEMBER = re.compile(r"^(?:.*/)?((?:Jan|Jul) \d{4})\.xlsx?$", re.IGNORECASE)
_CODE_ROW = re.compile(r"^(\d{2})(\d{3})(\d{2}) ([A-Z]{2}) (.+)$")
_AS_OF = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
_SUMMARY = "U.S. Summary"

# Postal abbreviation -> FIPS, to check the code's state part against the
# abbreviation printed beside it.
POSTAL_FIPS = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08", "CT": "09",
    "DE": "10", "DC": "11", "FL": "12", "GA": "13", "HI": "15", "ID": "16", "IL": "17",
    "IN": "18", "IA": "19", "KS": "20", "KY": "21", "LA": "22", "ME": "23", "MD": "24",
    "MA": "25", "MI": "26", "MN": "27", "MS": "28", "MO": "29", "MT": "30", "NE": "31",
    "NV": "32", "NH": "33", "NJ": "34", "NM": "35", "NY": "36", "NC": "37", "ND": "38",
    "OH": "39", "OK": "40", "OR": "41", "PA": "42", "RI": "44", "SC": "45", "SD": "46",
    "TN": "47", "TX": "48", "UT": "49", "VT": "50", "VA": "51", "WA": "53", "WV": "54",
    "WI": "55", "WY": "56", "AS": "60", "GU": "66", "MP": "69", "PR": "72", "VI": "78",
}
# FNA numbers Guam and the Virgin Islands 14 and 52, the codes FIPS once
# reserved for them, rather than today's 66 and 78.
FNS_STATE_CODES = {"14": "66", "52": "78"}
# Codes whose county part is not the county's FIPS code: code -> (the name printed beside it,
# the Census county). Read as FIPS they would match no county, or another: Delaware's Sussex
# would land on New Castle, and Virginia's Alleghany lands on Arlington. Each prints the one name
# in every file from January 2015 that has it.
RECODED_COUNTIES: dict[str, tuple[str, str]] = {
    "0402901": ("AZ EBT LA PAZ CO DES", "04012"),
    "0812701": ("CO EBT ADAMS CO DSS", "08001"),
    "0812901": ("CO EBT ARAPAHO CO. DSS", "08005"),
    "0813101": ("CO EBT BROOMFIELD", "08014"),
    # FNA numbers Delaware's counties 1, 2, 3 (Kent, New Castle, Sussex), where FIPS numbers
    # them 001, 003, 005. Another Delaware code stops the parse (RECODED_STATES).
    "1000112": ("DE EBT KENT", "10001"),
    "1000235": ("DE EBT NEW CASTLE", "10003"),
    "1000316": ("DE EBT SUSSEX CO.", "10005"),
    "1202501": ("FL EBT DADE CO DFS", "12086"),  # FIPS 12025 until Dade became Miami-Dade in 1997
    "1310001": ("GA EBT ECHOLS", "13101"),
    "4611301": ("SD EBT SHANNON CO FS CSHR", "46102"),  # FIPS 46113 until Shannon became Oglala Lakota in 2015
    "5101312": ("VA EBT Alleghany", "51005"),
    "5151501": ("VA EBT Bedford City", "51019"),  # a city until it rejoined Bedford County in 2013
}
RECODED_STATES = frozenset({"10"})

# Rows whose code is a Census county's and whose counts are not that county's: code -> the
# names it prints. A row of the same code printing another name keeps its county (Illinois's
# 1703101 was a Cook County office until 2017, and prints a medical unit since).
NOT_THAT_COUNTY: dict[str, frozenset[str]] = {
    "0100999": frozenset({"AL EBT AESAP - Alabama Dept. of HR"}),  # the elderly project, on Blount
    "0211005": frozenset({"AK EBT ALASKA"}),  # the whole state, on Juneau
    # Dodge, Steele and Waseca Counties together, on Steele.
    "2714701": frozenset({"MN EBT MN Prairie County Alliance", "MN GRH MN Prairie County Alliance", "MN SSI MN Prairie County Alliance"}),
    "2703501": frozenset({"MN SSI DIR DODGE CO SOCIAL SRVS"}),  # on Crow Wing
    # Illinois's administrative units, on Cook, Macon, Madison, Sangamon, Union and Winnebago.
    "1703100": frozenset({"IL EBT ILLINOIS"}),
    "1703101": frozenset({"IL EBT MED FIELD OPS - NORTH"}),
    "1703134": frozenset({"IL EBT TPSCKCENTRAL"}),
    "1703135": frozenset({"IL EBT MID SOUTH"}),
    "1703137": frozenset({"IL EBT MED FIELD OPS - CENTRAL"}),
    "1703138": frozenset({"IL EBT ALL KIDS"}),
    "1711502": frozenset({"IL EBT Medical Field Operations Downstate"}),
    "1711904": frozenset({"IL EBT DHS Alton SPC"}),
    "1711905": frozenset({"IL EBT DHS Alton Call Center"}),
    "1711906": frozenset({"IL EBT DHS Granite City SPC LTC"}),
    "1716704": frozenset({"IL EBT IHFS HBWD"}),
    "1716705": frozenset({"IL EBT Central Office LOTS"}),
    "1716706": frozenset({"IL EBT Medical Field Operations AHS"}),
    "1716707": frozenset({"IL EBT IHFS Bureau of All Kids"}),
    "1716708": frozenset({"IL EBT IHFS BCC"}),
    "1716709": frozenset({"IL EBT Central Office 238"}),
    "1718102": frozenset({"IL EBT DHS Anna SPC"}),
    "1720102": frozenset({"IL EBT Broadway Central", "IL EBT ABE CALL CENTER"}),
    "1720103": frozenset({"IL EBT Stroger"}),
    "1720104": frozenset({"IL EBT Hunter", "IL EBT MMU"}),
}


# Rows that print another project area's whole row, by month and code: (persons as printed,
# code of the area whose values they are). Each month's rows trade values among themselves,
# so the carried codes are the named codes again. The values follow the areas in alphabetical
# order of name while the rows are in code order: "Mc" sorts after "Ma", "St." after "Sh", and
# La Paz (code 029, FIPS 012) last. Found by matching every state's rows against each area's
# own level in the months around (all 22 months from January 2015) and against the state's
# own county series where the panel has one: Arizona's DES bulletin for July 2025 (Maricopa
# 474,490; FNA prints 459,808 on Mohave's row), North Carolina's workbooks for January and
# July 2023 and July 2025. Every measure of these rows is null with DEFECT_FLAG. A month whose
# named row prints other persons raises, so a corrected file is read again rather than nulled.
RELABELED_ROWS: dict[str, dict[str, tuple[int, str]]] = {
    "2016-01": {  # Georgia
        "1318901": (3006, "1319301"),  # McDuffie prints Macon
        "1319101": (4642, "1319501"),  # McIntosh prints Madison
        "1319301": (2149, "1319701"),  # Macon prints Marion
        "1319501": (6063, "1318901"),  # Madison prints McDuffie
        "1319701": (2518, "1319101"),  # Marion prints McIntosh
    },
    "2017-01": {  # Ohio
        "3914103": (47112, "3915102"),  # Office World-Ross prints Stark
        "3915102": (24096, "3914103"),  # Stark prints Office World-Ross
    },
    "2020-07": {  # Arkansas
        "0512301": (8684, "0512501"),  # Saint Francis prints Saline
        "0512501": (2123, "0512701"),  # Saline prints Scott
        "0512701": (1014, "0512901"),  # Scott prints Searcy
        "0512901": (20255, "0513101"),  # Searcy prints Sebastian
        "0513101": (2541, "0513301"),  # Sebastian prints Sevier
        "0513301": (2965, "0513501"),  # Sevier prints Sharp
        "0513501": (5995, "0512301"),  # Sharp prints Saint Francis
    },
    "2021-01": {
        "0400901": (689, "0401101"),  # Arizona: Graham prints Greenlee
        "0401101": (5613, "0400901"),  # Greenlee prints Graham
        "2403701": (6169, "2403901"),  # Maryland: St. Mary's prints Somerset
        "2403901": (13172, "2403701"),  # Somerset prints St. Mary's
    },
    "2021-07": {
        "0512301": (6276, "0512501"),  # Arkansas, as in July 2020
        "0512501": (2062, "0512701"),
        "0512701": (914, "0512901"),
        "0512901": (16551, "0513101"),
        "0513101": (2308, "0513301"),
        "0513301": (2411, "0513501"),
        "0513501": (5342, "0512301"),
        "3711101": (4758, "3711301"),  # North Carolina: McDowell prints Macon
        "3711301": (3322, "3711502"),  # Macon prints Madison
        "3711502": (5139, "3711701"),  # Madison prints Martin
        "3711701": (8786, "3711101"),  # Martin prints McDowell
    },
    "2022-07": {"3711101": (4367, "3711301"), "3711301": (3224, "3711502"), "3711502": (4988, "3711701"), "3711701": (8267, "3711101")},
    "2023-01": {"3711101": (4664, "3711301"), "3711301": (3468, "3711502"), "3711502": (5480, "3711701"), "3711701": (9203, "3711101")},
    "2023-07": {"3711101": (4384, "3711301"), "3711301": (3358, "3711502"), "3711502": (5287, "3711701"), "3711701": (8670, "3711101")},
    "2025-07": {
        "0400901": (728, "0401101"),  # Arizona: Graham prints Greenlee
        "0401101": (5229, "0400901"),  # Greenlee prints Graham
        "0401301": (3088, "0402901"),  # Maricopa prints La Paz
        "0401501": (459808, "0401301"),  # Mohave prints Maricopa
        "0401701": (34897, "0401501"),  # Navajo prints Mohave
        "0401901": (27318, "0401701"),  # Pima prints Navajo
        "0402101": (140974, "0401901"),  # Pinal prints Pima
        "0402301": (59806, "0402101"),  # Santa Cruz prints Pinal
        "0402501": (10839, "0402301"),  # Yavapai prints Santa Cruz
        "0402701": (21238, "0402501"),  # Yuma prints Yavapai
        "0402901": (50418, "0402701"),  # La Paz prints Yuma
        "3711101": (3492, "3711301"),  # North Carolina, as in 2021 to 2023
        "3711301": (2799, "3711502"),
        "3711502": (4756, "3711701"),
        "3711701": (7029, "3711101"),
    },
}
DEFECT_FLAG = "source_defect"

# Cells FNA prints wrong in a row whose other measures stand, or whose figures are no other
# area's: month -> groups of (the measures that are wrong, {code: the figure printed}), the code
# followed by the row's label where rows share it. The
# figure is the group's persons, or its households or dollars where persons is not among them
# (_pin), and a named row printing another one raises, as in RELABELED_ROWS.
_PERSONS = ("persons_pa", "persons_non_pa", "persons")
_HOUSEHOLDS = ("households_pa", "households_non_pa", "households")
_DOLLARS = ("benefits_usd",)
DEFECT_CELLS: dict[str, tuple[tuple[tuple[str, ...], dict[str, int]], ...]] = {
    # Maryland: Wicomico and Worcester trade dollars ($39 and $324 a person as printed).
    "2015-01": ((_DOLLARS, {"2404501": 832886, "2404701": 2409200}),),
    # Colorado: Lake and La Plata, the next row, trade dollars, in two files.
    "2019-07": ((_DOLLARS, {"0806501": 411158, "0806701": 51945}),),
    "2020-01": ((_DOLLARS, {"0806501": 428042, "0806701": 53218}),),
    "2021-01": (
        # Indiana: from Monroe to Parke each row prints the dollars of the row above it. Monroe
        # prints Miami's 856,754 to the dollar. Perry, next, prints 375,181, which would fit
        # Parke's or its own, and is kept.
        (_DOLLARS, {
            "1810501": 856754, "1810701": 1820085, "1810901": 711383, "1811101": 1245066, "1811301": 299366,
            "1811501": 548924, "1811701": 71721, "1811901": 464574, "1812101": 434182,
        }),
        # New Mexico: from San Juan to Taos each row prints the people and households of the row
        # below it, while the dollars are not moved: at the $180 or so a person of the state's other
        # rows, Santa Fe's dollars are 16,400 people's, and San Miguel prints 16,144. Other rows are
        # erratic this month (Bernalillo, Cibola, Dona Ana, Eddy, Roosevelt, Sandoval, Torrance, and
        # Valencia among them) and fit no pattern that says whose figures they are; they are kept as
        # printed.
        (_PERSONS + _HOUSEHOLDS, {
            "3504501": 9493, "3504701": 16144, "3504901": 4237, "3505101": 5209, "3505301": 7157, "3505501": 5737,
        }),
    ),
    "2023-07": (
        # Hawaii: the part not on public assistance is blank, and the printed total is the other
        # part alone, 14 percent of the state's count (21,827 people against 156,352).
        (("persons", "households"), {
            "1500101": 5538, "1500306": 13564, "1500701": 857, "1500901": 1868,
        }),
        # Tennessee: twenty rows print 27 to 32 percent of the state's own count of people, and as
        # little of its households and dollars. The other 75 print the state's count.
        (MEASURES, {
            "4700501": 830, "4702101": 937, "4703901": 456, "4704301": 1448, "4705501": 1056, "4707101": 1234,
            "4707701": 1231, "4707901": 1435, "4708101": 974, "4708301": 349, "4708501": 566, "4709901": 1611,
            "4710101": 554, "4711701": 982, "4711901": 2181, "4712501": 6580, "4713501": 373, "4714701": 1793,
            "4716101": 431, "4718101": 558,
        }),
        # Texas: the last 34 rows, Taylor to Zavala, print 11 to 32 percent of the state's own count.
        # Tarrant, just before them, is cut too: 0.89 of the state's count, 8 percent under its own
        # usual ratio, where no other large county is as much as 2 percent under.
        (MEASURES, {
            "4843904": 182828, "4844101": 3011, "4844301": 6, "4844501": 339, "4844701": 20, "4844901": 1160,
            "4845102": 2204, "4845303": 15736, "4845501": 532, "4845701": 656, "4845901": 1713, "4846101": 77,
            "4846301": 978, "4846501": 1503, "4846701": 1121, "4846901": 2612, "4847101": 1291, "4847301": 1143,
            "4847501": 259, "4847701": 641, "4847903": 11384, "4848101": 1095, "4848301": 65, "4848502": 3038,
            "4848701": 292, "4848901": 841, "4849101": 5180, "4849301": 721, "4849501": 163, "4849701": 888,
            "4849901": 1125, "4850101": 129, "4850301": 312, "4850501": 608, "4850701": 547,
        }),
    ),
    # Arizona: the dollars alone are out of step, in the order of July 2025 (RELABELED_ROWS). DES's
    # bulletin has Maricopa at $91.2 million; FNA prints $90.7 million on Mohave's row.
    "2024-01": ((_DOLLARS, {
            "0400901": 138172, "0401101": 1029072, "0401301": 579992, "0401501": 90693647, "0401701": 6174755,
            "0401901": 5197099, "0402101": 26932162, "0402301": 10883034, "0402501": 1872897, "0402701": 3806148,
            "0402901": 8138731,
    }),),
    # Kansas: McPherson, Marion, and Marshall print one another's dollars, in alphabetical order.
    "2024-07": ((_DOLLARS, {
            "2011301": 92306, "2011501": 70147, "2011701": 192287,
    }),),
    # The same three, the other way around, in the households not on public assistance and so in
    # the total: Marion prints 502 where the state counts 265.
    "2025-01": ((("households_non_pa", "households"), {
            "2011301": 322, "2011501": 502, "2011701": 275,
    }),),
    # Michigan: Cass prints 4,463 people where the state counts 6,018, and Kalkaska 5,628 where it
    # counts 2,436. The households, and the people on public assistance, are in line.
    "2025-07": (
        (("persons_non_pa", "persons"), {
            "2602701": 4463, "2607901": 5628,
        }),
        # Utah: the households not on public assistance are blank, as in Hawaii's July 2023, and the
        # total is the other part alone; the dollars are $84,260 where FNA's state file has $33.4
        # million. The code has a second row, so this one is named by its label too.
        (("households", "benefits_usd"), {
            "4992509 UT EBT Utah Dept. of Workforce Services": 2350,
        }),
        # Hawaii's four rows are not named: they are the state's July 2024 counts printed again, and
        # a month FNA repeats is kept as printed (KNOWN_REPEATS in parse/fns_state_monthly.py).
    ),
}


def _pin(measures: tuple[str, ...]) -> str:
    """The measure whose printed figure DEFECT_CELLS gives for a group."""
    return next(m for m in ("persons", "households", "benefits_usd") if m in measures)


def named_defects() -> dict[tuple[str, str], frozenset[str]]:
    """(month, code) -> the measures RELABELED_ROWS and DEFECT_CELLS null there."""
    out = {(month, code): frozenset(MEASURES) for month, rows in RELABELED_ROWS.items() for code in rows}
    for month, groups in DEFECT_CELLS.items():
        for measures, printed in groups:
            for code in printed:
                out[month, code[:7]] = out.get((month, code[:7]), frozenset()) | frozenset(measures)
    return out


class ParseError(ValueError):
    pass


@dataclass(frozen=True)
class FnsCountyRow:
    state_fips: str
    county_fips: str | None  # five digits; None for statewide (county 000) or unmatched codes
    fns_code: str  # the 7-digit project-area code
    fns_name: str  # the label after the code, as printed, e.g. "AL EBT AUTAUGA CO FS OFF"
    month: str  # YYYY-MM
    measure: str
    value: int | None
    flags: tuple[str, ...]  # not_reported, component_mismatch, unmatched_county, source_defect
    data_as_of: str | None  # YYYY-MM-DD from row 1
    vintage: str  # fetch date YYYY-MM-DD
    raw_sha256: str
    source_id: str


def month_key(label: str) -> str:
    m = _MONTH_LABEL.match(label.strip())
    if not m:
        raise ParseError(f"not a month label: {label!r}")
    return f"{int(m.group(2)):04d}-{_MONTHS[m.group(1).title()]:02d}"


def _blank(cell) -> bool:
    return cell is None or (isinstance(cell, str) and not cell.strip())


def _value(cell, where: str) -> tuple[int | None, tuple[str, ...]]:
    if _blank(cell):
        return None, ("not_reported",)
    if isinstance(cell, bool) or not isinstance(cell, (int, float)):
        raise ParseError(f"{where}: unexpected cell value {cell!r}")
    if isinstance(cell, float) and not cell.is_integer():
        raise ParseError(f"{where}: non-integer count {cell!r}")
    return int(cell), ()


def _as_of(cell, sheet: str) -> str | None:
    if _blank(cell):
        return None
    if isinstance(cell, dt.datetime):
        return cell.date().isoformat()
    m = _AS_OF.match(str(cell).strip())
    if not m:
        raise ParseError(f"{sheet}: data-as-of cell I1 is not a date: {cell!r}")
    return dt.date(int(m.group(3)), int(m.group(1)), int(m.group(2))).isoformat()


def _sheet_rows(data: bytes) -> tuple[str, list[tuple]]:
    """(sheet name, rows as tuples of cell values) for the one populated sheet.

    .xlsx (a zip) goes through openpyxl, .xls (OLE2) through xlrd; empty xls
    cells become None so both formats look alike.
    """
    sheets: list[tuple[str, list[tuple]]] = []
    if data[:2] == b"PK":
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
        for ws in wb.worksheets:
            sheets.append((ws.title, [tuple(r) for r in ws.iter_rows(values_only=True)]))
    elif data[:4] == b"\xd0\xcf\x11\xe0":
        wb = xlrd.open_workbook(file_contents=data)
        for sh in wb.sheets():
            rows = []
            for i in range(sh.nrows):
                row = []
                for c in sh.row(i):
                    if c.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                        row.append(None)
                    elif c.ctype == xlrd.XL_CELL_DATE:
                        row.append(xlrd.xldate_as_datetime(c.value, wb.datemode))
                    elif c.ctype in (xlrd.XL_CELL_NUMBER, xlrd.XL_CELL_TEXT):
                        row.append(c.value)
                    else:  # boolean or error cell; _value refuses it
                        row.append(("xlrd", c.ctype, c.value))
                rows.append(tuple(row))
            sheets.append((sh.name, rows))
    else:
        raise ParseError(f"neither xlsx nor xls: starts {data[:8]!r}")
    populated = [(n, rows) for n, rows in sheets if any(not _blank(c) for r in rows for c in r)]
    if len(populated) != 1:
        raise ParseError(f"expected one populated sheet, found {[n for n, _ in populated]} of {[n for n, _ in sheets]}")
    return populated[0]


def parse_workbook(data: bytes, *, vintage: str, raw_sha256: str, county_fips: frozenset[str], as_printed: bool = False) -> list[FnsCountyRow]:
    """Parse one member workbook. `county_fips` is the set of five-digit Census county codes.
    `as_printed` keeps the figures RELABELED_ROWS and DEFECT_CELLS null."""
    sheet, table = _sheet_rows(data)
    if len(table) < 5:
        raise ParseError(f"{sheet}: only {len(table)} rows")
    title = table[0][0]
    if not isinstance(title, str) or not title.startswith("NATIONAL DATA BANK"):
        raise ParseError(f"{sheet}: row 1 is not the National Data Bank title: {title!r}")
    data_as_of = _as_of(table[0][8] if len(table[0]) > 8 else None, sheet)
    month_cell = table[2][0]
    if not isinstance(month_cell, str) or not _MONTH_LABEL.match(month_cell.strip()):
        raise ParseError(f"{sheet}: month not found in A3: {month_cell!r}")
    month = month_key(month_cell)
    header = table[3]
    got = tuple(str(header[j]).strip() if j < len(header) and header[j] is not None else None for j in range(14))
    want = ("Substate/Region",) + tuple(x for h, _ in HEADER for x in (h, None))[:-1]
    if got != want or any(not _blank(c) for c in header[14:]):
        raise ParseError(f"{sheet}: header row 4 moved or changed: {header}")

    relabeled = RELABELED_ROWS.get(month, {})
    defects = DEFECT_CELLS.get(month, ())
    rows: list[FnsCountyRow] = []
    sums = dict.fromkeys(MEASURES, 0)
    summary: tuple | None = None
    seen: set[tuple[str, str]] = set()
    for i, r in enumerate(table[4:], start=5):
        a = r[0] if r else None
        if summary is not None:
            if isinstance(a, str) and _CODE_ROW.match(a.strip()):
                raise ParseError(f"{sheet} row {i}: project area {a!r} after {_SUMMARY}")
            continue
        if a == _SUMMARY:
            summary = r
            continue
        m = _CODE_ROW.match(a.strip()) if isinstance(a, str) else None
        if not m:
            raise ParseError(f"{sheet} row {i}: unrecognised row before {_SUMMARY}: {r!r}")
        st, co, sx, postal, _ = m.groups()
        fns_code = st + co + sx
        fns_name = a.strip()[8:].strip()
        if (fns_code, fns_name) in seen:
            raise ParseError(f"{sheet} row {i}: duplicate project area {fns_code} {fns_name!r}")
        seen.add((fns_code, fns_name))
        state_fips = FNS_STATE_CODES.get(st, st)
        if POSTAL_FIPS.get(postal) != state_fips:
            raise ParseError(f"{sheet} row {i}: code {fns_code} is state {st} but the label says {postal!r}")
        if any(not _blank(c) for j, c in enumerate(r[1:], start=1) if j not in _VALUE_COLS):
            raise ParseError(f"{sheet} row {i}: value outside the measure columns: {r!r}")

        geo_flags: tuple[str, ...] = ()
        if fns_code in RECODED_COUNTIES:
            printed, fips = RECODED_COUNTIES[fns_code]
            if fns_name != printed:
                raise ParseError(f"{sheet} row {i}: {fns_code} prints {fns_name!r}, RECODED_COUNTIES names {printed!r}")
        elif st in RECODED_STATES:
            raise ParseError(f"{sheet} row {i}: {fns_code} {fns_name!r} is not in RECODED_COUNTIES, and its county part is not FIPS")
        elif co == "000":
            fips = None
        elif fns_name in NOT_THAT_COUNTY.get(fns_code, ()):
            fips, geo_flags = None, ("unmatched_county",)
        elif state_fips + co in county_fips:
            fips = state_fips + co
        else:
            fips, geo_flags = None, ("unmatched_county",)

        values: dict[str, tuple[int | None, tuple[str, ...]]] = {}
        for measure, j in zip(MEASURES, _VALUE_COLS):
            values[measure] = _value(r[j] if j < len(r) else None, f"{sheet} row {i} {measure}")
            if values[measure][0] is not None:
                sums[measure] += values[measure][0]
        if fns_code in relabeled:
            printed, _ = relabeled[fns_code]
            if values["persons"][0] != printed:
                raise ParseError(f"{sheet} row {i}: {fns_code} persons {values['persons'][0]}, RELABELED_ROWS names {printed} for {month}")
            if not as_printed:
                values = {measure: (None, (DEFECT_FLAG,)) for measure in MEASURES}
        for measures, printed_at in defects:
            named = printed_at.get(fns_code, printed_at.get(f"{fns_code} {fns_name}"))
            if named is None:
                continue
            pin = _pin(measures)
            if values[pin][0] != named:
                raise ParseError(f"{sheet} row {i}: {fns_code} {pin} {values[pin][0]}, DEFECT_CELLS names {named} for {month}")
            if not as_printed:
                values |= {measure: (None, (DEFECT_FLAG,)) for measure in measures}
        for measure in MEASURES:
            value, flags = values[measure]
            if measure in _COMPONENTS and value is not None:
                pa, non_pa = (values[c][0] for c in _COMPONENTS[measure])
                if pa is not None and non_pa is not None and pa + non_pa != value:
                    flags = flags + ("component_mismatch",)
            rows.append(
                FnsCountyRow(
                    state_fips=state_fips,
                    county_fips=fips,
                    fns_code=fns_code,
                    fns_name=fns_name,
                    month=month,
                    measure=measure,
                    value=value,
                    flags=flags + geo_flags,
                    data_as_of=data_as_of,
                    vintage=vintage,
                    raw_sha256=raw_sha256,
                    source_id=SOURCE_ID,
                )
            )
    if summary is None:
        raise ParseError(f"{sheet}: no {_SUMMARY!r} row")
    for table, codes in (("RELABELED_ROWS", set(relabeled)), ("DEFECT_CELLS", {code for _, printed_at in defects for code in printed_at})):
        missing = sorted(codes - {code for code, _ in seen} - {f"{code} {name}" for code, name in seen})
        if missing:
            raise ParseError(f"{sheet}: {table} names {missing} for {month}, not in the sheet")
    for measure, j in zip(MEASURES, _VALUE_COLS):
        total, _ = _value(summary[j], f"{sheet} {_SUMMARY} {measure}")
        if total != sums[measure]:
            raise ParseError(f"{sheet}: {measure} rows sum to {sums[measure]}, {_SUMMARY} says {total}")
    if not rows:
        raise ParseError(f"{sheet}: no project-area rows")
    return rows


def iter_members(zip_path: Path, min_month: str = "2015-01") -> Iterator[tuple[str, str, bytes]]:
    """Yield (member name, month YYYY-MM from the name, bytes) for months >= min_month, ascending."""
    with zipfile.ZipFile(zip_path) as zf:
        members = []
        for name in zf.namelist():
            if name.endswith("/"):
                continue
            m = _MEMBER.match(name)
            if not m:
                raise ParseError(f"{zip_path.name}: unexpected member {name!r}")
            month = month_key(m.group(1))
            if month >= min_month:
                members.append((month, name))
        months = [mo for mo, _ in members]
        if len(set(months)) != len(months):
            raise ParseError(f"{zip_path.name}: two members for one month: {sorted(members)}")
        for month, name in sorted(members):
            yield name, month, zf.read(name)


def census_county_fips(county_codes_path: Path | None = None) -> frozenset[str]:
    return frozenset(c.county_fips for c in load_counties(county_codes_path))


def parse_zip(
    zip_path: Path, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None, min_month: str = "2015-01", as_printed: bool = False
) -> list[FnsCountyRow]:
    counties = census_county_fips(county_codes_path)
    rows: list[FnsCountyRow] = []
    for name, month, data in iter_members(zip_path, min_month=min_month):
        try:
            parsed = parse_workbook(data, vintage=vintage, raw_sha256=raw_sha256, county_fips=counties, as_printed=as_printed)
        except ParseError as e:
            raise ParseError(f"{name}: {e}") from e
        bad = {r.month for r in parsed} - {month}
        if bad:
            raise ParseError(f"{name}: workbook says month {sorted(bad)}, member name says {month}")
        rows.extend(parsed)
    return rows


def to_dataframe(rows: Iterable[FnsCountyRow]):
    import polars as pl

    records = [asdict(r) for r in rows]
    for rec in records:
        rec["flags"] = list(rec["flags"])
    return pl.DataFrame(
        records,
        schema={
            "state_fips": pl.Utf8, "county_fips": pl.Utf8, "fns_code": pl.Utf8, "fns_name": pl.Utf8,
            "month": pl.Utf8, "measure": pl.Utf8, "value": pl.Int64, "flags": pl.List(pl.Utf8),
            "data_as_of": pl.Utf8, "vintage": pl.Utf8, "raw_sha256": pl.Utf8, "source_id": pl.Utf8,
        },
    )
