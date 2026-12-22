# Illinois (il) — source verification

Checked 2026-10-02 (UTC). Agency: Illinois Department of Human Services (IDHS), Family
and Community Services. Publication: monthly "SNAP Data by Servicing Office" HTML pages.

## In brief

Reconciled 2026-10-07; the facts below were decided 2026-10-12. Illinois matches FNA from
July 2025 but differs by up to 4% before it: the July 2025 rows carry `series_break` (a
specialty row, `il:specialty`, appears; Cook is present in every month) and the earlier rows
`before_series_break`.

Illinois units are DHS offices: 21 serve one county, 32 serve several (`county_fips` null,
members in `crosswalk/il.py`), Cook is one row.

## 1. Index and file URLs

- Index: `https://www.dhs.state.il.us/page.aspx?item=56952` ("SNAP Data"), which links
  one page per year: SNAP Data 2026 `item=177664`, 2025 `item=171902`, 2024 `item=164509`,
  2023 `item=149851`, 2022 `item=141816`, 2021 `item=130327`, 2020 `item=124711`, 2019
  `item=118314`, … 2011 `item=56953`.
- Year pages list months as links titled "<Month> <Year> - SNAP Data by Servicing
  Office". Item numbers are arbitrary (no pattern), so discovery is index → year → month.
  Examples: July 2025 `https://www.dhs.state.il.us/page.aspx?item=174387`; August 2026
  (latest) `https://www.dhs.state.il.us/page.aspx?item=180604`; June 2026 `item=179702`.

## 2. Format

HTML tables, machine-readable with an HTML parser. Each month page has a `<table
summary="SNAP Cases and Persons July 2025">` with `<thead>` columns `Office Number |
Office | Households | Persons`, a second table `Office Number | Office | Office
Consolidated With` (31 closed county offices and the office they merged into), and on
some months a third table `Specialty Offices` (`Office Number | Office Name`: 163
Medical Field Operations Downstate, 180 IHFS Bureau of All Kids, 197 Stroger, 200
Medical Field Operations North, 209 Special Units, 238 Central Office, 244 Medical Field
Operations Central). The August 2026 page has only the first two tables.

## 3. Geography

Servicing offices (Family Community Resource Centers), not counties: 53 numbered
downstate office rows (010 Adams County FCRC … 115 Madison County East Alton FCRC), then
summary rows `DOWNSTATE`, `COOK COUNTY` (one row for all of Cook, including Chicago),
`SPECIALTY OFFICES` and `TOTAL STATE`. Several offices cover more than one county (Mid
Illinois FCRC 024 = Coles, Douglas, Edgar, Effingham, Moultrie, Shelby; Peoria Woodford;
Kane County has two offices, Aurora 053 and Elgin 114; Madison County has Granite City
065 and East Alton 115). The consolidation table gives the many-to-one map for closed
offices but not the county-to-office map for the surviving ones; a crosswalk must be
built by hand from office names plus that table. Cook County is one unit.

## 4. Measures

Households and Persons only (SNAP cases and persons in the month), formatted with
thousands commas. No benefits, demographics, applications or timeliness on these pages.
Pre-2020 year pages carry annual tables and no month links. 2011 to 2017: two tables a
year, one for households and one for persons, with a row per county office (a county
whose office had closed prints "office closed and consolidated with ..." in place of
counts, 50 rows by 2017); the 2011 and 2012 tables split each month into `TOTAL` and
`NA-SNAP` (`NA SNAP` in 2012; the pages do not expand the abbreviation). 2018 and 2019:
one table by office number, the same 53 offices plus `DOWNSTATE`, `COOK COUNTY` and
`TOTAL STATE` as the monthly pages, with Households and Persons for each month, and a
list of consolidated offices.

## 5. Months available

- Monthly "by Servicing Office" pages: January 2020 to August 2026 (checked 2026-10-02;
  August 2026 posted). July 2025 present (TOTAL STATE 1,040,717 households, 1,887,917
  persons; August 2026: 787,374 and 1,435,561).
- 2011-2017: annual tables by county office and month (another format; a closed office's
  county carries no counts). 2018-2019: annual tables by servicing office and month, on the
  same 53 office numbers and summary rows as the monthly pages. None of these is archived
  or parsed.

## 6. Hazards

- Geography is offices; the FCRC network has consolidated over time (31 offices listed
  as consolidated). The office list could change inside the window; the parser should
  record the office set per month and flag additions or removals.
- Office names contain typos that vary by month ("Madions County Granite City FCRC",
  "St. Clari County FCRC" in June 2026); key on `Office Number`, not name.
  The page prints those two as "St. Clair County FCRC" and "Madison County Granite City
  FCRC" wherever it names them, the label of the other Madison County office included
  (`site/words.py` `DISPLAY_NAMES`, decided 2026-12-11), and the notes page says so. The
  units' ids keep the office numbers and the panel keeps no name. The build stops when the
  latest month's spelling is no longer the one listed.
- Whether `SPECIALTY OFFICES` persons are inside `TOTAL STATE` (they are: downstate +
  Cook + specialty = total in July 2025) matters for FNA reconciliation; specialty
  offices have no county.
- The third table (specialty office list) is present in some months and absent in
  others; do not require it.
- Pages are served with no `Last-Modified`; the site keeps old months as separate items,
  so revisions would appear as edits in place. Archive each page.
- Fetch: 200 for both user agents; no block. Table markup uses `<th scope="row">` for
  the office number cell and `<td>` for the rest.

## 7. Retrieval and structure check

Fetched the index, year pages and the July 2025 and August 2026 month pages with curl
and the project agent (HTTP 200, ~17 KB each). July 2025 page: `<h1>July 2025 - SNAP
Data by Servicing Office</h1>`; first table 58 rows: header `Office Number | Office |
Households | Persons`, 53 office rows such as `010 | Adams County FCRC | 7,896 |
14,745`, then `DOWNSTATE | | 531,032 | 1,005,188`, `COOK COUNTY | | 500,867 | 864,721`,
`SPECIALTY OFFICES | | 8,818 | 18,008`, `TOTAL STATE | | 1,040,717 | 1,887,917`; second
table 32 rows `Office Number | Office | Office Consolidated With` (`011 | Alexander |
Pulaski` …); third table 9 rows listing specialty offices. The August 2026 page has the
same first two tables (58 and 32 rows) and no third.

## Parser brief

1. Discover: fetch item 56952, follow "SNAP Data YYYY" links from 2023 (`FIRST_YEAR` in
   `fetch/il.py`), then each "<Month> YYYY - SNAP Data by Servicing Office" link; the month
   comes from the link text. The 2020 to 2022 year pages and their 36 month pages are not
   fetched.
2. Parse the table whose `summary` starts "SNAP Cases and Persons"; require header
   `Office Number, Office, Households, Persons`.
3. Rows with a three-digit office number → `source_unit_id` = number; rows DOWNSTATE,
   COOK COUNTY, SPECIALTY OFFICES, TOTAL STATE → checks (downstate = sum of numbered
   rows; total = downstate + Cook + specialty), stored as state_total rows, not panel rows.
4. Emit COOK COUNTY as unit `cook` with county_fips 17031; SPECIALTY OFFICES as a unit
   with null county.
5. Crosswalk module: office number → list of county FIPS, built from the office names
   and the consolidation table; multi-county offices get county_fips null and members
   listed.
6. Strip commas; counts are integers; raise on any non-numeric cell.
7. Reconcile persons against FNA Illinois; keep the office set per month and flag
   changes.

## Pipeline notes (2026-10-07)

Modules: `fetch/il.py`, `parse/il.py`, `crosswalk/il.py`, `commands/il.py`;
tests in `tests/test_il.py` against three archived month pages (January 2023,
July 2025, June 2026), the index, two year pages and six office-locator pages.

### Coverage

January 2023 to August 2026, 44 months, no gaps. Units: 53 offices
(`il:<office number>`), `il:cook` (17031), `il:specialty` (no county) and
`il:state` (TOTAL STATE, flag `state_total`). Measures: `households`,
`persons`. The office set and the consolidation table are the same in every
month (apart from "JoDavies"/"JoDaviess"), so no office opened or closed in the
window.

Corrections to sections 1 to 7 above:

- The year pages link February 2023 and February 2024 as "February 2023- Snap
  Data by Servicing Office" (no space, mixed case), and the 2024 page links
  February twice (`page.aspx?item=163479` and `?item=163479`).
- The table `summary` attribute is different almost every month ("January 2023
  Snap Data by Servicing Office", "SNAP cases and persons by FCRC", ...); the
  parser finds the table by its header row and the month by the `<h1>`.
- January 2023 prints "-" in the summary rows' name cell; February 2023 prints
  the summary rows as `<th colspan="2">Downstate</th>` in title case.
- SPECIALTY OFFICES is a row only from July 2025. Before that TOTAL STATE is
  DOWNSTATE plus COOK COUNTY.
- Section 3's Mid Illinois list is short by two: the office locator also sends
  Clark and Cumberland, and Piatt, to Mid Illinois (024), which serves eight
  counties.

### Office to county map

`crosswalk/il.py` `OFFICES`. Sources, all three agreeing except for Pope:

1. Office names on the month pages (51 counties).
2. The "Office Consolidated With" table on every month page (31 closed county
   offices; Moultrie is listed under Douglas, itself merged into Mid Illinois).
3. The IDHS office locator, `page.aspx?module=12&officetype=5&county=<County>`,
   archived for all 102 counties by `snap-panel fetch il --offices`. It is the
   only source for 19 counties: Calhoun (Jersey), Clark, Cumberland, Piatt (Mid
   Illinois), De Witt, Menard (Logan), Edwards (Wabash), Gallatin (Saline),
   Grundy (LaSalle), Hardin (Massac), Jasper (Crawford), Johnson (Union), Lee
   (Ogle), Monroe (Randolph), Putnam (Bureau), Scott (Morgan), Stark (Henry),
   Washington and Wayne (Jefferson).

`check_against_locator` was run over all 102 archived locator pages: every
county's FCRCs equal the offices the crosswalk lists for it, except Pope. The
consolidation table sends Pope to Massac (069); the locator lists Saline (090).
The crosswalk follows the table, which IDHS prints beside the counts, and
records the locator's answer in `LOCATOR_DISAGREES`. Both offices serve several
counties, so no unit's `county_fips` depends on it.

`check_crosswalk` (run on every parse) checks each FIPS against Census 2020 and
that the offices plus Cook cover all 102 counties. Result: 21 single-county
offices with a FIPS; 32 multi-county offices with `county_fips` null and
members listed. Kane has two offices (Aurora 053, which also serves Kendall,
null; Elgin 114, 17089) and Madison two (Granite City 065, 17119; East Alton
115, which also serves Bond, null). Elgin and Granite City carry their county's
FIPS but are only part of it. The locator is the map as of October 2026.

### Reconciliation against FNA (persons and households; IDHS publishes no benefits)

| period | persons ratio | households ratio | fns_gap months |
|---|---|---|---|
| Jan 2023 to Jun 2025 (30 months) | 0.961 to 1.041 | 0.988 to 1.041 | 21 persons, 19 households |
| Jul 2025 to Sep 2026 (15 months) | 0.9985 to 1.0014 | 0.9998 to 1.0003 | none |
| Oct and Nov 2026 | | | `fns_missing` |

July 2025: IDHS 1,040,717 households and 1,887,917 persons, equal to FNA
exactly. From July 2025 the sum equals FNA exactly in eleven of fifteen months;
the largest differences are August 2025 (+2,655 persons) and December 2025
(-2,633 persons). August 2023's 0.961 is an FNA spike (2,109,069 persons,
against about 2.0 million in the months either side); the IDHS series is
smooth there.

TOTAL STATE equals the sum of the emitted units in every month (no
`component_mismatch`), and DOWNSTATE equals the sum of the 53 offices in every
month.

### The July 2025 series break

Between June and July 2025 Cook fell 25,241 persons and the downstate offices
32,948, while SPECIALTY OFFICES appeared at 18,008 and FNA rose 18,173. The
IDHS total moved from 3.1% above FNA in June to an exact match in July. Some cases moved
out of the offices into the specialty row and the count itself changed
definition, so office figures before and after July 2025 are not like for
like. July 2025 is also the panel's baseline month.

### Flags

- `state_total` on `il:state`.
- `series_break` on every July 2025 row, and on an office's first month if a
  new office ever appears.
- `not_reported` on `il:specialty` before July 2025 (value null).
- `component_mismatch` on `il:state` if TOTAL STATE differs from the units'
  sum (never fires so far).

No new flags.

### What the parser refuses

An unknown or repeated office number; a printed name closer to another
office's names than to its own (catches renumbering, tolerates typos); a
changed column header; a summary row it does not know; a non-integer count; a
DOWNSTATE row that is not the sum of the offices; an office that disappears
from one month to the next; a missing month; a SPECIALTY OFFICES row before
July 2025 or missing after it; a consolidated-offices table that disagrees
with `CONSOLIDATED`; a month heading that disagrees with the year page's label.

### Open questions

- What changed in July 2025? Whether the earlier counts include cases FNA does
  not (such as pending or duplicate cases), or the specialty cases were spread
  across offices, is unconfirmed. Decided 2026-10-12: the earlier months stay in
  the panel, every row before July 2025 carries `before_series_break` (added by
  the panel builder), and the headline comparison excludes them.
- Pope County: decided 2026-10-12, the consolidation table (Massac) stands; the
  locator's answer stays recorded in `LOCATOR_DISAGREES`.
- The locator map is current. Whether any of the 19 locator-only counties
  moved between offices since January 2023 is unknown. The Wayback Machine holds a
  county page from 2023 on for two of them: Wayne (six captures from 2023-01-27; the
  first lists the Jefferson County office, as the crosswalk does) and Grundy (one,
  2025-04-09, not read). It holds none for the other 17 or for Pope (checked
  2026-12-04; issue #17).
