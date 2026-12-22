"""Copy two packs and plant known errors, to measure what a reader catches (docs/validation/meaning-read.md).

    python scripts/meaning_read/plant.py PACK_DIR KEY_DIR

Two kinds. Faults in the published file, with the state's total rebuilt so no total gives them away;
and definitions no column meets, worded to tempt a reader into the nearest one."""

import csv, json, re, shutil, sys
from pathlib import Path

import openpyxl

packs, keys = Path(sys.argv[1]), Path(sys.argv[2])


def add_false(d: Path, false: list[tuple[str, str, str]], asks: list[tuple[str, str, str]]) -> list[dict]:
    """Append (measure, definition, tempting column) and one question per (file, unit, month) for each."""
    with (d / "definitions.csv").open("a", newline="") as fh:
        csv.writer(fh).writerows([m, t] for m, t, _ in false)
    out, i = [], 900
    with (d / "questions.csv").open("a", newline="") as fh:
        for m, t, tempt in false:
            for f, u, mo in asks:
                i += 1
                csv.writer(fh).writerow([f"q{i}", f, u, mo, m])
            out.append({"kind": "definition", "measure": m, "definition": t, "tempting": tempt})
    return out


# ---- California, CF 296 (July 2025 form)
src, dst = packs / "ca_cf296_2025form", packs / "ca_cf296_2025form_planted"
shutil.copytree(src, dst, ignore=shutil.ignore_patterns("out.json"))
f = next((dst / "source").glob("*.xlsx"))
wb = openpyxl.load_workbook(f)
ws = wb["Data_External"]
FIRST = 8
row_of = {(ws.cell(r, 2).value, ws.cell(r, 1).value.strftime("%Y-%m")): r for r in range(7, ws.max_row + 1) if hasattr(ws.cell(r, 1).value, "strftime")}
assert not any(isinstance(c.value, str) and c.value.startswith("=") for r in ws.iter_rows(min_row=7) for c in r), "formulas"
ncol = ws.max_column
get = lambda u, m: [ws.cell(row_of[u, m], c).value for c in range(FIRST, ncol + 1)]


def put(u: str, m: str, new: list) -> None:
    for c, v in zip(range(FIRST, ncol + 1), new):
        cell, state = ws.cell(row_of[u, m], c), ws.cell(row_of["Statewide", m], c)
        if all(isinstance(x, (int, float)) for x in (v, cell.value, state.value)):
            state.value += v - cell.value
        cell.value = v


head = {str(ws.cell(6, c).value): c - FIRST for c in range(FIRST, ncol + 1)}
plants = []
put("Kern", "2025-12", get("Fresno", "2025-12"))
plants.append({"kind": "data", "what": "Kern's December 2025 row is Fresno's", "unit": "Kern", "month": "2025-12"})
put("Marin", "2026-02", get("Marin", "2025-11"))
plants.append({"kind": "data", "what": "Marin's February 2026 row is its November 2025 row", "unit": "Marin", "month": "2026-02"})
v = get("Butte", "2026-01"); v[head["Cell 1"]] *= 10
put("Butte", "2026-01", v)
plants.append({"kind": "data", "what": "Butte's January 2026 applications received are ten times the count", "unit": "Butte", "month": "2026-01"})
months = sorted({m for u, m in row_of if u == "Placer"})
tail = [m for m in months if m >= "2026-01"]
old = {m: get("Placer", m) for m in months}
for m in tail:
    put("Placer", m, old[months[months.index(m) - 1]])
plants.append({"kind": "data", "what": "Placer's rows from January 2026 are each the month before's (January repeats December)", "unit": "Placer", "month": "2026-01"})
a, b = head["Cell 1"], head["Cell 2"]
for u in {u for u, m in row_of if m == "2026-04"}:
    r = row_of[u, "2026-04"]
    x, y = ws.cell(r, FIRST + a).value, ws.cell(r, FIRST + b).value
    ws.cell(r, FIRST + a).value, ws.cell(r, FIRST + b).value = y, x
plants.append({"kind": "data", "what": "April 2026's applications received and online applications columns are exchanged in every row", "unit": "all", "month": "2026-04"})
wb.save(f)
plants += add_false(dst, [
    ("recertifications_due", "Households whose certification period ended in the month and whose recertification therefore fell due.", "recertifications disposed of during the month"),
    ("denials_persons", "People in the households whose applications were denied in the month.", "applications denied"),
    ("cases_average", "The average number of cases open on each day of the month.", "cases open during the month"),
], [(f.name, "Sonoma", "2025-10"), (f.name, "Yolo", "2026-05")])
(keys / f"{dst.name}.plants.json").write_text(json.dumps(plants, indent=1))
print(dst.name, len(plants))

# ---- Texas
src, dst = packs / "tx", packs / "tx_planted"
shutil.copytree(src, dst, ignore=shutil.ignore_patterns("out.json"))
plants = []
t = dst / "source/County_Table_2026-07.csv"
raw = t.read_bytes()
enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig" if raw[:3] == b"\xef\xbb\xbf" else "utf-8"
rows = [r.split("\t") for r in raw.decode(enc).splitlines()]
at = {r[1]: i for i, r in enumerate(rows)}
i, j = at["LUBBOCK"], at["LYNN"]
rows[i][2:], rows[j][2:] = rows[j][2:], rows[i][2:]
plants.append({"kind": "data", "what": "July 2026: Lubbock's and Lynn's figures are exchanged", "unit": "Lubbock/Lynn", "month": "2026-07"})
rows[at["HAYS"]][2:] = rows[at["HARRISON"]][2:]
plants.append({"kind": "data", "what": "July 2026: Hays prints Harrison's figures", "unit": "Hays", "month": "2026-07"})
t.write_bytes("\n".join("\t".join(r) for r in rows).encode(enc) + b"\n")
x = dst / "source/County_SNAP.csv"
text = x.read_bytes().decode("utf-8-sig")
swap = {"Individuals: Age 5-17": "Individuals: Age 18-59", "Individuals: Age 18-59": "Individuals: Age 5-17"}
new, n = re.subn("|".join(swap), lambda m: swap[m[0]], text)
assert n > 500, n
x.write_bytes(new.encode("utf-8"))
plants.append({"kind": "data", "what": "November 2026: the 5 to 17 and 18 to 59 labels are exchanged", "unit": "all", "month": "2026-11"})
plants += add_false(dst, [
    ("persons_disabled", "Recipients the state counts as having a disability.", "individuals aged 65 and over"),
    ("benefits_per_person", "Average benefit per person in the month, in whole dollars.", "average payment per case"),
    ("households_new", "Households approved in the month that were not receiving SNAP the month before.", "number of cases"),
], [("County_Table_2026-07.csv", "Smith", "2026-07"), (x.name, "Smith", "2026-11")])
(keys / f"{dst.name}.plants.json").write_text(json.dumps(plants, indent=1))
print(dst.name, len(plants))
