import json
import re
import zlib
from pathlib import Path

import pytest

from snap_panel.fetch.sc import archive_filename, discover_reports
from snap_panel.parse import sc
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.sc import STATE_UNIT_ID, parse_pdf

FIX = Path(__file__).parent / "fixtures"
SC_PDF = FIX / "sc" / "2025-11_november-2025-snap-tab13.pdf"
SC_INDEX = FIX / "sc" / "index.html"
COUNTIES = FIX / "census" / "national_county2020_sc.txt"


def _parse(data: bytes, **kw):
    return parse_pdf(data, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, **kw)


@pytest.fixture(scope="module")
def rows():
    meta = json.loads(SC_PDF.with_suffix(".json").read_text())
    return parse_pdf(SC_PDF.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], county_codes_path=COUNTIES, expected_month="2025-11")


def _one(rows, unit, measure, month="2025-11"):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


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


def test_known_cells(rows):
    # Read by eye from the rendered fixture PDF (November 2025), page 1, not from the parser.
    # State Total row, Current Month columns:
    assert _one(rows, STATE_UNIT_ID, "households").value == 255990
    assert _one(rows, STATE_UNIT_ID, "persons").value == 533298
    assert _one(rows, STATE_UNIT_ID, "benefits_usd").value == 101301417
    # State Total row, fiscal-year columns (Monthly Average Households; Total Benefits):
    assert _one(rows, STATE_UNIT_ID, "households_fytd_avg").value == 264830
    assert _one(rows, STATE_UNIT_ID, "benefits_usd_fytd").value == 531283848
    # Richland row: Persons 47,280, Benefits $9,255,188.
    assert _one(rows, "sc:45079", "persons").value == 47280
    assert _one(rows, "sc:45079", "benefits_usd").value == 9255188
    # McCormick row: Households 577, fiscal-year Monthly Average Persons 1,028.
    assert _one(rows, "sc:45065", "households").value == 577
    assert _one(rows, "sc:45065", "persons_fytd_avg").value == 1028
    # Williamsburg, the last-but-one row and absent from the stray second page: Benefits $1,105,448.
    assert _one(rows, "sc:45089", "benefits_usd").value == 1105448
    # York, the last row: Persons 19,104.
    assert _one(rows, "sc:45091", "persons").value == 19104


def test_month_and_units(rows):
    assert {r.month for r in rows} == {"2025-11"}
    units = {r.source_unit_id for r in rows}
    assert len(units) == 47
    counties = {r.county_fips for r in rows if r.source_unit_id != STATE_UNIT_ID}
    assert len(counties) == 46 and all(c.startswith("45") and len(c) == 5 for c in counties)
    assert len(rows) == 47 * 6
    check_unique(rows)


def test_state_total_is_its_own_unit(rows):
    st = [r for r in rows if r.source_unit_id == STATE_UNIT_ID]
    assert len(st) == 6
    assert all(r.county_fips is None and r.source_unit_name == "State Total" and r.state_fips == "45" for r in st)
    # County sums equal the state row in this issue, so no component_mismatch.
    assert all(r.flags == ("state_total",) for r in st)
    county_persons = sum(r.value for r in rows if r.measure == "persons" and r.source_unit_id != STATE_UNIT_ID)
    assert county_persons == 533298


def test_county_names_and_fips(rows):
    assert _one(rows, "sc:45001", "persons").source_unit_name == "Abbeville"
    assert _one(rows, "sc:45001", "persons").county_fips == "45001"
    assert all(r.flags == () for r in rows if r.source_unit_id != STATE_UNIT_ID)


def test_mangled_column_header_rejected():
    data = SC_PDF.read_bytes()
    # The rewrite itself must not break the file: an identity edit still parses.
    assert len(_parse(_mangle(data, b"(o)4(lds)", b"(o)4(lds)"))) == 47 * 6
    bad = _mangle(data, b"(o)4(lds)", b"(o)4(ldz)")  # first Households heading -> Householdz
    with pytest.raises(ParseError, match="column header"):
        _parse(bad)


def test_title_month_must_agree_with_fiscal_year():
    # NOVEMBER 2025 -> NOVEMBER 2024, which is not in "Fiscal Year (July 2025 to Date)".
    bad = _mangle(SC_PDF.read_bytes(), b"(R 2)5(0)5(2)5(5)", b"(R 2)5(0)5(2)5(4)")
    with pytest.raises(ParseError, match="fiscal year"):
        _parse(bad)


def test_month_must_agree_with_index_label():
    with pytest.raises(ParseError, match="labeled 2025-10"):
        _parse(SC_PDF.read_bytes(), expected_month="2025-10")


def test_unknown_county_rejected():
    bad = _mangle(SC_PDF.read_bytes(), b"(il)-4(le)", b"(il)-4(lx)")  # Abbeville -> Abbevillx
    with pytest.raises(ParseError, match="not a South Carolina county"):
        _parse(bad)


def test_blank_cell_is_null_and_flagged():
    # Blank Abbeville's Persons (2,925). Edgefield also has 2,925 persons and must keep it.
    bad = _mangle(SC_PDF.read_bytes(), b"[(2)5(,92)8(5)] TJ", b"[( )5(   )8( )] TJ")
    rows = _parse(bad)
    r = _one(rows, "sc:45001", "persons")
    assert r.value is None and r.flags == ("suppressed",)
    assert _one(rows, "sc:45037", "persons").value == 2925
    # The state row no longer equals the county sum.
    assert "component_mismatch" in _one(rows, STATE_UNIT_ID, "persons").flags


def test_discover_reports_from_archived_index():
    reports = discover_reports(SC_INDEX.read_text(encoding="utf-8"))
    assert list(reports)[0] == "2025-01" and list(reports)[-1] == "2026-08"
    assert len(reports) == 20
    assert reports["2026-07"] == "https://dss.sc.gov/media/d4oljpn0/july-2026-snap-tab13.pdf"
    # Linked as 02/2025 with a multi-line title attribute and a name with no year.
    assert reports["2025-02"] == "https://dss.sc.gov/media/3rpbwdm1/febtab13.pdf"
    # Titled 12/2026 on the page; the link text 12/2025 is what counts.
    assert reports["2025-12"] == "https://dss.sc.gov/media/r3md5lzq/december-2025-snap-tab13.pdf"
    assert archive_filename("2025-02", reports["2025-02"]) == "2025-02_febtab13.pdf"


def test_a_county_row_left_out_or_repeated_rejected(monkeypatch):
    read = sc._lines

    def aiken(line) -> bool:
        return line[0]["text"] == "Aiken"

    with monkeypatch.context() as m:
        m.setattr(sc, "_lines", lambda page: [line for line in read(page) if not aiken(line)])
        with pytest.raises(ParseError, match=r"2025-11: counties missing: \['Aiken'\]"):
            _parse(SC_PDF.read_bytes())
    monkeypatch.setattr(sc, "_lines", lambda page: [copy for line in read(page) for copy in [line] * (1 + aiken(line))])
    with pytest.raises(ParseError, match="row 'Aiken': appears twice"):
        _parse(SC_PDF.read_bytes())
