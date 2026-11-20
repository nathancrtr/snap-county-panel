"""The panel against Pukelis's county-month file (ICPSR 39331) -> docs/validation/pukelis-comparison.md.

usage: uv run python scripts/compare_pukelis.py PATH/TO/ICPSR_39331-V1.zip   (the Stata download; or DS0002's .dta)

Her data never enters the repo (ICPSR's terms bar redistribution): the zip is read where it
lies and only agreement statistics are written. src/snap_panel/validate/pukelis.py does the
joining; the per-state notes below are written by hand after reading the results and her code
(github.com/kpukelis/snap_data), and the report prints them beside the numbers.
"""

from __future__ import annotations

import hashlib
import io
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import polars as pl

from snap_panel.crosswalk.members import unit_members
from snap_panel.paths import PANEL_DIR, REPO_ROOT
from snap_panel.validate import pukelis as pk

OUT = REPO_ROOT / "docs" / "validation" / "pukelis-comparison.md"
DS0002 = "ICPSR_39331/DS0002/39331-0002-Data.dta"

# Why a state's rows differ. A state not here agrees exactly.
NOTES = {
    "ca": "Her `APPS_DENIED` is everything processed and not approved (in her file processed equals approved plus denied in every row), so it includes withdrawn applications; the CF 296 counts denials and withdrawals separately, and the panel's `denials` is the denials alone. Her denials equal the panel's denials plus `applications_withdrawn` in 99.1 percent of county-months; her need-based and procedural denials match the panel's `denials_ineligible` and `denials_procedural` in 99.8 percent, and her processed the panel's `applications_disposed` in 99.5 percent. The few single months apart on applications and approvals (2020 and 2021) are probably later revisions of the CF 296 files the two read at different times; not checked.",
    "sd": "The panel takes South Dakota's dashboard, recomputed on every refresh (decided 2026-10-15); her file reads the DSS statistics PDFs (`snap_data_availability.csv`: \"convert pdf\"). The dashboard's recount runs 0.1 to 0.3 percent above the PDFs statewide and differs by county in both directions (`docs/sources/sd.md`), which is what this shows. The panel's adults and children for South Dakota come from the PDFs (flag `pdf_series`), and those match hers exactly.",
    "il": "Illinois's units are DHS offices; her counties are her split of each office's count by county population (`build/illinois/illinois_county_pop.do`). Offices that share a county (Kane in 053 and 114, Madison in 065 and 115) are compared as one group. Summing her counties recovers an office only where her office map matches the panel's crosswalk; the groups listed below are where it does not.",
    "mn": "One unit disagrees: Mahnomen County, about 90 percent below hers in every month. Mahnomen lies within the White Earth reservation, and the panel keeps WHITE EARTH NATION as a unit of its own with no county (`crosswalk/mn.py`); her file probably counts its cases in Mahnomen. Not confirmed from her code.",
}
BENEFITS_NOTE = ("Benefit dollars that are not exactly equal but all within 0.5 percent (Colorado, Texas, Virginia, Wisconsin) "
                 "differ by rounding: one file keeps cents or rounds differently.")


def read_ds0002(path: Path) -> pl.DataFrame:
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            data = z.read(DS0002)
    else:
        data = path.read_bytes()
    df = pd.read_stata(io.BytesIO(data), convert_categoricals=False)
    return pl.from_pandas(df[[c for c in ["STATECOUNTYFIPS", "YEAR", "MONTH", *pk.MEASURES] if c in df.columns]]), hashlib.sha256(data).hexdigest()


def pct(x: float | None) -> str:
    return "" if x is None else f"{100 * x:.1f}"


def num(x: float | None) -> str:
    return "" if x is None else f"{x:.2f}"


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    df, ds_sha = read_ds0002(Path(argv[0]).expanduser())
    panel_path = PANEL_DIR / "panel.parquet"
    panel = pl.read_parquet(panel_path)
    m = pk.compare(panel, pk.her_rows(df), unit_members())
    s = pk.summary(m)
    o = pk.outliers(m)
    cov = pk.coverage(panel, pk.her_rows(df), m)
    lines = [
        "# The panel against Pukelis's county-month file",
        "",
        "Kelsey Pukelis's *Supplemental Nutrition Assistance Program COVID-19 Policy and Enrollment Data, United States, 1987-2024* "
        "(ICPSR 39331, `pukelis2025` in `docs/literature.md`) holds a county-month file built from many of the same state "
        "publications the panel reads, parsed independently. This compares the two wherever both hold a value for the same "
        "unit, month and measure. ICPSR's terms bar redistributing her data, so this file gives agreement statistics only, "
        "never her values; `scripts/compare_pukelis.py` reproduces it from a copy downloaded from ICPSR.",
        "",
        "**How the rows are matched.** Her rows are counties. A panel unit is a county or a set of counties named in the "
        "crosswalk; units that share a county are merged into one comparison group, and a group-month is compared only when "
        "the panel has every unit and her file every county. `pct` is the panel's value less hers, over hers, in percent.",
        "",
        f"Computed {datetime.now(timezone.utc).strftime('%Y-%m-%d')} from her DS0002 (sha256 `{ds_sha[:16]}`) and "
        f"`data/panel/panel.parquet` (sha256 `{hashlib.sha256(panel_path.read_bytes()).hexdigest()[:16]}`).",
        "",
        "## Agreement by state and measure",
        "",
        "Shares are of group-months, in percent, each over every pair, so a pair that is exactly equal is within "
        "every tolerance (both zero included) and a pair where her value is zero and ours is not is within none; "
        "the median and 95th percentile are over the pairs that have a percent difference. "
        "The overlap ends where her file ends, mostly April to June 2024. `covered` is the share of her county-months "
        "in that state, over the months the panel holds the measure, that fall inside a compared group-month, each county "
        "of a multi-county group counted (an Illinois office group of five counties covers five of her county-months a "
        "month); the rest are counties no unit of ours names, or months a unit of ours lacks.",
        "",
        "| state | measure | groups | months | pairs | exact | within 0.5% | within 2% | median abs % | 95th pct abs % | her county-months | covered |",
        "| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    cov_by = {(r["source_id"], r["measure"]): r for r in cov.iter_rows(named=True)}
    for r in s.iter_rows(named=True):
        c = cov_by.get((r["source_id"], r["measure"]))
        lines.append(f"| {r['source_id']} | {r['measure']} | {r['groups']} | {r['from']} to {r['to']} | {r['pairs']} | {pct(r['exact'])} "
                     f"| {pct(r['within_0_5'])} | {pct(r['within_2'])} | {num(r['median_abs_pct'])} | {num(r['p95_abs_pct'])} "
                     f"| {c['her_county_months'] if c else ''} | {pct(c['covered']) if c else ''} |")
    lines += ["", "## Where they differ", "", BENEFITS_NOTE, ""]
    for sid, note in NOTES.items():
        lines += [f"**{sid}.** {note}", ""]
    lines += ["Groups whose typical month (the median) is more than 2 percent apart, apart from California's denials, explained above. "
              "South Dakota's counties scatter around zero in both directions and are summarized in its row of the table above.", "",
              "| state | group | measure | months | median % | from | to |", "| --- | --- | --- | ---: | ---: | --- | --- |"]
    o = o.filter((pl.col("median_pct").abs() > 2) & ~((pl.col("source_id") == "ca") & (pl.col("measure") == "denials")) & (pl.col("source_id") != "sd"))
    for r in o.iter_rows(named=True):
        lines.append(f"| {r['source_id']} | `{r['group']}` | {r['measure']} | {r['months']} | {r['median_pct']:.1f} | {r['from']} | {r['to']} |")
    covered = sorted(s["source_id"].unique().to_list())
    lines += ["", "## Not compared", "",
              f"States compared: {', '.join(covered)}. The panel's other states have no unit-month in common with her file: "
              "their series start after hers ends (California's participation from May 2024, Louisiana's from July 2024, "
              "Ohio's and South Carolina's from January 2025), or her file has them at state level only (Indiana, Mississippi). "
              "New York City is not in her file. California's applications, approvals and denials (CF 296) do overlap and are above.",
              ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(s)
    print(f"-> {OUT.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
