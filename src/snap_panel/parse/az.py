"""Parse an Arizona DES Statistical Bulletin's SNAP county detail page.

Written from docs/sources/az.md before any bulletin reached disk, then
checked against all 44 archived bulletins on 2026-10-13. pdfplumber's
default word grouping reads the text layer cleanly: "La Paz", "Santa Cruz",
"Grand Total" and "July 2025 SNAP Detail" come out as words with spaces (the
note's spaceless forms came from a different extractor and are accepted too).

The county page is the one whose text contains "<Month> <Year> SNAP Detail".
Its table, after two header lines, is one row per county:

    [Region] County Households Persons Adults Children $Issuance $Avg/HH $Avg/Person

where the region label (Northern, Central, Southern) appears only on the
first county of its group, each region ends with a "Total ..." row and the
page with "Grand Total ...". The Maricopa group's first row begins with the
word "Region": the table's column header, printed on the same line because
the header spans two lines. It is read as the Maricopa label. Counts carry
thousands commas; dollars a `$`.

Measures: households, persons, persons_adults, persons_children,
benefits_usd (TotalIssuance, whole dollars; the footnote says P-EBT and
Summer EBT dollars are excluded, and counts those families only when they
also receive SNAP). The two
averages are derivable and dropped. GrandTotal becomes unit `az:state` with
`state_total`, and `component_mismatch` where it differs from the county sum.

Refused: no or more than one SNAP Detail page, a month on the page that
disagrees with the file name, a county row that does not parse, a county
missing, repeated or unknown, a region Total that is not the sum of its
counties, and persons that are not adults plus children (they add in every
county and month of the 44 bulletins).

Gila's adults and children carry `unexplained_spike` in August 2024 and May 2026
(SPIKE_CELLS; decided 2026-12-24). In each month about 600 more of the county's
recipients are printed as adults and 450 to 850 fewer as children than in the
months either side, while its persons and households stay level, and the bulletin
gives no reason (docs/sources/az.md, *In brief*). The figures are kept as printed.
A named cell printing anything else stops the parse.
"""

from __future__ import annotations

import io
import re

import pdfplumber

from snap_panel.crosswalk.az import N_COUNTIES, REGIONS, STATE_FIPS, AzCounty, build_az_crosswalk
from snap_panel.fetch.az import month_from_name
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "az"
STATE_UNIT_ID = "az:state"
STATE_NAME = "GrandTotal"
FIRST_MONTH = "2023-01"
MEASURES = ("households", "persons", "persons_adults", "persons_children", "benefits_usd")

SPIKE_FLAG = "unexplained_spike"
# (county, month) -> measure -> the figure as printed: kept, and marked a one-month jump or dip.
# Gila, August 2024: 6,486 adults and 4,032 children in July, 6,465 and 3,997 in September.
# Gila, May 2026: 3,518 and 1,985 in April, 3,533 and 2,034 in June.
SPIKE_CELLS: dict[tuple[str, str], dict[str, int]] = {
    ("Gila", "2024-08"): {"persons_adults": 7108, "persons_children": 3193},
    ("Gila", "2026-05"): {"persons_adults": 4120, "persons_children": 1550},
}

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
_DETAIL = re.compile(r"(" + "|".join(MONTHS) + r")\s*(\d{4})\s*SNAP\s*Detail", re.IGNORECASE)
_N = r"\d{1,3}(?:,\d{3})*"
# "Region" is the column header leaking onto the Maricopa row; it labels that group.
REGION_LABELS = {"Region": "Maricopa", "Maricopa": "Maricopa", "Northern": "Northern", "Central": "Central", "Southern": "Southern"}
HEADER = "HouseholdsPersonsAdultsChildrenTotalIssuance"  # the column header with its spaces dropped
HEADER_WORDS = ("Households", "Persons", "Adults", "Children")  # a line starting with one is the header, in some order
_ROW = re.compile(
    rf"^(?:(?P<region>Region|Maricopa|Northern|Central|Southern)\s+)?(?P<name>[A-Za-z][A-Za-z ]*?)\s+"
    rf"(?P<h>{_N})\s+(?P<p>{_N})\s+(?P<a>{_N})\s+(?P<c>{_N})\s+\$(?P<i>{_N})\s+\$[\d,]+\.\d{{2}}\s+\$[\d,]+\.\d{{2}}\s*$"
)
_TOTAL = re.compile(rf"^(?P<name>Total|Grand\s*Total)\s+(?P<h>{_N})\s+(?P<p>{_N})\s+(?P<a>{_N})\s+(?P<c>{_N})\s+\$(?P<i>{_N})\s+\$[\d,]+\.\d{{2}}\s+\$[\d,]+\.\d{{2}}\s*$")


def _int(text: str) -> int:
    return int(text.replace(",", ""))


def detail_page_texts(data: bytes) -> list[str]:
    """Text of every page that carries the SNAP Detail heading."""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages]
    return [t for t in texts if _DETAIL.search(t.replace(" ", "")) or _DETAIL.search(t)]


def parse_detail_text(text: str, *, where: str, county_codes_path=None) -> tuple[str, dict[str, tuple[int, ...]], tuple[int, ...]]:
    """(month, {Census county name: (h, p, a, c, issuance)}, GrandTotal values) from one page's text."""
    m = _DETAIL.search(text.replace(" ", "")) or _DETAIL.search(text)
    if not m:
        raise ParseError(f"{where}: no '<Month> <Year> SNAP Detail' heading")
    month = f"{int(m.group(2)):04d}-{MONTHS.index(m.group(1).capitalize()) + 1:02d}"
    counties = build_az_crosswalk(county_codes_path)
    values: dict[str, tuple[int, ...]] = {}
    region: str | None = None
    region_sum: list[int] | None = None
    grand: tuple[int, ...] | None = None
    header_seen = False
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if not header_seen and line.split(" ", 1)[0] in HEADER_WORDS:
            # The column header, read so a reordered or moved table refuses: the five columns the
            # regex reads, in this order. Anchored on a line that starts with a column word, so a
            # caption that mentions households above the table is not taken for the header.
            if not line.replace(" ", "").startswith(HEADER):
                raise ParseError(f"{where}: column header {line!r} is not 'Households Persons Adults Children Total Issuance'")
            header_seen = True
            continue
        t = _TOTAL.match(line)
        if t:
            vals = tuple(_int(t.group(k)) for k in ("h", "p", "a", "c", "i"))
            if t.group("name").replace(" ", "") == "GrandTotal":
                if grand is not None:
                    raise ParseError(f"{where}: two GrandTotal rows")
                grand = vals
            else:
                if region is None or region_sum is None:
                    raise ParseError(f"{where}: a region Total before any county row")
                if tuple(region_sum) != vals:
                    raise ParseError(f"{where}: {region} Total {vals} is not the sum of its counties {tuple(region_sum)}")
                region, region_sum = None, None
            continue
        r = _ROW.match(line)
        if not r:
            continue
        if not header_seen:
            raise ParseError(f"{where}: a county row before the column header: {line!r}")
        name = r.group("name").strip()
        if name not in counties:
            # A line of chart tokens that happens to look like a row, or a county the crosswalk lacks.
            raise ParseError(f"{where}: row {line!r} names no Arizona county")
        c: AzCounty = counties[name]
        if r.group("region"):
            if region is not None:
                raise ParseError(f"{where}: region {r.group('region')} starts before {region}'s Total")
            region, region_sum = REGION_LABELS[r.group("region")], [0, 0, 0, 0, 0]
        if region is None or c.region != region:
            raise ParseError(f"{where}: {c.name} appears under region {region!r}, the crosswalk says {c.region}")
        vals = tuple(_int(r.group(k)) for k in ("h", "p", "a", "c", "i"))
        if c.name in values:
            raise ParseError(f"{where}: {c.name} appears twice")
        if vals[1] != vals[2] + vals[3]:
            raise ParseError(f"{where}: {c.name} persons {vals[1]} is not adults {vals[2]} plus children {vals[3]}")
        values[c.name] = vals
        for i, v in enumerate(vals):
            region_sum[i] += v
    if grand is None:
        raise ParseError(f"{where}: no GrandTotal row")
    if len(values) != N_COUNTIES:
        missing = sorted({n for ns in REGIONS.values() for n in ns} - set(values))
        raise ParseError(f"{where}: {len(values)} county rows, expected {N_COUNTIES}; missing {missing}")
    return month, values, grand


def parse_pdf(data: bytes, *, vintage: str, raw_sha256: str, expected_month: str | None = None, where: str = "az bulletin", county_codes_path=None) -> list[StateRow]:
    pages = detail_page_texts(data)
    if len(pages) != 1:
        raise ParseError(f"{where}: {len(pages)} pages carry the SNAP Detail heading, expected 1")
    month, values, grand = parse_detail_text(pages[0], where=where, county_codes_path=county_codes_path)
    if expected_month is not None and month != expected_month:
        raise ParseError(f"{where}: the bulletin is for {month}, the file name says {expected_month}")
    counties = build_az_crosswalk(county_codes_path)
    rows: list[StateRow] = []
    sums = [0] * 5
    for name, vals in values.items():
        c = counties[name]
        named = SPIKE_CELLS.get((c.name, month), {})
        for i, measure in enumerate(MEASURES):
            if measure in named and vals[i] != named[measure]:
                raise ParseError(f"{where}: {c.name} {measure} {month} prints {vals[i]}, and SPIKE_CELLS names {named[measure]}; the bulletin was corrected or changed")
            flags = (SPIKE_FLAG,) if measure in named else ()
            rows.append(StateRow(STATE_FIPS, c.county_fips, c.unit_id, c.name, month, measure, vals[i], flags, SOURCE_ID, vintage, raw_sha256))
            sums[i] += vals[i]
    mismatch = ("component_mismatch",) if tuple(sums) != grand else ()
    for i, measure in enumerate(MEASURES):
        rows.append(StateRow(STATE_FIPS, None, STATE_UNIT_ID, STATE_NAME, month, measure, grand[i], ("state_total",) + mismatch, SOURCE_ID, vintage, raw_sha256))
    return rows


def parse_archived_name(name: str) -> str:
    try:
        return month_from_name(name)
    except ValueError as e:
        raise ParseError(str(e)) from e
