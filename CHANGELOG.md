# Changelog

What changed in each release of the panel and the page. A release is a dated
snapshot (`docs/BUILD.md`, "Releases"); its version is the date, `YYYY.MM.DD`,
the same as in `CITATION.cff`. Each release's notes on GitHub open with its
section from this file, followed by the figures generated from the build.

A change goes under **Unreleased** in the pull request that makes it, when it
changes what a reader gets: a state or unit added or dropped, a published
number corrected, a flag added or redefined, a column or file renamed, or a
change to the page. The weekly fetch's new months do not need a line. When a
release is cut, its pull request renames **Unreleased** to the version.

## Unreleased

The first public release.

**What it holds**

- The panel is one file, `panel.parquet` (Parquet is a table format that Python, R and DuckDB read). It holds monthly counts of participation in SNAP, the Supplemental Nutrition Assistance Program (formerly food stamps), for 34 states, read from the files each state publishes. A unit is a county or, where a state reports another way, the state's own unit, such as an Illinois office or New York City as one district. A unit that serves several counties or none has no county code. Two Illinois offices, Granite City and Elgin, carry the code of a county they share with another office, so neither is that county's total.
- The measures are persons, households and benefit dollars where a state prints them, and in some states adults, children, age groups, applications, denials, closures and renewals, and in North Carolina counts of able-bodied adults without dependents, active and closed. County counts of persons or households start in January 2023 in eighteen states, earlier in seven and later in nine.
- FNA, USDA's Food and Nutrition Administration (the Food and Nutrition Service until June 2026), publishes a monthly total for each state and the District of Columbia, held here from October 2019. These totals are the comparison for every panel state and the only series for the other 17 jurisdictions.
- The archive, the repository [snap-county-panel-archive](https://github.com/nathancrtr/snap-county-panel-archive), keeps every published file the panel is built from. Each value in the panel names its file by SHA-256, a fingerprint of the file's bytes, and by the date of that copy, its vintage. Each release reads the newest copy of a state's file, so a state's month can change between releases.
- The page has the country's count, a page for 33 of the states and for each of their units, notes on the numbers, and the downloads. It corrects four unit names the sources misspell or abbreviate. The ids the panel names units by do not change, and the state's notes give the name the source printed.

**How the numbers were checked**

- **Reconciliation.** Each state's monthly sum of persons and of households is compared with FNA's figure. A flag is a label on a row that says something about its value. A month more than 2 percent apart is flagged `fns_gap` and keeps the state's figure. Nothing is corrected. More than a quarter of the compared state-months carry the flag, and every compared month of persons in Michigan, Ohio and Oregon does; [the methods](https://github.com/nathancrtr/snap-county-panel/blob/main/docs/methods.md) say why, state by state. The check compares state sums, so it cannot see a count on the wrong county's row. Where a state's county table and FNA's figure are one count, as New York's and Alabama's persons are, agreement shows that and nothing more. Benefit dollars are outside the check. They are held to a wide guard, a state's sum between 0.95 and 1.60 of FNA's figure, and the page draws none.
- **The double read.** A language model read six measures from the county tables in the PDFs the code read as of November 3, 2026, in ten states, without seeing the code's output. Of the 88,935 cells the two readings share, 88,923 agree and none disagrees. The other 12 are 4 the code leaves null as a source defect and 8 the model read two ways. Not read this way are the other measures in those PDFs, the PDFs of Alabama, Hawaii, Kansas, Maryland and Vermont, the reports added since in the ten states, and every source that is not a PDF ([the double read's account](https://github.com/nathancrtr/snap-county-panel/blob/main/docs/validation/double-read.md)).
- **Earlier work.** Kelsey Pukelis's county-month file (study 39331 at ICPSR, the Inter-university Consortium for Political and Social Research; `pukelis2025` in [the literature list](https://github.com/nathancrtr/snap-county-panel/blob/main/docs/literature.md)), parsed independently from many of the same state publications, shares counts with the panel in 23 states. A pair is one unit's, or one group of units', count in one month that both files hold. The overlap ends where her file does, mostly April to June 2024. Persons or households are compared in 22 of the states, and in 17 every such pair is equal. Differences in Iowa, Maryland and some of California's counts of applications and their outcomes are not explained ([the comparison](https://github.com/nathancrtr/snap-county-panel/blob/main/docs/validation/pukelis-comparison.md)).

**Before using a number**

- Each state's count is its own, so a level in one state is not comparable with a level in another. Florida's applications, for one, are requests for assistance that may cover cash assistance and Medicaid as well as food assistance. A change within a state is comparable, with two exceptions. One is a series break, where a count stops being comparable with the months before (`series_break`). Illinois breaks in July 2025 and Alabama in May 2026, and four counts in California's report of applications and caseload movement (the CF 296) in July 2025. The other is a month flagged as a one-month event, which the page prints no change to or from. There are four kinds.
  - November 2025 in every state (`shutdown_nov2025`), when the federal shutdown of October 1 to November 12 delayed November's benefits in many states.
  - Ohio's October 2025 (`issuance_delayed`), whose report counts the benefits issued in the month, which the shutdown delayed.
  - Kansas's June 2023, May 2025 and July 2025 and Wisconsin's August 2026 (`unexplained_spike`), one-month dips or jumps the source does not explain. The page measures change from July 2025, so Kansas's pages print no change from it.
  - Florida's November and December 2024 and Georgia's October and November 2024 (`disaster_period`), after Hurricane Helene and, in Florida, Hurricane Milton. The state's count sits below FNA's in these months, and the flag asserts no cause. Georgia's are in the downloads only.
- A value the source withholds, omits or prints wrong is null with a flag (`suppressed`, `not_reported`, `source_defect`), never zero. Some defects are figures far from the months beside them, such as FNA's persons and households for North Dakota in October 2025, about an eighth of the months on either side. Others are rows the panel names as copies, such as California's Tehama County in June 2025, which prints its July row with the dollars multiplied by 100.
- Some rows that repeat the same unit's figures from an earlier month are kept as printed, with no flag. California's Tulare County in November 2025 repeats its October row, and eleven state-months in FNA's file repeat an earlier month of the same state. The notes page lists the eleven. Three fall in a panel state's series, Hawaii's July 2024, South Dakota's December 2025 and Virginia's January 2026, and are compared with the state's count like any other month; Virginia's carries `fns_gap`. The other eight are in states or months the panel does not hold.
- A county or region summed from smaller rows, some of which the source withheld, is kept and falls short of the full count (`omits_withheld`, in Massachusetts and Connecticut).
- A state month is not compared when the source leaves units out (`partial_month`) or no unit has a value, both marked `fns_partial`, or when FNA has no figure for it (`fns_missing`).
- FNA marks its newest months initial or preliminary and revises them, and the panel carries the marks (`fns_initial`, `fns_preliminary`).
- A state's own statewide row, flagged `state_total`, must not be added to its units.
- A row's month is the month its source prints, with two exceptions, each marked by a flag. Louisiana's closures are dated by the month they took effect, one month after the report that counts them (`closure_effective_month`). California's renewals counts are dated by the month the households' reports fell due, which by the form's rule is four months before the month it prints (`cohort_month`). In about half of California's counties the form's rows run a month later than that rule, and [California's source note](https://github.com/nathancrtr/snap-county-panel/blob/main/docs/sources/ca.md) lists them. In those counties the form's application counts also count the month before the one they carry, with no flag, and the statewide renewals row mixes two neighboring cohorts.
- Louisiana's Department of Health has published two versions of its closures effective September, October and November 2025. Its file of July 2026, which the panel reads, dates two of the same months' figures a month later than its file of December 2025. The July file's September figure (26,468) is in no earlier copy, and the December file's November figure (22,012) is in no month of the July file. Which is right is not known. The three months are flagged (`effective_month_disputed`) and marked on the page's chart, and the archive keeps the December file as the Internet Archive's Wayback Machine captured it on January 16, 2026.
- The page's notes and [the methods](https://github.com/nathancrtr/snap-county-panel/blob/main/docs/methods.md) hold the full account of each state.

**What it does not hold**

- A county series for the other 17 jurisdictions. [The inventory of sources](https://github.com/nathancrtr/snap-county-panel/blob/main/docs/snap_county_data_inventory.csv) says what each publishes. Four of them, Kentucky, Idaho, Oklahoma and Maine, have files in the archive that are not yet read into the panel.
- A page for Georgia, the one panel state with no count of persons. Its rows are in `panel.parquet`.
- A random or representative sample. The 34 are the states whose county counts the panel reads. By FNA's count for July 2025 they held 89 percent of participants in the 50 states and the District of Columbia, and the 33 with a count of persons held about 85 percent.
