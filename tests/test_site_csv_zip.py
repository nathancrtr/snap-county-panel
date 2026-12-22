"""The panel as CSV (`panel-csv.zip`, site/csv_zip.py): a small panel whose files are written
out by hand here, and the real build's zip read back against panel.parquet and the page's
own files, skipped when data/panel/panel.parquet is absent."""
import csv
import io
import json
import re
import zipfile

import polars as pl
import pytest

from snap_panel.paths import PANEL_DIR, REPO_ROOT
from snap_panel.site import csv_zip
from snap_panel.site.csv_zip import panel_csv_zip
from snap_panel.site.data import SiteDataError

real = pytest.mark.skipif(not (PANEL_DIR / "panel.parquet").exists(), reason="data/panel/panel.parquet not built")

SCHEMA = {"state_fips": pl.String, "county_fips": pl.String, "source_unit_id": pl.String, "month": pl.String, "measure": pl.String,
          "value": pl.Int64, "source_id": pl.String, "vintage": pl.String, "raw_sha256": pl.String, "flags": pl.List(pl.String)}


def _row(state, county, uid, value, source, flags=()):
    return (state, county, uid, "2025-07", "persons", value, source, "2026-01-02", "ab", list(flags))


ROWS = [
    _row("01", "01001", "al:01001", 5, "al", ["series_break", "after_series_break"]),
    _row("01", None, "al:aesap", None, "al", ["suppressed"]),
    _row("01", None, "al:state", 9, "al", ["state_total"]),
    _row("17", "17089", "il:053", 3, "il"),
    _row("17", "17089", "il:114", 4, "il"),
    _row("13", "13001", "ga:13001", 7, "ga"),
    _row("13", None, "ga:99", 1, "ga"),
    _row("01", None, "fns:01", 10, "fns_state_monthly"),
]
NAMES = {"al:01001": "AUTAUGA", "al:aesap": 'Elderly Project, "AESAP"', "il:053": "KANE NORTH", "il:114": "ELGIN"}
COUNTIES = {"01001": "Autauga County", "17089": "Kane County", "13001": "Appling County"}
STATES = {"01": "Alabama", "13": "Georgia", "17": "Illinois"}


def _zip(rows=ROWS) -> bytes:
    return panel_csv_zip(pl.DataFrame(rows, schema=SCHEMA, orient="row"), NAMES, COUNTIES, STATES, panel_sha256="cd" * 32,
                         license_text="Free to use.", cite="Carter. SNAP County Panel.")


def _files(data: bytes) -> dict[str, str]:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
        return {n: z.read(n).decode() for n in z.namelist()}


def test_one_file_a_state_and_one_for_fna_with_names_and_joined_flags():
    files = _files(_zip())
    assert list(files) == ["README.txt", "al.csv", "ga.csv", "il.csv", "fns_state_monthly.csv"]
    head = "state_fips,county_fips,source_unit_id,unit_name,month,measure,value,source_id,vintage,raw_sha256,flags\n"
    # A county's code keeps its zero; a name in capitals is the county's; a null is empty, never 0.
    assert files["al.csv"] == head + (
        "01,01001,al:01001,Autauga County,2025-07,persons,5,al,2026-01-02,ab,series_break;after_series_break\n"
        '01,,al:aesap,"Elderly Project, ""AESAP""",2025-07,persons,,al,2026-01-02,ab,suppressed\n'
        "01,,al:state,Statewide,2025-07,persons,9,al,2026-01-02,ab,state_total\n")
    # A row with no flag ends in an empty cell, not in a pair of quotes.
    assert files["il.csv"].splitlines()[1] == "17,17089,il:053,Kane North,2025-07,persons,3,il,2026-01-02,ab,"
    # Two offices in one county keep names of their own, a county with no name of the source's
    # takes the Census's, and a row with neither keeps its id.
    assert [r["unit_name"] for r in csv.DictReader(io.StringIO(files["il.csv"]))] == ["Kane North", "Elgin"]
    assert [r["unit_name"] for r in csv.DictReader(io.StringIO(files["ga.csv"]))] == ["Appling County", "ga:99"]
    assert [r["unit_name"] for r in csv.DictReader(io.StringIO(files["fns_state_monthly.csv"]))] == ["Alabama"]


def test_the_readme_names_each_file_and_the_build():
    text = _files(_zip())["README.txt"]
    for s in ("  al.csv  Alabama\n", "  ga.csv  Georgia\n", "  fns_state_monthly.csv  FNA's state totals\n", "cd" * 32, "Free to use.", "keep their id: ga:99.",
              "Cite as: Carter. SNAP County Panel."):
        assert s in text, s


def test_the_bytes_depend_on_the_rows_alone():
    assert _zip() == _zip()
    assert _zip() != _zip(ROWS[:-1])
    # No clock in it: two builds a second apart would agree by luck, so the dates are read.
    with zipfile.ZipFile(io.BytesIO(_zip())) as z:
        assert {e.date_time for e in z.infolist()} == {(1980, 1, 1, 0, 0, 0)}


def test_a_file_too_long_for_a_worksheet_is_refused(monkeypatch):
    monkeypatch.setattr(csv_zip, "MAX_ROWS", 3)
    _zip()  # Alabama's three rows fill it
    monkeypatch.setattr(csv_zip, "MAX_ROWS", 2)
    with pytest.raises(SiteDataError, match=r"al\.csv would have 3 rows, over the 2"):
        _zip()


def test_the_drawn_page_links_the_zip_as_the_html_does():
    # app.js needs a browser to run, so its part is read here and checked by rendering.
    app = (REPO_ROOT / "site" / "app.js").read_text(encoding="utf-8")
    assert "home.data.csv.sentence" in app and "home.data.csv.download" in app and "`${DATA}panel-csv.zip`" in app


@real
def test_the_real_zip_holds_the_panel_row_for_row_under_the_pages_names(real_build):
    panel = pl.read_parquet(real_build.dir / "panel.parquet")
    parts = []
    with zipfile.ZipFile(real_build.dir / "panel-csv.zip") as z:
        for n in z.namelist():
            if n != "README.txt":
                d = pl.read_csv(z.read(n), schema_overrides={c: pl.String for c in panel.columns if c != "value"} | {"value": pl.Int64, "unit_name": pl.String})
                assert d["source_id"].unique().to_list() == [n.removesuffix(".csv")]
                parts.append(d)
    table = pl.concat(parts)
    key = ["source_id", "source_unit_id", "month", "measure"]
    assert table.drop("unit_name").sort(key).equals(panel.with_columns(pl.col("flags").list.join(";").replace("", None)).sort(key))
    # Every unit with a page carries the name its page has; no row is without one.
    assert table["unit_name"].null_count() == 0
    named = dict(table.select("source_unit_id", "unit_name").unique().iter_rows())
    assert len(named) == panel["source_unit_id"].n_unique()  # one name a unit
    pages = {u["source_unit_id"]: u["name"] for p in (real_build.dir / "states").glob("*.json") for u in json.loads(p.read_text())["units"]}
    assert len(pages) > 2000 and {u: named[u] for u in pages} == pages
    assert not [n for n in named.values() if re.match(r"[=+\-@]", n)]  # nothing a spreadsheet reads as a formula
