"""validate/fns_vintages.py: made-up files, then the two of docs/notes/fns-vintage-2026-10-23.md."""

from pathlib import Path

import polars as pl
import pytest

from snap_panel.validate.fns_vintages import compare


def _file(*cells) -> pl.DataFrame:
    return pl.DataFrame([{"name": n, "level": lv, "month": t, "measure": "persons", "value": v, "flags": list(f)} for n, lv, t, v, f in cells],
                        schema={"name": pl.Utf8, "level": pl.Utf8, "month": pl.Utf8, "measure": pl.Utf8, "value": pl.Int64, "flags": pl.List(pl.Utf8)})


def test_what_happened_to_each_cell():
    before = _file(("A", "state", "2026-05", 100, ()), ("A", "state", "2026-06", 200, ()), ("A", "state", "2026-07", None, ("not_reported",)),
                   ("A", "state", "2026-08", None, ("not_reported",)), ("B", "state", "2026-05", 0, ()), ("B", "state", "2026-06", 50, ()),
                   ("B", "state", "2026-07", None, ("source_defect",)), ("US", "national", "2026-05", 1, ()))
    after = _file(("A", "state", "2026-05", 100, ()), ("A", "state", "2026-06", 150, ()), ("A", "state", "2026-07", 210, ()),
                  ("A", "state", "2026-08", None, ("not_reported",)), ("B", "state", "2026-05", 5, ()), ("B", "state", "2026-06", None, ("not_reported",)),
                  ("B", "state", "2026-07", 60, ()), ("B", "state", "2026-09", 70, ()), ("US", "national", "2026-05", 2, ()))
    c = compare(before, after)
    assert (c.cells, c.both, c.empty, c.defects) == (8, 3, 1, 1)
    assert c.changes.select("name", "month", "before", "after", "change", "pct").rows() == [
        ("A", "2026-06", 200, 150, "revised", -25.0),
        ("A", "2026-07", None, 210, "new", None),
        ("B", "2026-05", 0, 5, "revised", None),
        ("B", "2026-06", 50, None, "withdrawn", None),
        ("B", "2026-09", None, 70, "new", None),
    ]


RAW = Path(__file__).parents[1] / "data" / "raw" / "fns_state_monthly"
OLD, NEW = RAW / "2026-10-02" / "snap-zip-fy69tocurrent-9.zip", RAW / "2026-10-23" / "snap-zip-fy69tocurrent-10.zip"


@pytest.mark.skipif(not (OLD.exists() and NEW.exists()), reason="archive submodule not populated")
def test_the_numbers_of_the_note_of_october_23():
    from snap_panel.parse.fns_state_monthly import parse_zip, to_dataframe

    c = compare(*(to_dataframe(parse_zip(p, vintage="", raw_sha256="")) for p in (OLD, NEW)))
    counts = {(ch, m): n for ch, m, n in c.changes.group_by("change", "measure").len().iter_rows()}
    assert counts == {("new", "persons"): 51, ("new", "households"): 51, ("new", "benefits_usd"): 51,
                      ("revised", "persons"): 3, ("revised", "households"): 3, ("revised", "benefits_usd"): 49}
    # The note compared 12,393 cells with a figure in both; North Dakota's October 2025 persons and households are nulled since.
    assert (c.cells, c.both, c.empty, c.defects) == (12852, 12391, 306, 2)
    assert set(c.changes.filter(pl.col("change") == "new")["month"]) == {"2026-07"}
    row = c.changes.filter((pl.col("name") == "Georgia") & (pl.col("month") == "2026-06") & (pl.col("measure") == "persons")).row(0, named=True)
    assert (row["before"], row["after"], round(row["pct"], 1)) == (1196489, 1354676, 13.2)
