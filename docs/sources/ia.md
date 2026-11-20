# Iowa (ia) — source verification

Checked 2026-10-15 UTC.

Iowa HHS publishes monthly SNAP households, recipients and allotments for
each of the 99 counties as one machine-readable table on the state's open
data hub. It runs from January 2011 to August 2026 with no missing month, is
keyed by five-digit county FIPS, and was last updated 2026-10-09. The same
county figures appear in HHS's monthly F-1 PDF report. Status: `confirmed`.

## 1. Index and file discovery

- **Landing page**: https://data.iowa.gov/catalog/dataset/956 ("Iowa Food Assistance Program Statistics by Month and County", 200, project agent, 124,930 bytes). It says: Publishing Agency "Department of Health and Human Services / Division of Community Access and Eligibility / Financial, Food and Works Support"; "Update Frequency Monthly"; "Coverage Start Date January 01, 2011 End Date August 01, 2026"; "Created August 26, 2025"; "Data Last Updated October 09, 2026, 07:51 PM"; "Rows 18728"; licence CC BY. It was found through the data.gov mirror https://catalog.data.gov/dataset/iowa-food-assistance-program-statistics-by-month-and-county, which lists the two downloads below.
- **Downloads** (stable URLs keyed by dataset id 956, on the hub's back end):
  - CSV: https://idh-be.iowa.gov/api/v1/datasets/956/rows.csv. It returns 200 with `content-type: application/zip` and `content-disposition: attachment; filename=iowa_food_assistance_program_statistics_by_month_and_county_956_rows.zip`: **a zip holding one CSV**, not a bare CSV.
  - JSON: https://idh-be.iowa.gov/api/v1/datasets/956/rows.json (200, also `application/zip`, 4,656,928 bytes; not unpacked).
  - Columns: https://idh-be.iowa.gov/api/v1/datasets/956/columns.json. It 303-redirects to a signed `storage.googleapis.com/iowa-datahub-prod/...` URL (`X-Goog-Expires=21599`) and returns the column list (411 bytes).
  - Metadata: https://idh-be.iowa.gov/api/v1/datasets/956/ (the URL without the trailing slash 301-redirects to it) returns JSON with `"lastUpdated": "2026-10-09T14:51:17.840038-05:00"`, `"latestDataCoverageDate": "2026-08-01T00:00:00-05:00"`, `"earliestDataCoverageDate": "2011-01-01T00:00:00-06:00"`, `"numRows": 18728`, `"updateFrequency": "Monthly"`, `"suppressionThreshold": null`, `"connectorType": "google_drive"`, `"createdAt": "2025-08-26T15:22:51..."`. **Use this for discovery**: poll `latestDataCoverageDate` and `lastUpdated`, then fetch `rows.csv`.
- **Predecessor (dead)**: before the hub moved platforms, the same series was the Socrata dataset `nqiw-f9td` (https://data.iowa.gov/Economic-Supports/Iowa-Food-Assistance-Program-Statistics-by-Month-a/nqiw-f9td). On 2026-10-15 its page, `https://data.iowa.gov/resource/nqiw-f9td.csv` and `https://data.iowa.gov/api/views/nqiw-f9td/rows.csv?accessType=DOWNLOAD` all return 404. Wayback holds it (§5).
- **Second agency source, a PDF**: https://hhs.iowa.gov/about/data-reports/performance-reports (200) has the section "Supplemental Nutrition Assistance Program Report (F-1)", described as "a monthly summary of Supplemental Nutrition Assistance Program participation, Statewide and for each Iowa county". It links monthly items on Iowa Publications Online for 2024, 2025 and 2026 (January to August 2026), for example July 2025 https://publications.iowa.gov/53998/ → https://publications.iowa.gov/53998/1/F1%20-%20Monthly%20Report%20July%202025.pdf and August 2026 https://publications.iowa.gov/57110/ → https://publications.iowa.gov/57110/1/Augf1.pdf. The links mix forms (`/<id>/`, `/id/eprint/<id>`, direct PDFs) and the PDF names are irregular. A month's id can only be found by scraping that page. The page's heading for the 2026/2025/2024 lists reads "Monthly Supplemental Nutrition Assistance Program Statistical Report" but sits over the A-1 (FIP) links. The F-1 links follow the F-1 paragraph.

## 2. Format

- Open data: CSV (in a zip), comma-separated, one row per county and month, long format, with a header row. It has 18,729 lines (18,728 data rows) and is 1,531,745 bytes unzipped. Column types from `columns.json`: `record_id` INTEGER, `report_period_filtering` STRING, `report_period_label` STRING, `report_month` DATE, `fips_county_code` INTEGER, `county_name` STRING, `households` INTEGER, `recipients` INTEGER, `allotments` INTEGER. JSON is the same table.
- F-1: a 9-page PDF (July 2025), a Reporting Services export with a clean pdfplumber text layer. Page 1 is a state summary by case type, page 2 is state fiscal year to date, and pages 4 to 9 are county tables by HHS service area ("Area 0 - DHS", "Area 1 - Western", "Area 2 - Northern", "Area 3 - Eastern", "Area 4 - Cedar Rapids", "Area 5 - Des Moines"). Page 3 holds only the header.

## 3. Geography

- 99 county rows a month, and the 99 `fips_county_code` values equal the 99 Iowa counties in Census 2020 `national_county2020.txt` (`data/raw/census_county_codes/2026-10-02/`, checked with a script). They map one to one, with no county missing and no unit spanning counties. The only name difference is `O Brien` against Census "O'Brien County" (FIPS 19141), so join on FIPS.
- **One extra unit from January 2017**: `county_name` = `DHS`, `fips_county_code` empty, `record_id` `19000YYYYMM`. So there are 99 rows a month from January 2011 to December 2016 and 100 rows from January 2017 to August 2026. In the F-1 PDF it is "Area 0 - DHS" (July 2025: 14 households, 31 recipients, $4,988; participation rate "0.0%"). It is a non-geographic office unit, and the F-1 "State Totals" include it. It is small: 3 to 14 households a month from 2023 on (14 in July 2025, 11 in August 2026).
- The CSV has no state-total row. The state figure is the sum of the 100 rows (§7).

## 4. Measures

- CSV header verbatim: `record_id,report_period_filtering,report_period_label,report_month,fips_county_code,county_name,households,recipients,allotments`.
- `households` = SNAP households; `recipients` = persons; `allotments` = benefit dollars, whole USD. The landing page describes them as "the number of households, recipients and cash assistance provided through the Food Assistance Program". "Food Assistance" is Iowa's name for SNAP.
- The F-1 county table adds a split by case type. Its header is verbatim: "SNAP/FIP SNAP/Medical Assistance SNAP/Hawki SNAP Only Total Participation" / "County Households Recipients Allotment Households Recipients Allotment Households Recipients Allotment Households Recipients Allotment Households Recipients Allotment Rate", with Households, Recipients and Allotment for each case type plus a "Participation Rate" ("the percentage of individuals at or below 160% FPL who are receiving SNAP ... (as counted in the 2020 American Community Survey)"). The case-type categories are defined on the landing page (FA/FIP, FA/Medical Assistance, FA/hawk-i, FA Only, from January 2017). The CSV carries only the totals.

## 5. Months

- Live CSV: **January 2011 to August 2026**, 188 months, **no gaps** (checked with a script), 2023-01 onward included.
- **July 2025 present**: 100 rows; the sum is 132,786 households, 271,708 recipients and $45,467,068. These equal the F-1 July 2025 "State Totals" line exactly.
- **2026 present**: January to August 2026 (sum for August 2026: 123,817 households, 249,734 recipients, $42,090,463). September 2026 had not been published on 2026-10-15. Lag: August's data was loaded 2026-10-09, about six weeks after month end.
- F-1 PDFs linked from HHS: January 2024 to August 2026. Search results showed older F-1s on publications.iowa.gov (for example October 2023, and series notes saying the data begin July 2016), but they were not opened.
- Wayback (CDX `url=data.iowa.gov&matchType=domain&output=json&filter=original:.*nqiw-f9td.*`, 17,723 rows) holds Socrata exports of `nqiw-f9td/rows.csv?accessType=DOWNLOAD` captured from 2016-12-21 to 2026-03-28, among them 20230811042119, 20241210131103, 20250913164015, 20251215113732 and 20260328224220. The 20251215113732 capture (gzip), unpacked: 17,728 data rows, January 2011 to October 2025, with header `Record ID,CY,Month,County Name,Service Area,Households,Recipients,Allotments,Primary County Lat,Primary County Long,Primary County Coordinates`. The live file is not missing anything, so Wayback is not needed for coverage.

## 6. Hazards

- **Fetching**: the project agent got 200 on data.iowa.gov, idh-be.iowa.gov, hhs.iowa.gov and publications.iowa.gov, so the browser agent was not needed. Both hub hosts sit behind Cloudflare (`server: cloudflare`, a `__cf_bm` cookie) but showed no challenge. `https://data.iowa.gov/robots.txt` is `User-Agent: *` with no Disallow.
- **The CSV URL serves a zip.** Unzip it. Do not parse the bytes as CSV.
- **CDN cache**: the `rows.csv` response carries `cache-control: public, max-age=14400` and `cf-cache-status: EXPIRED`. `last-modified` equalled the request time, so the export is regenerated on demand. A fetch within four hours of an update may return the old table. Check the row count and max `report_month` against the metadata `numRows` and `latestDataCoverageDate`.
- **Overwritten in place, whole series in one file.** Each update replaces the full table, with no per-month files, so archive each fetch as a vintage. Revisions: the 20251215 Wayback capture and the live file share 17,728 `record_id`s, and **none differ** in households, recipients or allotments. So there were no revisions of 2011 to October 2025 in about ten months.
- **Platform migration**: the hub moved from Socrata (`nqiw-f9td`) to a new platform, with dataset 956 created 2025-08-26 and the old URLs now 404. The schema changed: `Service Area`, `CY` and lat/long were dropped, and `fips_county_code` and the period labels were added. Another move would break the URLs again.
- **The non-county `DHS` row** (January 2017 on): it has a blank FIPS and must be kept for the state total but not mapped to a county.
- **Count timing differs from FNA.** The landing page says: "Timing of when the report is run also changed starting January 2017. Reports were previously ran on the 1st, but changed to the 17th to better capture Food Assistance households that received benefits for the prior month." Against FNA (`data/raw/fns_state_monthly/2026-10-02/snap-zip-fy69tocurrent-9.zip`, FY23 to FY26, sheet MWRO, Iowa), the 100-row sums run **above FNA in every month from 2023-01 to 2026-06**. Households are 1.0105 (2025-11) to 1.0314 (2024-02) of FNA, and persons 1.0140 (2025-10) to 1.0339 (2024-01). Households are more than 2% off in 30 of 42 months and persons in 37 of 42, so `fns_gap` will be set in most months. In July 2025: households 132,786 against FNA 130,333 (1.0188), persons 271,708 against FNA 265,969 (1.0216). Shifting a month either way does not close the gap: persons against the prior FNA month run 0.984 to 1.036, against the next 1.015 to 1.052. Benefits agree closely, at 0.9913 to 1.0277 of FNA, except July 2023 (1.3634; FNA $31,673,210 against about $42 to 43 million in the months around it) and June 2024 (1.1380; FNA $39,030,553). Both look like FNA-side dips. The cause of the persons and households excess (a count of anyone issued in the month, or the run-date timing) is **not confirmed**.
- **F-1 internal inconsistency**: the July 2025 F-1 page 1 "Total Households 132,777" and "Total Recipients 271,755" differ slightly from the same PDF's page 9 "State Totals" (132,786, 271,708), and page 1 "SNAP/Hawki" recipients read 2,799 against 2,736 on page 9. Allotments agree ($45,467,068). The CSV matches page 9, the county tables. Do not reconcile to page 1.
- **Suppression**: none. The metadata says `"suppressionThreshold": null`, no cell is blank or non-integer, and the smallest county from 2023 on has 128 households. The `DHS` row prints values down to 3 households.
- **Series break** before the window: the household and person categorization and the run date both changed in January 2017. It does not affect 2023 on.

## 7. Download check

`rows.csv` from https://idh-be.iowa.gov/api/v1/datasets/956/rows.csv, via curl with the project agent on 2026-10-15 05:51 UTC into /tmp: a zip of 1,532,031 bytes holding `iowa_food_assistance_program_statistics_by_month_and_county_956_rows.csv` (1,531,745 bytes, 18,729 lines). Lines verbatim:

```
record_id,report_period_filtering,report_period_label,report_month,fips_county_code,county_name,households,recipients,allotments
19001201101,2011-01 (January),January 2011,2011-01-01,19001,Adair,343,731,88162
19001202507,2025-07 (July),July 2025,2025-07-01,19001,Adair,238,478,76345
19153202507,2025-07 (July),July 2025,2025-07-01,19153,Polk,25117,52358,9097945
19141202507,2025-07 (July),July 2025,2025-07-01,19141,O Brien,357,726,115293
19000202507,2025-07 (July),July 2025,2025-07-01,,DHS,14,31,4988
19197202608,2026-08 (August),August 2026,2026-08-01,19197,Wright,362,734,121198
```

Cross-check against the F-1 PDF for July 2025 (https://publications.iowa.gov/53998/1/F1%20-%20Monthly%20Report%20July%202025.pdf, 338,176 bytes, 9 pages, project agent). Page 9 lines:
- "Adair 5 7 $2,225 207 392 $69,259 4 15 $1,543 22 64 $3,318 238 478 $76,345 31.6%"
- "Polk 714 2,218 $545,801 21,919 44,304 $7,937,855 118 582 $52,713 2,366 5,254 $561,576 25,117 52,358 $9,097,945 56.8%"
- "State Totals 3,648 10,121 $2,527,110 116,575 230,494 $40,022,950 566 2,736 $233,310 11,997 28,357 $2,683,698 132,786 271,708 $45,467,068 42.7%"

Page 4 has "DHS 0 0 $0 11 25 $3,999 0 0 $0 3 6 $989 14 31 $4,988 0.0%". The CSV totals equal the F-1 total columns for these rows, and the 100-row CSV sum equals "State Totals".

## Parser brief

1. GET `https://idh-be.iowa.gov/api/v1/datasets/956/` and record `lastUpdated`, `latestDataCoverageDate` and `numRows`. GET `.../956/rows.csv` (a zip) and archive the zip as fetched. Unzip the single member. Refuse unless there is exactly one `.csv` member.
2. Assert the header is exactly `record_id,report_period_filtering,report_period_label,report_month,fips_county_code,county_name,households,recipients,allotments`, the row count equals `numRows`, and max `report_month` equals `latestDataCoverageDate`.
3. Keep `report_month` ≥ 2023-01-01. Per month, expect 99 rows whose `fips_county_code` is in the Census 2020 Iowa list plus exactly one `DHS` row with an empty FIPS. Assert `record_id` == FIPS (or `19000`) + YYYYMM and the labels agree with `report_month`. Join on FIPS, not name (`O Brien`).
4. Measures: `households`, `persons` (from `recipients`) and `benefits_usd` (from `allotments`), all integers. Emit `DHS` as a non-county unit (`ia:dhs`, `county_fips` null). With no state row in the file, the state figure is the 100-row sum.
5. Expect `fns_gap` on persons and households in most months: Iowa's run on the 17th counts 1 to 3.4% above FNA. Benefits should sit within about 1% except for the FNA dips in 2023-07 and 2024-06.
6. Optional: the F-1 PDF's case-type split (SNAP/FIP, SNAP/Medical Assistance, SNAP/Hawki, SNAP Only) and participation rate by county. Not needed for the panel.
