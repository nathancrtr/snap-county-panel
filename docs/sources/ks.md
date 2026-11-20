# Kansas (ks) — source verification

Checked 2026-10-15 UTC (SharePoint `serverTime` 2026-10-15T05:59Z on the County Packets page).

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
- Page counts:

  | file | pages |
  |---|---|
  | SFY2026 | 29 |
  | SFY2025 | 29 |
  | SFY2024 | 19 |
  | SFY2027 | 11 |

- SFY2023 has a different build: 74 pages, six per month. Each month has a title page ("SFY2023 Caseload Detail Report for Selected Assistance Programs / <Month YYYY>"), its county table, charts, and a running "Monthly Averages July 2022 - June 2023" table.
- No xlsx or csv is linked. The Wayback CDX shows that DCF once posted `SFY2010_CntyCaseload_Final.xlsx.pdf`, so the PDFs are printed from Excel.

## 3. Geography

- 105 rows per month, "County of Residence". All 105 Kansas counties appear, Allen … Wyandotte, title case; McPherson is written "Mcpherson".
- Each row also carries a "DCF Mgmt Region": KANSAS CITY, EAST, WEST or WICHITA. The region is an attribute of the county; the region totals sit in a separate table.
- Counties map one to one onto Census counties. No row spans counties, and there are no sub-county offices.
- Each month ends with a "State Totals" row. In every month checked (2023-01 to 2023-06, 2023-07 to 2024-01, 2024-07 to 2026-09), the 105 county rows sum exactly to State Totals for SNAP households, adults, children and persons. Example, July 2025: 90,218 households and 180,687 persons. The "Monthly Averages" pages do not sum exactly (SFY2026: county sum 176,726 persons against a total of 176,723), presumably because of rounding.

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

- Live coverage: July 2022 (SFY2023) to September 2026 (SFY2027). The SFY2012–SFY2022 files are linked but were not opened.
- **Gap: February–June 2024.** The live SFY2024 file (19 pages, `Last-Modified: Thu, 22 Feb 2024`) stops at January 2024. The Wayback CDX holds six captures of that URL (20250208085840 … 20260106000725), all with digest `X4RAWQCCV7UVIXXKUHEUZE63ZC5IIQST`. That is the same SHA-1 as the live file, so no fuller version was ever captured. No 2024 capture exists. The statewide PAR SFY2024 (https://www.dcf.ks.gov/services/ees/Documents/Reports/PAR_SFY2024.pdf, downloaded, 671,739 bytes) is the only public source for those five months, and it has no counties.
- In the window: January 2023 to January 2024, then July 2024 to September 2026. 13 + 27 = 40 months, all with 105 counties.
- July 2025: present (SFY2026 pages 6–7). State Totals SNAP: 90,218 households, 99,025 adults, 81,662 children, 180,687 persons.
- 2026: January through September present. June 2026: 82,406 households and 163,381 persons. July 2026 ("Jul-26"): 77,934 and 154,492. September 2026: 69,724 and 138,742.

## 6. Hazards

- Fetching:
  - No blocking: every request returned 200 with the project user agent, so a browser user agent was not needed.
  - No Cloudflare.
- Updates:
  - One file per fiscal year, **overwritten in place** as months are added. Last-Modified dates: SFY2027 2026-10-08, SFY2026 2026-07-17, SFY2025 2025-07-14.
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
  - SFY2023 April and May State Totals glue two numbers ("93,762105,166", "94,189105,720").
  - In SFY2023, the State Totals row in the county table for March 2023 has only the child-care cells ("State Totals 7,280 12,342"); the region table's "STATE TOTALS" row is complete.
  - SFY2023 December 2022, January 2023 and March 2023 have "Column1 … Column8" header lines and a blank-text page (pp. 33, 41).
  - Numbers appear with and without thousands commas, even within one file ("1131" vs "1,401").
- Suppression: none. Zeros are printed (Cheyenne, July 2025: TANF "0 0 0 0").
- Definitional difference from the PAR:
  - The county report's July 2025 statewide SNAP is 90,218 households and 180,687 persons. PAR SFY2026 has 93,753 cases and 188,016 persons for July (about 3.8% higher).
  - The region chart labels each month "7/1/2025", "8/1/2025", … which may mean a point-in-time count against the PAR's whole-month count. Unconfirmed.
  - Expect the county series to run a few percent below FNA persons. FNA figures were not fetched for this note.

## 7. Download check

- Files downloaded with curl and the project user agent:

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
- SFY2027, page 10: "September 2026 Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care Assistance (CC)", "Allen EAST 14 11 22 33 543 625 470 1095 57 96". Page 11 ends with "State Totals 2,093 1,380 3,492 4,872 69,724 74,940 63,802 138,742 8,603 14,822".

## Parser brief

1. Scrape EESpolicies.aspx for links with text "Caseload Detail Report SFY<YYYY>". Fetch SFY2023 to the current SFY; SFY2023 covers July 2022 to June 2023, so drop July–December 2022.
2. Find the month pages: a line matching `^(<MonthName> \d{4}|[A-Z][a-z]{2}-\d{2})( Column1)? Temporary Assistance` followed by the "County of Residence DCF Mgmt Region …" header. Skip "Monthly Averages" pages; in SFY2023 they repeat after every month.
3. Derive the benefit month from the SFY and the month name: July–December belong to SFY−1, January–June to SFY. Do not trust the printed year (see §6). Refuse duplicate or missing months within a file.
4. Row regex: `^([A-Z][a-z]+(?: [A-Z][a-z]+)?) (EAST|WEST|WICHITA|KANSAS CITY) ((?:[\d,]+ ){9}[\d,]+)$`; strip commas. Take SNAP columns 5–8 as `households`, `persons_adults`, `persons_children` and `persons`; optionally keep TANF and child care. Map "Mcpherson" to McPherson.
5. Assert 105 unique counties and adults + children == persons. Assert the county sum equals the region-table "STATE TOTALS" row, which is the reliable one. Split glued numbers like "93,762105,166" by comma grouping, or recompute from the counties.
6. Flag February–June 2024 as not published (statewide PAR only). No benefit dollars at county level.
