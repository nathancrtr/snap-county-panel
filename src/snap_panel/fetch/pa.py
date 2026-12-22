"""Pennsylvania: DHS's SNAP individuals and dollars dataset on data.pa.gov.

Dataset kd9x-cq7y, "Supplemental Nutrition Assistance Program Individuals And
Dollars 2004 - Current Monthly County & Statewide Human Services": one row per
county per month from January 2004, plus a Statewide row. It is rewritten in
place each month with no version history, so each fetch is a vintage.
docs/sources/pa.md has the verified facts.
"""

from __future__ import annotations

from snap_panel.fetch.socrata import fetch_socrata

SOURCE_ID = "pa"
DOMAIN = "data.pa.gov"
DATASET_ID = "kd9x-cq7y"
FIRST_COLUMNS = ("State Name", "FIPS State Code")


def fetch_pa(**kwargs):
    return fetch_socrata(SOURCE_ID, DOMAIN, DATASET_ID, FIRST_COLUMNS, **kwargs)
