# Pennsylvania (pa) — source verification

Checked 2026-10-13.

## In brief

Pennsylvania (data.pa.gov, 47 months, 2023-01 to 2026-11) has persons and benefits only, no
households. Persons run 0.3 to 2.2% above FNA; nine months to January 2024 carry `fns_gap`
and every month since is within 1.9% (July 2025: 1,956,135 against FNA 1,937,908, ratio
1.009). The dataset describes its count as "Persons enrolled" and its column as persons "deemed eligible"; the cause of the excess is unknown.
January 2024 dollars in the open data are $165 million against about $365 million in DHS's
own workbook and FNA, so that month's `benefits_usd` is null with `source_defect` (decided
2026-10-13); the parser raises on any other month below half the one before. DHS's monthly listserv workbook prints correct county dollars for January 2024 ($367,347,919.94 statewide in the October 2026 attachment, opened 2026-12-04); the panel does not take them. Other benefits
months run 0.995 to 1.034 of FNA, apart from January and February 2023 (the last two
months of emergency allotments; cause not shown) and July 2023 and May 2024 (FNA-side dips), none outside the guard. The counties
sum to the Statewide row exactly.

## 1. Index and file discovery

- The inventory's URL (https://www.porh.psu.edu/need-data-on-medicaid-and-snap/, a Penn State Office of Rural Health post dated April 14, 2025) is a pointer. Its "PA Department of Human Services Dashboard" link is an Outlook safelink wrapping a Constant Contact redirect, which resolves to https://www.pa.gov/agencies/dhs/resources/data-reports ("Data Dashboards & Reports"). The post's "interactive map by county and age group" fits the data-reports page itself. It has SNAP enrollment by county and prints SNAP enrollment under 21, 21 to 59 and 60 and older by congressional and state legislative district ("Data as of August 2026" in the Wayback captures of 2026-10-04 and 2026-10-16). The DHS Services Map (https://www.pa.gov/agencies/dhs/resources/data-reports/dhs-services-map) shows one month, January 2021, and its only age split is Medicaid adults (21 and older) against children. DHS publishes no SNAP age group by county. The three groups are by district, on the page and in the December 2024 workbook it links, and the listserv attachments print statewide adults and children by month.
- **The source: data.pa.gov dataset `kd9x-cq7y`**, "Supplemental Nutrition Assistance Program Individuals And Dollars 2004 - Current Monthly County & Statewide Human Services". Landing page https://data.pa.gov/d/kd9x-cq7y (redirects to https://data.pa.gov/Human-Services/Supplemental-Nutrition-Assistance-Program-Individu/kd9x-cq7y). Attribution "Department of Human Services", update frequency "Monthly", licence Public Domain. Found through the Socrata catalog (https://api.us.socrata.com/api/catalog/v1?domains=data.pa.gov&q=SNAP), which returns it as the only SNAP dataset on the domain; the DHS data-reports page links data.pa.gov only for the Medicaid twin (`2ght-hfn9`).
- URLs: full CSV export `https://data.pa.gov/api/v3/views/kd9x-cq7y/export.csv` (from 2026-12-03; until then `https://data.pa.gov/api/views/kd9x-cq7y/rows.csv?accessType=DOWNLOAD`, which the portal's vendor deprecated on 2026-10-07, removes on 2026-12-16 and answered 410 on 2026-12-03; the new export has the same header and rows, every field quoted, with counts grouped in threes, "7,997", and dollars with a "$", "$1,330,807", both of which the parser reads, refusing any other shape and a "$" on a count); metadata `https://data.pa.gov/api/views/kd9x-cq7y.json`; SODA API `https://data.pa.gov/resource/kd9x-cq7y.json` (or `.csv`) with `$where`/`$limit`. One dataset holds every month; it is rewritten in place (metadata `rowsUpdatedAt` 2026-09-18 19:31 UTC, matching the CSV's `Last-Modified: Fri, 18 Sep 2026 19:31:14 GMT`; created 2017-08-02).
- Two DHS files on the same data-reports page, both checked:
  - "Historical Medicaid, SNAP, and TANF data": https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/resources/data-dashboards-reports/ma-tanf-ga-snap-historical-data.xlsx (905,879 bytes, `Last-Modified: Thu, 16 Jan 2025`). County by month, January 2004 to December 2024, and the only place **households** appear (sheet `SNAP Budgets-HistorybyCounty`). Frozen since January 2025.
  - "DHS Enrollment and Services Overview Report (by month) — August 2026": https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/about/documents/2026-08-august-dhs-monthly-data-report.pdf (708,472 bytes, 20 pages, title "Monthly Data Report | August 2026"). This is the "Monthly Data Report" family. Statewide charts only (page 10, "SNAP Eligible Persons"); no county table. Not a panel source.
- The same page points to the Office of Income Maintenance listserv, http://listserv.dhs.pa.gov/ma-food-stamps-and-cash-stats.html ("Medical Assistance, Food Stamps and Cash Assistance statistics reports"), with yearly archive links 2017 to 2026. A Wayback capture of the 2024 archive index (20250212002418) lists one message per month ("July 2024 data" … "November 2024 data"); the July 2024 message (captured 20250220035856) carries an attachment `MA_TANF_SNAP_July 2024.xlsx` (818 kB). The listserv's archive CGI (`/Scripts/WA.exe?A1=ind26&L=ma-food-stamps-and-cash-stats`) timed out today with no bytes, so 2025 and 2026 attachments were not seen.
  Rechecked 2026-12-04: the archive CGI answers a plain GET and lists a message a month, "December 2025 data" to "October 2026 data". The three attachments opened (`MA_TANF_SNAP_July 2024.xlsx`, `MA_TANF_SNAP_Aug. 2026.xlsx`, `MA_TANF_SNAP_Oct. 2026.xlsx`) continue the historical workbook's SNAP individuals and dollars by county, January 2004 to the message's month, and have no Budgets sheet for any program, so no households. The 2026 ones add `SNAPchildren&adults`, statewide adults and children (under 18) by month from June 2025.

## 2. Format

Socrata dataset: CSV export, SODA JSON/CSV API. One row per county per month, long format, no suppression, no blank cells (18,496 rows, every cell populated). The historical workbook is XLSX, wide (one column per month), one sheet per program and measure.

## 3. Geography

67 counties plus a `Statewide` row (`County Code` `00`, `FIPS County Code` `000`) in every month: 68 rows per month in all 272 months. `County Code` is DHS's alphabetical 01 to 67; `FIPS County Code` is the three-digit Census code (`001` Adams … `133` York). All 67 codes and names equal the Census 2020 list (`data/raw/census_county_codes/2026-10-02/national_county2020.txt`) exactly, with " County" dropped. No combined units. The county sum equals the `Statewide` row exactly for persons and dollars in every month from January 2023 to August 2026.

## 4. Measures

Column descriptions from the metadata, verbatim:

- `SNAP Individuals`: "A SNAP person is an individual who is applying for SNAP benefits and have been deemed eligible for SNAP benefits. These numbers include adults & children. An EBT (Electronic Benefits Transfer) card is issued to the client to buy their food. They can only spend the amount that's on the card. In July 2014, duplication of persons moving from county to county was eliminated." Unit: persons.
- `SNAP Dollars`: "Benefits issued for SNAP for a given month. These benefits are used to buy food to help low-income households." Unit: USD, whole dollars in the open data (the historical workbook carries cents).
- No households, no age groups, no cases. Households exist only in the historical workbook (`SNAP Budgets-HistorybyCounty`, DHS's budget groups) through December 2024, and possibly in the listserv attachments (unverified).
  Rechecked 2026-12-04: the listserv attachments carry no households (July 2024, August 2026 and October 2026 opened; none has a Budgets sheet). County households are in the historical workbook only, to December 2024.

Statewide July 2025: 1,956,135 individuals, $352,858,799. August 2026: 1,720,387 individuals, $311,038,550.

## 5. Months

- January 2004 to August 2026, 272 months, no gaps. Every month from January 2023 is present.
- July 2025: present.
- 2026: January to August present (the inventory's "latest 2025-09, 2026 unconfirmed" is out of date by eleven months).
- FNA comparison, statewide row against the repo's archived FNA state monthly file (vintage 2026-10-02; 42 months, 2023-01 to 2026-06): persons run 1.0034 to 1.0218 of FNA, above 2% in nine months (2023-01, 02, 03, 05, 06, 08, 09, 11 and 2024-01), all in 2023 and January 2024. July 2025: 1,956,135 against FNA 1,937,908 (1.0094). Benefits run about 1.01 in most months; outside 0.95 to 1.60 or off by more than 5%: 2023-01 1.187 and 2023-02 1.107 (the emergency allotments' last two months), 2023-07 1.483 and 2024-05 1.148 (FNA-side dips), and **2024-01 0.454 (a Pennsylvania-side error, below)**.
- Historical workbook households (`SNAP Budgets`) against FNA households: 1.0044 to 1.0337 over January 2023 to December 2024, above 2% in every month to March 2024. July 2024: 1,105,187 against FNA 1,094,999.

## 6. Hazards

- Fetch: no blocking. 200 with both the project agent and a browser agent on the data.pa.gov landing page and the SODA endpoint; 200 with the project agent on the CSV export (2,158,318 bytes), the metadata, the Socrata catalog, and the pa.gov pages and files. The DHS listserv's static page answers (200, 9,396 bytes, both agents) but its archive CGI timed out on every attempt (60 to 90 s, both agents, http and https).
- **January 2024 dollars are wrong in the open data.** Statewide $165,131,072 against $365,666,919 in December 2023 and $359,487,718 in February 2024 (FNA January 2024: $363,572,904). By county the January/December ratio runs from 0.053 (Warren: $969,740, $51,492, $956,358) to 1.055 (Cameron), median 0.447, below 0.9 in 54 of 67 counties. Persons that month are normal (county ratios 0.998 to 1.035). The DHS historical workbook has January 2024 statewide $367,347,919.94, so the defect is in the open-data load, not DHS's records. The county figures for that month in the workbook are the replacement; flag the month.
- Revisions: the dataset is replaced wholesale with no version history; each fetch is a vintage. Where the historical workbook (frozen January 2025) and today's dataset overlap they agree: July 2024 individuals 2,032,373 in both, December 2024 individuals 2,018,469 in both, December 2024 dollars $366,850,459.51 (workbook) against $366,850,460 (open data, rounded per county). So no revision of 2024 months in twenty months, apart from the January 2024 dollars defect, which exists only on the open-data side.
- Series break: July 2014 (header `Jul-14***` in the workbook, footnote "New methodology used. New method eliminates duplication of persons moving from county to county in a given month."). Outside the window. A February 2019 shutdown footnote also sits outside it.
- Households: none in the live source. Continuing them past December 2024 depends on the listserv attachments, which could not be reached today.
  Rechecked 2026-12-04: the listserv archive answers and its attachments download with a plain GET. The three opened carry SNAP individuals and dollars by county and no households, so continuing households past December 2024 does not depend on them. No source for county households after December 2024 is known ([#10](https://github.com/nathancrtr/snap-county-panel/issues/10), Pennsylvania has no households series).
- Persons run 0.3 to 2.2% above FNA. The column description says "applying for SNAP benefits and have been deemed eligible"; the dataset's own description, in the same metadata file, says "Persons enrolled in Supplemental Nutrition Assistance Program (SNAP) for a given month". DHS heads the same counts "Eligible" for every program in its listserv workbook, so the word may be the department's for enrolled. The cause of the excess is unknown.
- The CSV export's rows are unordered (first rows 12/2019, 08/2004, 07/2009 …); sort on read. `Date` is `MM/YYYY` text in the CSV and a floating timestamp (`2025-07-01T00:00:00.000`) in the API.
- **Suppression:** none found, and none would show. The dataset's archived metadata says nothing about withheld counts, no cell is blank, and the counties sum to the `Statewide` row in every month. The smallest county count is 516 persons (Sullivan, April 2026). Checked 2026-12-24 by searching the text of every archived file for wording about withheld counts, and by the smallest figures printed.
- **Which copy is read.** `parse pa` reads the newest archived copy of the export for every month, so a month DHS restates carries the restated figures.

## 7. Download check

`rows.csv?accessType=DOWNLOAD` (2,158,318 bytes, `Content-disposition: attachment; filename=Supplemental_Nutrition_Assistance_Program_Individuals_And_Dollars_2004_-_Current_Monthly_County___Statewide_Human_Services.csv`) via curl with the project agent, read with `csv`. Header, verbatim: `State Name,FIPS State Code,Calendar Year,Month,Month Name,Date,County Code,FIPS County Code,County Name,SNAP Individuals,SNAP Dollars,State Fiscal Year,Latitude,Longitude,Georeferenced Latitude & Longitude`. July 2025 rows, sorted by county code:

- `PA,42,2025,7,July,07/2025,00,000,Statewide,1956135,352858799,2025-2026,39.346129,-75.167756,POINT (-75.167756 39.346129)`
- `PA,42,2025,7,July,07/2025,01,001,Adams,8952,1459889,2025-2026,…`
- `PA,42,2025,7,July,07/2025,02,003,Allegheny,161962,30037073,2025-2026,…`
- … `PA,42,2025,7,July,07/2025,67,133,York,60214,10496086,2025-2026,…`

Smallest county July 2025: Sullivan, 601 persons; largest: Philadelphia, 476,720. `Month` is not zero-padded (`7`); `County Code` and `FIPS County Code` are (`01`, `001`). No totals row other than `Statewide`, which is a row like any other.

The historical workbook (downloaded, read with openpyxl read-only, then deleted): nine sheets, `MA Individuals-HistorybyCounty`, `MA Budgets-HistorybyCounty`, `TANFIndividuals-HistorybyCounty`, `TANF Budgets-HistorybyCounty`, `GA Individuals-HistorybyCounty`, `GA Budgets-HistorybyCounty`, `SNAPIndividuals-HistorybyCounty`, `SNAP Budgets-HistorybyCounty`, `SNAP $-HistorybyCounty`. In the SNAP sheets, row 1 is A1 empty then one datetime per month from 2004-01-01 to 2024-12-01, July 2014 being the text `Jul-14***` (or `Jul-14`); row 2 `STATE TOTAL`; rows 3 to 69 the counties Adams to York; footnotes below. County rows sum to `STATE TOTAL` in December 2024 for all three SNAP sheets.

## Parser brief

1. Fetch with the existing `fetch/socrata.py` (`fetch_socrata("pa", "data.pa.gov", "kd9x-cq7y")`): the CSV export and the `.meta.json` (which counts downloads and views, so from 2026-12-22 it is archived only beside a new copy of the export). Each fetch is a vintage.
2. Check the header equals the fifteen names in section 7 exactly; refuse otherwise.
3. Keep rows from 2023-01; month from `Calendar Year` and `Month`, checked against `Date` (`MM/YYYY`). Refuse a month with other than 68 rows, a repeated county-month, or a blank or non-integer count.
4. Units: `County Code` `00` with `County Name` `Statewide` becomes `pa:state` with flag `state_total`; the rest map `42` + `FIPS County Code` to `county_fips`, checked against the 67 Census names.
5. Emit `persons` (`SNAP Individuals`) and `benefits_usd` (`SNAP Dollars`). No households from this source.
6. Assert per month that the 67 counties sum to `Statewide` for both measures.
7. January 2024 dollars: do not take the open-data values. Either archive the historical workbook and take that month's `SNAP $-HistorybyCounty` column (rounded per county), or null the month's `benefits_usd` with a flag. Persons that month are sound. Raise if any other month's statewide dollars fall below half of the month before, so a repeat is caught rather than reconciled away.
8. Households, if wanted: the historical workbook's `SNAP Budgets-HistorybyCounty` covers 2023-01 to 2024-12 only. No source for 2025 and 2026 is known. The listserv's monthly attachments (`MA_TANF_SNAP_July 2024.xlsx`, `MA_TANF_SNAP_Aug. 2026.xlsx`, `MA_TANF_SNAP_Oct. 2026.xlsx`; the names follow no single pattern) have SNAP individuals and dollars by county and no households (opened 2026-12-04).

## Pipeline notes (2026-10-13)

Modules: `fetch/pa.py` (through `fetch/socrata.py`), `parse/pa.py`,
`crosswalk/pa.py`, `commands/pa.py`; tests in `tests/test_pa.py` against
`tests/fixtures/pa/kd9x-cq7y_trimmed.csv`, seven months of the 2026-10-13
vintage, and `kd9x-cq7y_export_trimmed.csv`, five months of the 2026-12-03
vintage, the first from the new export address.

**Fetch, 2026-10-13.** `snap-panel fetch pa` archived the CSV export
(2,158,318 bytes, sha256 `e8b81ccae81b…`) and the metadata (33,766 bytes)
under `data/raw/pa/2026-10-13/`. Every fact in sections 3 to 7 held for this
vintage: the fifteen-name header, 272 months of 68 rows (January 2004 to
August 2026), the same statewide figures for July 2025, December 2023 to
February 2024 and August 2026, and Warren's $969,740, $51,492 and $956,358.

**Parser.** Persons and dollars only (decided 2026-10-13; households are a
follow-up). 44 months, January 2023 to August 2026, 67 counties plus
`pa:state`: 5,984 rows. Unit ids are DHS's county code (`pa:01` Adams to
`pa:67` York). The 67 counties sum to the Statewide row on both measures in
every month, so no row carries `component_mismatch`.

**January 2024 dollars** (decided 2026-10-13): the open-data value is not
used and the workbook's is not substituted. All 68 `benefits_usd` rows that
month are null with the flag `source_defect`; persons are kept. The parser
raises if any other month's statewide dollars fall below half of the month
before, and also if January 2024 stops looking broken (at least half of
December 2023), so a corrected vintage lifts the null on purpose rather
than having it kept over good data.

**Reconciliation against FNA** (vintage 2026-10-02, which has Pennsylvania
through June 2026):

- Persons 1.0034 to 1.0218 of FNA over 42 months. Nine months carry
  `fns_gap`, all between 2.05 and 2.18% above: 2023-01, 02, 03, 05, 06, 08,
  09, 11 and 2024-01. From February 2024 every month is within 1.84%.
- July 2025: 1,956,135 persons against FNA 1,937,908 (1.0094); $352,858,799
  against $349,093,229 (1.0108). No flag.
- Benefits, January 2024 aside: 0.995 to 1.483. Within 3.5% of FNA except
  2023-01 (1.187) and 2023-02 (1.107), the emergency allotments' last
  months, and 2023-07 (1.483) and 2024-05 (1.148), FNA-side dips. None of
  these leaves the 0.95 to 1.60 guard, so none is flagged.
- January 2024 benefits: every county value is null, so the month has no
  sum and no ratio and carries `fns_partial` beside `source_defect`; it is
  not compared with FNA's $363,572,904. Before 2026-10-13 (commit 78a57aa)
  polars summed the nulls to 0 and the month showed ratio 0 with
  `fns_benefits_diverge`.
- FNA's vintage of 2026-10-23 adds July 2026: 1,721,860 persons against
  1,706,436 (1.0090), $314,250,298 against $310,335,827 (1.0126). August
  2026 carries `fns_missing`.

No correction to sections 1 to 7 was needed. Section 6's "the county figures
for that month in the workbook are the replacement" was the option not
taken.
