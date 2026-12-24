import datetime as dt
import io
import json
from pathlib import Path

import httpx
import openpyxl
import pytest

from snap_panel.crosswalk.wi import CrosswalkError, build_wi_crosswalk
from snap_panel.fetch.wi import INDEX_URL, check_workbook, discover_workbooks, fetch_wi
from snap_panel.crosswalk.counties import counties_for_state
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.wi import mover_excess, parse_archived, parse_workbook

FIX = Path(__file__).parent / "fixtures" / "wi"
COUNTIES = Path(__file__).parent / "fixtures" / "census" / "national_county2020_wi.txt"
INDEX = FIX / "index.html"
REC23 = FIX / "fs-recipients-cy23.xls"
BEN23 = FIX / "fs-benefits-cy23.xls"
REC24 = FIX / "fs-recipients-cy24.xls"
REC25 = FIX / "fs-recipients-cy25.xlsx"
ASG25 = FIX / "fs-assistance-cy25.xlsx"
BEN25 = FIX / "fs-benefits-cy25.xlsx"
REC26 = FIX / "fs-recipients-cy26.xlsx"
ASG26 = FIX / "fs-assistance-cy26.xlsx"
BEN26 = FIX / "fs-benefits-cy26.xlsx"


def _meta(path: Path) -> dict:
    return json.loads(path.with_suffix(".json").read_text())


def _parse(path: Path):
    m = _meta(path)
    return parse_archived(path, vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


def _edited(path: Path, edits: dict[str, object], delete_rows: tuple[int, ...] = ()) -> bytes:
    """The xlsx fixture with {cell: value} applied and the given rows deleted (highest first)."""
    wb = openpyxl.load_workbook(path, data_only=True)  # the benefits State Total is a formula; keep its cached value
    ws = wb.worksheets[0]
    for cell, value in edits.items():
        ws[cell] = value
    for r in sorted(delete_rows, reverse=True):
        ws.delete_rows(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _recipients(data: bytes, year: int = 2025):
    return parse_workbook(data, series="recipients", year=year, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def _one(rows, unit, month, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


@pytest.fixture(scope="module")
def rec25():
    return _parse(REC25)


@pytest.fixture(scope="module")
def rec26():
    return _parse(REC26)


def test_july_2025_persons(rec25):
    # fs-recipients-cy25.xlsx, sheet fs-recipients-cy2025, column H is July 2025:
    # H6 Adams 3385, H50 Ozaukee 3077, H75 Winnebago 17013, H77 Menominee 1987,
    # H78 Red Cliff 310, H86 State Total* 674250.
    assert _one(rec25, "wi:55001", "2025-07", "persons").value == 3385
    assert _one(rec25, "wi:55089", "2025-07", "persons").value == 3077
    assert _one(rec25, "wi:55139", "2025-07", "persons").value == 17013
    assert _one(rec25, "wi:55078", "2025-07", "persons").value == 1987
    assert _one(rec25, "wi:tribe-red-cliff", "2025-07", "persons").value == 310
    state = _one(rec25, "wi:state", "2025-07", "persons")
    assert state.value == 674250 and state.flags == ("state_total",) and state.county_fips is None
    assert state.source_unit_name == "State Total*"


def test_july_2025_households_and_benefits():
    # fs-assistance-cy25.xlsx H6 Adams 1989, H50 Ozaukee 1835, H86 State Total* 361464.
    h = _parse(ASG25)
    assert _one(h, "wi:55001", "2025-07", "households").value == 1989
    assert _one(h, "wi:55089", "2025-07", "households").value == 1835
    assert _one(h, "wi:state", "2025-07", "households").value == 361464
    # fs-benefits-cy25.xlsx: H6 Adams 510717, E6 539896.33 (April), F6 533069.42 (May),
    # H85 Lac Courte Oreilles 113239.6, H86 State Total 109818242.69.
    b = _parse(BEN25)
    assert _one(b, "wi:55001", "2025-07", "benefits_usd").value == 510717
    assert _one(b, "wi:55001", "2025-04", "benefits_usd").value == 539896  # .33 down
    assert _one(b, "wi:55001", "2025-05", "benefits_usd").value == 533069  # .42 down
    assert _one(b, "wi:tribe-lac-courte-oreilles", "2025-07", "benefits_usd").value == 113240  # .6 up
    state = _one(b, "wi:state", "2025-07", "benefits_usd")
    assert state.value == 109818243 and state.source_unit_name == "State Total"


def test_old_xls_file():
    # fs-recipients-cy23.xls (OLE2 .xls): B6 Adams 3537 (January 2023), B76 Wood 10308,
    # B85 Lac Courte Oreilles 792, B86 State Total* 717288, H86 701488 (July 2023).
    rows = _parse(REC23)
    assert _one(rows, "wi:55001", "2023-01", "persons").value == 3537
    assert _one(rows, "wi:55141", "2023-01", "persons").value == 10308
    assert _one(rows, "wi:tribe-lac-courte-oreilles", "2023-01", "persons").value == 792
    assert _one(rows, "wi:state", "2023-01", "persons").value == 717288
    assert _one(rows, "wi:state", "2023-07", "persons").value == 701488
    assert {r.month for r in rows} == {f"2023-{m:02d}" for m in range(1, 13)}


def test_old_xls_benefits_cents_and_float_noise():
    # fs-benefits-cy23.xls: J6 Adams 482463.39 (September 2023); B86 State Total is
    # printed 193217213.38000003 for January 2023.
    rows = _parse(BEN23)
    assert _one(rows, "wi:55001", "2023-09", "benefits_usd").value == 482463
    assert _one(rows, "wi:state", "2023-01", "benefits_usd").value == 193217213


def test_xls_name_holding_xlsx_bytes():
    # fs-recipients-cy24.xls is named .xls but is an .xlsx package. B6 Adams 3408,
    # B77 Menominee 2136, B86 State Total* 705347 (January 2024).
    assert REC24.read_bytes()[:2] == b"PK"
    rows = _parse(REC24)
    assert _one(rows, "wi:55001", "2024-01", "persons").value == 3408
    assert _one(rows, "wi:55078", "2024-01", "persons").value == 2136
    assert _one(rows, "wi:state", "2024-01", "persons").value == 705347


def test_unpublished_months_have_no_rows(rec26):
    # fs-recipients-cy26.xlsx: columns J (September 2026) is the last with values;
    # K, L, M (October to December) are empty in every row.
    assert sorted({r.month for r in rec26}) == [f"2026-{m:02d}" for m in range(1, 10)]
    assert all(r.value is not None for r in rec26)
    for m in (ASG26, BEN26):
        assert sorted({r.month for r in _parse(m)}) == [f"2026-{n:02d}" for n in range(1, 10)]


def test_august_2026_jump_is_in_the_file(rec26):
    # fs-recipients-cy26.xlsx row 86 State Total*: H 652645 (July), I 674442 (August), J 647734 (September).
    # Adams: H6 3191, I6 3368. Menominee: I77 1964.
    assert [_one(rec26, "wi:state", f"2026-{m:02d}", "persons").value for m in (7, 8, 9)] == [652645, 674442, 647734]
    assert _one(rec26, "wi:55001", "2026-07", "persons").value == 3191
    assert _one(rec26, "wi:55001", "2026-08", "persons").value == 3368
    assert _one(rec26, "wi:55078", "2026-08", "persons").value == 1964
    # fs-assistance-cy26.xlsx I86 361804 (August), against 353604 (July).
    h = _parse(ASG26)
    assert _one(h, "wi:state", "2026-08", "households").value == 361804
    assert _one(h, "wi:state", "2026-07", "households").value == 353604


def test_august_2026_rows_are_flagged_unexplained(rec26):
    # Decided 2026-10-12: every August 2026 row, in every file, and no other month.
    assert _one(rec26, "wi:55001", "2026-08", "persons").flags == ("unexplained_spike",)
    assert _one(rec26, "wi:tribe-red-cliff", "2026-08", "persons").flags == ("unexplained_spike",)
    assert _one(rec26, "wi:state", "2026-08", "persons").flags == ("state_total", "unexplained_spike")
    assert {r.month for r in rec26 if "unexplained_spike" in r.flags} == {"2026-08"}
    assert _one(rec26, "wi:55001", "2026-07", "persons").flags == () and _one(rec26, "wi:55001", "2026-09", "persons").flags == ()
    for path, measure in ((ASG26, "households"), (BEN26, "benefits_usd")):
        rows = _parse(path)
        assert _one(rows, "wi:55001", "2026-08", measure).flags == ("unexplained_spike",)
        assert _one(rows, "wi:state", "2026-08", measure).flags == ("state_total", "unexplained_spike")


def test_mover_excess(rec25, rec26):
    # Sum of the 80 unit cells in column H of fs-recipients-cy25.xlsx is 674463 against H86 674250;
    # in column I of fs-recipients-cy26.xlsx it is 682097 against I86 674442 (docs/sources/wi.md section 3).
    assert mover_excess(rec25)[("2025-07", "persons")] == (674463, 674250)
    assert mover_excess(rec26)[("2026-08", "persons")] == (682097, 674442)


def test_units_and_geography(rec25):
    units = {(r.source_unit_id, r.source_unit_name, r.county_fips) for r in rec25}
    assert len(units) == 81  # 80 units and the state
    tribes = {u for u in units if u[0].startswith("wi:tribe-")}
    assert len(tribes) == 8 and all(u[2] is None for u in tribes)
    census = {c.county_fips for c in counties_for_state("55", COUNTIES).values()}
    assert len(census) == 72
    assert {u[2] for u in units if u[2]} == census
    # DHS prints St.Croix with no space.
    assert ("wi:55109", "St.Croix", "55109") in units
    # Menominee is a tribal unit that is also Menominee County.
    assert ("wi:55078", "Menominee", "55078") in units
    check_unique(rec25)


def test_crosswalk_lists_tribes_without_allocating():
    cw = build_wi_crosswalk(COUNTIES)
    assert len(cw) == 80
    assert cw["Menominee"].county_fips == "55078" and cw["Menominee"].kind == "tribe"
    assert cw["St.Croix"].county_fips == "55109"
    oneida = cw["Oneida Nation"]
    assert oneida.county_fips is None and oneida.member_county_fips == ("55009", "55087")  # Brown, Outagamie
    assert cw["Red Cliff"].member_county_fips == ()


def test_crosswalk_needs_menominee_county(tmp_path):
    lines = COUNTIES.read_text().splitlines()
    short = tmp_path / "wi.txt"
    short.write_text("\n".join(l for l in lines if "|Menominee County|" not in l) + "\n")
    with pytest.raises(CrosswalkError, match="Menominee"):
        build_wi_crosswalk(short)


def test_county_list_that_differs_from_census_is_refused(tmp_path):
    # A Census list without Wood County: the Wood row in the workbook is then not a Wisconsin county.
    lines = COUNTIES.read_text().splitlines()
    short = tmp_path / "wi.txt"
    short.write_text("\n".join(l for l in lines if "|Wood County|" not in l) + "\n")
    with pytest.raises(ParseError, match="unknown \\['Wood'\\]"):
        parse_workbook(REC25.read_bytes(), series="recipients", year=2025, vintage="x", raw_sha256="x", county_codes_path=short)


def test_month_header_moved_is_refused():
    # H5 is the July 2025 header; make it August.
    with pytest.raises(ParseError, match=r"month column H is datetime.datetime\(2025, 8, 1.*expected 2025-07-01"):
        _recipients(_edited(REC25, {"H5": dt.datetime(2025, 8, 1)}))


def test_unknown_unit_name_is_refused():
    with pytest.raises(ParseError, match="Sokaogon"):
        _recipients(_edited(REC25, {"A83": "Sokaogon"}))


def test_missing_unit_row_is_refused():
    with pytest.raises(ParseError, match="expected 80 units"):
        _recipients(_edited(REC25, {}, delete_rows=(60,)))


def test_non_integer_count_is_refused():
    with pytest.raises(ParseError, match=r"H6 Adams 2025-07.*3385.5"):
        _recipients(_edited(REC25, {"H6": 3385.5}))


def test_text_in_a_count_cell_is_refused():
    with pytest.raises(ParseError, match=r"H6 Adams.*not a count"):
        _recipients(_edited(REC25, {"H6": "3385"}))


def test_empty_cell_in_published_month_is_refused_not_zeroed():
    with pytest.raises(ParseError, match=r"H6 Adams 2025-07: empty cell"):
        _recipients(_edited(REC25, {"H6": None}))


def test_values_after_an_unpublished_month_are_refused():
    # J is September 2026; empty September then a full October column would be a gap.
    edits = {f"J{r}": None for r in range(6, 87)}
    edits.update({f"K{r}": 1 for r in range(6, 87)})
    with pytest.raises(ParseError, match="after an unpublished month"):
        _recipients(_edited(REC26, edits), year=2026)


def test_unit_sum_below_unduplicated_total_is_refused():
    with pytest.raises(ParseError, match="below the unduplicated State Total"):
        _recipients(_edited(REC25, {"H86": 700000}))


def test_a_row_after_the_state_total_is_refused():
    # Row 86 is State Total*; the footnotes under it start with an asterisk and fill column A only.
    after = max(r for r in range(86, 100) if openpyxl.load_workbook(REC25).worksheets[0].cell(r, 1).value) + 1
    assert _recipients(_edited(REC25, {f"A{after}": "* a second footnote"}))
    for edits in ({f"A{after}": "Forest County Potawatomi"}, {f"A{after}": "* a footnote", f"H{after}": 12}):
        with pytest.raises(ParseError, match=f"row {after}: unexpected content after the State Total row"):
            _recipients(_edited(REC25, edits))


def test_benefit_cell_not_in_cents_is_refused():
    with pytest.raises(ParseError, match=r"H6 Adams.*not an amount in dollars and cents"):
        parse_workbook(_edited(BEN25, {"H6": 510717.123}), series="benefits", year=2025, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_wrong_title_or_filename_is_refused():
    with pytest.raises(ParseError, match="title rows"):
        _recipients(_edited(REC25, {"A3": "ASSISTANCE GROUPS"}))
    with pytest.raises(ParseError, match="not a DHS FoodShare workbook name"):
        parse_archived(FIX / "index.html", vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="neither an .xlsx nor an .xls"):
        _recipients(b"<html>blocked</html>")


def test_changed_ytd_header_is_refused():
    with pytest.raises(ParseError, match="columns after the months changed"):
        _recipients(_edited(REC25, {"N5": "Calendar YTD Total 2025"}))


def test_discover_workbooks_from_index():
    found = discover_workbooks(INDEX.read_text(encoding="utf-8", errors="replace"))
    assert sorted({y for y, _ in found}) == [2023, 2024, 2025, 2026]
    assert len(found) == 12
    assert found[(2023, "recipients")] == "https://www.dhs.wisconsin.gov/foodshare/fs-recipients-cy23.xls"
    assert found[(2026, "benefits")] == "https://www.dhs.wisconsin.gov/foodshare/fs-benefits-cy26.xlsx"


def test_discover_refuses_a_missing_series():
    page = INDEX.read_text(encoding="utf-8", errors="replace").replace("fs-benefits-cy25.xlsx", "fs-benefit-cy25.xlsx")
    with pytest.raises(RuntimeError, match="no benefits workbook for 2025"):
        discover_workbooks(page)


def test_discover_refuses_two_files_for_one_series_and_year():
    page = INDEX.read_text(encoding="utf-8", errors="replace")
    old = "fs-recipients-cy24.xls"
    link = next(l for l in page.split('"') if l.endswith(old))
    assert discover_workbooks(page + f'<a href="{link}">again</a>') == discover_workbooks(page)
    with pytest.raises(RuntimeError, match="links recipients 2024 to two files: .*cy24.xls and .*cy24.xlsx"):
        discover_workbooks(page + f'<a href="{link}x">again</a>')


def test_fetch_archives_index_and_workbooks(tmp_path):
    raw = tmp_path / "data" / "raw"

    def handler(req):
        url = str(req.url)
        if url == INDEX_URL:
            return httpx.Response(200, content=INDEX.read_bytes())
        return httpx.Response(200, content=REC25.read_bytes() + url.encode())

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
    # The fake xlsx has trailing bytes after the zip; only the magic and workbook.xml are checked.
    recs = fetch_wi(raw_dir=raw, fetch_date=dt.date(2026, 10, 7), client=client, pause=0)
    names = [Path(r.path).name for r in recs]
    assert names[0] == "index.html" and len(names) == 13
    assert names[1:4] == ["fs-assistance-cy23.xls", "fs-benefits-cy23.xls", "fs-recipients-cy23.xls"]
    assert recs[-1].url == _meta(REC26)["url"]


def test_check_workbook_refuses_html_and_accepts_both_formats():
    check_workbook(REC23.read_bytes())
    check_workbook(REC25.read_bytes())
    with pytest.raises(RuntimeError, match="not an Excel workbook"):
        check_workbook(b"<html>blocked</html>")


def test_a_negative_count_is_refused():
    with pytest.raises(ParseError, match="H6 Adams 2025-07: negative count -3385"):
        _recipients(_edited(REC25, {"H6": -3385}))
