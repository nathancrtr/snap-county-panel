"""Virginia: the fetcher (the archived VDSS page, a mocked VDSS, Wayback names) and the parser (two archived workbooks, values read by eye)."""

import copy
import datetime as dt
import json
from pathlib import Path

import httpx
import pytest
import xlrd

from snap_panel.commands.va import month_of_archived, newest_per_month
from snap_panel.crosswalk.va import CrosswalkError, build_va_crosswalk
from snap_panel.fetch.archive import FetchRecord, read_log
from snap_panel.fetch.va import INDEX_URL, REPORTS_PATH, UnreadLinks, archive_filename, discover_reports, fetch_va, keep_capture, month_of
from snap_panel.fetch.wayback import Capture, RefusedBytes
from snap_panel.parse import va
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.va import ISSUANCE_DEFECT, STATE_UNIT_ID, check_issuance_defect, check_issuance_run, check_month, check_sums, parse_files, parse_workbook, read_workbook

FIX = Path(__file__).parent / "fixtures" / "va"
BASE = "https://www.dss.virginia.gov" + REPORTS_PATH
XLS = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 56


def test_fixture_page_names_every_month_from_january_2024_to_july_2026():
    meta = json.loads((FIX / "index.json").read_text())
    assert meta["url"] == INDEX_URL
    reports, unread = discover_reports((FIX / "index.html").read_text(encoding="utf-8"))
    assert unread == []
    months = [f"{y}-{m:02d}" for y in (2024, 2025, 2026) for m in range(1, 13)][:31]
    assert list(reports) == months
    # Read by eye from the page's hrefs: 2024 sits in the three-year archive folder, and December 2024 alone has a hyphen.
    assert reports["2024-12"] == BASE + "archived-participation-reports-3yr-only/2024/Dec_2024-Participation_Report.xls"
    assert reports["2025-09"] == BASE + "2025/Sept_2025_Participation_Report.xls"
    assert reports["2026-07"] == BASE + "2026/July_2026_Participation_Report.xls"


@pytest.mark.parametrize(
    "name, month",
    [
        ("Jan_2024_Participation_Report.xls", "2024-01"),
        ("June_2025_Participation_Report.xls", "2025-06"),
        ("Sept_2024_Participation_Report.xls", "2024-09"),
        ("Dec_2024-Participation_Report.xls", "2024-12"),
        ("January_2023_Report.xls", "2023-01"),  # the old site, January to March 2023
        ("september_2027_participation_report.xlsx", "2027-09"),
        ("Fall_2025_Participation_Report.xls", None),
        ("SNAP_Participation_2005_07_to_2020_07.xls", None),
    ],
)
def test_month_of(name, month):
    assert month_of(name) == month


def test_one_month_linked_to_two_files_raises():
    page = f'<a href="{REPORTS_PATH}2025/July_2025_Participation_Report.xls">a</a><a href="{REPORTS_PATH}2025/Jul_2025_Participation_Report.xls">b</a>'
    with pytest.raises(RuntimeError, match="2025-07"):
        discover_reports(page)


def _page(*names: str) -> bytes:
    return "".join(f'<a href="{REPORTS_PATH}{n}">{n}</a>' for n in names).encode()


def _client(page: bytes, files: dict[str, bytes], requested=None):
    def handler(req: httpx.Request) -> httpx.Response:
        if requested is not None:
            requested.append(str(req.url))
        if str(req.url) == INDEX_URL:
            return httpx.Response(200, content=page)
        for name, data in files.items():
            if str(req.url) == BASE + name:
                return httpx.Response(200, content=data, headers={"content-type": "application/vnd.ms-excel"})
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_archives_page_and_workbooks_under_their_month(tmp_path):
    raw = tmp_path / "data" / "raw"
    names = ["2026/July_2026_Participation_Report.xls", "archived-participation-reports-3yr-only/2024/Dec_2024-Participation_Report.xls"]
    files = {n: XLS + n.encode() for n in names}
    recs = fetch_va(raw_dir=raw, fetch_date=dt.date(2026, 10, 29), client=_client(_page(*names), files), pause=0)
    day = raw / "va" / "2026-10-29"
    assert sorted(p.name for p in day.iterdir()) == ["2024-12_Dec_2024-Participation_Report.xls", "2026-07_July_2026_Participation_Report.xls", "index.html"]
    assert (day / "2026-07_July_2026_Participation_Report.xls").read_bytes() == files[names[0]]
    assert [Path(r.path).name for r in recs] == ["index.html", "2024-12_Dec_2024-Participation_Report.xls", "2026-07_July_2026_Participation_Report.xls"]
    assert len(read_log(raw / "fetch_log.jsonl")) == 3
    # A second run on the same bytes stores nothing new.
    again = fetch_va(raw_dir=raw, fetch_date=dt.date(2026, 11, 5), client=_client(_page(*names), files), pause=0)
    assert [r.stored for r in again] == [False, False]
    assert not (raw / "va" / "2026-11-05").exists()


def test_a_page_served_in_place_of_a_workbook_is_refused(tmp_path):
    raw = tmp_path / "data" / "raw"
    name = "2026/July_2026_Participation_Report.xls"
    with pytest.raises(RefusedBytes):
        fetch_va(raw_dir=raw, fetch_date=dt.date(2026, 10, 29), client=_client(_page(name), {name: b"<html>Access denied</html>"}), pause=0)
    assert [p.name for p in (raw / "va" / "2026-10-29").iterdir()] == ["index.html"]


def test_an_unreadable_name_is_reported_after_the_rest_are_archived(tmp_path):
    raw = tmp_path / "data" / "raw"
    good, odd = "2026/July_2026_Participation_Report.xls", "2026/Summer_2026_Participation_Report.xls"
    requested = []
    with pytest.raises(UnreadLinks, match="Summer_2026"):
        fetch_va(raw_dir=raw, fetch_date=dt.date(2026, 10, 29), client=_client(_page(good, odd), {good: XLS, odd: XLS}, requested), pause=0)
    assert BASE + odd not in requested
    assert (raw / "va" / "2026-10-29" / archive_filename("2026-07", BASE + good)).exists()


def test_a_page_with_no_reports_raises(tmp_path):
    with pytest.raises(RuntimeError, match="layout changed"):
        fetch_va(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 10, 29), client=_client(b"<p>moved</p>", {}), pause=0)


def test_wayback_keeps_workbooks_from_2023_only():
    old = "https://www.dss.virginia.gov/files/about/reports/financial_assistance/food_stamps/participation/"
    assert keep_capture(Capture("20230509071219", old + "2023/January_2023_Report.xls", "x"))
    assert keep_capture(Capture("20250313005307", old + "2024/Dec_2024_Participation_Report.xls", "x"))
    assert not keep_capture(Capture("20230509071320", old + "2022/Dec_2022_Participation_Report.xls", "x"))
    assert not keep_capture(Capture("20210926173637", old + "2021/Jan_21.xlsx", "x"))


# --- the parser ---------------------------------------------------------------

COUNTIES = Path(__file__).parent / "fixtures" / "census" / "national_county2020_va.txt"
JULY = FIX / "2025-07_July_2025_Participation_Report.xls"
NOV = FIX / "2025-11_Nov_2025_Participation_Report.xls"
AUG26 = FIX / "2026-08_Aug_2026_Participation_Report.xls"


def _rows(path: Path, month: str):
    meta = json.loads(path.with_suffix(".json").read_text())
    return parse_workbook(path.read_bytes(), month=month, vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], county_codes_path=COUNTIES)


@pytest.fixture(scope="module")
def july():
    return _rows(JULY, "2025-07")


@pytest.fixture(scope="module")
def nov():
    return _rows(NOV, "2025-11")


def _one(rows, unit, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def test_july_2025_cells_read_by_eye(july):
    # Read from the sheet (its first data row, the Statewide row and two localities), not from the parser.
    assert (_one(july, "va:007", "households").value, _one(july, "va:007", "persons").value) == (845, 1591)
    assert _one(july, "va:007", "benefits_usd").value == 247645
    assert _one(july, "va:007", "persons").county_fips == "51007"
    assert _one(july, "va:059", "persons").value == 55782  # Fairfax County
    assert _one(july, "va:595", "persons").value == 1781  # Emporia City
    s = {m: _one(july, STATE_UNIT_ID, m) for m in ("households", "persons", "benefits_usd")}
    assert (s["households"].value, s["persons"].value, s["benefits_usd"].value) == (444114, 863138, 146251407)
    assert s["persons"].flags == ("state_total",) and s["persons"].county_fips is None
    check_unique(july)


def test_units(july):
    units = {r.source_unit_id for r in july}
    assert len(units) == 133 and STATE_UNIT_ID in units  # 132 localities and Statewide
    roanoke = _one(july, "va:161", "persons")
    assert roanoke.value == 8498 and roanoke.county_fips is None  # Roanoke County, carrying Salem city
    assert _one(july, "va:159", "persons").source_unit_name == "Richmond County"  # printed "WARSAW AREA -Richmond County"
    assert not any(r.source_unit_id == "va:775" for r in july)  # Salem city has no row


def test_november_2025_the_other_build(nov):
    # No month line and FIPS stored as numbers; Amelia is printed (798 households, 1,520 persons).
    assert (_one(nov, "va:007", "households").value, _one(nov, "va:007", "persons").value) == (798, 1520)
    assert _one(nov, "va:007", "persons").county_fips == "51007"
    s = _one(nov, STATE_UNIT_ID, "benefits_usd")
    assert s.value == 142941735 and "cents_rounded" in s.flags  # $142,941,734.85
    assert _one(nov, STATE_UNIT_ID, "persons").value == 826068


def test_a_broken_sum_is_refused():
    wb = read_workbook(JULY.read_bytes())
    bad = copy.deepcopy(wb)
    bad.localities[0].values["p_npa"] += 1  # PA + NPA no longer TOTAL
    with pytest.raises(ParseError, match="misses p"):
        check_sums(bad, "2025-07")
    bad = copy.deepcopy(wb)
    for col in ("p_npa", "p"):
        bad.localities[0].values[col] += 1  # a consistent row, but the Central subtotal no longer agrees
    with pytest.raises(ParseError, match="Central subtotal"):
        check_sums(bad, "2025-07")
    bad = copy.deepcopy(wb)
    bad.localities.pop()
    with pytest.raises(ParseError, match="131 localities"):
        check_sums(bad, "2025-07")


def test_the_statewide_shortfall_is_allowed_only_where_named():
    nov = read_workbook(NOV.read_bytes())
    check_sums(nov, "2025-11")
    with pytest.raises(ParseError):
        check_sums(nov, "2025-10")  # the same sheet under a month not named
    fixed = copy.deepcopy(nov)
    fixed.state.values["usd_npa"] += 100_000_000 * 100  # a corrected reissue
    with pytest.raises(ParseError):
        check_sums(fixed, "2025-11")


def test_month_lines():
    july, nov = read_workbook(JULY.read_bytes()), read_workbook(NOV.read_bytes())
    assert july.month_name == "July" and nov.month_name is None
    check_month(july, "2025-07")
    check_month(nov, "2025-11")
    with pytest.raises(ParseError, match="says"):
        check_month(july, "2025-08")
    with pytest.raises(ParseError, match="run date"):
        check_month(july, "2024-07")
    with pytest.raises(ParseError, match="no 'For the Month of:'"):
        check_month(nov, "2025-10")
    with pytest.raises(ParseError, match="review NO_MONTH_LINE"):
        check_month(july, "2025-11")


def test_crosswalk_refuses_what_census_does_not_know():
    names = {r.code: r.name for r in read_workbook(JULY.read_bytes()).localities}
    build_va_crosswalk(names, COUNTIES)
    with pytest.raises(CrosswalkError, match="Census file"):
        build_va_crosswalk({**names, "159": "NORTHERN NECK -Richmond County"}, COUNTIES)
    with pytest.raises(CrosswalkError, match="no row"):
        build_va_crosswalk({k: v for k, v in names.items() if k != "161"}, COUNTIES)  # Roanoke County carries Salem
    with pytest.raises(CrosswalkError, match="not a Virginia"):
        build_va_crosswalk({**names, "998": "Nowhere County"}, COUNTIES)


def _rec(path: str, date: str, sha: str) -> FetchRecord:
    return FetchRecord(source_id="va", url="u", fetched_at=date + "T00:00:00Z", fetch_date=date, path=path, sha256=sha, bytes=1, status=200,
                       content_type=None, etag=None, last_modified=None, stored=True, same_as=None, user_agent="t")


def test_archived_names_and_the_newest_copy():
    assert month_of_archived("2025-07_July_2025_Participation_Report.xls") == "2025-07"
    assert month_of_archived("20230509071219_January_2023_Report.xls") == "2023-01"
    with pytest.raises(ValueError):
        month_of_archived("wayback-cdx-va.json")
    with pytest.raises(ValueError):
        month_of_archived("wayback-cdx-va-110412Z.json")
    old = _rec("data/raw/va/2025-09-01/20250901235257_July_2025_Participation_Report.xls", "2025-09-01", "a")
    new = _rec("data/raw/va/2026-10-29/2025-07_July_2025_Participation_Report.xls", "2026-10-29", "a")
    other = _rec("data/raw/va/2024-02-18/20240218055406_July_2023_Participation_Report.xls", "2024-02-18", "b")
    newest, revised = newest_per_month([old, new, other])
    assert newest == {"2025-07": new, "2023-07": other} and revised == []
    _, revised = newest_per_month([old, _rec(new.path, new.fetch_date, "c")])
    assert revised == ["2025-07"]


def test_august_2026_issuance_is_null_and_marked():
    rows = _rows(AUG26, "2026-08")
    # Read by eye: "Central | Richmond City | 760 | 3902 14659 18561 | 5868 27186 33054 | 2238409 14102929 16341338"
    # and "Statewide | 68779 320371 389150 | 93863 657489 751352 | 30362245 325927189 356289434".
    assert _one(rows, "va:760", "households").value == 18561
    assert _one(rows, "va:760", "persons").value == 33054
    assert _one(rows, STATE_UNIT_ID, "households").value == 389150
    assert _one(rows, STATE_UNIT_ID, "persons").value == 751352
    # Richmond's printed $16,341,338 and the Statewide $356,289,434 are not the panel's.
    dollars = [r for r in rows if r.measure == "benefits_usd"]
    assert len(dollars) == 133
    assert all(r.value is None and "source_defect" in r.flags and "cents_rounded" not in r.flags for r in dollars)
    assert "state_total" in _one(rows, STATE_UNIT_ID, "benefits_usd").flags
    counts = [r for r in rows if r.measure != "benefits_usd"]
    assert len(counts) == 266 and all(r.value is not None and "source_defect" not in r.flags for r in counts)


def test_a_month_without_the_defect_keeps_its_dollars(july):
    s = _one(july, STATE_UNIT_ID, "benefits_usd")
    assert s.value is not None and "source_defect" not in s.flags


def test_the_named_month_printing_another_total_is_refused():
    aug = read_workbook(AUG26.read_bytes())
    assert check_issuance_defect(aug, "2026-08") is True
    assert check_issuance_defect(aug, "2026-07") is False  # a month not named is never a defect
    fixed = copy.deepcopy(aug)
    fixed.state.values["usd"] = 120_500_716 * 100  # a corrected reissue
    with pytest.raises(ParseError, match="review ISSUANCE_DEFECT"):
        check_issuance_defect(fixed, "2026-08")


def test_a_month_at_over_twice_or_under_half_the_one_before_is_refused():
    # July and September 2026 as the workbooks print them; August is the named defect and has no figure.
    check_issuance_run({"2026-07": 122_733_373, "2026-08": None, "2026-09": 119_557_136})
    with pytest.raises(ParseError, match="2026-08: Statewide issuance 356,289,434"):
        check_issuance_run({"2026-07": 122_733_373, "2026-08": 356_289_434, "2026-09": 119_557_136})
    with pytest.raises(ParseError, match="2026-09"):
        check_issuance_run({"2026-07": 122_733_373, "2026-08": None, "2026-09": 61_000_000})
    check_issuance_run({"2023-02": 251_596_215, "2023-03": 152_223_524})  # the end of emergency allotments, 0.605


def test_parse_files_runs_the_check_across_months(monkeypatch):
    import snap_panel.parse.va as va

    july, aug = JULY.read_bytes(), AUG26.read_bytes()
    files = [("2025-07", july, "2026-10-29", "x"), ("2026-08", aug, "2026-11-16", "y")]
    rows = parse_files(files, COUNTIES)
    assert _one([r for r in rows if r.month == "2026-08"], STATE_UNIT_ID, "benefits_usd").value is None
    # Unnamed, August's printed dollars reach the check and stop the parse.
    monkeypatch.setattr(va, "ISSUANCE_DEFECT", {})
    with pytest.raises(ParseError, match="add it to ISSUANCE_DEFECT"):
        parse_files(files, COUNTIES)
    assert ISSUANCE_DEFECT == {"2026-08": 35_628_943_400}


def test_a_negative_count_is_refused(monkeypatch):
    # An .xls cannot be written back here, so the cell is changed in the workbook as xlrd opened it.
    book = xlrd.open_workbook(file_contents=JULY.read_bytes())
    sheet = book.sheet_by_index(0)
    (r,) = [r for r in range(sheet.nrows) if sheet.cell_value(r, 1) == "Accomack County"]
    monkeypatch.setattr(va.xlrd, "open_workbook", lambda file_contents: book)
    printed = {row.name: row.values["hh_pa"] for row in read_workbook(b"").localities}["Accomack County"]
    sheet.put_cell(r, 3, xlrd.XL_CELL_NUMBER, -float(printed), None)
    with pytest.raises(ParseError, match=f"Accomack County HOUSEHOLDS .PA.: not a non-negative whole count: -{printed}"):
        read_workbook(b"")
