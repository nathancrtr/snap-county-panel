"""Repository paths. Everything is relative to the repo root so the CLI works
from any cwd and tests can point at a temporary root."""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(os.environ.get("SNAP_PANEL_ROOT", Path(__file__).resolve().parents[2]))
INVENTORY_CSV = REPO_ROOT / "docs" / "snap_county_data_inventory.csv"
RAW_DIR = REPO_ROOT / "data" / "raw"
INTERIM_DIR = REPO_ROOT / "data" / "interim"
PANEL_DIR = REPO_ROOT / "data" / "panel"
IMPORT_DIR = REPO_ROOT / "data" / "import"  # files downloaded by hand, waiting for `snap-panel import <source>`
