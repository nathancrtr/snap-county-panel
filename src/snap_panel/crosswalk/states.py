"""State and territory names as FNA prints them, mapped to two-digit FIPS codes.

FNA regional subtotal blocks (NERO, MARO, ...) and the US Summary carry no
FIPS. Names are matched after stripping whitespace, case-insensitively.
"""

from __future__ import annotations

STATE_FIPS: dict[str, str] = {
    "Alabama": "01", "Alaska": "02", "Arizona": "04", "Arkansas": "05",
    "California": "06", "Colorado": "08", "Connecticut": "09", "Delaware": "10",
    "District of Columbia": "11", "Florida": "12", "Georgia": "13", "Hawaii": "15",
    "Idaho": "16", "Illinois": "17", "Indiana": "18", "Iowa": "19", "Kansas": "20",
    "Kentucky": "21", "Louisiana": "22", "Maine": "23", "Maryland": "24",
    "Massachusetts": "25", "Michigan": "26", "Minnesota": "27", "Mississippi": "28",
    "Missouri": "29", "Montana": "30", "Nebraska": "31", "Nevada": "32",
    "New Hampshire": "33", "New Jersey": "34", "New Mexico": "35", "New York": "36",
    "North Carolina": "37", "North Dakota": "38", "Ohio": "39", "Oklahoma": "40",
    "Oregon": "41", "Pennsylvania": "42", "Rhode Island": "44", "South Carolina": "45",
    "South Dakota": "46", "Tennessee": "47", "Texas": "48", "Utah": "49", "Vermont": "50",
    "Virginia": "51", "Washington": "53", "West Virginia": "54", "Wisconsin": "55",
    "Wyoming": "56",
}

TERRITORY_FIPS: dict[str, str] = {
    "American Samoa": "60",
    "Guam": "66",
    "Commonwealth of Northern Mariana Islands": "69",
    "Northern Mariana Islands": "69",
    "Puerto Rico": "72",
    "Virgin Islands": "78",
}

FNS_REGIONS = frozenset({"NERO", "MARO", "SERO", "MWRO", "SWRO", "MPRO", "WRO"})

_LOOKUP = {k.casefold(): v for k, v in {**STATE_FIPS, **TERRITORY_FIPS}.items()}


def fips_for(name: str) -> str | None:
    """FIPS for a state or territory name, or None if it is not one."""
    return _LOOKUP.get(name.strip().casefold())


def level_for(name: str) -> str:
    """'state', 'territory', 'region', 'national', or 'unknown'."""
    n = name.strip()
    if n in STATE_FIPS:
        return "state"
    if n in TERRITORY_FIPS:
        return "territory"
    if n in FNS_REGIONS:
        return "region"
    if n.casefold() in ("us summary", "united states", "total"):
        return "national"
    return "unknown"


# USPS postal abbreviations, as the Census county file and the FNA waiver
# letters use them. Added for the ABAWD waiver facts file.
POSTAL_FIPS: dict[str, str] = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08", "CT": "09", "DE": "10",
    "DC": "11", "FL": "12", "GA": "13", "HI": "15", "ID": "16", "IL": "17", "IN": "18", "IA": "19",
    "KS": "20", "KY": "21", "LA": "22", "ME": "23", "MD": "24", "MA": "25", "MI": "26", "MN": "27",
    "MS": "28", "MO": "29", "MT": "30", "NE": "31", "NV": "32", "NH": "33", "NJ": "34", "NM": "35",
    "NY": "36", "NC": "37", "ND": "38", "OH": "39", "OK": "40", "OR": "41", "PA": "42", "RI": "44",
    "SC": "45", "SD": "46", "TN": "47", "TX": "48", "UT": "49", "VT": "50", "VA": "51", "WA": "53",
    "WV": "54", "WI": "55", "WY": "56",
    "AS": "60", "GU": "66", "MP": "69", "PR": "72", "UM": "74", "VI": "78",
}
