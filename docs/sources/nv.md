# Nevada (nv) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US).

**Result: no monthly county SNAP counts are published.** The administering agency (Division of Welfare and Supportive Services, DWSS, whose site `dwss.nv.gov` now redirects to the Division of Social Services at `www.dss.nv.gov`) publishes one current statistics product, the "Fact Book", a Power BI report that is **statewide only**. The only county measure DWSS ever posted was a table of **percentage shares** of clients by county in the monthly "At A Glance" PDF, which stopped with the April 2023 issue (county table for March 2023).

## 1. Index and file discovery

- `https://dwss.nv.gov/` → 200 at `https://www.dss.nv.gov/`. Old DWSS paths such as `https://dwss.nv.gov/Home/Features/Caseload_Data/` are 404 on the new site.
- Current landing page: https://www.dss.nv.gov/access-nv/fact-book-previously-budget--caseload-statistics2/ ("Fact Book (previously Budget & Caseload Statistics)", linked from the Access NV menu). Its only content is one link labelled "Download" that points to a Power BI public report, `https://app.powerbigov.us/view?r=eyJrIjoiZDU2MzI2YTUtODY5Ny00NzMyLWFhMjAtYWUzYTQyYmM4YjkzIiwidCI6ImU0YTM0MGU2LWI4OWUtNGU2OC04ZWFhLTE1NDRkMjcwMzk4MCJ9` (the `r` value is base64 JSON: report key `d56326a5-8697-4732-aa20-ae3a42bc8b93`, tenant `e4a340e6-…`). Nothing is downloadable as a file.
- The report's model can be read without a browser: `GET https://wabi-us-gov-iowa-api.analysis.usgovcloudapi.net/public/reports/d56326a5-8697-4732-aa20-ae3a42bc8b93/modelsAndExploration?preferReadOnlySession=true` with header `X-PowerBI-ResourceKey: <key>` (200, 372,226 bytes; model id 816535, `displayName` "DWSS FactBook", `lastRefreshTime` 2026-09-30 17:25:47 UTC). `POST …/public/reports/conceptualschema` lists the tables, and `POST …/public/reports/querydata?synchronous=true` returns the data.
- The SNAP program page https://www.dss.nv.gov/programs/snap/, the ABAWD page https://www.dss.nv.gov/resources/abawd/ and https://www.dss.nv.gov/access-nv/public-information/ link only forms, brochures and hearing documents. There are no statistics files. https://www.dss.nv.gov/sitemap.xml is 404.
- Discontinued series, from the old DWSS site:
  - **At A Glance** (monthly, 2 pages). Index `https://dwss.nv.gov/Home/Features/AtAGlance/`, which now redirects to an unrelated page, https://www.dss.nv.gov/about-us/homeless-to-housing/ataglance/. In Wayback, the 2023-06-10 capture (`http://web.archive.org/web/20230610110456id_/https://dwss.nv.gov/Home/Features/AtAGlance/`) lists `202007 At A Glance ADA.pdf` through `202304 At A Glance .pdf`. The 2024-02-27 capture has no report links. File names are irregular: `201707_At_A_Glance.pdf`, `202208-At-A-Glance.pdf`, `202304 At A Glance .pdf` (trailing space). Old URLs were under `/uploadedFiles/dwssnvgov/content/Home/Features/`. They now 301 to `/siteassets/dwss.nv.gov/content/home/features/<YYYYMM>_At_A_Glance.pdf`, e.g. https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/home/features/202304_At_A_Glance.pdf (200). That path was probed for 202305, 202306, 202312, 202406, 202506, 202507, 202512, 202601, 202606 and 202607 with the `_At_A_Glance`, `_At_A_Glance_ADA` and `-At-A-Glance` variants: all 404.
  - **Caseload Website** (monthly caseload-meeting packet, statewide). https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/home/features/<YYYYMM>_Caseload_Website.pdf is 200 for 202101 to 202106. Every month from 2021-01 to 2026-12 was probed, and all others are 404.

## 2. Format

- Fact Book: Power BI dashboard, no export on the landing page. The querydata API returns JSON (DSR-compressed).
- At A Glance: PDF, 2 pages. Page 1 is a cover. Page 2 is a dense infographic. The county table is printed rotated, so pdfplumber's `extract_text` returns the county names and the digits as one-character lines in broken order (see §7).
- Caseload Website: PDF, 59 pages (202103), a typed memo plus "CASELOAD HISTORY" tables per aid code. SNAP is on page 54 ("SUPPLEMENTAL NUTRITION ASSISTANCE PROGRAM (SNAP) CASELOAD HISTORY", columns "AUTHORIZED CASES PARTICIPATING CASES PARTICIPATING RECIPIENTS AVG FAMILY SIZE …"). It is statewide only.

## 3. Geography

- Fact Book: none. The conceptual schema has no county, district or office column in any table. The SNAP table holds only `DateKey`, `Month End Date`, `Column 1`, `Column 2`, `Column 3` and `Program`. (A table named "County Match" is a Medicaid aid-code group, not a geography.)
- At A Glance (to April 2023): 17 rows, which are Nevada's 16 counties plus Carson City, all mapping one to one onto Census county FIPS. The rows are Carson City, Churchill, Clark, Douglas, Elko, Esmeralda, Eureka, Humboldt, Lander, Lincoln, Lyon, Mineral, Nye, Pershing, Storey, Washoe and White Pine, read from the rotated "COUNTY" column of the 202304 issue.

## 4. Measures

- Fact Book SNAP (querydata on table `SNAP` and on `Program Narratives`): the column labels are `CASELOAD` (Column 1), `APPLICATIONS` (Column 2) and `TOTAL EXPENDITURES ($)` (Column 3), all for program "Supplemental Nutrition Assistance Program (SNAP)". Column 1 is monthly, e.g. 2025-07-31 = 485,581 and 2026-07-31 = 372,587. Its unit is not stated. Its size is closer to persons than to households, but that is unconfirmed. Column 2 has a value only at each June month-end, e.g. 2025-06-30 = 25,288. Column 3 does not appear to be monthly either, but it was not decoded. **Statewide only.**
- At A Glance: the county table is titled "% Clients by County (March 2023)". Its columns are "CASH", "ADULT/ACA MED", "PWC", "MAABD", "TOTAL CWXIX & 61", "TOTAL MED" and "SNAP", **each a percentage share of the statewide clients** to two decimals. There are no county counts. The page also gives statewide "Recipient Totals by Month" for TANF, SNAP and Medicaid (January 2023 SNAP 499,320; February 497,584; March blank in the text layer). The footer reads: "Source: DWSS monthly report AME44A, a snapshot in time as of run date March 31, 2023. This data will not match official caseload statistics."

## 5. Months

- Fact Book SNAP: monthly from 2015-07-31 (431,289) to **2026-07-31** (372,587). Rows for 2026-08-31 to 2027-06-30 exist but are empty. July 2025 is present (485,581), as are January to July 2026. All of these figures are statewide. The `Program Narratives` field "Data as Of" for SNAP still reads "7/31/2025", so it lags the data.
- At A Glance county shares: the Wayback CDX query (`url=dwss.nv.gov/uploadedFiles/dwssnvgov/content/Home/Features/&matchType=prefix&collapse=urlkey`, 902 URLs) holds issues 201511 to 201610 and 201707 to 202304. Months in the panel window are the issues 202301, 202302, 202303 and 202304 (the 202304 issue's county table is for March 2023). Nothing after April 2023 is on the live server or in Wayback: a domain CDX query for `dss.nv.gov` from 2023 matched only the Fact Book page, two Caseload Website PDFs and the redirected index. **July 2025 is absent. No 2026 months.**
- Caseload Website: 2021-01 to 2021-06 live. It is statewide and out of the window.

## 6. Hazards

- Fetch: no blocking. Every dss.nv.gov and Wayback request returned 200 or 404 with the project agent, so no browser agent was needed. On Power BI, the `wabi-us-gov-iowa-redirect` cluster host returned 403 to the API call, while `wabi-us-gov-iowa-api` returned 200.
- The domain moved from dwss.nv.gov to www.dss.nv.gov. The old `/Home/Features/` pages are gone or redirected to unrelated pages, and the old upload paths 301 to `/siteassets/…` with renamed files (spaces → underscores).
- At A Glance gave county **percentages**, not counts, from an AME44A run-date snapshot that DWSS says "will not match official caseload statistics". Multiplying by a statewide total would carry rounding of up to ±0.005 percentage points, about ±25 persons per county at 500,000. The series ended in 2023.
- The Fact Book is a single dashboard refreshed in place (`lastRefreshTime` 2026-09-30). It has no vintages, so revisions would be invisible.
- Searches for a Nevada county SNAP dashboard (DHHS, DSS) turned up nothing current. A UNLV page (https://www.unlv.edu/announcement/data-hub/supplemental-nutrition-assistance-program-snap-eligibility-and-access-nevada) appeared in search results but was not opened. Per the search snippet it is based on older ACS-era data.
- Not tried: a public records request to DWSS/DSS for AME44A-style county counts from January 2023.

## 7. Download check

- `202304_At_A_Glance.pdf` (683,356 bytes, 2 pages), fetched with the project agent from https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/home/features/202304_At_A_Glance.pdf into /tmp. Page 1 text begins "NEVADA STATE", "DIVISION OF WELFARE", "AND SUPPORTIVE SERVICES", "AID CODE EXPLANATIONS". Page 2 has "Recipient Totals by Month", "TANF SNAP Medicaid", "January 15,242 499,320 916,447", "February 15,585 497,584 928,369" and "% Clients by County (March 2023)". The county table comes out as rotated single characters: "O U N T Y", "a rs o n C ity", "h u rc h ill", "la rk", … then, for the SNAP column, "N A P", ".4 0 %", ".8 0 %", ".4 5 %", ".4 9 %", ".1 3 %" … ".8 9 %", ".2 4 %", with the leading digits on separate lines ("1", "0", "1", "0", "1", … "9", "0") and a stray "8". Reassembled, the SNAP column reads Carson City 1.40%, Churchill 0.80%, Clark 81.45%, … Washoe 9.89%, White Pine 0.24%. The 17 values sum to 99.99%. This reading is a reconstruction from the character layer, not a clean extract.
- `202103_Caseload_Website.pdf` (2,266,627 bytes, 59 pages). Page 1: "March 15, 2021", "FROM: KELLY NICHOLS, MANAGEMENT ANALYST III, COORDINATOR, RESEARCH & STATISTICS", "SUBJECT: FEBRUARY 2021 WELFARE CASELOAD SUMMARY". Page 54: "SUPPLEMENTAL NUTRITION ASSISTANCE PROGRAM (SNAP) CASELOAD HISTORY", "STATE FISCAL YEAR 2021". No county rows anywhere.
- Fact Book: querydata on `SNAP` returned 144 monthly rows (2015-07-31 to 2027-06-30, the last 11 empty). The querydata response for Program Narratives includes the row `['Supplemental Nutrition Assistance Program (SNAP)', 'CASELOAD', 'APPLICATIONS', 'TOTAL EXPENDITURES ($)', '7/31/2025']`.

## Parser brief

No parser. Nevada has no state-published monthly county SNAP series for the panel window. The At A Glance county shares (January to April 2023 issues, percentages only, rotated text) do not reach July 2025 and are not counts, so they are not worth parsing for the headline cut. The Fact Book can serve as an FNA-independent statewide check: query `SNAP[Month End Date, Column 1]` through the public querydata endpoint above, and treat Column 1 ("CASELOAD") as unconfirmed persons.

Status: `archived_or_unclear`. The only county measure is an archived, discontinued series of percentage shares that ends in 2023, and the current publication is statewide only. `partial` is ruled out because no county measure, of any kind, covers July 2025 or any 2026 month.
