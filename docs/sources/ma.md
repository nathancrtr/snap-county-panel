# Massachusetts (ma) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US).

## 1. Index and file discovery

- Landing page: https://www.mass.gov/lists/department-of-transitional-assistance-caseload-by-zip-code-reports ("Department of Transitional Assistance caseload by zip code reports", Department of Transitional Assistance, DTA). It has year sections "2026 caseload reports" down to "2017 caseload reports", plus "2020 caseload reports - special release". The page text says: "Below are monthly reports that provide caseload numbers sorted by zip code." and "May 2021 Update: DTA Zipcode Report now includes household and client count broken down by County." The DTA org page (https://www.mass.gov/orgs/department-of-transitional-assistance) does not link to the list; it was found by web search.
- Links follow the pattern `https://www.mass.gov/doc/caseload-by-zip-code-report-<month>-<yyyy>/download`, with the full lower-case month name, e.g. https://www.mass.gov/doc/caseload-by-zip-code-report-july-2025/download and https://www.mass.gov/doc/caseload-by-zip-code-report-august-2026/download. Each year also has `https://www.mass.gov/doc/dta-annual-caseload-summary-zip-code-report-<yyyy>/download` (2017 to 2025).
- The link text is "Caseload by zip code report - <Month> <YYYY>" from 2022-11 on, and "Caseload by zip code report-<Month> <YYYY>" (no spaces) earlier. November 2021 has two entries, one "with the current month data".
- The `/download` URL returns the file directly (200, no redirect). The server's file name comes in `content-disposition`, e.g. `DTA_ZIPCODE_Report_JUL_2025.xlsx`, `DTA_ZIPCODE_Report_JAN_2023.v2.xlsx`, `DTA_ZIPCODE_Report_SEPT_2023.v1.xlsx`, `"DTA_ZIPCODE_Report_MAY_2023.v1 1.xlsx"`. These names are irregular. Take the month from the index link text (or from `CYCLE_MONTH` in the file), not from the file name.
- Discovery: scrape the list page for `/doc/caseload-by-zip-code-report-` links. The slug pattern held for all 44 months from 2023-01 to 2026-08. `caseload-by-zip-code-report-september-2026/download` returned 404 on 2026-10-15.

## 2. Format

- XLSX only. The list shows "(English, XLSX 936.42 KB)" for August 2026; every month from 2017 is XLSX, listed at 374.72 KB to 1.06 MB. There is no PDF or CSV.
- Each workbook is an Excel report built on pivot tables, with slicers, charts and text boxes. openpyxl reads it, with the warning "Slicer List extension is not supported and will be removed".
- Two layouts are used within the window:
  - **Layout A, 2023-01 to 2023-07.** Sheets `Report Cover`, `Instructions`, `Table of Contents`, `Dashboard`, `County Caseload Summary`, `Cases & Clients by ZIP Code`, `Cases & Clients by City-Town`, `Program-Breakdown`, `Reported Month Caseload Data ` (trailing space), `Cases by Member Statuses`, `Metadata`. July 2023 also has a `Sheet1`.
  - **Layout B, 2023-08 to 2026-08.** Sheets `Report Cover`, `Instructions`, `Table of Contents`, `Report Dashboard`, `City-Town Summary`, `Postal ZIP Codes Summary`, `County Summary`, `DTA Local Offices Summary`, `Reported Month Caseload Data ` (trailing space), `Metadata`, plus a hidden `Sheet6`.
- In both layouts the sheet `Reported Month Caseload Data ` is a flat table, one row per program × city × member status × ZIP. It is about 2,700 to 2,800 rows: 2,777 rows in July 2025, with columns `CYCLE_MONTH, AU_PGM_CD, CITY, MEMB_STAT_CD, ZIP_CODE, COUNTY, CASES, CLIENTS` and, in layout B, `LOCAL_OFFICE`. The summary sheets are pivot tables over this table.
- Text boxes (in `xl/drawings/drawing*.xml`, not in cells) hold the cover text, the instructions and a "Special Information" box with statewide suppressed counts (§6).

## 3. Geography

- 14 counties in every month checked (all 44 files): BARNSTABLE, BERKSHIRE, BRISTOL, DUKES, ESSEX, FRANKLIN, HAMPDEN, HAMPSHIRE, MIDDLESEX, NANTUCKET, NORFOLK, PLYMOUTH, SUFFOLK, WORCESTER. The `COUNTY` column holds no other value: no unknown, out-of-state or blank county.
- These names match one to one the 14 Massachusetts counties in the Census 2020 file (https://www2.census.gov/geo/docs/reference/codes2020/national_county2020.txt, as archived in the repo, `MA|25|001|…|Barnstable County` … `MA|25|027|…|Worcester County`). No unit spans counties. County is the client's county of residence (Metadata: "Massachusetts County of residence").
- Finer units are in the same file: ZIP code (615 SNAP ZIPs in 2026-08, 626 in 2023-01), city/town, and from layout B the DTA local office (e.g. "Springfield/Center TAO - DTA", "EOHHS - Chelsea Center").

## 4. Measures

- `County Summary` header (layout B), verbatim: title "Aggregated Total Counts of Cases and Clients by DTA's Programs differentiated by County Catchments for the Month of July 2025". Columns: `COUNTY`, ` CASES`, `% of CASES`, ` CLIENTS`, `% of CLIENTS` (the two count headers have a leading space). The last row is `Grand Total`.
- Layout A `County Caseload Summary`: title "Aggregated Cases and Clients Counts by County Statewide for the Month of January 2023". Columns: `County`, ` CASES`, ` CLIENTS`.
- Definitions from the `Metadata` sheet (July 2025), verbatim:
  - `CASES`: "Case refers to the number of Massachusetts Head of Households that received benefits. A case can interchangeably be referred to as an Assistance Unit (AU)." These are households.
  - `CLIENTS`: "A Client refers to a Massachusetts resident who received benefits." These are persons.
  - `TOTAL CASES`: "Aggregated total counts of cases that were active at any point for the reported month."
- `AU_PGM_CD` takes the values `SNAP`, `TAFDC` and `EAEDC`. `MEMB_STAT_CD` takes `ACTIVE` and `CLOSED`.
- SNAP counts per county = sum of CASES and CLIENTS over rows with `AU_PGM_CD == 'SNAP'`, both statuses. Where the `County Summary` is SNAP-filtered (e.g. July 2025), its figures equal this sum exactly, county by county. In July 2025 the 14 county sums are 658,265 cases and 1,072,984 clients (`Grand Total`). Of these, ACTIVE is 639,083 cases and 1,040,563 clients; CLOSED is 19,182 cases and 32,421 clients.
- No benefit dollars. There is no ABAWD measure.

## 5. Months

- Online: November 2017 to August 2026. The 2018 section has no July 2018 link. The panel window 2023-01 to 2026-08 is complete: all 44 monthly files were downloaded (200) and each holds a single `CYCLE_MONTH` equal to its label.
- July 2025: present (`DTA_ZIPCODE_Report_JUL_2025.xlsx`; SNAP 658,265 cases, 1,072,984 clients).
- 2026: January to August are present. The latest is August 2026 (`DTA_ZIPCODE_Report_AUG_2026.xlsx`, last-modified 2026-09-22; SNAP 553,029 cases, 877,329 clients). September 2026 is not yet posted.
- The lag is about 3 to 8 weeks. Files are sometimes posted two months at a time: June and July 2025 both have last-modified 2025-08-12, August and September 2025 both 2025-10-28, January and February 2026 both 2026-04-03, and May and June 2026 both 2026-08-04.
- The Wayback Machine was not needed: the live site covers the whole window.

## 6. Hazards

- **The summary sheets are pivots saved with whatever slicer was last applied.** Their program filter changes from month to month:
  - 2023-01 to 2024-04: `County (Caseload) Summary` totals all three programs. For example, January 2023 `Grand Total` 710,798 cases = SNAP 646,656 + TAFDC 37,962 + EAEDC 26,180, per `Cases by Member Statuses`.
  - 2024-07: it shows EAEDC only (`Grand Total` 29,827 cases, 29,989 clients = EAEDC ACTIVE + CLOSED).
  - 2025-05: it shows TAFDC only (40,064 cases, 104,484 clients = TAFDC ACTIVE + CLOSED).
  - It equals SNAP in 2024-05, 2024-06, 2024-08 to 2025-04 and 2025-06 to 2026-08.
  - The title says "by DTA's Programs" in all cases. **Never read the summary sheet.** Aggregate `Reported Month Caseload Data ` filtered to `SNAP`.
- **"Active at any point" in the month, including cases that closed.** Each month counts ACTIVE plus CLOSED. FNA counts participation differently. Against FNA (`fns_state_monthly`, https://www.fna.usda.gov/sites/default/files/resource-files/snap-zip-fy69tocurrent-9.zip as logged in `data/raw/fetch_log.jsonl`, archived 2026-10-02), the DTA SNAP sums over 2023-01 to 2026-06 run 0.9846 to 1.0104 of FNA households and 0.9874 to 1.0139 of FNA persons. July 2025: 658,265 / 662,282 = 0.9939 households; 1,072,984 / 1,077,698 = 0.9956 persons. December 2025 is the high month (1.0104 / 1.0139). Exception: May 2025 households are 0.9662, because the FNA figure (684,574) is out of line with its neighbours (665,980 in April, 663,156 in June) while persons are 0.9978. This looks like an FNA anomaly; unconfirmed.
- **Small-cell suppression at the ZIP row.** Cover text, verbatim: "Please note that total aggregated cases and clients counts fewer than 11 appear as "Blank" to protect privacy. ZIP Code having no counts do not appear."
  - Blank `CASES`/`CLIENTS` cells are `None`. July 2025 has 323 blank SNAP rows (89 ACTIVE, 234 CLOSED); Dukes has 4 and Nantucket 3.
  - The statewide suppressed totals appear only in a text box, e.g. July 2025: "Suppressed Counts SNAP Cases: 1,406 SNAP Clients: 1,105 TAFDC Cases: 1,513 …". They are not broken down by county, so county sums are understated by an unknown share of that.
  - The `County Summary` excludes the suppressed counts: it equals the sum of the non-blank cells.
- **Files are replaced in place.** The January and February 2023 server file names carry `.v2`, the later 2023 to 2025-01 names `.v1`, and from 2025-02 there is no version tag. So DTA has re-uploaded corrected files under the same `/doc/` slug at least once. No change log was found. Archive by content hash.
- Fetching was fine: 200 for the list page and all 44 files with the project agent. No browser agent was needed and no challenge appeared. A missing doc slug returns a 404 HTML page (87,420 bytes), so check the content type before parsing.
- Layout change at 2023-08 (§2). The raw table's columns are the same apart from the added `LOCAL_OFFICE`.

## 7. Download check

`DTA_ZIPCODE_Report_JUL_2025.xlsx` (July 2025, 962,017 bytes), downloaded with curl and the project agent from https://www.mass.gov/doc/caseload-by-zip-code-report-july-2025/download. Headers: content-type `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`, last-modified `Tue, 12 Aug 2025 14:19:20 GMT`. Read with openpyxl (`read_only`, `data_only`).

- Cover text box: "DTA Monthly Caseload ZIP Code Report Date: August 7, 2025 Data in this report represents caseload and clients during month of: July 2025 … aggregated total case and client counts that were active at any point for the reported month of July 2025."
- `County Summary` rows:
  - `["Aggregated Total Counts of Cases and Clients by DTA's Programs differentiated by County Catchments for the Month of July 2025"]`
  - `['COUNTY', ' CASES', '% of CASES', ' CLIENTS', '% of CLIENTS']`
  - `['SUFFOLK', 105585, 0.1604…, 166168, 0.1549…]` … `['NANTUCKET', 273, …, 510, …]`, `['Grand Total', 658265, 1, 1072984, 1]`.
- `Reported Month Caseload Data ` header: `['CYCLE_MONTH', 'AU_PGM_CD', 'CITY', 'MEMB_STAT_CD', 'ZIP_CODE', 'COUNTY', 'CASES', 'CLIENTS', 'LOCAL_OFFICE']`. First rows:
  - `[datetime(2025, 7, 1), 'EAEDC', 'ABINGTON', 'ACTIVE', '02351', 'PLYMOUTH', 46, 46, 'Brockton TAO - DTA']`
  - `[datetime(2025, 7, 1), 'EAEDC', 'ACTON', 'ACTIVE', '01718', 'MIDDLESEX', None, None, 'Lowell TAO - DTA']` (a suppressed cell)

Also opened:
- `DTA_ZIPCODE_Report_AUG_2026.xlsx` (958,897 bytes): same layout; `County Summary` first row `['SUFFOLK', 88126, …, 136977, …]`.
- `DTA_ZIPCODE_Report_JAN_2023.v2.xlsx` (892,519 bytes): layout A; raw header `['CYCLE_MONTH', 'AU_PGM_CD', 'CITY', 'MEMB_STAT_CD', 'ZIP_CODE', 'COUNTY', 'CASES', 'CLIENTS']`.

All 44 files 2023-01 to 2026-08 were downloaded to `/tmp` (829,753 to 963,873 bytes each) and parsed as described above. None were archived.

## Parser brief

1. Scrape the list page for `/doc/caseload-by-zip-code-report-<month>-<yyyy>/download` links. Take the month from the link text. Refuse a response that is not an XLSX.
2. Open the sheet whose name starts with `Reported Month Caseload Data` (it has a trailing space). Find the columns by header name (8 in layout A, 9 in layout B). Assert that every `CYCLE_MONTH` is the first day of the labeled month.
3. Keep rows with `AU_PGM_CD == 'SNAP'`, both `ACTIVE` and `CLOSED`. Sum `CASES` → `households` and `CLIENTS` → `persons` by `COUNTY`, treating `None` as 0, but count the blanks per county and flag the county `suppressed` when any are present. Optionally also emit the ACTIVE / CLOSED split.
4. Do **not** read `County Summary` / `County Caseload Summary`: its program filter changes from month to month (§6). As a check, compare against it only when its `Grand Total` equals the SNAP sum.
5. Expect exactly the 14 county names. Map them to FIPS 25001 … 25027 by name. Raise on any other value or a missing county.
6. Optionally parse the statewide "SNAP Cases: n SNAP Clients: n" suppressed counts from `xl/drawings/drawing*.xml` and keep them as a state-level note. They are not by county.
7. No state-total row in the raw table. The statewide figure is the sum of the 14 counties; reconcile it to FNA with about a 2% tolerance (§6).
