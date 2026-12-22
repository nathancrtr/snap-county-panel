"""Which month each California county's CF 18 rows count, printed from the archive.

    uv run python scripts/ca_cf18_alignment.py            # each file's lists, then each county's best-fitting change
    uv run python scripts/ca_cf18_alignment.py Butte Napa  # those counties row by row

It reads the archived CF 18 and CF 296 workbooks, so it runs when `parse ca` has refused. The lists are
the ones in docs/sources/ca.md, *The CF 18's month by county*; the record they are held to is LATE_ROWS in
src/snap_panel/parse/ca_cf18_alignment.py."""

from __future__ import annotations

import math
import statistics
import sys
from collections import defaultdict

from snap_panel.commands.ca import known_unparsed, latest_workbooks
from snap_panel.fetch.archive import read_log
from snap_panel.parse.ca_cf18 import parse_cf18
from snap_panel.parse.ca_cf18_alignment import CANNOT_PLACE, Compared, compared_rows, is_late
from snap_panel.parse.ca_cf296 import parse_cf296
from snap_panel.paths import RAW_DIR, REPO_ROOT

CALLED = 2 / 3  # a file's side is called when its median misfit is under this share of the other's
NEAR = 0.05  # change months whose summed misfit is within this of the best are printed as possible
EXPEDITED = ("adp_expedited_approved_1_3d", "adp_expedited_approved_4_7d", "adp_expedited_approved_over_7d")


def fiscal_year(month: str) -> str:
    y = int(month[:4]) - (int(month[5:]) < 7)
    return f"{y}-{(y + 1) % 100:02d}"


def side(rows: list[Compared]) -> str:
    same, before = (statistics.median(r.misfits[k] for r in rows) for k in (0, 1))
    return "same month" if same < CALLED * before else "month before" if before < CALLED * same else "unclear"


def last_late(rows: list[Compared]) -> tuple[str, list[str], float]:
    """The last late row of the best single change from late rows to the rule, the others within NEAR, and
    how much better it fits than no change at all. `none` is no late row."""
    cost = {(rows[i - 1].month if i else "none"): sum(r.misfits[1] for r in rows[:i]) + sum(r.misfits[0] for r in rows[i:]) for i in range(len(rows) + 1)}
    best = min(cost, key=cost.get)
    return best, [m for m, c in cost.items() if c - cost[best] < NEAR], min(cost["none"], cost[rows[-1].month]) - cost[best]


def main(counties: list[str]) -> int:
    latest = latest_workbooks([r for r in read_log(RAW_DIR / "fetch_log.jsonl") if r.source_id == "ca" and r.path and r.path.endswith(".xlsx")])
    cf18, cf296 = [], []
    for report, out in (("cf18", cf18), ("cf296", cf296)):
        for name, rec in sorted(latest[report].items()):
            if known_unparsed(name):
                continue
            data = (REPO_ROOT / rec.path).read_bytes()
            out += parse_cf18(data, vintage="", raw_sha256="")[0] if report == "cf18" else parse_cf296(data, vintage="", raw_sha256="")
    rows = compared_rows(cf18, cf296)
    unknown = [c for c in counties if c not in rows]
    if unknown:
        print(f"not a county in the CF 18: {unknown}", file=sys.stderr)
        return 1

    if counties:
        expedited: dict[tuple[str, str], int] = defaultdict(int)
        for r in cf18:
            if r.measure in EXPEDITED and r.value is not None:
                expedited[(r.source_unit_name, r.month)] += r.value
        for c in counties:
            print(f"{c}: Report Month, Cell 37, the CF 296's that month and the month before, log ratio to each, Cells 60 to 62 summed" + (f"; from {CANNOT_PLACE[c]} the guard skips it" if c in CANNOT_PLACE else ""))
            for r in rows[c]:
                a, b = math.log(r.applications / r.same), math.log(r.applications / r.before)
                print(f"  {r.month} {'late' if is_late(c, r.month) else 'rule'} {r.applications:>7,} {r.same:>7,} {r.before:>7,}  {a:+.3f} {b:+.3f}  {expedited[(c, r.month)]:>6,}")
        return 0

    by_file: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for c, rs in compared_rows(cf18, cf296, every=True).items():
        for fy in sorted({fiscal_year(r.month) for r in rs}):
            by_file[fy][side([r for r in rs if fiscal_year(r.month) == fy])].append(c)
    for fy, sides in sorted(by_file.items()):
        print(f"FY {fy}, by the median misfit of all the file's rows:")
        for s, cs in sorted(sides.items()):
            print(f"  {s} ({len(cs)}): {', '.join(cs)}")
    print("\nThe last late row of the best single change to the rule (within brackets, the others nearly as good; then the gain over no change), small counts and repeated rows left out:")
    for c, rs in rows.items():
        if rs:
            best, near, gain = last_late(rs)
            print(f"  {c:16s} {best} [{', '.join(near) if len(near) < 6 else f'{near[0]} to {near[-1]}, {len(near)} rows'}] {gain:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
