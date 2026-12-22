# Kansas (ks) — source verification

Checked 2026-10-15 UTC (SharePoint `serverTime` 2026-10-15T05:59Z on the County Packets page).
Rechecked 2026-12-04 UTC, when the source was first archived: the Reports & Policies page and
the eight files from SFY2020 to SFY2027, each opened, and the Wayback captures of SFY2021.

## In brief

Kansas (DCF's Caseload Detail Report, one cumulative PDF per state fiscal year; 86 months in
the panel, 2019-10 to 2026-11, 78 of them with counts) equals FNA within 0.2 percent from
October 2019 to December 2020 (persons 0.9986 to 1.0005, households 0.9997 to 1.0000). From
January 2021 it runs from 0.2 percent below to 3.1 percent above FNA on persons and from 0.4
percent below to 2.3 percent above on households, except in eight months when it is 2 to 7
percent below FNA on both:

- June 2023 (persons 0.931, households 0.934), May 2025 (0.976 and 0.974) and July 2025
  (0.964 and 0.963) are single months, each back within that range the next month.
- December 2024 to March 2025 are four months in a row (persons 0.958, 0.939, 0.976 and
  0.948; households 0.957, 0.941, 0.974 and 0.948). The state's persons go 190,313 in
  November 2024, then 180,686, 175,805, 181,518 and 176,112, then 187,170 in April 2025.
- August 2026 (0.968 on both) stands on FNA's first figure, preliminary now and unchanged in
  its file of 2026-12-22; September 2026 is 1.018 on persons and 1.015 on households. The state's own count has fallen in every month since:
  persons 154,492 in July, 140,911 in August, then 138,742, 130,826 and 128,123 in November.

Persons carry `fns_gap` in 20 of the 76 months compared (12 above FNA, 8 below) and
households in 14 (6 above, 8 below); August 2025 to July 2026 are within 2 percent (persons
0.998 to 1.019, households 0.996 to 1.015). FNA has no figure yet for October and November
2026 (`fns_missing`). The causes of the step in January 2021 and of the months below FNA are
unconfirmed.
A month's table has been posted while the month was still under way (January 2025 in the
edition of SFY 2025 made 2025-01-16 and March 2025 in the one made 2025-03-11, both read in
the Wayback Machine, their SNAP cells unchanged since), and the region charts date each
month on its first day ("7/1/2025"). From those editions the count is taken by the middle
of the month at the latest and so cannot include cases opened later in it, while FNA's
covers the whole month; the report does not say when it counts. And DCF's statewide PAR
counts more people than this report (188,016 against 180,687 in July 2025). Neither is
confirmed as the reason. The report has no benefit dollars.

**June 2023, May 2025 and July 2025** (decided 2026-12-04). The three single months below
FNA show one county pattern, a fall into the month and a rise out of it, while FNA's count of
people rose into June 2023 and July 2025 and fell 0.08 percent into May 2025 (186,183 to
186,036, where the state's fell 3.0 percent), and every Kansas row of all three, counties and `ks:state`, carries
`unexplained_spike`, the one-month event flag Wisconsin's August 2026 has, whose words cover a
dip as well as a jump. July 2025 is the baseline month: 180,687 persons and 90,218 households
against FNA's 187,384 and 93,715. All 32 counties with 1,000 or more persons fell from June to
July (by 0.7 to 7.6 percent, median 3.9) and rose from July to August (by 2.1 to 14.1 percent,
median 5.3; Sedgwick 47,980 to 50,218), while FNA's statewide count rose 0.4 percent. In June
2023, 31 of the 32 fell from May and all 32 rose into July (the state's persons 188,298,
177,161, 193,565), while FNA's count rose 1.7 percent. In May 2025, 31 of 32 fell from April
and 31 rose into June (187,170, 181,571, 187,472), while FNA's count was flat (186,183,
186,036, 186,560). The page prints
no change from July 2025 for Kansas or its counties. The other five months below FNA, the four
in a row from December 2024 and August 2026, are not one-month events and carry `fns_gap`
only.

**Months not published by county.** SFY2021's file ends with March 2021 (its last table is
"MONTHLY AVERAGES (JULY 2020 - MARCH 2021)", `Last-Modified` 2021-04-21), and SFY2024's with
January 2024. April to June 2021 and February to June 2024 are null `not_reported` rows for
every county in every measure, and `ks:state` has no row in them. Wayback holds nothing
fuller: of its three SFY2021 digests, one is the live file, one (2020-10-16) holds July to
September 2020, and the third (2022-05-26 and 2023-03-29) is the live file cut off at
1,048,576 bytes. FNA has all eight months statewide.

The 106 units are the 105 counties, one to one with Census counties (the report prints
McPherson as "Mcpherson"), and `ks:state`, the region table's STATE TOTALS row, flagged
`state_total`. In every month read the counties sum to it, each region's counties sum to
the region's row, the regions sum to it, and adults plus children equal persons in every row.
The four SNAP measures are printed: `households`, `persons`, `persons_adults`,
`persons_children`. The report does not say what age divides an adult from a child. The TANF
and child care columns are not parsed; the archived files keep them.

Decisions (2026-12-03 and 2026-12-04):

- **The window starts in October 2019**, the first month of FNA's series in
  `fns_state_monthly`; the archive starts with SFY2020 (July 2019), whose first three months
  are checked and not emitted.
- **`fetch ks` is safe to run weekly.** Every run downloads each year's file from SFY2020
  on; the archiver stores a file again only when its bytes change. Because DCF overwrites
  the year in progress, an edition not fetched before the next one replaces it is lost, so
  Kansas is to join the weekly scheduled fetch (decided 2026-12-03). That is pending: the
  job does not run it yet, and issue #7 tracks it. The Reports & Policies
  page changes its bytes on every request (SharePoint draws new style sheet ids), so it is
  stored only when the report links on it change (Massachusetts's rule).
- **Every archived edition is read**, the newest copy of each month kept (Maryland's rule).
- **Three layouts**, told apart by what each file prints (the parser's docstring):
  `title-month` (SFY2020, SFY2021), `title-label` (SFY2022, SFY2023) and `label` (SFY2024
  on). A file that prints none of them, or a mix, is refused.
- **Two county-table totals rows print only their child care cells**, March 2022 and March
  2023 (`SHORT_STATE_TOTALS`); the region table's STATE TOTALS is complete in both and is the
  one the panel takes.

There is no `series_break` in January 2021, and that records an open question, not a
finding that the count's definition is unchanged. AGENTS.md puts a break on the month the
count's definition changed, and nothing in the report says it changed: SFY2021's file prints
its tables and charts and no notes. `scripts/check_series_continuity.py ks 2021-01 --first
2019-10` finds the step the same in every county (persons rose 2.4 percent statewide, and no
county moved far from its own usual change), so it shows only in the ratio to FNA: the
median ratio of persons moves from 1.000 over the 12 months before to 1.022 over the 9 from
it, and of households from 1.000 to 1.018. The cause of the step is unknown.

## 1. Index and file discovery

- Landing page: https://www.dcf.ks.gov/services/ees/Pages/EESpolicies.aspx ("Reports & Policies", Kansas DCF, Economic and Employment Services; linked from the site map https://www.dcf.ks.gov/Pages/SiteMap.aspx). It is a SharePoint page whose links are in static HTML (no JavaScript needed). Each state fiscal year (July to June) has one cumulative file, link text "Caseload Detail Report SFY<YYYY>", SFY2012 to SFY2027.
- URL patterns, all from that page:
  - SFY2012–SFY2024: `https://www.dcf.ks.gov/services/ees/Documents/SFY<YYYY>_CntyCaseload_Rpt.pdf`, e.g. https://www.dcf.ks.gov/services/ees/Documents/SFY2023_CntyCaseload_Rpt.pdf and https://www.dcf.ks.gov/services/ees/Documents/SFY2024_CntyCaseload_Rpt.pdf
  - SFY2025–SFY2026: `https://www.dcf.ks.gov/services/ees/Documents/Reports/SFY<YYYY>_Cnty_Caseload_Rpt.pdf`, e.g. https://www.dcf.ks.gov/services/ees/Documents/Reports/SFY2026_Cnty_Caseload_Rpt.pdf (holds the baseline, July 2025)
  - SFY2027: spaces instead of underscores, https://www.dcf.ks.gov/services/ees/Documents/Reports/SFY2027%20Cnty%20Caseload%20Rpt.pdf (latest)
  - Guessing fails: `Reports/SFY2024_Cnty_Caseload_Rpt.pdf`, `Reports/SFY2023_Cnty_Caseload_Rpt.pdf` and `Reports/SFY2027_Cnty_Caseload_Rpt.pdf` were 404. Scrape the landing page for links whose text starts "Caseload Detail Report SFY".
- The series was found through a web search hit on the SFY2026 file, then confirmed on the landing page. The earlier guesses `/services/ees/Pages/EESreports.aspx` and `/Agency/Pages/Reports.aspx` are 404.
- Not panel sources, but on the same page:
  - "PAR SFY<YYYY>" (Public Assistance Report), e.g. https://www.dcf.ks.gov/services/ees/Documents/Reports/PAR_SFY2026.pdf. It is statewide only: in SFY2023, SFY2025 and SFY2026, no line contains "county" or "region". Page 8, "SNAP Food Assistance Caseload and Expenditures", gives monthly Cases, Adults, Children, Persons and Expenditures. Page 9 gives a monthly "SNAP FOOD ASSISTANCE ABAWD COUNT".
  - "Annual County Packet Reports" → https://www.dcf.ks.gov/Agency/Pages/County-Packets.aspx. The page says the packets "show expenditure and persons-served data for a full state fiscal year". The sample https://www.dcf.ks.gov/Agency/Documents/ProgramStatistics-PDF/2025/Kiowa2025.pdf gives "Food Assistance(SNAP) Avg. monthly persons 119 112 86" for FY 2023–2025. That makes it `annual_only`.

## 2. Format

PDF only. The text layer is real; pdfplumber extracts one line per county.

- Layout from SFY2024 onward:
  - page 1: cover;
  - page 2: cover plus three region charts ("Monthly TANF / SNAP (Food Assistance) / ChildCare Assistance Households in SFY<YYYY> by Management Region") with their data tables;
  - page 3: a chart;
  - pages 4–5: "Monthly Averages <Month YYYY> - <Month YYYY>";
  - then two pages per month: the county table, then the region table on the second page.
- Page counts (2026-12-04):

  | file | pages | producer |
  |---|---|---|
  | SFY2020 | 29 | Word |
  | SFY2021 | 23 | Excel |
  | SFY2022 | 35 | Word |
  | SFY2023 | 74 | Word |
  | SFY2024 | 19 | PDFMaker for Excel |
  | SFY2025 | 29 | PDFMaker for Excel |
  | SFY2026 | 29 | PDFMaker for Excel |
  | SFY2027 | 15 | PDFMaker for Excel |

- SFY2020 (Word) and SFY2021 (Excel) print a title line ("SFY2020 Caseload Detail Report for
  Selected Assistance Programs", "SFY 2021 CASELOAD DETAIL REPORT FOR SELECTED ASSISTANCE
  PROGRAMS") and the month alone ("October 2019", "MAY 2020", "JULY 2020") above each county
  table, whose program line has no month and whose header splits "DCF Mgmt" onto a line of its
  own. SFY2020's region charts are images (pages 26 and 27, page 27 with no text); its Monthly
  Averages table is last.
- SFY2022 is built like SFY2023 (below): a title line, the month line, and the month again on
  the program line, with charts and a running Monthly Averages table between months.

- SFY2023 has a different build: 74 pages, six per month. Each month has a title page ("SFY2023 Caseload Detail Report for Selected Assistance Programs / <Month YYYY>"), its county table, charts, and a running "Monthly Averages July 2022 - June 2023" table.
- No xlsx or csv is linked. The Wayback CDX shows that DCF once posted `SFY2010_CntyCaseload_Final.xlsx.pdf`, so the PDFs are printed from Excel.

## 3. Geography

- 105 rows per month, "County of Residence". All 105 Kansas counties appear, Allen … Wyandotte, title case; McPherson is written "Mcpherson".
- Each row also carries a "DCF Mgmt Region": KANSAS CITY, EAST, WEST or WICHITA. The region is an attribute of the county; the region totals sit in a separate table.
- Counties map one to one onto Census counties. No row spans counties, and there are no sub-county offices.
- Each month ends with a "State Totals" row. In every month checked on 2026-10-15 (2023-01 to 2023-06, 2023-07 to 2024-01, 2024-07 to 2026-09; every month read since, *In brief*), the 105 county rows sum exactly to State Totals for SNAP households, adults, children and persons. Example, July 2025: 90,218 households and 180,687 persons. The "Monthly Averages" pages do not sum exactly (SFY2026: county sum 176,726 persons against a total of 176,723), presumably because of rounding.

## 4. Measures

- Header, verbatim (SFY2026, July 2025 page):
  - "July 2025 Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care Assistance (CC)"
  - "County of Residence DCF Mgmt Region Households Adults Children Total Persons Households Adults Children Total Persons Households Children"
- The ten numbers per row are:
  - TANF: households, adults, children, total persons;
  - SNAP: households, adults, children, total persons;
  - Child care: households, children.
- SNAP households = households. SNAP "Total Persons" = persons, and equals adults + children (Allen, July 2025: 681 + 450 = 1131).
- No benefit dollars by county. Statewide dollars are only in the PAR ("Expenditures", e.g. July 2025 "$ 3 6,267,440").

## 5. Months

- Linked from the page: SFY2012 to SFY2027. SFY2012 to SFY2019 have not been opened.
- 2026-12-04: SFY2020 to SFY2027 opened and parsed. SFY2020 holds July 2019 to June 2020; SFY2021 holds
  July 2020 to **March 2021** only (23 pages, `Last-Modified` 2021-04-21; see *In brief*);
  SFY2022 holds July 2021 to June 2022; SFY2027 holds July to November 2026 (15 pages,
  `Last-Modified` 2026-12-01, ETag version 5; November 2026: 64,665 households, 128,123
  persons). From October 2019, 78 months are printed and 8 are not.
- **Gap: February–June 2024.** The live SFY2024 file (19 pages, `Last-Modified: Thu, 22 Feb 2024`) stops at January 2024. The Wayback CDX holds six captures of that URL (20250208085840 … 20260106000725), all with digest `X4RAWQCCV7UVIXXKUHEUZE63ZC5IIQST`. That is the same SHA-1 as the live file, so no fuller version was ever captured. No 2024 capture exists. The statewide PAR SFY2024 (https://www.dcf.ks.gov/services/ees/Documents/Reports/PAR_SFY2024.pdf, downloaded, 671,739 bytes) is the only public source for those five months, and it has no counties.
- In the window, October 2019 to November 2026 (86 months): 78 months printed, each with all 105 counties; April to June 2021 and February to June 2024 not printed.
- July 2025: present (SFY2026 pages 6–7). State Totals SNAP: 90,218 households, 99,025 adults, 81,662 children, 180,687 persons.
- 2026: January through November present (2026-12-04). June 2026: 82,406 households and 163,381 persons. July 2026 ("Jul-26"): 77,934 and 154,492. September 2026: 69,724 and 138,742.

## 6. Hazards

- Fetching:
  - No blocking: every request returned 200 with the project user agent, so a browser user agent was not needed.
  - No Cloudflare.
- Updates:
  - One file per fiscal year, **overwritten in place** as months are added. Last-Modified on 2026-10-15: SFY2027 2026-10-08, SFY2026 2026-07-17, SFY2025 2025-07-14.
  - Last-Modified on 2026-12-04: SFY2027 2026-12-01, SFY2026 2026-07-17, SFY2025 2025-07-14,
    SFY2024 2024-02-22, SFY2023 2023-07-10, SFY2022 2022-07-13, SFY2021 2021-04-21, SFY2020
    2020-07-17.
  - Updates are irregular. Wayback captures of SFY2026 on 20251123064422 and 20260418171546 share one digest. That capture holds only July–October 2025 (13 pages), so nothing was added between November 2025 and April 2026, and those months were filled in later in a batch.
  - DCF may stop updating a file, as it did with SFY2024 (see the gap in §5).
  - Archive by content hash and re-fetch the current and previous SFY files.
- Revisions: none seen. These matched exactly:
  - July and December 2024 between the 2025-02-08 Wayback capture of SFY2025 and the live file;
  - July–October 2025 between the 2025-11-23 capture of SFY2026 and the live file.
- Titles are unreliable:
  - The 2025-11-23 capture of SFY2026 titles its months "August 2024", "September 2024", "October 2024", although the numbers are the 2025 figures (live file: August 2025, 94,530 households).
  - SFY2023 titles August 2022 "August 2021" on page 8.
  - SFY2027 writes July as "Jul-26".
  - Live SFY2026 page 1 says "SFY2025"; page 2 says "SFY2026".
  - Take the year from the SFY in the link text plus the month's position (July = first), and check it against the month name.
- Text layer:
  - SFY2023 April and May State Totals glue two numbers ("93,762105,166", "94,189105,720"), and so do SFY2022 July 2021, April 2022 and May 2022 ("97,661111,997"). They are two cells 2.9 points apart; pdfplumber's default spacing tolerance (3) runs them together and a tolerance of 1.5 reads them apart.
  - In SFY2023, the State Totals row in the county table for March 2023 has only the child-care cells ("State Totals 7,280 12,342"); the region table's "STATE TOTALS" row is complete. SFY2022's March 2022 is the same ("State Totals 7,054 11,992").
  - SFY2023 December 2022, January 2023 and March 2023 have "Column1 … Column8" header lines and a blank-text page (pp. 33, 41). SFY2022 has them in December 2021, January 2022 and March 2022.
  - SFY2022 and SFY2023 name a chart "Households in SFY2020 by Management Region (July/2021 – May/2022)", the year wrong; the parser checks the year against the chart titles that begin "Monthly".
  - Numbers appear with and without thousands commas, even within one file ("1131" vs "1,401").
- Suppression: none. Zeros are printed (Cheyenne, July 2025: TANF "0 0 0 0").
- Definitional difference from the PAR:
  - The county report's July 2025 statewide SNAP is 90,218 households and 180,687 persons. PAR SFY2026 has 93,753 cases and 188,016 persons for July (about 3.8% higher).
  - The region chart labels each month "7/1/2025", "8/1/2025", … which may mean a point-in-time count against the PAR's whole-month count. Unconfirmed.

## 7. Download check

- Files downloaded with curl and the project user agent on 2026-10-15 (the copy of SFY2027
  archived on 2026-12-04 is a later edition, 694,005 bytes and 15 pages, through November
  2026):

  | file | bytes | pages |
  |---|---|---|
  | `SFY2026_Cnty_Caseload_Rpt.pdf` | 1,206,768 | 29 |
  | `SFY2027 Cnty Caseload Rpt.pdf` | 553,049 | 11 |
  | `SFY2025_Cnty_Caseload_Rpt.pdf` | 936,771 | |
  | `SFY2024_CntyCaseload_Rpt.pdf` | 652,455 | |
  | `SFY2023_CntyCaseload_Rpt.pdf` | 2,472,473 | |

- SFY2026, page 2 begins "Kansas Department for Children and Families", "Family Services Division", "Economic and Employment Services", "Caseload Detail for Selected Assistance Programs", "SFY2026". Its SNAP chart table reads "KANSAS CITY 19,937 20,786 20,570 …" under "7/1/2025 8/1/2025 9/1/2025 …".
- SFY2026, page 6:
  - header lines as quoted in §4;
  - first data line "Allen EAST 13 7 19 26 607 681 450 1131 53 94";
  - "Johnson KANSAS CITY 162 111 277 388 6283 6709 5400 12109 977 1550".
- SFY2026, page 7:
  - "Sedgwick WICHITA 821 589 1400 1989 23169 25345 22635 47980 2671 4836";
  - "Wyandotte KANSAS CITY 248 202 431 633 8531 8844 9260 18104 515 860";
  - "State Totals 2,616 1,824 4,369 6,193 90,218 99,025 81,662 180,687 8,758 15,128";
  - then the region table ending "STATE TOTALS 2,616 1,824 4,369 6,193 90,218 99,025 81,662 180,687 8,758 15,128".
- SFY2027 as downloaded on 2026-10-15, page 10: "September 2026 Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care Assistance (CC)", "Allen EAST 14 11 22 33 543 625 470 1095 57 96". Page 11 ends with "State Totals 2,093 1,380 3,492 4,872 69,724 74,940 63,802 138,742 8,603 14,822".

## Parser brief

Written 2026-10-15, before the parser; `parse/ks.py` follows it with these changes
(2026-12-04): the files from SFY2020 on are read (the window starts in October 2019); the
SFY2020 and SFY2021 layout carries the month on a line of its own and not on the program line
(§2); glued numbers are read apart by a tighter character spacing, not split by comma
grouping; each region's counties are checked against the region row; April to June 2021 are
not published as well as February to June 2024; and the TANF and child care columns are not
parsed.

1. Scrape EESpolicies.aspx for links with text "Caseload Detail Report SFY<YYYY>". Fetch SFY2023 to the current SFY; SFY2023 covers July 2022 to June 2023, so drop July–December 2022.
2. Find the month pages: a line matching `^(<MonthName> \d{4}|[A-Z][a-z]{2}-\d{2})( Column1)? Temporary Assistance` followed by the "County of Residence DCF Mgmt Region …" header. Skip "Monthly Averages" pages; in SFY2023 they repeat after every month.
3. Derive the benefit month from the SFY and the month name: July–December belong to SFY−1, January–June to SFY. Do not trust the printed year (see §6). Refuse duplicate or missing months within a file.
4. Row regex: `^([A-Z][a-z]+(?: [A-Z][a-z]+)?) (EAST|WEST|WICHITA|KANSAS CITY) ((?:[\d,]+ ){9}[\d,]+)$`; strip commas. Take SNAP columns 5–8 as `households`, `persons_adults`, `persons_children` and `persons`; optionally keep TANF and child care. Map "Mcpherson" to McPherson.
5. Assert 105 unique counties and adults + children == persons. Assert the county sum equals the region-table "STATE TOTALS" row, which is the reliable one. Split glued numbers like "93,762105,166" by comma grouping, or recompute from the counties.
6. Flag February–June 2024 as not published (statewide PAR only). No benefit dollars at county level.
