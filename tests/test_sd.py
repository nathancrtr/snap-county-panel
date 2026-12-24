import contextlib
import dataclasses
import datetime as dt
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from snap_panel.fetch.sd import PAGE_FILTERS, QUERY_URL, REPORT_URL, fetch_sd, keep_capture, pdf_month, query_body, query_url
from snap_panel.fetch.wayback import Capture
from snap_panel.parse import sd
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.sd import (
    STATE_UNIT_ID, _month_number, compare, decode_dsr, epoch_month, panel_rows, parse_dashboard_month, parse_dashboard_state, parse_pdf,
)

FIX = Path(__file__).parent / "fixtures"
JULY_PDF = FIX / "sd" / "20250901201128_July.pdf"
OCTOBER_PDF = FIX / "sd" / "20251128150921_October.pdf"
JULY_QUERY = FIX / "sd" / "querydata_2025-07.json"
STATE_QUERY = FIX / "sd" / "querydata_all.json"
COUNTIES = FIX / "census" / "national_county2020_sd.txt"

BEADLE, MINNEHAHA, OGLALA_LAKOTA, SULLY, STANLEY = "sd:46005", "sd:46099", "sd:46102", "sd:46119", "sd:46117"


def _meta(path: Path) -> dict:
    sidecar = path.with_suffix(".sidecar.json") if path.suffix == ".json" else path.with_suffix(".json")
    return json.loads(sidecar.read_text())


def _pdf(path: Path, month: str):
    meta = _meta(path)
    return parse_pdf(path.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], expected_month=month, county_codes_path=COUNTIES)


@pytest.fixture(scope="module")
def july_pdf():
    return _pdf(JULY_PDF, "2025-07")


@pytest.fixture(scope="module")
def state_totals():
    return parse_dashboard_state(STATE_QUERY.read_bytes())


@pytest.fixture(scope="module")
def july_dashboard(state_totals):
    meta, state_meta = _meta(JULY_QUERY), _meta(STATE_QUERY)
    return parse_dashboard_month(
        JULY_QUERY.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"],
        state=state_totals["2025-07"], state_sha256=state_meta["raw_sha256"], county_codes_path=COUNTIES,
    )


def _one(rows, unit, measure, month="2025-07"):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def test_pdf_known_cells(july_pdf):
    # Read by eye from the rendered fixture PDF (July 2025), not from the parser.
    # State Totals: 37,543 households, 74,956 persons, 41,404 adults, 33,552 children, $ 14,864,904.
    assert [_one(july_pdf, STATE_UNIT_ID, m).value for m in ("households", "persons", "persons_adults", "persons_children", "benefits_usd")] == [37543, 74956, 41404, 33552, 14864904]
    # Beadle, page 1: 1,096  2,309  1,128  1,181  $ 418,407 (text layer "$ 4 18,407").
    assert [_one(july_pdf, BEADLE, m).value for m in ("households", "persons", "persons_adults", "persons_children", "benefits_usd")] == [1096, 2309, 1128, 1181, 418407]
    # Minnehaha, page 2: 9,185  17,222  9,645  7,577  $ 3,393,864.
    assert [_one(july_pdf, MINNEHAHA, m).value for m in ("households", "persons", "persons_adults", "persons_children", "benefits_usd")] == [9185, 17222, 9645, 7577, 3393864]
    # Oglala Lakota, page 2, between Sanborn and Spink: 2,532  5,838  3,092  2,746  $ 1,255,466.
    assert [_one(july_pdf, OGLALA_LAKOTA, m).value for m in ("households", "persons", "persons_adults", "persons_children", "benefits_usd")] == [2532, 5838, 3092, 2746, 1255466]


def test_pdf_units(july_pdf):
    check_unique(july_pdf)
    assert {r.month for r in july_pdf} == {"2025-07"}
    counties = {r.county_fips for r in july_pdf if r.source_unit_id != STATE_UNIT_ID}
    assert len(counties) == 66 and all(c.startswith("46") for c in counties)
    assert _one(july_pdf, OGLALA_LAKOTA, "persons").source_unit_name == "Oglala Lakota"
    assert all(r.flags == ("state_total",) for r in july_pdf if r.source_unit_id == STATE_UNIT_ID)
    assert len(july_pdf) == 67 * 5


def test_pdf_october_2025_sully_has_no_dollars():
    rows = _pdf(OCTOBER_PDF, "2025-10")
    # Read by eye: "Sully 5 15 7 8 a", no amount; Stanley above it "40 87 43 44 $ 17,345".
    assert [_one(rows, SULLY, m, "2025-10").value for m in ("households", "persons", "persons_adults", "persons_children")] == [5, 15, 7, 8]
    sully = _one(rows, SULLY, "benefits_usd", "2025-10")
    assert sully.value is None and sully.flags == ("source_defect",)
    assert _one(rows, STANLEY, "benefits_usd", "2025-10").value == 17345
    assert _one(rows, STATE_UNIT_ID, "benefits_usd", "2025-10").value == 15062540


def test_pdf_refuses_wrong_month():
    with pytest.raises(ParseError, match="titled 2025-07, captured as 2025-08"):
        _pdf(JULY_PDF, "2025-08")


def test_pdf_refuses_a_county_census_does_not_list(tmp_path):
    codes = tmp_path / "codes.txt"
    codes.write_text("".join(line for line in COUNTIES.read_text().splitlines(keepends=True) if "Oglala Lakota" not in line))
    with pytest.raises(ParseError, match="not South Dakota counties: \\['Oglala Lakota'\\]"):
        parse_pdf(JULY_PDF.read_bytes(), vintage="x", raw_sha256="x", county_codes_path=codes)


def test_pdf_refuses_counties_that_do_not_sum_to_the_state(monkeypatch):
    # Beadle prints 2,309 persons, 1,128 adults, and 1,181 children; State Totals 74,956, 41,404, and 33,552.
    printed = sd.read_pdf(JULY_PDF.read_bytes(), label="sd PDF")
    beadle, state = (1096, 2310, 1128, 1182, 418407), (37543, 74957, 41404, 33553, 14864904)

    def parse(**changed):
        cells = {**printed.cells, **{k.replace("_", " "): v for k, v in changed.items()}}
        monkeypatch.setattr(sd, "read_pdf", lambda data, *, label: dataclasses.replace(printed, cells=cells))
        return parse_pdf(b"", vintage="x", raw_sha256="x", county_codes_path=COUNTIES)

    assert _one(parse(Beadle=beadle, State_Totals=state), BEADLE, "persons").value == 2310  # one more child in both rows
    for changed in ({"Beadle": beadle}, {"State_Totals": state}):
        with pytest.raises(ParseError, match=r"counties sum to \(37543, 7495[67], .*State Totals is"):
            parse(**changed)


def test_pdf_with_a_blank_dollar_cell_refuses_counties_above_the_state(monkeypatch):
    # October 2025 prints no dollars for Sully, so the other counties must sum to less than the State Totals row.
    printed = sd.read_pdf(OCTOBER_PDF.read_bytes(), label="sd PDF")
    *counts, usd = printed.cells["Beadle"]
    short = printed.cells["State Totals"][4] - sum(v[4] or 0 for k, v in printed.cells.items() if k != "State Totals")
    assert short > 0
    monkeypatch.setattr(sd, "read_pdf", lambda data, *, label: dataclasses.replace(printed, cells={**printed.cells, "Beadle": (*counts, usd + short)}))
    with pytest.raises(ParseError, match="counties sum to"):
        parse_pdf(b"", vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_pdf_refuses_a_county_row_left_out_or_repeated(monkeypatch):
    class Page:
        def __init__(self, text):
            self.extract_text = lambda: text

    with sd.pdfplumber.open(JULY_PDF) as pdf:
        texts = [p.extract_text() for p in pdf.pages]
    (beadle,) = [line for line in texts[0].splitlines(True) if line.startswith("Beadle ")]

    def parse(first_page):
        monkeypatch.setattr(sd.pdfplumber, "open", lambda f: contextlib.nullcontext(SimpleNamespace(pages=[Page(first_page), *map(Page, texts[1:])])))
        return parse_pdf(b"", vintage="x", raw_sha256="x", county_codes_path=COUNTIES)

    assert _one(parse(texts[0]), BEADLE, "persons").value == 2309
    with pytest.raises(ParseError, match=r"counties missing: \['Beadle'\]"):
        parse(texts[0].replace(beadle, ""))
    with pytest.raises(ParseError, match="Beadle: appears twice"):
        parse(texts[0].replace(beadle, beadle * 2))


def test_month_names_full_and_shortened():
    assert [_month_number(w, "t") for w in ("July", "Sept", "Aug", "Mar", "May", "Jun")] == [7, 9, 8, 3, 5, 6]
    for word in ("Ju", "Ma", "Julyy"):
        with pytest.raises(ParseError):
            _month_number(word, "t")


def test_dashboard_state(state_totals):
    # Read from the fixture's text: the row for 1751328000000 (2025-07-01) is [1751328000000,37591,75056,14877818].
    assert state_totals["2025-07"] == (37591, 75056, 14877818)
    months = list(state_totals)
    assert months[0] == "2021-07" and months[-1] == "2026-09" and len(months) == 63


def test_dashboard_known_cells(july_dashboard):
    # Read from the fixture's text: ValueDicts D0 index 1 is Beadle, 48 Minnehaha, 50 Oglala Lakota;
    # their rows are [1,1093,2304,416501], [48,9189,17228,3393024], [50,2542,5863,1261685].
    assert [_one(july_dashboard, BEADLE, m).value for m in ("households", "persons", "benefits_usd")] == [1093, 2304, 416501]
    assert [_one(july_dashboard, MINNEHAHA, m).value for m in ("households", "persons", "benefits_usd")] == [9189, 17228, 3393024]
    assert [_one(july_dashboard, OGLALA_LAKOTA, m).value for m in ("households", "persons", "benefits_usd")] == [2542, 5863, 1261685]
    assert [_one(july_dashboard, STATE_UNIT_ID, m).value for m in ("households", "persons", "benefits_usd")] == [37591, 75056, 14877818]
    assert all(r.flags == ("state_total",) for r in july_dashboard if r.source_unit_id == STATE_UNIT_ID)
    assert len({r.source_unit_id for r in july_dashboard}) == 67 and len(july_dashboard) == 67 * 3
    check_unique(july_dashboard)


def test_dashboard_refuses_unknown_county():
    data = JULY_QUERY.read_bytes().replace(b'"Oglala Lakota"', b'"Shannon"')
    with pytest.raises(ParseError, match="'Shannon' is not a South Dakota county"):
        parse_dashboard_month(data, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def _dashboard(edit, monkeypatch, state=None):
    """July's county response parsed after `edit` has changed its decoded rows."""
    decode = sd.decode_dsr
    with monkeypatch.context() as m:
        m.setattr(sd, "decode_dsr", lambda doc, label: edit(decode(doc, label)))
        return parse_dashboard_month(JULY_QUERY.read_bytes(), vintage="x", raw_sha256="x", state=state, county_codes_path=COUNTIES)


def test_dashboard_refuses_a_county_left_out_or_repeated_and_a_negative_count(monkeypatch):
    assert _one(_dashboard(lambda rows: rows, monkeypatch), BEADLE, "households").value == 1093
    with pytest.raises(ParseError, match=r"2025-07: counties missing: \['Beadle'\]"):
        _dashboard(lambda rows: [r for r in rows if r["county"] != "Beadle"], monkeypatch)
    with pytest.raises(ParseError, match="2025-07: Beadle appears twice"):
        _dashboard(lambda rows: rows + [r for r in rows if r["county"] == "Beadle"], monkeypatch)
    with pytest.raises(ParseError, match="Beadle households: not a whole non-negative number: -1093"):
        _dashboard(lambda rows: [{**r, "households": -r["households"]} if r["county"] == "Beadle" else r for r in rows], monkeypatch)


def test_dashboard_refuses_a_statewide_month_given_twice(monkeypatch, state_totals):
    decode = sd.decode_dsr
    monkeypatch.setattr(sd, "decode_dsr", lambda doc, label: decode(doc, label) + decode(doc, label)[-1:])
    with pytest.raises(ParseError, match=f"{max(state_totals)} twice"):
        parse_dashboard_state(STATE_QUERY.read_bytes())


def test_dashboard_flags_counties_not_summing_to_state(state_totals):
    hh, persons, usd = state_totals["2025-07"]
    rows = parse_dashboard_month(JULY_QUERY.read_bytes(), vintage="x", raw_sha256="x", state=(hh, persons + 1, usd), county_codes_path=COUNTIES)
    assert _one(rows, STATE_UNIT_ID, "persons").flags == ("state_total", "component_mismatch")


def _dsr(rows, value_dicts=None):
    ds = {"N": "DS0", "PH": [{"DM0": rows}], "IC": True}
    if value_dicts:
        ds["ValueDicts"] = value_dicts
    select = [{"Value": "G0", "Name": "benefit_period"}, {"Value": "G1", "Name": "county"}, {"Value": "M0", "Name": "households"}]
    return {"results": [{"result": {"data": {"descriptor": {"Select": select}, "dsr": {"DS": [ds]}}}}]}


def test_decode_dsr_repeats_nulls_and_dictionaries():
    schema = [{"N": "G0", "T": 7}, {"N": "G1", "T": 1, "DN": "D0"}, {"N": "M0", "T": 4}]
    doc = _dsr([{"S": schema, "C": [1751328000000, 0, 33]}, {"C": [1], "R": 1, "Ø": 4}, {"C": [2, 7], "R": 1}], {"D0": ["Aurora", "Beadle", "Bennett"]})
    assert decode_dsr(doc) == [
        {"benefit_period": 1751328000000, "county": "Aurora", "households": 33},
        {"benefit_period": 1751328000000, "county": "Beadle", "households": None},
        {"benefit_period": 1751328000000, "county": "Bennett", "households": 7},
    ]


def test_decode_dsr_refuses_incomplete_and_leftover_cells():
    schema = [{"N": "G0", "T": 7}, {"N": "G1", "T": 1}, {"N": "M0", "T": 4}]
    doc = _dsr([{"S": schema, "C": [1751328000000, "Aurora", 33, 9]}])
    with pytest.raises(ParseError, match="left over"):
        decode_dsr(doc)
    doc = _dsr([{"S": schema, "C": [1751328000000, "Aurora", 33]}])
    doc["results"][0]["result"]["data"]["dsr"]["DS"][0]["IC"] = False
    with pytest.raises(ParseError, match="incomplete"):
        decode_dsr(doc)


def test_epoch_month():
    assert epoch_month(1751328000000) == "2025-07"
    with pytest.raises(ParseError, match="first of a month"):
        epoch_month(1751328000000 + 86_400_000)


def test_compare_on_the_two_fixtures(july_pdf, july_dashboard):
    c = compare(july_dashboard, july_pdf)
    assert c.months == 1 and c.pdf_only == []
    # Statewide, dashboard over PDF: 37,591 / 37,543 households and 75,056 / 74,956 persons.
    assert c.by_measure["households"]["state_min"] == pytest.approx(37591 / 37543)
    assert c.by_measure["persons"]["state_max"] == pytest.approx(75056 / 74956)
    assert c.by_measure["persons"]["cells"] == 66


def test_panel_rows_take_only_adults_and_children_from_the_pdf(july_pdf, july_dashboard):
    rows = panel_rows(july_dashboard, july_pdf)
    check_unique(rows)
    from_pdf = [r for r in rows if "pdf_series" in r.flags]
    assert {r.measure for r in from_pdf} == {"persons_adults", "persons_children"}
    assert _one(rows, OGLALA_LAKOTA, "persons").value == 5863  # the dashboard's
    assert _one(rows, OGLALA_LAKOTA, "persons_children").value == 2746  # the PDF's


def test_pdf_capture_selection():
    assert pdf_month("http://web.archive.org/web/20250901201128id_/https://dss.sd.gov/docs/statistics/snap_data/2025/July.pdf") == "2025-07"
    assert pdf_month("https://dss.sd.gov/docs/statistics/snap_data/2021/snap_feb.pdf") is None
    keep = lambda original: keep_capture(Capture("20260101000000", original, "X"))
    assert keep("https://dss.sd.gov/docs/statistics/snap_data/2023/January.pdf")
    assert not keep("https://dss.sd.gov/docs/statistics/snap_data/2022/December.pdf")
    assert not keep("https://dss.sd.gov/docs/statistics/snap_data/2025/September.pdf%5C%5C%5C")


def test_query_body_carries_the_page_filters_and_the_month():
    text = json.dumps(query_body("2025-07"))
    for prop, literal in PAGE_FILTERS:
        assert prop in text and literal in text
    assert "datetime'2025-07-01T00:00:00'" in text and '"County Name"' in text
    assert "BENEFIT PERIOD" in json.dumps(query_body(None)) and '"County Name"' not in json.dumps(query_body(None))
    assert query_url("2025-07").endswith("querydata?synchronous=true#benefit_period=2025-07")


@pytest.mark.parametrize("outage", ["503", "no connection"])
def test_fetch_carries_on_when_the_wayback_index_is_down(tmp_path, outage):
    # 2026-12-21: the CDX index answered 503 and the fetch stopped before the dashboard.
    raw = tmp_path / "data" / "raw"
    logged = []

    def handler(req):
        url = str(req.url)
        if "cdx/search" in url:
            if outage == "503":
                return httpx.Response(503)
            raise httpx.ConnectTimeout("timed out")
        if url == REPORT_URL:
            return httpx.Response(200, content=b"{}")
        assert url == QUERY_URL
        return httpx.Response(200, content=STATE_QUERY.read_bytes())

    client = httpx.Client(transport=httpx.MockTransport(handler))
    recs = fetch_sd(raw_dir=raw, fetch_date=dt.date(2026, 12, 21), client=client, pause=0, log=logged.append)
    urls = [r.url for r in recs]
    assert urls[:2] == [REPORT_URL, query_url("all")] and query_url("2025-07") in urls
    assert all((tmp_path / r.path).exists() for r in recs)
    assert any("Wayback captures skipped this run" in m for m in logged)


def test_fetch_still_fails_when_the_dashboard_is_down(tmp_path):
    def handler(req):
        return httpx.Response(200, content=b"[]") if "cdx/search" in str(req.url) else httpx.Response(500)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(httpx.HTTPStatusError):
        fetch_sd(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 12, 21), client=client, pause=0)
