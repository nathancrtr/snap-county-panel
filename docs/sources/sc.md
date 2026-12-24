# South Carolina (sc) — source verification

Written 2026-11-14 from the project's code for this state (under
`src/snap_panel/`: the fetcher `fetch/sc.py`, the parser `parse/sc.py`),
the inventory row, the archived files and the panel. Using the data does
not require reading the code.

## 1. Index and file URLs

- The Department of Social Services (DSS) SNAP data page:
  https://dss.sc.gov/about/data-and-resources/family-assistance-data/supplemental-nutrition-assistance-program-snap/
- It links one PDF per month, newest first, each with the link text
  `MM/YYYY`. The files sit under per-file media ids (`/media/<id>/<name>.pdf`)
  and their names follow no pattern (`febtab13.pdf`,
  `july-2026-snap-tab13.pdf`, and `maytab13-june-2024.pdf` for May 2024).
  The links' title attributes are wrong in places (December 2025 is titled
  12/2026).
- So `fetch sc` archives the page, finds each PDF by its link text, and
  stores it as `<YYYY-MM>_<original name>`, where `YYYY-MM` is the link
  text's month. The parser checks that month against the one printed in the
  PDF. Fetched from January 2025.

## 2. Format

PDF, one page, one table, known inside DSS as "Tab 13". A "State Total" row
comes first, then the 46 counties in alphabetical order. The numbers are
right-aligned under centered headings, so the parser places each value in
its column by its right edge.

## 3. Geography

46 counties, each its own unit, and the State Total row, kept as unit
`sc:state` with the flag `state_total`. The counties' sum equals the State
Total row for households, persons and dollars in every month.

## 4. Measures

Six columns. The first three are the month's own; the last three are
fiscal-year-to-date figures, where South Carolina's fiscal year starts in
July.

| Column | Panel measure |
| --- | --- |
| Households, persons, benefits for the month | `households`, `persons`, `benefits_usd` |
| Fiscal year to date: average households, average persons, total benefits | `households_fytd_avg`, `persons_fytd_avg`, `benefits_usd_fytd` |

July 2025, statewide: 270,106 households, 564,900 persons, $116,871,627.

The fiscal-year-to-date columns are the state's own arithmetic and are wrong
in two of the issues the panel reads that can be checked (July 2025 on).
August 2025's averages are near double the month's figures (536,700
households against 268,158), because every county but Abbeville prints the
sum of July and August. December 2025's are a fifth too high, because each
is the six-month sum divided by five (315,038 households against a true
July-to-December average of 262,532, and 657,501 persons against 547,917). The first June 2026 file repeated May's
year-to-date benefits in every row. DSS replaced it at the same address with
the column corrected ($1,187,032,352 statewide; the server dates the
replacement 2026-10-05), and the panel reads the replacement, archived
2026-10-24. The first copy is kept in the archive under 2026-10-03. The
columns are carried as printed and never compared with anything.

## 5. Months

January 2025 to September 2026 in the build of 2026-11-14.

## 6. Hazards

- The footer's "Run Date" is wrong in several issues (January 2026 says
  1/31/2025, March 2026 says 2/321/2026). The parser takes the month from
  the title line and checks it against the fiscal-year line
  ("Fiscal Year (July 2026 to Date)").
- November 2025 has a stray second page of county names with no figures.
- An empty cell is null and flagged `suppressed`; a cell that is not a plain
  whole number (with `$` for dollars) stops the parser. No cell so far is
  empty.
- **Suppression:** none found, and none would show. No report mentions withheld counts,
  and the counties sum to the state row in every month. The smallest county prints 459
  households and 813 persons (McCormick, October 2026). Checked 2026-12-24 by searching
  the text of every archived file for wording about withheld counts, and by the smallest
  figures printed.
- **Which copy is read.** `parse sc` reads each month's report as the latest fetch found
  it, so a replaced report replaces the earlier copy, as June 2026's did (section 4).

## Against FNA

Persons and households equal FNA's figures to the person from April 2025,
and January to March 2025 differ by under 0.03 percent. FNA's figure is the
state's own report, so the match confirms that the two files hold one count.
Benefit dollars run 0 to 1.1 percent above FNA's (median 1.003), the
direction expected if FNA's figure is net and the state's is not. The reading
the evidence best supports is that FNA's figure is net of returns and
expungements and leaves out some replacements (`docs/notes/ny-benefits-gap.md`);
neither FNA nor most states document it.
