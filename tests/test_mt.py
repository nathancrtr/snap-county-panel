import json
from pathlib import Path

import pytest

from snap_panel.commands.mt import session_records
from snap_panel.fetch.archive import FetchRecord
from snap_panel.fetch.mt import START_URL, step_of, step_url
from snap_panel.parse import mt
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.mt import ALL_MEMBERS, FOOTNOTES, STATE_TOTALS, STATE_UNIT_ID, TYPES, Session, View, assemble, county_fips, replay

FIX = Path(__file__).parent / "fixtures"
BOOTSTRAP = FIX / "mt" / "233701_001_bootstrapSession.txt"
BEAVERHEAD = FIX / "mt" / "233701_002_categorical-filter_Recipients_Beaverhead.json"
BIG_HORN = FIX / "mt" / "233701_003_categorical-filter_Recipients_Big-Horn.json"
COUNTIES = FIX / "census" / "national_county2020_mt.txt"


def _meta(path: Path) -> dict:
    sidecar = path.with_suffix(".sidecar.json") if path.suffix == ".json" else path.with_suffix(".json")
    return json.loads(sidecar.read_text())


def _replay(*paths: Path, data: dict[Path, bytes] | None = None):
    data = data or {}
    return replay([(data.get(p, p.read_bytes()), p.name, _meta(p)["raw_sha256"]) for p in paths])


def _mutate(path: Path, edit) -> bytes:
    doc = json.loads(path.read_bytes())
    edit(doc["vqlCmdResponse"]["layoutStatus"]["applicationPresModel"]["dataDictionary"]["dataSegments"])
    return json.dumps(doc).encode()


def test_fixture_hashes_match_their_sidecars():
    import hashlib

    for p in (BOOTSTRAP, BEAVERHEAD, BIG_HORN):
        assert hashlib.sha256(p.read_bytes()).hexdigest() == _meta(p)["raw_sha256"]


def test_bootstrap_holds_state_totals_recipients():
    (view,) = _replay(BOOTSTRAP)
    assert (view.type, view.unit, view.footnote) == ("Recipients", STATE_TOTALS, "")
    # Read by hand from the second frame: in AL300_Recips, tuple 14's month is datetime 96,
    # "2025-07-01 00:00:00" (alias -102, cstring 101 "Jul 2025"), and its AdjustedTotals is
    # integer 330, 78677, printed as cstring 449 "78,677". FNA has 78,677 persons for July 2025.
    assert view.series["2025-07"] == 78677
    assert list(view.series)[0] == "2017-07" and list(view.series)[-1] == "2026-09" and len(view.series) == 111


def test_counties_read_through_the_dictionary_the_session_accumulates():
    views = _replay(BOOTSTRAP, BEAVERHEAD, BIG_HORN)
    by_unit = {v.unit: v for v in views}
    assert set(by_unit) == {STATE_TOTALS, "Beaverhead", "Big Horn"}
    # Beaverhead (step 2): its Title's County is cstring 717 "Beaverhead"; tuple 14 is datetime 96
    # with AdjustedTotals integer 608 = segment 1 integer 78, 501, printed "501" (cstring 729).
    assert by_unit["Beaverhead"].series["2025-07"] == 501
    # Big Horn (step 3) sends only segment 2: County is cstring 874 = segment 2 cstring 76
    # "Big Horn"; tuple 14 is datetime 96 (segment 0, from step 2) with integer 766 = segment 2
    # integer 90, 2932, printed "2,932" (cstring 889). docs/sources/mt.md has 2,932 for July 2025.
    assert by_unit["Big Horn"].series["2025-07"] == 2932
    assert by_unit["Big Horn"].footnote == FOOTNOTES["Recipients"]
    assert by_unit["Big Horn"].raw_sha256 == _meta(BIG_HORN)["raw_sha256"]


def test_a_response_read_without_the_ones_before_it_is_refused():
    with pytest.raises(ParseError, match=r"dictionary segments \[2\] are not 0..n"):
        _replay(BIG_HORN)


def test_moved_column_is_refused():
    data = BEAVERHEAD.read_bytes().replace(b"AGG(AdjustedTotals)", b"AGG(AdjustedTotal)")
    with pytest.raises(ParseError, match=r"worksheet AL300_\w+ has columns"):
        _replay(BOOTSTRAP, BEAVERHEAD, data={BEAVERHEAD: data})


def test_count_whose_printed_form_is_not_its_integer_is_refused():
    def edit(segs):
        assert segs["1"]["dataColumns"][1]["dataValues"][80] == "501"
        segs["1"]["dataColumns"][1]["dataValues"][80] = "5O1"

    with pytest.raises(ParseError, match="Beaverhead 2025-07: count 501 printed as '5O1'"):
        _replay(BEAVERHEAD, data={BEAVERHEAD: _mutate(BEAVERHEAD, edit)})


def test_month_label_that_is_not_its_date_is_refused():
    def edit(segs):
        assert segs["0"]["dataColumns"][1]["dataValues"][101] == "Jul 2025"
        segs["0"]["dataColumns"][1]["dataValues"][101] = "Aug 2025"

    with pytest.raises(ParseError, match="month 2025-07-01 00:00:00 is labeled 'Aug 2025'"):
        _replay(BEAVERHEAD, data={BEAVERHEAD: _mutate(BEAVERHEAD, edit)})


def test_unknown_county_is_refused():
    data = BEAVERHEAD.read_bytes().replace(b'"Beaverhead"', b'"Beaverhed"')
    views = _replay(BEAVERHEAD, data={BEAVERHEAD: data})
    assert [v.unit for v in views] == ["Beaverhed"]
    with pytest.raises(ParseError, match="'Beaverhed' is not a Montana county"):
        assemble(views, vintage="x", county_codes_path=COUNTIES)


def test_a_filter_with_no_worksheet_data_shows_nothing():
    doc = json.loads(BEAVERHEAD.read_bytes())
    zones = doc["vqlCmdResponse"]["layoutStatus"]["applicationPresModel"]["workbookPresModel"]["dashboardPresModel"]["zones"]
    for k in [k for k, z in zones.items() if z.get("worksheet") == "AL300_Recips"]:
        del zones[k]
    assert Session().apply(json.dumps(doc).encode(), label="t") == []


# --- assemble, on views built by hand ----------------------------------------------------------

MONTHS = ("2025-06", "2025-07")
NAMES = sorted(county_fips(COUNTIES))


def _views(county: dict[str, int] | None = None, state: int = 5650, everything: int | None = None, type_overrides: dict | None = None) -> list[View]:
    """Every type: 56 counties at 100 (or `county`), State Totals `state`, and the all-members view."""
    county = county or {}
    out = []
    for type_ in TYPES:
        values = {n: county.get(n, 100) for n in NAMES}
        total = everything if everything is not None else state + sum(values.values())
        out += [View(type_, n, {m: v for m in MONTHS}, FOOTNOTES[type_], f"{type_}-{n}", "sha") for n, v in values.items()]
        out.append(View(type_, STATE_TOTALS, {m: state for m in MONTHS}, "", f"{type_}-state", "sha-state"))
        out.append(View(type_, ALL_MEMBERS, {m: total for m in MONTHS}, FOOTNOTES[type_], f"{type_}-all", "sha", tuple(NAMES) + (STATE_TOTALS,)))
    return out


def test_assemble_rows_and_flags():
    rows = assemble(_views(), vintage="2026-10-24", county_codes_path=COUNTIES)
    check_unique(rows)
    assert len(rows) == 3 * 2 * 57
    state = [r for r in rows if r.source_unit_id == STATE_UNIT_ID]
    assert all(r.county_fips is None and r.flags == ("state_total", "component_mismatch") and r.value == 5650 for r in state)
    petroleum = [r for r in rows if r.source_unit_name == "Petroleum" and r.measure == "households" and r.month == "2025-07"]
    assert [(r.source_unit_id, r.county_fips, r.value, r.flags) for r in petroleum] == [("mt:30069", "30069", 100, ())]
    assert {r.measure for r in rows} == {"persons", "households", "benefits_usd"}


def test_assemble_no_mismatch_when_counties_sum_to_state():
    rows = assemble(_views(state=5600), vintage="x", county_codes_path=COUNTIES)
    assert all(r.flags == ("state_total",) for r in rows if r.source_unit_id == STATE_UNIT_ID)


def test_the_floor_is_null_and_suppressed():
    # Petroleum printed at the floor; its true value, 3, is what the all-members view adds.
    rows = assemble(_views({"Petroleum": 5}, everything=5650 + 5500 + 3), vintage="x", county_codes_path=COUNTIES)
    p = [r for r in rows if r.source_unit_name == "Petroleum"]
    assert all(r.value is None and r.flags == ("suppressed",) for r in p) and len(p) == 6


def test_all_members_beyond_the_floor_is_refused():
    with pytest.raises(ParseError, match="is not State Totals"):
        assemble(_views({"Petroleum": 5}, everything=5650 + 5500 + 6), vintage="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="is not State Totals"):
        assemble(_views(everything=5650 + 5600 + 1), vintage="x", county_codes_path=COUNTIES)


def test_a_value_below_the_floor_is_refused():
    with pytest.raises(ParseError, match=r"\['Petroleum'\] below the floor of 5"):
        assemble(_views({"Petroleum": 4}), vintage="x", county_codes_path=COUNTIES)


def test_a_missing_county_is_refused():
    views = [v for v in _views() if not (v.type == "Households" and v.unit == "Treasure")]
    with pytest.raises(ParseError, match=r"Households has no view for \['Treasure'\]"):
        assemble(views, vintage="x", county_codes_path=COUNTIES)


def test_a_view_twice_with_different_values_is_refused():
    views = _views()
    views.append(View("Benefits", "Carter", {m: 101 for m in MONTHS}, FOOTNOTES["Benefits"], "again", "sha"))
    with pytest.raises(ParseError, match="Benefits Carter differs between"):
        assemble(views, vintage="x", county_codes_path=COUNTIES)


def test_a_changed_footnote_is_refused():
    views = [View(v.type, v.unit, v.series, v.footnote.replace("minimum of 5", "minimum of 10"), v.label, v.raw_sha256, v.members) if v.unit == "Carter" else v for v in _views()]
    with pytest.raises(ParseError, match="Carter footnote is"):
        assemble(views, vintage="x", county_codes_path=COUNTIES)


def test_an_all_members_list_with_another_member_is_refused():
    views = [View(v.type, v.unit, v.series, v.footnote, v.label, v.raw_sha256, v.members + ("Out of State",)) if v.unit == ALL_MEMBERS else v for v in _views()]
    with pytest.raises(ParseError, match=r"differs from the counties and State Totals in \['Out of State'\]"):
        assemble(views, vintage="x", county_codes_path=COUNTIES)


# --- the session in the fetch log ---------------------------------------------------------------


def _rec(url: str, date: str = "2026-10-24") -> FetchRecord:
    return FetchRecord("mt", url, "t", date, f"data/raw/mt/{date}/f", "sha", 1, 200, None, None, None, True, None, "ua")


def test_step_url_round_trip():
    url = step_url("tabdoc/categorical-filter", 4, "Recipients", "Big Horn")
    assert url.endswith("/commands/tabdoc/categorical-filter#step=004&type=Recipients&unit=Big+Horn")
    assert step_of(url) == {"step": "004", "type": "Recipients", "unit": "Big Horn"}


def test_session_records_take_the_last_session_of_the_vintage_in_step_order():
    first = [_rec(START_URL), _rec(step_url("c", 2, "Recipients", "Beaverhead"))]
    second = [_rec(START_URL), _rec(step_url("c", 3, "Recipients", "Big Horn")), _rec(step_url("c", 2, "Recipients", "Beaverhead"))]
    other_day = [_rec(START_URL, "2026-11-20"), _rec(step_url("c", 2, "Recipients", "Beaverhead"), "2026-11-20")]
    got = session_records(first + second + other_day, "2026-10-24")
    assert got == [second[2], second[1]]
    assert session_records(first + second + other_day, None) == [other_day[1]]


@pytest.mark.parametrize("sheet, match", [("AL300_Recips", "Recipients Beaverhead: 20\\d\\d-\\d\\d twice"), ("Title", r"Title lists a county twice: \['Beaverhead', 'Beaverhead'\]")])
def test_a_worksheet_that_gives_its_rows_twice_is_refused(monkeypatch, sheet, match):
    decode = mt._decode
    monkeypatch.setattr(mt, "_decode", lambda name, *args: decode(name, *args) * (1 + (name == sheet)))
    with pytest.raises(ParseError, match=match):
        _replay(BEAVERHEAD)
