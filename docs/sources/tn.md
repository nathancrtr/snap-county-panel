# Tennessee (tn) — source verification

Checked 2026-10-03 UTC (evening of 2026-10-02 US).

## In brief

Reconciled 2026-10-07; the figures below are the panel's as of 2026-12-21. Tennessee's persons are within
0.1% of FNA in 25 of the 45 months compared and diverge in episodes: 5.8 and 10.1% above
FNA in June and July 2023, 6.3 to 8.0% above from November 2024 to February 2025, and 4.3%
above in October 2025; from March to October 2024 they run 1.5 to 2.8% below. Ten persons
months and nine households months are outside the 2% tolerance and carry `fns_gap`, those
seven and April, May and July 2024 (households: not May). November 2025 is not among them.
Persons and households agree with FNA to 0.02% and only benefit dollars differ (ratio
1.377), and dollars never set `fns_gap` (decided 2026-10-12).

**June 2023** (decided 2026-12-22). Twenty counties jump in June 2023 and are back in July:
Benton, Cheatham, Decatur, Dickson, Giles, Hardin, Henderson, Henry, Hickman, Houston,
Humphreys, Lawrence, Lewis, Marshall, Maury, Montgomery, Perry, Robertson, Stewart and Wayne.
Their benefit dollars rise 40 to 54 percent from May, and no other county's rise by more than
1.3 percent. Every June 2023 row of the twenty carries `unexplained_spike`. The statewide row
does not: it rises 2.1 percent on persons and 1.4 percent on households. Persons jump in
nineteen of the twenty and households in a different nineteen, because two cells miss the jump
in all three reports that print the month. Henderson has 4,059 persons (3,842 in May) beside
3,090 households (1,967 in May), and Montgomery has 8,340 households (9,446 in May) beside
30,668 persons (20,532 in May). The values are kept as printed. The report explains neither the
jump nor the two cells. The two cells, which other figures contradict, carry the twenty
counties' `unexplained_spike` and not `doubtful_value`.

**Sumner County, February 2023** (decided 2026-12-22). All three reports that print the month
give Sumner 5,374 households, between 6,267 in January and 6,320 in March, while its persons
(13,166 in February, 13,125 in March) and its dollars hold steady. The state's households are
902 below FNA's in February and within 18 of it in January and March, so Sumner's figure looks
about 900 low. The right figure is printed nowhere. Sumner's households and the state's carry
`doubtful_value` for the month and are kept as printed (`parse/tn.py` `DOUBTFUL_CELLS`).

**March 2025** (read in the April 2025 report; decided 2026-12-24).
March 2025 is a `series_break` on persons and households, in every county and the statewide
row, and the panel puts `before_series_break` on the two counts' months from January 2023 to
February 2025 (`panel.MEASURE_BREAKS`). Benefit dollars do not break. Persons, households,
and benefit dollars are the only measures the report prints, so no other count steps with
them. The break is before July 2025, so every change the page gives from July 2025 stands,
and the page no longer draws the earlier months of persons or households. From February to March 2025 persons fall 7.4
percent (743,940 to 688,670) and households 7.4 percent (368,435 to 341,023) while benefit
dollars do not move ($142,404,471 to $142,595,599, up 0.1 percent). All 95 counties fall on
both counts, persons by 3.2 to 11.6 percent and households by 4.5 to 9.5, while their
dollars rise in 48 of the 95. Persons per household stay at 2.02. So dollars per
person step from $191 to $207 and stay: they are $186.0 to $200.3 in each of the 26 months
from January 2023 to February 2025 and $204.8 or more in each of the 21 months from March
2025 to November 2026. The step is in 90 of the 95 counties by the plainest test: each
one's lowest month of March to September 2025 is above its highest month of March 2024 to
February 2025. The other five, Carter, Hawkins, Johnson, Unicoi, and Washington, fail it on
October 2024 alone, when their dollars per person stand at $256 to $260 between $169 to
$187 in September and $171 to $187 in November. The report does not explain that month.
With October 2024 left out, all 95 pass. A loss of 27,412 households and 55,270 persons with no loss of dollars fits a change
in which cases are counted better than it fits a loss of participants; nothing published
says which cases. FNA's count of Tennessee makes a like step four months earlier. It falls
9.1 percent in November 2024 (758,323 to 689,477), and its dollars per person, $184.9 to
$189.4 in each month from January to August 2024, are $199 or more in each month from
October 2024 to April 2025. The state's count runs 1.5 to 2.8 percent below FNA's from March
to October 2024 and 6.3 to 8.0 percent above it from November 2024 to February 2025 (above).
From March 2025 the state's persons equal FNA's almost to the person: 688,670 against
688,650 in March 2025 and 696,791 against 696,762 in July 2025, and within 0.01 percent in
every month to September 2025. They part again in October 2025, 4.3 percent above FNA's,
and in January, March, and April 2026, 0.6 to 0.8 percent below. The four months from
November 2024, which carry `fns_gap`, fit a step that FNA's count had made and the state's
report had not yet made; neither agency says so.
`scripts/check_series_continuity.py tn 2025-03` (run again 2026-12-24) finds no county far
from its own history on either count, and a step in the ratio to FNA of 0.072 on persons
and 0.068 on households, larger than in all but one of the other months. On how alike the
counties' changes are, its two counts differ: the spread of county changes ranks 20th of 34
month pairs on persons, an ordinary month, and 33rd of 34 on households, wider than every
pair but one. So the script shows a fall in every county and a step against FNA, and does
not show a shift of one size everywhere; the counties' falls range from 3.2 to 11.6 percent
on persons and from 4.5 to 9.5 on households. The report gives no reason for the fall, and
DHS has not been asked.

## 1. Index and file discovery

- Index: https://www.tn.gov/humanservices/for-families/supplemental-nutrition-assistance-program-snap/snap-statistical-information.html , an HTML page listing one "SNAP Participation Report" per month with PDF and (from January 2022) XLSX links.
- Pattern from 2024: `https://www.tn.gov/content/dam/tn/human-services/documents/<YYYY>-<MM>%20SNAP%20Participation%20Report%20<Month>%20<YYYY>.pdf|.xlsx`. Examples: latest https://www.tn.gov/content/dam/tn/human-services/documents/2026-08%20SNAP%20Participation%20Report%20August%202026.xlsx ; July 2025 https://www.tn.gov/content/dam/tn/human-services/documents/2025-07%20SNAP%20Participation%20Report%20July%202025.xlsx .
- Older names are irregular: `2023%2010%20SNAP%20Participation%20Report%202023%20October.xlsx`, `2023-12%20...%20December%202023.xlsx`, `2022%20-01%20SNAP%20Participation%20Report.pdf` (stray space), `2019_06%20Snap...`, and `SNAP_Participation_<Month>_<YYYY>.pdf` for 2016–2018. Scrape the index; do not generate names.

## 2. Format

XLSX (machine-readable) from January 2022 onward, PDF for every month. One sheet per workbook; the sheet name varies (`Sheet1` in July 2025, `Table 1` in August 2026).

## 3. Geography

95 counties (Anderson … Wilson), one row each, plus a `Total` row after Wilson and a second `TOTAL` row after a repeated header at the bottom. No combined agencies.

## 4. Measures

Each file holds three months (the report month and the two before it), three columns each: `Individuals` (persons), `Caseloads` (cases/households), `Issuance` (USD, integer). Statewide July 2025: 696,791 individuals, 345,568 caseloads, $145,513,480. August 2026: 610,774 / 308,704 / $128,681,633.

## 5. Months

- Index links run monthly from January 2011 (nothing for 2010), twelve a year: PDF only for 2011 to 2021, PDF and XLSX for every month from January 2022 (January 2023's PDF link is the workbook), through August 2026.
- Latest: August 2026 (PDF and XLSX). July 2025: present (XLSX). All 2026 months January–August present.
- The latest month has advanced by one since July 2026, the latest when the source was first listed.

## 6. Hazards

- Fetch: no blocking (200 with both agents; Adobe AEM `/content/dam/` paths).
  Rechecked 2026-12-04: tn.gov now refuses the project agent. All 182 requests of the 2026-10-24 and 2026-12-03 fetches were served (200) to the archiver's browser agent, which it tries only after a 403 or 404, and a link-check agent got 403 on the index and on both report URLs on 2026-12-04. The files are still served to a browser agent.
- Each month appears in three consecutive files; values for the same month can differ between files (revisions). Take each file as a vintage of its three months and compare.
- Sheet name and the row-1 label cell position differ between files (A1 in 2026-08, B1 in 2025-07). Locate the `COUNTY` header row by content.
- Month labels sit in merged header cells (`'June 2026', None, None`), so month assignment is by column position relative to the label.
- Two total rows; use the first (`Total`) and check the second matches.
- The 2020 line holds twelve links like every other year. The 106 was about the number of times the string `2020` occurs in the page source (108 in the copy of 2026-10-07), mostly `%2020` in encoded file names. Filtering on "Participation Report" keeps every report from 2020 on and seven of 2019's, and drops the older names, which the pipeline does not fetch.
- **Suppression:** none found, and none would show. No report mentions withheld counts, no cell is blank, and the counties sum to the state row in every month. The smallest county is Moore, with 173 households and 325 persons (April 2026). Checked 2026-12-24 by searching the text of every archived file for wording about withheld counts, and by the smallest figures printed.

## 7. Download check

`2026-08 SNAP Participation Report August 2026.xlsx` (19,996 bytes) via curl with the project agent. Sheet `Table 1`, range A1:J103. Row 1: `August 2026`. Row 2: `COUNTY | June 2026 | | | July 2026 | | | August 2026 | |`. Row 3: `| Individuals | Caseloads | Issuance | Individuals | Caseloads | Issuance | Individuals | Caseloads | Issuance`. Row 4: `Anderson | 6268 | 3349 | 1238321 | 6377 | 3378 | 1259523 | 6350 | 3362 | 1242200`. Rows continue alphabetically to Wilson, then `Total`, a blank row, the repeated two header rows, and `TOTAL | 602165 | 304965 | 125023269 | 609516 | 308561 | 126034227 | 610774 | 308704 | 128681633`. The July 2025 file (21,666 bytes, sheet `Sheet1`) has the same layout with months May–July 2025 and the title in B1.

## Parser brief

1. Scrape the index for hrefs containing "Participation Report" and ending `.pdf` or `.xlsx`. Read the report month from the file name by one of two patterns (`YYYY-MM SNAP Participation Report ...`, with a hyphen, a space or ` -` between year and month, and `SNAP Participation Report YYYY <Month>`; the 2023 names use both patterns and all three separators). Skip names from before 2023, raise on any other name neither pattern reads, and archive each file as `<YYYY-MM>.<pdf|xlsx>`. The parser confirms the month against the third month label in row 2.
2. Find the row whose first cell is `COUNTY`; read the three month labels at columns B, E, H; the next row gives the measure order.
3. Read county rows until the first cell, stripped of spaces, equals `Total`; expect 95 rows.
4. Emit `persons`, `households`, `benefits_usd` once per month, from the newest report that prints the month; the older copies are compared with it and not emitted. A row's `vintage` is the fetch date that names the archive directory of the workbook it was read from (2026-10-07, 2026-10-24 or 2026-12-03 so far), not the report month; `raw_sha256` identifies the report.
5. Assert county sums equal the `Total` row for every column; raise if the two total rows disagree.

## Pipeline notes (2026-10-07)

Fetched 2026-10-07 into `data/raw/tn/2026-10-07/` (10 MB: the index page, 44 workbooks, 43 PDFs). `snap-panel parse tn` writes 44 months, 2023-01 to 2026-08, 96 units (95 counties and `tn:state`), three measures, 12,672 rows.

**Corrections to section 5.** Workbooks exist for every month from January 2022, not from October 2023, so no PDF is parsed. Both formats are archived from January 2023; there is no January 2023 PDF (the page's PDF line links the workbook for that month). Report names are read by two patterns (`YYYY-MM SNAP ...` with a space, hyphen or " -" separator, and `SNAP Participation Report YYYY <Month>`); names from before 2023 are skipped, any other unreadable name raises. Each file is archived as `<YYYY-MM>.<pdf|xlsx>` after its report month.

**Layout facts the parser relies on.** All 44 workbooks are A1:J103, one sheet (`Sheet1`, or `Table 1` from July 2026), `COUNTY` in A2. The `Total` and `TOTAL` rows are formulas over the county rows, so Total equals the county sums by construction and checks only that the cached values are intact; the FNA comparison is the real test. The first total row is spelled `Total ` (trailing space) in 42 files. Counties are not strictly alphabetical (McMinn and McNairy sit after Morgan) and the report prints `Dekalb` for Census's DeKalb; names are matched case-insensitively. Three issuance cells in the October and November 2023 reports carry cents (Hardin 741793.35, Lawrence 918671.16, Sumner 2248058.5); they are rounded half up. The April 2024 report's first label reads `Febuary 2024`; that spelling alone is accepted.

**Taking each month from the newest report.** A month appears in three reports; the kept copy is the one in the newest (report month plus two). Revisions between copies: of 85 older copies compared, 79 are identical in every cell. The six that differ are the copies of August, September, October and November 2023 printed in the reports for August to November 2023, all later corrected in a report one or two months on. Since the December 2023 report, no month has changed between reports (33 months, two to three copies each; the last two months, July and August 2026, have fewer copies). The August to November 2023 changes touch nearly every county but move the statewide figures little except September 2023: persons 753,214 as first printed against 698,818 corrected (FNA: 697,134); August 708,685 to 714,507 (FNA 713,783). The corrected copies are the ones nearer FNA. Revisions are not routine, so no flag is set: the kept copy is simply the corrected one. A future revision of a month already fetched would show up as a new vintage of the same month; the parser does not guard against that.

**Reconciliation against FNA** (county sum against `fns_state_monthly`, 44 months; July and August 2026 are `fns_missing`, so 42 compared):

| measure | ratio range | `fns_gap` months |
|---|---|---|
| persons | 0.9725 to 1.1013 | 10: 2023-06, 2023-07, 2024-04, 2024-05, 2024-07, 2024-11, 2024-12, 2025-01, 2025-02, 2025-10 |
| households | 0.9744 to 1.1008 | 9: the same minus 2024-05 |
| benefits_usd | 0.9322 to 1.3774 | 10: 2023-06, 2024-09, 2025-01, 2025-02, 2025-09, 2025-10, 2025-11, 2025-12, 2026-01, 2026-06 |

Rechecked 2026-12-04 (FNA's file of 2026-12-03): benefit dollars no longer set `fns_gap` (decided 2026-10-12), so the benefits row lists months more than 2% from FNA, not flagged months. The ten stand and October 2024 (0.926) and August 2026 (1.033) join them. The range is 0.9259 to 1.3774; FNA's October 2024 dollars rose in a later file, to $157,878,122. `fns_benefits_diverge` (outside 0.95 to 1.60) is on two months, 2024-10 and 2026-01. The persons and households rows stand as printed.

July 2025: 696,791 persons (FNA 696,762), 345,568 households (FNA 345,562), $145,513,480 (FNA $143,500,483, ratio 1.0140). These are the figures in the note's section 4. Persons match FNA to within 0.1% in 24 of the 44 months (exactly in 2) and households in 23 (exactly in 3); the rest fall outside it, 10 persons months and 12 households months by less than 2% and the gap months by more. The persons gaps are two episodes where TN and FNA disagree about the shape of the series, not a steady definitional offset: June and July 2023 (TN 795,059 and 721,295, FNA 751,375 and 654,939), and November 2024 to February 2025 (TN 740,000 against FNA 680,000 to 695,000, ratio about 1.07), with FNA about 2% above TN from March to October 2024. Neither series is smooth through the episodes. June 2023 is in TN's own file: nineteen counties rise 46 to 56% from May (78,675 to 119,264 persons together) and return in July (82,959), while the other 76 fall 3.5%, as FNA's state figure does. In July 2023 the nineteen are back and TN (721,295) is near its August level (714,507), while FNA prints 654,939 between 751,375 and 713,783. From November 2024 to February 2025 TN is flat while FNA's count falls 9.1% in November 2024; TN then falls 7.4% in March 2025 (743,940 to 688,670), in every county, to FNA's level. October 2025 is TN 660,488 against FNA 632,975, and November agrees to 0.01%. FNA's Tennessee count falls 8.3% in October and rises 11.7% in November, and no other state's falls and recovers by as much (the median of the 50 states with an October figure falls 0.7%); TN's own count dips 4.4% and recovers 7.0%. October lay inside the federal shutdown (October 1 to November 12, 2025); the cause of the gap is unconfirmed. Benefits swing in both directions by several percent from month to month (0.93 to 1.38) rather than running at a stable ratio, unlike New York and South Carolina; November 2025 is 1.377 and the adjacent October and December are 0.969 and 0.955, which looks like issuance timing across the shutdown. The cause of any of these is unconfirmed.

**Flags.** `state_total` (on `tn:state`) and `unexplained_spike` (on the twenty counties' June 2023 rows, above) and `doubtful_value` (on Sumner County's and the state's households, February 2023, above). Nothing is suppressed or missing in any file: every cell in every report is a number.

**What the parser refuses** (each names the report and sheet, and the row or column where it applies): a workbook with other than one sheet named `Sheet1` or `Table 1`; no `COUNTY` header in the first six rows; month labels not over B, E and H; labels that are not the three consecutive months ending in the report month taken from the file name; changed measure headers; a county not on the Census list, a repeated county, other than 95; a non-numeric, negative or fractional count; the layout below Total (blank, repeated headers, `TOTAL`, nothing more); `Total` and `TOTAL` disagreeing; county sums that differ from Total by 0.5 or more for counts or a dollar for issuance; two reports listing different units.

**Open questions.** Why TN and FNA diverge in the episodes above, and why benefits do not track. Whether FNA's TN figures are themselves revised (the 2024 series sits about 2% above TN while FNA's own November 2024 to February 2025 drops 7%).
