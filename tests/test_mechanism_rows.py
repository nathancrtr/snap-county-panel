import datetime as dt

import pytest

from snap_panel.parse.common import MechanismRow, ParseError, write_mechanism


def _row(**kw):
    base = dict(
        state_fips="06", county_fips="06001", source_unit_id="ca:01", source_unit_name="Alameda",
        period_type="quarter", period_start=dt.date(2025, 7, 1), period_end=dt.date(2025, 9, 30),
        measure="churn_pct", value=11.4, unit="percent", flags=(), source_id="ca", vintage="2026-10-03", raw_sha256="x",
    )
    return MechanismRow(**{**base, **kw})


def test_round_trip(tmp_path):
    out = write_mechanism("ca", [_row(), _row(source_unit_id="ca:02", county_fips="06003", value=None, flags=("suppressed",))], interim_dir=tmp_path)
    import polars as pl

    df = pl.read_parquet(out)
    assert out.name == "ca_mechanism.parquet" and df.height == 2
    assert df["period_start"][0] == dt.date(2025, 7, 1) and df["value"][1] is None


@pytest.mark.parametrize("kw, msg", [
    ({"period_type": "year"}, "period_type"),
    ({"unit": "ratio"}, "unit"),
    ({"period_end": dt.date(2025, 6, 30)}, "before it starts"),
    ({"value": 114.0}, "not a percentage"),
])
def test_refuses_bad_rows(kw, msg):
    with pytest.raises(ParseError, match=msg):
        _row(**kw)


def test_refuses_duplicates(tmp_path):
    with pytest.raises(ParseError, match="duplicate"):
        write_mechanism("ca", [_row(), _row(value=12.0)], interim_dir=tmp_path)
