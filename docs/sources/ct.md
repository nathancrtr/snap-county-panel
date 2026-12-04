# Connecticut (ct) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US); every fact marked 2026-12-04 was
rechecked against the live source that day (evening of 2026-12-03 US).

## In brief

Connecticut (one dataset on data.ct.gov, 46 months, 2023-01 to 2026-10) has persons only, by
town. The panel's units are the nine planning regions, the Census Bureau's county equivalents
for Connecticut (09110 to 09190), each the sum of its towns and flagged `derived`; the town
figures stay in the archived file (decided 2026-12-03). Two more units have no county:
`ct:out_of_state` (355 persons in July 2025) and `ct:unknown`, null in every month. The
units' sum runs 0.999 to 1.017 of FNA persons in the 44 months compared, above FNA in 41 of
them, and no month carries `fns_gap` (July 2025: 359,564 against FNA 356,394, ratio 1.009;
the widest are July 2026, 1.0172, and November 2025, 1.0171). The dataset counts "active
recipients who received benefits" in the month; why that runs above FNA is unconfirmed.
There are no households and no dollars. The Department refreshes the newest three months
each time it publishes, and those months carry no flag (decided 2026-12-03): September 2026
was 296,792 in the copy read on 2026-10-15 and is 301,196 in the copy archived 2026-12-04,
1.5 percent higher. A town count under five is printed as 0; no town has one yet (Union, the
smallest, has printed 5 or 6 since July 2026). A region with a town printed as 0 keeps the
sum of the towns printed and carries `omits_withheld` beside `derived` (flag and keep, the
ruling for Massachusetts, decided 2026-12-03). The dataset gives no way to tell a town with
no recipients from one with one to four: it has no flag column and no other mark, and both
print 0.

## 1. Index and file discovery

- The source is a Department of Social Services (DSS) dataset on the state open-data portal (Socrata), not a page on DSS's own site: "DSS - People Served by Town and Type of Assistance (TOA) by Month - CY 2023-2026", id `g7bd-zbqw`. Landing page: https://data.ct.gov/d/g7bd-zbqw, which redirects (200) to https://data.ct.gov/Health-and-Human-Services/DSS-People-Served-by-Town-and-Type-of-Assistance-T/g7bd-zbqw . Metadata (https://data.ct.gov/api/views/g7bd-zbqw.json) gives attribution "Department of Social Services", "Update Frequency": "Monthly", "Temporal Coverage": "2023-2026", "Geographic Unit": "Municipality". Rows were last updated 2026-11-10 (`rowsUpdatedAt` 1794320953, 14:29:13 UTC, read 2026-12-04; on 2026-10-15 it was 2026-10-13).
- How it was found: the Socrata catalog API, `https://api.us.socrata.com/api/catalog/v1?domains=data.ct.gov&q=town&limit=200` (and `q=SNAP`, `q=Social%20Services`). There is one file, so there is no URL pattern to guess. It is the whole series and is replaced in place each month.
- Full download: `https://data.ct.gov/api/v3/views/g7bd-zbqw/export.csv`, the portal's export, which needs no credentials and is what `fetch ct` archives (200 to the project agent on 2026-12-04, twice, the same bytes both times). The address this note first used, `https://data.ct.gov/api/views/g7bd-zbqw/rows.csv?accessType=DOWNLOAD`, is being withdrawn by the portal's vendor: on 2026-12-04 it still answered 200 here, with the same rows, under the headers `Deprecation: @1791331200` (2026-10-07) and `Sunset: Tue, 22 Dec 2026 00:00:00 GMT`. Those headers were seen on 2026-12-04 and not kept: the address was never fetched through the archiver, and the fetch log records no such header, so they cannot be shown. The vendor's notice gives December 16 for the removal, and data.ny.gov and data.pa.gov had already answered 410 there on 2026-12-03 (`fetch/socrata.py`); the date evidently differs by portal. Filtered queries go to the SODA endpoint `https://data.ct.gov/resource/g7bd-zbqw.json` with `$where=toa='TP09'` (200 on 2026-12-04, no deprecation header).
- Related DSS datasets in the same catalog that are **not** panel sources:
  - `sx77-vjbh` "DSS Program Participation by Month CY 2012-2026" is statewide only (`year_month`, `program`, `active_recipients`; "SNAP" 359,811 for 2025-07 and 296,067 for 2026-10, read 2026-12-04, where the TP09 rows sum to 359,564 and 295,899, Out of State included). It is an FNA-independent statewide check.
  - `vvvu-dkxn` "People Served by Town and Program, 2015-2025" and `2fq6-ae4m` "... Type of Assistance (TOA), 2015-2025" are annual by town (not opened beyond their catalog titles).
  - `968h-qbja` "Average Assistance Units and Recipients by Town, 2003-2014" ends before the window.
- Not checked: whether portal.ct.gov/dss publishes any SNAP town table of its own.

## 2. Format

CSV (the export of 2026-12-04: 23,502,042 bytes, 299,112 lines including the header, stored gzipped at 1,926,677 bytes; the old address served the same rows in 19,975,163 bytes, unquoted) or JSON through the SODA API. It is long format, one row per year × month × TOA × town, covering every DSS type of assistance (HUSKY/Medicaid codes, TFA, SAGA, SNAP and others). SNAP is the subset `toa = TP09`. No PDF and no dashboard is involved.

## 3. Geography

- Towns (municipalities), not counties. For `TP09` there are 171 distinct `township` values: Connecticut's 169 towns (Andover … Woodstock) plus `Out of State` and `Unknown`. Each of the 169 towns and `Out of State` appears in all 46 months. `Unknown` appears in 29 months and is always 0. Checked with a SODA `$group=township` query and with the downloaded CSV (the CSV again on 2026-12-04).
- Names are title case ("East Hartford", "Out of State"). There is no FIPS code in the file, so the parser must match on the name.
- Mapping to counties is a major hazard. Connecticut counties have no government role (not re-checked here). The repository's Census list (`data/raw/census_county_codes/2026-10-02/national_county2020.txt`) has the 8 historical counties, 09001 Fairfield … 09015 Windham. BLS LAUS (`data/raw/bls_laus_county/2026-10-03/la.area`) reports Connecticut by 9 planning regions instead, `CN0911000000000` "Capitol Planning Region, CT" … `CN0919000000000` "Western Connecticut Planning Region, CT", and also has town series (e.g. `CS0977830000000` "Union town, CT"). The Census population estimates (vintage 2025) and the 2025 boundary file, both archived, also hold the nine regions, 09110 to 09190, and none of the eight counties.
- **The crosswalk (fetched 2026-12-04).** Census publishes the towns by old county and new county equivalent: `https://www2.census.gov/geo/docs/reference/ct_change/ct_cou_to_cousub_crosswalk.txt` (22,091 bytes, `Last-Modified: Mon, 11 Sep 2023`, archived as `census_ct_cousub_crosswalk`; an `.xlsx` of the same name sits beside it and was not opened). It is pipe-delimited with a header whose cells break across lines inside quotes, 174 rows and a glossary after a blank line. 169 rows are towns, each named "<Name> town" and each in exactly one region; five are named "County subdivisions not defined", with subdivision code 00000, one in each of five regions. All 169 names, with " town" dropped, equal the dataset's `township` values exactly. Towns per region: Capitol (09110) 38, Greater Bridgeport (09120) 6, Lower Connecticut River Valley (09130) 17, Naugatuck Valley (09140) 19, Northeastern Connecticut (09150) 16, Northwest Hills (09160) 21, South Central Connecticut (09170) 15, Southeastern Connecticut (09180) 19, Western Connecticut (09190) 18. The file's region codes and names equal the boundary file's `GEOID` and `NAMELSAD` and the population file's `COUNTY` and `CTYNAME`; `parse ct` checks both on every run. The parse uses the newest archived copy of this file, and a row records only the hash of the dataset copy it was read from, not the crosswalk copy: should Census reissue the file and move a town, the same dataset copy would give different regional figures under the same `vintage` and `raw_sha256`, and the fetch log's dates for `census_ct_cousub_crosswalk` are what would tell them apart. The file gives each town's old county too (Fairfield 23 towns, Hartford 29, Litchfield 26, Middlesex 15, New Haven 27, New London 21, Tolland 13, Windham 15); the panel does not use it.
- `Out of State` (355 in July 2025) is not a geographic unit within the state and cannot be assigned to any county.

## 4. Measures

- Columns verbatim: `year,month,toa,township,description,count`. The export quotes every field, the header included, and prints `count` grouped in threes ("37,825"); `year` and `month` are bare ("2025", "7"). The old address printed nothing quoted and bare integers. The parser reads both.
- SNAP rows: `toa` = `TP09`, `description` = "SNAP - Supplemental Nutritional Assistance Program - Federal". `count` is **persons**: per the metadata, "number of active recipients who received benefits from a type of assistance (TOA) in that calendar year and month".
- A second SNAP code, `TBA`, "SNAP TBA - Transitional Benefits Alternative", is small, and the parser leaves it out. The Transitional Benefits Alternative is a federal option a state may take (7 CFR 273.26 and 273.27, read 2026-12-04): a household whose TANF cash assistance ends keeps its SNAP benefit, recalculated without the cash payment and then frozen, for up to five months. Its recipients receive SNAP, so FNA's count of participants includes them. As the archived file prints it, TBA came to 190 persons in July 2025, in 33 town rows of which 20 print 0 (a count under five), so between 190 and 270 in all; and 122 in October 2026, in 27 rows of which 18 print 0, so between 122 and 194. It ran 88 to 577 a month over the 46 months. A recipient in more than one TOA is "counted more than once", so TP09 and TBA could overlap. The statewide series `sx77-vjbh` (§1, not archived) exceeds the TP09 sum by 247 in July 2025 and by 168 in October 2026, each within TBA's range for that month, which suggests TBA is in addition to TP09, not inside it; if so, leaving it out lowers Connecticut's count by about 0.02 to 0.16 percent, month by month, and adding it would put the count slightly further above FNA. Whether to add TBA (summed into the regions with `omits_withheld`, as TP09 would be, or as a statewide unit) is open.
- No households, no cases and no benefit dollars at town level. Persons only.

## 5. Months

- From the SODA `$group=year,month` query on https://data.ct.gov/resource/g7bd-zbqw.json, cross-checked against the CSV:
  - Earliest: January 2023. Latest on 2026-10-15: September 2026 (TP09 sum 296,792). Latest on 2026-12-04: **October 2026** (TP09 sum 295,899), and September 2026 is now 301,196.
  - 46 consecutive months, no gaps.
- July 2025 is present: TP09 sum 359,564 (the 169 towns 359,209, Out of State 355); Hartford 37,825; Andover 113. In October 2026 the TP09 sum of 295,899 is the towns' 295,700 and Out of State's 199.
- 2026: January to October are all present. The June 2026 TP09 sum is 308,208.
- Months before 2023 are not in this dataset. They are out of the panel window, so the Wayback Machine was not searched.
- Comparison with FNA persons, from the panel built 2026-12-04 on the FNA files archived 2026-12-03 (FNA's latest month is August 2026, so 44 months are compared):
  - The ratio runs 0.9992 (May 2024) to 1.0172 (July 2026); three months are below 1, all within 0.1 percent (March, May and September 2024). No month is outside 2 percent.
  - July 2025: 359,564 against FNA 356,394 (ratio 1.009).
  - June 2026: 308,208 against FNA 304,528 (1.012).
  - April 2026: 312,886 against FNA 308,862 (1.013). The step down from March 2026 (326,434, FNA 322,795) appears in both series and the ratio to FNA barely moves (1.0113 to 1.0130), so it is no series break. That rests on the ratio alone: `scripts/check_series_continuity.py`, which looks for a shift that differs from unit to unit, needs ten or more units with 500 or more persons in July 2025 and a value in both months it compares, and Connecticut has only its nine regions (Out of State held 355); `ct 2026-04` prints "fewer than 10 units".
  - The median ratio is 1.0086 over the 12 months before April 2026 and 1.0147 over the 5 from it, FNA's two newest months being preliminary and initial.

## 6. Hazards

- Fetch: no blocking. The project agent got 200 from the catalog API, the metadata, the SODA endpoint, the landing page and the CSV. No browser agent was needed. The server is nginx, with no Cloudflare challenge seen.
- **Revisions.** The metadata says: "DSS will continue to refresh the monthly enrollment data for three months, after which time it will remain static … In the event of a significant change in enrollment data, the Department may republish reports". The single CSV is overwritten in place, so the archive keeps a dated copy of every pull whose bytes differ. One revision has been seen: September 2026, the newest month on 2026-10-15, rose from 296,792 to 301,196 (New Haven from 25,512 to 25,817) by 2026-12-04, while July 2025, March 2026, April 2026 and June 2026 are unchanged from the figures recorded here in October. The newest three months carry no flag (decided 2026-12-03).
- **Suppression.** "a count of zero is used for counts less than five". No town's TP09 cell is 0 in any month. The smallest is Union, 5 in July 2026 and 6 in each of August to October 2026. Suppression therefore affects only `Unknown` and the TBA rows so far. A town printed as 0 leaves its region's sum short by up to four persons. The parser leaves the town out, keeps the region's sum and flags it `omits_withheld` as well as `derived` (decided 2026-12-03, the ruling for Massachusetts: flag and keep). Nothing in the file tells a true zero from a withheld count: its six columns carry no flag, the metadata's only word on it is the sentence quoted, and every town has a row in every month whether or not anyone there receives SNAP, so a 0 is treated as withheld in every case.
- **Count basis.** Persons who "received benefits … in that calendar year and month", not a month-end count. The series runs up to 1.7% above FNA (see §5). The statewide program series `sx77-vjbh` gives 359,811 for July 2025, 247 above the TP09 sum and within the range of the TBA rows the parser leaves out (§4).
- **Address method.** The metadata reports two changes in how a recipient's town is assigned (October 2016 and March 2017). Both are before the window.
- **Geography.** Towns, not counties (§3); the Census county equivalent has also changed.
- The dataset title carries the year span ("CY 2023-2026") and the id `g7bd-zbqw` may be superseded when 2027 starts. Re-check the catalog each January. On 2026-12-04 the catalog lists it as current (data updated 2026-11-10) and lists no successor. The "CY 2012-2022" entry this note took for a twin of a statewide monthly dataset (`tjqh-fx92`) is a chart, updated on the same day as the datasets, and the statewide monthly datasets created in September 2018 (`sx77-vjbh` among them) are titled "CY 2012-2026", so those titles have been changed in place under one id. Whether this dataset's will be is not known.

## 7. Download check

On 2026-10-15 `g7bd-zbqw.csv` was downloaded from `https://data.ct.gov/api/views/g7bd-zbqw/rows.csv?accessType=DOWNLOAD` with curl and the project agent into `/tmp`:
- Size 19,543,009 bytes, sha256 `bd1197bc8f5afb4842efd4d253948ce6c5b0227a2a783f06677ee62eb9ed5296`. That copy was not archived.
- `Content-disposition: attachment; filename=DSS_-_People_Served_by_Town_and_Type_of_Assistance__TOA__by_Month_-_CY_2023-2026.csv`.

On 2026-12-04 `snap-panel fetch ct` archived the export, `https://data.ct.gov/api/v3/views/g7bd-zbqw/export.csv`:
- 23,502,042 bytes as served, sha256 `b8714eb40bf2c699d49100880050669b515cafad082dab1cb0cd8a95e17ee959`; stored gzipped as `data/raw/ct/2026-12-04/g7bd-zbqw.csv.gz`, 1,926,677 bytes, sha256 `428f5d7d494ee2e2dad5e8f3d7fcee4abbcb96cf7c4c028d2f4d5a8a0e1fc0da`, which is the hash the fetch log and the panel's rows carry.
- `Content-Type: text/csv; charset=utf-8`, no `Content-disposition`, and a `Last-Modified` that is the time of the request.
- The metadata JSON is archived beside it (15,962 bytes). It carries view and download counters, so it is stored only with a new copy of the CSV.

Lines verbatim from the export (the December copy):

```
"year","month","toa","township","description","count"
"2023","1","B01","Ansonia","HUSKY B - Band 1 (CHIP)","47"
"2025","7","TP09","Hartford","SNAP - Supplemental Nutritional Assistance Program - Federal","37,825"
"2025","7","TP09","Out of State","SNAP - Supplemental Nutritional Assistance Program - Federal","355"
"2025","7","TP09","Unknown","SNAP - Supplemental Nutritional Assistance Program - Federal","0"
"2026","9","TP09","New Haven","SNAP - Supplemental Nutritional Assistance Program - Federal","25,817"
```

Lines verbatim from the October copy:

```
year,month,toa,township,description,count
2023,1,B01,Ansonia,HUSKY B - Band 1 (CHIP),47
2023,1,TP09,Ansonia,SNAP - Supplemental Nutritional Assistance Program - Federal,3664
2025,7,TP09,Hartford,SNAP - Supplemental Nutritional Assistance Program - Federal,37825
2025,7,TP09,Out of State,SNAP - Supplemental Nutritional Assistance Program - Federal,355
2025,7,TP09,Unknown,SNAP - Supplemental Nutritional Assistance Program - Federal,0
2026,9,TP09,New Haven,SNAP - Supplemental Nutritional Assistance Program - Federal,25512
```

Checks on the file:
- No duplicate (year, month, town) among the TP09 rows.
- Rows are not sorted by town within a month (Ansonia, Berlin, Andover).

## Parser brief

What `parse/ct.py` does, with `crosswalk/ct.py`.

1. `fetch ct` archives the full CSV export gzipped, a new copy whenever its bytes differ, because the file is overwritten in place and the newest three months are revised. `fetch census-ct` archives the Census town file once. Adding `fetch ct` to the weekly scheduled fetch was decided on 2026-12-03 and is not yet done; issue #7 tracks it. `parse ct` refuses a copy whose last month is earlier than that of the copy archived before it.
2. Keep `toa == 'TP09'` as `persons`. `TBA` is not read; §4 says what it is, how large, and that whether to add it is open. A `toa` or description that names SNAP and is neither of the two stops the parse.
3. Expect 169 towns plus `Out of State` in every month, and optionally `Unknown`. Raise on any other name, on a missing town, on a repeated town-month, on a file that does not start in January 2023 or skips a month.
4. Sum the towns to the nine planning regions with the Census file, never a list in code: units `ct:09110` to `ct:09190`, `county_fips` the region's code, name the region's Census name, every row flagged `derived`. A town printed as 0 is left out of the sum and its region's row also carries `omits_withheld`.
5. `Out of State` is `ct:out_of_state` and `Unknown` is `ct:unknown`, both with no county. A 0 on either is null with `suppressed`; a month with no `Unknown` row gets a null `not_reported` row.
6. Reconcile against FNA persons. Households and benefits are not available.
7. Re-check the catalog for a successor dataset when the "CY 2023-2026" id stops updating.
