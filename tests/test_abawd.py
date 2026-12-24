"""ABAWD waiver expansion: synthetic facts for the logic, the real facts file
for coverage. Expected values in the real-data tests were read by eye from the
archived FNA status PDFs and letters, not from the parser's output."""

import datetime as dt
import textwrap
from pathlib import Path

import polars as pl
import pytest

from snap_panel.crosswalk.counties import County, load_counties
from snap_panel.parse.abawd import FACTS_PATH, FactsError, build_waivers, expand, load_facts, counties_by_state, missing_sources
from snap_panel.paths import REPO_ROOT

# Two tiny states: Ohio with three counties, Nevada with two. Real FIPS so the
# postal lookups work; the county names are invented.
COUNTIES = [
    County("39", "39001", "Alpha County", "H1"),
    County("39", "39003", "Beta County", "H1"),
    County("39", "39005", "Gamma County", "H1"),
    County("32", "32001", "Delta County", "H1"),
    County("32", "32003", "Epsilon County", "H1"),
]

ALL_STATES = "AL AK AZ AR CA CO CT DE DC FL GA GU HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VI VA WA WV WI WY".split()


def facts_text(*, statewide="[NV]", partial="[OH]", waivers="", overrides="", window="{start: 2025-11-02, end: 2026-02-26}"):
    listed = set(statewide.strip("[]").replace(",", " ").split()) | set(partial.strip("[]").replace(",", " ").split())
    rest = ", ".join(sorted(set(ALL_STATES) - listed))
    lines = [
        "raw_dir: raw",
        "quarters:",
        '  - {fiscal_year: 2026, quarter: 1, quarter_start: "2025-10", as_of: 2025-10-01, status_pdf: q1.pdf}',
        '  - {fiscal_year: 2026, quarter: 2, quarter_start: "2026-01", as_of: 2026-01-01, status_pdf: q2.pdf}',
        "status_pdf:",
        f"  2026Q1: {{statewide: {statewide}, partial: {partial}, none: [{rest}]}}",
        f"  2026Q2: {{statewide: {statewide}, partial: {partial}, none: [{rest}]}}",
        f"notice_gap: {window}",
        "waivers:",
        textwrap.indent(textwrap.dedent(waivers).strip("\n"), "  "),
        "overrides:",
        textwrap.indent(textwrap.dedent(overrides).strip("\n"), "  "),
    ]
    return "\n".join(lines) + "\n"


BASIC_WAIVERS = """
- id: nv-sw
  state: NV
  kind: statewide
  start: 2025-02-01
  end: 2026-01-31
  source_file: nv.pdf
  old_criterion: true
- id: oh-p
  state: OH
  kind: partial
  start: 2025-07-01
  end: 2026-06-30
  source_file: oh.pdf
  all_except: [Gamma County]
  count: 2
  subcounty: {"Gamma County": [Gamma city]}
  unmapped_areas: [Some Reservation]
  not_covered_confidence: medium
"""


def _build(tmp_path: Path, text: str) -> pl.DataFrame:
    p = tmp_path / "facts.yaml"
    p.write_text(text)
    return build_waivers(p, counties=COUNTIES, check_sources=False)


def _one(df: pl.DataFrame, state: str, county, q: str) -> dict:
    f = (pl.col("state_fips") == state) & (pl.col("quarter_start") == q)
    f &= pl.col("county_fips").is_null() if county is None else (pl.col("county_fips") == county)
    rows = df.filter(f).to_dicts()
    assert len(rows) == 1, rows
    return rows[0]


def test_expansion_statewide_partial_and_window(tmp_path):
    df = _build(tmp_path, facts_text(waivers=BASIC_WAIVERS))
    # one row per county and one state row, per quarter, for the two states given
    assert df.height == (len(COUNTIES) + 2) * 2
    assert set(df["waiver_status"]) <= {"statewide", "partial_covered", "partial_not_covered", "none", "unknown"}

    nv = _one(df, "32", "32001", "2025-10")
    assert nv["waiver_status"] == "statewide" and nv["waiver_start"] == dt.date(2025, 2, 1) and nv["waiver_end"] == dt.date(2026, 1, 31)
    assert nv["source_file"] == "raw/nv.pdf" and nv["confidence"] == "high" and nv["note"] == ""
    # Jan 1, 2026 is inside the notice gap and the waiver is old-criterion
    nv2 = _one(df, "32", "32001", "2026-01")
    assert nv2["waiver_status"] == "statewide" and nv2["confidence"] == "medium" and "2025-11-02" in nv2["note"]

    a = _one(df, "39", "39001", "2025-10")
    assert a["waiver_status"] == "partial_covered" and a["confidence"] == "high"
    assert a["waiver_start"] == dt.date(2025, 7, 1) and a["waiver_end"] == dt.date(2026, 6, 30)
    g = _one(df, "39", "39005", "2025-10")
    assert g["waiver_status"] == "partial_not_covered" and g["waiver_start"] is None
    assert g["confidence"] == "medium"  # not_covered_confidence from the letter
    assert "Gamma city" in g["note"] and "not mapped" in g["note"]
    s = _one(df, "39", None, "2025-10")
    assert s["waiver_status"] == "partial_covered" and "2 of 3" in s["note"]
    # the areas no county row can carry are named on the state's row
    assert "oh-p not mapped to counties: Some Reservation" in s["note"]
    # the oh waiver is not old-criterion, so the window does not touch it
    assert _one(df, "39", "39001", "2026-01")["confidence"] == "high"


def test_none_and_unknown_states(tmp_path):
    counties = COUNTIES + [County("72", "72001", "Adjuntas Municipio", "H1")]
    p = tmp_path / "facts.yaml"
    expired = BASIC_WAIVERS.replace("end: 2026-01-31", "end: 2025-09-30")  # NV statewide ends before the window
    p.write_text(facts_text(waivers=expired, statewide="[]", partial="[OH]"))
    df = build_waivers(p, counties=counties, check_sources=False)
    pr = _one(df, "72", "72001", "2025-10")
    assert pr["waiver_status"] == "unknown" and "block grant" in pr["note"]
    # NV is now listed as none in the status PDF while a statewide letter is in effect -> refuse
    with pytest.raises(FactsError, match="says none"):
        _build(tmp_path, facts_text(waivers=BASIC_WAIVERS, statewide="[]", partial="[OH]"))


def test_none_state_rows(tmp_path):
    waivers = BASIC_WAIVERS.replace("end: 2026-01-31", "end: 2025-09-30")
    df = _build(tmp_path, facts_text(waivers=waivers, statewide="[]", partial="[OH]"))
    nv = _one(df, "32", "32003", "2025-10")
    assert nv["waiver_status"] == "none" and nv["source_file"] == "raw/q1.pdf" and nv["confidence"] == "high"


def test_unresolved_override_marks_every_county_not_covered_low(tmp_path):
    waivers = BASIC_WAIVERS.replace("start: 2025-07-01", "start: 2026-01-01")  # OH letter starts after Q1
    overrides = """
    - {state: OH, fiscal_year: 2026, quarter: 1, status: partial, resolution: unresolved, confidence: low, note: "PDF says partial, no letter"}
    """
    df = _build(tmp_path, facts_text(waivers=waivers, overrides=overrides))
    for c in ("39001", "39003", "39005"):
        r = _one(df, "39", c, "2025-10")
        assert r["waiver_status"] == "partial_not_covered" and r["confidence"] == "low" and r["note"] == "PDF says partial, no letter"
    assert _one(df, "39", None, "2025-10")["waiver_status"] == "unknown"
    assert _one(df, "39", "39001", "2026-01")["waiver_status"] == "partial_covered"


def test_refuses_without_override(tmp_path):
    waivers = BASIC_WAIVERS.replace("start: 2025-07-01", "start: 2026-01-01")
    with pytest.raises(FactsError, match="no partial letter"):
        _build(tmp_path, facts_text(waivers=waivers))


def test_refuses_bad_county_name_and_count(tmp_path):
    bad = BASIC_WAIVERS.replace("all_except: [Gamma County]", "all_except: [Gammma County]")
    with pytest.raises(FactsError, match="not a county"):
        _build(tmp_path, facts_text(waivers=bad))
    bad = BASIC_WAIVERS.replace("count: 2", "count: 3")
    with pytest.raises(FactsError, match="count 3 but 2"):
        _build(tmp_path, facts_text(waivers=bad))


def test_refuses_a_town_count_for_a_county_that_is_not_whole(tmp_path):
    bad = BASIC_WAIVERS.replace("  count: 2\n", '  count: 2\n  whole_by_towns: {"Gamma County": 3}\n')
    assert bad != BASIC_WAIVERS
    with pytest.raises(FactsError, match="whole_by_towns names"):
        _build(tmp_path, facts_text(waivers=bad))


def test_refuses_an_earlier_approval_that_is_not_earlier(tmp_path):
    for extra in ("  signed: 2025-06-01\n  first_approved: 2025-06-01\n", "  first_approved: 2025-05-01\n"):
        bad = BASIC_WAIVERS.replace("  count: 2\n", "  count: 2\n" + extra)
        assert bad != BASIC_WAIVERS
        with pytest.raises(FactsError, match="first_approved must be earlier than signed"):
            _build(tmp_path, facts_text(waivers=bad))


def test_refuses_status_lists_that_do_not_partition(tmp_path):
    text = facts_text(waivers=BASIC_WAIVERS).replace("statewide: [NV], partial: [OH]", "statewide: [NV, OH], partial: [OH]")
    with pytest.raises(FactsError, match="partition"):
        _build(tmp_path, text)


def test_refuses_a_status_list_left_out(tmp_path):
    text = facts_text(waivers=BASIC_WAIVERS, statewide="[NV]", partial="[OH]")
    bad = text.replace("none: [", "None: [", 1)  # a list misnamed in one quarter
    with pytest.raises(FactsError, match="status_pdf 2026Q1: need statewide, partial and none lists"):
        _build(tmp_path, bad)


def test_refuses_two_waivers_of_one_id(tmp_path):
    bad = BASIC_WAIVERS.replace("- id: oh-p", "- id: nv-sw")
    with pytest.raises(FactsError, match="waiver nv-sw: duplicate id"):
        _build(tmp_path, facts_text(waivers=bad))


EVENTS = """
events:
  - {date: 2025-10-03, what: memo, source_file: memo.pdf}
  - {date: 2025-10-31, what: order, source: "court record, not in data/raw"}
  - {date: 2026-02-26, what: update, source_file: update.pdf, raw_dir: raw2}
"""


def test_a_missing_file_an_event_cites_is_named_under_the_events_raw_dir(tmp_path):
    p = tmp_path / "facts.yaml"
    p.write_text(facts_text(waivers=BASIC_WAIVERS) + EVENTS)
    facts = load_facts(p, counties_by_state(COUNTIES))
    for name in ("raw/q1.pdf", "raw/q2.pdf", "raw/nv.pdf", "raw/oh.pdf", "raw/memo.pdf"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes(b"%PDF")
    assert missing_sources(facts, root=tmp_path) == ["raw2/update.pdf"]
    (tmp_path / "raw" / "update.pdf").write_bytes(b"%PDF")  # in the file-level raw_dir, not the event's
    assert missing_sources(facts, root=tmp_path) == ["raw2/update.pdf"]
    (tmp_path / "raw2").mkdir()
    (tmp_path / "raw2" / "update.pdf").write_bytes(b"%PDF")
    assert missing_sources(facts, root=tmp_path) == []


def test_an_event_gives_a_source_file_or_a_source(tmp_path):
    p = tmp_path / "facts.yaml"
    for event in ("{date: 2026-02-26, what: update}", "{date: 2026-02-26, what: update, source_file: u.pdf, source: court}"):
        p.write_text(facts_text(waivers=BASIC_WAIVERS) + f"events:\n  - {event}\n")
        with pytest.raises(FactsError, match="event 2026-02-26"):
            load_facts(p, counties_by_state(COUNTIES))


# ---- the real facts file -----------------------------------------------------

REAL = Path(__file__).parents[1] / "data" / "raw" / "census_county_codes"


@pytest.fixture(scope="module")
def real():
    if not REAL.exists():
        pytest.skip("archived Census county codes not present")
    # whether every cited file is archived is its own test, below
    return build_waivers(FACTS_PATH, check_sources=False)


def test_every_file_the_real_facts_cite_is_archived():
    if not REAL.exists() or not (REPO_ROOT / "data" / "raw" / "fns_abawd_waivers").exists():
        pytest.skip("the archive is not present")
    assert missing_sources(load_facts(FACTS_PATH, counties_by_state(load_counties()))) == []


def test_real_facts_load_and_cover_window(real):
    quarters = sorted(real["quarter_start"].unique())
    assert quarters == ["2024-10", "2025-01", "2025-04", "2025-07", "2025-10", "2026-01", "2026-04", "2026-07", "2026-10"]
    states = real.filter(pl.col("county_fips").is_null())
    assert states.group_by("quarter_start").len()["len"].to_list() == [57] * 9  # 50 + DC + 6 territories in the Census file
    # every (state, quarter) appears; no county row is missing its state row
    assert real.group_by(["state_fips", "quarter_start"]).len().height == 57 * 9
    for fips in ("36", "39", "45", "06", "17", "32"):  # NY, OH, SC, CA, IL, NV
        assert not real.filter((pl.col("state_fips") == fips) & (pl.col("waiver_status") == "unknown")).height, fips


def test_real_known_facts(real):
    def status(state, county, q):
        f = (pl.col("state_fips") == state) & (pl.col("quarter_start") == q)
        f &= pl.col("county_fips").is_null() if county is None else (pl.col("county_fips") == county)
        r = real.filter(f).to_dicts()
        assert len(r) == 1
        return r[0]

    # Ohio and South Carolina never had a waiver in the window (every status PDF)
    for q in ("2024-10", "2025-07", "2026-04"):
        assert status("39", "39049", q)["waiver_status"] == "none"
        assert status("45", "45079", q)["waiver_status"] == "none"
    # California: statewide through Jan 31, 2026 (letter of 2025-05-21), then seven counties
    ca = status("06", "06037", "2026-01")
    assert ca["waiver_status"] == "statewide" and ca["waiver_end"] == dt.date(2026, 1, 31)
    assert status("06", "06025", "2026-04")["waiver_status"] == "partial_covered"  # Imperial
    assert status("06", "06037", "2026-04")["waiver_status"] == "partial_not_covered"  # Los Angeles
    # Illinois: statewide Jan 1, 2026 (letter of 2025-03-14, to 2026-01-31); none by April 2026
    assert status("17", "17031", "2026-01")["waiver_status"] == "statewide"
    assert status("17", "17031", "2026-04")["waiver_status"] == "none"
    # Nevada: statewide Jan 2026; from Feb 1, 2026 only Mineral County plus reservations
    assert status("32", "32003", "2026-01")["waiver_status"] == "statewide"
    assert status("32", "32021", "2026-04")["waiver_status"] == "partial_covered"  # Mineral
    assert status("32", "32003", "2026-04")["waiver_status"] == "partial_not_covered"  # Clark
    # New York: statewide Oct 2024 (letter of 2023-09-20); 61 counties from Mar 1, 2025, Saratoga excluded
    assert status("36", "36061", "2024-10")["waiver_status"] == "statewide"
    assert status("36", "36001", "2025-04")["waiver_status"] == "partial_covered"
    assert status("36", "36091", "2025-04")["waiver_status"] == "partial_not_covered"
    ny = status("36", "36005", "2026-04")  # Bronx: community districts denied 2026-02-09
    assert ny["waiver_status"] == "partial_not_covered"
    # Arizona FY26 Q1: status PDF says partial, no letter -> every county not covered, low
    az = real.filter((pl.col("state_fips") == "04") & (pl.col("quarter_start") == "2025-10") & pl.col("county_fips").is_not_null())
    assert set(az["waiver_status"]) == {"partial_not_covered"} and set(az["confidence"]) == {"low"}
    # Arizona FY25 Q1: the letter's reservations, Navajo Nation among them, are named on the
    # state's row; the county rows give only their number.
    az25 = status("04", None, "2024-10")
    assert "az-fy2025 not mapped to counties: Cocopah Reservation, " in az25["note"]
    assert "Navajo Nation Reservation and Off-Reservation Trust Land" in az25["note"]
    assert "Navajo" not in status("04", "04001", "2024-10")["note"]
    # Delaware FY25 Q1: letters win over the status PDF (Kent, Sussex covered; New Castle not)
    assert status("10", "10001", "2024-10")["waiver_status"] == "partial_covered"
    assert status("10", "10003", "2024-10")["waiver_status"] == "partial_not_covered"


def test_notice_gap_marks_a_not_covered_county_that_names_a_waived_place(tmp_path):
    waivers = BASIC_WAIVERS.replace("all_except: [Gamma County]\n  count: 2", "all_except: [Beta County, Gamma County]\n  count: 1")
    waivers = waivers.replace("not_covered_confidence: medium", "not_covered_confidence: high\n  old_criterion: true")
    df = _build(tmp_path, facts_text(waivers=waivers))
    # 2026-01-01 is in the notice gap: Gamma names a city the old-criterion waiver covers, Beta names none
    g = _one(df, "39", "39005", "2026-01")
    assert g["waiver_status"] == "partial_not_covered" and g["confidence"] == "medium" and "2025-11-02" in g["note"]
    b = _one(df, "39", "39003", "2026-01")
    assert b["confidence"] == "high" and "2025-11-02" not in b["note"]
    # 2025-10-01 is before the gap
    g1 = _one(df, "39", "39005", "2025-10")
    assert g1["confidence"] == "high" and "2025-11-02" not in g1["note"]


def test_a_row_read_before_its_letter_was_signed_is_medium(tmp_path):
    # Both letters dated 2025-10-15: after the 2025-10-01 reading, before the 2026-01-01 one.
    waivers = BASIC_WAIVERS.replace("source_file: nv.pdf", "source_file: nv.pdf\n  signed: 2025-10-15").replace("source_file: oh.pdf", "source_file: oh.pdf\n  signed: 2025-10-15")
    waivers = waivers.replace("not_covered_confidence: medium", "not_covered_confidence: high")
    df = _build(tmp_path, facts_text(waivers=waivers))
    for county in ("39001", None, "32001"):  # a covered county, the state's row, a statewide county
        r = _one(df, "39" if county != "32001" else "32", county, "2025-10")
        assert r["confidence"] == "medium" and "dated 2025-10-15" in r["note"], r
    # the county the letter does not cover does not rest on it
    g = _one(df, "39", "39005", "2025-10")
    assert g["confidence"] == "high" and "2025-10-15" not in g["note"]
    a2 = _one(df, "39", "39001", "2026-01")
    assert a2["confidence"] == "high" and "2025-10-15" not in a2["note"]


def _real_row(real, state, county, q):
    f = (pl.col("state_fips") == state) & (pl.col("quarter_start") == q)
    f &= pl.col("county_fips").is_null() if county is None else (pl.col("county_fips") == county)
    r = real.filter(f).to_dicts()
    assert len(r) == 1
    return r[0]


def _covered(real, state, q):
    return set(real.filter((pl.col("state_fips") == state) & (pl.col("quarter_start") == q) & (pl.col("waiver_status") == "partial_covered") & pl.col("county_fips").is_not_null())["county_fips"])


def test_real_connecticut_counties_whose_every_town_is_waived(real):
    # Connecticut's FY2024 letter (Table 1, 137 towns, 2023-12-01 to 2024-11-30) names every town of
    # Fairfield, Hartford, New Haven, New London and Windham; 21 of Litchfield's 26, Somers alone in
    # Tolland, nothing in Middlesex. The table keeps Connecticut's eight 2020 counties.
    assert _covered(real, "09", "2024-10") == {"09001", "09003", "09009", "09011", "09015"}
    for fips, towns in (("09001", 23), ("09003", 29), ("09009", 27), ("09011", 21), ("09015", 15)):
        r = _real_row(real, "09", fips, "2024-10")
        assert r["confidence"] == "high" and r["waiver_end"] == dt.date(2024, 11, 30) and f"county's {towns} towns" in r["note"], fips
    # every town is mapped, so the three counties not wholly waived are not covered at confidence high
    for fips in ("09005", "09007", "09013"):
        r = _real_row(real, "09", fips, "2024-10")
        assert r["waiver_status"] == "partial_not_covered" and r["confidence"] == "high", fips
    assert "Somers town" in _real_row(real, "09", "09013", "2024-10")["note"]


def test_real_massachusetts_counties_whose_every_town_is_waived(real):
    # Massachusetts's FY2024 letter (2024-07-01 to 2025-06-30) names Dukes, Nantucket, Berkshire, Hampden
    # and Hampshire; its 44-town area (Table 9) holds all of Bristol and all of Barnstable but Falmouth,
    # which Table 3 waives on its own. Plymouth has 17 of its 27 towns in the letter; Worcester 27 of 60.
    seven = {"25007", "25019", "25003", "25013", "25015", "25001", "25005"}
    for q in ("2024-10", "2025-01", "2025-04"):
        assert _covered(real, "25", q) == seven, q
        for fips, towns in (("25001", 15), ("25005", 20)):
            r = _real_row(real, "25", fips, q)
            assert r["confidence"] == "high" and f"county's {towns} towns" in r["note"], (fips, q)
        # the two NECTAs are not mapped to towns, so a county not wholly waived stays low
        r = _real_row(real, "25", "25023", q)
        assert r["waiver_status"] == "partial_not_covered" and r["confidence"] == "low", q
    assert _real_row(real, "25", "25001", "2025-07")["confidence"] == "low"


def test_real_notice_gap_reaches_counties_that_name_a_waived_place(real):
    # FY26 Q2: Rhode Island's, Washington's and Michigan's FY2025 waivers (old criterion, in force by the
    # court's order) name places inside Kent, Providence and Washington (RI), King (WA), Kent and
    # Oakland (MI). Rhode Island's Bristol and Newport and Michigan's Livingston name none.
    for state, fips in (("44", "44003"), ("44", "44007"), ("44", "44009"), ("53", "53033"), ("26", "26081"), ("26", "26125")):
        r = _real_row(real, state, fips, "2026-01")
        assert r["waiver_status"] == "partial_not_covered" and r["confidence"] == "medium" and "Rhode Island court" in r["note"], fips
    for state, fips in (("44", "44001"), ("44", "44005"), ("26", "26093")):
        assert "Rhode Island court" not in _real_row(real, state, fips, "2026-01")["note"], fips
    assert _real_row(real, "44", "44001", "2026-01")["confidence"] == "high"


@pytest.fixture(scope="module")
def real_facts():
    if not REAL.exists():
        pytest.skip("archived Census county codes not present")
    return load_facts(FACTS_PATH, counties_by_state(load_counties()))


def test_real_slips_in_a_letters_prose_leave_confidence_high(real_facts):
    facts = real_facts
    by_id = {w.id: w for w in facts.waivers}
    # California FY2027: the prose says three counties, Table 1 lists seven and FNA approves the request.
    ca = by_id["ca-fy2027"]
    assert sorted(ca.counties) == ["Colusa County", "Imperial County", "Kings County", "Merced County", "Monterey County", "Plumas County", "Tulare County"]
    for wid, slip in (("ca-fy2027", "three counties"), ("ca-fy2026", "three counties"), ("az-fy2026", "three counties"), ("ky-fy2026", "one county"), ("mi-fy2026", "Table 5"), ("wi-fy2026", "four of the ten")):
        assert by_id[wid].confidence == "high", wid
        assert slip in by_id[wid].note, wid


def test_real_letters_dated_after_their_waiver_starts(real, real_facts):
    facts = real_facts
    # read from each letter's first page
    late = {w.id: w.signed for w in facts.waivers if w.signed is not None and w.signed > w.start}
    assert late == {
        "az-fy2026": dt.date(2026, 3, 12), "ca-fy2026": dt.date(2026, 2, 10), "il-fy2025-b": dt.date(2025, 3, 14),
        "ky-fy2024": dt.date(2023, 12, 21), "ky-fy2026": dt.date(2026, 2, 9), "mi-fy2026": dt.date(2025, 11, 20),
        "nv-fy2025": dt.date(2025, 3, 14), "nv-fy2026": dt.date(2026, 2, 10), "nj-fy2026": dt.date(2026, 2, 10),
        "ri-fy2025": dt.date(2025, 3, 12), "wi-fy2026": dt.date(2025, 11, 20), "or-fy2026": dt.date(2026, 3, 30),
    }
    for wid, signed in late.items():
        assert str(signed) in {w.id: w.note for w in facts.waivers}[wid], wid
    # the letters that print no date
    assert {w.id for w in facts.waivers if w.signed is None} == {"ca-fy2025-c", "dc-fy2025-c", "gu-fy2024", "nv-fy2024"}
    # Kentucky FY26 Q2 (2026-01-01) and Wisconsin FY26 Q1 (2025-10-01) are read before their letters
    for fips in (None, "21063", "21135", "21153", "21159", "21237"):  # state row, Elliott, Lewis, Magoffin, Martin, Wolfe
        r = _real_row(real, "21", fips, "2026-01")
        assert r["waiver_status"] == "partial_covered" and r["confidence"] == "medium" and "2026-02-09" in r["note"], fips
    assert _real_row(real, "21", "21063", "2026-04")["confidence"] == "high"
    assert _real_row(real, "21", "21067", "2026-01")["confidence"] == "high"  # Fayette, not covered
    wi = _real_row(real, "55", None, "2025-10")
    assert wi["confidence"] == "medium" and "2025-11-20" in wi["note"]
    assert _real_row(real, "55", None, "2026-01")["confidence"] == "high"


def test_real_an_earlier_approval_of_the_same_areas_governs(real, real_facts):
    # Oregon's FY2026 letter is dated 2026-03-30 for a waiver from 2026-01-01; the letter of 2025-11-20
    # approved the same five reservation areas for 2025-12-01 to 2026-11-30, so the FY26 Q2 state row
    # rests on an approval that existed that day.
    w = {w.id: w for w in real_facts.waivers}["or-fy2026"]
    assert (w.signed, w.first_approved) == (dt.date(2026, 3, 30), dt.date(2025, 11, 20))
    r = _real_row(real, "41", None, "2026-01")
    assert r["waiver_status"] == "partial_covered" and r["confidence"] == "high" and "did not yet exist" not in r["note"]
    # DC on 2025-01-01: the reissue prints no date, and the 2024-04-26 approval governed that day
    dc = _real_row(real, "11", "11001", "2025-01")
    assert dc["waiver_status"] == "statewide" and dc["confidence"] == "high" and "2024-04-26" in dc["note"]


TWO_OHIO_WAIVERS = """
- id: nv-sw
  state: NV
  kind: statewide
  start: 2025-02-01
  end: 2026-01-31
  source_file: nv.pdf
- id: oh-early
  state: OH
  kind: partial
  start: 2025-07-01
  end: 2026-06-30
  signed: 2025-06-01
  source_file: oh1.pdf
  counties: [Alpha County]
  count: 1
- id: oh-late
  state: OH
  kind: partial
  start: 2025-12-01
  end: 2026-11-30
  signed: 2026-02-10
  source_file: oh2.pdf
  counties: [Alpha County, Beta County]
  count: 2
"""


def test_a_row_is_lowered_only_when_no_approval_it_rests_on_existed(tmp_path):
    df = _build(tmp_path, facts_text(waivers=TWO_OHIO_WAIVERS))
    # 2026-01-01: Alpha rests on oh-early (signed 2025-06-01) and oh-late (signed 2026-02-10)
    a = _one(df, "39", "39001", "2026-01")
    assert a["confidence"] == "high" and "did not yet exist" not in a["note"]
    s = _one(df, "39", None, "2026-01")
    assert s["confidence"] == "high" and "did not yet exist" not in s["note"]
    # Beta rests on oh-late alone
    b = _one(df, "39", "39003", "2026-01")
    assert b["waiver_status"] == "partial_covered" and b["confidence"] == "medium" and "dated 2026-02-10" in b["note"]


def test_a_letter_signed_on_the_quarters_first_day_is_not_late(tmp_path):
    waivers = BASIC_WAIVERS.replace("source_file: oh.pdf", "source_file: oh.pdf\n  signed: 2025-10-01").replace("not_covered_confidence: medium", "not_covered_confidence: high")
    df = _build(tmp_path, facts_text(waivers=waivers))
    for county in ("39001", None):
        r = _one(df, "39", county, "2025-10")
        assert r["confidence"] == "high" and "did not yet exist" not in r["note"], county


def test_notice_gap_marks_only_places_an_old_criterion_waiver_names(tmp_path):
    # In the gap (2026-01-01): oh-old is old-criterion and names a place in Alpha only; oh-new is not and
    # names a place in Gamma. Gamma stays unmarked.
    waivers = """
- id: nv-sw
  state: NV
  kind: statewide
  start: 2025-02-01
  end: 2026-01-31
  source_file: nv.pdf
- id: oh-old
  state: OH
  kind: partial
  start: 2025-07-01
  end: 2026-06-30
  source_file: oh1.pdf
  counties: [Beta County]
  count: 1
  subcounty: {"Alpha County": [Alpha city]}
  old_criterion: true
- id: oh-new
  state: OH
  kind: partial
  start: 2025-07-01
  end: 2026-06-30
  source_file: oh2.pdf
  counties: []
  count: 0
  subcounty: {"Gamma County": [Gamma city]}
"""
    df = _build(tmp_path, facts_text(waivers=waivers))
    a = _one(df, "39", "39001", "2026-01")
    assert a["confidence"] == "medium" and "2025-11-02" in a["note"]
    g = _one(df, "39", "39005", "2026-01")
    assert g["waiver_status"] == "partial_not_covered" and g["confidence"] == "high" and "Gamma city" in g["note"] and "2025-11-02" not in g["note"]
