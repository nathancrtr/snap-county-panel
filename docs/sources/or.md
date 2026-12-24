# Oregon (or) — source verification

Checked 2026-10-03 UTC (evening of 2026-10-02 US).

## In brief

Reconciled 2026-10-07; the facts below were decided 2026-10-12. Oregon persons run 5 to 7%
below FNA while households and benefits match. Oregon is fetched by hand with
`snap-panel fetch or`, not by the weekly job, and the state replaces its file
in place more often than monthly, so a build between two fetches is not archived.

In the build of 2026-12-21 the panel holds August 2025 to November 2026. Over the 14 months
to September 2026 persons are 0.929 to 0.954 of FNA's, all `fns_gap`, households 0.985 to
1.004 and dollars 0.999 to 1.010.

The dashboard build of 2026-11-13 (archived 2026-12-03, months August 2025 to October 2026)
adds a column, `unemp`, to `cty`, `sw` and `metrics`: the monthly unemployment rate "from
the U.S. Bureau of Labor Statistics via FRED", null in the months BLS has not published.
It is not SNAP data. The parser reads past it, by name and only while its `metrics` entry
marks it external (`agg: "ext"`); any other new column is still refused.

## 1. Index and file discovery

- Landing page: https://www.oregon.gov/odhs/data/Pages/snap-data.aspx ("Oregon SNAP Data"). It carries an at-a-glance block ("SNAP at-a-glance: August 2026 — 639,261 people received SNAP, 395,448 households, $123.2 million") and the sentence "Monthly SNAP data Data is available from January 2026 through the most recent reporting month. The file is updated around the middle of each month." There is no download link on the page.
- The data lives in an iframe: https://bglass-odhs.github.io/SNAP_Dashboard_Page/snap_2071_dashboard.html (GitHub Pages; repository https://github.com/bglass-odhs/SNAP_Dashboard_Page contains only that one HTML file). The page embeds all data in `<script type="application/json" id="snap-data">`.
- The same URL serves every month (the file is replaced). Repository commits: 2026-09-15 "init", 2026-09-25 "Add files via upload updated to include data back to August 2025". Git history is the only vintage trail.

## 2. Format

HTML dashboard with embedded JSON; no PDF, Excel or CSV. The JSON is machine-readable: keys `meta`, `groups`, `metrics`, `counties`, `sw`, `cty`, `map`. `cty` is columnar: parallel arrays `YYYYMM, FIPS_Code, CountyName, hh, ind, age0_4, age5_17, age18_59, age60p, students, homeless, disabled, ben_avg, ben_sum`, 468 entries = 36 counties × 13 months. `sw` has the same metrics statewide. `meta.suppress` = 0; no nulls in any array.

## 3. Geography

36 counties with five-digit FIPS codes supplied (`41001 Baker` … `41071 Yamhill`). County `ind` sums equal statewide `ind` exactly in all 13 months (e.g. 202608: 639,261). Statewide `hh` 395,448 and `ben_sum` $123,205,609 for August 2026.

## 4. Measures

From `metrics` (label | tip): `hh` "Total Number of Households" ("SNAP households, sometimes called cases, receiving benefits during the month."); `ind` "Total Number of Individuals" ("Everyone included on a SNAP case during the month, counted once."); `age0_4`, `age5_17`, `age18_59`, `age60p` (60–64 and 65+ added together); `students` "Students of Higher Education"; `homeless` "Individuals-Unhoused"; `disabled`; `ben_avg` "Average Benefit Amount per HH" (ratio, USD); `ben_sum` "Sum of Benefit Amount" ("All SNAP benefits issued during the month."). Units: households, persons, USD.

## 5. Months

- `meta.months` = 202508 … 202608, i.e. August 2025 through August 2026 (13 months); `meta.latest` = 202608; `meta.generated` "September 25, 2026"; build `2071.2026-09-12.4`.
- July 2025: absent. The series starts August 2025, one month after the baseline.
- The page text ("from January 2026") understates the file: the 2026-09-25 commit added August–December 2025. An earlier reading that the series starts in January 2026 is therefore out of date, but "no pre-period" still holds for a July 2025 baseline.
- No earlier county series was found: the ODHS Data and Research index (https://www.oregon.gov/odhs/data/Pages/default.aspx) links only this page for SNAP; the Caseload Forecasting page (https://www.oregon.gov/odhs/data/pages/forecasting.aspx) has no SNAP-by-county links; the old `oregon.gov/dhs/assistance/food-benefits/pages/data.aspx` redirects to the ODHS food landing page. Not exhaustive: older PDFs may exist elsewhere on oregon.gov.

## 6. Hazards

- Fetch: fine. 200 with the project agent on oregon.gov (SharePoint) and on github.io; the GitHub API also answers unauthenticated.
- One file, replaced monthly, URL carries a build number (`snap_2071_`) that may change. Archive the HTML each run and read the iframe `src` from the landing page rather than hard-coding it.
- Dashboard text: "Figures come from administrative case records and may be revised." Keep vintages.
- The landing page's sentences about the latest month disagree with the file it embeds. On 2026-10-07 the page read "Participation increased 0.45% from previous month" and "There was a slight increase between July and August of 2026"; in the file statewide persons fall from 646,910 to 639,261 (1.18 percent), households and benefits fall too, and all twelve month-to-month steps are falls. Read the file, not the page's sentences.
  - Rechecked 2026-12-04: the sentence is gone from the landing page. The page archived 2026-10-24 printed "increased 1.08%" for September beside a fall of 1.08 percent in the file; the page archived 2026-12-03 prints "decreased 0.374 %" for October beside a fall of 0.53 percent.
- The page is SharePoint and the iframe is GitHub Pages maintained by one ODHS staff account (`bglass-odhs`); continuity depends on that account.
- **Suppression:** none. The dashboard file has a setting for it, `meta.suppress`, which is 0 in all four archived copies, and the parser stops if it is anything else. Small counts are printed: Wheeler County prints 1 student (October 2026) and 2 homeless persons (September 2025). Checked 2026-12-24.
- **Which copy is read.** `parse or` reads the newest archived copy of the dashboard for every month, so a month ODHS restates carries the restated figures.

## 7. Download check

`snap_2071_dashboard.html` (81,013 bytes) via curl with the project agent; first line "<!DOCTYPE html> <!-- snap-2071-dashboard build 2071.2026-09-12.4 -->". The JSON's first `cty` entries: YYYYMM 202508, FIPS_Code "41001", CountyName "Baker", hh 2058, ind 3326, age0_4 154. `meta` verbatim: agency "Oregon Department of Human Services", subtitle "General caseload information, by county", latest 202608, generated "September 25, 2026", suppress 0. `monthLbls` run "August 2025" … "August 2026".

## Parser brief

1. Fetch the landing page, extract the iframe `src`, fetch it, archive both.
2. Regex the `<script type="application/json" id="snap-data">…</script>` block, `json.loads`.
3. Zip the `cty` arrays into rows; month = `YYYYMM`; county_fips = `FIPS_Code`.
4. Emit `households` (hh), `persons` (ind), `benefits_usd` (ben_sum), and the sub-counts as their own measures; skip `ben_avg` or store it as a ratio.
5. Assert per-month county sums equal `sw` for hh, ind and ben_sum; raise if `meta.suppress` != 0 or any null appears.
6. Flag the series `series_break` with no July 2025 value; the earliest baseline Oregon supports is August 2025.

## Pipeline notes (2026-10-07)

Built as `fetch/or_.py`, `parse/or_.py`, `crosswalk/or_.py`, `commands/or_.py` (`or` is a Python keyword, as with `in_`). Archive: `data/raw/or/2026-10-07/{index.html,snap_2071_dashboard.html}`. The landing page's iframe `src` is read from the page; the dashboard is archived as served, and from 2026-12-22 the page is archived only when that address or its words change. The repository's git history is not fetched (the maintainer declined revision-history fetching for earlier states), so there is one vintage.

**Coverage.** 2025-08 to 2026-08, 13 months, 36 counties plus `or:state`, 37 units. Ten StateRow measures: `households`, `persons`, `benefits_usd`, `persons_age_0_4`, `persons_age_5_17`, `persons_age_18_59`, `persons_age_60plus`, `persons_students`, `persons_homeless`, `persons_disabled`. The age bands differ from `persons` by 0 to 18 in a county and month; they are carried as published. Students, homeless and disabled overlap the age bands and each other.

**Average benefit.** `ben_avg` is a ratio (statewide: total benefits over total households), so it is written as `benefit_avg_per_household_usd` (period_type month, unit usd) to `data/interim/or_mechanism.parquet` through MechanismRow, county and state rows, never to the panel.

**Cents.** `ben_sum` carries cents in August 2025, December 2025 and February 2026 (e.g. statewide 140277772.42 in August 2025). `benefits_usd` is rounded to whole dollars per row. County and statewide sums are checked unrounded (to half a cent), so the rounded county rows can differ from the rounded state row by a dollar in those months.

**Flags.** `series_break` on every row (no July 2025, so no pre-period; nothing in the file says definitions changed), `state_total` on `or:state`. `suppressed`, `not_reported`, `component_mismatch` are never emitted: suppression and nulls are refused, and county sums must equal the statewide series. No new flags.

**Refused.** Not exactly one `snap-data` script block; top-level, `meta`, `cty` or `sw` keys or column order other than those seen; `metrics` ids or aggregation rules changed; `meta.suppress` not 0; a null, non-numeric, negative or non-integer count; months that disagree between `meta.months`, `meta.latest`, `monthLbls`, `sw` and `cty`; a county list that is not the 36 Census 2020 Oregon counties by code and name; a repeated or missing county-month; county sums that differ from `sw` for any count or benefits.

**Reconciliation against FNA** (county sum over FNA state total, 2025-08 to 2026-06; FNA has not yet published 2026-07 and 2026-08, flagged `fns_missing`):

| measure | ratio range | fns_gap months |
| --- | --- | --- |
| persons | 0.934 to 0.954 | all 11 (2025-08 to 2026-06) |
| households | 0.991 to 1.004 | none |
| benefits_usd | 0.9998 to 1.0105 | none |

July 2025 (FNA only; Oregon has no value): persons 767,566, households 451,563, benefits $140,140,746. Oregon's August 2025 is persons 726,627 (FNA 763,773), households 447,382 (449,774), benefits $140,277,772 (139,457,100). Statewide `sw` equals the county sum in every month. The dashboard says its statewide figures "are built up from the 36 county records", so the equality is not a separate check. The cause of the persons gap is not established (see Open questions). The lowest month is August 2026 (0.929, against FNA's initial figure); before it, April to July 2026 ran 0.934 to 0.937.

Rechecked 2026-12-04: the shortfall has widened from 4.9 percent in August 2025 to 7.1 percent in August 2026 (against FNA's initial figure), while households stay within 1.5 percent.

**Open questions.** Why `ind` runs 5 to 7% below FNA persons while households match (Oregon says "everyone included on a SNAP case during the month, counted once"; FNA may count by a different date or include persons on cases that do not receive benefits). The landing page's "slight increase between July and August of 2026" is not in the file: August 2026 is the twelfth fall in twelve steps (section 6). Continuity depends on one GitHub account (`bglass-odhs`); the build number in the file name may change.

## Flag change, 2026-10-12

`series_break` is no longer set on Oregon rows. The flag means a change of
definition inside a series, and Oregon has none: its series starts in August
2025, which the months themselves show. Parser brief item 6 and the "Flags"
paragraph above describe the parser before this change.

## Adults and children, 2026-10-23

The dashboard has no adults or children column. The parser builds
`persons_children` as `age0_4 + age5_17` and `persons_adults` as `ind` less
that, both flagged `derived`, so the two add to `persons`.

The four age bands do not add to `ind`. In the 2026-10-07 file they sum to
more than it in 131 of 468 county-months, by 1 to 18 (Multnomah, October
2025: 8,208 + 27,208 + 77,780 + 27,468 = 140,664 against 140,646), and in 12
of 13 statewide months, by 1 to 92 (August 2025: 43,168 + 159,264 + 382,734
+ 141,481 = 726,647 against 726,627; May 2026 is the month that adds up).
They never sum to less. The statewide excess peaks in October 2025 (92)
and falls to 1 by July 2026. A person counted in two bands in one month, such as one whose
birthday crossed a boundary, would do this; the dashboard does not say.
In those rows `persons_adults` is not `age18_59 + age60p`, and both derived
rows carry `component_mismatch`. The bands themselves stay as published.

The series starts in August 2025, so Oregon has no July 2025 baseline.

## Age bands over time, 2026-12-24

Read in the four archived builds. From August 2025 to November 2026 the statewide count of
children under 5 (`age0_4`) rises 18.3 percent, from 43,168 to 51,048, while every other
band and the total fall: ages 5 to 17 by 15.2 percent (159,264 to 135,078), 18 to 59 by
19.8 percent, 60 and over by 12.3 percent, and persons by 15.1 percent (726,627 to
617,136). The under-5 count rises in 14 of the 15 monthly steps, every one but the last,
and in 35 of the 36 counties (Gilliam goes from 19 to 14); the other three bands and the
total fall in all 15. Children under 5 go from 21.3 to 27.4 percent of all children.
Texas, the other state here with a count under 5, falls 22 percent on that count over the
same months, about as much as its persons.

The dashboard says only "People served who were younger than 5." It does not say on what
date a person's age is taken. A count in which each person's age is taken at one late
date, and not in the month counted, would move this way: a child who was 4 in August 2025
and is 5 at that date is counted as 5 to 17 in every month, so the under-5 count of an
early month is short by the children who have since turned 5, and less short each month
toward that date. That is an inference from the figures, and nothing published confirms
it. The four builds archived from 2026-10-07 to 2026-12-22 print the same four age bands,
persons and households for every county and month they share (3,240 cells between the
newest two), so a month's ages did not change between those builds, and whatever date is
used is not the date of each build.

Nothing here is flagged. No published figure contradicts the bands, and the right ones
are not known. A reader should not compare Oregon's age bands across months as counts of
people of those ages. `persons_children` is the sum of the two youngest bands and
`persons_adults` is persons less that, so they cross only the line at 18, and whether
they are affected depends on the same unknown: children fall 8.1 percent over the 15
months (202,432 to 186,126) against 15.1 percent for persons. `persons`, `households` and
`benefits_usd` do not depend on age.
