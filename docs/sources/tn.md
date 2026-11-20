# Tennessee (tn) — source verification

Checked 2026-10-03 UTC (evening of 2026-10-02 US).

## In brief

Reconciled 2026-10-07; the facts below were decided 2026-10-12. Tennessee diverges in
episodes (June to July 2023, November 2024 to February 2025, October and November 2025), up
to 10% in persons.

## 1. Index and file discovery

- Index: https://www.tn.gov/humanservices/for-families/supplemental-nutrition-assistance-program-snap/snap-statistical-information.html , an HTML page listing one "SNAP Participation Report" per month with PDF and (from October 2023) XLSX links.
- Pattern from 2024: `https://www.tn.gov/content/dam/tn/human-services/documents/<YYYY>-<MM>%20SNAP%20Participation%20Report%20<Month>%20<YYYY>.pdf|.xlsx`. Examples: latest https://www.tn.gov/content/dam/tn/human-services/documents/2026-08%20SNAP%20Participation%20Report%20August%202026.xlsx ; July 2025 https://www.tn.gov/content/dam/tn/human-services/documents/2025-07%20SNAP%20Participation%20Report%20July%202025.xlsx .
- Older names are irregular: `2023%2010%20SNAP%20Participation%20Report%202023%20October.xlsx`, `2023-12%20...%20December%202023.xlsx`, `2022%20-01%20SNAP%20Participation%20Report.pdf` (stray space), `2019_06%20Snap...`, and `SNAP_Participation_<Month>_<YYYY>.pdf` for 2016–2018. Scrape the index; do not generate names.

## 2. Format

XLSX (machine-readable) from October 2023 onward, PDF for every month. One sheet per workbook; the sheet name varies (`Sheet1` in July 2025, `Table 1` in August 2026).

## 3. Geography

95 counties (Anderson … Wilson), one row each, plus a `Total` row after Wilson and a second `TOTAL` row after a repeated header at the bottom. No combined agencies.

## 4. Measures

Each file holds three months (the report month and the two before it), three columns each: `Individuals` (persons), `Caseloads` (cases/households), `Issuance` (USD, integer). Statewide July 2025: 696,791 individuals, 345,568 caseloads, $145,513,480. August 2026: 610,774 / 308,704 / $128,681,633.

## 5. Months

- Index links run from 2010/2011 (two items each), 2015–2019 (PDF), 2020 (106 links, apparently including other documents), and monthly through August 2026. XLSX from October 2023.
- Latest: August 2026 (PDF and XLSX). July 2025: present (XLSX). All 2026 months January–August present.
- The latest month has advanced by one since July 2026, the latest when the source was first listed.

## 6. Hazards

- Fetch: no blocking (200 with both agents; Adobe AEM `/content/dam/` paths).
- Each month appears in three consecutive files; values for the same month can differ between files (revisions). Take each file as a vintage of its three months and compare.
- Sheet name and the row-1 label cell position differ between files (A1 in 2026-08, B1 in 2025-07). Locate the `COUNTY` header row by content.
- Month labels sit in merged header cells (`'June 2026', None, None`), so month assignment is by column position relative to the label.
- Two total rows; use the first (`Total`) and check the second matches.
- 2020 index entries are noisy (106 links) — filter on "Participation Report".

## 7. Download check

`2026-08 SNAP Participation Report August 2026.xlsx` (19,996 bytes) via curl with the project agent. Sheet `Table 1`, range A1:J103. Row 1: `August 2026`. Row 2: `COUNTY | June 2026 | | | July 2026 | | | August 2026 | |`. Row 3: `| Individuals | Caseloads | Issuance | Individuals | Caseloads | Issuance | Individuals | Caseloads | Issuance`. Row 4: `Anderson | 6268 | 3349 | 1238321 | 6377 | 3378 | 1259523 | 6350 | 3362 | 1242200`. Rows continue alphabetically to Wilson, then `Total`, a blank row, the repeated two header rows, and `TOTAL | 602165 | 304965 | 125023269 | 609516 | 308561 | 126034227 | 610774 | 308704 | 128681633`. The July 2025 file (21,666 bytes, sheet `Sheet1`) has the same layout with months May–July 2025 and the title in B1.

## Parser brief

1. Scrape the index for hrefs containing "Participation Report" and ending `.xlsx`; archive each; derive the report month from the `YYYY-MM` prefix and confirm it against the third month label in row 2.
2. Find the row whose first cell is `COUNTY`; read the three month labels at columns B, E, H; the next row gives the measure order.
3. Read county rows until the first cell equals `Total`; expect 95 rows.
4. Emit `persons`, `households`, `benefits_usd` for each of the three months; tag the vintage with the file's report month.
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

July 2025: 696,791 persons (FNA 696,762), 345,568 households (FNA 345,562), $145,513,480 (FNA $143,500,483, ratio 1.0140). These are the figures in the note's section 4. Persons match FNA to within 0.1% in 22 of the 42 months (exactly in 2) and households in 21 (exactly in 3); the rest fall outside it, 10 persons months and 12 households months by less than 2% and the gap months by more. The persons gaps are two episodes where TN and FNA disagree about the shape of the series, not a steady definitional offset: June and July 2023 (TN 795,059 and 721,295, FNA 751,375 and 654,939, the months around the end of the emergency allotments and the start of unwinding), and November 2024 to February 2025 (TN 740,000 against FNA 680,000 to 695,000, ratio about 1.07), with FNA about 2% above TN from March to October 2024. TN's own series is smooth through both. October 2025 is TN 660,488 against FNA 632,975 and November agrees to 0.01%, which fits the shutdown month. Benefits swing in both directions by several percent from month to month (0.93 to 1.38) rather than running at a stable ratio, unlike New York and South Carolina; November 2025 is 1.377 and the adjacent October and December are 0.969 and 0.955, which looks like issuance timing across the shutdown. The cause of any of these is unconfirmed.

**Flags.** Only `state_total` (on `tn:state`). Nothing is suppressed or missing in any file: every cell in every report is a number. No new flag.

**What the parser refuses** (each names the report and sheet, and the row or column where it applies): a workbook with other than one sheet named `Sheet1` or `Table 1`; no `COUNTY` header in the first six rows; month labels not over B, E and H; labels that are not the three consecutive months ending in the report month taken from the file name; changed measure headers; a county not on the Census list, a repeated county, other than 95; a non-numeric, negative or fractional count; the layout below Total (blank, repeated headers, `TOTAL`, nothing more); `Total` and `TOTAL` disagreeing; county sums that differ from Total by 0.5 or more for counts or a dollar for issuance; two reports listing different units.

**Open questions.** Why TN and FNA diverge in the episodes above, and why benefits do not track. Whether FNA's TN figures are themselves revised (the 2024 series sits about 2% above TN while FNA's own November 2024 to February 2025 drops 7%).
