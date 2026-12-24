"""Texas: an .xls and the strict-OOXML .xlsx workbook, the mislabelled November 2022
capture, and a dashboard CSV, read by eye; plus the import rules."""

import json
from pathlib import Path

import pytest

from snap_panel.crosswalk.tx import build_tx_crosswalk, name_key
from snap_panel.fetch.tx import filename_for_import, url_for_import
from snap_panel.parse import tx
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.tx import MEASURES, STATE_UNIT_ID, csv_month, decode_dashboard_text, is_crosstab, parse_crosstab_csv, parse_dashboard_csv, parse_workbook, read_rows, workbook_file_month

FIX = Path(__file__).parent / "fixtures" / "tx"
COUNTIES = Path(__file__).parent / "fixtures" / "census" / "national_county2020_tx.txt"
AUG25 = FIX / "20251028011416_snap-cases-eligible-ind-by-county-aug-2025.xls"
JUL25 = FIX / "20250901213152_snap-cases-eligible-ind-by-county-july-2025.xlsx"
NOV22 = FIX / "20230727153422_snap-cases-eligible-ind-by-county-nov-2022.xls"
SEP26 = FIX / "County_SNAP_2026-09.csv"
SEP25 = FIX / "County_Table_2025-09.csv"
ANDERSON = "tx:48001"


def _meta(path: Path) -> dict:
    return json.loads(path.with_suffix(".json").read_text())


def _workbook(path: Path, **kw):
    m = _meta(path)
    return parse_workbook(path.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES, **kw)


def _one(rows, unit, month, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


@pytest.fixture(scope="module")
def aug25():
    return _workbook(AUG25, expected_month="2025-08")


def test_august_2025_xls_cells(aug25):
    # Row 4: Anderson 3500 7218 977 2202 2908 369 762 1179520 337.0057...; State Total row:
    # 1619590 3528922 502116 1235407 1266778 139270 385351 614273471.
    check_unique(aug25)
    assert [_one(aug25, ANDERSON, "2025-08", m).value for m in MEASURES] == [3500, 7218, 977, 2202, 2908, 369, 762, 1179520]
    r = _one(aug25, ANDERSON, "2025-08", "persons")
    assert (r.county_fips, r.source_unit_name, r.flags) == ("48001", "Anderson", ("month_end_count",))
    st = _one(aug25, STATE_UNIT_ID, "2025-08", "households")
    assert (st.value, st.flags, st.county_fips) == (1619590, ("state_total", "month_end_count"), None)
    assert _one(aug25, STATE_UNIT_ID, "2025-08", "benefits_usd").value == 614273471
    units = {r.source_unit_id for r in aug25}
    assert len(units) == 254 + 3 and "tx:call-centers" in units and "tx:state-office" in units
    assert _one(aug25, "tx:call-centers", "2025-08", "persons").county_fips is None
    assert len(aug25) == 257 * 8


def test_july_2025_strict_xlsx_cells():
    # openpyxl opens this file with no sheets; its sheet XML says: A1 "... July 2025 Benefit Month",
    # row 4 Anderson 3482 7188 964; row 260 State Total 1613772 3521957.
    rows = _workbook(JUL25, expected_month="2025-07")
    assert [_one(rows, ANDERSON, "2025-07", m).value for m in MEASURES[:3]] == [3482, 7188, 964]
    assert _one(rows, STATE_UNIT_ID, "2025-07", "households").value == 1613772
    assert _one(rows, STATE_UNIT_ID, "2025-07", "persons").value == 3521957
    assert not [r for r in rows if "component_mismatch" in r.flags]
    assert read_rows(JUL25.read_bytes(), "t")[2][0] == "County Name"


def test_november_2022_capture_is_titled_november_2023():
    # Title cell: "... November 2023 Benefit Month"; Anderson 3383 7059; State Total 1614071 3638915,
    # between the October and December 2022 totals. TITLE_TYPOS keys it by hash.
    rows = _workbook(NOV22, expected_month="2022-11")
    assert {r.month for r in rows} == {"2022-11"}
    assert _one(rows, ANDERSON, "2022-11", "persons").value == 7059
    assert _one(rows, STATE_UNIT_ID, "2022-11", "persons").value == 3638915
    # Without the override the title's month is believed and the file name disagrees.
    with pytest.raises(ParseError, match="title says 2023-11, the file name says 2022-11"):
        parse_workbook(NOV22.read_bytes(), vintage="x", raw_sha256="not-the-archived-hash", expected_month="2022-11", county_codes_path=COUNTIES)


def test_september_2026_dashboard_csv():
    # County_SNAP.csv fetched 2026-10-13: ANDERSON Number of Cases "2,973", Number of Eligible Individuals "5,967";
    # All: 1,322,260 cases, 2,814,639 individuals, 395,935 under 5, Total SNAP Payments 471,598,192.
    m = _meta(SEP26)
    rows = parse_dashboard_csv(SEP26.read_text(encoding="utf-8-sig"), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)
    check_unique(rows)
    assert {r.month for r in rows} == {"2026-09"}
    assert _one(rows, ANDERSON, "2026-09", "households").value == 2973
    assert _one(rows, ANDERSON, "2026-09", "persons").value == 5967
    assert _one(rows, "tx:48123", "2026-09", "persons").source_unit_name == "DeWitt"  # printed DE WITT
    st = _one(rows, STATE_UNIT_ID, "2026-09", "persons")
    assert (st.value, st.source_unit_name, st.flags) == (2814639, "All", ("state_total", "month_end_count"))
    assert _one(rows, STATE_UNIT_ID, "2026-09", "persons_age_lt5").value == 395935
    assert _one(rows, STATE_UNIT_ID, "2026-09", "benefits_usd").value == 471598192
    assert _one(rows, "tx:call-centers", "2026-09", "households").county_fips is None
    # The dashboard has no State Office row: the unit gets null not_reported rows so the grid is complete.
    so = _one(rows, "tx:state-office", "2026-09", "persons")
    assert (so.value, so.county_fips, so.flags) == (None, None, ("not_reported", "month_end_count"))
    assert {r.source_unit_id for r in rows} == {f"tx:{c.county_fips}" for c in build_tx_crosswalk(COUNTIES).values()} | {"tx:call-centers", "tx:state-office", STATE_UNIT_ID}
    assert csv_month(SEP26.read_text(encoding="utf-8-sig")) == "2026-09"


def test_september_2025_crosstab():
    # County_Table.csv exported through the dashboard UI on 2026-10-23 with the Month filter on September 2025
    # (UTF-16, tab-separated, one row per county). Read by eye from the dashboard: ANDERSON Individuals: Age 60-64 362,
    # Age 65+ 768, Total SNAP Payments $1,171,738; BEXAR 11,699, 28,974, $49,892,953. The file's Total row:
    # 1,632,777 cases, 3,552,204 individuals, $617,154,490.
    m = _meta(SEP25)
    data = SEP25.read_bytes()
    assert data[:2] == b"\xff\xfe"
    text = decode_dashboard_text(data)
    assert is_crosstab(text) and not is_crosstab(SEP26.read_text(encoding="utf-8-sig"))
    rows = parse_crosstab_csv(text, vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)
    check_unique(rows)
    assert {r.month for r in rows} == {"2025-09"}
    assert [_one(rows, ANDERSON, "2025-09", mm).value for mm in ("persons_age_60_64", "persons_age_65p", "benefits_usd")] == [362, 768, 1171738]
    assert [_one(rows, "tx:48029", "2025-09", mm).value for mm in ("persons_age_60_64", "persons_age_65p", "benefits_usd")] == [11699, 28974, 49892953]
    assert _one(rows, ANDERSON, "2025-09", "persons").flags == ("month_end_count",)
    st = _one(rows, STATE_UNIT_ID, "2025-09", "persons")
    assert (st.value, st.source_unit_name, st.flags) == (3552204, "Total", ("state_total", "month_end_count"))
    assert _one(rows, STATE_UNIT_ID, "2025-09", "households").value == 1632777
    assert _one(rows, STATE_UNIT_ID, "2025-09", "benefits_usd").value == 617154490
    assert _one(rows, "tx:call-centers", "2025-09", "households").county_fips is None
    assert _one(rows, "tx:state-office", "2025-09", "persons").flags == ("not_reported", "month_end_count")
    assert {r.source_unit_id for r in rows} == {f"tx:{c.county_fips}" for c in build_tx_crosswalk(COUNTIES).values()} | {"tx:call-centers", "tx:state-office", STATE_UNIT_ID}
    assert csv_month(text) == "2025-09"


def test_crosstab_and_url_csv_agree_for_september_2026():
    # The same month exported both ways: the URL CSV fetched 2026-10-13 (a fixture) and the UI crosstab of
    # 2026-10-23, which lives in the committed archive rather than the fixtures (one crosstab fixture is enough).
    m = _meta(SEP26)
    a = parse_dashboard_csv(SEP26.read_text(encoding="utf-8-sig"), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)
    archived = Path(__file__).resolve().parents[1] / "data" / "raw" / "tx" / "2026-10-23" / "County_Table_2026-09.csv"
    if not archived.exists():
        pytest.skip("the September 2026 crosstab is in data/raw, not the fixtures")
    b = parse_crosstab_csv(decode_dashboard_text(archived.read_bytes()), vintage="2026-10-23", raw_sha256="x", county_codes_path=COUNTIES)
    va = {(r.source_unit_id, r.measure): r.value for r in a}
    vb = {(r.source_unit_id, r.measure): r.value for r in b}
    assert va == vb and len(va) == 257 * 8  # 254 counties, Call Center, the State Office's null rows, the state row


def test_crosstab_refusals():
    text = decode_dashboard_text(SEP25.read_bytes())
    with pytest.raises(ParseError, match="expected one"):
        parse_crosstab_csv(text.replace("September 2025\tANDERSON", "August 2025\tANDERSON"), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="eleven columns"):
        parse_crosstab_csv(text.replace("Number of Cases", "Number of Households", 1), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="not a Texas county"):
        parse_crosstab_csv(text.replace("\tANDERSON\t", "\tANDERSEN\t"), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="value"):
        parse_crosstab_csv(text.replace("\tANDERSON\t3,498\t", "\tANDERSON\t3,498.5\t"), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="no All or Total row"):
        parse_crosstab_csv("\n".join(l for l in text.splitlines() if not l.startswith("September 2025\tTotal\t")) + "\n", vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    bad = text.replace("\tANDERSON\t3,498\t", "\tANDERSON\t3,499\t")
    rows = parse_crosstab_csv(bad, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    assert "component_mismatch" in _one(rows, STATE_UNIT_ID, "2025-09", "households").flags


def test_every_texas_unit_has_a_row_for_every_month_in_both_shapes(aug25):
    # The grid rule (AGENTS.md): absent units get a null not_reported row. A workbook month and a
    # dashboard month hold the same 257 units times 8 measures.
    m = _meta(SEP26)
    dash = parse_dashboard_csv(SEP26.read_text(encoding="utf-8-sig"), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)
    units = {r.source_unit_id for r in aug25}
    assert {r.source_unit_id for r in dash} == units and len(units) == 254 + 3
    for rows in (aug25, dash):
        assert len({(r.source_unit_id, r.measure) for r in rows}) == 257 * 8 == len(rows)


def test_no_fixture_row_of_either_shape_is_a_series_break(aug25):
    # The workbooks end at August 2025 and the dashboard starts at September. The count does not
    # change there (docs/sources/tx.md), so the last workbook month and the first dashboard month
    # carry the same flags, and no row of any fixture, workbook or dashboard, is a series break.
    sep25 = parse_crosstab_csv(decode_dashboard_text(SEP25.read_bytes()), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    sep26 = parse_dashboard_csv(SEP26.read_text(encoding="utf-8-sig"), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    assert _one(aug25, ANDERSON, "2025-08", "persons").flags == _one(sep25, ANDERSON, "2025-09", "persons").flags == ("month_end_count",)
    assert _one(aug25, STATE_UNIT_ID, "2025-08", "persons").flags == _one(sep25, STATE_UNIT_ID, "2025-09", "persons").flags
    rows = [*aug25, *_workbook(JUL25, expected_month="2025-07"), *_workbook(NOV22), *sep25, *sep26]
    assert {r.month for r in rows} == {"2022-11", "2025-07", "2025-08", "2025-09", "2026-09"}
    assert not [r for r in rows if "series_break" in r.flags]


def test_the_first_dashboard_month_is_not_a_series_break():
    for month in ("September 2025", "October 2025"):
        text = SEP26.read_text(encoding="utf-8-sig").replace("September 2026", month)
        rows = parse_dashboard_csv(text, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
        assert {r.flags for r in rows if r.source_unit_id == ANDERSON} == {("month_end_count",)}
        assert not [r for r in rows if "series_break" in r.flags]


def test_csv_refusals():
    text = SEP26.read_text(encoding="utf-8-sig")
    with pytest.raises(ParseError, match="expected one"):
        parse_dashboard_csv(text.replace("ANDERSON,Number of Cases,September 2026", "ANDERSON,Number of Cases,August 2026"), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="unknown measure"):
        parse_dashboard_csv(text.replace("Number of Cases", "Number of Households", 1), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="not a Texas county"):
        parse_dashboard_csv(text.replace("ANDERSON,", "ANDERSEN,"), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="header is"):
        parse_dashboard_csv("a,b,c,d\n", vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    without_anderson = "\n".join(l for l in text.splitlines() if not l.startswith("ANDERSON,")) + "\n"
    with pytest.raises(ParseError, match="counties missing: \\['Anderson'"):
        parse_dashboard_csv(without_anderson, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    bad = text.replace('ANDERSON,Number of Cases,September 2026,"2,985"', "").replace('ANDERSON,Number of Cases,September 2026,"2,973"', 'ANDERSON,Number of Cases,September 2026,"2,974"')
    rows = parse_dashboard_csv(bad, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    assert "component_mismatch" in _one(rows, STATE_UNIT_ID, "2026-09", "households").flags


def test_workbook_refusals():
    import xlrd  # noqa: F401  (the .xls route)

    data = JUL25.read_bytes()
    with pytest.raises(ParseError, match="title says 2025-07, the file name says 2025-06"):
        parse_workbook(data, vintage="x", raw_sha256="x", expected_month="2025-06", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="neither an .xls nor an .xlsx"):
        parse_workbook(b"not a workbook", vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_workbook_file_month_reads_every_archived_name_shape():
    # Names as archived: a Wayback timestamp, then HHSC's own name with the month cut to three
    # letters, spelled out, or "sept"; "eligable" in two months of 2024; "by=county" once.
    assert workbook_file_month("20230727153436_snap-cases-eligible-ind-by-county-sept-2022.xls") == "2022-09"
    assert workbook_file_month("20250221160433_snap-cases-eligable-ind-county-jan-2024.xls") == "2024-01"
    assert workbook_file_month("20250901213146_snap-cases-eligible-ind-by=county-june-2025.xls") == "2025-06"
    assert workbook_file_month("20250901213152_snap-cases-eligible-ind-by-county-july-2025.xlsx") == "2025-07"
    assert workbook_file_month("20230727132616_snap-cases-eligible-ind-by-county-march-2023.xls") == "2023-03"
    assert workbook_file_month("20251028011416_snap-cases-eligible-ind-by-county-aug-2025.xls") == "2025-08"
    for bad in ("snap-cases-eligible-ind-by-county.xls", "snap-cases-eligible-ind-by-county-fall-2025.xls", "snap-cases-2025-08.xls"):
        with pytest.raises(ParseError, match="does not end in a month and year"):
            workbook_file_month(bad)


def _command_archive(tmp_path, monkeypatch):
    """The parse command pointed at an archive under tmp_path, with the Census fixture for the
    counties: (cmd, store, written)."""
    import datetime as dt

    from snap_panel.commands import tx as cmd
    from snap_panel.fetch.archive import archive_bytes
    from snap_panel.parse import tx as parser

    raw = tmp_path / "data" / "raw"
    monkeypatch.setattr(cmd, "RAW_DIR", raw)
    monkeypatch.setattr(cmd, "REPO_ROOT", tmp_path)
    crosswalk = parser.build_tx_crosswalk
    monkeypatch.setattr(parser, "build_tx_crosswalk", lambda path=None: crosswalk(COUNTIES))
    written = {}
    monkeypatch.setattr(cmd, "report", lambda source_id, rows: written.setdefault(source_id, rows) and 0)

    def store(name: str, data: bytes):
        return archive_bytes("tx", f"https://example.org/{name}", data, raw_dir=raw, fetch_date=dt.date(2025, 10, 28), filename=name)

    return cmd, store, written


def test_parse_command_refuses_a_workbook_whose_title_and_file_name_disagree(tmp_path, monkeypatch):
    import argparse

    # The August 2025 workbook (title "... August 2025 Benefit Month") archived under July's name.
    cmd, store, written = _command_archive(tmp_path, monkeypatch)
    store("20251028011416_snap-cases-eligible-ind-by-county-july-2025.xls", AUG25.read_bytes())
    with pytest.raises(ParseError, match="july-2025.xls: .*title says 2025-08, the file name says 2025-07"):
        cmd.parse(argparse.Namespace())
    assert not written


def test_parse_command_reads_a_workbook_whose_title_and_file_name_agree(tmp_path, monkeypatch):
    import argparse

    cmd, store, written = _command_archive(tmp_path, monkeypatch)
    store(AUG25.name, AUG25.read_bytes())
    assert cmd.parse(argparse.Namespace()) == 0
    assert {r.month for r in written["tx"]} == {"2025-08"}


def test_name_keys_join_the_spellings():
    cw = build_tx_crosswalk(COUNTIES)
    assert cw[name_key("DE WITT")].name == "DeWitt" and cw[name_key("De Witt")].county_fips == "48123"
    assert cw[name_key("MCLENNAN")].name == "McLennan" and cw[name_key("La Salle")].name == "La Salle"
    assert len(cw) == 254


def test_import_rules():
    assert url_for_import(Path("County_SNAP.csv")).endswith("County_SNAP.csv")
    assert url_for_import(Path("SNAP_Web_Report_County_SNAP (3).csv")).endswith("County_SNAP.csv")
    with pytest.raises(ValueError):
        url_for_import(Path("County_SNAP.xlsx"))
    assert filename_for_import(Path("x.csv"), SEP26.read_bytes()) == "County_SNAP_2026-09.csv"
    with pytest.raises(ValueError, match="exactly one"):
        filename_for_import(Path("x.csv"), b"County,Measure Names,x,y\nA,Number of Cases,September 2026,1\nA,Number of Cases,August 2026,1\n")


def test_a_workbook_row_left_out_or_repeated_is_refused(monkeypatch):
    # The July 2025 workbook's cached values do not survive a rewrite, so its rows are edited as read.
    rows = tx.read_rows(JUL25.read_bytes(), "july")
    (i,) = [i for i, r in enumerate(rows) if r[0] == "Andrews"]

    def parse(edited):
        monkeypatch.setattr(tx, "read_rows", lambda data, label: edited)
        return parse_workbook(b"", vintage="x", raw_sha256="x", county_codes_path=COUNTIES)

    assert _one(parse(rows), "tx:48003", "2025-07", "persons").value == 1571
    with pytest.raises(ParseError, match=r"counties missing: \['Andrews'\]"):
        parse(rows[:i] + rows[i + 1 :])
    with pytest.raises(ParseError, match="Andrews: appears twice"):
        parse(rows[:i] + [rows[i]] + rows[i:])


def test_a_dashboard_line_repeated_or_left_out_is_refused():
    kw = {"vintage": "x", "raw_sha256": "x", "county_codes_path": COUNTIES}
    csv_lines = SEP26.read_text(encoding="utf-8-sig").splitlines(True)
    assert csv_lines[2].startswith("ANDERSON,Number of Eligible Individuals,")
    with pytest.raises(ParseError, match="line 4: ANDERSON Number of Eligible Individuals appears twice"):
        parse_dashboard_csv("".join(csv_lines[:3] + csv_lines[2:]), **kw)
    with pytest.raises(ParseError, match=r"ANDERSON lacks \['persons'\]"):
        parse_dashboard_csv("".join(csv_lines[:2] + csv_lines[3:]), **kw)
    crosstab = decode_dashboard_text(SEP25.read_bytes()).splitlines(True)
    (i,) = [i for i, line in enumerate(crosstab) if "\tANDERSON\t" in line]
    with pytest.raises(ParseError, match="ANDERSON appears twice"):
        parse_crosstab_csv("".join(crosstab[: i + 1] + crosstab[i:]), **kw)
