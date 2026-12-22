"""Packs for the full run: every file the panel reads for each source (docs/validation/meaning-read.md).

    python scripts/meaning_read/build_all.py ROOT KEY_DIR SOURCE... --data CHECKOUT

Beside those files go the publisher's own page or metadata from the same fetch, where one was archived.
One definition in each pack is false (FALSE), and no source prints it."""

import argparse, collections, csv, json, math, os, random, shutil, subprocess
from pathlib import Path

import polars as pl

from snap_panel.site.dictionary import measure_gloss

from build import COHORT

FALSE = ("households_first_time", "Households receiving SNAP in the month that had never received it before.")
DOCS = {"ct", "ga", "ia", "il", "mt", "ny", "or", "pa", "sd", "ut", "fl", "nc", "ma", "ks", "md", "al"}
SKIP_UNITS = {"ma": {"Suppressed Counts"}, "ct": {"Unknown", "Out of State"}}  # units the panel builds from what is withheld or unplaced
NOTES = {
    "ct": "The questions' units are Connecticut's nine planning regions. The files print towns. `source/` also holds the Census Bureau's file "
          "placing each town in its region; a region is the sum of its towns.\n",
    "ma": "The questions' units are counties. The files print a row for each city or town, ZIP code and member status; a county is the sum of its rows.\n",
    "hi": "The questions' units are the state's four branches and the state. The older files print a branch by two letters.\n",
}


def sample(rows: pl.DataFrame, n: int, rng: random.Random) -> list[dict]:
    """n cells a measure, spread over the series, each in its own unit and unlike its neighbors in measure and month."""
    val = {(r["source_unit_id"], r["month"], r["measure"]): r["value"] for r in rows.iter_rows(named=True)}
    at = collections.defaultdict(list)
    for (u, m, k), v in val.items():
        at[u, m].append((k, v))
    months = sorted(rows["month"].unique())
    ix = {m: i for i, m in enumerate(months)}

    def rivals(r) -> int:
        near = [m for m in months[max(0, ix[r["month"]] - 4): ix[r["month"]] + 5] if m != r["month"]]
        return (sum(v == r["value"] for k, v in at[r["source_unit_id"], r["month"]] if k != r["measure"])
                + sum(val.get((r["source_unit_id"], m, r["measure"])) == r["value"] for m in near))

    out = []
    for measure in sorted(rows["measure"].unique()):
        cand = [r for r in rows.filter((pl.col("measure") == measure) & pl.col("value").is_not_null()).iter_rows(named=True)
                if not {"source_defect", "not_reported"} & set(r["flags"] or [])]
        rng.shuffle(cand)
        have = sorted({r["month"] for r in cand})
        units: set[str] = set()
        for i in range(n):
            part = set(have[len(have) * i // n: len(have) * (i + 1) // n]) or set(have)
            pool = [r for r in cand if r["month"] in part]
            pick = (next((r for r in pool if r["source_unit_id"] not in units and not rivals(r)), None)
                    or next((r for r in pool if not rivals(r)), None) or (pool[0] if pool else None))
            if pick and not any(o["measure"] == measure and o["month"] == pick["month"] and o["source_unit_id"] == pick["source_unit_id"] for o in out):
                units.add(pick["source_unit_id"])
                out.append({**pick, "discriminates": not rivals(pick)})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path); ap.add_argument("keys", type=Path); ap.add_argument("sources", nargs="+")
    ap.add_argument("--data", type=Path, default=Path("."))
    a = ap.parse_args()
    path_of: dict[str, str] = {}
    for line in (a.data / "data/raw/fetch_log.jsonl").open():
        r = json.loads(line)
        if r.get("path"):
            path_of.setdefault(r["sha256"], r["path"])
    a.keys.mkdir(parents=True, exist_ok=True)
    for sid in a.sources:
        d = a.root / sid
        (d / "source").mkdir(parents=True)
        rows = pl.read_parquet(a.data / f"data/interim/{sid}.parquet").filter(pl.col("raw_sha256").is_not_null())
        files = sorted({path_of[s] for s in rows["raw_sha256"].unique()})
        extra = []
        if sid in DOCS:
            newest = max(os.path.dirname(f) for f in files)
            extra = [f"{newest}/{n}" for n in sorted(os.listdir(a.data / newest)) if f"{newest}/{n}" not in files and n.endswith((".json", ".html"))]
        if sid == "ct":
            extra += sorted(str(p.relative_to(a.data)) for p in (a.data / "data/raw/census_ct_cousub_crosswalk").rglob("*") if p.is_file())
        twice = {n for n, c in collections.Counter(os.path.basename(f) for f in files + extra).items() if c > 1}
        name = {f: (f.split("/")[-2] + "_" if os.path.basename(f) in twice else "") + os.path.basename(f) for f in files + extra}
        assert len(set(name.values())) == len(name), sid
        for f, n in name.items():
            subprocess.run(["cp", "-c", str(a.data / f), str(d / "source" / n)], check=True)  # an APFS clone, no second copy on disk
        measures = sorted(rows["measure"].unique())
        ask = rows.filter(~pl.col("source_unit_name").is_in(list(SKIP_UNITS.get(sid, ()))))
        if sid == "oh":
            ask = ask.filter(~pl.col("flags").list.contains("derived"))
        picks = sample(ask, max(3, math.ceil(24 / len(measures))), random.Random(f"full/{sid}"))
        key = [{"file": name[path_of[r["raw_sha256"]]], "unit": r["source_unit_name"], "month": r["month"], "measure": r["measure"],
                "value": r["value"], "flags": r["flags"], "discriminates": r["discriminates"]} for r in picks]
        key += [{**k, "measure": FALSE[0], "value": None, "flags": [], "discriminates": True, "false": True} for k in random.Random(sid).sample(key, 2)]
        random.Random(sid).shuffle(key)
        for i, k in enumerate(key, 1):
            k["id"] = f"q{i:03}"
        with (d / "questions.csv").open("w", newline="") as fh:
            w = csv.writer(fh); w.writerow(["id", "file", "unit", "month", "measure"])
            w.writerows([k["id"], k["file"], k["unit"], k["month"], k["measure"]] for k in key)
        with (d / "definitions.csv").open("w", newline="") as fh:
            w = csv.writer(fh); w.writerow(["measure", "definition"])
            defs = [(m, measure_gloss(m)) for m in measures]
            assert all(g for _, g in defs), (sid, [m for m, g in defs if not g])
            w.writerows(sorted([(m, g + (COHORT if "cohort month" in g else "")) for m, g in defs] + [FALSE]))
        if sid in NOTES:
            (d / "note.txt").write_text(NOTES[sid])
        shutil.copy(Path(__file__).parent / "PROMPT_ALL.md", d / "PROMPT.md")
        (a.keys / f"{sid}.json").write_text(json.dumps(key, indent=1))
        print(f"{sid:3} {len(files):4} files, {len(extra):2} documents, {len(measures):3} measures, {len(key):4} cells, {sum(not k['discriminates'] for k in key)} weak", flush=True)


if __name__ == "__main__":
    main()
