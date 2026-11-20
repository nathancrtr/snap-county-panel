"""The North Carolina fetcher's redaction of the one record-level workbook."""

from __future__ import annotations

import datetime as dt
import io
import json
import time
import zipfile

import openpyxl

from snap_panel.fetch.archive import FetchRecord, archive_bytes, read_log
from snap_panel.fetch.nc import REDACT, redact_workbook


def _workbook() -> bytes:
    wb = openpyxl.Workbook()
    county = wb.active
    county.title = "County"
    county.append(["TIMELINESS FOR THE WEEK ENDING JULY 13, 2025"])
    county.append(["Alamance", 10, 9])
    detail = wb.create_sheet("Detailed Data")
    detail.append(["Applicationid", "County Name", "Disposition"])
    detail.append([123456789, "Alamance", "Approved"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_redaction_drops_the_sheet_and_every_trace_of_its_cells():
    out = redact_workbook(_workbook(), ("Detailed Data",))
    wb = openpyxl.load_workbook(io.BytesIO(out))
    assert wb.sheetnames == ["County"]
    assert [c.value for c in wb["County"][2]] == ["Alamance", 10, 9]
    package = b"".join(zipfile.ZipFile(io.BytesIO(out)).read(n) for n in zipfile.ZipFile(io.BytesIO(out)).namelist())
    assert b"Applicationid" not in package and b"123456789" not in package and b"Approved" not in package


def test_redaction_is_the_same_bytes_on_every_run():
    data = _workbook()
    first = redact_workbook(data, ("Detailed Data",))
    time.sleep(1.1)  # zip entries and the package's modified stamp are dated to the second
    assert redact_workbook(data, ("Detailed Data",)) == first
    # the package's modified stamp is the served workbook's own, not the redaction's time
    assert openpyxl.load_workbook(io.BytesIO(first)).properties.modified == openpyxl.load_workbook(io.BytesIO(data)).properties.modified


def test_redaction_refuses_a_workbook_without_the_sheet():
    import pytest

    with pytest.raises(RuntimeError, match="no sheet"):
        redact_workbook(_workbook(), ("Weekly",))


def test_the_rule_names_the_july_2025_week():
    assert REDACT == {"https://www.ncdhhs.gov/timeliness-jul07-jul13/download?attachment": ("Detailed Data",)}


def test_a_note_travels_with_the_log_line_and_older_lines_read_without_one(tmp_path):
    raw = tmp_path / "data" / "raw"
    rec = archive_bytes("nc", "https://example.org/x", b"bytes", raw_dir=raw, fetch_date=dt.date(2026, 10, 28), filename="x.xlsx", note="sheets dropped")
    assert rec.note == "sheets dropped"
    log_path = raw / "fetch_log.jsonl"
    old = json.loads(log_path.read_text().splitlines()[0])
    del old["note"]
    log_path.write_text(json.dumps(old) + "\n")
    (only,) = read_log(log_path)
    assert isinstance(only, FetchRecord) and only.note is None
