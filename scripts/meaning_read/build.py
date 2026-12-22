"""Build the meaning read's task packs and answer keys (docs/validation/meaning-read.md).

    uv run python scripts/meaning_read/build.py PACK_DIR KEY_DIR [--data CHECKOUT]

A pack holds the published file, the definitions and the questions, and nothing of ours but those.
The key holds the panel's value for each question and stays where the reader cannot open it.
Cells are sampled so that a wrong reading shows: a cell is used only when its value differs from
every other measure's for the same unit and month, and from its own in the four months either side."""

import argparse, csv, json, random, shutil
from pathlib import Path

import polars as pl

from snap_panel.site.dictionary import measure_gloss

PACKS = {
    "ca_cf256": ("ca", ["ca/2026-12-03/CF256 May 2024 and Ongoing.xlsx"]),
    "ca_cf296_2016form": ("ca", ["ca/2026-10-16/CF296FY22-23.xlsx"]),
    "ca_cf296_2025form": ("ca", ["ca/2026-12-03/CF296 July 2025 and Ongoing.xlsx"]),
    "ca_cf18": ("ca", ["ca/2026-10-16/CF18FY25-26.xlsx"]),
    "ks_title_month": ("ks", ["ks/2026-12-04/SFY2021_CntyCaseload_Rpt.pdf"]),
    "ks_title_label": ("ks", ["ks/2026-12-04/SFY2023_CntyCaseload_Rpt.pdf"]),
    "ks_label": ("ks", ["ks/2026-12-04/SFY2026_Cnty_Caseload_Rpt.pdf"]),
    "tx": ("tx", ["tx/2023-07-27/20230727153415_snap-cases-eligible-ind-by-county-jan-2023.xls",
                  "tx/2025-09-01/20250901213152_snap-cases-eligible-ind-by-county-july-2025.xlsx",
                  "tx/2026-10-23/County_Table_2026-07.csv", "tx/2026-12-07/County_SNAP.csv"]),
}
COHORT = " (The cohort month is the month in which the households' reports or renewals fell due. The question's month is the cohort month.)"
CELLS_PER_MEASURE = 3


def sample(rows: pl.DataFrame, rng: random.Random) -> list[dict]:
    val = {(r["source_unit_id"], r["month"], r["measure"]): r["value"] for r in rows.iter_rows(named=True)}
    months = sorted(rows["month"].unique())
    out = []
    for measure in sorted(rows["measure"].unique()):
        cand = [r for r in rows.filter((pl.col("measure") == measure) & pl.col("value").is_not_null()).iter_rows(named=True)
                if "source_defect" not in (r["flags"] or [])]
        rng.shuffle(cand)

        def rivals(r):
            i = months.index(r["month"])
            near = [m for m in months[max(0, i - 4): i + 5] if m != r["month"]]
            same = sum(v == r["value"] for (u, m, k), v in val.items() if u == r["source_unit_id"] and m == r["month"] and k != measure)
            return same + sum(val.get((r["source_unit_id"], m, measure)) == r["value"] for m in near)

        picked, units = [], set()
        for want_clean in (True, False):
            for r in cand:
                if len(picked) == CELLS_PER_MEASURE:
                    break
                if r["source_unit_id"] in units or (want_clean and rivals(r)):
                    continue
                units.add(r["source_unit_id"])
                picked.append({**r, "discriminates": want_clean})
        out += picked
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("packs", type=Path); ap.add_argument("keys", type=Path)
    ap.add_argument("--data", type=Path, default=Path("."))
    a = ap.parse_args()
    sha_of = {}
    for line in (a.data / "data/raw/fetch_log.jsonl").open():
        r = json.loads(line)
        if r.get("path"):
            sha_of[r["path"]] = r["sha256"]
    here = Path(__file__).parent
    a.keys.mkdir(parents=True, exist_ok=True)
    for pack, (sid, files) in PACKS.items():
        d = a.packs / pack
        (d / "source").mkdir(parents=True)
        interim = pl.read_parquet(a.data / f"data/interim/{sid}.parquet")
        key, measures = [], set()
        for f in files:
            shutil.copy(a.data / "data/raw" / f, d / "source" / Path(f).name)
            rows = interim.filter(pl.col("raw_sha256") == sha_of[f"data/raw/{f}"])
            assert rows.height, f
            picks = sample(rows, random.Random(f"{pack}/{f}"))
            measures |= set(rows["measure"].unique())
            key += [{"file": Path(f).name, "unit": r["source_unit_name"], "month": r["month"], "measure": r["measure"],
                     "value": r["value"], "flags": r["flags"], "discriminates": r["discriminates"]} for r in picks]
        random.Random(pack).shuffle(key)
        for i, k in enumerate(key, 1):
            k["id"] = f"q{i:03}"
        with (d / "questions.csv").open("w", newline="") as fh:
            w = csv.writer(fh); w.writerow(["id", "file", "unit", "month", "measure"])
            w.writerows([k["id"], k["file"], k["unit"], k["month"], k["measure"]] for k in key)
        with (d / "definitions.csv").open("w", newline="") as fh:
            w = csv.writer(fh); w.writerow(["measure", "definition"])
            for m in sorted(measures):
                g = measure_gloss(m)
                w.writerow([m, g + (COHORT if "cohort month" in g else "")])
        shutil.copy(here / "PROMPT.md", d / "PROMPT.md")
        (a.keys / f"{pack}.json").write_text(json.dumps(key, indent=1))
        weak = sum(not k["discriminates"] for k in key)
        print(f"{pack:20} {len(measures):3} measures {len(key):4} cells, {weak} that a neighbor's value equals")


if __name__ == "__main__":
    main()
