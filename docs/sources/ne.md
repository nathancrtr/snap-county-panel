# Nebraska (ne) — source verification

Checked 2026-10-15 UTC.

The Nebraska Department of Health and Human Services (DHHS) publishes **no
SNAP count by county or by any other sub-state unit, monthly or annual**, in
any place found: not the SNAP pages, not the agency's 917-document Reports
library, not its public dashboards, not its reports to the Legislature, and
not the state open-data hub. The Annie E. Casey KIDS COUNT Data Center says
DHHS stopped releasing county SNAP figures in 2019 for privacy reasons. FNA's
county file shows Nebraska as one statewide project area, so there is no
federal county fallback either. Status: `unverified` (nothing found).

## 1. Index and file discovery

- SNAP program page: https://dhhs.ne.gov/Pages/SNAP.aspx (200, project agent, 223,559 bytes). Its main-content links are flyers, FAQs, the Healthy Choices waiver page, the OBBBA public-information page (https://dhhs.ne.gov/Pages/SNAP-One-Big-Beautiful-Bill-Act-Public-Information.aspx, 200, policy text only) and a 10/17/25 news release. No data, statistics or report link.
- Economic assistance page: https://dhhs.ne.gov/Pages/economic-assistance.aspx (200). Its only main-content link is the Healthy Choices waiver page. The site's report menu (same on every page) lists Behavioral Health, Children and Family Services, DDA, Medicaid and Long-Term Care, Public Health and vital records report pages. It has **no economic assistance or SNAP report page**.
- **Reports library**: https://dhhs.ne.gov/Pages/Reports-and-Statistics.aspx (200, 251,821 bytes) is a SharePoint grouped list view of the document library `/Reports` (list `{B88FA8DD-BC58-459F-B4BD-42147A0A0A03}`, view `{63C13244-C036-446C-9FDE-158EB24BA85C}`). The rows are not in the static HTML; groups (Year Published › Report Category) load on expand. Anonymous REST (`/_api/web/lists(guid'…')`, `RenderListDataAsStream`) and `owssvr.dll` both return **401**, but the group-expand endpoint works with the project agent:
  `POST https://dhhs.ne.gov/_layouts/15/inplview.aspx?List=%7BB88FA8DD-BC58-459F-B4BD-42147A0A0A03%7D&View=%7B63C13244-C036-446C-9FDE-158EB24BA85C%7D&ViewCount=1&IsXslView=TRUE&IsCSR=TRUE&IsGroupRender=TRUE&GroupString=%3B%232025%3B%23Reports%3B%23&ListViewPageUrl=…` with an `X-RequestDigest` from `POST /_api/contextinfo`. It returns JSON `{"Row": [...]}`, 30 rows a page, with `NextHref` for paging.
  Expanding all 51 year/category groups from 2007 to 2026 and following the paging gives **917 documents**, by `DHHSInternetDivision`: Public Health 585, Behavioral Health 64, Children and Family Services 63, Developmental Disabilities 31, Agency-Wide 27, Medicaid & Long-Term Care 26, Operational 5. **No file name contains SNAP, food stamp, nutrition, economic assistance or public assistance.** The Children and Family Services items are child welfare, child abuse, juvenile facilities and child care reports. The newest welfare-program document is `/Reports/TANF Summary Report - 2010.pdf` (2011 group; not opened).
- Public dashboards: https://dhhs.ne.gov/Pages/Public-Data-Dashboards.aspx (200). It lists 29 Power BI and ArcGIS dashboards (988 activity, regional centers, aged and disabled, BRFSS, cancer, vital statistics, etc.). **None covers SNAP or economic assistance.**
- `https://dhhs.ne.gov/Pages/Public-Data.aspx` (200) has no main-content data links.
- Nebraska GIS/open data hub search API `https://www.nebraskamap.gov/api/search/v1/collections/all/items?q=…`: "SNAP" 0 results, "food assistance" 0, "economic assistance" 2 (both "Good Life Districts").
- **Reports to the Legislature.** The Legislature's filed-report index, queried through `POST https://nebraskalegislature.gov/agencies/list_agency_reports.php` (`AgencyID=56`, DHHS), lists 103 DHHS PDFs for 2023, 117 for 2024, 63 for 2025 and 15 for 2026. The SNAP-related ones are the annual "SNAP Options Report" (Neb. Rev. Stat. § 68-1017.02; filings dated 2024-01-08, 2024-11-25, 2024-12-23, 2025-12-01) and the "TANF-Funded SNAP Policy Report" (2023-01-27, 2024-01-22). The latest Options Report was opened: https://www.nebraskalegislature.gov/FloorDocs/109/PDF/Agencies/Health_and_Human_Services__Department_of/111_20251201-094031.pdf. It is statewide policy text with point-in-time statewide counts and no county table (see §4 and §7).
  - Rechecked 2026-12-04: 24 DHHS PDFs are filed for 2026, and a newer Options Report was filed 2026-11-30, https://www.nebraskalegislature.gov/FloorDocs/109/PDF/Agencies/Health_and_Human_Services__Department_of/111_20261130-095634.pdf (460,797 bytes, 13 pages, dated December 1, 2026). It is again statewide policy text with no county table. Page 8: "As of September 30, 2026, 52,157 SNAP households or 102,530 individuals were receiving SNAP in Nebraska." It still says Nebraska does not use the ABAWD time-limit waiver (pages 4 and 11) and repeats the Thurston County sentence (page 5).

## 2. Format

There is no sub-state SNAP publication, so no format to describe. The only DHHS SNAP figures found are inline numbers in the annual Options Report PDF (11 pages, clean pdfplumber text layer).

## 3. Geography

None. No county, service area or office breakdown was found in any DHHS publication. KIDS COUNT (https://datacenter.aecf.org/data/tables/2050-snap-participation-children-ages-18-and-under, 200), indicator "SNAP participation: children ages 18 and under", sourced from DHHS, says verbatim: "As of 2019 this data is no longer available at the county-level due to privacy concerns expressed by the Nebraska Department of Health and Human Services. See the SNAP benefits indicator for an estimate from the American Community Survey."

FNA's twice-yearly county file confirms Nebraska has no sub-state reporting. In https://www.fns.usda.gov/pd/supplemental-nutrition-assistance-program-snap (which redirects to `www.fna.usda.gov`; page "updated: September 18, 2026"), the "Bi-Annual (January and July) State Project Area/County Level Participation and Issuance Data", "FY 89 through July 2025 (.zip)" (`/sites/default/files/resource-files/snap-zip-fns388a-2.zip`, 14,839,904 bytes, 74 workbooks) has **one Nebraska row**: `3100001 NE EBT FOOD STAMP PROGRAM`. That holds in both `JAN 2023.xlsx` and `JUL 2025.xlsx`. Other states in the same files have one row per county (for example `0100101 AL EBT AUTAUGA CO FS OFF`).

## 4. Measures

No county measures. For reference only, the statewide figures that do exist:

- Options Report, December 2025, PDF page 5: "As of October 31, 2025, 72,552 SNAP households were receiving SNAP in Nebraska. Of these, 72,336 households are assigned to Simplified Reporting, and 216 are assigned to Transitional Benefits." It is a point-in-time statewide count, not a monthly series. It is not a panel source. Three other statewide counts from DHHS were found, none monthly and none by county: the TANF-Funded SNAP Policy Report filed 2024-01-22 (73,590 households in June 2021 and 75,899 as of October 2023), the Options Report filed 2026-11-30 (52,157 households and 102,530 individuals as of September 30, 2026), and KIDS COUNT's count of children 18 and under on SNAP, measured in June, from DHHS figures (2007 to 2016 and 2020 to 2024; 67,569 in 2024). FNA's households figure for October 2025 is 72,853, which is 301 above the Options Report's count for October 31.
- FNA county file, `JUL 2025.xlsx`, row `3100001 NE EBT FOOD STAMP PROGRAM`: persons PA 31,379, non-PA 118,044, total 149,423; households PA 15,566, non-PA 58,560, total 74,126; issuance 26,935,661. Header verbatim: "Substate/Region", "SNAP All Persons Public Assistance Participation", "SNAP All Persons Non-Public Assistance Participation", "Calc: SNAP Total PA and Non-PA People", "SNAP All Households Public Assistance Participation", "SNAP All Households Non-Public Assistance Participation", "Calc: SNAP Total PA and Non-PA Households", "SNAP All Total Actual PA & Non-PA Issuance". This is federal data and statewide only.

## 5. Months

- No sub-state SNAP month is online at DHHS: none for January 2023 to date, none for July 2025, none for 2026.
- Wayback CDX:
  - `url=dhhs.ne.gov/Documents/&matchType=prefix`, filtered for SNAP/Food/Caseload/Economic/County: 74 URLs, all flyers, FAQs, E&T plans, signage, waiver documents and COVID files. No statistics.
  - `url=dhhs.ne.gov/Reports/&matchType=prefix`, filtered for SNAP/Food/Economic/Caseload: 4 URLs, all Children and Family Services child-welfare caseload reports (2018 to 2023).
  - `url=dhhs.ne.gov/children_family_services/&matchType=prefix`: 7,814 URLs. Among them is a "CQI Monthly Reports" library with `EA-CQI` PDFs from March 2014 to July 2016, for example `http://dhhs.ne.gov/children_family_services/CQI%20Monthly%20Reports/EA-CQI%20%20July%202016.pdf` (captured 2017-01-31). These are economic-assistance quality-improvement reports, end long before 2023, and were **not opened**. Whether they carry any sub-state caseload is unconfirmed; it does not matter for the panel window.
  - Two domain-wide queries (`url=dhhs.ne.gov&matchType=domain` with SNAP/caseload or xls/xlsx/csv filters) returned **504 Gateway Time-out** and were not retried.

## 6. Hazards

- Fetch: the project agent got 200 on every dhhs.ne.gov page, nebraskalegislature.gov and fns.usda.gov (301 to fna.usda.gov, then an Azure Front Door host for the zip). No browser agent was needed. WebFetch (a different client) got 403 from fns.usda.gov; curl with the project agent did not.
- The DHHS reports library is invisible to a static scrape: rows load only through the SharePoint `inplview.aspx` group-expand POST (§1). A future check should use that call, not the page HTML.
- **Policy, not data**: DHHS withholds county SNAP figures for privacy reasons, per KIDS COUNT (§3). A public records request might get monthly county counts but could meet the same objection. Not tried.
- **The ABAWD time limit** (State Options Report, December 2025, PDF pages 8–9): "Nebraska does not utilize the ABAWD time-limit waiver." But "Nebraska uses ABAWD discretionary exemptions for ABAWDs residing in Thurston County or on reservations due to a lack of sufficient jobs." If county data were ever obtained, Thurston County and counties with reservation land would differ from the rest of the state on the time limit.
  - Rechecked 2026-12-04: the report filed 2026-11-30 says the same (pages 5 and 11).

## 7. Download check

No county file exists to download. Files actually fetched and inspected (all under /tmp, none under `data/`):

- `111_20251201-094031.pdf` (SNAP Options Report, 459,428 bytes, 11 pages) via curl with the project agent. Page 1 lines: "December 1, 2025", "Subject: SNAP Options Report", "Nebraska Revised Statute § 68-1017.02 requires the Department of Health and Human Services (DHHS) to report annually to the Legislature regarding Nebraska's Supplemental Nutrition Assistance Program (SNAP) status.", signed "Shannon Grotrian / Director, Office of Economic Assistance". Page 5: "As of October 31, 2025, 72,552 SNAP households were receiving SNAP in Nebraska. Of these, 72,336". The word "county" appears twice in the whole report: once in general text ("county levels. In the annual State Plan of Operations, …") and once in the Thurston County sentence.
- `JUL 2025.xlsx` (232,444 bytes, from the FNA zip), sheet `Page`, 2,530 rows. Header rows: "NATIONAL DATA BANK VERSION 8.2", "SS7 - CHOOSE UP TO 99 VARIABLES - SUBSTATES ASCENDING", "Jul 2025" / "Data is Subject to Revision.  The data reflected is the latest available data." The only Nebraska line: `('3100001 NE EBT FOOD STAMP PROGRAM', 31379, None, 118044, None, 149423, None, 15566, None, 58560, None, 74126, None, 26935661, None)`.
- `g_2025_Reports_.json` (60,581 bytes), one inplview group from the DHHS Reports library, showing the list is reachable and has no SNAP item.

## Parser brief

None. There is nothing to parse for the panel. No published route was found. What is left is a request to DHHS's Office of Economic Assistance for monthly SNAP households and persons by county from January 2023, as a public records request or as a data request like the one behind KIDS COUNT's figures, which Voices for Children in Nebraska publishes from DHHS data. Not tried as of 2026-12-04. Ask whether small cells would be suppressed, given the privacy reason DHHS gave KIDS COUNT. Until then Nebraska contributes no control counties.
