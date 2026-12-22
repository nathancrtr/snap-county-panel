"""New York: OTDA's SNAP caseload dataset on data.ny.gov.

District-level monthly households, persons and benefits, split by Temporary
Assistance (TA) and non-TA, from 2002. New York City is one district. The
OTDA website itself (otda.ny.gov/resources/caseload/) refused connections on
2026-10-02; the open-data copy is the source of record for this project.
"""

from __future__ import annotations

from snap_panel.fetch.socrata import fetch_socrata

SOURCE_ID = "ny"
DOMAIN = "data.ny.gov"
DATASET_ID = "dq6j-8u8z"
FIRST_COLUMNS = ("Year", "Month")


def fetch_ny(**kwargs):
    return fetch_socrata(SOURCE_ID, DOMAIN, DATASET_ID, FIRST_COLUMNS, **kwargs)
