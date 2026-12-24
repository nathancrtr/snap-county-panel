import base64
import json
import re
from dataclasses import asdict
from pathlib import Path

import polars as pl
import pypdfium2 as pdfium
import pytest

from snap_panel import cli
from snap_panel.fetch.archive import FetchRecord
from snap_panel.validate import double_read as dr
from snap_panel.validate.double_read_api import api_key

FIX = Path(__file__).parent / "fixtures"
MO = FIX / "mo" / "2025-07_0725-family-support-mohealthnet-report.pdf"
MI = FIX / "mi" / "2025-07_2025_07_GreenBook.pdf"
SC = FIX / "sc" / "2025-11_november-2025-snap-tab13.pdf"
IN_SHELBY = FIX / "in" / "20250111005701_MMR-Shelby-en-us.pdf"
IN_STATE = FIX / "in" / "MMR-STATEWIDE-en-us_Oct2024.pdf"
CENSUS = FIX / "census"


def _candidates(path: Path, source_id: str, state_fips: str, census: str) -> dict[int, str]:
    """page -> reason for every candidate page of a fixture PDF."""
    pattern = dr.county_pattern(dr.county_names(state_fips, CENSUS / f"national_county2020_{census}.txt"))
    f = dr.SourceFile(source_id, "a" * 64, str(path))
    return {e.page: e.reason for e, _ in dr.manifest_entries(f, path.read_bytes(), pattern, dr.PAGE_HINTS.get(source_id)) if e.candidate}


# ---------------------------------------------------------------- pages


def test_pages_split_into_one_page_pdfs():
    pages = list(dr.iter_pages(MO.read_bytes()))
    assert [p for p, _, _ in pages] == list(range(1, 78))
    page, one, text = pages[23]
    assert page == 24
    doc = pdfium.PdfDocument(one)
    assert len(doc) == 1
    # Table 9, July 2025, as printed: STATEWIDE 326,153 households and 662,806 persons.
    assert "STATEWIDE 326,153 662,806 $130,476,675" in doc[0].get_textpage().get_text_range()
    assert "STATEWIDE 326,153 662,806" in text
    doc.close()
    assert dr.page_count(MO.read_bytes()) == 77


def test_page_pdf_takes_one_page_and_refuses_one_out_of_range():
    one = dr.page_pdf(IN_SHELBY.read_bytes(), 6)
    doc = pdfium.PdfDocument(one)
    assert "Number of recipients 3,164 3,235 3,390" in doc[0].get_textpage().get_text_range()
    doc.close()
    with pytest.raises(dr.DoubleReadError, match="page 11 of a 10-page PDF"):
        dr.page_pdf(IN_SHELBY.read_bytes(), 11)


def test_missouri_candidates_are_the_county_tables():
    got = _candidates(MO, "mo", "29", "mo")
    # From the page headings: Tables 8 to 10 (SNAP applications, participation,
    # persons) are pages 22-27 and name SNAP. Tables 3 to 5 (Temporary
    # Assistance by county, pages 10-17) and the MO HealthNet county tables
    # (32-47) name five counties too but not the program, so the name rule
    # leaves them out. The cover, contents, charts, Table 7 (statewide only,
    # page 21) and Table 21 (one county a page) have no county list.
    assert set(got) == set(range(22, 28))
    assert {24, 25} <= set(got)  # Table 9, SNAP Participation
    assert 1 not in got and 21 not in got and 10 not in got and 32 not in got
    assert got[24] == "116 county names, names the program" or got[24].endswith(", names the program")


def test_michigan_table_24_pages_are_candidates_and_the_cover_is_not():
    got = _candidates(MI, "mi", "26", "mi")
    assert {77, 78, 79} <= set(got)  # Table 24, Food Assistance Program: Cases, Recipients and Payments
    assert 1 not in got
    # Nearly every Green Book table is by county: 99 of its pages name five
    # counties. Without the program-name rule they would all be sent.
    assert len(got) < 40


def test_a_table_continuation_page_stays_a_candidate():
    # South Carolina's table runs onto a second page that names the counties
    # and not the program; it continues page 1, which does.
    got = _candidates(SC, "sc", "45", "sc")
    assert list(got) == [1, 2]
    assert got[1].endswith("names the program")
    assert got[2].endswith("continues a page that names it")


def test_carry_candidacy_by_hand():
    T, F = True, False
    # a program page, two continuations carried, a third county page without the program dropped
    assert [c for c, _ in dr.carry_candidacy([(T, T), (T, F), (T, F), (T, F)], carry=2)] == [T, T, T, F]
    # a county page that names no program and continues none
    assert dr.carry_candidacy([(T, F)]) == [(F, "no program name")]
    # a non-county page breaks the run
    assert [c for c, _ in dr.carry_candidacy([(T, T), (F, F), (T, F)])] == [T, F, F]
    # a second program page restarts the carry
    assert [c for c, _ in dr.carry_candidacy([(T, T), (T, F), (T, F), (T, T), (T, F)], carry=1)] == [T, T, F, T, T]


def test_indiana_snap_page_is_found_by_its_label():
    # A county report names one county, so only the page hint finds its SNAP page.
    got = _candidates(IN_SHELBY, "in", "18", "in")
    assert list(got) == [6]
    assert got[6].startswith("page hint")
    assert list(_candidates(IN_STATE, "in", "18", "in")) == [6]


def test_hawaii_month_pages_are_found_by_the_hint_and_named_by_fsp():
    # A branch row names no county and the page says SNAP nowhere, only "FSP MONTHLY SUMMARY".
    got = _candidates(FIX / "hi" / "main-2023-10_SFY-2023-SUMMARY.pdf", "hi", "15", "hi")
    assert list(got) == list(range(2, 113, 10)) and all(r.startswith("page hint") for r in got.values())
    assert len(_candidates(FIX / "hi" / "main-2025-03_SFY-2024-SUMMARY.pdf", "hi", "15", "hi")) == 12
    pattern = dr.county_pattern(dr.county_names("15", CENSUS / "national_county2020_hi.txt"))
    hint = dr.PAGE_HINTS["hi"]
    page = "SFY 2023 SUMMARY\r\n(OCT)\r\nNUMBER OF PERSONS\r\nOB 1 2\r\nHAWI REPORT KHQA3C2R (FSP MONTHLY SUMMARY)"
    assert dr.classify_page(page, pattern, hint)[0]
    # SFY 2020's pages print no year, so the read could not date them.
    assert not dr.classify_page(page.replace("SFY 2023 SUMMARY", "a22c2e7b-a6d4-4f5d-8556-484c571a89b0.xls"), pattern, hint)[0]
    assert dr.PROGRAM.search(page) is None and hint.program.search(page)


def test_vermont_pages_are_named_by_3squaresvt():
    # The page names its 14 counties and calls the program only 3SquaresVT, never SNAP.
    for name in ("version-43.0_3SqVT-County.pdf", "20250902005414_3SqVT-County.pdf"):
        got = _candidates(FIX / "vt" / name, "vt", "50", "vt")
        assert got == {1: "14 county names, names the program"}
    text = "3SquaresVT\nHouseholds, Recipients and Benefits\nBy Vermont County for July 2025"
    assert dr.PROGRAM.search(text) is None and dr.PAGE_HINTS["vt"].program.search(text)


def test_county_names_drop_the_census_suffix():
    mo = dr.county_names("29", CENSUS / "national_county2020_mo.txt")
    # 114 counties and St. Louis city; "St. Louis County" and "St. Louis city" are one name once the suffix goes.
    assert len(mo) == 114
    assert {"ADAIR", "ST LOUIS", "STE GENEVIEVE", "CAPE GIRARDEAU"} <= mo
    la = dr.county_names("22", CENSUS / "national_county2020_la.txt")
    assert {"ACADIA", "EAST BATON ROUGE", "ST BERNARD"} <= la
    with pytest.raises(dr.DoubleReadError, match="no Census counties"):
        dr.county_names("99", CENSUS / "national_county2020_mo.txt")


def test_classify_page_counts_distinct_names_on_word_boundaries():
    pattern = dr.county_pattern({"ADAIR", "ANDREW", "ATCHISON", "AUDRAIN", "BARRY", "CLAY", "ST LOUIS"})
    assert dr.classify_page("Adair Andrew Atchison Audrain Adair", pattern) == (False, "4 county names")
    assert dr.classify_page("Adair Andrew Atchison Audrain Barry", pattern) == (True, "5 county names")
    # Clayton is not Clay, and St. Louis matches through its punctuation.
    assert dr.classify_page("Adair Andrew Atchison Audrain Clayton", pattern) == (False, "4 county names")
    assert dr.classify_page("Adair Andrew Atchison Audrain St. Louis", pattern) == (True, "5 county names")
    hint = dr.Hint("x", re.compile(r"Number of households receiving SNAP benefits"))
    assert dr.classify_page("Number of households receiving SNAP benefits 1,571", pattern, hint) == (True, f"page hint /{hint.page.pattern}/")


# ---------------------------------------------------------------- sources


def _record(sha: str, path: str, source_id: str = "zz") -> dict:
    return asdict(FetchRecord(source_id, "https://x/" + path, "2026-10-14T00:00:00+00:00", "2026-10-14", path, sha, 1, 200, None, None, None, True, None, "ua"))


def test_pdf_files_come_from_the_interim_shas(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    log = [_record("a" * 64, "data/raw/zz/a.pdf"), _record("b" * 64, "data/raw/zz/b.xlsx"), _record("a" * 64, "data/raw/zz/a.pdf")]
    (raw / "fetch_log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in log))
    interim = tmp_path / "interim"
    interim.mkdir()
    pl.DataFrame({"raw_sha256": ["a" * 64, "a" * 64, "b" * 64, None]}).write_parquet(interim / "zz.parquet")
    files, missing = dr.pdf_files(["zz", "yy"], interim_dir=interim, raw_dir=raw)
    assert files == [dr.SourceFile("zz", "a" * 64, "data/raw/zz/a.pdf")]  # the spreadsheet drops out
    assert missing == ["yy"]
    pl.DataFrame({"raw_sha256": ["c" * 64]}).write_parquet(interim / "zz.parquet")
    with pytest.raises(dr.DoubleReadError, match="not in the fetch log"):
        dr.pdf_files(["zz"], interim_dir=interim, raw_dir=raw)


def test_manifest_keeps_other_sources_and_refuses_a_shared_id(tmp_path):
    path = tmp_path / "manifest.jsonl"

    def entry(sid, page, candidate=True):
        return dr.ManifestEntry(sid, "f" * 64, f"data/raw/{sid}/x.pdf", page, 2, candidate, "5 county names", 10, dr.custom_id(sid, "f" * 64, page))

    dr.write_manifest(path, [entry("mo", 1), entry("mo", 2, False)])
    out = dr.write_manifest(path, [entry("ms", 1)], replacing=["ms"])
    assert [e.custom_id for e in out] == ["mo-ffffffffffffffff-p1", "mo-ffffffffffffffff-p2", "ms-ffffffffffffffff-p1"]
    assert dr.load_manifest(path) == out
    out = dr.write_manifest(path, [entry("mo", 1)], replacing=["mo"])
    assert [e.custom_id for e in out] == ["mo-ffffffffffffffff-p1", "ms-ffffffffffffffff-p1"]
    with pytest.raises(dr.DoubleReadError, match="share a custom_id"):
        dr.write_manifest(path, [entry("ms", 1)])


# ---------------------------------------------------------------- requests


def test_custom_id_names_source_file_and_page():
    cid = dr.custom_id("mo", "a383ced3dd9e2437f09fb91fe311e6424efda5223677e1d63af8e40c532574e2", 24)
    assert cid == "mo-a383ced3dd9e2437-p24"
    assert re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", cid)


def test_read_request_carries_the_page_the_schema_and_the_hint():
    one = dr.page_pdf(MO.read_bytes(), 24)
    e = dr.ManifestEntry("mo", "a" * 64, "data/raw/mo/x.pdf", 24, 77, True, "58 county names", len(one), "mo-aaaaaaaaaaaaaaaa-p24")
    req = dr.read_request(e, one)
    assert req["custom_id"] == "mo-aaaaaaaaaaaaaaaa-p24"
    p = req["params"]
    assert p["model"] == dr.READ_MODEL == "claude-haiku-5-5" and p["max_tokens"] == 16000
    assert p["output_config"] == {"format": {"type": "json_schema", "schema": dr.READ_SCHEMA}}
    assert dr.READ_SCHEMA["properties"]["rows"]["items"]["properties"]["measure"]["enum"] == [
        "households", "persons", "benefits_usd", "persons_adults", "persons_children", "applications"]
    doc, text = p["messages"][0]["content"]
    assert doc["source"]["media_type"] == "application/pdf"
    assert base64.b64decode(doc["source"]["data"]) == one
    assert text["text"].startswith(dr.READ_INSTRUCTION)
    assert text["text"].endswith("About this source: " + dr.PAGE_HINTS["mo"].text)
    # A source with no hint gets the instruction alone.
    assert dr.read_params("zz", one)["messages"][0]["content"][1]["text"] == dr.READ_INSTRUCTION


def test_adjudication_request_names_the_cell_and_no_value():
    p = dr.adjudicate_params("ms", b"%PDF-1.7 x", unit="ADAMS COUNTY DHS", month="2025-07", measure="benefits_usd")
    assert p["model"] == "claude-opus-5-5"
    text = p["messages"][0]["content"][1]["text"]
    assert 'the row labeled "ADAMS COUNTY DHS"' in text
    assert "SNAP benefit dollars issued (issuance, payments or benefits), for the benefit month July 2025." in text
    assert p["output_config"]["format"]["schema"] == dr.ADJUDICATE_SCHEMA


def test_chunks_respect_count_and_size():
    reqs = [{"custom_id": f"r{i}", "params": {"pad": "x" * 100}} for i in range(7)]
    size = dr.request_bytes(reqs[0])
    assert [len(c) for c in dr.chunk_requests(reqs, max_bytes=10**6, max_count=3)] == [3, 3, 1]
    # Room for two requests a batch, not three.
    chunks = list(dr.chunk_requests(reqs, max_bytes=2 * size + 1, max_count=100))
    assert [len(c) for c in chunks] == [2, 2, 2, 1]
    assert [r["custom_id"] for c in chunks for r in c] == [f"r{i}" for i in range(7)]
    with pytest.raises(dr.DoubleReadError, match="r0: one request is"):
        list(dr.chunk_requests(reqs, max_bytes=size - 1))


def test_batch_record_and_what_was_sent():
    rec = dr.batch_record("msgbatch_1", "2026-10-14T00:00:00+00:00", "claude-haiku-4-5", ["a", "b", "c"], "read")
    assert (rec["n_requests"], rec["custom_ids_first"], rec["custom_ids_last"]) == (3, "a", "c")
    other = dr.batch_record("msgbatch_2", "2026-10-14T00:00:00+00:00", "claude-opus-5-5", ["d"], "adjudicate")
    assert dr.submitted_ids([rec, other], "read") == {"a", "b", "c"}
    with pytest.raises(dr.DoubleReadError):
        dr.batch_record("x", "t", "m", ["a"], "other")


# ---------------------------------------------------------------- estimate


def test_estimate_arithmetic():
    # 100 pages at the assumed 2,400 in and 6,000 out: (0.24 M x $1 + 0.6 M x $5) / 2 = $1.62.
    (row,) = dr.estimate({"mo": 100}, "claude-haiku-4-5")
    assert (row.input_tokens, row.output_tokens, row.counted) == (240_000, 600_000, False)
    assert row.usd == pytest.approx(1.62)
    # Counted at 3,000 a page: (0.3 + 3.0) / 2.
    (row,) = dr.estimate({"mo": 100}, "claude-haiku-4-5", {"mo": 3000.0})
    assert row.counted and row.usd == pytest.approx(1.65)
    # Haiku 5.5, the reader: 100 pages at 2,400 in and 6,000 out: (0.24 M x $0.10 + 0.6 M x $0.50) / 2 = $0.162.
    (row,) = dr.estimate({"mo": 100}, "claude-haiku-5-5")
    assert row.usd == pytest.approx(0.162)
    # Opus, 10 cells: (24,000 x $4 + 40,000 x $20) / 1e6 / 2.
    (row,) = dr.estimate({"mi": 10}, "claude-opus-5-5")
    assert row.usd == pytest.approx(0.448)
    text = dr.format_estimate(dr.estimate({"mo": 100, "ms": 10}, "claude-haiku-4-5", {"ms": 1000.0}), "claude-haiku-4-5")
    assert "mo             100       2,400      240,000      600,000      1.62 (assumed)" in text
    assert "total          110" in text


# ---------------------------------------------------------------- results


ENTRY = dr.ManifestEntry("ms", "e" * 64, "data/raw/ms/x.pdf", 1, 2, True, "41 county names", 100, "ms-eeeeeeeeeeeeeeee-p1")


def _succeeded(text: str, stop: str = "end_turn") -> dict:
    return {"custom_id": ENTRY.custom_id, "result": {"type": "succeeded", "message": {
        "model": "claude-haiku-4-5", "stop_reason": stop, "content": [{"type": "text", "text": text}]}}}


def test_a_good_read_becomes_rows():
    text = json.dumps({"table_found": True, "notes": "FS300A page 1", "rows": [
        {"unit": "10 ADAMS COUNTY DHS", "month": "2025-07", "measure": "households", "value": 2228},
        {"unit": "10 ADAMS COUNTY DHS", "month": "2025-07", "measure": "benefits_usd", "value": None},
    ]})
    rows = dr.read_rows(_succeeded(text), ENTRY, "claude-haiku-4-5")
    assert [(r["unit_norm"], r["measure"], r["value"], r["result_type"]) for r in rows] == [
        ("ADAMS", "households", 2228, "succeeded"), ("ADAMS", "benefits_usd", None, "succeeded")]
    assert rows[0]["raw_sha256"] == "e" * 64 and rows[0]["page"] == 1 and rows[0]["notes"] == "FS300A page 1"
    assert dr.reads_frame(rows).height == 2


def test_a_page_with_no_table_is_one_empty_row():
    rows = dr.read_rows(_succeeded('{"table_found": false, "rows": [], "notes": "cover"}'), ENTRY, "m")
    assert [(r["unit"], r["result_type"], r["notes"]) for r in rows] == [(None, "succeeded", "cover")]


@pytest.mark.parametrize("text, why", [
    ("Here is the table you asked for.", "not JSON"),
    ('{"table_found": true, "rows": [], "notes": "", "extra": 1}', "keys"),
    ('{"table_found": "yes", "rows": [], "notes": ""}', "table_found, rows or notes has the wrong type"),
    ('{"table_found": true, "rows": {}, "notes": ""}', "table_found, rows or notes has the wrong type"),
    ('{"table_found": true, "rows": [], "notes": null}', "table_found, rows or notes has the wrong type"),
    ('{"table_found": false, "rows": [{"unit": "A", "month": "2025-07", "measure": "persons", "value": 1}], "notes": ""}', "rows with table_found false"),
    ('{"table_found": true, "rows": [{"unit": "A", "month": "2025-07", "measure": "persons", "value": "1,234"}], "notes": ""}', "value '1,234'"),
    ('{"table_found": true, "rows": [{"unit": "A", "month": "2025-07", "measure": "persons", "value": true}], "notes": ""}', "value True"),
    ('{"table_found": true, "rows": [{"unit": "A", "month": "July 2025", "measure": "persons", "value": 1}], "notes": ""}', "month 'July 2025'"),
    ('{"table_found": true, "rows": [{"unit": "A", "month": "2025-07", "measure": "persons_ta", "value": 1}], "notes": ""}', "measure 'persons_ta'"),
])
def test_an_unusable_read_is_unparsed_never_guessed(text, why):
    (row,) = dr.read_rows(_succeeded(text), ENTRY, "m")
    assert row["result_type"] == "unparsed" and row["unit"] is None and row["value"] is None
    assert why in row["notes"]


def test_a_truncated_read_is_unparsed():
    (row,) = dr.read_rows(_succeeded('{"table_found": true, "rows": [', stop="max_tokens"), ENTRY, "m")
    assert (row["result_type"], row["notes"]) == ("unparsed", "stop_reason max_tokens")


def test_errored_expired_and_canceled_results():
    line = {"custom_id": ENTRY.custom_id, "result": {"type": "errored", "error": {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}}}
    (row,) = dr.read_rows(line, ENTRY, "m")
    assert (row["result_type"], row["notes"]) == ("errored", "overloaded_error: Overloaded")
    for t in ("expired", "canceled"):
        (row,) = dr.read_rows({"custom_id": ENTRY.custom_id, "result": {"type": t}}, ENTRY, "m")
        assert row["result_type"] == t
    with pytest.raises(dr.DoubleReadError, match="unknown result type"):
        dr.read_rows({"custom_id": ENTRY.custom_id, "result": {"type": "other"}}, ENTRY, "m")


def test_thinking_blocks_are_not_the_answer():
    msg = {"content": [{"type": "thinking", "thinking": "{not this}"}, {"type": "text", "text": '{"a": 1}'}]}
    assert dr.message_text(msg) == '{"a": 1}'


# ---------------------------------------------------------------- unit names


@pytest.mark.parametrize("a, b", [
    ("ST LOUIS COUNTY", "St. Louis County"),  # Missouri, the parser's and a reader's spelling
    ("ST LOUIS CITY", "St. Louis City"),
    ("60 EAST AND WEST BOLIVAR DHS 60+830", "EAST AND WEST BOLIVAR DHS 60+830"),  # Mississippi, as printed and as parsed
    ("10 ADAMS COUNTY DHS", "ADAMS COUNTY DHS"),
    ("250 HINDS COUNTY DHS 250+251+252", "Hinds County DHS"),
    ("Grand Total", "GrandTotal"),  # Arizona
    ("La Paz", "LaPaz"),
    ("DE KALB", "DeKalb County"),  # Missouri and Indiana spellings
    ("Saint Joseph County", "St. Joseph"),  # Indiana and Michigan
    ("Acadia Parish", "ACADIA"),  # Louisiana
    ("x-Unassigned", "X UNASSIGNED"),  # Michigan
])
def test_unit_norm_meets_spellings_of_one_unit(a, b):
    assert dr.unit_norm(a) == dr.unit_norm(b)


def test_unit_norm_values():
    assert dr.unit_norm("ST LOUIS CITY") == "STLOUISCITY"
    assert dr.unit_norm("ST LOUIS COUNTY") == "STLOUIS"
    assert dr.unit_norm("NOT AVAILABLE") == "NOTAVAILABLE"
    assert dr.unit_norm("x-Unassigned") == "XUNASSIGNED"
    assert dr.unit_norm("Entire State") == "ENTIRESTATE"
    assert dr.unit_norm("60 EAST AND WEST BOLIVAR DHS 60+830") == "EASTANDWESTBOLIVAR"
    assert dr.unit_norm("SO STATE OFFICE") == "SOSTATEOFFICE"
    assert dr.unit_norm("Other/Virtual Totals") == "OTHERVIRTUALTOTALS"
    assert dr.unit_norm("Def/Paulding") != dr.unit_norm("Def/Paudling")  # Ohio prints both; the parser keeps both
    assert dr.unit_norm("St. Clair") != dr.unit_norm("St. Charles")


# ---------------------------------------------------------------- diff

SHA = "s" * 64


def _interim(rows):
    """Interim-shaped rows: (unit name, measure, value)."""
    return pl.DataFrame(
        [{"source_unit_name": u, "measure": m, "value": v, "month": "2025-07", "raw_sha256": SHA, "flags": []} for u, m, v in rows],
        schema={"source_unit_name": pl.Utf8, "measure": pl.Utf8, "value": pl.Int64, "month": pl.Utf8, "raw_sha256": pl.Utf8, "flags": pl.List(pl.Utf8)},
    )


def _reads(rows):
    """Read rows: (page, unit, measure, value), or (page, None, None, None, result_type)."""
    out = []
    for r in rows:
        page, unit, measure, value = r[:4]
        out.append({"custom_id": f"mo-ssssssssssssssss-p{page}", "source_id": "mo", "raw_sha256": SHA, "page": page,
                    "unit": unit, "unit_norm": dr.unit_norm(unit) if unit else None, "month": "2025-07" if unit else None,
                    "measure": measure, "value": value, "model": "claude-haiku-4-5", "result_type": r[4] if len(r) > 4 else "succeeded", "notes": ""})
    return dr.reads_frame(out)


PARSER = _interim([
    ("STATEWIDE", "households", 326153),
    ("ADAIR", "households", 1251),
    ("ANDREW", "households", 500),
    ("BENTON", "benefits_usd", 1000),
    ("BOONE", "benefits_usd", 1000),
    ("CASS", "persons", None),
    ("CLAY", "persons", 70),
    ("COLE", "persons", 80),
    ("DENT", "persons", 10),
    ("GREENE", "persons", None),
    ("ADAIR", "applications_received", 40),  # Missouri's RECEIVED is the read's applications
    ("ADAIR", "applications_approved", 30),  # not a measure the model reads
    ("ADAIR", "persons_disabled", 7),
])
READS = _reads([
    (24, "STATEWIDE", "households", 326153),
    (25, "STATEWIDE", "households", 326153),  # printed twice, read twice, the same
    (24, "Adair", "households", 1251),
    (24, "Andrew", "households", 600),
    (24, "Benton", "benefits_usd", 1001),  # within the dollar
    (24, "Boone", "benefits_usd", 1002),
    (26, "Cass", "persons", 50),
    (26, "Clay", "persons", None),
    (26, "Dade", "persons", 9),
    (26, "Dent", "persons", 10),
    (27, "Dent", "persons", 11),
    (26, "Greene", "persons", None),
    (22, "ADAIR", "applications", 40),
    (30, None, None, None, "errored"),
])


@pytest.fixture(scope="module")
def d():
    return dr.diff(READS, dr.parser_cells(PARSER, "mo", [SHA]))


def _class(d, unit, measure):
    hit = d.filter((pl.col("unit_norm") == unit) & (pl.col("measure") == measure))
    assert hit.height == 1, hit
    return hit["class"][0]


def test_diff_classes(d):
    assert _class(d, "STATEWIDE", "households") == "agree"
    assert _class(d, "ADAIR", "households") == "agree"
    assert _class(d, "ANDREW", "households") == "disagree"
    assert _class(d, "BENTON", "benefits_usd") == "agree"
    assert _class(d, "BOONE", "benefits_usd") == "disagree"
    assert _class(d, "CASS", "persons") == "parser_null"
    assert _class(d, "CLAY", "persons") == "model_null"
    assert _class(d, "COLE", "persons") == "parser_only"
    assert _class(d, "DADE", "persons") == "model_only"
    assert _class(d, "DENT", "persons") == "model_conflict"
    assert _class(d, "GREENE", "persons") == "agree"  # both blank
    assert _class(d, "ADAIR", "applications") == "agree"
    assert d.height == 12  # approved and disabled are not compared
    assert set(d["class"]) == set(dr.CLASSES)


def test_the_benefits_tolerance_is_one_dollar_and_counts_are_exact():
    assert dr.values_agree("benefits_usd", 1000, 1001)
    assert not dr.values_agree("benefits_usd", 1000, 1002)
    assert not dr.values_agree("persons", 1000, 1001)


def test_two_parser_units_on_one_key_are_refused():
    with pytest.raises(dr.DoubleReadError, match="two parser rows share a key"):
        dr.parser_cells(_interim([("ST LOUIS COUNTY", "persons", 1), ("St. Louis", "persons", 2)]), "mo", [SHA])


def test_summary_arithmetic(d):
    s = {r["measure"]: r for r in dr.summarize(d).iter_rows(named=True)}
    h = s["households"]
    assert (h["parser_cells"], h["matched"], h["agree"], h["disagree"]) == (3, 3, 2, 1)
    assert h["agreement_rate"] == pytest.approx(2 / 3)
    b = s["benefits_usd"]
    assert (b["parser_cells"], b["agree"], b["disagree"], b["agreement_rate"]) == (2, 1, 1, 0.5)
    p = s["persons"]
    # CASS, CLAY, COLE, DENT, GREENE are the parser's; DADE the model's alone.
    assert (p["parser_cells"], p["matched"]) == (5, 4)
    assert [p[c] for c in dr.CLASSES] == [1, 0, 1, 1, 1, 1, 1]
    assert p["agreement_rate"] == 1.0
    assert list(s) == ["households", "persons", "benefits_usd", "applications"]
    md = dr.summary_markdown(dr.summarize(d), READS)
    assert "| households | 3 | 3 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 66.67% |" in md
    # Agree: STATEWIDE, ADAIR households, BENTON, GREENE, ADAIR applications; disagree: ANDREW, BOONE.
    assert "| **all** | 11 | 10 | 5 | 2 | 1 | 1 | 1 | 1 | 1 | 71.43% |" in md
    assert "Pages read: 1 errored, 5 succeeded." in md


# ---------------------------------------------------------------- adjudication


def test_adjudication_targets_reread_the_right_pages(d):
    manifest = {f"mo-ssssssssssssssss-p{p}": dr.ManifestEntry("mo", SHA, "data/raw/mo/x.pdf", p, 77, True, "", 1, f"mo-ssssssssssssssss-p{p}") for p in (22, 24, 25, 26, 27, 30)}
    targets = dr.adjudication_targets(d, READS, manifest)
    got = sorted((t.unit_norm, t.measure, t.page, t.klass, t.parser_value, t.haiku_value) for t in targets)
    assert got == [
        ("ANDREW", "households", 24, "disagree", 500, 600),
        ("BOONE", "benefits_usd", 24, "disagree", 1000, 1002),
        # COLE was not read: reread on the pages where persons were read for other units.
        ("COLE", "persons", 26, "parser_only", 80, None),
        ("COLE", "persons", 27, "parser_only", 80, None),
    ]
    assert all(re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", t.custom_id) for t in targets)
    assert len({t.custom_id for t in targets}) == 4
    assert dr.adjudication_targets(d, READS, manifest) == targets  # the same ids every time


def test_verdicts():
    assert dr.verdict("persons", 500, 600, [500]) == "parser_confirmed"
    assert dr.verdict("persons", 500, 600, [600]) == "model_confirmed"
    assert dr.verdict("persons", 500, 600, [700]) == "unresolved"
    assert dr.verdict("persons", 500, 600, []) == "unresolved"
    assert dr.verdict("persons", 500, 600, [500, 600]) == "unresolved"
    assert dr.verdict("benefits_usd", 1000, 1002, [1001]) == "parser_confirmed"
    assert dr.verdict("persons", 80, None, [80, 80]) == "parser_confirmed"


def _opus(found, value, notes="Table 9, Andrew row"):
    return {"custom_id": "x", "result": {"type": "succeeded", "message": {"stop_reason": "end_turn", "content": [
        {"type": "thinking", "thinking": "..."}, {"type": "text", "text": json.dumps({"found": found, "value": value, "notes": notes})}]}}}


def test_parse_adjudication():
    assert dr.parse_adjudication(_opus(True, 500)) == ("succeeded", True, 500, "Table 9, Andrew row")
    assert dr.parse_adjudication(_opus(False, 3)) == ("succeeded", False, None, "Table 9, Andrew row")
    assert dr.parse_adjudication(_opus(True, "500"))[0] == "unparsed"
    junk = {"custom_id": "x", "result": {"type": "succeeded", "message": {"stop_reason": "end_turn", "content": [{"type": "text", "text": "500"}]}}}
    assert dr.parse_adjudication(junk)[0] == "unparsed"
    assert dr.parse_adjudication({"custom_id": "x", "result": {"type": "expired"}})[0] == "expired"
    with pytest.raises(dr.DoubleReadError, match="x: unknown result type 'other'"):
        dr.parse_adjudication({"custom_id": "x", "result": {"type": "other"}})


def test_adjudications_and_hand_check(d):
    manifest = {f"mo-ssssssssssssssss-p{p}": dr.ManifestEntry("mo", SHA, "data/raw/mo/x.pdf", p, 77, True, "", 1, f"mo-ssssssssssssssss-p{p}") for p in (22, 24, 25, 26, 27, 30)}
    targets = dr.adjudication_targets(d, READS, manifest)
    by = {(t.unit_norm, t.page): t.custom_id for t in targets}
    results = {
        by[("ANDREW", 24)]: ("succeeded", True, 600, "Andrew"),  # Opus reads what Haiku read
        by[("BOONE", 24)]: ("succeeded", True, 1000, "Boone"),  # Opus reads the parser's
        by[("COLE", 26)]: ("succeeded", False, None, "not on this page"),
        by[("COLE", 27)]: ("succeeded", True, 80, "Cole"),
    }
    adj = dr.adjudications(targets, results)
    v = {r["unit_norm"]: (r["verdict"], r["opus_value"], r["pages"]) for r in adj.iter_rows(named=True)}
    assert v == {"ANDREW": ("model_confirmed", 600, [24]), "BOONE": ("parser_confirmed", 1000, [24]), "COLE": ("parser_confirmed", 80, [26, 27])}
    # A key whose result has not arrived stays unresolved.
    del results[by[("BOONE", 24)]]
    assert dr.adjudications(targets, results).filter(pl.col("unit_norm") == "BOONE")["verdict"][0] == "unresolved"
    md = dr.hand_check_markdown(adj, {SHA: "data/raw/mo/x.pdf"})
    assert "1 parser_confirmed" not in md and "2 parser_confirmed, 1 model_confirmed, 0 unresolved" in md
    assert "| model_confirmed | mo | `data/raw/mo/x.pdf` | 24 | ANDREW | 2025-07 | households | 500 | 600 | 600 |" in md
    assert "BOONE" not in md


# ---------------------------------------------------------------- key and CLI


def test_api_key_from_environment_then_dotenv(tmp_path):
    dotenv = tmp_path / ".env"
    assert api_key({}, dotenv) is None
    dotenv.write_text("OTHER=1\nexport ANTHROPIC_API_KEY='sk-file'\n")
    assert api_key({}, dotenv) == "sk-file"
    assert api_key({"ANTHROPIC_API_KEY": "sk-env"}, dotenv) == "sk-env"
    dotenv.write_text("ANTHROPIC_API_KEY=\n")
    assert api_key({}, dotenv) is None


@pytest.mark.parametrize("argv", [
    ["validate", "double-read", "--help"],
    ["validate", "double-read", "plan", "--help"],
    ["validate", "double-read", "submit", "--help"],
    ["validate", "double-read", "adjudicate", "collect", "--help"],
])
def test_validate_commands_parse(argv):
    with pytest.raises(SystemExit) as e:
        cli.main(argv)
    assert e.value.code == 0


def test_a_derived_row_is_not_a_parser_cell():
    # Missouri's persons_adults is persons less children, flagged derived; no page prints it.
    df = _interim([("ADAIR", "persons", 10), ("ADAIR", "persons_children", 4)])
    derived = pl.DataFrame([{"source_unit_name": "ADAIR", "measure": "persons_adults", "value": 6, "month": "2025-07",
                             "raw_sha256": SHA, "flags": ["derived"]}], schema=df.schema)
    cells = dr.parser_cells(pl.concat([df, derived]), "mo", [SHA])
    assert sorted(cells["measure"].to_list()) == ["persons", "persons_children"]


def test_collect_leaves_out_a_result_page_the_manifest_no_longer_lists(tmp_path, capsys):
    from dataclasses import asdict

    from snap_panel.validate import double_read_api as api

    out = tmp_path
    dr.write_jsonl(out / dr.MANIFEST, [asdict(ENTRY)])
    text = json.dumps({"table_found": True, "notes": "", "rows": [
        {"unit": "ADAMS", "month": "2025-07", "measure": "households", "value": 1}]})
    gone = dict(_succeeded(text), custom_id="ms-0000000000000000-p1")
    (out / dr.RESULTS).mkdir()
    dr.write_jsonl(out / dr.RESULTS / "msgbatch_1.jsonl", [_succeeded(text), gone])
    dr.write_jsonl(out / dr.BATCHES, [{"batch_id": "msgbatch_1", "purpose": "read", "model": "m",
                                       "custom_ids": [ENTRY.custom_id, gone["custom_id"]]}])
    assert api.collect(out_dir=out) == 0
    assert pl.read_parquet(out / dr.READS).height == 1
    assert "1 result page(s) are not in the manifest and are left out: ms-0000000000000000-p1" in capsys.readouterr().out
    # An empty manifest is refused rather than written over.
    (out / dr.MANIFEST).write_text("")
    assert api.collect(out_dir=out) == 1
    assert pl.read_parquet(out / dr.READS).height == 1


def test_collect_refuses_a_batch_whose_results_are_not_one_for_each_request(tmp_path):
    from dataclasses import asdict, replace

    from snap_panel.validate import double_read_api as api

    pages = [replace(ENTRY, page=n, custom_id=f"ms-eeeeeeeeeeeeeeee-p{n}") for n in (1, 2)]
    ids = [e.custom_id for e in pages]
    dr.write_jsonl(tmp_path / dr.MANIFEST, [asdict(e) for e in pages])
    dr.write_jsonl(tmp_path / dr.BATCHES, [_batch(1, ids)])
    (tmp_path / dr.RESULTS).mkdir()
    empty = _succeeded('{"table_found": false, "rows": [], "notes": "cover"}')

    def results(*got):
        dr.write_jsonl(tmp_path / dr.RESULTS / "msgbatch_1.jsonl", [dict(empty, custom_id=c) for c in got])

    for got in (ids[:1], [ids[0], ids[0]], [ids[0], "ms-eeeeeeeeeeeeeeee-p3"]):
        results(*got)
        with pytest.raises(dr.DoubleReadError, match=f"batch msgbatch_1: {len(got)} result lines for 2 requests, or other ids"):
            api.collect(out_dir=tmp_path)
        assert not (tmp_path / dr.READS).exists()
    results(*reversed(ids))  # the API returns them in any order
    assert api.collect(out_dir=tmp_path) == 0
    assert pl.read_parquet(tmp_path / dr.READS).height == 2


def _failed(custom_id: str, kind: str) -> dict:
    result = {"type": kind, "error": {"error": {"type": "overloaded_error", "message": "busy"}}} if kind == "errored" else {"type": kind}
    return {"custom_id": custom_id, "result": result}


def _batch(n: int, ids: list[str], purpose: str = "read") -> dict:
    return dr.batch_record(f"msgbatch_{n}", "2026-12-22T00:00:00+00:00", "m", ids, purpose)


def test_a_retry_id_names_the_attempt_and_leads_back_to_the_page():
    batches = [_batch(1, ["a-p1", "a-p2", "a-p3", "a-p4", "a-p5"]), _batch(2, ["a-p2-r2", "a-p4-r2"]), _batch(3, ["a-p1-a0123"], "adjudicate")]
    results = {"a-p1": "succeeded", "a-p2": "errored", "a-p3": "expired", "a-p4": "canceled", "a-p2-r2": "errored"}
    # p2 failed twice; p3 once; p4's retry has no result yet; p5 has no result at all; p1 was read.
    assert dr.retry_ids(batches, results) == {"a-p2": "a-p2-r3", "a-p3": "a-p3-r2"}
    assert dr.retry_ids(batches, {**results, "a-p2-r2": "succeeded"}) == {"a-p3": "a-p3-r2"}
    assert [dr.page_id(c) for c in ("a-p2-r3", "a-p12", ENTRY.custom_id)] == ["a-p2", "a-p12", ENTRY.custom_id]
    long = dr.custom_id("in", "f" * 64, 9999) + "-r99"
    assert re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", long)


def test_submit_resends_a_failed_page_only_when_asked_and_collect_keeps_the_newest_result(tmp_path, capsys, monkeypatch):
    from dataclasses import asdict, replace

    from snap_panel.validate import double_read_api as api

    out, sent = tmp_path, []
    pages = [replace(ENTRY, page=n, custom_id=f"ms-eeeeeeeeeeeeeeee-p{n}") for n in (1, 2)]
    dr.write_jsonl(out / dr.MANIFEST, [asdict(e) for e in pages])
    ids = [e.custom_id for e in pages]
    dr.write_jsonl(out / dr.BATCHES, [_batch(1, ids)])
    (out / dr.RESULTS).mkdir()
    text = json.dumps({"table_found": True, "notes": "", "rows": [{"unit": "ADAMS", "month": "2025-07", "measure": "households", "value": 1}]})
    dr.write_jsonl(out / dr.RESULTS / "msgbatch_1.jsonl", [dict(_succeeded(text), custom_id=ids[0]), _failed(ids[1], "errored")])
    monkeypatch.setattr(api, "api_key", lambda *a: "sk-test")
    monkeypatch.setattr(api, "client", lambda key: None)
    monkeypatch.setattr(api, "_counted_input", lambda cl, samples: {})
    monkeypatch.setattr(api, "_page_bytes", lambda entries: ((e, b"%PDF") for e in entries))

    def create(cl, requests):
        sent.append([r["custom_id"] for r in requests])
        return f"msgbatch_{len(sent) + 1}", "2026-12-23T00:00:00+00:00"

    monkeypatch.setattr(api, "create_batch", create)
    assert api.submit(None, False, True, out_dir=out) == 0
    assert sent == [] and "1 pages came back unanswered: add --retry-failed" in capsys.readouterr().out
    assert api.submit(None, False, False, out_dir=out, retry_failed=True) == 1  # nothing is sent without --confirm
    assert sent == [] and "to send 1 requests" in capsys.readouterr().out
    assert api.submit(None, False, True, out_dir=out, retry_failed=True) == 0
    assert sent == [[f"{ids[1]}-r2"]]
    assert api.submit(None, False, True, out_dir=out, retry_failed=True) == 0  # the retry is out; it is not sent twice
    assert len(sent) == 1

    dr.write_jsonl(out / dr.RESULTS / "msgbatch_2.jsonl", [dict(_succeeded(text.replace("ADAMS", "ALCORN")), custom_id=f"{ids[1]}-r2")])
    assert api.collect(out_dir=out) == 0
    reads = pl.read_parquet(out / dr.READS)
    assert reads.select("custom_id", "unit", "result_type").rows() == [(ids[0], "ADAMS", "succeeded"), (ids[1], "ALCORN", "succeeded")]


def _one_unit_file(parser_units: list[str], read: list[tuple]) -> list:
    """Targets of a file whose parser rows are `parser_units` persons and whose reads are `read`."""
    reads = _reads(read)
    cells = dr.parser_cells(_interim([(u, "persons", 10) for u in parser_units]), "mo", [SHA])
    manifest = {c: dr.ManifestEntry("mo", SHA, "data/raw/mo/x.pdf", int(c.rsplit("p", 1)[1]), 9, True, "", 1, c) for c in set(reads["custom_id"])}
    return [(t.unit_norm, t.measure, t.page) for t in dr.adjudication_targets(dr.diff(reads, cells), reads, manifest)]


def test_a_cell_of_a_one_unit_file_is_reread_on_the_files_own_page():
    # Indiana's statewide report of November 2024: the model declined the page, so no page names persons.
    assert _one_unit_file(["STATEWIDE"], [(1, None, None, None)]) == [("STATEWIDE", "persons", 1)]
    # The page was read for another measure and this one was missed.
    assert _one_unit_file(["DUBOIS"], [(1, "Dubois", "households", 5)]) == [("DUBOIS", "persons", 1)]
    # A page that names the month and measure for another unit is the cell's page, and the file's other page is not reread.
    assert _one_unit_file(["DUBOIS"], [(1, "Total", "persons", 5), (2, None, None, None)]) == [("DUBOIS", "persons", 1)]
    # A page never answered is a page to send again, not to adjudicate.
    assert _one_unit_file(["STATEWIDE"], [(1, None, None, None, "errored")]) == []
    # A file of several units: Ohio's August 2026, read whole under July, would send every cell to Opus.
    assert _one_unit_file(["ADAIR", "ANDREW"], [(1, None, None, None)]) == []


def test_a_label_read_with_several_values_is_no_conflict_when_the_parser_has_no_such_unit():
    # Arizona prints a Total under each region; the parser carries none of them.
    reads = _reads([(1, "Adair", "persons", 10), (1, "Total", "persons", 3), (1, "Total", "persons", 7)])
    d = dr.diff(reads, dr.parser_cells(_interim([("ADAIR", "persons", 10)]), "mo", [SHA]))
    assert _class(d, "ADAIR", "persons") == "agree"
    assert _class(d, dr.unit_norm("Total"), "persons") == "model_only"


def test_the_instruction_admits_a_page_of_one_unit():
    assert "A page that covers a single unit" in dr.READ_INSTRUCTION
    assert "covers one county or the whole state" in dr.PAGE_HINTS["in"].text


# ---------------------------------------------------------------- a unit the parser builds by adding printed rows


def _oh_interim():
    rows = [("Def/Paulding", "persons", 5271, ["derived"]), ("Licking", "persons", 20000, [])]
    return pl.DataFrame(
        [{"source_unit_name": u, "measure": m, "value": v, "month": "2026-09", "raw_sha256": SHA, "flags": f} for u, m, v, f in rows],
        schema={"source_unit_name": pl.Utf8, "measure": pl.Utf8, "value": pl.Int64, "month": pl.Utf8, "raw_sha256": pl.Utf8, "flags": pl.List(pl.Utf8)},
    )


def _oh_reads(rows):
    """(page, unit, value) persons reads of one Ohio file, September 2026."""
    return dr.reads_frame([
        {"custom_id": f"oh-ssssssssssssssss-p{page}", "source_id": "oh", "raw_sha256": SHA, "page": page, "unit": unit,
         "unit_norm": dr.unit_norm(unit), "month": "2026-09", "measure": "persons", "value": value,
         "model": "claude-haiku-4-5", "result_type": "succeeded", "notes": ""}
        for page, unit, value in rows
    ])


def _oh_diff(reads):
    d = dr.diff(reads, dr.parser_cells(_oh_interim(), "oh", [SHA]))
    return {r["unit_norm"]: r for r in d.iter_rows(named=True)}


def test_ohios_rebuilt_unit_is_a_parser_cell_though_derived():
    cells = dr.parser_cells(_oh_interim(), "oh", [SHA])
    assert sorted(cells["parser_unit"].to_list()) == ["Def/Paulding", "Licking"]


def test_the_reads_of_defiance_and_paulding_are_added_before_the_comparison():
    # The September 2026 report prints Defiance 3,720 and Paulding 1,551 persons, on two pages.
    d = _oh_diff(_oh_reads([(6, "Defiance", 3720), (7, "Paulding", 1551), (6, "Licking", 20000)]))
    cell = d[dr.unit_norm("Def/Paulding")]
    assert cell["class"] == "agree" and cell["model_value"] == 5271 and cell["model_unit"] == "Defiance + Paulding"
    assert sorted(cell["custom_ids"]) == ["oh-ssssssssssssssss-p6", "oh-ssssssssssssssss-p7"]
    assert set(d) == {dr.unit_norm("Def/Paulding"), dr.unit_norm("Licking")}  # no model_only rows for the two counties


def test_a_misread_member_shows_as_a_disagreement():
    d = _oh_diff(_oh_reads([(6, "Defiance", 3720), (7, "Paulding", 1557)]))
    cell = d[dr.unit_norm("Def/Paulding")]
    assert cell["class"] == "disagree" and cell["model_value"] == 5277 and cell["parser_value"] == 5271


def test_members_are_left_as_read_when_one_is_missing_conflicting_or_beside_the_unit():
    missing = _oh_diff(_oh_reads([(6, "Defiance", 3720)]))
    assert missing[dr.unit_norm("Def/Paulding")]["class"] == "parser_only" and missing[dr.unit_norm("Defiance")]["class"] == "model_only"
    conflicting = _oh_diff(_oh_reads([(6, "Defiance", 3720), (7, "Defiance", 3721), (7, "Paulding", 1551)]))
    assert conflicting[dr.unit_norm("Def/Paulding")]["class"] == "parser_only" and conflicting[dr.unit_norm("Defiance")]["class"] == "model_only"
    beside = _oh_diff(_oh_reads([(6, "Def/Paulding", 5271), (6, "Defiance", 3720), (7, "Paulding", 1551)]))
    assert beside[dr.unit_norm("Def/Paulding")]["class"] == "agree" and beside[dr.unit_norm("Paulding")]["class"] == "model_only"


def test_a_null_member_makes_the_sum_null():
    d = _oh_diff(_oh_reads([(6, "Defiance", 3720), (7, "Paulding", None)]))
    assert d[dr.unit_norm("Def/Paulding")]["class"] == "model_null"


def test_reads_of_another_source_are_not_summed():
    reads = _oh_reads([(6, "Defiance", 3720), (7, "Paulding", 1551)]).with_columns(pl.lit("mo").alias("source_id"))
    assert dr.sum_member_reads(reads).equals(reads)
