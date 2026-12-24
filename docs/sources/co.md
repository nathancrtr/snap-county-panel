# Colorado (co) — source verification

Checked 2026-10-02 (UTC). Agency: Colorado Department of Human Services (CDHS), Data,
Strategy and Analytics team. Publication: "SNAP data and research" page with Excel
workbooks hosted on Google Drive.

## 1. Index and file URLs

- Index: `https://cdhs.colorado.gov/snap-data`. Sections "Application data" and
  "Issuance data" list one workbook per calendar year as Google Sheets links
  (`https://docs.google.com/spreadsheets/d/<id>/edit?...&rtpof=true&sd=true`; the
  `rtpof` flag means an uploaded .xlsx opened in Sheets).
- Caseload workbooks ("Issuance data"):
  - 2026 (year to date): id `1bwbtD7bGhLipnoZaGNNZCcAbwQVvuRSA`
    (served as "RED Caseload by county_CY2026 YTD.xlsx")
  - 2025: `1ojmnZPGJTDcv52he5BAtnu06ryJzesxg` ("Caseload by county_CY2025 YTD.xlsx")
  - 2024: `1sFraj3dqWXko-lNjXEzQVZmN4PeMpy5U`; 2023: `1JRoZhNkyLfh0aJA6zELQmBLjYL_heD45`
  - Averages for CY 2016-25, FFY 2016-26, SFY 2017-26 (annual, not needed).
- Application workbooks ("Application data"):
  - 2026 YTD: `1jOeXmJM1dvEjqESJYufLgfCCBOf5cp_a` ("FOR DISTRIBUTION_app counts by county_YTD2026.xlsx")
  - 2025: `1CJbEc9Ly-nh-WGOn1H6lwvv3vUan5_8c`; 2024: `1NV-bRrVFo53bvZewkgdiCIQBgzB72OFV`;
    2023: `1kt9CRZDdA2CKejftf6T5G-hmrK0E300E`.
- Download URL that works from curl:
  `https://docs.google.com/spreadsheets/d/<id>/export?format=xlsx` (HTTP 200, Excel
  MIME type, Content-Disposition gives the original filename). The July 2025 month is
  sheet `0725` of the 2025 workbooks; the latest month is sheet `0826` of the 2026 ones.
- Also linked: a data.colorado.gov "story" `https://data.colorado.gov/stories/s/fjyf-bdat`
  (it is the TOPS state-finance story, not SNAP; no SNAP dataset found on the Socrata
  metadata API search).

## 2. Format

xlsx, machine-readable, one workbook per calendar year with one sheet per month named
`MMYY` (`0126` … `1226`), plus `CY AVG` (formulas) and `Definitions`. Month sheets for
months not yet published exist with county names and empty values.

## 3. Geography

64 counties, upper-case names (ADAMS … YUMA), plus a `STATEWIDE TOTAL` row in the
caseload sheets. Application sheets have no total row. Broomfield is included as a
county.

## 4. Measures

Caseload sheet header (verbatim, sheet `0126`): `County | Issuance Amount | Case Count |
Client Count | Non-Public Assistance Cases | Non-Public Assistance Clients | Public
Assistance Cases | Public Assistance Clients` (some sheets, e.g. `0226`, print the same
header in upper case with line breaks: `ISSUANCE AMOUNT`, `NON-PUBLIC \nASSISTANCE
CASES`). Definitions sheet: "Benefit issuance: Total amount of SNAP benefits issued to
cases in a month"; "Case count: Distinct count of the number of cases receiving SNAP
benefits in a month"; "Client count: Distinct count of the number of clients receiving
SNAP benefits in a month"; PA and non-PA are "mutually exclusive subgroups" of the
totals. Units: dollars (float, cents), cases (households), clients (persons).
The sheet defines public assistance cases and clients as those "that are receiving cash
assistance". The statewide figures equal, to the case and the person, what FNA's county
file (`fns388a`) sums to for Colorado in the four months both hold (January and July of
2024 and 2025; July 2025: 25,572 cases and 46,043 clients), so the split is the one the
state reports to FNA, whose form counts a household as public assistance when every member
receives TANF, SSI or means-tested general assistance (`docs/sources/al.md`, §4, where the
form is quoted: Form FNS-388, edition 11-13, OMB control number 0584-0081, read at
reginfo.gov on 2026-12-24 and not archived; recorded 2026-12-24). The workbook's own words,
"receiving cash assistance", are narrower than the form's rule, and nothing in the workbook
says how Colorado applies either.
Application sheet header: `County | Applications Count`. Definition: "The number of new
SNAP applications processed for regular food assistance benefits, reported based on
enter date. This includes applications for various outcomes, such as approved, denied,
and withdrawn, but pending applications are excluded." Footnote: "Counts are lagged one
month to account for time allotted to process applications." No denials, churn or
timeliness measures.

## 5. Months available

- Caseload: January 2023 onward (2023 workbook; not downloaded). 2025 workbook: all 12
  months filled. 2026 workbook: January to August 2026 filled; `0926` onward empty.
  July 2025 present (STATEWIDE TOTAL 329,943 cases, 606,152 clients, $121,690,819.47).
  Latest: August 2026 (317,054 cases, 574,156 clients).
- Applications: 2023 onward; 2026 workbook filled through July 2026 (`0826` empty),
  consistent with the one-month lag.

## 6. Hazards

- Suppression in applications: "Cells with <30 counts have been suppressed per
  Department policy. Monthly averages not calculated for counties with suppressed data."
  (last row of each sheet). July 2025 has 19 of 64 counties blank. Caseload sheets show
  no suppression (all 64 counties numeric in July 2025). Checked 2026-12-24: the
  application sheets of 2024 to 2026 print no value from 1 to 29, 13 cells of 30 and five
  zeros, and the caseload sheets print counts as low as 10 households (Hinsdale).
- Header text varies between sheets (case, line breaks); match case-insensitively on
  normalized whitespace.
- The 2026 caseload file is titled "RED Caseload …" (an internal tag); the application
  file "FOR DISTRIBUTION_…". Both are public links.
- Google Drive serves one URL per year that is overwritten in place as months are added;
  there is no per-month vintage on the publisher side. Earlier months inside the file may
  be revised silently; keep vintages.
- The CDHS page returns 403 to the project user agent (`snap-county-panel/0.1`) and 200
  to a browser agent; the Google export URL answered 200 to both. Set a browser-like UA
  for the index page.
- Google export links are not stable archive URLs (they redirect to a signed
  googleusercontent URL); archive the bytes, not the redirect target.
- Issuance amounts are floats with cents; cases and clients are floats (`31947.0`) and
  must be cast to int.
- **Which copy is read.** `parse co` reads each year's workbooks as the latest fetch found them, so a month CDHS restates carries the restated figures.

## 7. Retrieval and structure check

Downloaded all four workbooks with curl (2026 caseload 116,085 bytes; 2025 caseload
326,655; 2026 applications 77,785; 2025 applications 78,335). Caseload sheet `0826` of
the 2026 workbook: row 1 header `County, Issuance Amount, Case Count, Client Count,
Non-Public Assistance Cases, Non-Public Assistance Clients, Public Assistance Cases,
Public Assistance Clients`; rows 2-65 one county each in alphabetical order (`ADAMS,
12883337.38, 31947.0, 64552.0, 29725.0, 60036.0, 2222.0, 4516.0` in `0126`); row 66
`STATEWIDE TOTAL`. Application sheet `0725` of the 2025 workbook: header `County,
Applications Count`; 64 county rows (`ADAMS, 2908.0`; suppressed counties have an empty
second cell); a final text row with the suppression note and no total.

## Parser brief

1. Scrape `https://cdhs.colorado.gov/snap-data` with a browser UA; collect the Sheets
   ids under "Issuance data" and "Application data" with their year from the link text.
2. Fetch `https://docs.google.com/spreadsheets/d/<id>/export?format=xlsx`; archive bytes
   with the Content-Disposition filename in the log.
3. For each sheet matching `^\d{4}$` (MMYY): parse month; skip sheets whose county
   values are all empty; raise if a sheet is partially empty.
4. Normalize headers (lower-case, collapse whitespace) and require the eight caseload
   columns or the two application columns exactly.
5. Measures: cases → households, clients → persons, issuance → benefits_usd, plus
   pa/non-pa splits; applications → applications (lagged one month per CDHS).
6. Blank application cells → null + `suppressed` (threshold < 30). Expect 64 county
   rows; check STATEWIDE TOTAL equals the column sums.
7. County names upper-case → title case for the FIPS crosswalk (Colorado has 64
   counties; Broomfield 08014).

## Pipeline (built 2026-10-03)

`snap-panel fetch co` archives the page as `index.html` (from 2026-12-22, only when a
link to a workbook, another document linked or a date printed changes) and each yearly workbook from
2024 on as `<year>_<series>.xlsx` (`caseload` or `applications`) under
`data/raw/co/<fetch-date>/`. 2023 is linked but not fetched. First vintage `2026-10-04`
(UTC), 1,119,546 bytes in seven files; the workbooks are byte-identical to the 2026-10-02
verification downloads. The fetch log does not keep the Content-Disposition name (no
field for it). `snap-panel parse co` writes `data/interim/co.parquet`: units `co:<fips>`
for the 64 counties and `co:state` for STATEWIDE TOTAL (flag `state_total`), measures
`benefits_usd`, `households`, `persons`, `households_pa`, `persons_pa`,
`households_non_pa`, `persons_non_pa` and `applications`. As of the 2026-12-22
vintage: 2024-01 to 2026-11 caseload (35 months), 2024-01 to 2026-10 applications
(34 months).

Found while building, beyond sections 1-7:

- Caseload months are benefit months. CDHS persons and households equal the FNA state
  figures for the same month exactly in 27 of 30 months each (2024-01 to 2026-06; the
  others are within 0.1% except November and December 2025), against 1 to 1.5% off for
  the next month. So there is no issuance-month question as in Ohio.
- Issuance is stored as whole dollars, rounded half up, because every other source's
  `benefits_usd` is whole dollars (FNA, NY, OH and SC all publish whole dollars).
- The statewide issuance cell is a typed whole-dollar figure in some months. June 2025:
  `123043091.0` against a county sum of $123,043,091.09. The parser checks issuance
  against the county sum at whole-dollar precision and every count exactly; a mismatch
  raises. All 35 caseload months to November 2026 pass, two of them with a cell of
  Denver's named in `DEFECT_CELLS` (next item).
- **Two of Denver's cells are wrong** (workbook of 2026-12-22; decided 2026-12-22). Sheet
  `1026` prints 83,995 non-PA clients, where Denver's 93,255 clients less its 9,360 on PA
  give 83,895, and so does the statewide 525,470 less the other 63 counties. Sheet `1126`
  prints 49,262 non-PA cases, where 54,987 less 5,724 gives 49,263, and so does the
  statewide 289,569 less the others. The cells are null with `source_defect`; the total,
  the PA cell and the statewide row are kept. The parser compares the two ways of working
  out the cell each time and refuses the sheet if they part. If CDHS corrects the cell, or
  the totals, the parser reads the correction with no change here.
- **CDHS revises the month it has just posted.** October 2026 was 551,941 persons and
  306,936 cases in the workbook archived 2026-12-03 and is 569,614 and 314,824 in the one
  archived 2026-12-22 (3.2 and 2.6 percent more; 62 of 64 counties changed). September 2026
  changed too, by 3 persons fewer and 103 cases fewer statewide, and its issuance fell from
  $117,914,841 to $114,461,555. January to August 2026 did not change.
- `-` appears in the public assistance cases and clients columns for San Juan (2025-01,
  2025-09, 2025-12, 2026-01) and Hinsdale (2025-01). The county's total equals its
  non-PA figure each time, so it reads as zero, but it is stored as null with flag
  `not_reported`, as FNA `--` is. The same two counties print `0` in those columns in
  24 other county-months (San Juan 21, Hinsdale 3; San Juan's September 2026 was a dash in
  the workbook of 2026-12-03 and is a 0 in that of 2026-12-22), so the dash is a second way the
  file writes an empty public assistance group. A dash in any other column raises.
- PA plus non-PA equals the total for every county-month and every statewide row, but for
  Denver's two cells above.
- The 2024 and 2025 caseload sheets are 26 columns wide and 266 or 1000 rows long; all
  cells past the eight columns and the STATEWIDE TOTAL row are blank. The June
  application sheets (`0624`, `0625`, `0626`) have a third, empty column and a blank row
  after the note.
- Hinsdale prints `0` applications in 2024-03, 2025-12, 2026-01 and 2026-06 although
  counts under 30 are suppressed. A printed 0 is kept as 0.
- The applications Definitions sheet says: "The data are posted by the end of the first
  full week of each month. Counts are lagged one month to account for time alloted to
  process applications. Applications are not reflected in these counts if they were
  processed and entered or reassigned after the date data are posted online." So the
  latest application month is one behind the caseload. That is later availability, not a
  shifted month: months are stored as labeled. Because the file is overwritten in
  place, a month's count may change between vintages.
- Suppressed application cells per month run 17 to 25 of 64 (655 of 1,984
  county-months, 2024-01 to 2026-07). An application sheet with every county blank is
  read as not yet published; a published month with every county suppressed would look
  the same, which cannot happen while Denver and El Paso report thousands.
- **Two county-months of issuance stand above their neighbors** (read 2026-12-24 in
  the 2024 workbook). Both are kept as printed, with no flag.
  - Jefferson, May 2024: $7,875,174 on 19,301 cases (sheet `0524`), between $6,757,067 on
    18,480 in April and $7,414,547 on 19,694 in June. That is $408 a case between $366 and
    $376, 10 percent above the mean of the two, in a county whose issuance per case runs
    $342 to $376 in every other month of 2024.
  - Crowley, October 2024: $168,784 on 487 cases (sheet `1024`), between $134,854 on 480 in
    September and $137,101 on 483 in November. That is $347 a case between $281 and $284.
  They are the two largest one-month departures in issuance per case among counties of 400
  cases or more, 23 percent for Crowley and 10 for Jefferson against the mean of the months either side;
  the next in any other county is under 9 percent. Crowley's
  cases and clients are level across its month (480, 487, 483 cases and 840, 844, 835
  clients). Jefferson's are rising: its cases grow 4.4 percent in May and 2.0 percent more
  in June, and its clients 5.3 and 2.6 percent, so its dollars rise for a month and fall
  back while its cases do not. Nothing in the workbook settles whether either is a
  mistyped figure or money really issued. The statewide cell is the sum of the counties,
  so it carries both and tests neither. A month of back benefits to Jefferson's newly
  approved cases would look the same. The state's ratio to FNA's dollars does not decide
  the matter. It is 1.017 in May 2024, against 1.015 in January, 1.012 in February, 1.011
  in March and June, and 1.112 in April, when FNA's own figure ($100.2 million) stands
  $9.1 million below its March and $10.5 million below its May.

## Reconciliation against FNA (vintage 2026-10-04, FNA data as of 2026-09-11)

96 month-measures (2024-01 to 2026-08): 5 outside the 2% tolerance, 6 with no FNA figure
yet (2026-07 and 2026-08).

| Month | Measure | CDHS county sum | FNA | Ratio |
| --- | --- | --- | --- | --- |
| 2025-11 | households | 297,050 | 336,586 | 0.8825 |
| 2024-04 | benefits_usd | 111,443,165 | 100,193,455 | 1.1123 |
| 2025-11 | benefits_usd | 111,034,758 | 119,824,932 | 0.9266 |
| 2025-11 | persons | 548,153 | 591,432 | 0.9268 |
| 2025-12 | households | 322,126 | 332,126 | 0.9699 |

Persons and households otherwise match exactly or within 0.1%. Issuance runs about 1.1% above FNA
every month (median ratio 1.0113, 2024-01 to 2026-06). November 2025 is the shutdown
month. In December 2025 households differ by exactly 10,000 (322,126 against FNA's
332,126) while persons are equal (590,753). In April 2024 the CDHS issuance is flat on
March while the FNA figure drops by a tenth.
