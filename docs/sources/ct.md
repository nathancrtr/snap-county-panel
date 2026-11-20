# Connecticut (ct) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US).

## 1. Index and file discovery

- The source is a Department of Social Services (DSS) dataset on the state open-data portal (Socrata), not a page on DSS's own site: "DSS - People Served by Town and Type of Assistance (TOA) by Month - CY 2023-2026", id `g7bd-zbqw`. Landing page: https://data.ct.gov/d/g7bd-zbqw, which redirects (200) to https://data.ct.gov/Health-and-Human-Services/DSS-People-Served-by-Town-and-Type-of-Assistance-T/g7bd-zbqw . Metadata (https://data.ct.gov/api/views/g7bd-zbqw.json) gives attribution "Department of Social Services", "Update Frequency": "Monthly", "Temporal Coverage": "2023-2026", "Geographic Unit": "Municipality". Rows were last updated 2026-10-13 (`rowsUpdatedAt` 1791915625; CSV `Last-Modified: Tue, 13 Oct 2026 18:20:15 GMT`).
- How it was found: the Socrata catalog API, `https://api.us.socrata.com/api/catalog/v1?domains=data.ct.gov&q=town&limit=200` (and `q=SNAP`, `q=Social%20Services`). There is one file, so there is no URL pattern to guess. It is the whole series and is replaced in place each month.
- Full download: `https://data.ct.gov/api/views/g7bd-zbqw/rows.csv?accessType=DOWNLOAD`. Filtered queries go to the SODA endpoint `https://data.ct.gov/resource/g7bd-zbqw.json` with `$where=toa='TP09'`. Both returned 200 to the project agent.
- Related DSS datasets in the same catalog that are **not** panel sources:
  - `sx77-vjbh` "DSS Program Participation by Month CY 2012-2026" is statewide only (`year_month`, `program`, `active_recipients`; "SNAP" 359,811 for 2025-07). It is an FNA-independent statewide check.
  - `vvvu-dkxn` "People Served by Town and Program, 2015-2025" and `2fq6-ae4m` "... Type of Assistance (TOA), 2015-2025" are annual by town (not opened beyond their catalog titles).
  - `968h-qbja` "Average Assistance Units and Recipients by Town, 2003-2014" ends before the window.
- Not checked: whether portal.ct.gov/dss publishes any SNAP town table of its own.

## 2. Format

CSV (19,543,009 bytes, 292,703 lines including the header) or JSON through the SODA API. It is long format, one row per year × month × TOA × town, covering every DSS type of assistance (HUSKY/Medicaid codes, TFA, SAGA, SNAP and others). SNAP is the subset `toa = TP09`. No PDF and no dashboard is involved.

## 3. Geography

- Towns (municipalities), not counties. For `TP09` there are 171 distinct `township` values: Connecticut's 169 towns (Andover … Woodstock) plus `Out of State` and `Unknown`. Each of the 169 towns and `Out of State` appears in all 45 months. `Unknown` appears in 28 months and is always 0. Checked with a SODA `$group=township` query and with the downloaded CSV.
- Names are title case ("East Hartford", "Out of State"). There is no FIPS code in the file, so the parser must match on the name.
- Mapping to counties is a major hazard. Connecticut counties have no government role (not re-checked here). The repository's Census list (`data/raw/census_county_codes/2026-10-02/national_county2020.txt`) has the 8 historical counties, 09001 Fairfield … 09015 Windham. BLS LAUS (`data/raw/bls_laus_county/2026-10-03/la.area`) reports Connecticut by 9 planning regions instead, `CN0911000000000` "Capitol Planning Region, CT" … `CN0919000000000` "Western Connecticut Planning Region, CT", and also has town series (e.g. `CS0977830000000` "Union town, CT"). Towns nest in both the old counties and the planning regions, so the town data can be rolled up either way. That needs a town→county and town→planning-region crosswalk, which was not fetched. Matching the labour-market data probably favours planning regions, or using the town LAUS series directly.
- `Out of State` (355 in July 2025) is not a geographic unit within the state and cannot be assigned to any county.

## 4. Measures

- Columns verbatim: `year,month,toa,township,description,count`.
- SNAP rows: `toa` = `TP09`, `description` = "SNAP - Supplemental Nutritional Assistance Program - Federal". `count` is **persons**: per the metadata, "number of active recipients who received benefits from a type of assistance (TOA) in that calendar year and month".
- A second SNAP code, `TBA`, "SNAP TBA - Transitional Benefits Alternative", is small: 190 persons statewide in July 2025, in 33 town rows, some of them 0 (suppressed). A recipient in more than one TOA is "counted more than once", so TP09 and TBA may overlap. Whether they do was not confirmed.
- No households, no cases and no benefit dollars at town level. Persons only.

## 5. Months

- From the SODA `$group=year,month` query on https://data.ct.gov/resource/g7bd-zbqw.json, cross-checked against the CSV:
  - Earliest: January 2023. Latest: **September 2026** (TP09 sum 296,792).
  - 45 consecutive months, no gaps.
- July 2025 is present: TP09 town sum 359,564; Hartford 37,825; Andover 113.
- 2026: January to September are all present. The June 2026 TP09 sum is 308,208.
- Months before 2023 are not in this dataset. They are out of the panel window, so the Wayback Machine was not searched.
- Comparison with FNA (`FY25.xlsx`/`FY26.xlsx` in `data/raw/fns_state_monthly/2026-10-02/snap-zip-fy69tocurrent-9.zip`, Connecticut, persons column):
  - July 2025: 359,564 against FNA 356,394 (ratio 1.009).
  - June 2026: 308,208 against FNA 304,528 (1.012).
  - April 2026: 312,886 against FNA 308,862. The step down from March 2026 (326,434) appears in both series.

## 6. Hazards

- Fetch: no blocking. The project agent got 200 from the catalog API, the metadata, the SODA endpoint, the landing page and the CSV. No browser agent was needed. The server is nginx, with no Cloudflare challenge seen.
- **Revisions.** The metadata says: "DSS will continue to refresh the monthly enrollment data for three months, after which time it will remain static … In the event of a significant change in enrollment data, the Department may republish reports". The single CSV is overwritten in place, so the archive needs a dated copy of every pull. The last three months should be treated as provisional.
- **Suppression.** "a count of zero is used for counts less than five". No town's TP09 cell is 0 in any month. The smallest is Union, 5 in July 2026. Suppression therefore affects only `Unknown` and the TBA rows.
- **Count basis.** Persons who "received benefits … in that calendar year and month", not a month-end count. The series runs about 1% above FNA (see §5). The statewide program series `sx77-vjbh` gives 359,811 for July 2025, close to the town sum but not equal to it.
- **Address method.** The metadata reports two changes in how a recipient's town is assigned (October 2016 and March 2017). Both are before the window.
- **Geography.** Towns, not counties (§3); the Census county equivalent has also changed.
- The dataset title carries the year span ("CY 2023-2026") and the id `g7bd-zbqw` may be superseded when 2027 starts. Re-check the catalog each January. The catalog also lists a "CY 2012-2022" twin of the statewide monthly dataset (`tjqh-fx92`), which suggests DSS splits datasets by period.

## 7. Download check

`g7bd-zbqw.csv` was downloaded from `https://data.ct.gov/api/views/g7bd-zbqw/rows.csv?accessType=DOWNLOAD` with curl and the project agent into `/tmp`:
- Size 19,543,009 bytes, sha256 `bd1197bc8f5afb4842efd4d253948ce6c5b0227a2a783f06677ee62eb9ed5296`.
- `Content-disposition: attachment; filename=DSS_-_People_Served_by_Town_and_Type_of_Assistance__TOA__by_Month_-_CY_2023-2026.csv`.

Lines verbatim:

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

1. Fetch the full CSV (or SODA JSON with `$where=toa in('TP09','TBA')`) and archive each pull dated, because the file is overwritten in place and the last three months are revised.
2. Keep `toa == 'TP09'` as `persons`. Carry `TBA` as a separate extra measure (`persons_tba`) rather than adding it in, because overlap is unconfirmed.
3. Expect 169 towns plus `Out of State` in every month, and optionally `Unknown`. Raise on any other name or on a missing town. Flag `count == 0` as `suppressed` (<5).
4. Roll towns up with a town→county crosswalk (8 Census 2020 counties) and/or a town→planning region crosswalk (9 regions, which LAUS uses). The crosswalk has to be built, from Census county-subdivision codes, before CT can enter the county panel. Keep `Out of State` and `Unknown` as non-county rows in the state total.
5. Reconcile against FNA persons. Expect a ratio of about 1.01 (any-time-in-month basis). Households and benefits are not available.
6. Re-check the catalog for a successor dataset when the "CY 2023-2026" id stops updating.
