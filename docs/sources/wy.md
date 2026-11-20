# Wyoming (wy) — source verification

Checked 2026-10-15 UTC.

The Wyoming Department of Family Services (DFS), which runs SNAP, publishes
**no monthly SNAP count by county** and no monthly SNAP series of any kind:
not on its live site, and not in the Wayback Machine's captures of the
current site or the older `dfsweb.wyo.gov` site. The only county SNAP figures
found are in the Wyoming Department of Health's (WDH) yearly Community
Services Block Grant (CSBG) allocation charts. Each chart gives one figure per
county per year: "Avg. # of Monthly SNAP Cases" over a state fiscal year,
credited to "WY Dept. Family Services". The latest period labelled is July
2022 to June 2023, and the newest chart's SNAP column appears to hold
applications rather than cases (§6). Status: `annual_only`. The table is
annual, comes from a second agency, ends two years before the July 2025
baseline, and is not panel material.

## 1. Index and file discovery

- DFS home: https://dfs.wyo.gov/ (200, project agent). SNAP page: https://dfs.wyo.gov/assistance-programs/food-assistance/supplemental-nutrition-assistance-program-snap/ (200). It links the paper application (two Google Drive files, English and Spanish) and program pages, with no data or reports.
- **DFS "Data and Reports"**: https://dfs.wyo.gov/about/data-and-reports/ (200, 94,026 bytes). Its sections, verbatim: "Wyoming Food Systems", "Reports and Grants", "Current Strategic Plan and Annual Reports", "Legislative Reports", "Past Strategic Plans", "Past Annual Reports", plus links to child care statistics and WY ECIDS. Every report is a Google Drive link (`https://drive.google.com/file/d/<id>/view`). The annual reports:
  - "SFY 2025 Department of Family Services Annual Report": https://drive.google.com/file/d/1pq_LExM5P6_quLi9pzPq6zVvSwk-18g1/view
  - "SFY 2024 …": https://drive.google.com/file/d/12nbDsUfP8QNbIGYgC9CL0TIxiLvWiHJc/view
  - "SFY 2023 …": https://drive.google.com/file/d/14VPj6WVteHn_OmkTZWb5jIkWYkGsBM-T/view
  The SFY 2025 and SFY 2024 reports (17 and 15 pages, fetched via `https://drive.google.com/uc?export=download&id=<id>`, 844,659 and 498,400 bytes) contain **no county SNAP table**. Their SNAP figures are statewide (§5). The SFY 2023 report (1,238,707 bytes) was downloaded but not read.
- The DFS subpages https://dfs.wyo.gov/about/data-and-reports/wyoming-food-systems-assessment/ and https://dfs.wyo.gov/about/data-and-reports/wyoming-child-care-access-deserts/ (both 200) link food-systems and child care documents on Google Drive. Neither page mentions SNAP. The one-off "2023 Wyoming Foodscape Through a Lens of Food Insecurity" (https://drive.google.com/file/d/1dEoR81lJOJf8B6mpo1CgjuGiyQvmWABU/view) was not opened. It is a single report, not a series.
- DFS site search: the WordPress REST endpoint `https://dfs.wyo.gov/wp-json/wp/v2/search?search=<q>` (200) returned only policy-manual, forms and program pages for "caseload", "snap data" and "statistics". The media endpoint `https://dfs.wyo.gov/wp-json/wp/v2/media?search=<q>` returns **401** `{"code":"itsec_rest_api_access_restricted", … "Access to REST API requests is restricted by Kadence Security settings."}`, so uploaded files cannot be listed that way.
- **The only county SNAP table found (annual, WDH)**: the CSBG allocation charts under `https://health.wyo.gov/wp-content/uploads/<YYYY>/<MM>/`. They were found through a web search, not through a link: the program page https://health.wyo.gov/publichealth/rural/wyoming-community-services-program/ (200) links none of them in its static HTML.
  - FFY2024: https://health.wyo.gov/wp-content/uploads/2023/05/4.24.23_FY24-CSBG-Allocation-Chart.pdf (200, 85,465 bytes)
  - FFY2025: https://health.wyo.gov/wp-content/uploads/2024/05/FY25-CSBG-Allocation-Chart.pdf (200, 83,699 bytes)
  - FFY2026: https://health.wyo.gov/wp-content/uploads/2025/07/7.2.2025_FY26-CSBG-Allocation-Chart-2048x1583.png (200, 173,186 bytes, image only)
  - The Wayback Machine also lists `…/2023/10/4.24.23_FY24-CSBG-Allocation-Chart.pdf` and `…/2024/05/4.24.24-FY25-CSBG-Allocation-Chart.pdf` (not opened), and nothing CSBG-related under `health.wyo.gov/wp-content/uploads/2026/` (CDX query returned `[]`). No FFY2027 chart was found.

## 2. Format

- CSBG charts: a single-page PDF with a clean text layer (FFY2024, FFY2025), or a PNG with no text layer (FFY2026). Each is a landscape spreadsheet printout, one row per county.
- DFS annual reports: PDF on Google Drive. The SFY 2024 report's text layer has no spaces between words ("Timelinessofbenefitsapplication…"); the SFY 2025 report extracts normally.
- No xlsx, csv, dashboard or HTML table of SNAP counts exists on either agency's site, as far as this check found.

## 3. Geography

The CSBG charts have 23 rows, Albany … Weston, one per Wyoming county (Wyoming has 23 counties), plus "TOTAL:". County names map one to one onto Census counties. Footnote: "Note: Funding for Fremont County is to also assist Eastern Shoshone Tribe." DFS lists "Eastern Shoshone" and "Northern Arapaho" offices among its locations (https://dfs.wyo.gov/about/data-and-reports/ sidebar). Whether their SNAP cases are counted under Fremont in the chart is not stated.

## 4. Measures

- FFY2024 chart, SNAP column header (pdfplumber text, words wrapped across lines): "Avg. # of Monthly SNAP Cases", source "WY Dept. Family Services" "(7/2021-6/2022)". The neighbouring columns are "Avg. # of Monthly POWER Cases" and "Number of … POWER & SNAP Applications". The counties sum to the TOTAL row: 13,676.9 against "13,676.8", a rounding difference.
- FFY2025 chart: "Avg. # of Monthly SNAP Cases", "WY Dept. Family Services (7/2022-6/2023)". Fractional averages such as "Albany … 747.42"; the counties sum to 14,574.32 against TOTAL "14,574.3".
- FFY2026 chart (read from the image): the header is "# of SNAP Cases" (no "Avg."), source "WY Dept. Family Services (7/2022-6/2023)", TOTAL "168,296", whole numbers (e.g. Albany 8115).
- "Cases" means SNAP cases, which are households. There is no persons measure and no benefit dollars by county.

## 5. Months

- No monthly county series exists. The CSBG charts give one fiscal-year average per county: SFY 2022 (July 2021 to June 2022) and SFY 2023 (July 2022 to June 2023). The FFY2026 chart repeats the SFY 2023 label (§6).
- July 2025: **absent**. No county figure covers any month from July 2023 on. 2026 months: absent.
- Statewide only, not a panel source: the DFS SFY 2025 Annual Report, Table 5 (PDF page 6), gives SNAP "Average # Served Monthly" of "28,364 individuals" for SFY 2025 (line "SNAP16 35.7% 34.7% 28,364 individuals 83,774 33.9%").

## 6. Hazards

- Fetching: no blocking. dfs.wyo.gov, health.wyo.gov, Google Drive's `uc?export=download` and web.archive.org all returned 200 to the project agent, so no browser agent was needed. The only refusal was the DFS WordPress media API's 401 (Kadence Security).
- **The FFY2026 chart's "# of SNAP Cases" looks like applications.** Its TOTAL, 168,296, equals "Applications Received" for SNAP in SFY 2024 in Table 11 of the SFY 2024 DFS Annual Report (PDF page 12: "SNAP 174,892 15 168,296 14"). Its "# of POWER Cases" TOTAL, 5,744, equals the POWER figure in the same table ("POWER 5,404 15 5,744 13"). So the column is probably SFY 2024 application counts under a stale "7/2022-6/2023" label. This is inferred from the matching totals and not confirmed with WDH.
- The same SFY 2024 figures appear differently in the SFY 2025 report's Table 17 ("SNAP 36,272 15 34,450 14 34,791 18"), which suggests the series was redefined between reports. That does not affect this note beyond the point above.
- The CSBG charts are an allocation formula input published by WDH, not a DFS statistical release. Periods lag the grant year by two to three years, and there is no regular file naming (`4.24.23_FY24-…`, `FY25-…`, `7.2.2025_FY26-…-2048x1583.png`).
- Wayback: `dfs.wyo.gov/wp-content/uploads/` (CDX prefix, 1,257 captured URLs) holds no SNAP, caseload or statistics files, only ERAP location lists and HAF annual reports among the documents. A domain-wide `dfs.wyo.gov` filter on "aseload|tatist" found only the child care statistics page. The old Google Sites host `dfsweb.wyo.gov` (192,056 captured URLs; it now 302-redirects to https://dfs.wyo.gov) had SNAP forms, income tables, news posts and a `home/about-us/publications` page of annual reports and field-office reviews, but no caseload or statistics page.
- A SNAP county count was not requested from DFS. Wyoming's public records route is https://dfs.wyo.gov/about/public-record-request/ (linked from DFS pages, not opened).

## 7. Download check

`FY25-CSBG-Allocation-Chart.pdf` (83,699 bytes, 1 page), downloaded with curl and the project agent from https://health.wyo.gov/wp-content/uploads/2024/05/FY25-CSBG-Allocation-Chart.pdf. pdfplumber text begins "Total Wyoming CSBG Allocation: $ 3,729,536.00", "Total WY Eligible Entity Allocation: $ 3,356,582.40", "FFY2025 CSBG Allocations", "Federal Award Notice: 2401WYCOSR, April 29,2024". The header words are wrapped across several lines, among them "Sources: Research Service Services Services" and "(12.2020) Services (CY 2023) Financing (CY2023) (7/2022-6/2023)". Data lines: "Albany 6731 11% 331 4.7% 559 6.5% 4,203 4.3% 19.75 4.4% 747.42 5.1% 137.58 4.6% 5.8% 5.80% $194,720" and "Natrona 8517 14% 1,307 18.7% 1,253 14.7% 15,670 16.1% 99.83 22.2% 2,959.58 20.3% 618.17 20.9% 18.1% 18.08% $606,878". The total line is "TOTAL: 62,076 100% 6,992 100% 8,540 100% 97,269 100% 450.3 100% 14,574.3 100% 2,959.1 100% 100% 100% $3,356,582". In each row the sixth bare number (after dropping % tokens) is the average monthly SNAP cases.

## Parser brief

No parser recommended: there is no monthly county series. If a county
cross-section is ever wanted for context, the CSBG charts give SFY 2022 and
SFY 2023 average monthly SNAP cases for 23 counties. Take the sixth non-%
number per row, check the sum against the TOTAL row, and leave out the FFY2026
image, whose SNAP column is probably applications (§6). Getting monthly county
counts for 2023 to 2026 would take a public records request to DFS.
