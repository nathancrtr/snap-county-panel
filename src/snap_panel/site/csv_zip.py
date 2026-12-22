"""The whole panel as CSV, for a reader with a spreadsheet and no Parquet reader (#20):
`panel-csv.zip`, one file for each `source_id`, so one for each state (`al.csv`) and one for
FNA's figures (`fns_state_monthly.csv`), and a README.txt.

One file per state, because one CSV of the whole panel is about 140 MB and its 988,932 rows
(2026-12-22) are close to the 1,048,576 a worksheet holds. Every row and column of
panel.parquet is there, unchanged but for two things a CSV needs: `flags`, a list, is joined
with semicolons, and `unit_name` is added after `source_unit_id`, since most ids are codes. It
is the name the page gives the row (`words.page_name`).

The bytes depend only on the panel, the names and the README's facts: every entry carries one
fixed date, so a rebuild on unchanged inputs writes the same zip.
"""

from __future__ import annotations

import io
import zipfile

import polars as pl

from snap_panel.site.data import SiteDataError
from snap_panel.site.words import page_name

CSV_ZIP = "panel-csv.zip"
FLAG_SEPARATOR = ";"
STATEWIDE = "Statewide"
ENTRY_DATE = (1980, 1, 1, 0, 0, 0)  # the earliest a zip entry can carry
MAX_ROWS = 1_048_575  # a worksheet's 1,048,576 rows, less the header


def row_names(panel: pl.DataFrame, names: dict[str, str | None], county_names: dict[str, str],
              jurisdictions: dict[str, str]) -> dict[str, str]:
    """source_unit_id -> the name its rows carry. `names` is the source's own for each unit,
    `jurisdictions` the state names by FIPS code, for FNA's rows. A state's own statewide row
    (`state_total`) is named as such, and a unit with no name keeps its county's, or its id."""
    units = panel.group_by("source_unit_id").agg(
        pl.col("source_id").first(), pl.col("state_fips").first(), pl.col("county_fips").drop_nulls().first(),
        pl.col("flags").list.contains("state_total").any().alias("statewide"))
    # A county two offices serve names neither of them.
    shared = {c for c, n in units.drop_nulls("county_fips").group_by("source_id", "county_fips").len().select("county_fips", "len").iter_rows() if n > 1}
    out = {}
    for uid, source, state, county, statewide in units.iter_rows():
        if source.startswith("fns"):
            out[uid] = jurisdictions[state]
        elif statewide:
            out[uid] = STATEWIDE
        else:
            name = county_names.get(county) if county else None
            out[uid] = page_name(names.get(uid), None if county in shared else name, uid) or name or uid
    return out


def readme(sources: dict[str, str], unnamed: list[str], panel_sha256: str, license_text: str, cite: str) -> str:
    """The zip's README.txt: what each file is, and what a spreadsheet does to the codes."""
    no_name = f"\n  These have no name in their source and keep their id: {', '.join(unnamed)}." if unnamed else ""
    files = "\n".join(f"  {s}.csv  {n}" for s, n in sources.items())
    return f"""SNAP County Panel: a monthly dataset of substate SNAP participation

These files hold every row of panel.parquet, one file for each state and one
for FNA's state totals. Each row is one month of one measure for one unit (a
county, an office or another row the state publishes).

Columns: state_fips, county_fips, source_unit_id, unit_name, month, measure,
value, source_id, vintage, raw_sha256, flags. dictionary.json, offered
wherever this file is, defines every measure and flag, and every column but
unit_name. Two things differ from panel.parquet:

- unit_name is added. For a unit with a page, it is the name on the page.{no_name}
- flags are joined with semicolons.

Before you add anything up:

- A state's own statewide row is named "{STATEWIDE}" and carries the flag
  state_total. Do not add it to the state's other rows.
- An empty value is not zero. The row's flags say why there is no count.

Opening a file in a spreadsheet: import state_fips, county_fips and month as
text. Opened as numbers and dates, a code such as 01001 loses its leading
zero, and a month such as 2023-01 may be turned into a day.

Files:
{files}

Built from panel.parquet with SHA-256
{panel_sha256}

{license_text}

Cite as: {cite}
"""


def panel_csv_zip(panel: pl.DataFrame, names: dict[str, str | None], county_names: dict[str, str], jurisdictions: dict[str, str],
                  *, panel_sha256: str, license_text: str, cite: str) -> bytes:
    named = row_names(panel, names, county_names, jurisdictions)
    at = panel.columns.index("source_unit_id") + 1
    table = panel.with_columns(pl.col("flags").list.join(FLAG_SEPARATOR).replace("", None))  # no flag is an empty cell, not ""
    table.insert_column(at, table["source_unit_id"].replace_strict(named, return_dtype=pl.String).alias("unit_name"))
    parts = {key[0]: part for key, part in table.partition_by("source_id", as_dict=True, maintain_order=True).items()}
    label = lambda s, part: "FNA's state totals" if s.startswith("fns") else jurisdictions[part["state_fips"][0]]
    sources = {s: label(s, parts[s]) for s in sorted(parts, key=lambda s: (s.startswith("fns"), s))}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        def add(name: str, data: bytes) -> None:
            entry = zipfile.ZipInfo(name, ENTRY_DATE)
            entry.compress_type, entry.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(entry, data)

        unnamed = sorted(u for u, n in named.items() if n == u)
        add("README.txt", readme(sources, unnamed, panel_sha256, license_text, cite).encode())
        for s in sources:
            if parts[s].height > MAX_ROWS:
                raise SiteDataError(f"{s}.csv would have {parts[s].height:,} rows, over the {MAX_ROWS:,} a worksheet holds under its header")
            add(f"{s}.csv", parts[s].write_csv().encode())
    return buffer.getvalue()
