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

- The panel, `panel.parquet`, holds monthly SNAP counts for 34 states, read from the files each state publishes. A unit is a county or, where a state reports another way, the state's own unit, such as an Illinois office or New York City as one district. A unit that is not one county carries no county code.
- The measures are persons, households and benefit dollars where a state prints them, and in some states adults, children, applications, denials, closures and renewals. County counts of persons or households start in January 2023 in eighteen states, earlier in seven (New York's in 2002) and later in nine (Oregon's, the last, in August 2025).
- FNA, USDA's Food and Nutrition Administration (the Food and Nutrition Service until June 2026), publishes a monthly total for each state and the District of Columbia, held here from October 2019. These totals are the comparison for every panel state and the only series for the other 17 jurisdictions.
- The archive, the repository `snap-county-panel-archive`, keeps every file the code reads. Each value in the panel names its file by SHA-256 and by the date of that copy, its vintage.
- The page has the country's count, a page for 33 of the states and for each of their units, notes on the numbers, and the downloads. It corrects four unit names the source misspells or abbreviates; unit ids do not change, and each state's notes give the name as printed.

**How the numbers were checked**

- **Reconciliation.** Each state's monthly sum of persons and of households is compared with FNA's figure. A flag is a label on a row that says something about its value. A month more than 2 percent apart is flagged `fns_gap` and keeps the state's figure. Nothing is corrected. More than a quarter of the compared state-months carry the flag, and every month of persons in Michigan, Ohio and Oregon does; `docs/methods.md` says why, state by state. The check compares state sums, so it cannot see a count on the wrong county's row. Where a state's county table and FNA's figure are one count, as New York's and Alabama's persons are, agreement shows that and nothing more. Benefit dollars are outside the check. They are held to a wide guard, a state's sum between 0.95 and 1.60 of FNA's figure, and the page draws none.
- **The double read.** A language model read six measures from the county tables in the PDFs that code used as of November 3, 2026, in ten states, without seeing the code's output. The two readings agree in all 88,923 cells both read. Not read this way are the other measures in those PDFs, the PDFs of Alabama, Hawaii, Kansas, Maryland and Vermont, the reports added since in the ten states, and every source that is not a PDF (`docs/validation/double-read.md`).
- **Earlier work.** Kelsey Pukelis's county-month file (ICPSR 39331, `pukelis2025` in `docs/literature.md`), parsed independently from many of the same state publications, shares counts with the panel in 23 states. The overlap ends where her file does, mostly April to June 2024. Persons or households are compared in 22 of the states, and in 17 every such pair is equal. Differences in Iowa, Maryland and some of California's application counts are not explained (`docs/validation/pukelis-comparison.md`).

**Before using a number**

- Each state's count is its own, so a level in one state is not comparable with a level in another. Florida's applications, for one, are requests for assistance that may cover cash assistance and Medicaid as well as food assistance. A change within a state is comparable, with two exceptions. One is a series break, where a count stops being comparable with the months before (`series_break`). Illinois breaks in July 2025 and Alabama in May 2026, and four counts in California's report of applications and caseload movement (the CF 296) in July 2025. The other is a month flagged as a one-month event, which the page prints no change to or from. November 2025, the month of the federal government shutdown, is flagged in every state (`shutdown_nov2025`). Florida's November and December 2024 and Georgia's October and November 2024, after the hurricanes of 2024, are flagged as disaster periods (`disaster_period`), with no cause asserted. Georgia's are in the downloads only.
- A value the source withholds, omits or prints wrong is null with a flag (`suppressed`, `not_reported`, `source_defect`), never zero. Some defects are figures far from the months beside them, such as FNA's persons and households for North Dakota in October 2025, about an eighth of the months on either side. Others are rows printed as a copy of another row, such as California's Tehama County in June 2025.
- A state month is not compared when some or all of its units have no value (`partial_month`, `fns_partial`) or FNA has no figure for it (`fns_missing`).
- FNA marks its newest months initial or preliminary and revises them, and the panel carries the marks (`fns_initial`, `fns_preliminary`). Eleven state-months in FNA's file repeat another month's persons and households for the same state. They are kept as printed and listed on the notes page.
- A state's own statewide row, flagged `state_total`, must not be added to its units.
- A row's month is the month its source prints, with two exceptions, each marked by a flag. Louisiana's closures are dated by the month they took effect, one month after the report that counts them (`closure_effective_month`). California's renewals counts are dated by the month the households' reports fell due, which by the form's rule is four months before the month it prints (`cohort_month`). In about half of California's counties the form's rows run a month later than that rule, and `docs/sources/ca.md` lists them.
- Louisiana's Department of Health has published two versions of its closures effective September, October and November 2025, the newer dating two of the same pages a month later, and which is right is not known. The panel reads the newer, of July 2026, and flags the three months (`effective_month_disputed`), which the page's chart marks. The archive keeps the older, of December 2025, as the Internet Archive's Wayback Machine captured it.
- The notes page (`#/notes`) and `docs/methods.md` hold the full account of each state.

**What it does not hold**

- A county series for the other 17 jurisdictions. `docs/snap_county_data_inventory.csv` says what each publishes. Four of them, Kentucky, Idaho, Oklahoma and Maine, have files in the archive that are not yet read into the panel.
- A page for Georgia, the one panel state with no count of persons. Its rows are in `panel.parquet`.
- A representative sample. The 34 states are the ones that publish, and they held 89 percent of participants in July 2025 by FNA's count.
