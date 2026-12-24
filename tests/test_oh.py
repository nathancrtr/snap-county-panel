import copy
import datetime as dt
import json
from pathlib import Path

import httpx
import pdfplumber
import pytest

from snap_panel.crosswalk.oh import CrosswalkError, build_oh_crosswalk
from snap_panel.fetch.archive import USER_AGENT
from snap_panel.fetch.oh import INDEX_URL, discover_listing, discover_reports, fetch_oh
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.oh import parse_pages, parse_pdf

FIX = Path(__file__).parent / "fixtures"
MAY = FIX / "oh" / "2026-05_CaseloadSummaryReportMay2026.pdf"
OCT = FIX / "oh" / "2025-10_CaseloadSummaryReportOctober2025.pdf"
JAN = FIX / "oh" / "2025-01_CaseloadSummaryReportJanuary2025.pdf"
FEB26 = FIX / "oh" / "2026-02_CaseloadSummaryReportFebruary2026.pdf"
JUL26 = FIX / "oh" / "2026-07_Caseload_Summary_Report_July_2026.pdf"
AUG26 = FIX / "oh" / "2026-08_Caseload_Summary_Report_August_2026.pdf"
SEP26 = FIX / "oh" / "2026-09_Caseload_Summary_Report_September_2026.pdf"
INDEX = FIX / "oh" / "index.html"
LISTING = FIX / "oh" / "PAMS_6.18.26_7.csv"
COUNTIES = FIX / "census" / "national_county2020_oh.txt"


def _meta(pdf: Path) -> dict:
    return json.loads(pdf.with_suffix(".json").read_text())


def _parse(pdf: Path, **kw):
    m = _meta(pdf)
    return parse_pdf(pdf.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES, **kw)


def _words(pdf: Path) -> list[list[dict]]:
    with pdfplumber.open(pdf) as doc:
        return [p.extract_words() for p in doc.pages]


def _parse_words(pages, **kw):
    return parse_pages(pages, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, **kw)


def _find(pages, page_no: int, text: str, nth: int = 0) -> dict:
    """The nth word on a 1-based page with this text."""
    hits = [w for w in pages[page_no - 1] if w["text"] == text]
    return hits[nth]


def _one(rows, unit, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


@pytest.fixture(scope="module")
def may():
    return _parse(MAY, expected_month="2026-05")


@pytest.fixture(scope="module")
def may_words():
    return _words(MAY)


def test_known_cells(may):
    # Read by eye from the rendered May 2026 report, not from the parser.
    # Page 6, Adams row: Households 2,850, Active Members 5,827, Adults 3,810, Children 2,017.
    assert _one(may, "oh:adams", "households").value == 2850
    assert _one(may, "oh:adams", "persons").value == 5827
    assert _one(may, "oh:adams", "persons_adults").value == 3810
    assert _one(may, "oh:adams", "persons_children").value == 2017
    # Page 6, Cuyahoga row, Active Members 170,304.
    assert _one(may, "oh:cuyahoga", "persons").value == 170304
    # Page 6, the row printed "Def/Paudling": Households 2,650.
    assert _one(may, "oh:def_paulding", "households").value == 2650
    # Page 7, South Central row, Active Members 19,032.
    assert _one(may, "oh:south_central", "persons").value == 19032
    # Page 7, No Caseworker Assigned row: 18, 18, 18, 0.
    assert _one(may, "oh:no_caseworker_assigned", "persons_children").value == 0
    # Page 7, Statewide row: Households 667,154, Active Members 1,281,674.
    assert _one(may, "oh:state", "households").value == 667154
    assert _one(may, "oh:state", "persons").value == 1281674
    # Page 3, Summary Data, SNAP Total Monthly Issuance $242,158,159.
    assert _one(may, "oh:state", "benefits_usd").value == 242158159


def test_month_and_units(may):
    assert {r.month for r in may} == {"2026-05"}
    check_unique(may)
    units = {r.source_unit_id for r in may}
    # 83 single counties + Def/Paulding + South Central + No Caseworker Assigned + Statewide
    assert len(units) == 87
    assert len({r.county_fips for r in may if r.county_fips}) == 83
    assert {r.state_fips for r in may} == {"39"}
    assert _one(may, "oh:adams", "persons").county_fips == "39001"
    assert _one(may, "oh:wyandot", "persons").county_fips == "39175"
    assert _one(may, "oh:def_paulding", "persons").source_unit_name == "Def/Paudling"
    assert len(may) == 86 * 4 + 5  # four measures per unit, plus the state row's benefits


def test_all_88_counties_covered_by_units(may):
    names = sorted({r.source_unit_name for r in may} - {"Statewide"})
    xw = build_oh_crosswalk(names, COUNTIES)
    members = [f for u in {u.unit_id: u for u in xw.values()}.values() for f in u.member_county_fips]
    assert len(members) == len(set(members)) == 88
    assert xw["South Central"].member_county_fips == ("39073", "39141", "39163")  # Hocking, Ross, Vinton
    assert xw["Def/Paudling"].member_county_fips == ("39039", "39125")  # Defiance, Paulding
    assert xw["South Central"].county_fips is None and xw["No Caseworker Assigned"].member_county_fips == ()


def test_state_total_is_its_own_unit(may):
    state = [r for r in may if r.source_unit_id == "oh:state"]
    assert {r.measure for r in state} == {"households", "persons", "persons_adults", "persons_children", "benefits_usd"}
    assert all(r.county_fips is None and r.flags == ("state_total", "issuance_month") for r in state)
    assert not [r for r in may if "state_total" in r.flags and r.source_unit_id != "oh:state"]
    assert [r.source_unit_id for r in may if r.measure == "benefits_usd"] == ["oh:state"]


def test_crosswalk_requires_every_county_once(may):
    names = sorted({r.source_unit_name for r in may} - {"Statewide"})
    with pytest.raises(CrosswalkError, match="no unit"):
        build_oh_crosswalk([n for n in names if n != "South Central"], COUNTIES)
    with pytest.raises(CrosswalkError, match="more than one unit"):
        build_oh_crosswalk(names + ["Defiance"], COUNTIES)


def test_unmangled_words_parse(may_words):
    assert len(_parse_words(copy.deepcopy(may_words))) == 86 * 4 + 5


def test_mangled_column_header_rejected(may_words):
    pages = copy.deepcopy(may_words)
    _find(pages, 6, "Households")["text"] = "Housholds"
    with pytest.raises(ParseError, match="column header"):
        _parse_words(pages)


def test_mangled_snap_title_rejected(may_words):
    pages = copy.deepcopy(may_words)
    _find(pages, 6, "Supplemental")["text"] = "Supplementary"
    with pytest.raises(ParseError, match="SNAP table"):
        _parse_words(pages)


def test_month_must_agree_with_label():
    with pytest.raises(ParseError, match="labeled 2026-04"):
        _parse(MAY, expected_month="2026-04")


def test_footer_month_must_agree_with_title(may_words):
    pages = copy.deepcopy(may_words)
    _find(pages, 5, "May")["text"] = "June"
    with pytest.raises(ParseError, match="footer"):
        _parse_words(pages)


def test_unknown_unit_rejected(may_words):
    pages = copy.deepcopy(may_words)
    _find(pages, 6, "Adams")["text"] = "Adamz"
    with pytest.raises(ParseError, match="not an Ohio county"):
        _parse_words(pages)


def test_blank_cell_is_null_and_flagged(may_words):
    pages = copy.deepcopy(may_words)
    pages[5].remove(_find(pages, 6, "2,850"))  # Adams households
    rows = _parse_words(pages)
    r = _one(rows, "oh:adams", "households")
    assert r.value is None and r.flags == ("suppressed", "issuance_month")
    # The state row cannot be checked against a sum with a hole in it.
    assert _one(rows, "oh:state", "households").flags == ("state_total", "issuance_month")


def test_non_integer_cell_rejected(may_words):
    pages = copy.deepcopy(may_words)
    _find(pages, 6, "2,850")["text"] = "2,85O"
    with pytest.raises(ParseError, match="not a count"):
        _parse_words(pages)


def test_component_mismatch_flagged(may_words):
    pages = copy.deepcopy(may_words)
    _find(pages, 6, "2,017")["text"] = "2,018"  # Adams children
    rows = _parse_words(pages)
    assert "component_mismatch" in _one(rows, "oh:adams", "persons").flags
    assert "component_mismatch" in _one(rows, "oh:state", "persons_children").flags
    assert "component_mismatch" not in _one(rows, "oh:state", "persons").flags


def test_summary_persons_must_match_table(may_words):
    pages = copy.deepcopy(may_words)
    _find(pages, 3, "1,281,674")["text"] = "1,281,675"
    with pytest.raises(ParseError, match="summary page"):
        _parse_words(pages)


def test_summary_page_must_be_there_once(may_words):
    for wrong in (may_words[:2] + may_words[3:], may_words[:3] + may_words[2:]):  # page 3 left out, then printed twice
        with pytest.raises(ParseError, match=f"expected one 'Summary Data' page, found {0 if len(wrong) < len(may_words) else 2}"):
            _parse_words(wrong)


def test_a_figure_missing_from_the_summary_page_rejected(may_words):
    pages = copy.deepcopy(may_words)
    pages[2].remove(_find(pages, 3, "242,158,159"))  # SNAP's total monthly issuance
    with pytest.raises(ParseError, match="page 3: expected two figures per summary column"):
        _parse_words(pages)


def test_every_row_flagged_issuance_month(may):
    # Counts are by month of issuance ("Issuance County"), not benefit month.
    assert may and all("issuance_month" in r.flags for r in may)


def test_october_2025_shutdown_note_flags_every_row():
    rows = _parse(OCT, expected_month="2025-10")
    assert all("issuance_delayed" in r.flags for r in rows)
    # Read by eye, page 3 Summary Data: SNAP 135,324 individuals, $22,831,540 issued.
    assert _one(rows, "oh:state", "persons").value == 135324
    assert _one(rows, "oh:state", "benefits_usd").value == 22831540
    # Page 6, Adams row: Households 137, Active Members 381.
    assert _one(rows, "oh:adams", "persons").value == 381


def test_unrecognised_summary_note_rejected():
    pages = _words(OCT)
    _find(pages, 3, "Shutdown,")["text"] = "Closure,"
    with pytest.raises(ParseError, match="unrecognised note"):
        _parse_words(pages)


def test_january_2025_layout():
    # Summary labels sit a line below their figures, and "No Caseworker / Assigned" wraps.
    rows = _parse(JAN, expected_month="2025-01")
    # Read by eye: page 7, the wrapped No Caseworker Assigned row: 22, 25, 23, 2.
    assert _one(rows, "oh:no_caseworker_assigned", "persons").value == 25
    assert _one(rows, "oh:no_caseworker_assigned", "households").value == 22
    # Page 3, SNAP $270,067,296; page 7, Statewide Active Members 1,387,280.
    assert _one(rows, "oh:state", "benefits_usd").value == 270067296
    assert _one(rows, "oh:state", "persons").value == 1387280
    assert _one(rows, "oh:def_paulding", "persons").source_unit_name == "Def/Paulding"


def test_discover_from_archived_index_and_listing():
    url = discover_listing(INDEX.read_text(encoding="utf-8"))
    assert url == "https://dam.assets.ohio.gov/raw/upload/f_auto/q_auto/v1782401267/jfs.ohio.gov/pams/PAMS_6.18.26_7.csv"
    reports = discover_reports(LISTING.read_text(encoding="utf-8-sig"))
    assert list(reports)[0] == "2025-01" and list(reports)[-1] == "2026-05" and len(reports) == 17
    assert reports["2025-01"] == "https://dam.assets.ohio.gov/image/upload/jfs.ohio.gov/PRC/CaseloadSummaryReportJanuary2025.pdf"
    assert reports["2026-05"] == _meta(MAY)["url"]


def test_listing_with_two_files_for_one_month_rejected():
    # The real list has a "November Correction" row for 2022-11.
    with pytest.raises(RuntimeError, match="2022-11"):
        discover_reports(LISTING.read_text(encoding="utf-8-sig"), first_month="2022-01")


def test_fetch_archives_index_listing_and_reports(tmp_path):
    raw = tmp_path / "data" / "raw"
    listing_url = discover_listing(INDEX.read_text(encoding="utf-8"))
    pdf_bytes = MAY.read_bytes()

    def handler(req):
        url = str(req.url)
        if url == INDEX_URL:
            # jfs.ohio.gov serves the page to browsers only.
            return httpx.Response(404) if req.headers["user-agent"] == USER_AGENT else httpx.Response(200, content=INDEX.read_bytes())
        if url == listing_url:
            return httpx.Response(200, content=LISTING.read_bytes())
        return httpx.Response(200, content=pdf_bytes + url.encode())  # distinct bytes per month

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
    recs = fetch_oh(raw_dir=raw, fetch_date=dt.date(2026, 10, 3), client=client)
    assert [Path(r.path).name for r in recs[:3]] == ["index.html", "PAMS_6.18.26_7.csv", "2025-01_CaseloadSummaryReportJanuary2025.pdf"]
    assert len(recs) == 2 + 17
    assert recs[0].user_agent != USER_AGENT and recs[1].user_agent == USER_AGENT
    assert len(list((raw / "oh" / "2026-10-03").iterdir())) == 19


# --- July 2026: the five-line summary header and the stale Statewide row (2026-10-24) ---------

def test_july_2026_layout_and_stale_statewide_row():
    rows = _parse(JUL26)
    by = {(r.source_unit_id, r.measure): r for r in rows}
    # Read by eye from the PDF: summary page "SNAP 1,254,510 $ 239,513,496 $191";
    # SNAP table "Licking 8,458 16,104 9,987 6,117"; Statewide row "667,154 1,281,674 749,807 531,867",
    # which is May 2026's row exactly.
    assert by[("oh:state", "benefits_usd")].value == 239_513_496
    lic = {m: by[(u, m)].value for (u, m) in by if by[(u, m)].source_unit_name == "Licking"}
    assert lic == {"households": 8458, "persons": 16104, "persons_adults": 9987, "persons_children": 6117}
    for m in ("households", "persons", "persons_adults", "persons_children"):
        r = by[("oh:state", m)]
        assert r.value is None and "source_defect" in r.flags and "state_total" in r.flags and "suppressed" not in r.flags
    assert all("source_defect" not in r.flags for r in rows if r.source_unit_id != "oh:state")
    assert {r.month for r in rows} == {"2026-07"}


def test_stale_row_named_for_july_only(may_words, monkeypatch):
    import snap_panel.parse.oh as oh
    # May's own row equals the stale values, but May is not named: it parses as before, unflagged.
    rows = _parse_words(may_words)
    assert all("source_defect" not in r.flags for r in rows)
    # A named month whose row is not the named values raises: the source may have corrected it.
    monkeypatch.setitem(oh.STALE_STATE_ROWS, "2026-05", (1, 2, 3, 4))
    with pytest.raises(ParseError, match="not the stale row"):
        _parse_words(may_words)


def test_august_2026_stale_footers():
    rows = _parse(AUG26, expected_month="2026-08")
    by = {(r.source_unit_name, r.measure): r.value for r in rows}
    # Read by eye: title "August 2026", every footer "July 2026"; summary "SNAP 1,240,288 $ 237,184,366";
    # "Licking 8,332 15,806 9,833 5,973"; Statewide "643,609 1,240,288 724,086 516,202".
    assert {r.month for r in rows} == {"2026-08"}
    assert (by[("Licking", "households")], by[("Licking", "persons")]) == (8332, 15806)
    assert by[("Statewide", "persons")] == 1_240_288 and by[("Statewide", "benefits_usd")] == 237_184_366
    assert all("source_defect" not in r.flags for r in rows)


def test_stale_footer_named_for_august_2026_only(may_words, monkeypatch):
    import snap_panel.parse.oh as oh
    # A footer naming another month still raises for an issue not named.
    monkeypatch.setitem(oh.STALE_FOOTERS, "May 2026", "April 2026")
    with pytest.raises(ParseError, match="footer"):
        _parse_words(may_words)


def test_september_2026_defiance_and_paulding_are_added_back_into_their_unit():
    rows = _parse(SEP26, expected_month="2026-09")
    # Read by eye, SNAP table: "Defiance 1,840 3,720 2,175 1,545" and "Paulding 725 1,551 886 665",
    # no "Def/Paulding" row; "Licking" is an ordinary county row beside them.
    unit = {r.measure: r for r in rows if r.source_unit_id == "oh:def_paulding"}
    assert {m: r.value for m, r in unit.items()} == {"households": 2565, "persons": 5271, "persons_adults": 3061, "persons_children": 2210}
    assert all(r.county_fips is None and r.source_unit_name == "Def/Paulding" and "derived" in r.flags for r in unit.values())
    assert not [r for r in rows if r.source_unit_id in ("oh:defiance", "oh:paulding")]
    # The same 87 units as every earlier month, and no other row is derived.
    assert len({r.source_unit_id for r in rows}) == 87
    assert {r.source_unit_id for r in rows if "derived" in r.flags} == {"oh:def_paulding"}
    # The counties and units still add to the Statewide row the report prints.
    state = _one(rows, "oh:state", "persons")
    assert state.value == sum(r.value for r in rows if r.measure == "persons" and r.source_unit_id != "oh:state")
    assert "component_mismatch" not in state.flags


def test_a_county_row_printed_twice_is_refused(may_words):
    pages = copy.deepcopy(may_words)
    _find(pages, 6, "Allen")["text"] = "Adams"  # the row under Adams
    with pytest.raises(ParseError, match=r"2026-05: unit listed twice: \['Adams'\]"):
        _parse_words(pages)


def test_a_split_before_its_named_month_is_refused(monkeypatch):
    import snap_panel.parse.oh as oh

    monkeypatch.setattr(oh, "SPLIT_FROM", {"Def/Paulding": "2026-10"})
    with pytest.raises(ParseError, match="printed as rows of their own before 2026-10"):
        _parse(SEP26, expected_month="2026-09")


def test_a_combined_unit_printed_beside_its_members_is_refused():
    pages = _words(SEP26)
    # Rename the Statewide-adjacent county row "Licking" to the combined unit's name, so the
    # table holds Def/Paulding, Defiance and Paulding at once.
    hits = [(i, w) for i, page in enumerate(pages) for w in page if w["text"] == "Licking"]
    snap = hits[-1][1]  # the SNAP table's row; the OWF table's comes first
    snap["text"] = "Def/Paulding"
    with pytest.raises(ParseError, match="printed beside its member counties"):
        _parse_words(pages, expected_month="2026-09")


# --- February 2026: Ottawa's figures added into No Caseworker Assigned (2026-12-22) --------------

def test_february_2026_no_caseworker_row_holding_ottawas_figures_is_null():
    rows = _parse(FEB26, expected_month="2026-02")
    # Read by eye, page 7: "Ottawa 1,579 2,850 1,819 1,031", "No Caseworker Assigned 1,592 2,864 1,832 1,032",
    # "Statewide 667,738 1,280,650 754,012 526,638"; page 3: "SNAP 1,280,650 $ 242,062,624 $189".
    ottawa = {"households": 1579, "persons": 2850, "persons_adults": 1819, "persons_children": 1031}
    statewide = {"households": 667738, "persons": 1280650, "persons_adults": 754012, "persons_children": 526638}
    own = {"households": 13, "persons": 14, "persons_adults": 13, "persons_children": 1}  # the printed row less Ottawa's
    for m in ottawa:
        r = _one(rows, "oh:no_caseworker_assigned", m)
        assert r.value is None and "source_defect" in r.flags and "suppressed" not in r.flags
        assert _one(rows, "oh:ottawa", m).value == ottawa[m]
        state = _one(rows, "oh:state", m)
        assert state.value == statewide[m] and "component_mismatch" not in state.flags
        # Statewide is the counties and units plus what is left of the row: Ottawa is counted in it once.
        assert statewide[m] == own[m] + sum(r.value for r in rows if r.measure == m and r.value is not None and r.source_unit_id != "oh:state")
    assert {r.source_unit_id for r in rows if "source_defect" in r.flags} == {"oh:no_caseworker_assigned"}


def test_a_doubled_row_the_state_corrects_stops_the_parse(monkeypatch):
    import snap_panel.parse.oh as oh

    monkeypatch.setitem(oh.DOUBLED_ROWS, ("2026-02", "No Caseworker Assigned"), (13, 14, 13, 1))
    with pytest.raises(ParseError, match="DOUBLED_ROWS"):
        _parse(FEB26, expected_month="2026-02")
