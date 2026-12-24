import json
import re
import zlib
from pathlib import Path

import pytest

from snap_panel.fetch.nj import archive_filename, discover_reports
from snap_panel.parse import nj
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.nj import STATE_UNIT_ID, parse_pdf

FIX = Path(__file__).parent / "fixtures"
JUL25 = FIX / "nj" / "2025-07_CPS_July2025.pdf"
JUN25 = FIX / "nj" / "2025-06_CPS_June2025.pdf"
MAY26 = FIX / "nj" / "page-12" / "2026-05_CPS_May2026.pdf"  # Table 7's page alone (the sidecar says how)
SEP23 = FIX / "nj" / "2023-09_cps_sept23.pdf"
NJ_INDEX = FIX / "nj" / "cps.shtml"
COUNTIES = FIX / "census" / "national_county2020_nj.txt"

MEASURES = {"households", "persons", "households_tanf", "persons_adults", "persons_children", "persons_age_60plus", "persons_disabled"}


def _parse(data: bytes, **kw):
    return parse_pdf(data, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, **kw)


def _parse_fixture(path: Path, month: str):
    meta = json.loads(path.with_suffix(".json").read_text())
    return parse_pdf(path.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], county_codes_path=COUNTIES, expected_month=month)


@pytest.fixture(scope="module")
def jul25():
    return _parse_fixture(JUL25, "2025-07")


@pytest.fixture(scope="module")
def jun25():
    return _parse_fixture(JUN25, "2025-06")


@pytest.fixture(scope="module")
def sep23():
    return _parse_fixture(SEP23, "2023-09")


def _one(rows, unit, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def _mangle(data: bytes, old: bytes, new: bytes) -> bytes:
    """Replace `old`, which must occur once among the PDF's compressed streams, with `new`
    (same length), recompressing in place and padding so every byte offset in the xref stays valid."""
    assert len(old) == len(new)
    hits = []
    for m in re.finditer(rb"/Length (\d+)>>\r?\nstream\r?\n", data):
        n, start = int(m.group(1)), m.end()
        try:
            text = zlib.decompress(data[start : start + n])
        except zlib.error:
            continue
        hits += [(m, n, start, text)] * text.count(old)
    assert len(hits) == 1, f"{old!r} occurs {len(hits)} times"
    m, n, start, text = hits[0]
    z = zlib.compress(text.replace(old, new), 9)
    assert len(z) <= n and len(str(len(z))) == len(m.group(1))
    head = data[: m.start()] + f"/Length {len(z)}>>".encode() + data[m.start() + len(f"/Length {n}>>") : start]
    return head + z + b"\n" * (n - len(z)) + data[start + n :]


def test_known_cells_july_2025(jul25):
    # Read by eye from the rendered fixture, PDF page 12 (printed "Page 8"), Table 7, July 2025.
    # NJ TOTAL row (persons TOTAL printed without a comma, "793116"):
    assert _one(jul25, STATE_UNIT_ID, "households").value == 426161
    assert _one(jul25, STATE_UNIT_ID, "persons").value == 793116
    assert _one(jul25, STATE_UNIT_ID, "households_tanf").value == 9667
    assert _one(jul25, STATE_UNIT_ID, "persons_adults").value == 461161
    assert _one(jul25, STATE_UNIT_ID, "persons_children").value == 331955
    assert _one(jul25, STATE_UNIT_ID, "persons_age_60plus").value == 173635
    assert _one(jul25, STATE_UNIT_ID, "persons_disabled").value == 235831
    # ATLANTIC, the first row: WFNJ/TANF 516, households TOTAL 17,642, Adults 19,653,
    # Children 12,116, persons TOTAL 31,769, Age 60+ 7,061, People with a disability 10,160.
    atl = {m: _one(jul25, "nj:34001", m).value for m in MEASURES}
    assert atl == {"households_tanf": 516, "households": 17642, "persons_adults": 19653, "persons_children": 12116,
                   "persons": 31769, "persons_age_60plus": 7061, "persons_disabled": 10160}
    # ESSEX persons TOTAL 117,281; HUNTERDON Age 60+ 903; CAPE MAY households TOTAL 4,258.
    assert _one(jul25, "nj:34013", "persons").value == 117281
    assert _one(jul25, "nj:34019", "persons_age_60plus").value == 903
    assert _one(jul25, "nj:34009", "households").value == 4258
    # WARREN, the last county row: households TOTAL 4,497, persons TOTAL 8,371, disability 2,806.
    assert _one(jul25, "nj:34041", "households").value == 4497
    assert _one(jul25, "nj:34041", "persons").value == 8371
    assert _one(jul25, "nj:34041", "persons_disabled").value == 2806


def test_month_units_and_flags(jul25):
    assert {r.month for r in jul25} == {"2025-07"}
    assert len({r.source_unit_id for r in jul25}) == 22
    counties = {r.county_fips for r in jul25 if r.source_unit_id != STATE_UNIT_ID}
    assert len(counties) == 21 and all(c.startswith("34") and len(c) == 5 for c in counties)
    assert {r.measure for r in jul25} == MEASURES
    assert len(jul25) == 22 * 7
    check_unique(jul25)
    assert _one(jul25, "nj:34009", "persons").source_unit_name == "CAPE MAY"
    # Eight counties dip in this month (test_july_2025_dip_is_on_the_eight_counties_that_fall_and_return).
    assert all(r.flags in ((), ("unexplained_spike",)) for r in jul25 if r.source_unit_id != STATE_UNIT_ID)
    st = [r for r in jul25 if r.source_unit_id == STATE_UNIT_ID]
    # The 21 counties add up to NJ TOTAL in this issue, so no component_mismatch.
    assert all(r.county_fips is None and r.source_unit_name == "NJ TOTAL" and r.flags == ("state_total",) for r in st)


def test_june_2025_hidden_text_and_glued_date(jun25):
    # Rendered page 12 shows NJ TOTAL persons 810,939 and households 435,351, % Chng "-2.7%".
    # The text layer also has a date glued to that % ("-2.7%6/1/2025") and a small "3" under
    # the persons TOTAL; neither is visible on the page.
    assert _one(jun25, STATE_UNIT_ID, "persons").value == 810939
    assert _one(jun25, STATE_UNIT_ID, "households").value == 435351
    assert _one(jun25, STATE_UNIT_ID, "persons_adults").value == 470908
    assert _one(jun25, STATE_UNIT_ID, "persons_age_60plus").value == 176636
    # BURLINGTON: % Chng "9.5% ∆" (one word in the text layer), then Adults 14,707, TOTAL 24,632.
    assert _one(jun25, "nj:34005", "households").value == 13184
    assert _one(jun25, "nj:34005", "persons_adults").value == 14707
    assert _one(jun25, "nj:34005", "persons").value == 24632
    assert all(r.flags == ("state_total",) for r in jun25 if r.source_unit_id == STATE_UNIT_ID)


def test_september_2023_marker_against_a_number(sep23):
    # Page 12, September 2023. Age 60+ is left-aligned in this issue, with the persons % Chng
    # marker printed against it: HUDSON "∆ 23,125", MONMOUTH "∆ 7,105", ATLANTIC "* 6,804".
    assert _one(sep23, "nj:34017", "persons_age_60plus").value == 23125
    assert _one(sep23, "nj:34017", "persons_disabled").value == 28749
    assert _one(sep23, "nj:34025", "persons_age_60plus").value == 7105
    assert _one(sep23, "nj:34001", "persons_age_60plus").value == 6804
    # HUNTERDON Age 60+ 833, the shortest left-aligned value; NJ TOTAL persons 784,758.
    assert _one(sep23, "nj:34019", "persons_age_60plus").value == 833
    assert _one(sep23, STATE_UNIT_ID, "persons").value == 784758
    assert _one(sep23, STATE_UNIT_ID, "persons_age_60plus").value == 160208
    assert all(r.flags == ("state_total",) for r in sep23 if r.source_unit_id == STATE_UNIT_ID)


def test_month_must_agree_with_index_label():
    with pytest.raises(ParseError, match="labeled 2025-06"):
        _parse(JUL25.read_bytes(), expected_month="2025-06")


def test_mangled_column_header_rejected():
    data = JUL25.read_bytes()
    old = b"(l)5(o)-6(w)-3( )5(i)5(n)-6(c)-7(o)-6(m)16(e)"  # "low income"
    # The rewrite itself must not break the file: an identity edit still parses.
    assert len(_parse(_mangle(data, old, old))) == 22 * 7
    with pytest.raises(ParseError, match="column header line 3"):
        _parse(_mangle(data, old, old.replace(b"(m)16(e)", b"(m)16(x)")))


def test_title_month_must_be_a_month():
    bad = _mangle(JUL25.read_bytes(), b"(J)8(U)", b"(J)8(V)")  # "FOR JULY 2025" -> "FOR JVLY 2025"
    with pytest.raises(ParseError, match="'JVLY' is not a month"):
        _parse(bad)


def test_unknown_county_rejected():
    bad = _mangle(JUL25.read_bytes(), b"(B)-3(E)6(R)-3(G)4(E)6(N)", b"(B)-3(E)6(R)-3(G)4(E)6(X)")
    with pytest.raises(ParseError, match="'BERGEX': not a New Jersey county"):
        _parse(bad)


def test_row_that_does_not_add_up_rejected():
    # ATLANTIC WFNJ/TANF 516 -> 517; 517 + 17,126 is not the households TOTAL 17,642.
    bad = _mangle(JUL25.read_bytes(), b"[(516)] TJ", b"[(517)] TJ")
    with pytest.raises(ParseError, match=r"'ATLANTIC'.*517 \+ .*17126 != .*17642"):
        _parse(bad)


def test_blank_cell_is_null_and_flagged():
    # Blank ATLANTIC Age 60+ (7,061).
    rows = _parse(_mangle(JUL25.read_bytes(), b"[(7)8(,)4(0)8(6)8(1)] TJ", b"[( )8( )4( )8( )8( )] TJ"))
    r = _one(rows, "nj:34001", "persons_age_60plus")
    assert r.value is None and r.flags == ("suppressed",)
    assert "component_mismatch" in _one(rows, STATE_UNIT_ID, "persons_age_60plus").flags
    assert _one(rows, STATE_UNIT_ID, "persons").flags == ("state_total",)


def test_discover_reports_from_archived_index():
    reports = discover_reports(NJ_INDEX.read_text(encoding="utf-8"))
    # Read by eye on the archived page: 2023 to 2026 headings, January 2023 to July 2026.
    assert list(reports)[0] == "2023-01" and list(reports)[-1] == "2026-07"
    assert len(reports) == 43
    assert reports["2024-12"] == "https://nj.gov/humanservices/dfd/news/reports/pdf/cps/2024/CPS_Dec2024.pdf"
    assert reports["2023-09"] == "https://nj.gov/humanservices/dfd/news/reports/pdf/cps/2023/cps_sept23.pdf"
    assert reports["2025-07"] == "https://nj.gov/humanservices/dfd/news/reports/pdf/cps/2025/CPS_July2025.pdf"
    # The 2021 heading has April as cps_aprr21.pdf; it is before the panel window unless asked for.
    assert discover_reports(NJ_INDEX.read_text(encoding="utf-8"), first_month="2021-01")["2021-04"].endswith("/2021/cps_aprr21.pdf")
    assert archive_filename("2023-09", reports["2023-09"]) == "2023-09_cps_sept23.pdf"


def test_discover_refuses_a_link_that_is_not_a_month():
    html = NJ_INDEX.read_text(encoding="utf-8").replace('rel="noopener">March</a>', 'rel="noopener">Q1</a>', 1)
    with pytest.raises(RuntimeError, match="'Q1', not a month name"):
        discover_reports(html)


def test_discover_refuses_a_link_under_the_wrong_year():
    html = NJ_INDEX.read_text(encoding="utf-8").replace("/pdf/cps/2026/CPS_May2026.pdf", "/pdf/cps/2025/CPS_May2026.pdf")
    with pytest.raises(RuntimeError, match="sits under the 2026 heading"):
        discover_reports(html)


def test_july_2025_dip_is_on_the_eight_counties_that_fall_and_return(jun25, jul25):
    # The counties whose households fall by more than 2.5 percent from June, in Table 7 of the two reports;
    # no other falls by 2. All seven measures carry the flag; NJ TOTAL does not.
    hh = {r.source_unit_name: r.value for r in jun25 if r.measure == "households"}
    fall = {r.source_unit_name: 1 - r.value / hh[r.source_unit_name] for r in jul25 if r.measure == "households" and r.source_unit_id != STATE_UNIT_ID}
    names = {"BURLINGTON", "CAMDEN", "CUMBERLAND", "MERCER", "MIDDLESEX", "MONMOUTH", "MORRIS", "PASSAIC"}
    assert {n for n, f in fall.items() if f > 0.025} == names and max(f for n, f in fall.items() if n not in names) < 0.02
    flagged = [r for r in jul25 if "unexplained_spike" in r.flags]
    assert {r.source_unit_name for r in flagged} == names and len(flagged) == 8 * 7
    # Page 12, July 2025: CAMDEN "38,615" households and "72,648" persons; June prints 40,538 and 76,681.
    assert (_one(jul25, "nj:34007", "households").value, _one(jul25, "nj:34007", "persons").value) == (38615, 72648)
    assert not [r for r in jun25 if "unexplained_spike" in r.flags]


def test_may_2026_adults_and_persons_are_in_doubt_but_for_cape_may():
    rows = _parse_fixture(MAY26, "2026-05")
    # Page 12: ESSEX "61,579 ... 59,434 45,440 104,874"; NJ TOTAL "417,336 ... 432,344 315,780 748,124".
    assert [_one(rows, "nj:34013", m).value for m in ("households", "persons_adults", "persons_children", "persons")] == [61579, 59434, 45440, 104874]
    assert [_one(rows, STATE_UNIT_ID, m).value for m in ("households", "persons_adults", "persons")] == [417336, 432344, 748124]
    doubted = {(r.source_unit_name, r.measure) for r in rows if "doubtful_value" in r.flags}
    names = {r.source_unit_name for r in rows} - {"CAPE MAY"}
    assert len(names) == 21 and doubted == {(n, m) for n in names for m in ("persons", "persons_adults")}
    assert _one(rows, STATE_UNIT_ID, "persons").flags == ("state_total", "doubtful_value")


@pytest.mark.parametrize("month", ["2025-07", "2026-05"])
def test_a_flagged_month_printed_with_another_total_stops_the_parse(monkeypatch, month):
    monkeypatch.setitem(nj.FLAGGED_TOTALS, month, nj.FLAGGED_TOTALS[month] + 1)
    with pytest.raises(ParseError, match="the month was reissued"):
        _parse_fixture(JUL25 if month == "2025-07" else MAY26, month)


def _with_rows(monkeypatch, edit):
    """parse_pdf reading the page's lines after `edit` has changed them."""
    read = nj._lines
    monkeypatch.setattr(nj, "_lines", lambda page: edit(read(page)))


def _is(line, county: str) -> bool:
    return line[0]["text"] == county


def test_a_county_row_left_out_or_repeated_rejected(monkeypatch):
    with monkeypatch.context() as m:
        _with_rows(m, lambda lines: [line for line in lines if not _is(line, "BERGEN")])
        with pytest.raises(ParseError, match=r"counties missing: \['BERGEN'\]"):
            _parse(JUL25.read_bytes())
    _with_rows(monkeypatch, lambda lines: [copy for line in lines for copy in [line] * (1 + _is(line, "BERGEN"))])
    with pytest.raises(ParseError, match="row 'BERGEN': appears twice"):
        _parse(JUL25.read_bytes())
