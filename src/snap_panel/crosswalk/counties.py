"""County FIPS lookup from the archived Census 2020 county codes file."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from snap_panel.fetch.archive import read_log
from snap_panel.paths import RAW_DIR, REPO_ROOT


@dataclass(frozen=True)
class County:
    state_fips: str
    county_fips: str  # five digits
    name: str  # as Census prints it, e.g. "Albany County"
    class_code: str


def latest_county_codes_path(raw_dir: Path | None = None) -> Path:
    log = read_log((raw_dir or RAW_DIR) / "fetch_log.jsonl")
    recs = [r for r in log if r.source_id == "census_county_codes" and r.path]
    if not recs:
        raise FileNotFoundError("no archived census_county_codes file; run `snap-panel fetch census`")
    return REPO_ROOT / recs[-1].path


def load_counties(path: Path | None = None) -> list[County]:
    path = path or latest_county_codes_path()
    out = []
    with path.open(encoding="utf-8") as fh:
        header = fh.readline().rstrip("\n").split("|")
        if header[:5] != ["STATE", "STATEFP", "COUNTYFP", "COUNTYNS", "COUNTYNAME"]:
            raise ValueError(f"{path}: unexpected header {header}")
        for line in fh:
            parts = line.rstrip("\n").split("|")
            if len(parts) < 6:
                continue
            out.append(County(state_fips=parts[1], county_fips=parts[1] + parts[2], name=parts[4], class_code=parts[5]))
    return out


def counties_for_state(state_fips: str, path: Path | None = None) -> dict[str, County]:
    """County name (without the ' County' suffix) -> County, for one state."""
    out = {}
    for c in load_counties(path):
        if c.state_fips == state_fips:
            short = c.name[: -len(" County")] if c.name.endswith(" County") else c.name
            out[short] = c
    return out
