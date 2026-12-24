import datetime as dt
import io
import json
from pathlib import Path

import httpx
import openpyxl
import pytest

from snap_panel.fetch.fl import INDEX_URL, discover_caseload, fetch_fl
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.fl import parse_workbook

FIX = Path(__file__).parent / "fixtures"
BOOK = FIX / "fl" / "57226_trimmed.xlsx"
INDEX = FIX / "fl" / "index.html"
COUNTIES = FIX / "census" / "national_county2020_fl.txt"

# The fixture keeps the raw workbook's rows but drops the months before 2022-12,
# so raw column OB (2025-07) is fixture AG, OO (2026-08) is AT, NP (2024-07) is U,
# MX (2023-01) is C. Cell references below are the fixture's.


def _meta(path: Path) -> dict:
    return json.loads(path.with_suffix(".json").read_text())


def _parse(data: bytes):
    return parse_workbook(data, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def _edited(edits: dict[tuple[str, str], object]) -> bytes:
    """The fixture with {(sheet, cell): value} applied, as xlsx bytes."""
    wb = openpyxl.load_workbook(BOOK)
    for (sheet, cell), value in edits.items():
        wb[sheet][cell] = value
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _one(rows, unit, month, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


@pytest.fixture(scope="module")
def rows():
    m = _meta(BOOK)
    return parse_workbook(BOOK.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


def test_july_2025_statewide(rows):
    # Data sheet, column AG (header 2025-07-01), State row of each block:
    # AG498 1627312, AG598 2886838, AG698 527008012.03000003, AG798 156108,
    # AG898 1771936, AG998 1114916, AG1198 985579.
    expected = {"households": 1627312, "persons": 2886838, "benefits_usd": 527008012, "applications": 156108,
                "persons_adults": 1771936, "persons_children": 1114916, "persons_fa_only": 985579}
    for measure, value in expected.items():
        r = _one(rows, "fl:state", "2025-07", measure)
        assert (r.value, r.flags, r.county_fips) == (value, ("state_total",), None), measure


def test_july_2025_county_cells(rows):
    # Column AG, county code 1 (Alachua) in each block: AG405 14550, AG505 26648,
    # AG605 4850416, AG705 1743, AG805 15636, AG905 11012, AG1105 9455.
    expected = {"households": 14550, "persons": 26648, "benefits_usd": 4850416, "applications": 1743,
                "persons_adults": 15636, "persons_children": 11012, "persons_fa_only": 9455}
    for measure, value in expected.items():
        r = _one(rows, "fl:12001", "2025-07", measure)
        assert (r.value, r.flags, r.source_unit_name) == (value, (), "Alachua"), measure
    # Code 13 (Lookup: Miami-Dade): AG417 356007, AG517 538497, AG617 106420045.31.
    md = _one(rows, "fl:12086", "2025-07", "persons")
    assert (md.value, md.county_fips, md.source_unit_name) == (538497, "12086", "Miami-Dade")
    assert _one(rows, "fl:12086", "2025-07", "households").value == 356007
    assert _one(rows, "fl:12086", "2025-07", "benefits_usd").value == 106420045


def test_helene_and_milton_months_are_flagged(rows):
    # Decided 2026-10-12: every row of November and December 2024, in every block, and no other month.
    for month in ("2024-11", "2024-12"):
        assert _one(rows, "fl:12001", month, "persons").flags == ("disaster_period",)
        assert _one(rows, "fl:12086", month, "benefits_usd").flags == ("disaster_period",)
        assert _one(rows, "fl:99", month, "applications").flags == ("disaster_period",)
        assert _one(rows, "fl:state", month, "households").flags == ("state_total", "disaster_period")
    assert {r.month for r in rows if "disaster_period" in r.flags} == {"2024-11", "2024-12"}
    assert _one(rows, "fl:12001", "2024-10", "persons").flags == () and _one(rows, "fl:12001", "2025-01", "persons").flags == ()


def test_latest_month_and_lookup_names(rows):
    # AT505 (2026-08) Alachua clients 19934; AU505 (2026-09) is empty though the header runs to 2028.
    assert _one(rows, "fl:12001", "2026-08", "persons").value == 19934
    assert sorted({r.month for r in rows}) == [f"{y}-{m:02d}" for y in (2023, 2024, 2025, 2026) for m in range(1, 13) if f"{y}-{m:02d}" <= "2026-08"]
    # Code 55 is "St Johns" in Lookup (Census "St. Johns", 12109): AT559 clients 7545, AT659 issuance 1271583.
    sj = _one(rows, "fl:12109", "2026-08", "persons")
    assert (sj.value, sj.source_unit_name) == (7545, "St Johns")
    assert _one(rows, "fl:12109", "2026-08", "benefits_usd").value == 1271583


def test_issuance_rounds_cents(rows):
    # C617 (2023-01, Miami-Dade) 137444219.2; AT605 (2026-08, Alachua) 3490930.61; AT698 State 386665259.24.
    assert _one(rows, "fl:12086", "2023-01", "benefits_usd").value == 137444219
    assert _one(rows, "fl:12001", "2026-08", "benefits_usd").value == 3490931
    assert _one(rows, "fl:state", "2026-08", "benefits_usd").value == 386665259


def test_units_and_shape(rows):
    check_unique(rows)
    census = {line.split("|")[1] + line.split("|")[2] for line in COUNTIES.read_text().splitlines()[1:]}
    assert {r.county_fips for r in rows if r.county_fips} == census and len(census) == 67
    assert {r.state_fips for r in rows} == {"12"}
    assert len({r.source_unit_id for r in rows}) == 69  # 67 counties, fl:state, fl:99
    # 7 measures x 44 months x (67 counties + State), plus code 99 in applications.
    assert len(rows) == 7 * 44 * 68 + 44
    assert not [r for r in rows if r.value is None and r.source_unit_id != "fl:state"]


def test_rfa_code_99(rows):
    # RFAs Received, row 799 code 99: AF799 (2025-06) 3, AG799 (2025-07) 0; AF798 State 164585.
    r = _one(rows, "fl:99", "2025-06", "applications")
    assert (r.value, r.county_fips, r.flags) == (3, None, ())
    assert _one(rows, "fl:99", "2025-07", "applications").value == 0
    state = _one(rows, "fl:state", "2025-06", "applications")
    assert (state.value, state.flags) == (164585, ("state_total",))  # the State formula includes row 799
    assert {r.measure for r in rows if r.source_unit_id == "fl:99"} == {"applications"}


def test_st_lucies_february_2026_applications_are_a_spike(rows):
    # RFAs Received, row 760, county 56 (St Lucie): AM760 (2026-01) 3021, AN760 (2026-02) 7564, AO760 (2026-03) 2669.
    assert [_one(rows, "fl:12111", m, "applications").value for m in ("2026-01", "2026-02", "2026-03")] == [3021, 7564, 2669]
    assert {(r.source_unit_id, r.source_unit_name, r.month, r.measure, r.flags) for r in rows if "unexplained_spike" in r.flags} == {
        ("fl:12111", "St Lucie", "2026-02", "applications", ("unexplained_spike",))}
    assert _one(rows, "fl:12111", "2026-02", "households").flags == ()
    assert _one(rows, "fl:state", "2026-02", "applications").flags == ("state_total",)


def test_a_named_spike_printed_otherwise_stops_the_parse():
    with pytest.raises(ParseError, match=r"county 56 applications 2026-02: prints 3564, and SPIKE_CELLS names 7564"):
        _parse(_edited({("Data", "AN760"): 3564}))


def test_state_error_cell_is_null(rows):
    # U998, Food Assistance Children State for 2024-07, caches '#REF!' (circuit 8's formula is broken).
    r = _one(rows, "fl:state", "2024-07", "persons_children")
    assert r.value is None and r.flags == ("state_total", "not_reported")
    # The county cells that month are plain numbers: U905 Alachua 10866.
    assert _one(rows, "fl:12001", "2024-07", "persons_children").value == 10866


def test_state_without_cached_value_is_null():
    # openpyxl saves a formula with no cached value, as a tool other than Excel might.
    out = _parse(_edited({("Data", "AG598"): "=SUM(AG592:AG597)"}))
    r = _one(out, "fl:state", "2025-07", "persons")
    assert r.value is None and r.flags == ("state_total", "not_reported")


def test_state_differing_from_county_sum_flagged():
    out = _parse(_edited({("Data", "AG598"): 2886839}))
    assert _one(out, "fl:state", "2025-07", "persons").flags == ("state_total", "component_mismatch")
    assert _one(out, "fl:12001", "2025-07", "persons").flags == ()
    out = _parse(_edited({("Data", "AG698"): 527008013.03}))
    assert _one(out, "fl:state", "2025-07", "benefits_usd").flags == ("state_total", "component_mismatch")


def test_block_found_by_title_not_row():
    with pytest.raises(ParseError, match="block 'Food Assistance Clients' found 0 times"):
        _parse(_edited({("Data", "A503"): "Food Assistance Persons"}))


def test_subtotal_row_never_read_as_county():
    # Circuit rows reuse the codes 1-20; a block one row short or long must not slide them in.
    wb = openpyxl.load_workbook(BOOK)
    wb["Data"].delete_rows(571)  # county 67 (Washington) in Food Assistance Clients
    buf = io.BytesIO()
    wb.save(buf)
    with pytest.raises(ParseError, match=r"Data!A571: expected county row 67, found 1"):
        _parse(buf.getvalue())
    with pytest.raises(ParseError, match=r"Data!A572: expected circuit row 1, found 21"):
        _parse(_edited({("Data", "A572"): 21}))


def test_rfa_code_99_row_required():
    with pytest.raises(ParseError, match=r"Data!A799: expected summary row 99, found None"):
        _parse(_edited({("Data", "A799"): None}))


def test_partly_filled_month_rejected():
    with pytest.raises(ParseError, match=r"Data!AG517 \(2025-07\): empty cell in a partly filled month, 66 of 67"):
        _parse(_edited({("Data", "AG517"): None}))
    # A value in the first empty month makes it partly filled too.
    with pytest.raises(ParseError, match=r"\(2026-09\): empty cell in a partly filled month, 1 of 67"):
        _parse(_edited({("Data", "AU505"): 5}))


def test_bad_counts_rejected():
    with pytest.raises(ParseError, match=r"AG505 county 1 persons 2025-07: non-integer count 26648.5"):
        _parse(_edited({("Data", "AG505"): 26648.5}))
    with pytest.raises(ParseError, match=r"AG505 \(2025-07\): not a number: 'n/a'"):
        _parse(_edited({("Data", "AG505"): "n/a"}))
    with pytest.raises(ParseError, match="negative count"):
        _parse(_edited({("Data", "AG505"): -1}))
    with pytest.raises(ParseError, match="not an amount in dollars and cents"):
        _parse(_edited({("Data", "AG605"): 4850416.005}))


def test_header_change_rejected():
    with pytest.raises(ParseError, match="header jumps from 2025-06 to 2025-08"):
        _parse(_edited({("Data", "AG504"): dt.datetime(2025, 8, 1)}))
    with pytest.raises(ParseError, match=r"Data!AG504: header cell is not a first-of-month date: 'Jul 2025'"):
        _parse(_edited({("Data", "AG504"): "Jul 2025"}))


def test_unknown_lookup_name_rejected():
    # Lookup E14 is code 13 "Miami-Dade"; the old name is not a Census county.
    with pytest.raises(ParseError, match="code 13 'Dade' is not a Florida county"):
        _parse(_edited({("Lookup", "E14"): "Dade"}))


def test_discover_from_archived_index():
    assert discover_caseload(INDEX.read_text(encoding="utf-8")) == _meta(BOOK)["url"]


def test_discover_refuses_missing_link():
    page = INDEX.read_text(encoding="utf-8").replace("          Caseload\n", "          Caseload report\n")
    with pytest.raises(RuntimeError, match="should link one 'Caseload' workbook, found"):
        discover_caseload(page)


def test_fetch_archives_index_and_workbook(tmp_path):
    raw = tmp_path / "data" / "raw"

    def handler(req):
        if str(req.url) == INDEX_URL:
            return httpx.Response(200, content=INDEX.read_bytes())
        assert str(req.url) == _meta(BOOK)["url"]
        return httpx.Response(200, content=BOOK.read_bytes())

    client = httpx.Client(transport=httpx.MockTransport(handler))
    recs = fetch_fl(raw_dir=raw, fetch_date=dt.date(2026, 10, 7), client=client, pause=0)
    assert [Path(r.path).name for r in recs] == ["index.html", "57226.xlsx"]


def test_fetch_refuses_html_served_as_200(tmp_path):
    raw = tmp_path / "data" / "raw"

    def handler(req):
        if str(req.url) == INDEX_URL:
            return httpx.Response(200, content=INDEX.read_bytes())
        return httpx.Response(200, content=b"<html>Page not found</html>")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(RefusedBytes, match="Excel workbook"):
        fetch_fl(raw_dir=raw, fetch_date=dt.date(2026, 10, 7), client=client, pause=0)
    assert [p.name for p in (raw / "fl" / "2026-10-07").iterdir()] == ["index.html"]


def test_a_lookup_that_names_a_county_twice_or_skips_a_code_is_refused():
    # Lookup row 14 is code 13, Miami-Dade.
    with pytest.raises(ParseError, match=r"names a county twice: \['12011', '12011'\]"):
        _parse(_edited({("Lookup", "E14"): "Broward"}))
    with pytest.raises(ParseError, match="FL county codes should be 1-67"):
        _parse(_edited({("Lookup", "D14"): 68}))
