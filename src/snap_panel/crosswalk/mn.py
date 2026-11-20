"""Minnesota DHS SNAP workbook units -> county FIPS.

DHS lists 87 units per month by its own county code, plus an OTHER row. The
codes number the 87 counties alphabetically, 1 Aitkin to 87 Yellow Medicine,
and Census FIPS numbers them the same way with odd numbers, so code n is FIPS
27 followed by 2n - 1. Two joint agencies take one row each and the counties
they absorbed are gone from the list: code 74 `MNPRAIRIE` is Dodge (20),
Steele (74) and Waseca (81) ("Counties 20 and 81 deleted and combined with
County 74 Eff Jul 2015"), and code 61 `WPHS` (Western Prairie Human Services)
is Grant (26) and Pope (61), from January 2022. Three tribal units administer
their own caseloads and overlap county geography: 88 `MILLE-LACS-BAND TRIBE`,
92 `WHITE EARTH NATION` and `93` `RED LAKE INDIAN RESV` (the last code is the
string '93' in every sheet). Their `county_fips` is None and nothing is
allocated. OTHER is a unit too (`mn:other`): it is nearly always zero but
December 2023 and December 2024 carry a few cases, and it is inside TOTAL.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "27"
N_UNITS = 87  # 84 county-level rows and 3 tribal rows; OTHER is listed separately

# DHS code -> (printed name, member county codes) for the joint agencies.
COMBINED: dict[int, tuple[str, tuple[int, ...]]] = {
    74: ("MNPRAIRIE", (20, 74, 81)),
    61: ("WPHS", (26, 61)),
}
ABSORBED = frozenset(c for _, members in COMBINED.values() for c in members) - frozenset(COMBINED)
TRIBES: dict[str, str] = {"88": "MILLE-LACS-BAND TRIBE", "92": "WHITE EARTH NATION", "93": "RED LAKE INDIAN RESV"}
OTHER = "OTHER"
OTHER_UNIT_ID = "mn:other"


class CrosswalkError(ValueError):
    pass


@dataclass(frozen=True)
class Unit:
    unit_id: str  # "mn:<code>"
    code: str  # DHS county code as printed, as a string
    name: str  # as DHS prints it, upper case
    county_fips: str | None
    kind: str  # "county", "combined", "tribe"
    member_county_fips: tuple[str, ...]


def fips_for_code(code: int) -> str:
    return f"{STATE_FIPS}{2 * code - 1:03d}"


def build_mn_crosswalk(county_codes_path: Path | None = None) -> dict[str, Unit]:
    """DHS code (string) -> Unit, in the order the sheets list them (1 .. 87, then 88, 92, 93).

    Every county code's name is checked against Census 2020 under the n -> 2n-1
    rule, so a renumbering or a renamed county is refused here."""
    census = counties_for_state(STATE_FIPS, county_codes_path)
    by_fips = {c.county_fips: name for name, c in census.items()}
    if len(by_fips) != 87:
        raise CrosswalkError(f"Census file lists {len(by_fips)} Minnesota counties, expected 87")
    out: dict[str, Unit] = {}
    for code in range(1, 88):
        if code in ABSORBED:
            continue
        fips = fips_for_code(code)
        if fips not in by_fips:
            raise CrosswalkError(f"code {code}: no Census county {fips}")
        if code in COMBINED:
            name, members = COMBINED[code]
            member_fips = tuple(fips_for_code(m) for m in members)
            missing = [f for f in member_fips if f not in by_fips]
            if missing:
                raise CrosswalkError(f"{name}: member counties {missing} are not in the Census file")
            out[str(code)] = Unit(f"mn:{code}", str(code), name, None, "combined", member_fips)
        else:
            out[str(code)] = Unit(f"mn:{code}", str(code), by_fips[fips].upper(), fips, "county", (fips,))
    for code, name in TRIBES.items():
        out[code] = Unit(f"mn:{code}", code, name, None, "tribe", ())
    if len(out) != N_UNITS:
        raise CrosswalkError(f"crosswalk has {len(out)} units, expected {N_UNITS}")
    return out
