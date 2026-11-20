# Oklahoma (ok) — source verification

Checked 2026-10-15 UTC.

**Result: `annual_only`.** Oklahoma Human Services (OKDHS) publishes SNAP cases and persons by county only once a year, as Table 3 of its annual report statistical tables, covering the state fiscal year (July to June). The values are fiscal-year totals and monthly averages, not one row per month. No monthly county series was found: no report, no dashboard and no open-data set, on the live site or in the Wayback Machine. The latest table is SFY 2025 (July 2024 to June 2025). It ends the month before the July 2025 baseline. No table covering any month from July 2025 onward is online.

## 1. Index and file discovery

- Landing page: https://oklahoma.gov/okdhs/about-us/ar26/stats.html (page title "Statistical Tables", heading "2025 Statistical Tables"), linked from https://oklahoma.gov/okdhs/library.html. It links 16 xlsx tables. The SNAP one is labelled "SNAP (food benefits)": https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-document-library/excel/T3_SFY25.xlsx .
- Earlier years are reached from https://oklahoma.gov/okdhs/about-us/annual-reports-archive.html, which links https://oklahoma.gov/okdhs/about-us/ar24/stats.html ("2024 Statistical Tables", links `T3_SFY24.xlsx`) and https://oklahoma.gov/okdhs/about-us/ar/stats.html ("2023 Statistical Tables", links `T3_SFY23.xlsx`). It also links HTML table pages for older years (`/okdhs/library/rpts/s15-okdhsannualreport-tables.html` … `s22-dhsannualreport-tables.html`, not opened).
- Pattern: `https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-document-library/excel/T3_<SFYyy>.xlsx`. The case varies: `T3_SFY25`, `T3_SFY24`, `T3_SFY23` and `T3_SFY22` returned 200, as did lowercase `T3_sfy21`. `T3_SFY26` and `T3_sfy26` returned 404 on 2026-10-15. Other tables have irregular names (`T2_%20SFY25.xlsx`, with an encoded space). To find the files, scrape the stats page rather than guess the names.
- Other places checked, none holding a monthly county series:
  - The OKDHS report library (https://oklahoma.gov/okdhs/searchcenter/okdhsreportresults.html) is driven by https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-report-library/okdhs-report-library-data/report-table-main.csv (12,467 bytes, 62 lines). Every entry in it is a child abuse and neglect statistics report.
  - The SNAP program page https://oklahoma.gov/okdhs/applyforservices/snap.html links only forms and policy pages.
  - The open-data portal's CKAN search `https://data.ok.gov/api/3/action/package_search?q=SNAP&rows=50` returned 1 result, a purchase-card data set (`purchase-card-pcard-fiscal-year-2019`).
  - Web searches turned up only these annual tables, the SFY 2011 to 2013 county factsheets (`/okdhs/library/rpts/arfactsheetoprsfy13-<county>.html`, not opened), and news stories that cite USDA statewide figures.

## 2. Format

One xlsx per state fiscal year, one sheet (`T3`), 83 non-empty rows, values in columns A to E (`max_column` 7). The values are stored numbers. Monthly averages are unrounded floats (e.g. `2473.6666666666665`). No PDF, no CSV, no monthly file.

## 3. Geography

77 county rows (Adair … Woodward), alphabetical, plus a `State Total` row first. Oklahoma has 77 counties, so the units should map one to one onto Census counties; they were not checked against the Census list. The footnote reads "Data is based on county of residence." In both SFY 2024 and SFY 2025, the 77 county monthly averages sum exactly to `State Total` (SFY 2025: cases 340,442.75 and persons 700,880.08; SFY 2024: 333,092.58 and 686,277.33).

## 4. Measures

Title rows (verbatim): "Table 3" / "SNAP (Food Stamp) Program" / "Cases and Persons by County, FY 2025". Header: `County | Unduplicated Cases | Unduplicated Persons | Monthly Average Cases | Monthly Average Persons`.

- Cases are households.
- The two "Unduplicated" columns count everyone who received SNAP at any point in the year, so they are not monthly measures.
- "Monthly Average" is the 12-month mean.
- No benefit dollars.

The SFY 2024 file has the identical header.

## 5. Months

- No monthly data. Each file covers one state fiscal year. "FY 2025" is taken to be OKDHS's state fiscal year, July 2024 to June 2025, because the page and file names say SFY. The table itself does not state the months.
- SFY 2021 through SFY 2025 are live (Last-Modified headers: `T3_sfy21` 2021-11-04, `T3_SFY22` 2023-10-04, `T3_SFY23` 2023-10-17, `T3_SFY24` 2024-10-30, `T3_SFY25` 2025-09-17). The Wayback CDX for `oklahoma.gov/content/dam/ok/en/okdhs/documents/` (3,394 URLs) also holds `T3_sfy20.xlsx`.
- July 2025: not present as a month. It falls in SFY 2026 (July 2025 to June 2026). No SFY 2026 table was online on 2026-10-15, although SFY 2025 was posted in mid-September 2025.
- 2026 months: none.

## 6. Hazards

- No fetch blocking. Every request returned 200 or a clean 404 with the project user agent (server `Apache`), so the browser agent was not needed.
- The format is annual only, which rules it out for the monthly panel. At best, a future `T3_SFY26.xlsx` would give one July 2025 to June 2026 average per county. That is not the July 2025 baseline and not monthly.
- The landing page moves each year (`ar` → `ar24` → `ar26`), and the "2025 Statistical Tables" sit under `ar26`. The page was last modified 2026-03-31 according to its embedded data layer.
- "Monthly Average Persons" is a fiscal-year mean of OKDHS counts, not a reconstruction of FNA's monthly figures. No comparison with FNA was made.
- No suppression: small counties carry real values (Cimarron 107.17 monthly average cases in SFY 2025).
- Wayback (CDX, `matchType=prefix`, `collapse=urlkey`) shows no monthly county series:
  - `okdhs.org/library/rpts/`: 2,934 URLs, the old SharePoint report library. It holds annual reports and county factsheets, and nothing monthly for SNAP.
  - `oklahoma.gov/okdhs/library/rpts/`: 1,165 URLs, with no monthly or SNAP caseload report among them.
  - `oklahoma.gov/content/dam/ok/en/okdhs/documents/`: 3,394 URLs. Its SNAP files are `T3_sfy20` … `T3_SFY24` and SNAP plans (ME review, E&T, SNAP-Ed, D-SNAP, outreach). It has no monthly SNAP report. (The `CCS by County Master - 7-2025.xls` there is child care.)
- Not a source: a third-party Datawrapper map, "Where Food Stamp Recipients Live in Oklahoma" (https://datawrapper.dwcdn.net/FxGZl/7/, byline Ari Fife, source "Oklahoma Department of Human Services, U.S. Census Bureau"). It maps recipients by ZIP code. The search result described it as a January 2023 snapshot; the date was not confirmed from the page. It is a one-off, and ZIP codes are not counties.
- Statewide monthly: no OKDHS-published statewide monthly SNAP figure independent of FNA was found. The press coverage found (KGOU, OKCFox, OCPA) cites USDA.

## 7. Download check

`T3_SFY25.xlsx` (22,035 bytes, `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`) via curl with the project agent, read with openpyxl. The rows print as follows:

```
('Table 3', None, None, None, None, None, None)
('SNAP (Food Stamp) Program', None, None, None, None, None, None)
('Cases and Persons by County, FY 2025', None, None, None, None, None, None)
('County', 'Unduplicated Cases', 'Unduplicated Persons', 'Monthly Average Cases', 'Monthly Average Persons', None, None)
('State Total', 452556, 925558, 340442.74999999994, 700880.0833333331, None, None)
('Adair', 3219, 7610, 2473.6666666666665, 5801, None, None)
('Tulsa', 76835, 155106, 57890.083333333336, 118841.41666666667, None, None)
('Woodward', 1883, 4012, 1343, 2896.4166666666665, None, None)
('Data is based on county of residence.', None, None, None, None, None, None)
```

`T3_SFY24.xlsx` (22,019 bytes) has the same layout, titled "Cases and Persons by County, FY 2024", with `State Total` 457297 / 934156 / 333092.58… / 686277.33….

## Parser brief

No monthly panel parser is possible from published data. If annual county averages are wanted as context, for example the SFY 2024 and SFY 2025 pre-period levels:

1. Scrape `https://oklahoma.gov/okdhs/about-us/<ar|ar24|ar26|…>/stats.html` for the link labelled "SNAP (food benefits)". Do not guess the file name, because the case varies.
2. Assert the title row matches `Cases and Persons by County, FY (\d{4})` and the header row matches the five names in §4.
3. Read 77 county rows plus `State Total`. Assert the county sums equal `State Total` on all four columns, and stop at the footnote.
4. Measures: `households_monthly_avg_sfy`, `persons_monthly_avg_sfy`, `households_unduplicated_sfy`, `persons_unduplicated_sfy`, all keyed to a fiscal year, not a month.

The route to monthly county counts from July 2025 is a records request to OKDHS (Adult and Family Services / data office); none has been tried.
