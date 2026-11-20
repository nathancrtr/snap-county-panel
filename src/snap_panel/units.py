"""Units and their member counties: the tables the panel's consumers build from the crosswalk.

A unit is a county or, where a state reports something else, an office, a district or a tribal
agency; `crosswalk.unit_members()` lists the counties each multi-county unit covers. The page reads these.
"""

from __future__ import annotations

import polars as pl


def members_table(units: pl.DataFrame, members: dict[str, tuple[str, ...]]) -> pl.DataFrame:
    """(source_unit_id, member county_fips), one row per member; a county is
    its own single member. Units with no place are absent."""
    recs = []
    for unit, fips in units.select("source_unit_id", "county_fips").iter_rows():
        for m in members.get(unit, (fips,) if fips else ()):
            recs.append({"source_unit_id": unit, "member_fips": m})
    return pl.DataFrame(recs, schema={"source_unit_id": pl.Utf8, "member_fips": pl.Utf8})


def unit_population(popest: pl.DataFrame, mt: pl.DataFrame, year: int) -> pl.DataFrame:
    pop = popest.filter((pl.col("measure") == "population") & (pl.col("year") == year)).select("county_fips", pop="value")
    joined = mt.join(pop, left_on="member_fips", right_on="county_fips", how="left")
    return joined.group_by("source_unit_id").agg(
        population=pl.when(pl.col("pop").null_count() == 0).then(pl.col("pop").sum()).otherwise(None).cast(pl.Int64)
    )
