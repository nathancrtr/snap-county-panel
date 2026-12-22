from pathlib import Path

import pytest

from snap_panel.paths import INVENTORY_CSV
from snap_panel.registry import COLUMNS, RegistryError, load_registry


def test_inventory_loads_with_expected_sources():
    reg = load_registry(INVENTORY_CSV)
    assert "fns_state_monthly" in reg
    assert reg["ny"].state_fips == "36"
    assert reg["ny"].monthly_county_confirmed
    assert not reg["wa"].monthly_county_confirmed
    assert reg["la"].extra_measures == ("applications_certified", "applications_rejected", "closures_by_reason")
    confirmed = [s for s in reg.values() if s.monthly_county_confirmed]
    # The first sixteen, North Carolina (docs/sources/nc.md), Texas, Michigan, Missouri and Pennsylvania
    # (confirmed 2026-10-13), the five confirmed 2026-10-15 (Hawaii, Massachusetts,
    # Maine, South Dakota, Connecticut), and the five from the second run the same day: Iowa, Kansas,
    # Utah, Vermont, and Kentucky (confirmed_no_pre_period: a rolling twelve-month dashboard), and
    # Montana (confirmed 2026-10-24, once `fetch mt` read its dashboard through the session API), and
    # Virginia (confirmed 2026-10-29: VDSS's monthly locality workbooks, January 2024 on, docs/sources/va.md),
    # and the three confirmed 2026-12-01, when the last unverified rows were opened: Maryland, Alabama and
    # Georgia (households and issuance only). Washington, opened the same day, is annual_only.
    assert len(confirmed) == 36
    assert all(reg[s].monthly_county_confirmed for s in ("tx", "mi", "mo", "pa", "hi", "ma", "me", "sd", "ct", "ia", "ks", "ut", "vt", "ky", "mt", "va", "md", "al", "ga"))
    assert not any(reg[s].monthly_county_confirmed for s in ("de", "nh", "nv", "dc", "ri", "nm", "id", "ak", "nd", "ok", "ar", "ne", "wv", "wy", "wa"))
    assert len(reg) == 64  # the federal and supporting inputs (the State Options Report and the county boundary file added 2026-10-23, Census's file of Connecticut's towns by planning region 2026-12-04, its file of cities 2026-12-22) plus 50 states and DC


def _write(tmp_path: Path, rows: list[str]) -> Path:
    p = tmp_path / "inv.csv"
    p.write_text(",".join(COLUMNS) + "\n" + "\n".join(rows) + "\n")
    return p


def test_duplicate_id_rejected(tmp_path):
    p = _write(tmp_path, ["x,X,,state,confirmed,persons,county,pdf,,,,,false,"] * 2)
    with pytest.raises(RegistryError, match="duplicate"):
        load_registry(p)


def test_bad_status_rejected(tmp_path):
    p = _write(tmp_path, ["x,X,,state,maybe,persons,county,pdf,,,,,false,"])
    with pytest.raises(RegistryError, match="status"):
        load_registry(p)


def test_bad_fips_rejected(tmp_path):
    p = _write(tmp_path, ["x,X,360,state,confirmed,persons,county,pdf,,,,,false,"])
    with pytest.raises(RegistryError, match="state_fips"):
        load_registry(p)


def test_column_drift_rejected(tmp_path):
    p = tmp_path / "inv.csv"
    p.write_text("source_id,jurisdiction\nx,X\n")
    with pytest.raises(RegistryError, match="columns"):
        load_registry(p)


@pytest.mark.parametrize("lag", ["0", "-5", "4.5", "six"])
def test_bad_lag_days_rejected(tmp_path, lag):
    p = _write(tmp_path, [f"x,X,,state,confirmed,persons,county,pdf,,,,,false,{lag}"])
    with pytest.raises(RegistryError, match="lag_days"):
        load_registry(p)


def test_lag_days_read_as_days_or_none(tmp_path):
    p = _write(tmp_path, ["x,X,,state,confirmed,persons,county,pdf,,,,,false,45", "y,Y,,state,confirmed,persons,county,pdf,,,,,false,"])
    reg = load_registry(p)
    assert (reg["x"].lag_days, reg["y"].lag_days) == (45, None)
