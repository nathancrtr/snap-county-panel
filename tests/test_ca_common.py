import io

import openpyxl
import pytest

from snap_panel.parse.ca_common import COPY_MIN_CELLS, check_copied_rows, sheet_rows
from snap_panel.parse.common import ParseError


def _rows(a, b, *, period_b="2025-07"):
    return {("01", "2025-07"): ("Alameda", tuple(a)), ("02", period_b): ("Alpine", tuple(b)), ("00", "2025-07"): ("Statewide", tuple(a))}


def test_copy_needs_the_minimum_of_cells_neither_blank_nor_zero():
    row = [5] * COPY_MIN_CELLS + [0, None, "*", ""]
    with pytest.raises(ParseError, match=r"Alameda \(01\) 2025-07 = Alpine \(02\) 2025-07 \(10 cells neither blank nor zero\)"):
        check_copied_rows("s", _rows(row, row))
    short = [5] * (COPY_MIN_CELLS - 1) + [0] * 40 + [None] * 10
    check_copied_rows("s", _rows(short, short))  # a small county's few nonzero cells
    check_copied_rows("s", _rows([0] * 60, [0] * 60))
    check_copied_rows("s", _rows([None] * 60, [None] * 60))


def test_blank_star_and_trailing_cells_compare_alike():
    a = list(range(1, 20)) + [None, None]
    b = list(range(1, 20)) + ["*"]
    with pytest.raises(ParseError, match="Alpine"):
        check_copied_rows("s", _rows(a, b))


def test_a_copy_in_another_period_counts_and_one_county_alone_does_not():
    row = list(range(1, 30))
    with pytest.raises(ParseError, match=r"Alameda \(01\) 2025-07 = Alpine \(02\) 2025-08"):
        check_copied_rows("s", _rows(row, row, period_b="2025-08"))
    check_copied_rows("s", {("01", "2025-07"): ("Alameda", tuple(row)), ("01", "2025-08"): ("Alameda", tuple(row))})


def test_one_cell_apart_is_not_a_copy_and_a_named_copy_passes():
    row = list(range(1, 30))
    check_copied_rows("s", _rows(row, row[:-1] + [31]))
    check_copied_rows("s", _rows(row, row), named={("02", "2025-07")})
    with pytest.raises(ParseError, match="Alameda"):
        check_copied_rows("s", {**_rows(row, row), ("03", "2025-07"): ("Amador", tuple(row))}, named={("02", "2025-07")})


def test_a_workbook_without_a_sheet_the_parse_reads_is_refused():
    wb = openpyxl.Workbook()
    wb.active.title = "Data_External"
    buf = io.BytesIO()
    wb.save(buf)
    assert list(sheet_rows(buf.getvalue(), ["Data_External"])) == ["Data_External"]
    with pytest.raises(ParseError, match=r"no sheet \['Release Summary'\]; sheets are \['Data_External'\]"):
        sheet_rows(buf.getvalue(), ["Data_External", "Release Summary"])
