"""California county codes -> county FIPS.

CDSS numbers the 58 counties 01 to 58 in alphabetical order ("01" Alameda,
"58" Yuba) and uses "00" for the statewide row. Census county FIPS codes for
California are the odd numbers 001 to 115 in the same order, so code n is
county 06 + (2n - 1). The rule is not trusted on its own: the crosswalk is
built from the Census county list, and the parsers compare the county name
each CDSS file prints against the Census name for that code.

The dashboard workbook carries FIPS as "US-06001"; `code_for_dashboard_fips`
maps it back to the CDSS code so both files key on one unit id.
"""

from __future__ import annotations

from pathlib import Path

from snap_panel.crosswalk.counties import County, counties_for_state

STATE_FIPS = "06"
STATE_CODE = "00"
STATE_ROW_NAME = "Statewide"
N_COUNTIES = 58


class CrosswalkError(ValueError):
    pass


def build_ca_crosswalk(county_codes_path: Path | None = None) -> dict[str, tuple[str, County]]:
    """CDSS county code "01".."58" -> (printed name, Census County).

    Refuses a county list that is not 58 counties with odd FIPS codes 001-115."""
    counties = counties_for_state(STATE_FIPS, county_codes_path)
    out: dict[str, tuple[str, County]] = {}
    for name, c in counties.items():
        n = int(c.county_fips[2:])
        if n % 2 == 0:
            raise CrosswalkError(f"CA county {name} has even FIPS {c.county_fips}; the code rule does not hold")
        out[f"{(n + 1) // 2:02d}"] = (name, c)
    expected = {f"{n:02d}" for n in range(1, N_COUNTIES + 1)}
    if set(out) != expected:
        raise CrosswalkError(f"CA county list does not give codes 01-58: missing {sorted(expected - set(out))}, extra {sorted(set(out) - expected)}")
    return dict(sorted(out.items()))


def code_for_dashboard_fips(fips: str) -> str:
    """"US-06001" -> "01". Raises on anything else."""
    if not (isinstance(fips, str) and fips.startswith("US-" + STATE_FIPS) and len(fips) == 8 and fips[3:].isdigit()):
        raise CrosswalkError(f"not a California dashboard FIPS: {fips!r}")
    n = int(fips[5:])
    if n % 2 == 0 or not 1 <= n <= 2 * N_COUNTIES - 1:
        raise CrosswalkError(f"not a California county FIPS: {fips!r}")
    return f"{(n + 1) // 2:02d}"
