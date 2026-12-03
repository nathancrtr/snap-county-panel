import datetime as dt
import io
import json
import zipfile
from pathlib import Path

import httpx
import pytest

from snap_panel.fetch.fns import FNS_PAGE_URL, discover_links, fetch_fns, page_updated
from snap_panel.parse.fns_state_monthly import (
    ParseError,
    apply_month_status,
    latest_month_workbooks,
    merge_month_status,
    month_status,
    parse_workbook,
    parse_zip,
    to_dataframe,
)

FIXTURES = Path(__file__).parent / "fixtures" / "fns"
PAGE = Path(__file__).parents[1] / "data" / "raw" / "fns_data_page" / "2026-10-02" / "index.html"


@pytest.fixture(scope="module")
def fy26_rows():
    meta = json.loads((FIXTURES / "FY26.json").read_text())
    return parse_workbook((FIXTURES / "FY26.xlsx").read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["zip_sha256"])


def _lookup(rows, name, month, measure):
    hits = [r for r in rows if r.name == name and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def test_known_cells(fy26_rows):
    # Values read by eye from the archived workbook on 2026-10-02.
    assert _lookup(fy26_rows, "Connecticut", "2025-10", "persons").value == 348163
    assert _lookup(fy26_rows, "Connecticut", "2025-10", "households").value == 209322
    assert _lookup(fy26_rows, "Connecticut", "2025-10", "benefits_usd").value == 69408736
    assert _lookup(fy26_rows, "US Summary", "2026-06", "persons").value == 36352716


def test_shape_and_keys(fy26_rows):
    assert {r.fiscal_year for r in fy26_rows} == {2026}
    assert {r.month for r in fy26_rows} == {f"2025-{m:02d}" for m in (10, 11, 12)} | {f"2026-{m:02d}" for m in range(1, 10)}
    states = {r.name for r in fy26_rows if r.level == "state"}
    assert len(states) == 51
    assert _lookup(fy26_rows, "Ohio", "2026-05", "persons").state_fips == "39"
    assert _lookup(fy26_rows, "NERO", "2026-05", "persons").state_fips is None
    assert _lookup(fy26_rows, "NERO", "2026-05", "persons").level == "region"
    assert _lookup(fy26_rows, "Puerto Rico", "2026-05", "persons").level == "territory"
    assert all(r.data_as_of == "2026-09-11" for r in fy26_rows)  # F1 is a date cell in this file


def _with_as_of(cells: dict[str, object]) -> bytes:
    """The FY26 fixture with F1 of the named sheets set to the given cells."""
    import openpyxl

    wb = openpyxl.load_workbook(FIXTURES / "FY26.xlsx")
    for sheet, cell in cells.items():
        wb[sheet]["F1"] = cell
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_as_of_printed_as_text_is_read():
    # FNA's zip archived 2026-12-03 prints F1 of every FY23-FY26 sheet as the text "11/13/2026",
    # read by eye; its FY20-FY22 sheets keep a date cell, 2024-03-08.
    data = _with_as_of({ws: "11/13/2026" for ws in ("NERO", "MARO", "SERO", "MWRO", "SWRO", "MPRO", "WRO", "US Summary")})
    rows = parse_workbook(data, vintage="2026-12-03", raw_sha256="x")
    assert {r.data_as_of for r in rows} == {"2026-11-13"}


@pytest.mark.parametrize("cell", ["11/13/26", "2026-11-13", "11-13-2026", "November 13, 2026", "13/11/2026", None])
def test_an_as_of_cell_of_another_shape_is_refused(cell):
    # A two-digit year, another order or separator, an impossible date, or a blank: a null as-of
    # date drops out of the page's maximum and leaves an older workbook's date in the footer.
    with pytest.raises(ParseError, match=r"MPRO: data-as-of cell F1 is not a date"):
        parse_workbook(_with_as_of({"MPRO": cell}), vintage="2026-12-03", raw_sha256="x")


def test_unreported_months_are_null_and_flagged(fy26_rows):
    r = _lookup(fy26_rows, "Ohio", "2026-08", "persons")
    assert r.value is None and r.flags == ("not_reported",)
    r = _lookup(fy26_rows, "Ohio", "2026-06", "persons")
    assert r.value is not None and r.flags == ()


def test_total_rows_dropped(fy26_rows):
    assert not any(r.month == "Total" for r in fy26_rows)


def test_state_sum_matches_national(fy26_rows):
    # American Samoa, CNMI and Puerto Rico get block grants, so their cells are "--".
    for measure in ("persons", "households", "benefits_usd"):
        reported = [r for r in fy26_rows if r.level in ("state", "territory") and r.month == "2026-06" and r.measure == measure]
        assert {r.name for r in reported if r.value is None} == {"American Samoa", "Commonwealth of Northern Mariana Islands", "Puerto Rico"}
        parts = sum(r.value for r in reported if r.value is not None)
        assert parts == _lookup(fy26_rows, "US Summary", "2026-06", measure).value


def test_named_defect_cells_are_null_and_flagged(fy26_rows):
    # North Dakota, October 2025, read by eye in the workbook (MPRO): 3,273 households and 7,130
    # persons beside 27,446 and 54,616 in November. This file (2026-10-02) also prints the
    # month's benefits low, $1,018,891; FNA's file of 2026-10-23 corrects them to $9,994,701 and
    # leaves the two counts, so only the counts are named.
    for measure in ("persons", "households"):
        r = _lookup(fy26_rows, "North Dakota", "2025-10", measure)
        assert r.value is None and r.flags == ("source_defect",)
    assert _lookup(fy26_rows, "North Dakota", "2025-11", "persons").value == 54616
    assert _lookup(fy26_rows, "North Dakota", "2025-10", "benefits_usd").value == 1018891


def test_a_named_defect_cell_printing_another_value_is_refused():
    # FNA correcting the cell must stop the parse, so the entry is checked and removed.
    import openpyxl

    wb = openpyxl.load_workbook(FIXTURES / "FY26.xlsx")
    ws = wb["MPRO"]
    nd = next(i for i in range(1, ws.max_row + 1) if ws.cell(i, 1).value == "North Dakota")
    assert ws.cell(nd + 1, 1).value == "Oct 2025" and ws.cell(nd + 1, 3).value == 7130
    ws.cell(nd + 1, 3).value = 54000
    buf = io.BytesIO()
    wb.save(buf)
    with pytest.raises(ParseError, match=r"North Dakota 2025-10 persons prints 54000, not the 7130"):
        parse_workbook(buf.getvalue(), vintage="2026-10-02", raw_sha256="x")


def test_unknown_block_name_rejected(fy26_rows):
    import openpyxl

    wb = openpyxl.load_workbook(FIXTURES / "FY26.xlsx")
    ws = wb["NERO"]
    ws["A8"] = "Atlantis"
    buf = io.BytesIO()
    wb.save(buf)
    with pytest.raises(ParseError, match="Atlantis"):
        parse_workbook(buf.getvalue(), vintage="2026-10-02", raw_sha256="x")


def test_a_block_missing_a_month_row_is_refused():
    # Connecticut's October 2025 row (NERO) deleted: 2,301 rows instead of 2,304 must be an error.
    import openpyxl

    wb = openpyxl.load_workbook(FIXTURES / "FY26.xlsx")
    ws = wb["NERO"]
    target = next(i for i in range(1, ws.max_row + 1) if ws.cell(i, 1).value == "Connecticut")
    assert str(ws.cell(target + 1, 1).value).startswith("Oct")
    ws.delete_rows(target + 1)
    buf = io.BytesIO()
    wb.save(buf)
    with pytest.raises(ParseError, match=r"NERO: Connecticut lacks \['2025-10'\]"):
        parse_workbook(buf.getvalue(), vintage="2026-10-02", raw_sha256="x")


def test_a_block_with_an_extra_month_row_is_the_one_named():
    # Comparing each block to the union would make every other block the accused.
    import openpyxl

    wb = openpyxl.load_workbook(FIXTURES / "FY26.xlsx")
    ws = wb["NERO"]
    target = next(i for i in range(1, ws.max_row + 1) if ws.cell(i, 1).value == "Connecticut")
    assert str(ws.cell(target + 1, 1).value).startswith("Oct")
    ws.insert_rows(target + 1)
    ws.cell(target + 1, 1).value = "Oct 2026"
    for c in (2, 3, 4):
        ws.cell(target + 1, c).value = 1
    buf = io.BytesIO()
    wb.save(buf)
    with pytest.raises(ParseError, match=r"NERO: Connecticut has extra \['2026-10'\]"):
        parse_workbook(buf.getvalue(), vintage="2026-10-02", raw_sha256="x")


def test_parse_zip_checks_fy_against_filename(tmp_path):
    z = tmp_path / "fns.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("FY25.xlsx", (FIXTURES / "FY26.xlsx").read_bytes())
    with pytest.raises(ParseError, match="fiscal year"):
        parse_zip(z, vintage="2026-10-02", raw_sha256="x")


def test_dataframe_schema(fy26_rows):
    df = to_dataframe(fy26_rows)
    assert df.height == len(fy26_rows)
    assert df.columns[:4] == ["state_fips", "name", "level", "region"]
    assert df["value"].null_count() > 0


@pytest.mark.skipif(not PAGE.exists(), reason="archived FNA page not present")
def test_discover_links_on_archived_page():
    html = PAGE.read_text(errors="replace")
    links = discover_links(html)
    assert len(links["fns_state_monthly"]) == 1
    assert len(links["fns_state_latest_month"]) == 3
    assert len(links["fns_county_biannual"]) == 1
    assert all(u.startswith("https://www.fna.usda.gov/") for v in links.values() for u in v)
    assert page_updated(html) == "September 18, 2026"


def test_fetch_fns_end_to_end_with_mock(tmp_path):
    raw = tmp_path / "data" / "raw"
    html = (
        '<a href="/sites/default/files/resource-files/snap-zip-fy69tocurrent-9.zip">zip</a>'
        '<a href="/sites/default/files/resource-files/snap-persons-9.xlsx">p</a>'
        '<a href="/sites/default/files/resource-files/snap-households-9.xlsx">h</a>'
        '<a href="/sites/default/files/resource-files/snap-benefits-9.xlsx">b</a>'
        '<a href="/sites/default/files/resource-files/snap-zip-fns388a-2.zip">c</a>'
    )

    def handler(req):
        if str(req.url) == FNS_PAGE_URL:
            return httpx.Response(200, text=html)
        # The archiver checks a linked zip or workbook is one before storing it.
        return httpx.Response(200, content=b"PK\x03\x04" + req.url.path.encode())

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
    recs = fetch_fns(raw_dir=raw, fetch_date=dt.date(2026, 10, 2), client=client)
    assert [r.source_id for r in recs] == ["fns_data_page", "fns_state_monthly", "fns_state_latest_month", "fns_state_latest_month", "fns_state_latest_month", "fns_county_biannual"]
    assert (raw / "fns_data_page" / "2026-10-02" / "index.html").read_text() == html


def test_fetch_fns_fails_loudly_when_links_vanish(tmp_path):
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text="<html></html>")))
    with pytest.raises(RuntimeError, match="layout changed"):
        fetch_fns(raw_dir=tmp_path / "data" / "raw", client=client)


LATEST = FIXTURES / "latest-month-2026-10-23"


def _status_workbook(header: list) -> bytes:
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["SUPPLEMENTAL NUTRITION ASSISTANCE PROGRAM:  NUMBER OF PERSONS PARTICIPATING"])
    ws.append(["(Data as of October 9, 2026)"])
    ws.append(header)
    ws.append(["Alabama", 1, 2, 3])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_month_status_read_from_the_three_latest_month_workbooks():
    # Read by eye from row 3 of each archived workbook (latest-month.json):
    # "July 2025", "June 2026 Preliminary", "July 2026 Initial".
    expected = {"2026-06": "fns_preliminary", "2026-07": "fns_initial"}
    statuses = [month_status((LATEST / name).read_bytes(), where=name) for name in ("snap-persons-10.xlsx", "snap-households-10.xlsx", "snap-benefits-10.xlsx")]
    assert statuses == [expected] * 3
    assert merge_month_status(statuses) == expected


def test_month_status_refuses_a_changed_layout():
    with pytest.raises(ParseError, match="State / Territory"):
        month_status(_status_workbook(["Jurisdiction", "July 2025", "June 2026\nPreliminary"]))
    with pytest.raises(ParseError, match="no month column"):
        month_status(_status_workbook(["State / Territory", "July 2025", "June 2026", "July 2026"]))
    with pytest.raises(ParseError, match="unknown month"):
        month_status(_status_workbook(["State / Territory", "July 2025", "Juin 2026\nPreliminary"]))


def test_merge_month_status_requires_agreement():
    with pytest.raises(ParseError, match="disagree on 2026-07"):
        merge_month_status([{"2026-07": "fns_initial"}, {"2026-07": "fns_preliminary"}])


def test_merge_month_status_requires_the_same_months():
    # No conflict, but the benefits workbook marks no initial month: refused, not merged to the union.
    with pytest.raises(ParseError, match="mark different months"):
        merge_month_status([{"2026-06": "fns_preliminary", "2026-07": "fns_initial"}, {"2026-06": "fns_preliminary"}])


def test_month_status_header_allows_any_whitespace():
    # A header wrapped between the month and the year, or with a doubled space, is the same header.
    assert month_status(_status_workbook(["State / Territory", "July 2025", "June\n2026\nPreliminary", "July  2026 Initial"])) == {
        "2026-06": "fns_preliminary", "2026-07": "fns_initial"}


def test_latest_month_workbooks_needs_one_of_each_kind():
    paths = ["d/snap-persons-10.xlsx", "d/snap-households-10.xlsx", "d/snap-benefits-10.xlsx"]
    assert latest_month_workbooks(paths) == {"persons": paths[0], "households": paths[1], "benefits": paths[2]}
    with pytest.raises(ParseError, match=r"missing \['benefits'\]"):
        latest_month_workbooks(paths[:2])
    with pytest.raises(ParseError, match=r"more than one \['persons'\]"):
        latest_month_workbooks(paths + ["d/snap-persons-9.xlsx"])
    with pytest.raises(ParseError, match="not a latest-month workbook"):
        latest_month_workbooks(paths + ["d/snap-zip-fy69tocurrent-10.zip"])


def test_apply_month_status_flags_reported_rows_only(fy26_rows):
    # The FY26 fixture is the 2026-10-02 zip, in which July 2026 is "--".
    flagged = apply_month_status(fy26_rows, {"2026-06": "fns_preliminary", "2026-07": "fns_initial"})
    june = [r for r in flagged if r.month == "2026-06" and r.name == "Connecticut"]
    assert june and all(r.flags == ("fns_preliminary",) for r in june)
    july = [r for r in flagged if r.month == "2026-07" and r.name == "Connecticut"]
    assert july and all(r.flags == ("not_reported",) for r in july)  # a null cannot be preliminary
    may = [r for r in flagged if r.month == "2026-05" and r.name == "Connecticut"]
    assert may and all(r.flags == () for r in may)
    assert len(flagged) == len(fy26_rows)
