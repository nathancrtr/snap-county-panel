import datetime as dt
import json
import re
import zlib
from dataclasses import replace
from pathlib import Path

import httpx
import pytest

from snap_panel.crosswalk.al import AESAP_UNIT_ID, STATE_UNIT_ID, CrosswalkError, build_al_crosswalk
from snap_panel.fetch.al import archive_filename, discover_reports, fetch_al
from snap_panel.parse.al import MEASURES, Line, parse_lines, parse_pdf, read_lines
from snap_panel.parse.common import ParseError, check_unique

FIX = Path(__file__).parent / "fixtures"
JAN_2023 = FIX / "al" / "2023-01_STAT0123.pdf"
MAY_2023 = FIX / "al" / "2023-05_STAT0523.pdf"
MAY_2026 = FIX / "al" / "2026-05_STAT0526.pdf"
AL_INDEX = FIX / "al" / "index.html"
COUNTIES = FIX / "census" / "national_county2020_al.txt"
MO_COUNTIES = FIX / "census" / "national_county2020_mo.txt"

AUTAUGA, DEKALB, FRANKLIN, GENEVA, ST_CLAIR, TALLADEGA, TALLAPOOSA, WINSTON = (
    "al:01001", "al:01049", "al:01059", "al:01061", "al:01115", "al:01121", "al:01123", "al:01133",
)


def _load(path: Path, month: str):
    meta = json.loads(path.with_suffix(".json").read_text())
    return parse_pdf(path.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], county_codes_path=COUNTIES, expected_month=month)


@pytest.fixture(scope="module")
def jan():
    return _load(JAN_2023, "2023-01")


@pytest.fixture(scope="module")
def may():
    return _load(MAY_2026, "2026-05")


@pytest.fixture(scope="module")
def jan_lines():
    return read_lines(JAN_2023.read_bytes())


@pytest.fixture(scope="module")
def may_lines():
    return read_lines(MAY_2026.read_bytes())


def _parse(data: bytes, expected_month: str = "2026-05"):
    return parse_pdf(data, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, expected_month=expected_month)


def _parse_lines(lines, **kw):
    return parse_lines(lines, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, **kw)


def _printed(rows, unit):
    """The unit's five measures in the table's column order."""
    by_measure = {r.measure: r.value for r in rows if r.source_unit_id == unit}
    assert len(by_measure) == 5, by_measure
    return tuple(by_measure[m] for m in ("households", "persons_pa", "persons_non_pa", "persons", "benefits_usd"))


def _mangle(data: bytes, old: bytes, new: bytes) -> bytes:
    """Replace the first `old` in the PDF's text content stream with `new` (same length),
    recompressing in place and padding so every byte offset in the xref stays valid."""
    assert len(old) == len(new)
    for m in re.finditer(rb"/Length (\d+)>>\r?\nstream\r?\n", data):
        n, start = int(m.group(1)), m.end()
        try:
            text = zlib.decompress(data[start : start + n])
        except zlib.error:
            continue
        if old not in text:
            continue
        z = zlib.compress(text.replace(old, new, 1), 9)
        assert len(z) <= n and len(str(len(z))) == len(m.group(1))
        head = data[: m.start()] + f"/Length {len(z)}>>".encode() + data[m.start() + len(f"/Length {n}>>") : start]
        return head + z + b"\n" * (n - len(z)) + data[start + n :]
    raise AssertionError(f"{old!r} not in any content stream")


def _edit(lines: list[Line], old: str, new: str | None) -> list[Line]:
    """The lines with the one whose text is `old` replaced by `new`, or dropped when new is None."""
    assert sum(line.text == old for line in lines) == 1, old
    out = []
    for line in lines:
        if line.text != old:
            out.append(line)
        elif new is not None:
            out.append(replace(line, text=new))
    return out


# Read from each fixture's pages, not from the parser: copied from the page text and then
# checked by eye against the rendered pages (2026-12-02).
# Columns: households, recipients in public assistance households, in non-public assistance
# households, total recipients, benefits issued.


def test_known_cells_january_2023(jan):
    # Page 42, the table's first page: the first row, the first county, DeKalb, and Franklin, its last row.
    assert _printed(jan, STATE_UNIT_ID) == (392726, 104158, 674727, 778885, 216913039)  # "TOTAL 392,726 104,158 674,727 778,885 $216,913,039.00"
    assert _printed(jan, AUTAUGA) == (2874, 744, 6365, 7109, 1890184)  # "Autauga 2,874 744 6,365 7,109 1,890,184.00"
    assert _printed(jan, DEKALB) == (5003, 864, 11555, 12419, 3562115)  # "DeKalb 5,003 864 11,555 12,419 3,562,115.00"
    assert _printed(jan, FRANKLIN) == (2087, 445, 4430, 4875, 1425069)  # "Franklin 2,087 445 4,430 4,875 1,425,069.00"
    # Page 43: Geneva, its first row; St. Clair; Talladega, its last row.
    assert _printed(jan, GENEVA) == (1876, 511, 3836, 4347, 1166489)  # "Geneva 1,876 511 3,836 4,347 1,166,489.00"
    assert _printed(jan, ST_CLAIR) == (4327, 981, 9276, 10257, 2776305)  # "St. Clair 4,327 981 9,276 10,257 2,776,305.00"
    assert _printed(jan, TALLADEGA) == (5228, 1567, 9808, 11375, 3078235)  # "Talladega 5,228 1,567 9,808 11,375 3,078,235.00"
    # Page 44: Tallapoosa, its first row; Winston, the last county; AESAP, the last row.
    assert _printed(jan, TALLAPOOSA) == (2910, 757, 5730, 6487, 1771991)  # "Tallapoosa 2,910 757 5,730 6,487 1,771,991.00"
    assert _printed(jan, WINSTON) == (1323, 371, 2827, 3198, 850756)  # "Winston 1,323 371 2,827 3,198 850,756.00"
    assert _printed(jan, AESAP_UNIT_ID) == (91115, 32059, 62229, 94288, 28254540)  # "AESAP 91,115 32,059 62,229 94,288 28,254,540.00"


def test_known_cells_may_2026(may):
    # Page 33: the first row, the first county, DeKalb, and Franklin, its last row.
    assert _printed(may, STATE_UNIT_ID) == (320745, 92970, 555950, 648920, 126239041)  # "TOTAL 320,745 92,970 555,950 648,920 $126,239,041.00"
    assert _printed(may, AUTAUGA) == (2530, 675, 5605, 6280, 1254924)  # "Autauga 2,530 675 5,605 6,280 1,254,924.00"
    assert _printed(may, DEKALB) == (4503, 836, 10092, 10928, 2235667)  # "DeKalb 4,503 836 10,092 10,928 2,235,667.00"
    assert _printed(may, FRANKLIN) == (1747, 416, 3579, 3995, 795057)  # "Franklin 1,747 416 3,579 3,995 795,057.00"
    # Page 34: Geneva, its first row; St. Clair; Winston; AESAP, the last row.
    assert _printed(may, GENEVA) == (1540, 490, 3060, 3550, 681837)  # "Geneva 1,540 490 3,060 3,550 681,837.00"
    assert _printed(may, ST_CLAIR) == (3099, 896, 6190, 7086, 1389786)  # "St. Clair 3,099 896 6,190 7,086 1,389,786.00"
    assert _printed(may, WINSTON) == (1141, 314, 2412, 2726, 525488)  # "Winston 1,141 314 2,412 2,726 525,488.00"
    assert _printed(may, AESAP_UNIT_ID) == (69633, 23200, 48357, 71557, 10635107)  # "AESAP 69,633 23,200 48,357 71,557 10,635,107.00"


def test_known_cells_may_2023():
    # The layout of May to July 2023: the page number shares the heading's line ("-31 TABLE 19."),
    # and the second page's rule line ends with the first word of "FOOD ASSISTANCE RECIPIENTS".
    rows = _load(MAY_2023, "2023-05")
    assert _printed(rows, STATE_UNIT_ID) == (390_591, 102_620, 670_193, 772_813, 145_854_051)
    assert _printed(rows, AUTAUGA) == (2_797, 703, 6_164, 6_867, 1_314_211)  # first row, page 35
    assert _printed(rows, FRANKLIN) == (2_019, 448, 4_284, 4_732, 899_440)  # last row of page 35
    assert _printed(rows, GENEVA) == (1_849, 485, 3_856, 4_341, 807_906)  # first row of page 36
    assert _printed(rows, WINSTON) == (1_308, 354, 2_748, 3_102, 566_691)
    assert _printed(rows, AESAP_UNIT_ID) == (92_602, 32_314, 63_485, 95_799, 13_962_551)
    assert len(rows) == 69 * 5 and not any(r.flags for r in rows if r.source_unit_id != STATE_UNIT_ID)


@pytest.mark.parametrize("which,month", [("jan", "2023-01"), ("may", "2026-05")])
def test_month_and_units(which, month, request):
    rows = request.getfixturevalue(which)
    assert {r.month for r in rows} == {month}
    assert {r.measure for r in rows} == set(MEASURES)
    assert len({r.source_unit_id for r in rows}) == 69
    counties = {r.county_fips for r in rows if r.county_fips is not None}
    assert len(counties) == 67 and all(c.startswith("01") and len(c) == 5 for c in counties)
    assert {r.source_unit_id for r in rows if r.county_fips is None} == {STATE_UNIT_ID, AESAP_UNIT_ID}
    assert all(r.source_unit_id == f"al:{r.county_fips}" for r in rows if r.county_fips is not None)
    assert len(rows) == 69 * 5
    assert all(r.state_fips == "01" and r.source_id == "al" and r.value is not None for r in rows)
    check_unique(rows)


def test_unit_names_as_printed(jan):
    names = {r.source_unit_id: r.source_unit_name for r in jan}
    assert names[STATE_UNIT_ID] == "TOTAL"
    assert names[AESAP_UNIT_ID] == "AESAP"
    assert names[DEKALB] == "DeKalb" and names[ST_CLAIR] == "St. Clair" and names[AUTAUGA] == "Autauga"


def test_state_total_flag_only_on_state_row(jan, may):
    for rows in (jan, may):
        assert {r.source_unit_id for r in rows if "state_total" in r.flags} == {STATE_UNIT_ID}
        assert all(r.flags == ("state_total",) for r in rows if r.source_unit_id == STATE_UNIT_ID)


def test_series_break_on_may_2026_counties_and_aesap(jan, may):
    flagged = {r.source_unit_id for r in may if "series_break" in r.flags}
    assert len(flagged) == 68 and STATE_UNIT_ID not in flagged and AESAP_UNIT_ID in flagged
    assert all(r.flags == ("series_break",) for r in may if r.source_unit_id != STATE_UNIT_ID)
    assert all(r.flags == () for r in jan if r.source_unit_id != STATE_UNIT_ID)


def test_counties_and_aesap_sum_to_total(may):
    # The parser raises when they do not; this checks the rows it emits keep the identity.
    for measure in MEASURES:
        units = sum(r.value for r in may if r.measure == measure and r.source_unit_id != STATE_UNIT_ID)
        assert units == next(r.value for r in may if r.measure == measure and r.source_unit_id == STATE_UNIT_ID)


def test_month_must_agree_with_file_label():
    with pytest.raises(ParseError, match="2026-05 but the file is labeled 2026-04"):
        _parse(MAY_2026.read_bytes(), expected_month="2026-04")


def test_identity_mangle_still_parses():
    # The rewrite itself must not break the file.
    assert len(_parse(_mangle(MAY_2026.read_bytes(), b"(1,)4(540)", b"(1,)4(540)"))) == 69 * 5


def test_county_changed_so_sum_fails():
    # Geneva's households, 1,540 on page 34, become 1,541.
    bad = _mangle(MAY_2026.read_bytes(), b"(1,)4(540)", b"(1,)4(541)")
    with pytest.raises(ParseError, match=r"sum to 320746 households, TOTAL prints 320745"):
        _parse(bad)


def test_dollars_changed_so_sum_fails(jan_lines):
    # No identity within a row covers the dollars; only the column's sum does.
    lines = _edit(jan_lines, "Winston 1,323 371 2,827 3,198 850,756.00", "Winston 1,323 371 2,827 3,198 850,757.00")
    with pytest.raises(ParseError, match=r"sum to \d+ benefits_usd, TOTAL prints \d+"):
        _parse_lines(lines)


def test_series_break_is_the_month_and_not_the_months_after(may_lines):
    # May 2026's own lines under a June 2026 heading: the event flag belongs to May alone.
    assert sum(line.text == "MAY 2026" for line in may_lines) == 3  # Table 19's two pages and Table 20
    june = [replace(line, text="JUNE 2026") if line.text == "MAY 2026" else line for line in may_lines]
    rows = _parse_lines(june, expected_month="2026-06")
    assert {r.month for r in rows} == {"2026-06"} and not any("series_break" in r.flags for r in rows)
    assert sum("series_break" in r.flags for r in _parse_lines(may_lines, expected_month="2026-05")) == 68 * 5


def test_aesap_footnote_must_be_there(may_lines):
    lines = _edit(may_lines, "(AESAP) Alabama Elderly Simplified Application Project.", None)
    with pytest.raises(ParseError, match="appears 0 times after Table 19, expected once"):
        _parse_lines(lines)


def test_table_20_must_follow(may_lines):
    cut = next(i for i, line in enumerate(may_lines) if line.text == "TABLE 20.")
    with pytest.raises(ParseError, match="no 'TABLE 20.' heading after Table 19"):
        _parse_lines(may_lines[:cut])


def test_count_with_non_digit_rejected():
    # AESAP's households, 69,633, become 69,6x3.
    bad = _mangle(MAY_2026.read_bytes(), b"(69,)4(633)", b"(69,)4(6x3)")
    with pytest.raises(ParseError, match=r"2026-05 page 34: 'AESAP': not a count: '69,6x3'"):
        _parse(bad)


def test_unknown_row_name_rejected():
    bad = _mangle(MAY_2026.read_bytes(), b"Tc[(AESAP)]", b"Tc[(AESAX)]")
    with pytest.raises(ParseError, match=r"2026-05 page 34: 'AESAX' is not an Alabama county"):
        _parse(bad)


def test_letter_spaced_header_read(jan_lines):
    # January 2023 prints its header letter-spaced; the parse above only passes if those lines are recognized.
    assert "HOUSE- P UBLIC P UBLIC TOTAL BENEFITS" in [line.text for line in jan_lines]
    assert any(line.text.startswith("Average P er R ecipient") for line in jan_lines)


def test_unrecognized_line_inside_table_rejected(jan_lines):
    lines = _edit(jan_lines, "1/ Re: Households:", "1/ Re: Households and cases:")
    with pytest.raises(ParseError, match=r"2023-01 page 43: not a Table 19 line"):
        _parse_lines(lines)


def test_unrecognized_footer_line_rejected(jan_lines):
    lines = _edit(jan_lines, "(AESAP) Alabama Elderly Simplified Application Project.", "(AESAP) Something else.")
    with pytest.raises(ParseError, match="not a Table 19 footer line"):
        _parse_lines(lines)


def test_missing_county_rejected(jan_lines):
    lines = _edit(jan_lines, "Winston 1,323 371 2,827 3,198 850,756.00", None)
    with pytest.raises(ParseError, match=r"no row for \['Winston'\]"):
        _parse_lines(lines)


def test_duplicate_county_rejected(jan_lines):
    lines = _edit(jan_lines, "Greene 841 284 1,577 1,861 497,806.00", "Geneva 841 284 1,577 1,861 497,806.00")
    with pytest.raises(ParseError, match="'Geneva' appears twice"):
        _parse_lines(lines)


def test_row_after_aesap_rejected(jan_lines):
    winston = next(line for line in jan_lines if line.text.startswith("Winston "))
    lines = _edit(jan_lines, winston.text, None)
    lines.insert(next(i for i, line in enumerate(lines) if line.text.startswith("AESAP ")) + 1, winston)
    with pytest.raises(ParseError, match="'Winston' follows 'AESAP'"):
        _parse_lines(lines)


def test_first_row_must_be_total(jan_lines):
    total = next(line for line in jan_lines if line.text.startswith("TOTAL "))
    lines = _edit(jan_lines, total.text, None)
    lines.insert(next(i for i, line in enumerate(lines) if line.text.startswith("Autauga ")) + 1, total)
    with pytest.raises(ParseError, match="first row is 'Autauga', expected 'TOTAL'"):
        _parse_lines(lines)


def test_non_zero_cents_rejected(jan_lines):
    lines = _edit(jan_lines, "Autauga 2,874 744 6,365 7,109 1,890,184.00", "Autauga 2,874 744 6,365 7,109 1,890,184.50")
    with pytest.raises(ParseError, match="not a whole-dollar amount: '1,890,184.50'"):
        _parse_lines(lines)


def test_recipient_split_must_add_up(jan_lines):
    lines = _edit(jan_lines, "Autauga 2,874 744 6,365 7,109 1,890,184.00", "Autauga 2,874 745 6,365 7,109 1,890,184.00")
    with pytest.raises(ParseError, match="'Autauga': public assistance 745 plus non-public assistance 6365 is not total recipients 7109"):
        _parse_lines(lines)


def test_continued_heading_month_must_agree(jan_lines):
    i = next(k for k, line in enumerate(jan_lines) if line.text.startswith("TABLE 19. (Cont'd)"))
    lines = jan_lines[: i + 1] + [replace(jan_lines[i + 1], text="FEBRUARY 2023")] + jan_lines[i + 2 :]
    with pytest.raises(ParseError, match="continued heading's month is not 2023-01"):
        _parse_lines(lines)


def test_crosswalk_resolves_printed_names_and_refuses_wrong_state():
    units = build_al_crosswalk(COUNTIES)
    assert len(units) == 68
    assert units["DeKalb"].county_fips == "01049" and units["St. Clair"].county_fips == "01115"
    assert units["AESAP"].unit_id == AESAP_UNIT_ID and units["AESAP"].county_fips is None
    with pytest.raises(CrosswalkError, match="lists 0 Alabama counties"):
        build_al_crosswalk(MO_COUNTIES)


def test_discover_reports_from_archived_index():
    reports = discover_reports(AL_INDEX.read_text(encoding="utf-8"))
    assert len(reports) == 43
    assert list(reports)[0] == "2023-01" and list(reports)[-1] == "2026-07"
    # Re-uploads carry a suffix and sit in a later upload month's folder.
    assert reports["2024-11"] == "https://dhr.alabama.gov/wp-content/uploads/2025/04/STAT1124-2.pdf"
    assert reports["2024-12"] == "https://dhr.alabama.gov/wp-content/uploads/2025/04/STAT1224-2.pdf"
    assert reports["2025-07"] == "https://dhr.alabama.gov/wp-content/uploads/2025/09/STAT0725.pdf"
    assert archive_filename("2024-11", reports["2024-11"]) == "2024-11_STAT1124-2.pdf"
    assert archive_filename("2025-07", reports["2025-07"]) == "2025-07_STAT0725.pdf"


def test_unit_ids_are_fixed():
    # Written out, not imported: the ids are in the panel and on the page.
    assert STATE_UNIT_ID == "al:state" and AESAP_UNIT_ID == "al:aesap"


def test_two_files_for_one_month_rejected():
    html = AL_INDEX.read_text(encoding="utf-8")
    assert "/2025/09/STAT0725.pdf" in html
    twice = html + '<a href="https://dhr.alabama.gov/wp-content/uploads/2026/11/STAT0725-2.pdf">Jul</a>'
    with pytest.raises(RuntimeError, match="links 2025-07 to two files"):
        discover_reports(twice)


def test_report_link_outside_the_pattern_rejected():
    html = AL_INDEX.read_text(encoding="utf-8")
    # Names the page already uses for 2011 to 2013, outside the series, are passed over.
    assert "STAT0712_2.pdf" in html and "STAT03132.pdf" in html
    for odd in ("STAT0826_2.pdf", "Stat0826.pdf", "STAT0826.pdf?ver=2"):
        more = html + f'<a href="https://dhr.alabama.gov/wp-content/uploads/2026/11/{odd}">Aug</a>'
        with pytest.raises(RuntimeError, match="under a name that is not STAT<MM><YY>.pdf"):
            discover_reports(more)


def _client(index_html: str) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith(".pdf"):
            return httpx.Response(200, content=b"%PDF-1.7 " + request.url.path.encode(), headers={"content-type": "application/pdf"})
        return httpx.Response(200, text=index_html, headers={"content-type": "text/html"})

    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def test_fetch_archives_the_page_and_each_month_under_its_month(tmp_path):
    raw = tmp_path / "data" / "raw"
    recs = fetch_al(raw_dir=raw, fetch_date=dt.date(2026, 12, 2), client=_client(AL_INDEX.read_text(encoding="utf-8")))
    names = [Path(r.path).name for r in recs]
    assert len(recs) == 44 and all(r.stored and r.source_id == "al" for r in recs)
    assert names[0] == "index.html" and names[1] == "2023-01_STAT0123.pdf" and names[-1] == "2026-07_STAT0726.pdf"
    assert "2024-11_STAT1124-2.pdf" in names
    assert (raw / "al" / "2026-12-02" / "2025-07_STAT0725.pdf").read_bytes().endswith(b"/2025/09/STAT0725.pdf")


def test_fetch_refuses_a_page_with_a_month_missing(tmp_path):
    html = AL_INDEX.read_text(encoding="utf-8")
    raw = tmp_path / "data" / "raw"
    assert html.count("/STAT0325.pdf") == 1 and html.count("/STAT0123.pdf") == 1
    with pytest.raises(RuntimeError, match=r"no report for \['2025-03'\] though it links later months"):
        fetch_al(raw_dir=raw, fetch_date=dt.date(2026, 12, 2), client=_client(html.replace("/STAT0325.pdf", "/gone.pdf")))
    with pytest.raises(RuntimeError, match="no STAT<MM><YY>.pdf link for 2023-01"):
        fetch_al(raw_dir=raw, fetch_date=dt.date(2026, 12, 3), client=_client(html.replace("/STAT0123.pdf", "/gone.pdf")))
    assert not list((raw / "al").glob("*/*.pdf"))
