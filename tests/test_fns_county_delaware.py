"""Delaware in FNA's bi-annual county file: FNA numbers its counties 1 to 3, FIPS 001, 003, 005.

Runs without the archive: the July 2025 member and Delaware's rows of the Census county codes
are committed fixtures. Codes of other states do not resolve against a Delaware-only list; only
Delaware's rows are asserted.
"""

import io
import json
from pathlib import Path

import openpyxl
import pytest

from snap_panel.parse.fns_county_biannual import ParseError, census_county_fips, parse_workbook

FIXTURES = Path(__file__).parent / "fixtures"
JUL2025 = FIXTURES / "fns_county_biannual" / "JUL2025.xlsx"
DE_COUNTIES = FIXTURES / "census" / "national_county2020_de.txt"


def _parse(data: bytes | None = None):
    meta = json.loads(JUL2025.with_suffix(".json").read_text())
    return parse_workbook(data if data is not None else JUL2025.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["zip_sha256"], county_fips=census_county_fips(DE_COUNTIES))


def _edited(label_prefix: str, new_label: str) -> bytes:
    wb = openpyxl.load_workbook(JUL2025)
    ws = wb["Page"]
    rows = [c.row for (c,) in ws.iter_rows(min_col=1, max_col=1) if isinstance(c.value, str) and c.value.startswith(label_prefix)]
    assert len(rows) == 1, rows
    ws.cell(rows[0], 1).value = new_label
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_each_delaware_row_lands_on_its_own_county():
    # Read by eye from "JUL 2025.xlsx", sheet Page: "1000112 DE EBT KENT" 29561 persons,
    # "1000235 DE EBT NEW CASTLE" 70180 and "1000316 DE EBT SUSSEX CO." 19826.
    de = {r.fns_name: (r.county_fips, r.value, r.flags) for r in _parse() if r.state_fips == "10" and r.measure == "persons"}
    assert de == {"DE EBT KENT": ("10001", 29561, ()), "DE EBT NEW CASTLE": ("10003", 70180, ()), "DE EBT SUSSEX CO.": ("10005", 19826, ())}


def test_a_recoded_delaware_row_printing_another_name_stops_the_parse():
    data = _edited("1000316 ", "1000316 DE EBT SOMEWHERE ELSE")
    with pytest.raises(ParseError, match="1000316 prints 'DE EBT SOMEWHERE ELSE', RECODED_COUNTIES names 'DE EBT SUSSEX CO.'"):
        _parse(data)


def test_a_delaware_code_not_in_the_table_stops_the_parse():
    # Sussex's row under a new suffix: read as FIPS, county part 003 would land on New Castle.
    data = _edited("1000316 ", "1000301 DE EBT SUSSEX CO.")
    with pytest.raises(ParseError, match="1000301 'DE EBT SUSSEX CO.' is not in RECODED_COUNTIES"):
        _parse(data)
