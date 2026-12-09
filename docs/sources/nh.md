# New Hampshire (nh) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US; the 403 responses below carry `date: Thu, 15 Oct 2026 03:37:58 GMT`).

**Result: no monthly sub-state SNAP series published by the state was found.** The SNAP agency is NH DHHS, Division of Economic Stability / Bureau of Family Assistance. Its live site refuses automated fetches (§6), so everything below about DHHS pages comes from Wayback Machine captures. Those captures show no SNAP caseload page, by county, district office or town. The only state-published SNAP series is statewide. Status `annual_only` (decided 2026-12-08), because the New Hampshire Fiscal Policy Institute publishes DHHS's town counts as two twelve-month averages, for SFY 2024 and SFY 2025 (§3), and the towns can be summed to the 10 counties. The README counts New Hampshire among the states that publish county figures once a year or less.

## 1. Index and file discovery

- No index of county, district office or town SNAP counts exists in any capture examined.
- SNAP program page, captured 2026-10-11: http://web.archive.org/web/20261011002610/https://www.dhhs.nh.gov/programs-services/food-meals-assistance/supplemental-nutrition-assistance-program-snap . Its links cover EBT, SNAP E&T, Quality Assurance Review, the policy manual, flyers and forms. No data or caseload link.
- "Data Reports", captured 2025-10-31: http://web.archive.org/web/20251031044634/https://www.dhhs.nh.gov/reports-regulations-statistics/data-reports . The main content links to Data Requests, the WISDOM data portal (https://wisdom.dhhs.nh.gov/wisdom/), DCYF Data, the Health Professions Data Center and the Medicaid enrollment report (`documents2/bpq-da-medicaid-enrollment.pdf`). No SNAP item. The 2026-07-27 capture of the same page was itself a 403.
- "Budget & Finance", captured 2026-08-26: http://web.archive.org/web/20260826154404/https://www.dhhs.nh.gov/reports-regulations-statistics/budget-finance . It links to the 10-year cost projections, the LBA budget archives and RSA 9:9-e. No caseload report.
- Statewide only: the **DHHS Operating Statistics Dashboard**, which DHHS submits to the legislature's Fiscal Committee each month. Current issues are filed as Fiscal Committee items on gc.nh.gov, e.g. https://gc.nh.gov/lba/Budget/FiscalItems/2026-04-17_Agenda_Items/FIS_26-075.pdf ("Fiscal Meeting April 2026", "Data/Caseloads as of 2/28/2026"). Older issues were posted on dhhs.nh.gov as `documents/2021-12/<month>-<yyyy>-dashboard.pdf`; Wayback holds `july-2020-dashboard.pdf`, `september-2021-dashboard.pdf` and others. Its SNAP figure is a single statewide column (§4).

## 2. Format

No sub-state format exists to describe. The statewide dashboard is a PDF of printed Excel sheets (FIS_26-075: 28 pages, including a cover letter and appendices). Its text layer looks like OCR of a scan: "Ooeratina Statistics", "TT,163" for 77,163, "Auo-22", digit groups broken by spaces ("5 329").

## 3. Geography

None published. DHHS runs eleven district offices, according to a third-party description reached through web search (https://nhfv.org/resources/district-offices-dos/); that count was not confirmed on a DHHS page. New Hampshire has 10 counties.

The New Hampshire Fiscal Policy Institute publishes SNAP enrollment **by municipality, as 12-month averages over a state fiscal year**, as counts and as shares of population. Each page's map carries a downloadable table of 259 municipalities and unincorporated places with the average number of people enrolled, the population and the percent (SFY 2024: https://nhfpi.org/resource/about-one-in-eighteen-granite-staters-were-enrolled-in-snap-assistance-in-state-fiscal-year-2024 , table https://datawrapper.dwcdn.net/mZ4Of/3/dataset.csv , 77,029 persons in all; SFY 2025, posted November 1, 2025: https://nhfpi.org/blog/up-to-76000-granite-staters-particularly-in-rural-areas-face-food-assistance-disruptions-amid-federal-shutdown/ , table https://datawrapper.dwcdn.net/bW4nn/4/dataset.csv , 76,146). The SFY 2024 page says its figures are "based on … enrollment data from the New Hampshire Department of Health and Human Services" and cites the DHHS home page; the SFY 2025 post credits DHHS for the town figures only in its map's source line. Neither page links a DHHS table. So DHHS holds town-level SNAP data but does not publish it. The series is third-party and gives one average a year, for two years, so it is not a panel source. It does give persons by town, and towns nest in counties.

Near miss: DHHS does publish **Medicaid** enrollment by town grouped by county, monthly: "New Hampshire Medicaid Enrollment / Demographic Trends and Geography / August 2026", dated September 4, 2026, 14 pages, with columns "County City/Town Member Count". The copy examined was captured 2026-10-02 at https://www.dhhs.nh.gov/sites/g/files/ehbemt476/files/documents2/bpq-da-medicaid-enrollment.pdf . No page of it contains "SNAP", "food" or "nutrition".

## 4. Measures

No sub-state measures. For the record, the statewide dashboard has these headers verbatim (OCR, FIS_26-075 page 10, sheet "NH, DHHS 7-Social Services"):
- "Table 7", "Department of Health and Human Services", "Ooeratina Statistics", "Social Services"
- column headers: "TANF & Interim APTD SNAP Current Fonner Never Total" / "Disabled Parents Persons Persons Cases Cases Cases Cases"

Column D is SNAP persons, monthly, statewide. Page 18 (Table 14, "Caseloads Versus Prior Year & Prior Month") repeats it as "SNAP Persons" with "Vs PY" and "Vs Pmo".

## 5. Months

- Sub-state: none, so no July 2025 and no 2026.
- Statewide dashboard (FIS_26-075): monthly rows from Jul-22 to Feb-26 on the page shown. Mar-26 to Jun-26 rows are present but empty ("o"/"0"). July 2025 row: "Jul-25 5,281 3,223 75,453 …", i.e. 75,453 SNAP persons.
- Wayback, CDX checked 2026-10-15:
  - `dhhs.nh.gov`, `matchType=domain`, filtered on caseload or statistic: 641 URLs. The only caseload files are WIC and a 2008 `DFA/LIBRARY/Program+Report-Plan/tanf-caseload.htm`.
  - Prefix `www.dhhs.nh.gov/sites/g/files/ehbemt476/files/`, filtered on snap, bfa, caseload, town, county, district, enrollment, statistic or dashboard: 329 URLs. They are SNAP forms, E&T plans, the operating dashboards, DCYF dashboards and the Medicaid slides and report. None is a SNAP-by-area table.
  - Prefixes `www.dhhs.nh.gov/dfa/`, `/data/` and `/ombp/caseload`: forms and old health reports only.
  - Nothing found for any year.

## 6. Hazards

- **Fetch blocking:** every dhhs.nh.gov URL tried returned an Akamai "Access Denied" 403 (`errors.edgesuite.net` reference): `/`, `/programs-services/financial-assistance/food-stamps-snap`, `/about-dhhs/data-and-statistics` and `/caseload-statistics`. This happened with the project agent and again with a browser agent (`Mozilla/5.0 … Chrome/126.0 Safari/537.36`). WebFetch also got a 403. wisdom.dhhs.nh.gov returned a 403 to the project agent.
- Wayback's own captures are sometimes 403s: the CDX entry for `bpq-da-medicaid-enrollment.pdf` is 403 at 20260418123331 and 20260809103319 and 200 at 20261002165341. Archive coverage of new DHHS files is therefore patchy.
- gc.nh.gov (Fiscal Committee items) serves the project agent normally (200).
- Because the live site could not be read, a page added since the latest capture cannot be ruled out. The capture of the SNAP page is from 2026-10-11, three days before this check.
- The dashboard is a statewide total only, so it cannot address within-state variation.

## 7. Download check

`FIS_26-075.pdf` (11,302,620 bytes, `application/pdf`) was downloaded from gc.nh.gov with the project agent. It has 28 pages. The cover (page 3) reads "DEPARTMENT OF HEAL TH AND HUMAN SERVICES", "OPERATING STATISTICS DASHBOARD", "Fiscal Meeting April 2026", "SFY26", "Data/Caseloads as of 2/28/2026". Page 10 begins "NH, DHHS 7-Social Services", "1 Table 7", "2 Department of Health and Human Services", followed by the header lines in §4. Data lines:
- "202 Jul-25 5,281 3,223 75,453 3,278 10,992 12,644 26914"
- "209 Feb-26 4,932 2 968 74,506 3,125 10,518 12,308 25,951"
- annual averages: "230 SFY25 5,288 3,327 76219 3,145 11,106 13,137 27,388"

The column D values match Table 14's "SNAP Persons" (Jul-23: 76,713 in both). Also inspected from Wayback: `september-2021-dashboard.pdf` (924,020 bytes, 23 pages, same layout, "Data/Caseloads as of 8/31/21") and the August 2026 Medicaid enrollment report (575,304 bytes, 14 pages). Files are under /tmp/nh-survey; nothing was archived.

## Parser brief

None: there is no county, district or town SNAP source to parse. If New Hampshire is to enter the panel, the route is a data request. DHHS lists "Data Requests" under Data Reports, and Right to Know requests under Doing Business. The request would be for the monthly SNAP persons and households by town or district office that underlie NHFPI's municipal figures, January 2023 onward. Towns nest within counties, so a town table would aggregate exactly to the 10 counties. The statewide Operating Statistics Dashboard (Table 7, column D) is an FNA-independent statewide check, but it is OCR text from a scan and has no sub-state rows.
