# Connecticut (ct) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US); every fact marked 2026-12-04 was
rechecked against the live source that day (evening of 2026-12-03 US). The statewide
dataset `sx77-vjbh` was archived on 2026-12-04 (20:12 UTC) and TBA added the same day.

## In brief

Connecticut (one dataset on data.ct.gov, 47 months, 2023-01 to 2026-11) has persons only, by
town. The panel's units are the nine planning regions, the Census Bureau's county equivalents
for Connecticut (09110 to 09190), each the sum of its towns and flagged `derived`; the town
figures stay in the archived file (decided 2026-12-03). Two more units have no county:
`ct:out_of_state` (355 persons in July 2025) and `ct:unknown`, null in every month. SNAP is
two codes in the dataset, `TP09` and `TBA` (the Transitional Benefits Alternative, 88 to 577
persons printed a month), and the panel adds them. The ruling: TBA is added only if it is
beside the main count and not inside it (decided 2026-12-04). The Department's documentation
defines neither code. The evidence (§4): the Department's statewide dataset `sx77-vjbh`,
archived with the town file, prints a "SNAP" figure equal to the printed TP09 and TBA counts
plus what the withheld cells hold, in all 47 months, which `parse ct` checks every time it
runs; and its two annual by-town datasets, read and not archived, show that its program
count counts each person once, not a sum of its codes. If the monthly series counts as the
annual one does, which nothing published confirms, no one is under both codes in a month.
The statewide figure is `ct:state`. The units' sum, TBA
included, runs 1.0002 to 1.0179 of FNA persons in the 45 months compared, above FNA in all
of them, and no month carries `fns_gap` (July 2025: 359,754 against FNA 356,394, ratio
1.0094; the widest are July 2026, 1.0179, and November 2025, 1.0177). Adding TBA raised the
sum by 0.02 to 0.15 percent a month; before, it ran 0.9992 to 1.0172, below FNA in three
months of 2024. The dataset counts "active recipients who received benefits" in the month;
why that runs above FNA is unconfirmed. There are no households and no dollars. The Department refreshes the newest three months
each time it publishes, and those months carry no flag (decided 2026-12-03). A month's
first figure ran low all three times one was seen (TP09 sums). July 2026 was 296,797 in the
Wayback Machine's capture of 2026-08-23 and is 301,771 in the copy archived 2026-12-04, 1.7
percent higher. September 2026 was 296,792 in the copy read on 2026-10-15, which was not
kept, 301,196 in the copy archived 2026-12-04 and 301,852 in that of 2026-12-22, 1.7 percent
higher in all. October 2026 was 295,899 on 2026-12-04 and is 299,899 now, 1.4 percent higher.
November 2026, the newest month, is a first figure. A count under five is printed as 0. No town's TP09 count has been (Union,
the smallest, has printed 5 or 6 since July 2026), but 12 to 31 TBA cells a month are. A unit
with a cell printed as 0 keeps the sum of the cells printed and carries `omits_withheld`
(beside `derived` on a region; flag and keep, the ruling for Massachusetts, decided
2026-12-03): 340 of the 423 region-months do. A 0 is read as one to four people, not none:
the file has a row only where someone received the code, and in the statewide file's
single-code programs the figure exceeds the printed cells by more than one per cell printed
0 in every month (§6).

## 1. Index and file discovery

- The source is a Department of Social Services (DSS) dataset on the state open-data portal (Socrata), not a page on DSS's own site: "DSS - People Served by Town and Type of Assistance (TOA) by Month - CY 2023-2026", id `g7bd-zbqw`. Landing page: https://data.ct.gov/d/g7bd-zbqw, which redirects (200) to https://data.ct.gov/Health-and-Human-Services/DSS-People-Served-by-Town-and-Type-of-Assistance-T/g7bd-zbqw . Metadata (https://data.ct.gov/api/views/g7bd-zbqw.json) gives attribution "Department of Social Services", "Update Frequency": "Monthly", "Temporal Coverage": "2023-2026", "Geographic Unit": "Municipality". Rows were last updated 2026-11-10 (`rowsUpdatedAt` 1794320953, 14:29:13 UTC, read 2026-12-04; on 2026-10-15 it was 2026-10-13).
- How it was found: the Socrata catalog API, `https://api.us.socrata.com/api/catalog/v1?domains=data.ct.gov&q=town&limit=200` (and `q=SNAP`, `q=Social%20Services`). There is one file, so there is no URL pattern to guess. It is the whole series and is replaced in place each month.
- Full download: `https://data.ct.gov/api/v3/views/g7bd-zbqw/export.csv`, the portal's export, which needs no credentials and is what `fetch ct` archives (200 to the project agent on 2026-12-04, twice, the same bytes both times). The address this note first used, `https://data.ct.gov/api/views/g7bd-zbqw/rows.csv?accessType=DOWNLOAD`, is being withdrawn by the portal's vendor: on 2026-12-04 it still answered 200 here, with the same rows, under the headers `Deprecation: @1791331200` (2026-10-07) and `Sunset: Tue, 22 Dec 2026 00:00:00 GMT`. Those headers were seen on 2026-12-04 and not kept: the address was never fetched through the archiver, and the fetch log records no such header, so they cannot be shown. The vendor's notice gives December 16 for the removal, and data.ny.gov and data.pa.gov had already answered 410 there on 2026-12-03 (`fetch/socrata.py`); the date evidently differs by portal. Filtered queries go to the SODA endpoint `https://data.ct.gov/resource/g7bd-zbqw.json` with `$where=toa='TP09'` (200 on 2026-12-04, no deprecation header).
- `sx77-vjbh` "DSS Program Participation by Month CY 2012-2026" is a second pipeline input of this source, archived by `fetch ct` in the same run as the town file (a file of the source `ct`, not an inventory row of its own: it is the same department's, on the same portal, and read only by `parse ct`). It is statewide only, one row per month and program from January 2012, 19 programs (SNAP, TFA, Medicaid, MSP and others) and none called TBA; its columns are `year_month`, `program`, `active_recipients` and none has a description. Its metadata's description defines the count as the town file's does, with "program" for "type of assistance": "number of active recipients who received benefits under a program in that calendar year and month", a recipient in more than one program "counted more than once", and "a count of zero is used for counts less than five". "SNAP" is 359,811 for 2025-07 and 296,067 for 2026-10, where the TP09 rows sum to 359,564 and 295,899, Out of State included. Export address `https://data.ct.gov/api/v3/views/sx77-vjbh/export.csv` (2,567 lines, 77,382 bytes on 2026-12-04, counts grouped in threes; 14 rows of 2012 and 2013 have an empty program and print 0). Rows last updated 2026-11-10 14:24:10 UTC (`rowsUpdatedAt` 1794320650), five minutes before the town file's.
- Related DSS datasets in the same catalog that are **not** panel sources:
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
- A second SNAP code, `TBA`, "SNAP TBA - Transitional Benefits Alternative", is small, and the parser adds it to TP09. The Transitional Benefits Alternative is a federal option a state may take (7 CFR 273.26 and 273.27, read 2026-12-04): a household whose TANF cash assistance ends keeps its SNAP benefit, recalculated without the cash payment and then frozen, for up to five months. Its recipients receive SNAP, so FNA's count of participants includes them (an inference from FNS-388's instruction to count people "based on documented issuance"; no instruction names transitional benefits). FNA's State Options Report, 17th edition, lists Connecticut among the states that have taken the option. As the archived file prints it, TBA came to 190 persons in July 2025, in 33 town rows of which 20 print 0 (a count under five), so between 210 and 270 in all; and 122 in October 2026, in 27 rows of which 18 print 0, so between 140 and 194. It ran 88 to 577 printed a month over the 46 months, at most 0.15 percent of TP09 as printed. TBA has a row only for a town with some recipients (25 to 57 towns a month, 100 towns ever); `Out of State` has one in three months.
- **Why TBA is added, and how far the evidence goes.** The ruling: TBA is added, with the withheld-counts flag, only if it is beside the main count and not inside it (decided 2026-12-04). The Department's documentation does not say which it is, and defines neither code: the dataset's six columns have no descriptions, it has no data dictionary and no total or unduplicated row, and the only definition, in the description, is that "a recipient may have received benefits from multiple TOAs in the same month; if so that recipient will be included in multiple categories", which leaves open whether a TBA recipient is also counted under TP09 in the same month. The evidence has three parts.

  1. *The monthly identity.* The statewide dataset `sx77-vjbh` (§1), archived with the town file, has a "SNAP" program and none for TBA. In all 46 months its figure equals the printed TP09 and TBA counts plus one to four for each cell printed 0. It is above the TP09 counts alone by 135 (November 2024) to 619 (March 2024), and that amount moves with TBA's printed sum (correlation 0.997 over the 46 months; 540 against 472 printed in January 2023, 135 against 88 in November 2024, 168 against 122 in October 2026).
  2. *The program count is of distinct people.* The identity would hold whatever the overlap if the Department made a program's figure by adding its codes' cells. Its two annual by-town datasets show it does not: "Department of Social Services - People Served by Town and Program, 2015-2025" (`vvvu-dkxn`, program SNAP) and "Department of Social Services - People Served by Town and Type of Assistance (TOA), 2015-2025" (`2fq6-ae4m`, TP09 and TBA), read once on 2026-12-04 with the project's agent and not archived, since they are not pipeline inputs. Within a year, most people who receive TBA, which lasts at most five months, also receive SNAP under TP09 in other months, so the two ways of counting come apart: a sum of cells would give SNAP equal to TP09 plus TBA in each town, and a count of distinct people SNAP at or just above TP09. Summed over the towns where both are printed above 0, SNAP is 146 above TP09 in 2019 (506,243 against 506,097, with 1,768 TBA printed), 119 in 2023 (531,138, 531,019, 1,755), 210 in 2024 (520,584, 520,374, 1,260) and 123 in 2025 (479,930, 479,807, 744). In the town-years from 2018 to 2025 with TBA printed above 0 (35 to 54 a year), SNAP equals TP09 in 9 to 30, lies strictly between TP09 and TP09 plus TBA in 13 to 41, and equals the sum in 0 to 2; it is never below TP09 and never above the sum. So the Department's program count counts each person once.
  3. *The assumption left.* That the monthly statewide series counts as the annual one does. If it does, a monthly SNAP figure equal to TP09 plus TBA means no one is under both codes in the same month, so TBA is beside TP09. Nothing the Department publishes says how the monthly series is built; its answer would settle it. Either way TBA is at most 0.15 percent of the count.

  The identity was first seen in an unarchived read of `sx77-vjbh`; `parse ct` now checks it from the archived files every time it runs:

  - Every month, the statewide figure less every printed TP09 and TBA count must lie between 1 and 4 times the number of TP09 and TBA cells printed 0 that month, counting every township row, `Unknown` and `Out of State` included. A cell printed 0 is taken to hold one to four people, not zero to four (§6, *Suppression*). A month that fails stops the parse with the month named, and so does a month the statewide file does not have.
  - In the copies archived 2026-12-04, every month holds. The statewide figure is above the printed counts by 31 to 95 with 13 to 32 cells printed 0, and each month's gap is at least 17 above the lower bound and at least 18 below the upper (the closest are June 2026, 31 above the printed 308,409 with 14 cells printed 0, bounds 14 to 56, and four months 18 below the upper bound: January and April 2024, March 2025 and January 2026; July 2026 is 18 above the lower). July 2025: 359,811 statewide, 359,564 TP09 and 190 TBA printed, 21 cells printed 0, so 57 above and bounds 21 to 84.
  - The two datasets were refreshed five minutes apart (2026-11-10, 14:24 and 14:29 UTC) and `fetch ct` takes both in one run. A pair from different refreshes fails in the months revised between them: a rise of 30 in one town's newest month is enough. `fetch ct` therefore runs the same check on the pair it has just downloaded and stores both or neither. A pair that fails raises, with the month named ("the town and statewide exports disagree, so neither is stored; refetch later: …"), nothing is written and the log gains no line, so the archive keeps the last pair that agreed and `parse ct`, and with it the site refresh for every state, is never stopped by an archived pair. In the weekly scheduled fetch, once `ct` is in it (issue #7), such a run is a failed fetch: it opens or comments on the "Scheduled fetch failing" issue, and the next run tries again. The rule is not loosened for a mismatch: the pair is refused, not skipped.

  The statewide figure is emitted as `ct:state`, named "Statewide" (the file labels the row only by its program, "SNAP", and has no geography column), with `state_total`; reconciliation skips it. It is above the units' sum by exactly what the withheld cells hold (46 persons in October 2026).
- How TBA is summed. Each region's persons are its towns' TP09 plus TBA as printed; each no-place unit's are its own TP09 plus TBA. A TBA cell printed 0 adds nothing and its unit carries `omits_withheld`. With TBA, 333 of the 414 region-months carry it (Capitol in every month), and `ct:out_of_state` in September 2023, the one month its TBA row prints 0. The page's month table says how many of the state's rows carry it as "N of 11 rows": the 11 are the nine regions, `ct:out_of_state` and `ct:unknown`, and since `ct:unknown` never has a value and cannot carry the flag, at most 10 can.
- No households, no cases and no benefit dollars at town level. Persons only.

## 5. Months

- From the SODA `$group=year,month` query on https://data.ct.gov/resource/g7bd-zbqw.json, cross-checked against the CSV:
  - Earliest: January 2023. Latest on 2026-10-15: September 2026 (TP09 sum 296,792). Latest on 2026-12-04: **October 2026** (TP09 sum 295,899), and September 2026 is now 301,196.
  - 46 consecutive months, no gaps.
- July 2025 is present: TP09 sum 359,564 (the 169 towns 359,209, Out of State 355); Hartford 37,825; Andover 113. In October 2026 the TP09 sum of 295,899 is the towns' 295,700 and Out of State's 199.
- 2026: January to October are all present. The June 2026 TP09 sum is 308,208.
- Months before 2023 are not in this dataset, and the Wayback Machine was not searched for them.
  Rechecked 2026-12-04: the window is set source by source. Georgia, Hawaii, Iowa and Kansas start in October 2019, the first month of FNA's series; New York (January 2002), Montana (July 2017) and South Dakota (July 2021) also start before 2023; and Massachusetts stays at January 2023 (decided 2026-12-04). Connecticut starts in January 2023 because this dataset does; its metadata dates its creation 2023-06-13.
- Comparison with FNA persons, TBA included, from the panel built 2026-12-04 on the FNA files archived 2026-12-03 (FNA's latest month is August 2026, so 44 months are compared):
  - The ratio runs 1.0002 (September 2024) to 1.0179 (July 2026), above 1 in every month. No month is outside 2 percent; the closest are July 2026 (1.0179) and November 2025 (1.0177). Before TBA was added the ratio ran 0.9992 (May 2024) to 1.0172, with March, May and September 2024 below 1 by under 0.1 percent; adding TBA raised each month by 0.02 to 0.15 percent.
  - The state's own figure, `ct:state`, runs 1.0004 to 1.0180 of FNA's.
  - July 2025: 359,754 against FNA 356,394 (ratio 1.009; 359,564 and 1.0089 without TBA).
  - June 2026: 308,409 against FNA 304,528 (1.013).
  - April 2026: 313,051 against FNA 308,862 (1.014). The step down from March 2026 (326,641, FNA 322,795) appears in both series and the ratio to FNA barely moves (1.0119 to 1.0136), so it is no series break. That rests on the ratio alone: `scripts/check_series_continuity.py`, which looks for a shift that differs from unit to unit, needs ten or more units with 500 or more persons in July 2025 and a value in both months it compares, and Connecticut has only its nine regions (Out of State held 355); `ct 2026-04` prints "fewer than 10 units".
  - The median ratio is 1.0092 over the 12 months before April 2026 and 1.0152 over the 5 from it, FNA's two newest months being preliminary and initial.

## 6. Hazards

- Fetch: no blocking. The project agent got 200 from the catalog API, the metadata, the SODA endpoint, the landing page and the CSV. No browser agent was needed. The server is nginx, with no Cloudflare challenge seen.
- **Revisions.** The metadata says: "DSS will continue to refresh the monthly enrollment data for three months, after which time it will remain static … In the event of a significant change in enrollment data, the Department may republish reports". The single CSV is overwritten in place, so the archive keeps a dated copy of every pull whose bytes differ. Three revised months are on record. Between the Wayback Machine's capture of 2026-08-23 (`https://web.archive.org/web/20260823121338id_/https://data.ct.gov/api/views/g7bd-zbqw/rows.json`, rows updated 2026-08-14, newest month July 2026; read 2026-12-04 and not archived, since the pipeline does not read it) and the copy archived 2026-12-04, July 2026 rose from 296,797 to 301,771, 1.7 percent, and June 2026 from 307,768 to 308,208, 0.1 percent; no earlier month differs. Against this note's October reading, a copy that was not kept (§7), September 2026, the newest month on 2026-10-15, rose from 296,792 to 301,196, 1.5 percent (New Haven from 25,512 to 25,817), while July 2025, March 2026, April 2026 and June 2026 are unchanged from the figures recorded here in October. So a month's first figure ran 1.5 to 1.7 percent low both times one was seen, and October 2026 (295,899) is a first figure. The newest three months carry no flag (decided 2026-12-03).
- **Suppression.** "a count of zero is used for counts less than five". No town's TP09 cell is 0 in any month. The smallest is Union, 5 in July 2026 and 6 in August and September 2026. No program's cell prints 1 to 4 in the file of 2026-12-22, and cells of 5 are printed (Union's, and 138 of TBA's), so the floor is where the metadata puts it (checked 2026-12-24). Suppression therefore affects `Unknown` and the TBA rows so far: 13 to 32 cells a month, 12 to 31 of them TBA's. A cell printed as 0 leaves its unit's sum short by up to four persons. The parser leaves the cell out, keeps the unit's sum and flags it `omits_withheld`, as well as `derived` on a region (decided 2026-12-03, the ruling for Massachusetts: flag and keep). The file has no flag column and the metadata's only word on it is the sentence quoted, but the evidence is that a 0 holds one to four people, not none, and the parser's statewide check reads it so. The file has a row only where someone received the code: TBA's rows come and go by town (25 to 57 a month), and `Unknown` has a TP09 row in 29 of the 46 months and none in the other 17. Every town has a TP09 row in every month, which shows only that every town has some SNAP recipients. And in the seven programs of the statewide file that have one code each (SAGA, SAGA Funeral, State Supplement, Refugee Cash, CHCPE, ConnTRANS, Social Work Services), the statewide figure less the town file's printed cells is 1.08 to 2.87 per cell printed 0 in every month, never under one, as it could be if many 0 cells held no one.
- **Count basis.** Persons who "received benefits … in that calendar year and month", not a month-end count. The series runs up to 1.8% above FNA (see §5). The statewide program series `sx77-vjbh` gives 359,811 for July 2025, 247 above the TP09 sum and 57 above the TP09 and TBA counts printed, within what the 21 cells printed 0 can hold (§4).
- **Address method.** The metadata reports two changes in how a recipient's town is assigned (October 2016 and March 2017). Both are before the window.
- **Geography.** Towns, not counties (§3); the Census county equivalent has also changed.
- The dataset title carries the year span ("CY 2023-2026") and the id `g7bd-zbqw` may be superseded when 2027 starts. Re-check the catalog each January. On 2026-12-04 the catalog lists it as current (data updated 2026-11-10) and lists no successor. The "CY 2012-2022" entry this note took for a twin of a statewide monthly dataset (`tjqh-fx92`) is a chart, updated on the same day as the datasets, and the statewide monthly datasets created in September 2018 (`sx77-vjbh` among them) are titled "CY 2012-2026", so those titles have been changed in place under one id. Whether this dataset's will be is not known.
- **Which copy is read.** `parse ct` reads the newest archived copy of the town file for every month, so the months the Department restates carry the latest refresh, and the statewide file archived with it.

## 7. Download check

On 2026-10-15 `g7bd-zbqw.csv` was downloaded from `https://data.ct.gov/api/views/g7bd-zbqw/rows.csv?accessType=DOWNLOAD` with curl and the project agent into `/tmp`:
- Size 19,543,009 bytes, sha256 `bd1197bc8f5afb4842efd4d253948ce6c5b0227a2a783f06677ee62eb9ed5296`. That copy was not archived.
- `Content-disposition: attachment; filename=DSS_-_People_Served_by_Town_and_Type_of_Assistance__TOA__by_Month_-_CY_2023-2026.csv`.

On 2026-12-04 `snap-panel fetch ct` archived the export, `https://data.ct.gov/api/v3/views/g7bd-zbqw/export.csv`:
- 23,502,042 bytes as served, sha256 `b8714eb40bf2c699d49100880050669b515cafad082dab1cb0cd8a95e17ee959`; stored gzipped as `data/raw/ct/2026-12-04/g7bd-zbqw.csv.gz`, 1,926,677 bytes, sha256 `428f5d7d494ee2e2dad5e8f3d7fcee4abbcb96cf7c4c028d2f4d5a8a0e1fc0da`, which is the hash the fetch log and the panel's rows carry.
- `Content-Type: text/csv; charset=utf-8`, no `Content-disposition`, and a `Last-Modified` that is the time of the request.
- The metadata JSON is archived beside it (15,962 bytes). It carries view and download counters, so it is stored only with a new copy of the CSV.

On 2026-12-04 at 20:12 UTC `fetch ct`, now taking both datasets, archived the statewide export `https://data.ct.gov/api/v3/views/sx77-vjbh/export.csv` as served, `data/raw/ct/2026-12-04/sx77-vjbh.csv`, 77,382 bytes, sha256 `edf9114b0d53a2e86865ff4a8dae01c70062b08b3620721826b938ce2f8df398`, `Content-Type: text/csv; charset=utf-8`, with its metadata (`https://data.ct.gov/api/views/sx77-vjbh.json`, `sx77-vjbh.meta.json`, 12,749 bytes) under the same rule as the town file's. The town export, refetched in the same run, was unchanged and is logged with `stored: false`. Lines verbatim:

```
"year_month","program","active_recipients"
"2012-01","SNAP","416,660"
"2012-09",,"0"
"2025-07","SNAP","359,811"
"2026-10","SNAP","296,067"
```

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

1. `fetch ct` archives the full CSV export gzipped, a new copy whenever its bytes differ, because the file is overwritten in place and the newest three months are revised, and in the same run the statewide export `sx77-vjbh` as served, both or neither: a pair that fails the statewide check (§4) is refused. `fetch census-ct` archives the Census town file once. Adding `fetch ct` to the weekly scheduled fetch was decided on 2026-12-03 and is not yet done; issue #7 tracks it. `parse ct` refuses a copy whose last month is earlier than that of the copy archived before it.
2. Read `toa == 'TP09'` and `toa == 'TBA'` as `persons` and add them (§4, decided 2026-12-04). A `toa` or description that names SNAP and is neither of the two stops the parse, and so does a TBA row in a month with no TP09 rows.
3. Expect 169 towns plus `Out of State` in every month, and optionally `Unknown`. Raise on any other name, on a missing town, on a repeated town-month, on a file that does not start in January 2023 or skips a month.
4. Sum the towns' TP09 and TBA to the nine planning regions with the Census file, never a list in code: units `ct:09110` to `ct:09190`, `county_fips` the region's code, name the region's Census name, every row flagged `derived`. A cell printed as 0 is left out of the sum and its region's row also carries `omits_withheld`.
5. `Out of State` is `ct:out_of_state` and `Unknown` is `ct:unknown`, both with no county, each its TP09 plus TBA. One whose every cell prints 0 is null with `suppressed`; one with a cell printed 0 beside a printed count keeps the count and carries `omits_withheld`; a month with no `Unknown` row gets a null `not_reported` row.
5a. The statewide file's "SNAP" row for each month is `ct:state`, named "Statewide", with `state_total`, its `vintage` and `raw_sha256` those of the statewide copy (the newest archived by the town copy's fetch date). Every month of the town file must pass the check in §4, or the parse stops with the month named. The statewide file's header, a program other than "SNAP" that names SNAP, a malformed month, a count that is not a positive whole number and a repeated month are refused.
6. Reconcile against FNA persons. Households and benefits are not available.
7. Re-check the catalog for a successor dataset when the "CY 2023-2026" id stops updating.
