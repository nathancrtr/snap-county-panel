# Maine (me) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US).

**Result: Maine publishes monthly SNAP counts by county**, from December 2026 in
one workbook, "OFI Monthly Enrollment Summary", with every month from June 2024
(section 8). Before that the Office for Family Independence (OFI, the SNAP
agency within DHHS) published a monthly PDF, "Geographic Distribution Of
Programs and Benefits" (Report ID RE-PM001), by county and town, with SNAP cases,
individuals and issuance for 16 counties plus "County Unknown", a state row, and
about 560 towns. It ran without a gap to September 2026, its last month; sections
1 to 7 describe it as checked in October 2026. Status `confirmed`.

## In brief

In the panel since 2026-12-22: 45 months, January 2023 to September 2026, 16
counties and one row that names no county, with persons, households and benefit
dollars. January 2023 to May 2024 are read from the reports and June 2024 on from
the workbook (decided 2026-12-23), so July 2025 and every later month are one
count.

- **The workbook restates the reports.** Both hold June 2024 to September 2026.
  Statewide, the workbook's persons are 1.005 to 1.025 of the reports',
  households 0.999 to 1.019 and dollars 0.9998 to 1.0016. By county, persons run
  0.987 to 1.058. The gap in persons widens from 0.6 percent in June 2024 to about
  2 percent through 2026. The workbook says past figures change with
  "retroactive eligibility determinations, address corrections, overpayments,
  underpayments, and other administrative adjustments".
- **Households break in June 2024, and persons do not** (decided 2026-12-23). In the
  same month the workbook has 389 fewer households than the report in Cumberland,
  281 fewer in Androscoggin and 111 fewer in York, and 689 more in the row that names
  no county, while the state's total differs by 45. `scripts/check_series_continuity.py`
  puts Cumberland's fall far from its own history. Persons differ by 0.6 percent
  statewide and at most 1.8 in a county (Sagadahoc), no county is far from its
  history, and the ratio to FNA stays level (median 1.070 over the five months
  before, 1.071 over the twelve from June 2024). Dollars agree.
- **The row that names no county changes too.** The reports' County Unknown has 34 to
  100 persons to May 2024. The workbook's Other has 677 to 1,310. Its data dictionary
  puts "Unknown, out-of-state, non-Maine-resident, and uncoded records" outside the 16
  counties. Both are `me:unknown`, whose persons rise from 100 to 1,262 between May and
  June 2024. The report's own June figure was 117, so the source accounts for nearly all of it.
- **Persons and households run above FNA in every month**: persons 1.036
  (February 2023) to 1.084 (August 2026), median 1.070; households 1.025 to
  1.063, median 1.049. Every month carries `fns_gap`. July 2025 is 174,572
  against FNA's 163,108 (1.070).
- **The workbook counts state-funded benefits, which FNA does not.** Its data
  dictionary: "Includes all OFI members/households open on Federal, State, or
  Transitional Snap benefits." So its rows carry `includes_state_funded`. How many
  people are on state-funded benefits is not published, so how much of the gap this
  explains is unknown. The reports never said what they count. Their dollars equal
  the workbook's, which suggests that they covered the same benefits, and their
  rows carry no such flag.
- **The two move together.** July 2025 to September 2026, persons fall 13.0
  percent here and 13.7 percent in FNA's figures. February 2025's fall of
  about 4 percent is in both.
- **Dollars run about 4 percent above FNA** (median 1.041), with spikes: July
  2023 at 1.611 and June 2024 at 1.670 carry `fns_benefits_diverge`. January
  2024's include replacement benefits, unevenly by county (§6).
- **Cents are rounded** half up to the dollar, with `cents_rounded`: every
  row in August 2023, most in September and October 2023, and a few others.
- **FNA's county file is no check here.** Its January and July file gives
  Maine as one statewide project, with no counties.

In the reports the 17 rows sum to the printed total on all three measures, to the
cent, in every month, and each county's cases and individuals were found in the
"County Totals" its town pages print (765 county-months, read with another PDF
library). In the workbook the 17 rows sum to the statewide households exactly and
dollars to the cent or two, and to 0 to 86 more persons than the statewide figure.

**What to save.** The page keeps one workbook at one address and replaces it, so
each month's edition has to be saved while it is up. Save the Data & Reports page as
HTML only and the workbook under its own name into `data/import/me/`, and run
`snap-panel import me`. The page's other files are not taken: the "Summary Counts"
workbooks count children (§4).

`parse me` reads the newest workbook, refuses it if it lacks a month that an earlier
copy holds, counts the cells that changed since the copy before, and prints how it
differs from the reports where both hold a month. For the reports, it reads the file
the newest archived index page that lists them links, because OFI replaced a report
under a new name.

The passage below describes the reports' import, which still works for a report that
an archived copy of the page links.

**Archived by hand import, 2026-12-08.** OFI has replaced files before (§6)
and the Wayback Machine holds 33 of the 45. maine.gov refuses the project's agent (§6), so a person
saves the files in a browser into `data/import/me/` and runs `snap-panel
import me`. The files to save are the Data & Reports page, as HTML only
under any name ending `.html`, and each month's distribution report (the
Month column's link, not the Overflow A one). A report is accepted under
the decoded file name of its link (`January (PDF) 1.pdf`,
`SepGEOReport2026.pdf`), when the saved page or any archived copy of it
links that name; what name a browser offers for these files was not
observed. Three names carry no year, so the import takes each report's
month and address from the row that links it, and it refuses any file no
copy of the page links before anything moves. A new month's report is
recognized only from a copy of the page that links it, so the page is saved
again with each new report. The import ends by listing the months from
January 2023 with no archived report, and the months whose file on the
newest archived page is not yet archived. The first import archived the
page and its 45 reports, January 2023 to September 2026, under
`data/raw/me/2026-12-09/`; the page listed none for October or November
2026. `fetch/me.py` has the import's rules.

## 1. Index and file discovery

- Landing page: https://www.maine.gov/dhhs/ofi/about-us/data-reports
  ("Data & Reports", 200, 115,995 bytes with the project agent). The section
  "Geographic Distribution of Programs and Benefits" is a Year / Month /
  "Overflow A" table with two PDF links per month, the distribution report
  and its "Overflow A" companion. It covers January 2023 to September 2026.
  The page says "For reports prior to 2023, visit the Data & Reports Archive
  page": https://www.maine.gov/dhhs/ofi/about-us/data-reports/archive (200).
  That page has the same section with monthly links from 2005 to 2022 (out of
  window; only the link list was read).
- All files sit in one flat Drupal folder,
  `https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/<name>`.
  The names are hand-typed and irregular, with misspellings and suffixes:
  - `January%20%28PDF%29%201.pdf` (January 2023)
  - `Geo%20Dist%20June%202023.pdf`, `Aug%20GEO%20Report.pdf`
  - `JanGEOReport2024.pdf`, `Dec2023GeoReport.pdf`
  - `Feb%20Geographic%20Report%202024.2.pdf`
  - `January%202025%20Geographic%20Distristibution%20Report.pdf`
  - `Feburary%202026%20Geographic%20Distribution%20Report.pdf`
  - `MayGEORevisedReport2026%20%28002%29.pdf`
  - `SepGEOReport2026.pdf`

  A file name cannot be guessed. The link text is only the month name
  ("July (PDF)"); the year comes from the row's Year cell, and the `title`
  attribute often carries the full month ("July 2025 Geographic Distribution
  Report"), but not always (September 2023, August 2023 and June 2023 have
  none). Scrape the index rather than guess.
- To tell the two links apart: the distribution report is the first link in
  each row; the overflow file has "Overflow" in its name and title. All 45
  distribution-report links (January 2023 to September 2026) answered 200 to a
  HEAD request with the project agent on 2026-10-15.
- Examples:
  - Latest: https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/SepGEOReport2026.pdf
    (September 2026; Last-Modified Wed, 07 Oct 2026 18:58:55 GMT).
  - Baseline: https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/July%202025%20Geographic%20Distribution%20Report.pdf
    (Last-Modified Wed, 06 Aug 2025 18:16:48 GMT).
- The same page also has a section "Summary Count of 5 Year Olds and Younger
  Active on TANF and/or SNAP" with monthly xlsx files "by County" and "by
  County and Town". The by-county files run January 2023 to September 2026,
  e.g. https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/July%202025%20Summary%20Counts%20By%20County.xlsx .
  Their names are `SummaryCountsByCounty_26.xlsx` … `_39.xlsx` in 2023 and
  dated after that. These count **children only** (see §4) and are not the
  panel source.

## 2. Format

PDF only, landscape (792 × 612 pt), with a clean text layer that pdfplumber
reads one row per line. There is no Excel or CSV of the geographic report.
There are two layout eras, plus variants:

- **Era A, "town pages first"** (January 2023 to January 2024, and again
  December 2024): 31 pages, about 128 KB. Pages 1 to 30 are town tables, one
  block per county, each ending with "County Totals". Page 31 is the county
  summary ending "Final Totals"; there is no separate state row. The column
  header wraps over three lines. The footer "Report run on: <date> Page n of
  31 Report ID: RE-PM001" is at the bottom of each page.
- **Era B, "county summary first"** (February 2024 to November 2024, January
  2025 to September 2026): 20 to 23 pages, about 630 to 740 KB. Page 1 is the
  county summary, then a `State …` header and a `Maine …` row. Pages 2 on are
  town tables per county. The header is one line and "Report run on" is near
  the top.
- **Column changes within era B:**
  - Through April 2026 the columns are RCA, TANF and "FS" (food supplement).
  - From May 2026 the two RCA columns are gone and "FS" became "SNAP" ("SNAP
    Cases", "SNAP Individuals", "Total SNAP Issuance").
  - In May and June 2026 issuance prints as "$ 3,221,234.00".
  - From July 2026 issuance prints with no "$" and no thousands separator
    ("3184332").
- **Month label:**
  - A month line ("July 2026") is under the title in era A, in February and
    March 2024, and from June 2026 onward.
  - It is **absent** from April 2024 to May 2026, December 2024 apart
    (corrected 2026-12-22; this note had April 2024 printing one). July 2025, for example, has
    only "Report run on: Aug 04, 2025".
- The "Overflow A" companion (RE-PM001A) covers other programs: Cub Care,
  State Supp, EA, AA, Medical & Buy_In, TT, TCC. It has no SNAP figures and is
  not needed.

## 3. Geography

- **County summary:** 17 rows, the 16 Maine counties (Androscoggin …
  York) plus `County Unknown`. These are then totalled as "Final Totals" ("Grand Total" in February and
  March 2024) and,
  in era B, a `Maine` state row. The 16 counties map one to one onto the 16
  Census counties. `County Unknown` is small (July 2025: 25 SNAP cases, 32
  individuals, $6,476.00) and belongs to no county; it must be kept so the
  rows still sum to the state total.
- **Town tables:** In July 2025 the town pages had 17 county blocks ("County
  Name <county>", including County Unknown) and 564 town rows. Towns include
  unorganized places ("Ar 2 Twp", "E Twp", "Cary Plt"). Some names are
  villages rather than Census county subdivisions, e.g. "Lisbon Falls" under
  Androscoggin. Mapping towns to Census MCDs was **not checked**. Towns nest
  within counties as printed, so no unit spans counties at the county level.
- **County sums:** For every month from April 2025 to September 2026 (18
  files checked by script), the 17 county rows sum exactly to "Final Totals"
  and to the `Maine` row on SNAP cases, individuals and issuance. For example,
  July 2025 was 101,229 / 173,157 / $29,693,798.00 and September 2026 was
  88,650 / 148,810 / 27546882. The parser checks
  every file, and all 45 hold (2026-12-22).

## 4. Measures

- **Era B county header verbatim, July 2025:** `County Name RCA Cases Total
  RCA Benefits PAS Cases TANF Cases Children On TANF Total TANF & Pas
  Benefits FS Cases FS Individuals Total FS Issuance ASPIRE Participants All
  Undup Individuals Undup Cases`.
- **September 2026:** `County Name PAS Cases TANF Cases Children On TANF Total
  TANF & Pas Benefits SNAP Cases SNAP Individuals Total SNAP Issuance ASPIRE
  Participants All Undup Individuals Undup Cases`.
- **Era A, three wrapped lines, January 2023:** `COUNTY NAME RCA Total RCA PAS
  TANF Children Total TANF & FS FS Total FS ASPIRE All Undup Undup` / `Cases
  Benefits Cases Cases On Pas Benefits Cases Individuals Issuance
  Participants Individuals Cases` / `TANF`.
- **SNAP measures:**
  - `FS Cases` / `SNAP Cases` = households (cases).
  - `FS Individuals` / `SNAP Individuals` = persons.
  - `Total FS Issuance` / `Total SNAP Issuance` = benefit dollars issued.
- The other columns are TANF/PAS cases and benefits, ASPIRE (TANF
  employment), and "All Undup Individuals/Cases" across all programs. They are
  not SNAP measures.
- **The children xlsx** (sheet `CountyCounts`, title "Summary Count of 5 Year
  Olds and Younger Active on TANF and/or Food Supplement as of: July 2025",
  "Run Date: 08/01/2025") has columns `COUNTY`, `TOTAL COUNT`, `TOTAL FS 18&
  UNDER`, then TANF/FS/BOTH by single year of age 0 to 5. Its second
  sheet, `code`, holds the SQL behind it. That SQL is a point-in-time count of
  open cases (`case_status_type_cd = 'O'`, date-bounded) over program codes
  `'FSFS','FFFS','FTFA'`. This is evidence about OFI's food-supplement
  program codes generally, not about RE-PM001's logic.

## 5. Months

- **Online:** January 2023 to September 2026, 45 consecutive months, no gaps
  (index on 2026-10-15). 2021 and 2022, and links back to 2005, are on the
  archive page.
- **Latest:** September 2026 (run Oct 02, 2026): Maine 88,650 SNAP cases,
  148,810 individuals, issuance 27546882.
- **July 2025: present** (run Aug 04, 2025): 101,229 FS cases, 173,157 FS
  individuals, $29,693,798.00.
- **June 2026:** 91,371 / 154,629 / $30,898,358.00.
- **2026:** January through September present.
- **Run dates:** usually the 1st to 5th of the following month. The exception
  is February 2024, whose run date is "Mar 29, 2024".
- **Upload timing:** the files' Last-Modified dates fall between the 2nd and
  the 13th of the following month, except those of February and March 2024,
  which are dated 13 May 2024 and appear to be replacements (§6).
- **Wayback** was not needed for coverage. The CDX query
  `http://web.archive.org/cdx/search/cdx?url=maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/&matchType=prefix&collapse=urlkey&output=json&filter=original:.*[Gg][Ee][Oo].*`
  returned 118 distinct URLs. Their captures date from 2020 to 2025 and
  include 2023 and 2024 geo reports. It holds no 2026 file, and no copy of an
  earlier version of the February to April 2024 or May 2026 reports under a
  different name.

## 6. Hazards

- **Fetch:** no blocking. The index, the 45 PDFs and the xlsx all returned
  200 with the project agent, so a browser agent was not needed (not tried).
  Rechecked 2026-12-04: maine.gov answered HTTP 403 ("Request blocked", from
  CloudFront) to a generic non-browser agent on the index, the archive page,
  both example PDFs, the children workbook and the DHHS notice. The project
  agent and a browser agent were not tried that day. On 2026-12-08 maine.gov
  answered the project's agent with 403 on the Data & Reports page and on a
  report (`fetch/archive.py` `download`); the archiver's fallback request
  with a browser agent was answered 200. The 45 reports in
  `data/raw/me/` were saved by hand (top of this note). The Wayback Machine holds 33 of the 45 reports (January 2023 to
  September 2025) and none of October 2025 to September 2026.
- **The month is not printed in the April 2024 to May 2026 files, December
  2024 apart.** Take it from
  the index (Year cell plus month link text), and cross-check that the run
  date is in the following month.
- **Revisions and re-uploads:**
  - May 2026 is a revised file (link title "May 2026 Geographic Distribution
    Report Revised.pdf", name `MayGEORevisedReport2026 (002).pdf`, run "Jun
    09, 2026").
  - February, March and April 2024 carry a `.2.pdf` suffix and all have
    Last-Modified Mon, 13 May 2024 (20:35 to 20:38 GMT). February 2024's run
    date is "Mar 29, 2024", so these appear to be replacements.
  - The originals are not online, and Wayback has none.
  - Files could be replaced under a new name or in place; archive by content
    hash.
- **Text-layer quirks:**
  - pdfplumber inserts spaces inside numbers in era B from May 2026: "1
    7,229" (Androscoggin SNAP individuals, September 2026), "$ 3 0,898,358.00"
    (June 2026 Final Totals), "8 8,650" (Final Totals cases).
  - In era A the Final Totals cases cell wraps its last digit to the next
    line: "106,36" then a lone "7" (December 2024; similarly "104,73" in
    January 2024).
  - Era A Final Totals also print "Children On TANF" with decimals
    ("8,980.00").
  - Use character x-positions and the header cells, then strip spaces within
    a cell. Splitting the line on whitespace is wrong.
  - In the March 2024 state row the last three values read "484,699 0
    287,748" against the header order "ASPIRE Participants, All Undup
    Individuals, Undup Cases". That row prints those columns in a different
    order, so check it per file.
- **Layout drift:** the eras switch back and forth (December 2024 reverts to
  era A between two era-B months), and columns were dropped and renamed in May
  2026. A parser must detect the layout per file.
- **Definitions differ from FNA** (FNA figures read from the project's
  archived `data/raw/fns_state_monthly/2026-10-02/snap-zip-fy69tocurrent-9.zip`,
  FY23 to FY26 sheet NERO, Maine). OFI runs consistently above FNA:

  | month | state/FNA cases | state/FNA individuals |
  |---|---|---|
  | January 2023 | 1.031 | 1.040 |
  | July 2025 | 1.044 | 1.062 |
  | June 2026 | 1.030 | 1.038 |

  In February 2025 FNA households drop from 101,447 to 96,988 while OFI's
  cases go from 105,994 to 101,368. The cause is **unconfirmed**. Candidates
  are a count of cases open at any time in the month against FNA's
  participating count, or state-funded food supplement cases (the xlsx SQL's
  several FS program codes hint at this). Neither was verified.
- **Issuance is not FNA benefits:**
  - Some months spike well above FNA: June 2025 $34,206,150 against FNA
    $28,417,134 (1.204); June 2026 1.176; July 2026 $33,609,195.
  - Rechecked 2026-12-04 against FNA's file of 2026-12-03: June 2025 is still
    1.204. June 2026 is 1.191, because FNA revised its figure down to
    $25,943,786. July 2026 is no spike against FNA. FNA now prints
    $33,339,574 (preliminary), 0.8 percent below the state's figure, so that
    month's jump is in both series. The 2023 and 2024 reports, read from
    Wayback Machine copies the same day, add July 2023 at 1.611 and June 2024
    at 1.670, where FNA's own figure dips, and August and September 2023 at
    1.247 and 1.223.
  - January and February 2023, at $48.6M and $48.5M, are consistent with
    emergency allotments: FNA has $47.3M and $47.4M, then $27.6M in March
    2023.
  - January 2024's $44.4M is close to FNS's $43.2M. DHHS says "On January 12,
    2024, the Office for Family Independence automatically issued replacement
    SNAP Benefits to residents of 14 counties (all except Cumberland and
    York) as well as 34 additional towns in Cumberland and York Counties", at
    60% of December issuance
    (https://www.maine.gov/dhhs/oms/member-resources/dhhs-issued-automatic-snap-replacement-some-recipients-if-you-didnt-get-replacement-you-need-2024-01-17).
    January 2024 county issuance is therefore inflated, unevenly by county.
  - Treat issuance as dollars issued in the calendar month, cause of spikes
    unconfirmed.
- **Suppression:** none seen. Small towns show 0, 1, 2 and so on.

## 7. Download check

- **July 2025:** `July 2025 Geographic Distribution Report.pdf`, 693,097
  bytes, 21 pages, downloaded via curl with the project agent (content-type
  application/pdf). Page 1 lines:
  - "Geographic Distribution Of Programs and Benefits"
  - "Report run on: Aug 04, 2025 Report ID: RE-PM001"
  - The header quoted in §4.
  - "Androscoggin 0 $0.00 10 878 1,918 $853,416.00 11,119 20,409
    $3,563,996.00 0 48,953 27,665"
  - "County Unknown 0 $0.00 0 0 0 $0.00 25 32 $6,476.00 0 368 263"
  - "Final Totals 0 $0.00 86 5,029 9,516 $4,266,932.00 101,229 173,157
    $29,693,798.00 0 473,849 284,187"
  - "Maine 0 $0.00 86 5,029 9,516 $4,266,932.00 101,229 173,157
    $29,693,798.00 0 473,849 284,187"

  Page 2 starts "County Name Androscoggin", then "Town Name RCA Cases …", then
  rows such as "Auburn 0 $0.00 3 174 328 $153,310.00 2,447 4,228
  $746,998.00 0 10,614 6,279", ending with "County Totals 0 $0.00 10 878
  1,918 $853,416.00 11,119 20,409 $3,563,996.00 0 48,953 27,665".
- **September 2026:** `SepGEOReport2026.pdf`, 702,709 bytes, 21 pages. Page 1
  lines:
  - "September 2026"
  - "Report run on: Oct 02, 2026 Report ID: RE-PM001"
  - "Androscoggin 8 739 1,590 $704,217.00 9,552 1 7,229 3184332 0 47,604
    27,083"
  - "Maine 93 4,504 8,662 $3,864,742.00 88,650 148,810 27546882 0 465,917
    281,321"
- **January 2023:** `January (PDF) 1.pdf`, 127,744 bytes, 31 pages. Page 31
  lines:
  - "Androscoggin 0 $0.00 5 557 1,077 $376,482.00 10,636 19,606
    $5,384,246.00 0 45,713 25,573"
  - "Final Totals 0 $0.00 71 4,317 7,742.00 $2,774,034.00 99,594 174,069
    $48,565,643.00 1 463,794 270,366"
- All 45 monthly PDFs (23 MB) were downloaded to /tmp to check titles, run
  dates and totals. Nothing was written under `data/`.

## 8. The enrollment workbook

Checked 2026-12-23, from the page and the workbook saved by hand that day
(`data/raw/me/2026-12-23/`).

- **The page** (the same address, now headed "Data Reporting") no longer has the
  "Geographic Distribution" table. It says: "The Office for Family Independence now
  publishes an Enrollment Summary Dashboard with numbers of individuals, cases, and
  other information for the MaineCare, SNAP, and TANF programs. In order to keep
  participation numbers accurate, there is a three-month delay on data sharing (i.e.
  January data will be available in April). For reports prior to September 2026, visit
  the Data & Reports Archive page". The archive page was not opened.
- **The file:** `OFI Monthly Enrollment Summary.xlsx`, 2,358,752 bytes, beside the words
  "September 2026 posted on 12/10/2026". Its name carries no month. The file's own
  properties say it was made on 2026-09-27 and last saved on 2026-12-17.
- **Layout:** three dashboard sheets over three source sheets, three hidden map sheets, and a data
  dictionary.
  "SNAP Source" holds ten Excel tables side by side. `parse/me_workbook.py` finds the four
  it reads by their headers, because the tables' names do not say what they hold: the one
  named `COUNTY_AGE` has households. The county tables end in blank rows.
- **Months:** June 2024 to September 2026. The dictionary: "Data are organized as monthly
  snapshots beginning in June 2024."
- **Not read:** SNAP by county and age band (0-4, 5-13, 14-17, 18-54, 55-64, 65+), employed
  members and households by county, and statewide counts of ABAWDs, veterans and others.
  The age bands do not always sum to a county's count: from 28 below it (Kennebec, April 2026)
  to 8 above.
- **Three household figures.** "TOTAL_HOUSEHOLDS" is read. "HOUSEHOLD_COUNT", in the table the
  statewide dollars are read from, is 1 to 7 higher in 10 of the 28 months, and that table's
  "TOTAL_MEMBERS" is 2 to 11 higher than the persons read from June to September 2026. A third
  table's "CASE_COUNT" runs about 600 higher. None of the three is given for a county.
- **Suppression:** none seen.

## Parser brief

For the reports. Built 2026-12-22 as `parse/me.py`, whose docstring has the layouts. Town rows
(step 6) are not read.

1. **Discover.** Scrape `data-reports` and walk the "Geographic Distribution
   of Programs and Benefits" table. Take the Year cell and the month link
   text; use the first PDF link per row, not the "Overflow" one. Label the
   file `<YYYY-MM>` from the index.
2. **Find the county summary page.** It is the one page whose lines start
   with all 16 county names: page 1 in era B, the last page in era A. Do not
   search for "Final Totals". The February and March 2024 files label the
   total row "Grand Total", head the first column "County" where the others
   have "County Name", and have "Final Totals" on no page.
3. **Read cells by position.** Group characters by `top`, split cells on x
   gaps over about 4 pt, and strip spaces inside a cell. Era A headers span
   three lines; locate columns by the "FS"/"SNAP" header words, not by
   index. Re-join the era A wrapped digit, a lone digit line directly under
   Final Totals.
4. **Parse values.** Keep `FS|SNAP Cases` → `households`, `FS|SNAP
   Individuals` → `persons`, `Total FS|SNAP Issuance` → `benefits_usd`.
   Issuance may carry "$", spaces and commas, or be bare digits.
5. **Assert.** Expect 17 rows: 16 counties plus `County Unknown`, the latter
   as an unallocated unit. Assert the rows sum to the total row ("Final
   Totals", or "Grand Total" in February and March 2024), and to the `Maine`
   row where present. If a month line is printed, assert it equals
   the index month; otherwise check that the run date is the following month.
6. **Optional.** Town rows (about 560 per month) for sub-county work. They
   need a town-to-MCD crosswalk, not built.
