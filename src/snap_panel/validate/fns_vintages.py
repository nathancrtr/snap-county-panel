"""Two archived copies of FNA's state file, cell by cell: what FNA revised between them.

`compare` takes two frames of `parse fns` (parse/fns_state_monthly.py) and gives every state,
month, and measure whose figure is not the same in both, with what happened to it:

- `new`: no figure in the first file and one in the second, a month FNA had not yet published;
- `revised`: a figure in both, and not the same one;
- `withdrawn`: a figure in the first file and none in the second.

A cell the parser nulls as misprinted (DEFECT_CELLS, `source_defect`) in either file is left out
and counted, since the parser's null is not FNA's. docs/notes/fns-vintage-2026-10-23.md is the
first use, on the files of 2026-10-02 and 2026-10-23.
"""

from __future__ import annotations

from dataclasses import dataclass

import polars as pl

from snap_panel.parse.fns_state_monthly import DEFECT_FLAG

KEY = ["name", "month", "measure"]


@dataclass(frozen=True)
class Comparison:
    cells: int  # state, month, and measure in either file
    both: int  # with a figure in both
    empty: int  # with a figure in neither
    defects: int  # left out: named as misprinted in either file
    changes: pl.DataFrame  # name, month, measure, before, after, change, pct


def compare(before: pl.DataFrame, after: pl.DataFrame, level: str = "state") -> Comparison:
    def cells(df: pl.DataFrame, as_: str) -> pl.DataFrame:
        return df.filter(pl.col("level") == level).select(*KEY, pl.col("value").alias(as_), pl.col("flags").list.contains(DEFECT_FLAG).alias(f"{as_}_defect"))

    both = cells(before, "before").join(cells(after, "after"), on=KEY, how="full", coalesce=True)
    defect = pl.col("before_defect").fill_null(False) | pl.col("after_defect").fill_null(False)
    kept = both.filter(~defect)
    old, new = pl.col("before"), pl.col("after")
    changes = (kept.filter(old.is_null() != new.is_null()).vstack(kept.filter(old.is_not_null() & new.is_not_null() & (old != new)))
               .with_columns(pl.when(old.is_null()).then(pl.lit("new")).when(new.is_null()).then(pl.lit("withdrawn")).otherwise(pl.lit("revised")).alias("change"),
                             pl.when(old != 0).then(100.0 * (new / old - 1.0)).alias("pct"))
               .select(*KEY, "before", "after", "change", "pct").sort(KEY))
    return Comparison(cells=both.height, both=kept.filter(old.is_not_null() & new.is_not_null()).height,
                      empty=kept.filter(old.is_null() & new.is_null()).height, defects=both.height - kept.height, changes=changes)
