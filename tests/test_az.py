"""Arizona: three archived bulletins (August 2024, July 2025 and August 2026) read by eye, the row
grammar against synthetic pages, and the import rules."""

import json
from pathlib import Path

import pytest

from snap_panel.crosswalk.az import build_az_crosswalk
from snap_panel.fetch.az import month_from_name, url_for_import
from snap_panel.parse import az
from snap_panel.parse.az import STATE_UNIT_ID, detail_page_texts, parse_detail_text, parse_pdf
from snap_panel.parse.common import ParseError, check_unique

FIX = Path(__file__).parent / "fixtures" / "az"
COUNTIES = Path(__file__).parent / "fixtures" / "census" / "national_county2020_az.txt"
AUG24 = FIX / "dbme-statistical_bulletin-08-2024.pdf"
JUL25 = FIX / "dbme-statistical_bulletin-07-2025.pdf"
AUG26 = FIX / "dbme-StatisticalBulletin-8-2026.pdf"


def _meta(path: Path) -> dict:
    return json.loads(path.with_suffix(".json").read_text())


def _parse(path: Path):
    m = _meta(path)
    return parse_pdf(path.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], expected_month=month_from_name(path.name), county_codes_path=COUNTIES)


def _one(rows, unit, month, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


@pytest.fixture(scope="module")
def jul25():
    return _parse(JUL25)


def test_july_2025_bulletin_cells(jul25):
    # Page 6 of the July 2025 bulletin, "July 2025 SNAP Detail", read by eye:
    # Region Maricopa 234,052 474,490 266,458 208,032 $86,669,714; Northern Apache 10,374 21,662 13,370 8,292 $3,955,476;
    # La Paz 1,855 3,169 2,129 1,040 $543,259; Santa Cruz 4,941 11,153 6,584 4,569 $1,763,906;
    # Grand Total 455,652 908,989 534,918 374,071 $162,481,089.
    check_unique(jul25)
    assert len(jul25) == 16 * 5 and {r.month for r in jul25} == {"2025-07"}
    m = _one(jul25, "az:04013", "2025-07", "households")
    assert (m.value, m.source_unit_name, m.flags, m.county_fips) == (234052, "Maricopa", (), "04013")
    assert _one(jul25, "az:04013", "2025-07", "persons_children").value == 208032
    assert _one(jul25, "az:04001", "2025-07", "benefits_usd").value == 3955476
    assert _one(jul25, "az:04012", "2025-07", "persons").value == 3169  # La Paz
    assert _one(jul25, "az:04023", "2025-07", "persons_adults").value == 6584  # Santa Cruz
    st = _one(jul25, STATE_UNIT_ID, "2025-07", "persons")
    assert (st.value, st.flags, st.county_fips, st.source_unit_name) == (908989, ("state_total",), None, "GrandTotal")
    assert _one(jul25, STATE_UNIT_ID, "2025-07", "benefits_usd").value == 162481089
    assert _one(jul25, STATE_UNIT_ID, "2025-07", "households").value == 455652


def test_august_2026_bulletin_cells():
    # Page 5 of the August 2026 bulletin (eight pages, county detail after a 5 year chart):
    # Greenlee 203 396 238 158 $65,591; Grand Total 253,764 492,065 290,771 201,294 $82,948,889.
    rows = _parse(AUG26)
    assert _one(rows, "az:04011", "2026-08", "households").value == 203
    assert _one(rows, "az:04011", "2026-08", "benefits_usd").value == 65591
    assert _one(rows, STATE_UNIT_ID, "2026-08", "persons").value == 492065
    assert _one(rows, STATE_UNIT_ID, "2026-08", "persons_adults").value == 290771
    assert not [r for r in rows if "component_mismatch" in r.flags]


def test_gilas_adults_and_children_of_august_2024_are_a_spike():
    # Page 6 of the August 2024 bulletin: Central Gila 5,288 10,301 7,108 3,193 $1,754,952;
    # Greenlee 394 801 468 333 $146,717; Grand Total 473,011 956,251 556,245 400,006 $171,170,353.
    rows = _parse(AUG24)
    got = {m: _one(rows, "az:04007", "2024-08", m) for m in ("households", "persons", "persons_adults", "persons_children", "benefits_usd")}
    assert {m: r.value for m, r in got.items()} == {"households": 5288, "persons": 10301, "persons_adults": 7108, "persons_children": 3193, "benefits_usd": 1754952}
    assert {m: r.flags for m, r in got.items()} == {"households": (), "persons": (), "persons_adults": ("unexplained_spike",),
                                                    "persons_children": ("unexplained_spike",), "benefits_usd": ()}
    assert sum("unexplained_spike" in r.flags for r in rows) == 2
    assert _one(rows, "az:04011", "2024-08", "persons_children").value == 333
    assert _one(rows, STATE_UNIT_ID, "2024-08", "persons_adults").flags == ("state_total",)


def _gila_page(month_heading: str, adults: int, children: int):
    rows = [(r, n, 3040, adults + children, adults, children, 878173) if n == "Gila" else (r, n, *v) for r, n, *v in COUNTY_ROWS]
    return _page(rows, heading=f"{month_heading} SNAP Detail")[0]


def test_gilas_adults_and_children_of_may_2026_are_a_spike(monkeypatch):
    # Page 5 of the May 2026 bulletin: Central Gila 3,040 5,670 4,120 1,550 $878,173. The other rows here are made up.
    monkeypatch.setattr(az, "detail_page_texts", lambda data: [_gila_page("May 2026", 4120, 1550)])
    rows = parse_pdf(b"", vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    assert {(r.source_unit_id, r.month, r.measure, r.value) for r in rows if r.flags == ("unexplained_spike",)} == {
        ("az:04007", "2026-05", "persons_adults", 4120), ("az:04007", "2026-05", "persons_children", 1550)}
    # The same row in another month carries nothing.
    monkeypatch.setattr(az, "detail_page_texts", lambda data: [_gila_page("June 2026", 4120, 1550)])
    assert not [r for r in parse_pdf(b"", vintage="x", raw_sha256="x", county_codes_path=COUNTIES) if "unexplained_spike" in r.flags]


def test_a_named_spike_printed_otherwise_stops_the_parse(monkeypatch):
    monkeypatch.setattr(az, "detail_page_texts", lambda data: [_gila_page("May 2026", 4121, 1549)])
    with pytest.raises(ParseError, match="Gila persons_adults 2026-05 prints 4121, and SPIKE_CELLS names 4120"):
        parse_pdf(b"", vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    monkeypatch.setattr(az, "detail_page_texts", lambda data: [_gila_page("August 2024", 7108, 3913)])
    with pytest.raises(ParseError, match="Gila persons_children 2024-08 prints 3913, and SPIKE_CELLS names 3193"):
        parse_pdf(b"", vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_detail_page_is_found_by_heading_not_number():
    assert len(detail_page_texts(JUL25.read_bytes())) == 1
    assert len(detail_page_texts(AUG26.read_bytes())) == 1
    with pytest.raises(ParseError, match="file name says 2025-08"):
        parse_pdf(JUL25.read_bytes(), vintage="x", raw_sha256="x", expected_month="2025-08", county_codes_path=COUNTIES)

# The July 2025 county page's shape. Only the rows quoted from the bulletin are real; the
# rest are made to add up so the region and grand totals check. The Maricopa row begins
# with "Region", the column header leaking onto the line, as in every bulletin.
COUNTY_ROWS = [
    ("Region", "Maricopa", 234052, 474490, 280000, 194490, 85000000),
    ("Northern", "Apache", 10374, 21662, 13370, 8292, 3955476),
    (None, "Coconino", 8303, 17000, 10000, 7000, 3000000),
    (None, "Mohave", 20000, 40000, 24000, 16000, 7000000),
    (None, "Navajo", 12000, 25000, 15000, 10000, 4500000),
    ("Central", "Gila", 5000, 10000, 6000, 4000, 1800000),
    (None, "La Paz", 2000, 4000, 2400, 1600, 700000),
    (None, "Pinal", 30000, 62000, 36000, 26000, 11000000),
    (None, "Yavapai", 15000, 30000, 18000, 12000, 5400000),
    (None, "Yuma", 25000, 52000, 30000, 22000, 9300000),
    ("Southern", "Cochise", 12000, 24000, 14000, 10000, 4300000),
    (None, "Graham", 3000, 6500, 3800, 2700, 1150000),
    (None, "Greenlee", 400, 800, 480, 320, 140000),
    (None, "Pima", 75000, 150000, 90000, 60000, 27000000),
    (None, "SantaCruz", 3523, 7500, 4000, 3500, 1300000),  # 455,652 households in all
]


def _fmt(h, p, a, c, i):
    return f"{h:,} {p:,} {a:,} {c:,} ${i:,} ${i / h:,.2f} ${i / p:,.2f}"


def _page(rows=COUNTY_ROWS, heading="July 2025 SNAP Detail"):
    lines = ["SNAP Cases rolling 10 year view 2016 2017 2018 Cases", heading,
             "Households Persons Adults Children TotalIssuance Issuance/ Issuance/", "Household Person"]
    region_sum = None
    grand = [0] * 5
    for region, name, *vals in rows:
        if region:
            if region_sum:
                lines.append("Total " + _fmt(*region_sum))
            region_sum = [0] * 5
        lines.append((f"{region} " if region else "") + f"{name} " + _fmt(*vals))
        for k, v in enumerate(vals):
            region_sum[k] += v
            grand[k] += v
    lines.append("Total " + _fmt(*region_sum))
    lines.append("Grand Total " + _fmt(*grand))
    return "\n".join(lines), tuple(grand)


def test_rows_from_the_note_parse():
    text, grand = _page()
    month, values, total = parse_detail_text(text, where="t", county_codes_path=COUNTIES)
    assert month == "2025-07"
    assert values["Apache"] == (10374, 21662, 13370, 8292, 3955476)
    assert values["La Paz"] == (2000, 4000, 2400, 1600, 700000) and values["Santa Cruz"][0] == 3523
    assert total == grand and total[0] == 455652
    assert len(values) == 15


def test_the_column_header_is_read_and_must_precede_the_rows_in_order():
    # The header moved six lines down and two columns swapped: both must refuse, not parse unchanged.
    text, _ = _page()
    header = "Households Persons Adults Children TotalIssuance Issuance/ Issuance/"
    lines = text.splitlines()
    i = lines.index(header)
    moved = "\n".join(lines[:i] + lines[i + 1 : i + 7] + [header] + lines[i + 7 :])
    with pytest.raises(ParseError, match="a county row before the column header"):
        parse_detail_text(moved, where="t", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="column header .* is not"):
        parse_detail_text(text.replace("Households Persons", "Persons Households", 1), where="t", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="a county row before the column header"):
        parse_detail_text(text.replace(header + "\n", "", 1), where="t", county_codes_path=COUNTIES)


def test_a_caption_mentioning_households_above_the_table_is_not_the_header():
    # The check must not bind to the first line containing "Households".
    text, grand = _page()
    captioned = text.replace("July 2025 SNAP Detail\n", "July 2025 SNAP Detail\nSNAP Households and Persons by County\n", 1)
    month, values, total = parse_detail_text(captioned, where="t", county_codes_path=COUNTIES)
    assert month == "2025-07" and total == grand


def test_refusals():
    text, _ = _page()
    with pytest.raises(ParseError, match="persons .* is not adults"):
        parse_detail_text(text.replace("Apache 10,374 21,662", "Apache 10,374 21,663"), where="t", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="not the sum of its counties"):
        parse_detail_text(text.replace("Coconino 8,303 17,000 10,000 7,000 $3,000,000", "Coconino 8,304 17,000 10,000 7,000 $3,000,000"), where="t", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="expected 15"):
        parse_detail_text(_page([r for r in COUNTY_ROWS if r[1] != "Greenlee"])[0], where="t", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="names no Arizona county"):
        parse_detail_text(text.replace("Greenlee", "Greenlea"), where="t", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="no '<Month> <Year> SNAP Detail' heading"):
        parse_detail_text(_page(heading="July 2025 TANF Detail")[0], where="t", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="names no Arizona county"):
        # The Maricopa row without its "Region" prefix is still Maricopa; a stray label is not.
        parse_detail_text(text.replace("Region Maricopa", "Eastern Maricopa"), where="t", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="under region"):
        parse_detail_text(text.replace("Northern Apache", "Northern Gila").replace("Central Gila", "Central Apache"), where="t", county_codes_path=COUNTIES)


def test_crosswalk_accepts_both_spellings():
    cw = build_az_crosswalk(COUNTIES)
    assert cw["LaPaz"] is cw["La Paz"] and cw["La Paz"].county_fips == "04012"
    assert cw["SantaCruz"].region == "Southern" and cw["Maricopa"].unit_id == "az:04013"
    assert len({c.county_fips for c in cw.values()}) == 15


def test_import_names_and_urls():
    assert month_from_name("dbme-statistical_bulletin-07-2025.pdf") == "2025-07"
    assert month_from_name("dbme-statistical_bulletin-1-2026.pdf") == "2026-01"
    assert month_from_name("dbme-StatisticalBulletin-8-2026.pdf") == "2026-08"
    assert url_for_import(Path("dbme-StatisticalBulletin-8-2026.pdf")) == "https://des.az.gov/sites/default/files/dl/dbme-StatisticalBulletin-8-2026.pdf"
    # From September 2026 DES files the bulletins under document-center/ with an upper-case
    # prefix: the URL Nathan's browser recorded for the download, 2026-10-24.
    assert month_from_name("DBME-StatisticalBulletin-9-2026.pdf") == "2026-09"
    assert url_for_import(Path("DBME-StatisticalBulletin-9-2026.pdf")) == "https://des.az.gov/sites/default/files/document-center/DBME-StatisticalBulletin-9-2026.pdf"
    for bad in ("dbme-StatisticalBulletin-13-2026.pdf", "dbme-statistical_bulletin-07-2025 (1).pdf", "bulletin.pdf", "dbme-StatisticalBulletin-8-2026.pdf.html", "Dbme-StatisticalBulletin-9-2026.pdf"):
        with pytest.raises(ValueError):
            url_for_import(Path(bad))


def test_parse_reads_every_import_not_the_latest_folder(tmp_path, monkeypatch):
    # Two imports on different days: the series is both, and a month imported twice takes the
    # later copy; --vintage reads the archive as of that date (fixed 2026-10-24).
    import json

    from snap_panel.commands import az as cmd
    from snap_panel import paths

    raw = tmp_path / "data" / "raw"
    raw.mkdir(parents=True)
    lines = [
        {"source_id": "az", "url": "u1", "fetched_at": "x", "fetch_date": "2026-10-13", "path": "data/raw/az/2026-10-13/dbme-StatisticalBulletin-7-2026.pdf", "sha256": "a", "bytes": 1, "status": 0},
        {"source_id": "az", "url": "u2", "fetched_at": "x", "fetch_date": "2026-10-13", "path": "data/raw/az/2026-10-13/dbme-StatisticalBulletin-8-2026.pdf", "sha256": "b", "bytes": 1, "status": 0},
        {"source_id": "az", "url": "u3", "fetched_at": "x", "fetch_date": "2026-10-25", "path": "data/raw/az/2026-10-25/DBME-StatisticalBulletin-9-2026.pdf", "sha256": "c", "bytes": 1, "status": 0},
        {"source_id": "az", "url": "u4", "fetched_at": "x", "fetch_date": "2026-10-25", "path": "data/raw/az/2026-10-25/DBME-StatisticalBulletin-8-2026.pdf", "sha256": "d", "bytes": 1, "status": 0},
        {"source_id": "mn", "url": "u5", "fetched_at": "x", "fetch_date": "2026-10-25", "path": "data/raw/mn/2026-10-25/x.pdf", "sha256": "e", "bytes": 1, "status": 0},
    ]
    rest = {"content_type": "application/pdf", "etag": None, "last_modified": None, "stored": True, "same_as": None, "user_agent": "import"}
    (raw / "fetch_log.jsonl").write_text("".join(json.dumps({**l, **rest}) + "\n" for l in lines))
    monkeypatch.setattr(paths, "RAW_DIR", raw)
    got = {m: r.sha256 for m, r in cmd.bulletins_by_month("az").items()}
    assert got == {"2026-07": "a", "2026-08": "d", "2026-09": "c"}
    assert {m: r.sha256 for m, r in cmd.bulletins_by_month("az", "2026-10-13").items()} == {"2026-07": "a", "2026-08": "b"}


def test_a_county_row_printed_twice_is_refused():
    # Apache prints again in its own region, and the region's Total and the Grand Total count it twice.
    apache = next(r for r in COUNTY_ROWS if r[1] == "Apache")
    i = COUNTY_ROWS.index(apache)
    twice = [*COUNTY_ROWS[: i + 1], ("", *apache[1:]), *COUNTY_ROWS[i + 1 :]]
    with pytest.raises(ParseError, match="Apache appears twice"):
        parse_detail_text(_page(twice)[0], where="t", county_codes_path=COUNTIES)
