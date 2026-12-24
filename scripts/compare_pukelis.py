"""The panel against Pukelis's county-month file (ICPSR 39331, `pukelis2025`) -> docs/validation/pukelis-comparison.md.

usage: uv run python scripts/compare_pukelis.py PATH/TO/ICPSR_39331-V1.zip   (the Stata download; or DS0002's .dta)

Her data never enters the repo (ICPSR's terms bar redistribution): the zip is read where it
lies and only agreement statistics are written. No median or percentile rests on differences
in fewer than 10 months (`MIN_MONTHS` in src/snap_panel/validate/pukelis.py, which does the
joining and writes the report); counts of how many units differ, and how many by more than
2 percent, are given by month with no unit named. The per-state notes below are written by hand after reading the results and her code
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
from snap_panel.paths import INTERIM_DIR, PANEL_DIR, REPO_ROOT
from snap_panel.validate import pukelis as pk

OUT = REPO_ROOT / "docs" / "validation" / "pukelis-comparison.md"
DS0002 = "ICPSR_39331/DS0002/39331-0002-Data.dta"

# Why a state's rows differ, written by hand after reading the results; the figures in braces
# are computed on each run. A state whose pairs differ by more than rounding and has no note
# here is reported as not explained.
NOTES = {
    "ca": "Her `APPS_DENIED` is everything processed and not approved (in her file processed equals approved plus denied in every row that holds all three), so it includes withdrawn applications; the CF 296 counts denials and withdrawals separately, and the panel's `denials` is the denials alone. The data shows it: her denials equal the panel's denials plus `applications_withdrawn` in {withdrawn} percent of pairs. Her need-based and procedural denials match the panel's `denials_ineligible` and `denials_procedural` in {ineligible} and {procedural} percent of pairs, and her processed the panel's `applications_disposed` in {disposed} percent. Not explained: on the other CF 296 counts, {resid_pairs} pairs differ beyond rounding, in {resid_months} of the {ca_months} months compared, {resid_far} of them by more than 2 percent; the tables below count them by month. A revision of the CF 296 files between the times the two read them is one possible cause, not checked.",
    "sd": "The panel takes South Dakota's dashboard (decided 2026-10-15); her file reads the DSS statistics PDFs (`snap_data_availability.csv`: \"convert pdf\"). The dashboard's count runs 0.1 to 0.3 percent above the PDFs statewide and differs by county in both directions (`docs/sources/sd.md`), which is what this shows. The data shows which series her file holds: the panel's adults and children for South Dakota come from the PDFs (flag `pdf_series`), and those equal hers in every pair.",
    "il": "Illinois's units are DHS offices; her counties are her split of each office's count by county population (`build/illinois/illinois_county_pop.do`). Offices that share a county (Kane in 053 and 114, Madison in 065 and 115) are compared as one group. Summing her counties recovers an office only where her office map matches the panel's crosswalk. The two offices named below are where it does not, and the data shows it: their counties taken together match the two offices' sum within rounding in {illinois} percent of pairs.",
    "ma": "Two units differ: Bristol (`ma:25005`) and Norfolk (`ma:25021`), in every month. The state's workbooks list Foxborough and Wrentham, which are in Norfolk County, under Bristol County, and the panel counts the two towns in Norfolk (decided 2026-12-24; `docs/sources/ma.md`, *In brief*). The data shows her file follows the workbook's county column: the panel's Bristol and Norfolk taken together match her two counties' sum within rounding in {bristol_norfolk} percent of pairs. Every pair of the other twelve counties is equal.",
    "mn": "One unit differs beyond rounding: Mahnomen County (`mn:44`), about 90 percent below hers in every month. Mahnomen lies within the White Earth reservation, and the panel keeps WHITE EARTH NATION (`mn:92`) as a unit of its own with no county (`crosswalk/mn.py`). The data shows her file counts its cases in Mahnomen: the panel's Mahnomen plus WHITE EARTH NATION matches her Mahnomen within rounding in {mahnomen} percent of pairs.",
}
# Facts beside a state whose differences are not explained, written by hand.
CONTEXT = {
    "md": "The panel's Maryland sums for June 2024 equal FNA's state figures for persons and households exactly.",
}
# Where the panel holds, under its own names, counts the map looks for under others.
PANEL_NAMES = {
    "mo": "the panel names Missouri's counts of applications `applications_received`, `applications_processed` and `applications_rejected`",
}


def read_ds0002(path: Path) -> tuple[pl.DataFrame, str]:
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            data = z.read(DS0002)
    else:
        data = path.read_bytes()
    df = pd.read_stata(io.BytesIO(data), convert_categoricals=False)
    keep = [c for c in df.columns if c in ("STATECOUNTYFIPS", "YEAR", "MONTH") or c not in pk.ID_COLUMNS]
    return pl.from_pandas(df[keep]), hashlib.sha256(data).hexdigest()


def ca_facts(panel: pl.DataFrame, her: pl.DataFrame, members: dict[str, tuple[str, ...]], s: pl.DataFrame) -> dict[str, str]:
    """The shares the California note quotes, each under the same floor as the tables."""
    ca = panel.filter((pl.col("source_id") == "ca") & pl.col("measure").is_in(["denials", "applications_withdrawn"]) & pl.col("value").is_not_null())
    both = (ca.group_by("source_id", "source_unit_id", "county_fips", "month").agg(pl.col("value").sum(), pl.len().alias("n"))
            .filter(pl.col("n") == 2).drop("n").with_columns(pl.lit("denials").alias("measure")))
    w = pk.compare(both, her.filter(pl.col("measure") == "denials"), members)
    out = {"withdrawn": pk.share(w["exact"].mean() if w.height else None, w.height)}
    m = pk.compare(panel, her, members).filter(pl.col("source_id") == "ca")
    rest = m.filter((pl.col("measure") != "denials") & ~pl.col("exact") & ~pl.col("rounding"))
    out |= {"resid_pairs": rest.height, "resid_months": rest["month"].n_unique(), "ca_months": m["month"].n_unique(),
            "resid_far": rest.filter(pk._far()).height}
    for key, measure in (("ineligible", "denials_ineligible"), ("procedural", "denials_procedural"), ("disposed", "applications_disposed")):
        r = s.filter((pl.col("source_id") == "ca") & (pl.col("measure") == measure))
        out[key] = pk.share(r["exact"].item(), r["pairs"].item()) if r.height else pk.FEWER
    return out


def unit_names() -> dict[str, str]:
    """Each unit's latest name as its state prints it, from the interim tables, where they have one."""
    out: dict[str, str] = {}
    for path in sorted(INTERIM_DIR.glob("*.parquet")):
        if {"source_unit_id", "source_unit_name", "month"} <= set(pl.read_parquet_schema(path)):
            t = pl.read_parquet(path, columns=["source_unit_id", "source_unit_name", "month"]).drop_nulls("source_unit_name")
            out.update(t.sort("month").group_by("source_unit_id").agg(pl.col("source_unit_name").last()).iter_rows())
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    df, ds_sha = read_ds0002(Path(argv[0]).expanduser())
    panel_path = PANEL_DIR / "panel.parquet"
    panel = pl.read_parquet(panel_path)
    members = unit_members()
    her = pk.her_rows(df)
    s = pk.summary(pk.compare(panel, her, members))
    notes = dict(NOTES, ca=NOTES["ca"].format(**ca_facts(panel, her, members, s)),
                 il=NOTES["il"].format(illinois=pk.agree(pk.merged(panel, her, members, ["il:010", "il:077"]))),
                 ma=NOTES["ma"].format(bristol_norfolk=pk.agree(pk.merged(panel, her, members, ["ma:25005", "ma:25021"]))),
                 mn=NOTES["mn"].format(mahnomen=pk.agree(pk.merged(panel, her, members, ["mn:44", "mn:92"]))))
    computed = (f"Computed {datetime.now(timezone.utc).strftime('%Y-%m-%d')} (UTC) from her DS0002 (sha256 `{ds_sha[:16]}`) and "
                f"`data/panel/panel.parquet` (sha256 `{hashlib.sha256(panel_path.read_bytes()).hexdigest()[:16]}`).")
    OUT.write_text(pk.render(panel, her, members, notes=notes, context=CONTEXT, panel_names=PANEL_NAMES,
                             unmapped=pk.unmapped_columns(df, panel), computed=computed, unit_names=unit_names()), encoding="utf-8")
    print(f"-> {OUT.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
