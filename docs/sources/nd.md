# North Dakota (nd) — source verification

Checked 2026-10-15 UTC.

North Dakota Health and Human Services (HHS) publishes **no monthly SNAP
count by county**. The only county SNAP table it publishes is an annual
*Unduplicated Count Report*, one per state fiscal year (July to June). The live
site's latest is SFY 2023 (July 2022 to June 2023). It counts each case or
person once a year, not monthly participation. Status: `annual_only`.

## 1. Index and file discovery

- SNAP program page: https://www.hhs.nd.gov/applyforhelp/snap (200, project agent). It links forms, the E&T state plan and brochures, but no data or reports.
- Data hub: https://www.hhs.nd.gov/data (200). Its only non-navigation links are `/behavioral-health/data`, `/finance-data` and `/human-services/data`.
- **Landing page for the county table**: https://www.hhs.nd.gov/human-services/data ("Human Services Data", 200, 472,025 bytes). Under the heading "Economic Assistance Reports", "Unduplicated Count Report for Economic Assistance Programs - by State Fiscal Year (SFY)", it links three files:
  - "SFY 2023 Report": https://www.hhs.nd.gov/sites/www/files/documents/EA/FINAL-SFY-2023-Unduplicated-Count-Report.pdf (200, application/pdf, 766,456 bytes, `last-modified: Wed, 31 Jul 2024 12:40:36 GMT`).
  - "SFY 2022 Report": https://www.hhs.nd.gov/sites/www/files/documents/EA/Reports/State-Fiscal-Year-2022--Unduplicated-Count-Report.pdf (**404** on 2026-10-15, so the link is dead. Wayback has a 200 capture at `20230331064503`.)
  - "SFY 2021 Report": https://www.hhs.nd.gov/sites/default/files/documents/DHS%20Legacy/eap-unduplicated-count-report-sfy2021.pdf (200, 699,210 bytes; not opened).
- The same page has Power BI dashboards for Child Care Assistance, Child Care Availability, ND Rent Help, Help for Homeowners, LIHEAP and TANF (`app.powerbigov.us/view?r=...`). **There is no SNAP dashboard.**
- File names are irregular (`FINAL-SFY-2023-...`, `State-Fiscal-Year-2022--...`, `eap-unduplicated-count-report-sfy2021.pdf`), so a parser must scrape the page for links rather than guess names.
- The site search (`https://www.hhs.nd.gov/search?keys=...`) returned no result links in the static HTML for "unduplicated count", "SNAP county" or "SNAP caseload". It is probably rendered client-side; not pursued.
- Statewide only: https://www.hhs.nd.gov/finance-data ("Quarterly Budget Insight Report 2025-2027 Biennium") links PDFs such as https://www.hhs.nd.gov/sites/default/files/documents/qtrly-budget-insight-july2025-june2026-exclusion.pdf (200, 934,432 bytes, 7 pages). Section 3 (SNAP) gives biennium-to-date monthly averages of cases and cost per case, "Average number of individuals receiving SNAP: 56,573", and a 12-month caseload chart. It has no county breakdown, so it is not a panel source.

## 2. Format

PDF only, 48 pages (SFY 2023), with a clean text layer. It is one report covering TANF, SNAP, Medicaid, Optional Children's Group, LIHEAP and CCAP. The SNAP county table is on PDF page 11 (printed "7"). Table of contents (page 2): "Unduplicated count of SNAP cases and recipients 7", "... by race 8", "... by age group 9". Appendices C and D (pages 33 to 36) give combined program counts by county or region. There is no Excel, CSV or dashboard version.

## 3. Geography

53 rows, numbered `1Adams` … `53Williams` (the county number is glued to the name in the text layer), plus `Total`. The 53 names match the 53 North Dakota counties in Census 2020 `national_county2020.txt` exactly (checked with a script). No unit spans counties. Footer: "Data presented by Human Service Center Region on page 11", so a regional table follows.

Method note (page 10): "If a recipient (or case) lived in different counties within the year and received SNAP benefits in those counties, that person was counted as a resident only for the county that authorized their last benefit payment during the year." The title page says "BY COUNTY OF PHYSICAL RESIDENCE".

A search-engine summary of the Annie E. Casey KIDS COUNT table 2393 (https://datacenter.aecf.org/data/tables/2393-supplemental-nutrition-assistance-program-snap-recipients-age-birth-to-18), which cites ND DHS as its source, said that SFY 2020 and 2021 data are not reported for Mercer, McLean, Oliver and Sheridan because those counties were matched by county of service. **Not verified**: the page was not fetched.

## 4. Measures

Page 11 title lines, verbatim: "NORTH DAKOTA DEPARTMENT of HUMAN SERVICES" / "UNDUPLICATED COUNT OF SNAP CASES AND RECIPIENTS" / "FOR STATE FISCAL YEAR 2023 (July 2022 - June 2023)". The column header is stacked in the text layer as "PERCENT OF / PERCENT OF 2020 COUNTY COUNTY POPULATION / NUMBER OF PERCENT OF NUMBER OF COUNTY / COUNTY TOTAL POPULATION AS A PERCENT OF / CASES TOTAL CASES RECIPIENTS POPULATION / RECIPIENTS ESTIMATE * STATE POPULATION / RECEIVING". Reading the data rows, the columns are:

1. number of cases (households, unduplicated over the year)
2. percent of total cases
3. number of recipients (persons, unduplicated over the year)
4. percent of total recipients
5. percent of county population receiving
6. county population estimate (Census Vintage 2020 estimates, CO-EST2022-POP)
7. county population as a percent of state

There are no benefit dollars. **These are annual unduplicated counts, not monthly or average-monthly participation**, so they will exceed any month's FNA count. The SFY 2023 total of 71,579 recipients is a year's unduplicated count; for comparison, the Budget Insight PDF gives a 12-month average of 56,573 individuals for 2025-26. "Source: Data obtained via SPACES extract."

## 5. Months

- No monthly county data anywhere found. Annual only.
- Live: SFY 2023 (July 2022 to June 2023) and SFY 2021. The SFY 2022 link is dead (404).
- **Nothing for SFY 2024, SFY 2025 or SFY 2026** on the live page. Wayback CDX (`http://web.archive.org/cdx/search/cdx?url=hhs.nd.gov&matchType=domain&collapse=urlkey&output=json&filter=original:.*(nduplicated|NAP|nap-|aseload|tatistic).*`, 166 rows) has unduplicated count reports for SFY 2012 to 2021 (under `/sites/www/files/documents/DHS%20Legacy/`, captured 2022-10-12), SFY 2022 (captured 2023-03-31) and SFY 2023 (captured 2025-03-18), and **no later year**. It has no monthly SNAP county file.
- So HHS publishes nothing at county level for July 2025, monthly or annually, and nothing for any month of 2026. FNA's own county file does have July 2025. Form FNS-388A (source `fns_county_biannual`, archived 2026-10-02) prints persons, households and benefits for 51 North Dakota project areas for every January and July. The file starts in 1989, and the table the parser reads holds January 2015 to July 2025. Each is one county, except that Bowman and Slope are one row and Golden Valley and Billings are one row. July 2025 sums to 56,799 persons and 28,446 households, against 56,789 and 28,450 in FNA's state file. The file covers two months a year and stops at July 2025, so North Dakota stays out of the panel; the file does give the baseline month by county.
- The legacy domain (CDX `url=nd.gov/dhs/&matchType=prefix`, 301 rows matching SNAP/statistic/caseload/food) holds only news releases, public notices and Medicaid monthly statistical reports from 2009. It has no SNAP county statistics.

## 6. Hazards

- No fetch blocking: the project agent got 200 on hhs.nd.gov pages and PDFs (`server: State of North Dakota`), so the browser agent was not needed. web.archive.org answered normally.
- **Dead links**: the SFY 2022 report 404s from the live index.
- **Definition**: these are unduplicated annual counts by the county of the last authorizing payment. They cannot be reconciled to FNA monthly figures and cannot give a July 2025 baseline.
- **Publication lag or stop**: the SFY 2023 file was last modified 2024-07-31. Nothing newer has been posted, so the series may have stopped. Not confirmed with HHS.
- No small-cell suppression in the SFY 2023 SNAP table: Billings 3 cases, Slope 12, all printed.

## 7. Download check

`FINAL-SFY-2023-Unduplicated-Count-Report.pdf` (766,456 bytes, 48 pages) via curl with the project agent, saved to /tmp. Page 1: "UNDUPLICATED COUNTS / OF CASES AND RECIPIENTS BY COUNTY / OF PHYSICAL RESIDENCE / FOR / ... SUPPLEMENTAL NUTRITION ASSISTANCE PROGRAM (SNAP) ... / Department Version / STATE FISCAL YEAR 2023 / (JULY 2022 - JUNE 2023)". Page 11 data lines:
- "1Adams 81 0.23% 143 0.20% 6.76% 2,115 0.27%"
- "8Burleigh 3,915 11.04% 7,199 10.06% 7.25% 99,280 12.74%"
- "9Cass 8,140 22.96% 16,453 22.99% 8.54% 192,734 24.73%"
- "53Williams 1,265 3.57% 2,734 3.82% 7.17% 38,109 4.89%"
- "Total 35,460 100.00% 71,579 100.00% 9.19% 779,261 100.00%"

The 53 county rows sum exactly to the Total: 35,460 cases and 71,579 recipients.

## Parser brief

Not recommended for the monthly panel. If an annual cross-section is ever wanted:
1. Scrape https://www.hhs.nd.gov/human-services/data for links under "Unduplicated Count Report"; take the SFY from the link text and check it against the page 11 title "FOR STATE FISCAL YEAR <YYYY>".
2. Find the page containing "UNDUPLICATED COUNT OF SNAP CASES AND RECIPIENTS"; regex per line `^(\d+)([A-Za-z .]+?) ([\d,]+) ([\d.]+)% ([\d,]+) ([\d.]+)% ([\d.]+)% ([\d,]+) ([\d.]+)%$`; expect 53 counties and a `Total` row; assert the sums.
3. Measures `cases_unduplicated_annual` and `persons_unduplicated_annual`. Never mix them with monthly counts.

For the monthly panel, ND would need a public records request to HHS Economic Assistance for monthly SNAP households and persons by county, January 2023 onward.
