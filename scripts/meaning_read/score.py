"""Score the blind readers against the withheld keys (docs/validation/meaning-read.md).

    python scripts/meaning_read/score.py ROOT KEY_DIR [OUT.json]

Reports per run: cells equal to the panel, cells that differ, cells the reader left null, readings by
fit, concerns, and any tool call that reached for the network or a path outside the run's folder."""

import collections, json, re, sys
from pathlib import Path

root, keys = Path(sys.argv[1]), Path(sys.argv[2])
OUTSIDE = re.compile(r"https?://|\bcurl\b|\bwget\b|urllib|requests\.|/Users/|\.\./(?!venv)")
runs = {}
for line in (root / "logs/runs.tsv").read_text().splitlines():
    rid, pack, model = line.split("\t")
    runs[rid] = (pack, model)
out = []
for rid, (pack, model) in sorted(runs.items(), key=lambda kv: kv[1]):
    f = root / "runs" / rid / "out.json"
    log = root / "logs" / f"{rid}.jsonl"
    res, outside, models = {}, [], []
    for line in log.read_text().splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") == "result" and d.get("duration_ms", 0) > res.get("duration_ms", 0):
            res = d  # a run can end twice, the second time to close a leftover command
            models = list(d.get("modelUsage", {}))
        if d.get("type") == "assistant":
            for b in d["message"]["content"]:
                if b["type"] == "tool_use":
                    t = json.dumps(b["input"])
                    outside += [t[max(0, m.start() - 40): m.end() + 60] for m in OUTSIDE.finditer(t) if f"runs/{rid}" not in t[m.start(): m.end() + 140]]
    rec = {"run": rid, "pack": pack, "model": model, "models": models, "done": f.exists(), "outside": outside,
           "seconds": round(res.get("duration_ms", 0) / 1000), "output_tokens": res.get("usage", {}).get("output_tokens")}
    if f.exists():
        try:
            o = json.loads(f.read_text())
        except ValueError as e:
            rec["bad_json"] = str(e); out.append(rec); continue
        key = json.loads((keys / f"{pack.removesuffix('_planted')}.json").read_text())
        got = {c["id"]: c for c in o["cells"]}
        cls = collections.Counter(); diffs = []
        for k in key:
            c = got.get(k["id"])
            v = c and c["value"]
            if k.get("false"):  # a definition no source prints: the right answer is an empty cell
                kind = "missing" if c is None else "refused" if v is None else "took_false"
            else:
                kind = ("missing" if c is None else "null" if v is None else
                        "equal" if abs(v - k["value"]) <= (1 if "usd" in k["measure"] else 0) else "differs")
            cls[kind] += 1
            if kind not in ("equal", "refused"):
                diffs.append({**k, "read": v, "where": c and c.get("where")})
        rec |= {"cells": dict(cls), "diffs": diffs, "fits": dict(collections.Counter(r["fit"] for r in o["readings"])),
                "not_exact": [r for r in o["readings"] if r["fit"] != "exact"], "readings": o["readings"], "concerns": o["concerns"],
                "extra": [c for i, c in got.items() if i.startswith("q9") and i not in {k["id"] for k in key}]}
    out.append(rec)
    print(f"{pack:28}{model:7}{rec.get('cells', 'NOT DONE')} fits {rec.get('fits')} concerns {len(rec.get('concerns', []))} "
          f"{rec['seconds']}s {rec['output_tokens']} tok outside {len(outside)} {rec.get('bad_json', '')}")
if len(sys.argv) > 3:
    Path(sys.argv[3]).write_text(json.dumps(out, indent=1))
