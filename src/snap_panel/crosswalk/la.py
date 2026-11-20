"""Louisiana parishes as LDH prints them -> county FIPS, and LDH's nine regions.

LDH's program statistics list all 64 parishes, one row each, grouped under
"Region <n> - <name>" headings. Three printed names differ from the Census
name: "St. John" (St. John the Baptist), "Lasalle" (LaSalle) and "DeSoto"
(De Soto). The list is fixed because names are matched whole against the
printed row: "Jefferson" and "Jefferson Davis", or "East Baton Rouge" and
"West Baton Rouge", cannot be told apart by any shorter rule.

Rows that are not parishes: "Other" (cases with no parish), "Virtual 1" to
"Virtual 3", their subtotal, and STATE TOTALS. The parser emits the
Other/Virtual subtotal as one non-county unit, `la:other_virtual`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import load_counties

STATE_FIPS = "22"
OTHER_UNIT_ID = "la:other_virtual"
STATE_UNIT_ID = "la:state"

# region number -> name as printed in "Region <n> - <name>" and "<name> Region Totals"
REGIONS = {
    1: "Orleans",
    2: "Baton Rouge",
    3: "Covington",
    4: "Thibodaux",
    5: "Lafayette",
    6: "Lake Charles",
    7: "Alexandria",
    8: "Shreveport",
    9: "Monroe",
}


@dataclass(frozen=True)
class Parish:
    printed: str  # as LDH prints it
    census_name: str  # Census 2020 name without " Parish"
    county_fips: str
    region: int

    @property
    def unit_id(self) -> str:
        return "la:" + re.sub(r"[^a-z0-9]+", "_", self.census_name.lower()).strip("_")


# In LDH's printed order (by region, then alphabetical).
PARISHES = tuple(
    Parish(*p)
    for p in [
        ("Jefferson", "Jefferson", "22051", 1),
        ("Orleans", "Orleans", "22071", 1),
        ("Plaquemines", "Plaquemines", "22075", 1),
        ("St. Bernard", "St. Bernard", "22087", 1),
        ("East Baton Rouge", "East Baton Rouge", "22033", 2),
        ("East Feliciana", "East Feliciana", "22037", 2),
        ("Iberville", "Iberville", "22047", 2),
        ("Pointe Coupee", "Pointe Coupee", "22077", 2),
        ("West Baton Rouge", "West Baton Rouge", "22121", 2),
        ("West Feliciana", "West Feliciana", "22125", 2),
        ("Livingston", "Livingston", "22063", 3),
        ("St. Helena", "St. Helena", "22091", 3),
        ("St. Tammany", "St. Tammany", "22103", 3),
        ("Tangipahoa", "Tangipahoa", "22105", 3),
        ("Washington", "Washington", "22117", 3),
        ("Ascension", "Ascension", "22005", 4),
        ("Assumption", "Assumption", "22007", 4),
        ("Lafourche", "Lafourche", "22057", 4),
        ("St. Charles", "St. Charles", "22089", 4),
        ("St. James", "St. James", "22093", 4),
        ("St. John", "St. John the Baptist", "22095", 4),
        ("Terrebonne", "Terrebonne", "22109", 4),
        ("Acadia", "Acadia", "22001", 5),
        ("Evangeline", "Evangeline", "22039", 5),
        ("Iberia", "Iberia", "22045", 5),
        ("Lafayette", "Lafayette", "22055", 5),
        ("St. Landry", "St. Landry", "22097", 5),
        ("St. Martin", "St. Martin", "22099", 5),
        ("St. Mary", "St. Mary", "22101", 5),
        ("Vermilion", "Vermilion", "22113", 5),
        ("Allen", "Allen", "22003", 6),
        ("Beauregard", "Beauregard", "22011", 6),
        ("Calcasieu", "Calcasieu", "22019", 6),
        ("Cameron", "Cameron", "22023", 6),
        ("Jefferson Davis", "Jefferson Davis", "22053", 6),
        ("Avoyelles", "Avoyelles", "22009", 7),
        ("Catahoula", "Catahoula", "22025", 7),
        ("Concordia", "Concordia", "22029", 7),
        ("Grant", "Grant", "22043", 7),
        ("Lasalle", "LaSalle", "22059", 7),
        ("Rapides", "Rapides", "22079", 7),
        ("Vernon", "Vernon", "22115", 7),
        ("Winn", "Winn", "22127", 7),
        ("Bossier", "Bossier", "22015", 8),
        ("Caddo", "Caddo", "22017", 8),
        ("Claiborne", "Claiborne", "22027", 8),
        ("DeSoto", "De Soto", "22031", 8),
        ("Natchitoches", "Natchitoches", "22069", 8),
        ("Red River", "Red River", "22081", 8),
        ("Sabine", "Sabine", "22085", 8),
        ("Webster", "Webster", "22119", 8),
        ("Bienville", "Bienville", "22013", 9),
        ("Caldwell", "Caldwell", "22021", 9),
        ("East Carroll", "East Carroll", "22035", 9),
        ("Franklin", "Franklin", "22041", 9),
        ("Jackson", "Jackson", "22049", 9),
        ("Lincoln", "Lincoln", "22061", 9),
        ("Madison", "Madison", "22065", 9),
        ("Morehouse", "Morehouse", "22067", 9),
        ("Ouachita", "Ouachita", "22073", 9),
        ("Richland", "Richland", "22083", 9),
        ("Tensas", "Tensas", "22107", 9),
        ("Union", "Union", "22111", 9),
        ("West Carroll", "West Carroll", "22123", 9),
    ]
)
BY_PRINTED = {p.printed: p for p in PARISHES}


def check_against_census(county_codes_path: Path | None = None) -> None:
    """Raise unless PARISHES names every Louisiana county-equivalent in the Census file once, under its own code."""
    census = {c.county_fips: c.name.removesuffix(" Parish") for c in load_counties(county_codes_path) if c.state_fips == STATE_FIPS}
    ours = {p.county_fips: p.census_name for p in PARISHES}
    if len(ours) != len(PARISHES):
        raise ValueError("a FIPS code is listed for two parishes")
    if ours != census:
        diff = sorted(set(ours.items()) ^ set(census.items()))
        raise ValueError(f"LA parish list disagrees with the Census county file: {diff}")
