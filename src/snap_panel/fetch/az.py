"""Arizona: DES "Family Assistance Administration Statistical Bulletin" PDFs.

des.az.gov sits behind a Cloudflare challenge that no HTTP client passes and
that headless Chromium fails on every PDF route (the listing page loads, the
files answer "Just a moment"; probed 2026-10-13, docs/sources/az.md). So the
bulletins are downloaded in a person's browser into data/import/az/ and
`snap-panel import az` archives them. Nothing here touches the network.

A bulletin's download name is the last segment of its URL, and the names
have changed twice: `dbme-statistical_bulletin-MM-YYYY.pdf` (2023 to 2025),
`dbme-statistical_bulletin-M-2026.pdf` (January to May 2026, no padding) and
`dbme-StatisticalBulletin-M-2026.pdf` (June 2026 on). `url_for_import`
accepts exactly those shapes, records the URL they imply, and refuses any
other name rather than guess. The parser checks the month the name implies
against the month printed in the bulletin.
"""

from __future__ import annotations

import re
from pathlib import Path

from snap_panel.fetch.wayback import PDF

SOURCE_ID = "az"
FILE_URL_BASE = "https://des.az.gov/sites/default/files/dl/"
# From the September 2026 bulletin DES files them under document-center/ with an upper-case
# prefix (DBME-StatisticalBulletin-9-2026.pdf; the browser's recorded download URL,
# 2026-10-24). The name's prefix says which address it came from.
DOCUMENT_CENTER_BASE = "https://des.az.gov/sites/default/files/document-center/"
LISTING_URL = 'https://des.az.gov/documents-center?qt-content-tab=1&combine=%22Statistical+Bulletin%22'
BULLETIN_NAME = re.compile(r"^(dbme|DBME)-(?:statistical_bulletin|StatisticalBulletin)-(\d{1,2})-(\d{4})\.pdf$")
check_import = PDF


def month_from_name(name: str) -> str:
    """'YYYY-MM' a bulletin file name implies, or ValueError."""
    m = BULLETIN_NAME.match(name)
    if not m:
        raise ValueError(f"{name}: not a DES statistical bulletin name (dbme-statistical_bulletin-MM-YYYY.pdf, dbme-StatisticalBulletin-M-YYYY.pdf or DBME-StatisticalBulletin-M-YYYY.pdf)")
    month, year = int(m.group(2)), int(m.group(3))
    if not 1 <= month <= 12:
        raise ValueError(f"{name}: month {month} out of range")
    return f"{year:04d}-{month:02d}"


def url_for_import(path: Path) -> str:
    month_from_name(path.name)
    return (DOCUMENT_CENTER_BASE if path.name.startswith("DBME-") else FILE_URL_BASE) + path.name
