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

- Every page's footer says "FNA data as of 2026-11-13", the date on FNA's November 2026 workbooks; it said 2024-03-08 once they arrived. Those workbooks print the date as text for fiscal years 2023 to 2026, which `parse fns` read as missing, leaving the date on the fiscal 2020 to 2022 workbooks. `parse fns` now reads the text, and refuses an as-of cell that is neither a date nor month/day/year.
- Ohio's combined unit for Defiance and Paulding continues past August 2026. From its September 2026 report the state prints the two counties as separate rows, with no note. The panel adds the two rows back into the combined unit, `oh:def_paulding`, and flags those months `derived`, so the unit keeps its series from January 2025 and its change from July 2025. The two counties are not units of their own; their separate figures are in the archived reports.
- Virginia's August 2026 benefit dollars are null with `source_defect`, in every locality and statewide. The state's workbook for that month prints issuance at two to four times July's in every locality, $356.3 million statewide beside $122.7 million in July and $119.6 million in September, while its persons and households are ordinary; FNA has $120.5 million. The month's persons and households are unchanged.
- Alabama is in the panel, the 26th state: households, persons and benefit dollars for its 67 counties, January 2023 to July 2026, from Table 19 of the Department of Human Resources' monthly statistical report, with recipients split by whether the household also receives public assistance (`persons_pa`, `persons_non_pa`). One more unit, `al:aesap`, holds the Alabama Elderly Simplified Application Project, whose cases the table assigns to no county (27 percent of the state's households in July 2025), so the counties alone are short of the state. The units sum to FNA's persons in all 43 months. In May 2026 about 21,600 households left the AESAP row, every county's households rose and the state's total fell 4.3 percent, its largest one-month fall, none of which the report explains. That month carries `series_break` and the months from it `after_series_break`, so the page prints no change from July 2025 for Alabama or its units after April 2026. The states in the panel now hold 80 percent of July 2025 participants. The page's sentence for a state whose series breaks after July 2025, and the glosses of `series_break`, `before_series_break` and `after_series_break`, no longer say that the count's definition changed, since Alabama's report gives no reason for its break.
- Maryland is in the panel, the 25th state: households, persons and benefit dollars for its 23 counties and Baltimore City, January 2023 to October 2026, from the Department of Human Services' fiscal-year statistical reports. Its count equals FNA's to within four persons in 34 of the 43 months compared; July 2023, August 2023 and November 2025 carry `fns_gap`. Its dollars are what the report calls net expenditures, printed to the cent and rounded (`cents_rounded`). November 2025's include $2,685,524 of state funds issued during the federal funding lapse and carry a new flag, `state_funds_in_benefits`. The states in the panel now hold 78 percent of July 2025 participants.
- Three fixes to the page. Florida's code 99, which holds a few applications and no participation count, no longer has a unit page, a search entry or a row in Florida's units table; its page failed to load. On a phone, a chart key's long labels wrap instead of running off the edge (the national chart's funding-lapse note, and the new-series note on Louisiana and Texas). The color legend under the units strip and the map no longer cuts off its last tick label.
- California's CF 296 caseload and recertification rows carry `includes_state_funded`: the form's cases open, added, closed and carried forward, and its recertifications, count cases of the state-funded California Food Assistance Program (CFAP) with CalFresh cases (18,278 of 3,303,120 open cases statewide in July 2025). The measures the form limits to cases with federal funding carry no flag, and neither do the application counts, where the form does not say. The page's data lists the flag on California's panel of cases opened and closed (`states/ca.json`); the state page's standing note already names it for California.
- Louisiana's closures panel says to read September and October 2026 together: the redeterminations and semi-annual reports put off a month for Tropical Storm Arthur closed in October, whose report prints no footnote and so carries no flag.
- Louisiana's closures effective September, October and November 2025 carry a new flag, `effective_month_disputed`. The Department of Health's file dates those pages a month later than the old department's copies of the same report did (its October and November figures were printed there as September and October, and its September page was not there), and which heading is right is not known. The values are as the Department of Health prints them.
- Louisiana's October 2025 and Texas's September 2025 are no longer series breaks. Louisiana's program changed departments that month and Texas's series moves from workbooks to a dashboard, and neither changes the count. The old Louisiana department's site kept serving the participation, age and applications reports, whose copies match the new department's in every cell through October 2025, and in neither state does any county's persons, households or age counts jump across the month, or the ratio to FNA change level (`scripts/check_series_continuity.py`; `docs/sources/la.md`, `docs/sources/tx.md`). Their rows lose `series_break` and `after_series_break`, and no value changes. On the page, both states and their units show a change from July 2025 again: the headline, the units strip, the shaded map and the table's change column.
- California's CF 256 rows carry `includes_state_funded`, as Minnesota's do: CDSS counts the state-funded California Food Assistance Program (CFAP) in its persons, households and benefits, and FNA does not, so California's persons run about 1 percent above FNA's. Federal persons and federal dollars, the parts FNA counts, carry no flag. The state page's standing note and the known-issues page name the flag for California; no month's comparison with FNA changes.
- The page has a form for reporting a number that looks wrong (`#/report`), reached from every footer, the state page's headline and units table, and the unit page's chart and table. It fills the state, unit, month and measure from the page the reader came from and opens the reader's email app with a message to hi@nthncrtr.com, whose address the form also prints for a reader without one.
- FNA's North Dakota persons and households for October 2025 are null with `source_defect`: FNA prints them at about a seventh of the months on either side beside a normal benefits figure, so North Dakota's line and the national line have no October 2025 point. The known-issues page says so. The Pukelis comparison is recomputed on the current panel; every row is unchanged.
- FNA's bi-annual county file (FNS-388A) prints some counties with another county's values, the whole row: Arizona in July 2025 (eleven of fifteen rows; Maricopa's count is on Mohave's row) and January 2021, North Carolina in five months from July 2021 to July 2025, Arkansas, Georgia, Maryland and Ohio in one or two months each. Those 56 rows are null with `source_defect`, found by matching every state's rows in all 22 months against their own level and the state's own county series. The time-limit forecast reads the panel's units for a state whose rows carry the flag; no forecast number changes.
- California's renewal cohorts: four county rows of the CF 18 that CDSS printed wrong are null with `source_defect` (Merced, May and December 2025, and Contra Costa, June 2026, at 30 to 70 times the county's other months; Alpine, October 2025, a copy of Amador's row), and so are the statewide figures for those four months, which added them in. The state page's renewals panel leaves those cohorts undrawn. `parse ca` refuses any other county month of this kind.

- The double read now covers every PDF page the parsers use (88,923 cells agree, none disagree); a measure the parser derives is left out of the comparison, and the few cells only one side read are listed in the validation note.
- The panel's `vintage` column is the date naming the archived copy's directory, as the dictionary says, in every source (it was a later refetch's date in 17 of 25). A parse command refuses a fetch that logged fewer files than the one before it. FNA's preliminary and initial months are drawn hollow on the Households view too; the state headline's status is the headline month's own, and the note under the units table gives each later month's own reason. A state month whose figure is whole no longer carries a placeholder row's `not_reported`. From the code review of 2026-11-03.
- Texas's State Office unit has a row in every month (null, `not_reported`, in the dashboard months, which print no such row), so its grid is complete like every other state's. The reconciliation gate is decided on the counts, so a month exactly 2 percent from FNA is inside the tolerance as the rule says. Three parsers refuse what they used to lose silently: New York a month missing a district, the FNA monthly workbook a block short of a month, Arizona's bulletin a moved or reordered column header. The weekly job keeps a week's archived files when its push fails.
- The double read now covers South Dakota's PDFs (5,226 cells, all agree); the methods note dates its claim and names the pages read since that wait for the next run.
- The cite line in every page's footer says "Unreleased, build <hash>" until the first release, and `CITATION.cff` carries no version until then. `docs/BUILD.md`'s state loop includes Virginia and its page section runs `parse abawd`, which `site data` needs.
- The panel: SNAP participation by county, or by the state's own office or
  district where it reports that way, and month, from the files 26 states
  publish. Persons, households and benefit dollars where the state prints
  them, with each state's series reconciled against FNA's state totals and
  every disagreement flagged rather than corrected.
- FNA's state totals for all 51 jurisdictions, as the comparison for every
  state and the only series for the states without one.
- The time-limit clock month counts
  no month before a state's own floor, so California and DC read September
  2026; a state line drawn after a series break names the month it starts
  from zero (Louisiana, October 2025) in the chart title and legend; the
  state headline says when FNA's latest figure is preliminary or initial;
  the unit page's Vintage column shows the date of the archived copy it
  links; every footer and the national Data block link the methods note and
  state the licenses; the units table says where it ends; the source line
  names every unit the map does not draw.
- The archive: every source file as it was fetched, with its URL, date and
  SHA-256 in `fetch_log.jsonl`, in the repository
  `nathancrtr/snap-county-panel-archive`.
- The page: a national view, one page per state and one per unit, each with
  its sources, flags and the panel's hash; a known-issues page that
  gathers every standing caveat, state by state; a how-to-cite line and a
  contact address on every page.
- `docs/validation/pukelis-comparison.md`: the panel against Kelsey Pukelis's
  county-month file (ICPSR 39331) on the months both cover.
