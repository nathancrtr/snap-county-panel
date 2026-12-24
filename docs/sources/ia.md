# Iowa (ia) — source verification

Checked 2026-10-15 UTC; the hub's metadata, landing page and export checked again
2026-12-04 UTC (about 02:35), when the source was first archived. The F-1 report and its
page were not opened again.

Iowa HHS publishes monthly SNAP households, recipients and allotments for
each of the 99 counties as one machine-readable table on the state's open
data hub. It runs from January 2011 to November 2026 with no missing month, is
keyed by five-digit county FIPS, and was last updated 2026-11-21. The same
county figures appear in HHS's monthly F-1 PDF report. Status: `confirmed`.

## In brief

Iowa (the data hub's table, a zip of one CSV; 86 months in the panel, 2019-10 to 2026-11,
of the 191 the file holds from January 2011) runs above FNA in every month compared but
one: persons 1.008 to 1.036 and households 1.004 to 1.031, so persons carry `fns_gap` in 64
of 84 months and households in 44 (July 2025: 271,708 persons and 132,786 households against
FNA 265,969 and 130,333, ratios 1.022 and 1.019). The cause is unconfirmed. The hub's
description says that since January 2017 the report is run on the 17th, not the 1st, "to
better capture Food Assistance households that received benefits for the prior month".
September 2020 is the one month below, and it is FNA-side: FNA has 376,876 persons and
179,417 households, 25 and 18 percent above its own August, back down in October, while
the state's count rises 2 percent (ratios 0.847 and 0.884); cause unconfirmed. It is the
largest one-month rise in FNA's file for that month (persons 1.247 times August's), and
Louisiana's is second (1.179). Both states had a major disaster in August 2020, the derecho
in Iowa and Hurricane Laura in Louisiana, so FNA's figures may count disaster SNAP that the
states' monthly tables leave out. That is a lead and has not been checked; FNA's disaster
SNAP reports for 2020 are the place to look. Benefits run 0.978 to 1.030 of FNA apart from six months in which FNA's figure moves
for one month: September 2020 (0.802), May 2022 (4.463) and June 2022 (1.921), which carry
`fns_benefits_diverge`, and July 2021 (1.108), July 2023 (1.363) and June 2024 (1.138),
inside the guard. In five of them the state's dollars change by less than 1 percent from
the month before; in September 2020 they fall 4.0 percent while FNA's rise 23 percent. FNA
has no figure yet for October and November 2026 (`fns_missing`).

The 100 units are the 99 counties, joined on the Census code the table prints, and
`ia:dhs`, the table's `DHS` row, which has no county code (`county_fips` null, no member
counties): 3 to 19 households a month in the window, 14 in July 2025. The table has no
statewide row and the parser makes none; the July 2025 sum of the 100 rows equals the
F-1 report's "State Totals" (132,786 households, 271,708 recipients, $45,467,068), which
include the DHS row. No row carries a flag of the parser's.

Decisions (2026-12-03):

- **The window starts in October 2019**, the first month of FNA's series in
  `fns_state_monthly`, not January 2023. The archive keeps the whole file back to 2011.
- **`DHS` is `ia:dhs`, a unit with no county**, as Michigan's unassigned cases are.
- **The source is to join the weekly fetch** (decided 2026-12-03; not yet done, since the
  job changes after the pull requests adding states have merged; tracked in
  [#7](https://github.com/nathancrtr/snap-county-panel/issues/7), the issue on sources the
  weekly job does not fetch). So `fetch ia` must store nothing when nothing is new. The hub
  packs the zip anew for every export and its bytes never repeat (section 6), so `fetch ia`
  follows Kentucky's rule: it compares the CSV inside with the CSV in the last zip archived
  and stores the zip, as served, only when they differ. An unchanged table stores nothing
  and logs no line. The metadata JSON is archived only with a zip, logged just before it,
  because the parse reads only the metadata logged with its zip. The JSON has no counters,
  so its bytes change only with the dataset's record (`lastUpdated`, `modifiedAt`, the
  description), and the archive's one copy came back byte for byte five minutes later. An
  edit to the record between two changes of the table is stored with the next table.

There is no `series_break`. The change of run date and categories in January 2017 is before
the window, and `scripts/check_series_continuity.py ia 2020-09 --first 2019-10` puts the
median ratio of persons to FNA at 1.019 over the 11 months before September 2020 and 1.021
over the 12 from it: one FNA-side month, not a shift.

## 1. Index and file discovery

- **Landing page**: https://data.iowa.gov/catalog/dataset/956 ("Iowa Food Assistance Program Statistics by Month and County", 200, project agent, 124,930 bytes). It says: Publishing Agency "Department of Health and Human Services / Division of Community Access and Eligibility / Financial, Food and Works Support"; "Update Frequency Monthly"; "Coverage Start Date January 01, 2011 End Date August 01, 2026"; "Created August 26, 2025"; "Data Last Updated October 09, 2026, 07:51 PM"; "Rows 18728"; licence CC BY. On 2026-12-04 (200, project agent, 125,108 bytes) it said "End Date October 01, 2026", "Data Last Updated November 21, 2026, 09:04 AM" and "Rows 18928"; the time is the metadata's `modifiedAt` in UTC. It was found through the data.gov mirror https://catalog.data.gov/dataset/iowa-food-assistance-program-statistics-by-month-and-county, which lists the two downloads below.
- **Downloads** (stable URLs keyed by dataset id 956, on the hub's back end):
  - CSV: https://idh-be.iowa.gov/api/v1/datasets/956/rows.csv. It returns 200 with `content-type: application/zip` and `content-disposition: attachment; filename=iowa_food_assistance_program_statistics_by_month_and_county_956_rows.zip`: **a zip holding one CSV**, not a bare CSV.
  - JSON: https://idh-be.iowa.gov/api/v1/datasets/956/rows.json (200, also `application/zip`, 4,656,928 bytes; not unpacked).
  - Columns: https://idh-be.iowa.gov/api/v1/datasets/956/columns.json. It 303-redirects to a signed `storage.googleapis.com/iowa-datahub-prod/...` URL (`X-Goog-Expires=21599`) and returns the column list (411 bytes).
  - Metadata: https://idh-be.iowa.gov/api/v1/datasets/956/ (the URL without the trailing slash 301-redirects to it) returns JSON with `"lastUpdated": "2026-10-09T14:51:17.840038-05:00"`, `"latestDataCoverageDate": "2026-08-01T00:00:00-05:00"`, `"earliestDataCoverageDate": "2011-01-01T00:00:00-06:00"`, `"numRows": 18728`, `"updateFrequency": "Monthly"`, `"suppressionThreshold": null`, `"connectorType": "google_drive"`, `"createdAt": "2025-08-26T15:22:51..."`. The fields sit under one top-level key, `data`, with the dataset's `"id": 956`. On 2026-12-04 (3,241 bytes, the same bytes on two requests a minute apart): `"lastUpdated": "2026-11-21T03:03:50.620996-06:00"`, `"modifiedAt": "2026-11-21T03:04:37.676618-06:00"`, `"latestDataCoverageDate": "2026-10-01T00:00:00-05:00"`, `"numRows": 18928`, the rest unchanged. **Use this for discovery**: poll `latestDataCoverageDate` and `lastUpdated`, then fetch `rows.csv`.
- **Predecessor (dead)**: before the hub moved platforms, the same series was the Socrata dataset `nqiw-f9td` (https://data.iowa.gov/Economic-Supports/Iowa-Food-Assistance-Program-Statistics-by-Month-a/nqiw-f9td). On 2026-10-15 its page, `https://data.iowa.gov/resource/nqiw-f9td.csv` and `https://data.iowa.gov/api/views/nqiw-f9td/rows.csv?accessType=DOWNLOAD` all return 404. Wayback holds it (§5).
- **Second agency source, a PDF**: https://hhs.iowa.gov/about/data-reports/performance-reports (200) has the section "Supplemental Nutrition Assistance Program Report (F-1)", described as "a monthly summary of Supplemental Nutrition Assistance Program participation, Statewide and for each Iowa county". It links monthly items on Iowa Publications Online for 2024, 2025 and 2026 (January to August 2026), for example July 2025 https://publications.iowa.gov/53998/ → https://publications.iowa.gov/53998/1/F1%20-%20Monthly%20Report%20July%202025.pdf and August 2026 https://publications.iowa.gov/57110/ → https://publications.iowa.gov/57110/1/Augf1.pdf. The links mix forms (`/<id>/`, `/id/eprint/<id>`, direct PDFs) and the PDF names are irregular. A month's id can only be found by scraping that page. The page's heading for the 2026/2025/2024 lists reads "Monthly Supplemental Nutrition Assistance Program Statistical Report" but sits over the A-1 (FIP) links. The F-1 links follow the F-1 paragraph.

## 2. Format

- Open data: CSV (in a zip), comma-separated, one row per county and month, long format, with a header row. It had 18,729 lines (18,728 data rows) and was 1,531,745 bytes unzipped on 2026-10-15; 18,929 lines and 1,548,775 bytes on 2026-12-04, with September and October 2026 added. Rows are sorted by month and, within a month, by code, the `DHS` row first; no field is quoted and lines end in a bare newline. The zip holds the CSV uncompressed. Column types from `columns.json`: `record_id` INTEGER, `report_period_filtering` STRING, `report_period_label` STRING, `report_month` DATE, `fips_county_code` INTEGER, `county_name` STRING, `households` INTEGER, `recipients` INTEGER, `allotments` INTEGER. JSON is the same table.
- F-1: a 9-page PDF (July 2025), a Reporting Services export with a clean pdfplumber text layer. Page 1 is a state summary by case type, page 2 is state fiscal year to date, and pages 4 to 9 are county tables by HHS service area ("Area 0 - DHS", "Area 1 - Western", "Area 2 - Northern", "Area 3 - Eastern", "Area 4 - Cedar Rapids", "Area 5 - Des Moines"). Page 3 holds only the header.

## 3. Geography

- 99 county rows a month, and the 99 `fips_county_code` values equal the 99 Iowa counties in Census 2020 `national_county2020.txt` (`data/raw/census_county_codes/2026-10-02/`, checked with a script). They map one to one, with no county missing and no unit spanning counties. The only name difference is `O Brien` against Census "O'Brien County" (FIPS 19141), so join on FIPS. The unit takes the Census name, O'Brien, and the parser accepts either spelling for that code and no other.
- **One extra unit from January 2017**: `county_name` = `DHS`, `fips_county_code` empty, `record_id` `19000YYYYMM`. So there are 99 rows a month from January 2011 to December 2016 and 100 rows from January 2017 to October 2026. In the F-1 PDF it is "Area 0 - DHS" (July 2025: 14 households, 31 recipients, $4,988; participation rate "0.0%"). It is a non-geographic office unit, and the F-1 "State Totals" include it. It is small: 3 to 19 households a month from October 2019 on (19 in September 2020 and July 2024, 14 in July 2025, 12 in October 2026). An earlier version of this note said 3 to 14 from 2023 on, a miscount: the December 2025 Wayback copy (section 6) already has 15 to 19 from March to November 2024.
- The CSV has no state-total row. The state figure is the sum of the 100 rows (§7).

## 4. Measures

- CSV header verbatim: `record_id,report_period_filtering,report_period_label,report_month,fips_county_code,county_name,households,recipients,allotments`.
- `households` = SNAP households; `recipients` = persons; `allotments` = benefit dollars, whole USD. The landing page describes them as "the number of households, recipients and cash assistance provided through the Food Assistance Program". "Food Assistance" is Iowa's name for SNAP.
- The F-1 county table adds a split by case type. Its header is verbatim: "SNAP/FIP SNAP/Medical Assistance SNAP/Hawki SNAP Only Total Participation" / "County Households Recipients Allotment Households Recipients Allotment Households Recipients Allotment Households Recipients Allotment Households Recipients Allotment Rate", with Households, Recipients and Allotment for each case type plus a "Participation Rate" ("the percentage of individuals at or below 160% FPL who are receiving SNAP ... (as counted in the 2020 American Community Survey)"). The case-type categories are defined on the landing page (FA/FIP, FA/Medical Assistance, FA/hawk-i, FA Only, from January 2017). The CSV carries only the totals.

## 5. Months

- Live CSV: **January 2011 to October 2026**, 190 months on 2026-12-04 (188, to August 2026, on 2026-10-15), **no gaps** (checked with a script; the parser refuses a missing month from October 2019 on).
- **July 2025 present**: 100 rows; the sum is 132,786 households, 271,708 recipients and $45,467,068. These equal the F-1 July 2025 "State Totals" line exactly.
- **2026 present**: January to August 2026 (sum for August 2026: 123,817 households, 249,734 recipients, $42,090,463). September 2026 had not been published on 2026-10-15. Lag: August's data was loaded 2026-10-09, about six weeks after month end. September and October 2026 were both there on 2026-12-04 (sums 123,815 households, 249,433 recipients, $41,802,357 and 123,751, 248,593, $43,519,216), the table last updated 2026-11-21, three weeks after October's end.
- F-1 PDFs linked from HHS: January 2024 to August 2026. Search results showed older F-1s on publications.iowa.gov (for example October 2023, and series notes saying the data begin July 2016), but they were not opened.
- Wayback (CDX `url=data.iowa.gov&matchType=domain&output=json&filter=original:.*nqiw-f9td.*`, 17,723 rows) holds Socrata exports of `nqiw-f9td/rows.csv?accessType=DOWNLOAD` captured from 2016-12-21 to 2026-03-28, among them 20230811042119, 20241210131103, 20250913164015, 20251215113732 and 20260328224220. The 20251215113732 capture (gzip), unpacked: 17,728 data rows, January 2011 to October 2025, with header `Record ID,CY,Month,County Name,Service Area,Households,Recipients,Allotments,Primary County Lat,Primary County Long,Primary County Coordinates`. The live file is not missing anything, so Wayback is not needed for coverage.

## 6. Hazards

- **Fetching**: the project agent got 200 on data.iowa.gov, idh-be.iowa.gov, hhs.iowa.gov and publications.iowa.gov, so the browser agent was not needed. Both hub hosts sit behind Cloudflare (`server: cloudflare`, a `__cf_bm` cookie) but showed no challenge. `https://data.iowa.gov/robots.txt` is `User-Agent: *` with no Disallow.
- **The CSV URL serves a zip.** Unzip it. Do not parse the bytes as CSV.
- **CDN cache**: the `rows.csv` response carries `cache-control: public, max-age=14400` and `cf-cache-status: EXPIRED`. `last-modified` equalled the request time, so the export is regenerated on demand. A fetch within four hours of an update may return the old table. Check the row count and max `report_month` against the metadata `numRows` and `latestDataCoverageDate`; `fetch ia` does, and when they disagree it refuses the export and stores nothing: it stops with an error rather than skip the run quietly (decided 2026-12-04). On 2026-12-04 the first request was answered from the cache (`cf-cache-status: HIT`).
- **The zip's bytes change with every export.** On 2026-12-04 the cached export and one made four minutes later (a request with a query string, `cf-cache-status: MISS`) were both 1,549,061 bytes and differed in four: the entry's time of day in the zip's two headers (20:29 and 20:33, six hours behind the responses' `date`, 02:33 GMT). The CSV inside was the same, sha256 `69dc6059…f56b2c31`. So the zip's hash says nothing about whether the table changed, and the archiver's dedupe, which compares bytes, would store a copy on every run. `fetch ia` compares the CSV inside with the CSV in the last archived zip and stores the zip, as served, only when they differ.
- **Overwritten in place, whole series in one file.** Each update replaces the full table, with no per-month files, so archive each fetch as a vintage. Revisions: the 20251215 Wayback capture and the live file share 17,728 `record_id`s, and **none differ** in households, recipients or allotments. So there were no revisions of 2011 to October 2025 in about ten months. The same holds on 2026-12-04: the capture and the archived file share 17,728 `record_id`s and none differ, twelve months on.
- **Platform migration**: the hub moved from Socrata (`nqiw-f9td`) to a new platform, with dataset 956 created 2025-08-26 and the old URLs now 404. The schema changed: `Service Area`, `CY` and lat/long were dropped, and `fips_county_code` and the period labels were added. Another move would break the URLs again.
- **The non-county `DHS` row** (January 2017 on): it has a blank FIPS and must be kept for the state total but not mapped to a county.
- **Count timing differs from FNA.** The landing page says: "Timing of when the report is run also changed starting January 2017. Reports were previously ran on the 1st, but changed to the 17th to better capture Food Assistance households that received benefits for the prior month." Against FNA (`fns_state_monthly` as archived 2026-12-03, Iowa to August 2026; an earlier version of this note used the file archived 2026-10-02, to June 2026), the 100-row sums run **above FNA in every month from 2019-10 to 2026-08 but September 2020**. Leaving that month out, households are 1.0041 (2020-05) to 1.0314 (2024-02) of FNA and persons 1.0084 (2020-05) to 1.0359 (2020-03). Households are more than 2% off in 43 of 83 months and persons in 63 (from 2023-01: 32 and 39 of 44), so `fns_gap` is set in most months. In July 2025: households 132,786 against FNA 130,333 (1.0188), persons 271,708 against FNA 265,969 (1.0216). Shifting a month either way does not close the gap: from 2023-01, persons against the prior FNA month run 0.984 to 1.036, against the next 1.015 to 1.052. The cause of the persons and households excess (a count of anyone issued in the month, or the run-date timing) is **not confirmed**.
- **September 2020 is FNA-side.** FNA's Iowa figures that month are 179,417 households, 376,876 persons and $68,476,080, between 152,280, 302,232 and $55,519,060 in August and 150,996, 303,379 and $57,291,505 in October. The state's table has 158,679, 319,210 and $54,919,700, up 1.8 and 2.1 percent on August in households and persons and down 4.0 percent in dollars (from $57,204,301), while FNA's dollars rise 23 percent. The ratios are 0.884, 0.847 and 0.802. What FNA counted that month and the state did not is **not confirmed** and was not looked into. In the state's own table the counties' changes from August to September 2020 are more uneven than in almost any other pair of months in the window: the widest of 84 on households, the fourth widest on persons (`scripts/check_series_continuity.py ia 2020-09 --first 2019-10`).
- **Benefits.** The state's allotments are 0.9784 (2020-10) to 1.0304 (2020-08) of FNA's cost in 77 of 83 months. The other six: September 2020 above; May 2022 (4.4628; FNA $8,838,214 against the state's $39,442,782) and June 2022 (1.9206; FNA $20,478,060), July 2021 (1.1077; FNA $57,939,399), July 2023 (1.3634; FNA $31,673,210 against about $42 to 43 million in the months around it) and June 2024 (1.1380; FNA $39,030,553). All five look like FNA-side dips: the state's dollars are level across each. The allotments column steps from $31,977,438 in March 2020 to $56,786,878 in April 2020 and from $69,032,508 in March 2022 to $39,456,546 in April 2022, and FNA's cost steps with it (ratios 1.0005, 1.0083, 0.9977, 0.9931), so whatever was added to benefits between those months is in both.
- **F-1 internal inconsistency**: the July 2025 F-1 page 1 "Total Households 132,777" and "Total Recipients 271,755" differ slightly from the same PDF's page 9 "State Totals" (132,786, 271,708), and page 1 "SNAP/Hawki" recipients read 2,799 against 2,736 on page 9. Allotments agree ($45,467,068). The CSV matches page 9, the county tables. Do not reconcile to page 1.
- **Suppression**: none. The metadata says `"suppressionThreshold": null`, no cell is blank, zero or non-integer, and the smallest county from October 2019 on has 128 households (Adams, January 2025). The `DHS` row prints values down to 3 households.
- **Series break** before the window: the household and person categorization and the run date both changed in January 2017. It does not affect October 2019 on.
- **Which copy is read.** `parse ia` reads the newest archived copy of the table for every month, so a restated month carries the restated figures.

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

Archived 2026-12-04 by `snap-panel fetch ia`: `data/raw/ia/2026-12-04/iowa_food_assistance_program_statistics_by_month_and_county_956_rows.zip` (1,549,061 bytes, sha256 `50772032…4aec4779`, holding the CSV of 1,548,775 bytes and 18,929 lines) and `956.meta.json` (3,241 bytes). Every line quoted above is in it unchanged, except that the last line is now `19197202610,2026-10 (October),October 2026,2026-10-01,19197,Wright,363,723,125045`. A second run a few minutes later stored nothing; it logged the metadata as unchanged, which `fetch ia` no longer does when the table is unchanged.

## Parser brief

1. GET `https://idh-be.iowa.gov/api/v1/datasets/956/` and record `lastUpdated`, `latestDataCoverageDate` and `numRows`. GET `.../956/rows.csv` (a zip) and archive the metadata and the zip as fetched, when the CSV in the zip differs from the CSV in the last zip archived (section 6). Unzip the single member. Refuse unless there is exactly one `.csv` member.
2. Assert the header is exactly `record_id,report_period_filtering,report_period_label,report_month,fips_county_code,county_name,households,recipients,allotments`, the row count equals `numRows`, and the first and last `report_month` equal `earliestDataCoverageDate` and `latestDataCoverageDate`.
3. Keep `report_month` ≥ 2019-10-01 (decided 2026-12-03; the brief first said 2023-01-01). Per month, expect 99 rows whose `fips_county_code` is in the Census 2020 Iowa list plus exactly one `DHS` row with an empty FIPS. Assert `record_id` == FIPS (or `19000`) + YYYYMM and the labels agree with `report_month`. Join on FIPS, not name (`O Brien`), and name the unit O'Brien, as Census does.
4. Measures: `households`, `persons` (from `recipients`) and `benefits_usd` (from `allotments`), all integers. Emit `DHS` as a non-county unit (`ia:dhs`, `county_fips` null). With no state row in the file, the state figure is the 100-row sum.
5. Expect `fns_gap` on persons and households in most months: Iowa's count runs 0.4 to 3.6% above FNA. Benefits should sit within about 3% except in the six months section 6 names.
6. Optional: the F-1 PDF's case-type split (SNAP/FIP, SNAP/Medical Assistance, SNAP/Hawki, SNAP Only) and participation rate by county. Not needed for the panel.
