# Massachusetts (ma) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US). Checked again against the live site on
2026-12-04 UTC (the evening of December 3 in the US), when the files were first archived;
what that found is marked with the date below. In the panel from 2026-12-03.

## In brief

Massachusetts (47 monthly workbooks, 2023-01 to 2026-11, from the Department of
Transitional Assistance's list of caseload-by-ZIP-code reports, the last two archived
2026-12-23) has
households and persons for its 14 counties and for one row with no county, `ma:suppressed`,
the counts the report withholds statewide, and no benefit dollars. A county's figure is the
parser's sum of the report's ZIP-code rows for SNAP, ACTIVE and CLOSED together, because
the report counts cases and clients "that were active at any point for the reported
month". Against the FNA file archived 2026-12-22, over the 45 months FNA has (to September
2026), the state's sum, counties and withheld counts together, runs 0.989 to 1.015 of FNA
on persons (May 2026 and December 2025) with no `fns_gap`, and 0.987 to 1.012 on
households (the same two months) in every month but May 2025, at 0.968, the one `fns_gap`.
The state is below FNA in 41 of the 45 months on households and in 39 on persons. July
2025: 659,671 households against FNA's 662,282 (0.996) and 1,074,089 persons against
1,077,698 (0.997).

In May 2025 FNA prints 684,574 households between 665,980 in April and 663,156 in June,
while its persons run on evenly (1,084,257, 1,081,316, 1,079,234). The state's 662,752
households sit between its own April (665,611) and June (660,426). FNA's household figure
for that month stands above its neighbors; the cause is unconfirmed.

Every county value carries `omits_withheld`. The report blanks a ZIP-code row's count when
it is under 11 (under 12 from January to May 2023, as those workbooks say), cases and
clients each on their own, and every county has blank SNAP rows
in every month: 263 to 371 rows a month statewide, 323 in July 2025, of them 3 in Nantucket
and 4 in Dukes. The value is the sum of the rows the report prints. It is kept, not nulled,
and `suppressed`, which means a null, is not used. The report gives the withheld counts
only as statewide totals, in a text box headed "Suppressed Counts" that is drawn on the raw
data sheet and four or five others (§6): 1,086 to 1,694 SNAP cases and 812 to 1,516 SNAP
clients a month (July 2025: 1,406 and 1,105), which is 0.17 to 0.27 percent of the
households summed and 0.08 to 0.14 percent of the persons. The workbook's Metadata sheet
says these "should be added to the total cases and clients count per program". The panel
adds them as a row with no county, `ma:suppressed`, named Suppressed Counts as the box is
headed, so the state's sum is the counties' and the withheld counts together. The name is
the workbook's heading; the row is not the panel's `suppressed` flag, which marks a null.
The row is printed, not built, and leaves nothing out, so it carries no flag; the counties
keep `omits_withheld`, since the report does not say how much of the total is each county's.
The row adds up withheld cells, not people. A ZIP code's count of cases can be blanked
while its count of clients is printed (76 SNAP rows in July 2025, and never the other way
round), so the row's households run above its persons in every month, and it rises and
falls with how many cells are blanked: its change over time says nothing about
participation. Its page says both, in its label, and still prints its changes, since the
page has no rule for withholding a row's change.
Adding the row raised the ratios to FNA by 0.18 to 0.26 percentage points on households and
0.08 to 0.14 on persons, and changed no flag.

The workbook prints no statewide SNAP figure that includes the withheld counts. Wherever a
pivot's Grand Total is SNAP's (in 43 of the 45 workbooks; the July 2024 and May 2025 pivots
show another program, §6), it equals the 14 counties' sum of the printed cells exactly, and
no cell in any sheet equals that sum plus the box's figure (read in all 45 on 2026-12-04).
So the state's sum here matches the total the Metadata sheet describes, not a figure the
workbook prints.

**Foxborough and Wrentham** (checked in all 47 workbooks; decided 2026-12-24). The
parser counts the two towns in Norfolk County and not in Bristol, in every month
(`parse/ma.py` `MOVED_TOWNS`), and the two counties' persons and households carry `derived`.
The workbooks print `COUNTY` BRISTOL on every row of Foxborough (ZIP code 02035)
and Wrentham (02093, and 02070 from December 2023), in every month and for every program.
Both towns are in Norfolk County: the Census town file in the archive
(`census_popest_city`, `sub-est2025.csv`) lists 28 towns under Norfolk County, these two
among them, and 20 under Bristol County, and the workbooks print 26 town names under
NORFOLK and 22 under BRISTOL, the difference being these two. Until 2026-12-24 the panel
followed the workbook, so Bristol's figure held the two towns and Norfolk's left them out:
1,479 households and 2,415 persons in July 2025 (Foxborough 982 and 1,643, Wrentham 497 and
772, ACTIVE and CLOSED together, with the one row for 02070 blank). Over the 47 months the
two towns hold 1,245 to 1,558 households and 1,928 to 2,684 persons, which is 3.1 to 3.5
percent of Norfolk's households as the workbook's column gives them and 3.4 to 3.7 percent
of its persons, and 1.9 to 2.1 and 1.9 to 2.2 percent of Bristol's.

The move restated 188 published values: the persons and households of Bristol and Norfolk
in each of the 47 months, and no other row. In July 2025 Norfolk went from 44,296
households and 69,190 persons to 45,775 and 71,605, and Bristol from 71,793 and 118,786 to
70,314 and 116,371. Norfolk gains in each month exactly what Bristol loses, so the sum of
the 14 counties, the state's sum, and the comparison with FNA are the same as before. Each
county's change from July 2025 is nearly the same either way: to November 2026 Norfolk's
persons fall 19.96 percent by the workbook's column and 19.97 percent with the towns added,
and Bristol's 19.76 and 19.75. From 2026-12-24 Bristol and Norfolk no longer equal the
workbook's own `County Summary` in a month when that sheet is filtered to SNAP; the other
twelve counties do.

The rows moved are the towns' SNAP rows, printed and blank alike. A blank row of theirs
(02070 in every month it appears, and 02093's CLOSED row, blank in cases in eight months and in clients in three of them) is now one of the
rows Norfolk's sum leaves out, and no longer one of Bristol's. Both counties had other blank
rows in every month, so `omits_withheld` is on the same rows as before. The parse stops if
a workbook prints a county other than BRISTOL on a row of either town, in any program, or if
it pairs one of the towns or one of the three ZIP codes otherwise. The first of those means
that DTA has changed its coding, and a person then decides how the months before and after
it are to be read.

The parse also stops at a month with no ACTIVE SNAP row for Foxborough's 02035 or for
Wrentham's 02093 (`MOVED_EVERY_MONTH`), because Norfolk's sum would then be short by 1,242
to 1,852 or by 597 to 771 clients with nothing to say so. Each has an ACTIVE row with a
printed count, and a CLOSED row, in all 47 workbooks. The rule is by ZIP code and not by
town, so a month that kept Wrentham's 02070 and lost 02093 is refused. Two kinds of row are
not required. 02070 has no row from January to November 2023, an ACTIVE row from December
2023 that is blank in all 36 months, and a CLOSED row in March 2026 only. A CLOSED row of
the other two is not required either: no SNAP row in the 47 workbooks prints a zero, and
02070 has a CLOSED row in one of its 36 months, so a ZIP code with no closed case in a
month appears to have no row.

No other town is under the wrong county (§3). The cause is not the office: Foxborough and
Wrentham are served by the Taunton office, and so is Plainville, a Norfolk County town the
workbook does print under NORFOLK (`LOCAL_OFFICE`, read in August 2023, July 2025 and
November 2026). FNA's county file gives Massachusetts as one statewide
row (`MA EBT DEPT OF PUBLIC WELFARE`), so it does not show where FNA counts the two towns.
DTA has not been asked.

There is no series break. `scripts/check_series_continuity.py`, run at August 2023, where
the workbook's layout changes, and at June 2023, where the smallest printed SNAP count
goes from 12 to 11, shows no county far from its own history and a step in the ratio to
FNA inside its usual monthly movement.

Decisions (2026-12-03, and 2026-12-04 where marked):

- The unit is the county. The parser sums the rows below it, and the sums are not flagged
  `derived`, because every row names its county. Bristol's and Norfolk's are the exception
  from 2026-12-24: the rows of Foxborough and Wrentham name Bristol and are counted in
  Norfolk (above), so the two counties' sums are the parser's own and carry `derived`.
- A county sum that leaves out blanked rows keeps its value and carries `omits_withheld`
  (`src/snap_panel/site/dictionary.py`).
- Ruled 2026-12-04: the statewide withheld totals are added as a row with no county, so the
  state's sum equals the department's own total.
- Found on 2026-12-04, in all 45 workbooks: the workbook prints no total that includes the
  withheld counts (every SNAP Grand Total is the sum of the printed cells, and no cell equals
  that sum plus the box). Its Metadata sheet says of them: "These counts were included in the
  special information box and should be added to the total cases and clients count per
  program." The state's sum here is that addition, not a figure the workbook prints.
- The row is `ma:suppressed`, named "Suppressed Counts" as the box is headed, as
  Connecticut's `ct:out_of_state` and Vermont's `vt:unknown` are named as their sources print
  them; it has no flag, and the counties keep `omits_withheld`. `state-notes.yaml` names it
  as Massachusetts's `withheld_row`, so the state's month table leaves the counties' note
  that they leave out withheld counts to their own pages.
- The window starts in January 2023. The list page links 62 earlier months, November 2017
  to December 2022, which are not fetched (§5); they stay out (decided 2026-12-04).
- Only the sheet `Reported Month Caseload Data ` is read, never a pivot (§6).
- `fetch ma` is to join the weekly scheduled fetch. This is pending: the job changes after
  the pull requests adding states merge, and issue #7 tracks it. It downloads every month
  again, since DTA replaces files in place, and a workbook is stored only when its bytes
  changed. The list page is stored only when the documents it lists changed (§1). So each
  run downloads every workbook in the window, 45 on 2026-12-04 (41,453,273 bytes, with a
  276,037-byte page, about 42 MB), and adds a line to `fetch_log.jsonl` for each workbook,
  stored or not, and one for the page when it is stored: 46 lines on 2026-12-04. DTA keeps
  every month back to November 2017 on the page. The fetch stays weekly (decided
  2026-12-04).

The parser emits the two totals only. The ACTIVE and CLOSED parts (July 2025: 639,083 and
19,182 cases) stay in the archived workbooks and are not panel measures; the workbook
does not define the member status beyond its name (§4). Read against FNA, ACTIVE alone is
within 2 percent of FNA's figure in none of the 44 months, and ACTIVE plus CLOSED in all
but May 2025's households; the sum's ratio to FNA rises with CLOSED's share of the month
(§6).

## 1. Index and file discovery

- Landing page: https://www.mass.gov/lists/department-of-transitional-assistance-caseload-by-zip-code-reports ("Department of Transitional Assistance caseload by zip code reports", Department of Transitional Assistance, DTA). It has year sections "2026 caseload reports" down to "2017 caseload reports", plus "2020 caseload reports - special release". The page text says: "Below are monthly reports that provide caseload numbers sorted by zip code." and "May 2021 Update: DTA Zipcode Report now includes household and client count broken down by County." The DTA org page (https://www.mass.gov/orgs/department-of-transitional-assistance) does not link to the list; it was found by web search.
- Links follow the pattern `https://www.mass.gov/doc/caseload-by-zip-code-report-<month>-<yyyy>/download`, with the full lower-case month name, e.g. https://www.mass.gov/doc/caseload-by-zip-code-report-july-2025/download and https://www.mass.gov/doc/caseload-by-zip-code-report-august-2026/download. Each year also has `https://www.mass.gov/doc/dta-annual-caseload-summary-zip-code-report-<yyyy>/download` (2017 to 2025).
- The link text is "Caseload by zip code report - <Month> <YYYY>" from 2022-11 on, and "Caseload by zip code report-<Month> <YYYY>" (no spaces) earlier. November 2021 has two entries, one "with the current month data".
- The `/download` URL returns the file directly (200, no redirect). The server's file name comes in `content-disposition`, e.g. `DTA_ZIPCODE_Report_JUL_2025.xlsx`, `DTA_ZIPCODE_Report_JAN_2023.v2.xlsx`, `DTA_ZIPCODE_Report_SEPT_2023.v1.xlsx`, `"DTA_ZIPCODE_Report_MAY_2023.v1 1.xlsx"`. These names are irregular. Take the month from the index link text (or from `CYCLE_MONTH` in the file), not from the file name.
- Discovery: scrape the list page for `/doc/caseload-by-zip-code-report-` links. The slug pattern held for all 44 months from 2023-01 to 2026-08. `caseload-by-zip-code-report-september-2026/download` returned 404 on 2026-10-15.
- **2026-12-04.** September 2026 is on the page (`DTA_ZIPCODE_Report_SEP_2026.xlsx`, 959,668 bytes, last-modified 2026-10-19), and the slug pattern holds for all 45 months from 2023-01. October 2026 is not posted: its slug answers 404 (an HTML page of 87,686 bytes) to the project agent, and 403 (14,062 bytes) to the browser agent `fetch/archive.py` tries second, so on this site a refusal of the second agent says nothing about the first. Before the window the slugs are not regular (`caseload-by-zip-code-report-april-2019-3`, `-august-2019-0`, `-june-2019-0`, `-october-2018-0`, `-december-2018-0`), which is why the fetcher takes the month from the link text and never builds an address.
- The page lists 119 documents on 2026-12-04: the 45 months of the window; 63 links for the 62 months from November 2017 to December 2022 (November 2021 twice); the two "SNAP caseload by zipcode report" special releases of April and May 2020; and nine yearly summaries, 2017 to 2025 (`DTA_ZIPCODE_Report_HISTORICAL.<yyyy>.v1.xlsx`). All 74 outside the window answered a HEAD request with 200 and the workbook content type. One link text in the 2018 section is irregular: "Caseload by  zip code report July-2018" (two spaces, a hyphen before the year).
- The list page's HTML is 276,037 bytes. It names its style sheets and scripts by hashed addresses that each end in a token (`&tpdwg8` on 2026-12-04), so its bytes can change with no change to the reports. The fetcher therefore stores the page only when the documents it lists (addresses and link texts) differ from those in the last archived copy.

## 2. Format

- XLSX only. The list shows "(English, XLSX 936.42 KB)" for August 2026; every month from 2017 is XLSX, listed at 374.72 KB to 1.06 MB. There is no PDF or CSV.
- Each workbook is an Excel report built on pivot tables, with slicers, charts and text boxes. openpyxl reads it, with the warning "Slicer List extension is not supported and will be removed".
- Two layouts are used within the window:
  - **Layout A, 2023-01 to 2023-07.** Sheets `Report Cover`, `Instructions`, `Table of Contents`, `Dashboard`, `County Caseload Summary`, `Cases & Clients by ZIP Code`, `Cases & Clients by City-Town`, `Program-Breakdown`, `Reported Month Caseload Data ` (trailing space), `Cases by Member Statuses`, `Metadata`. May, June and July 2023 also have a `Sheet1` (2026-12-04; the first version of this note named July only).
  - **Layout B, 2023-08 to 2026-09.** Sheets `Report Cover`, `Instructions`, `Table of Contents`, `Report Dashboard`, `City-Town Summary`, `Postal ZIP Codes Summary`, `County Summary`, `DTA Local Offices Summary`, `Reported Month Caseload Data ` (trailing space), `Metadata`, plus a hidden `Sheet6`. September 2025 also has a `Sheet1`.
- In both layouts the sheet `Reported Month Caseload Data ` is a flat table, one row per program × city × member status × ZIP. It is about 2,700 to 2,800 rows: 2,777 rows in July 2025, with columns `CYCLE_MONTH, AU_PGM_CD, CITY, MEMB_STAT_CD, ZIP_CODE, COUNTY, CASES, CLIENTS` and, in layout B, `LOCAL_OFFICE`. The summary sheets are pivot tables over this table.
- Read in all 45 archived files (2026-12-04): 2,702 to 2,830 data rows, of which 1,114 to 1,160 are SNAP (1,138 in July 2025); no program, city, status and ZIP code repeats; `CYCLE_MONTH` is a date cell, `ZIP_CODE` five-digit text, the counts whole numbers or empty. The data rows are followed by a few hundred empty rows. From January 2024 every file has one stray cell beside the table, a single space in P11, which the parser reads past; any other filled cell there stops it.
- Text boxes (in `xl/drawings/drawing*.xml`, not in cells) hold the cover text, the instructions and a "Special Information" box with statewide suppressed counts (§6).

## 3. Geography

- 14 counties in every month checked (all 44 files, and all 45 on 2026-12-04): BARNSTABLE, BERKSHIRE, BRISTOL, DUKES, ESSEX, FRANKLIN, HAMPDEN, HAMPSHIRE, MIDDLESEX, NANTUCKET, NORFOLK, PLYMOUTH, SUFFOLK, WORCESTER. The `COUNTY` column holds no other value: no unknown, out-of-state or blank county.
- These names match one to one the 14 Massachusetts counties in the Census 2020 file (https://www2.census.gov/geo/docs/reference/codes2020/national_county2020.txt, as archived in the repo, `MA|25|001|…|Barnstable County` … `MA|25|027|…|Worcester County`). No unit spans counties. The county is the one the workbook prints for the row's ZIP code, except for the rows of Foxborough and Wrentham, which the parser counts in Norfolk (*In brief*, 2026-12-24). The Metadata sheet calls the column "Massachusetts County of residence", but in all 45 files no SNAP ZIP code appears under two counties (654 ZIP codes in all), and a row whose city lies in another county takes its ZIP code's county: city CAMBRIDGE, ZIP 02163, county SUFFOLK (29 clients in January 2023); WESTPORT, 02381, PLYMOUTH; NANTUCKET, 02552, DUKES (2026-12-04). A ZIP code that crosses a county line is counted whole in one county.
- **Every town and ZIP code against Census geography (2026-12-24).** The 47 workbooks print 335 city or town names, all programs together. All but one are names of the 351 cities and towns in the Census file in the archive (`data/raw/census_popest_city/2026-12-22/sub-est2025.csv`, county subdivisions); the one, MANCHESTER, is the file's Manchester-by-the-Sea, and its rows are under ESSEX, its county. Sixteen other Census towns have no row in any month. Six city and ZIP code pairs are printed under a county other than the Census town's: Foxborough 02035, Wrentham 02093 and Wrentham 02070 under BRISTOL, where the towns are in Norfolk County (*In brief*); and the three rows named above, Cambridge 02163 under SUFFOLK, Westport 02381 under PLYMOUTH and Nantucket 02552 under DUKES (the last in 24 months, to December 2024). Foxborough and Wrentham have no row under any other county, so they are whole towns under the wrong county, and the parser moves them; Cambridge, Westport and Nantucket each have their other rows under their own county, so those three are single rows whose city and ZIP code disagree, and they are small (Cambridge 02163 prints at most 15 cases and 38 clients in a month; the other two print no SNAP count in any month).
- The ZIP codes were also set beside the Census Bureau's 2020 ZIP Code Tabulation Area to county relationship file (`tab20_zcta520_county20_natl.txt`, downloaded 2026-12-24 for this check and not archived, since the pipeline does not read it). Of the workbooks' 654 ZIP codes, 536 are tabulation areas. For 534 of them the workbook's county holds part of the area, 02163 among them, which lies in Suffolk County. The two others are 02035 and 02093, which lie wholly in Norfolk County. Twenty-three areas cross a county line; in each the workbook's county is the county of the town it names, and in three (01434 Ayer, 02467 Newton and 02543 Falmouth) that county holds the smaller part of the area by land and water. The other 118 ZIP codes, post office boxes and the like, have no tabulation area and were checked by town only.
- Finer units are in the same file: ZIP code (615 SNAP ZIPs in 2026-08, 626 in 2023-01), city/town, and from layout B the DTA local office (e.g. "Springfield/Center TAO - DTA", "EOHHS - Chelsea Center").
- The county is the row's `COUNTY`, not its city's: January 2023 has a row for city NANTUCKET, ZIP 02552, in county DUKES (2026-12-04).
- Units are `ma:<county FIPS>` (`ma:25001` Barnstable to `ma:25027` Worcester), named as the Census file names the county, less " County" ("Barnstable"), where the report prints it in capitals (corrected 2026-12-04: the parser first kept the capitals, which reached the page).

## 4. Measures

- `County Summary` header (layout B), verbatim: title "Aggregated Total Counts of Cases and Clients by DTA's Programs differentiated by County Catchments for the Month of July 2025". Columns: `COUNTY`, ` CASES`, `% of CASES`, ` CLIENTS`, `% of CLIENTS` (the two count headers have a leading space). The last row is `Grand Total`.
- Layout A `County Caseload Summary`: title "Aggregated Cases and Clients Counts by County Statewide for the Month of January 2023". Columns: `County`, ` CASES`, ` CLIENTS`.
- Definitions from the `Metadata` sheet (July 2025), verbatim:
  - `CASES`: "Case refers to the number of Massachusetts Head of Households that received benefits. A case can interchangeably be referred to as an Assistance Unit (AU)." These are households.
  - `CLIENTS`: "A Client refers to a Massachusetts resident who received benefits." These are persons.
  - `TOTAL CASES`: "Aggregated total counts of cases that were active at any point for the reported month."
- `AU_PGM_CD` takes the values `SNAP`, `TAFDC` and `EAEDC`. `MEMB_STAT_CD` takes `ACTIVE` and `CLOSED`. The Metadata sheet's whole entry for it is "Member status code"; it does not say when a case counts as closed.
- SNAP counts per county = sum of CASES and CLIENTS over rows with `AU_PGM_CD == 'SNAP'`, both statuses. Where the `County Summary` is SNAP-filtered (e.g. July 2025), its figures equal this sum exactly, county by county. In July 2025 the 14 county sums are 658,265 cases and 1,072,984 clients (`Grand Total`). Of these, ACTIVE is 639,083 cases and 1,040,563 clients; CLOSED is 19,182 cases and 32,421 clients.
- No benefit dollars. There is no ABAWD measure.

## 5. Months

- **2026-10-15, superseded by the next item.** Online: November 2017 to August 2026. The 2018 section has no July 2018 link. The panel window 2023-01 to 2026-08 is complete: all 44 monthly files were downloaded (200) and each holds a single `CYCLE_MONTH` equal to its label.
- **2026-12-04.** Online: November 2017 to September 2026, with no month missing. The 2018 section does link July 2018, under the text "Caseload by  zip code report July-2018" (served as `FINAL_ZIPCODE_July_2018.xlsx`, last-modified 2018-07-06; not opened). The window 2023-01 to 2026-09 is complete: 45 files, each with a single `CYCLE_MONTH` equal to its label. September 2026 has 546,568 SNAP cases and 865,166 clients.
- The 62 months before the window (and the yearly summaries) are still served and nothing on the page says older reports will be removed; the yearly summaries for 2017 to 2022 were last modified between April and June 2023. They are not archived, since the pipeline does not read them (AGENTS.md, `data/raw/` holds pipeline inputs only).
- July 2025: present (`DTA_ZIPCODE_Report_JUL_2025.xlsx`; SNAP 658,265 cases, 1,072,984 clients).
- **2026-10-15, superseded: September 2026 was posted by 2026-12-04 (above).** 2026: January to August are present. The latest is August 2026 (`DTA_ZIPCODE_Report_AUG_2026.xlsx`, last-modified 2026-09-22; SNAP 553,029 cases, 877,329 clients). September 2026 is not yet posted.
- The lag is about 3 to 8 weeks. Files are sometimes posted two months at a time: June and July 2025 both have last-modified 2025-08-12, August and September 2025 both 2025-10-28, January and February 2026 both 2026-04-03, and May and June 2026 both 2026-08-04.
- The Wayback Machine was not needed: the live site covers the whole window.

## 6. Hazards

- **The summary sheets are pivots saved with whatever slicer was last applied.** Their program filter changes from month to month:
  - 2023-01 to 2024-04: `County (Caseload) Summary` totals all three programs. For example, January 2023 `Grand Total` 710,798 cases = SNAP 646,656 + TAFDC 37,962 + EAEDC 26,180, per `Cases by Member Statuses`.
  - 2024-07: it shows EAEDC only (`Grand Total` 29,827 cases, 29,989 clients = EAEDC ACTIVE + CLOSED).
  - 2025-05: it shows TAFDC only (40,064 cases, 104,484 clients = TAFDC ACTIVE + CLOSED).
  - It equals SNAP in 2024-05, 2024-06, 2024-08 to 2025-04 and 2025-06 to 2026-08, and in 2026-09 (2026-12-04).
  - The title says "by DTA's Programs" in all cases. **Never read the summary sheet.** Aggregate `Reported Month Caseload Data ` filtered to `SNAP`.
- **"Active at any point" in the month, counted as the ACTIVE and CLOSED rows together.** Each month counts ACTIVE plus CLOSED. Reading a CLOSED row as a case that closed during the month rests on the status's name; the workbook does not define it (§4). Against the FNA file archived 2026-12-03 (`fns_state_monthly`; the first version of this note used the file of 2026-10-02), the DTA SNAP sums of the printed cells, without the withheld counts (for the state's sum with them, *In brief*), over 2023-01 to 2026-08 run 0.9846 to 1.0104 of FNA households, May 2025 apart, and 0.9874 to 1.0139 of FNA persons. July 2025: 658,265 / 662,282 = 0.9939 households; 1,072,984 / 1,077,698 = 0.9956 persons. The low month is May 2026 (0.9846 / 0.9874) and the high month December 2025 (1.0104 / 1.0139). Exception: May 2025 households are 0.9662 and persons 0.9978. FNA's household figure for that month (684,574) stands above its neighbors (665,980 in April, 663,156 in June); the cause is unconfirmed.
  - ACTIVE alone and ACTIVE plus CLOSED, read against FNA (2026-12-04, summed from the 45 archived workbooks' SNAP rows, blank cells left out, against the FNA file archived 2026-12-03, 44 months to August 2026). ACTIVE alone is within 2 percent of FNA in none of the 44 months on either measure: households 0.950 (August 2026) to 0.973 (March 2025) of FNA's, and 0.942 in May 2025; persons 0.946 (August 2026) to 0.975 (March 2025). ACTIVE plus CLOSED is within 2 percent in 43 months on households, all but May 2025, and in all 44 on persons.
  - CLOSED is 1.7 percent (February 2023) to 5.9 percent (December 2025) of the summed households, and 1.9 to 6.5 percent of the summed persons, in the same two months. ACTIVE alone falls further below FNA as that share rises (correlation −0.84 on households, May 2025 left out, and −0.89 on persons). ACTIVE plus CLOSED rises with it (correlation 0.53 on households, May 2025 left out, and 0.49 on persons): December 2025, with the most CLOSED households of any month (36,850, against 11,248 to 26,754 in the others), is its highest month, 1.010 on households and 1.014 on persons. Over 2023 to 2026, ACTIVE alone moves from about 0.97 of FNA to about 0.95 while CLOSED's share grows.
  - This is what the figures show. FNA's count is above ACTIVE alone in all 44 months and above ACTIVE plus CLOSED in 41 on households and 39 on persons (40 and 38 with the withheld counts added). It lies between the two only in October to December 2025 and, on persons, in March 2025 and March 2026. The workbook does not say what a CLOSED case is, and nothing here establishes why ACTIVE plus CLOSED is the nearer sum or why it is still below FNA in most months.
- **Small-cell suppression at the ZIP row.** Cover text, verbatim, from June 2023 on: "Please note that total aggregated cases and clients counts fewer than 11 appear as "Blank" to protect privacy. ZIP Code having no counts do not appear." January to May 2023 say "Please note that aggregated cases and clients counts fewer than 12 appear as "Blank" to protect privacy." Read in the text boxes (`xl/drawings/drawing*.xml`) of all 45 files (2026-12-04): every copy says "fewer than 12" in 2023-01 to 2023-05 and "fewer than 11" in 2023-06 to 2026-09. The parser holds the rule by month (`BLANK_BELOW`) and refuses a printed count under it. Checked 2026-12-24 in all 47 workbooks: no count below the month's threshold is printed, and counts at it are (56 case cells of 12 in January to May 2023, 640 of 11 since).
  - Blank `CASES`/`CLIENTS` cells are `None`. July 2025 has 323 blank SNAP rows (89 ACTIVE, 234 CLOSED); Dukes has 4 and Nantucket 3.
  - Each count is blanked on its own (2026-12-04): 57 to 88 SNAP rows a month print `CLIENTS` beside blank `CASES` (76 in July 2025), and no row prints `CASES` beside blank `CLIENTS`. Every one of the 14 counties has at least one blank SNAP cell in each measure in each of the 45 months. The smallest printed SNAP count is 12 in January to May 2023 and 11 from June 2023 on, as the text boxes say; the same holds for TAFDC and EAEDC.
  - The statewide suppressed totals appear only in a text box, e.g. July 2025: "Suppressed Counts SNAP Cases: 1,406 SNAP Clients: 1,105 TAFDC Cases: 1,513 …". They are not broken down by county, so county sums are understated by an unknown share of that.
  - The box is in all 45 files (2026-12-04), repeated in the workbook's drawings: five times in each file of layout A (on `Dashboard`, `County Caseload Summary`, `Cases & Clients by ZIP Code`, `Cases & Clients by City-Town` and `Reported Month Caseload Data `) and six times in each of layout B (`Report Dashboard`, `City-Town Summary`, `Postal ZIP Codes Summary`, `County Summary`, `DTA Local Offices Summary` and `Reported Month Caseload Data `). The copy on `Reported Month Caseload Data ` is the one read, and in every file it agrees with most of the others. In two months one copy still holds the month before: April 2024's `City-Town Summary` has 1,433 and 1,119 (March's) beside 1,354 and 1,132 in the other five, and August 2025's `County Summary` has 1,406 and 1,105 (July's) beside 1,350 and 1,128 in the other five. Each copy prints "SNAP Cases:" and "SNAP Clients:" on lines of their own, the figure with a thousands comma from 1,000, padded with spaces and in some months a tab.
  - In every file the box's figure for each measure lies between the number of blank SNAP cells of that measure and that number times the threshold less one (July 2025: 323 blank CASES cells, at most 3,230, beside 1,406; 247 blank CLIENTS cells, at most 2,470, beside 1,105), as it must if a blank cell holds 1 to 10 (1 to 11 through May 2023). The parser refuses a figure outside that bound, but the bound is loose: the box averages 4.05 to 4.71 a blank CASES cell and 4.02 to 5.05 a blank CLIENTS cell, so the bound is two to two and a half times wider than the figures on either side and catches only a misread of about an order of magnitude. A stale figure passes it (April 2024's stale 1,433 lies in 334 to 3,340), and so do the two figures swapped (July 2025's 1,105 and 1,406 fit either way round). What protects the figure is the rule that the raw sheet's copy must be the one most copies print. Nothing in the workbook tells cases from clients in the box beyond its labels, so there is no refusal for a swapped pair. The Metadata sheet's entry `SUPPRESSED COUNTS` reads: "Disclosed counts suppressed where the total aggregated counts for each ZIP Code were fewer than 11 counts. These counts were included in the special information box and should be added to the total cases and clients count per program. These counts were suppressed to protect privacy and confidentiality." January to June 2023 say "fewer than 12 counts" there; June's Metadata sheet still says 12 while its text boxes say 11 and it prints counts of 11. The parser reads the box into the row `ma:suppressed` (*In brief*).
  - The `County Summary` excludes the suppressed counts: it equals the sum of the non-blank cells.
- **Files are replaced in place.** The January and February 2023 server file names carry `.v2`, the later 2023 to 2025-01 names `.v1`, and from 2025-02 there is no version tag. So DTA has re-uploaded corrected files under the same `/doc/` slug at least once. No change log was found. Archive by content hash.
- Fetching was fine: 200 for the list page and all 44 files with the project agent. No browser agent was needed and no challenge appeared. A missing doc slug returns a 404 HTML page (87,420 bytes), so check the content type before parsing.
- Layout change at 2023-08 (§2). The raw table's columns are the same apart from the added `LOCAL_OFFICE`.
- A count of clients can be under its count of cases: February 2025 has an EAEDC row (Springfield, 01105, CLOSED) with 18 cases and 17 clients. No SNAP row does this in the 45 files, and the parser does not require it.

## 7. Download check

`DTA_ZIPCODE_Report_JUL_2025.xlsx` (July 2025, 962,017 bytes), downloaded with curl and the project agent from https://www.mass.gov/doc/caseload-by-zip-code-report-july-2025/download. Headers: content-type `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`, last-modified `Tue, 12 Aug 2025 14:19:20 GMT`. Read with openpyxl (`read_only`, `data_only`).

- Cover text box: "DTA Monthly Caseload ZIP Code Report Date: August 7, 2025 Data in this report represents caseload and clients during month of: July 2025 … aggregated total case and client counts that were active at any point for the reported month of July 2025."
- `County Summary` rows:
  - `["Aggregated Total Counts of Cases and Clients by DTA's Programs differentiated by County Catchments for the Month of July 2025"]`
  - `['COUNTY', ' CASES', '% of CASES', ' CLIENTS', '% of CLIENTS']`
  - `['SUFFOLK', 105585, 0.1604…, 166168, 0.1549…]` … `['NANTUCKET', 273, …, 510, …]`, `['Grand Total', 658265, 1, 1072984, 1]`.
- `Reported Month Caseload Data ` header: `['CYCLE_MONTH', 'AU_PGM_CD', 'CITY', 'MEMB_STAT_CD', 'ZIP_CODE', 'COUNTY', 'CASES', 'CLIENTS', 'LOCAL_OFFICE']`. First rows:
  - `[datetime(2025, 7, 1), 'EAEDC', 'ABINGTON', 'ACTIVE', '02351', 'PLYMOUTH', 46, 46, 'Brockton TAO - DTA']`
  - `[datetime(2025, 7, 1), 'EAEDC', 'ACTON', 'ACTIVE', '01718', 'MIDDLESEX', None, None, 'Lowell TAO - DTA']` (a suppressed cell)

Also opened:
- `DTA_ZIPCODE_Report_AUG_2026.xlsx` (958,897 bytes): same layout; `County Summary` first row `['SUFFOLK', 88126, …, 136977, …]`.
- `DTA_ZIPCODE_Report_JAN_2023.v2.xlsx` (892,519 bytes): layout A; raw header `['CYCLE_MONTH', 'AU_PGM_CD', 'CITY', 'MEMB_STAT_CD', 'ZIP_CODE', 'COUNTY', 'CASES', 'CLIENTS']`.

All 44 files 2023-01 to 2026-08 were downloaded to `/tmp` (829,753 to 963,873 bytes each) and parsed as described above. None were archived.

**2026-12-04.** `snap-panel fetch ma` archived the list page and the 45 workbooks, 2023-01 to 2026-09, under `data/raw/ma/2026-12-04/` (41,453,273 bytes of workbooks, the same 829,753 to 963,873 bytes each; July 2025 is still 962,017 bytes with the same last-modified date). Each is named `<YYYY-MM>_<served name>`. Fixtures: July 2025 and January 2023 (`tests/fixtures/ma/`).

## Parser brief

As built (2026-12-03; `fetch/ma.py`, `parse/ma.py`, `commands/ma.py`):

1. Read the list page for `/doc/<slug>/download` links. Take the month from the link text ("Caseload by zip code report - July 2025"), from January 2023 on. Name each archived file by the response's Content-Disposition. Refuse a response that is not an XLSX. A link from the window whose text is not the monthly form, a link of an unknown kind, or a month skipped while later ones are linked stops the fetch after the rest are archived.
2. Open the one sheet named `Reported Month Caseload Data` (with or without its trailing space). The header must be one of the two known ones (8 columns in layout A, 9 in layout B). Every `CYCLE_MONTH` must be the first day of the labeled month.
3. Keep rows with `AU_PGM_CD == 'SNAP'`, both `ACTIVE` and `CLOSED`. Sum `CASES` → `households` and `CLIENTS` → `persons` by `COUNTY`, leaving blank cells out, and flag a county's measure `omits_withheld` when any of its cells is blank. A county whose every cell for a measure is blank would be null with `suppressed`; none is.
4. Do **not** read `County Summary` / `County Caseload Summary`: its program filter changes from month to month (§6). The parser makes no comparison with it. The fixture test for July 2025, a month when the pivot is filtered to SNAP, asserts the 14 county figures read from it by eye, Bristol's less and Norfolk's plus the two towns' rows (2026-12-24).
5. Expect exactly the 14 county names. Map them to FIPS 25001 … 25027 by name against the Census list. Raise on any other value or a county with no SNAP row.
6. The statewide "SNAP Cases: n" and "SNAP Clients: n" suppressed counts are read from the text box headed "Suppressed Counts" drawn on `Reported Month Caseload Data ` (the sheet's drawing, found through the package's relationships) into `ma:suppressed`, county_fips null, named "Suppressed Counts", no flag (2026-12-04). Refuse when the sheet has no such box or two, a SNAP line is missing or doubled, a figure is not a whole number, most copies of the box in the workbook print other figures, or a figure lies outside what the month's blank cells can hold (at least 1 and at most the threshold less one each).
7. No state-total row in the raw table, so no `ma:state` unit. The statewide figure is the sum of the 14 counties and `ma:suppressed`, reconciled to FNA with the 2% tolerance (§6).
8. `parse ma` reads every archived workbook and keeps the newest copy of each month, as Virginia's does, and names the months whose archived copies differ.
