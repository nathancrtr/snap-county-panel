# Indiana (in) — source verification

Checked 2026-10-02 (UTC), and STATS Indiana 2026-12-24. Agency: Indiana Family and
Social Services Administration (FSSA), Division of Family Resources (DFR). Two
publications of the same counts: STATS Indiana's monthly table of every county, which the
panel reads for persons, households and benefit dollars, and FSSA's own "Monthly
Management Report" (MMR) PDFs, one per county plus a statewide report, which it reads for
applications.

## In brief

In the panel: persons, households and benefit dollars for all 92 counties and the state,
47 months, January 2023 to November 2026, from STATS Indiana (decided 2026-12-24).
Until then they came from the county PDFs, which covered every county in 16 of 34 months.

- **Against FNA.** The county sum is within 0.5 percent of FNA's in all 45 months FNA has
  published (to September 2026): persons 0.9958 to 0.9996, households 0.9963 to 1.0000 and
  exact in 32 of them. July 2025: persons 577,054 (FNA 577,352), households 275,966 (FNA
  275,966), dollars $112,866,837 (FNA $112,236,049).
- **Dollars** run about 0.5 percent above FNA's (median 1.0056). April 2023 is 2.153 times
  FNA's and carries `fns_benefits_diverge`: FSSA's $112.2M is in line with the months on
  either side, and FNA's $52.1M is not. March 2024 (1.263) is the same in kind.
- **The two publications agree.** The FSSA reports on file print 5,805 of the panel's
  figures (1,889 county-months and 46 statewide months, three measures each), and every one
  is equal. `parse in` checks them all on each run and refuses if one differs, listing every
  cell with both figures and saying what to do. It refuses, where a printed line would do for
  a person at the keyboard, because the parse also runs unattended, and a difference means
  that a month was revised or that one source is wrong. What a person has settled goes in
  `parse/in_.py`: a cell in `SETTLED`, or a month restated whole in `SETTLED_MONTHS`.
- **Two county months of dollars stand out,** kept as printed and unflagged. Sullivan
  County's April 2023 is $504,266, 52 percent above March's $331,556, and May is $321,712;
  its persons rose 4 percent (1,933 to 2,002). Vigo County's July 2023 is $4,043,648, 58
  percent above June's $2,557,011, and August is $2,575,425; its persons rose 6 percent
  (13,615 to 14,455). FNA's county file has Vigo's July 2023 at $4,042,119, so that one is
  in the state's own report to FNA. FNA's file has no April, and no source read explains
  either month.
- **Applications** come from the PDFs alone, and STATS Indiana has none. They are complete
  for 16 of the 34 months from November 2023 to August 2026. The other 18 carry
  `partial_month` on the applications rows only, with null `not_reported` rows for the
  counties no report covers.
- **One source id.** Both publications are `in`. The interim file, the unit ids (`in:18097`),
  the page's addresses and the freshness check are all keyed by it, so a second id would
  make a second Indiana. The archived files tell themselves apart by name:
  `stats-indiana-fssa_<YYYY-MM>.html.gz` and `*.pdf`.
- **August to November 2026.** Persons rose between August and September 2026 in Lake (7.9
  percent), Porter (9.2) and LaPorte (8.6) Counties and fell back in October. Storms on
  August 11 brought a federal disaster declaration (DR-4933) that names all three, and FSSA
  had a waiver for mass replacement of benefits (in.gov's August 2026 disaster page, read
  2026-12-24). No source read says that this raised the count of persons, so no flag is set.
  No county PDF is on file for a month after August 2026, so nothing outside STATS Indiana
  checks the county figures for September to November 2026. Its state row is checked: it
  equals FSSA's statewide report for September and October, and November has no report yet.

## STATS Indiana

- *Page:* `https://www.stats.indiana.edu/fssa_m/index.html`, "FSSA Monthly Reports",
  published by the Indiana Business Research Center at Indiana University from FSSA's data. About the data:
  `https://www.stats.indiana.edu/about/fssa_m.asp`, which gives the range as October 2002
  forward and says that "All data were collected at the end of the reporting month" and that
  "Data may differ slightly from published reports due to rounding." It sends the reader to
  the MMRs for definitions.
- *Request:* one POST to `https://www.stats.indiana.edu/fssa_m/simple_fssa_m.asp` returns
  every county and item for a month as an HTML table (about 530 KB; 30 KB gzipped). The
  fields are `geotype=a`, `geo=S18;CL___`, `year=2026`, `month=11`, `datacode=All` and
  `geo_label=All Counties`. No cookie, script or login is needed. All months share that
  address, so the log gives each one a fragment (`#year=2026&month=11`), which is not sent.
- *Table:* Area, Description, Data. An area is "Indiana" or a county as Census spells it
  ("St. Joseph County"). The three items read are "Total food stamps issued" (`$87,173,270`
  for Indiana in November 2026), "Number of households receiving food stamps" (214,816) and
  "Number of food stamp recipients" (427,806). The county sums equal the Indiana row in
  every month from January 2023.
- *A printed average not to use:* "Food Stamps - average per household" is wrong for Marion
  County in all 47 months (November 2026 prints $1,732.31, where $18,634,174 over 43,317
  households is $430.18). The parser reads no average.
- *Unpublished months:* a page that says "There is no data available for the selected
  month", with status 200. The fetch accepts it only after the newest published month.
- *Terms:* `https://www.stats.indiana.edu/about.asp`, read 2026-12-24: "The data on STATS
  Indiana may be reproduced without permission. When citing data found on STATS, please
  reference "STATS Indiana, using data from [source agency of data set] ."" The page credits
  it in those words. `robots.txt`, read the same day, does not disallow `/fssa_m/`.
- *Timing:* the site's What's New page
  (`https://www.stats.indiana.edu/data_calendar/whats_new.asp`) dates the releases of
  December 2025 to September 2026 at 11 to 22 days after the month ended. Its newest entry
  of any kind was October 20, 2026, so it does not date October's or November's. November's
  was on file 24 days after the month ended.
- *Fetch:* `snap-panel fetch in` asks for the last 19 months and any earlier month not on
  file, a second apart. An FSSA report prints the same month a year earlier, and April 2026's
  statewide report was found six months after its month, so a run has to reach 18 months
  back to refresh every month a new report can print; 19 leaves one to spare. `--all-months`
  asks for every month since January 2023, which is how an older revision would be found;
  `--stats-only` leaves the PDFs out. The page prints the time it was produced, so its table
  is compared, and a month is stored only when a figure or label in it changed.
- *Before January 2023,* not in the panel. The series reaches back to October 2002, with
  faults that would each need a decision: October 2021 is August 2021 printed again, in every
  county and all three measures; April 2014 is missing; and in October 2019 and March to
  September 2020 persons and households run 4 to 51 percent above FNA's (July 2020 the
  highest). In the other 31 months from October 2019 to December 2022 they are within
  1.3 percent, October 2021 among them. No MMR on file prints a month before 2023, so
  nothing on file checks those months but FNA.

Sections 1 to 7 and the notes after them describe FSSA's PDFs.

## 1. Index and file URLs

- Index: `https://www.in.gov/fssa/dfr/forms-documents-and-tools/statistics/`
  ("DFR: Statistics"). It lists a statewide MMR archive by month (30 links, January
  2024 to June 2026) and 92 county links named by county.
- County files: `https://www.in.gov/fssa/dfr/files/MMR-<County>-en-us.pdf` (`secure.in.gov`
  serves the same bytes). The county name
  is title case with spaces encoded (`MMR-Saint%20Joseph-en-us.pdf`, `MMR-Dekalb-en-us.pdf`,
  `MMR-Laporte-en-us.pdf`). There is no month in the URL: the file is overwritten in
  place. On 2026-10-02 every sampled county file (Shelby, Marion, Allen, Lake, Adams)
  had Last-Modified Tue, 14 Apr 2026 and reported March 2026.
- Statewide archive: irregular names under `/fssa/dfr/files/statewide-mmr/` (e.g.
  `MMR-STATEWIDE-en-usJuly2025.pdf`, `JAN2026-MMR-STATEWIDE-en-us.pdf`,
  `MMRApr2026Statewide.pdf`, `May2026MMR-Statewide.pdf`), one outside the folder
  (`/fssa/dfr/files/June2026MMR-Statewide.pdf`, published September 2026). The
  newest archived is `statewide-mmr/Sept2026MMR-STATEWIDE-en-us.pdf` (first fetched
  2026-11-09); the page archived on 2026-11-16 linked none for July 2026. Take hrefs
  from the index; do not synthesize. On 2026-12-04 the page linked July 2026 as
  `statewide-mmr/MMR_SW_Jul2026.pdf`, the first name without the word "statewide".
  The file name, not the folder, says which report a file is (`parse/in_.py`,
  `unit_from_file_name`, used by the fetch and by `parse in`): statewide when it
  contains "statewide" in any case or has "SW" as a whole part, county when it is
  `MMR-<County>-en-us.pdf` (and, at fetch, linked from `/fssa/dfr/files/`).
- Example for July 2025 county data: not on the live site. The Wayback Machine captured
  111 county MMR files on 2025-08-31 (93 distinct names, all 92 counties), e.g.
  `http://web.archive.org/web/20250831033037id_/https://www.in.gov/fssa/dfr/files/MMR-Shelby-en-us.pdf`,
  which is the July 2025 report (cover "Monthly Management Report July 2025"). Captures
  also exist for 2025-10 (280 files), 2025-11 (87) and 2025-12 (19).
- Example for the latest county month: the live file (March 2026).
  Rechecked 2026-12-04: the county files are the August 2026 reports (archived 2026-10-24, unchanged at every weekly fetch to 2026-11-30).

## 2. Format

PDF, 10 pages per county report, text layer good (pdfplumber `extract_text` returns clean
label-value lines). No Excel or CSV. The statewide MMR has the same sections at state level,
without the two by-ZIP tables and with no county table. It runs 9 pages (8 for the January
to August 2024 reports), with the SNAP table on page 6 (page 5 in the 8-page reports).

## 3. Geography

92 counties, one PDF each. Plus a statewide report. Inside each county report, a SNAP
"recipients by ZIP code" table.

## 4. Measures

SNAP page (page 6 of the Shelby March 2026 report), verbatim:
`SUPPLEMENTAL NUTRITION ASSISTANCE PROGRAM (SNAP)` / `March 2026 February 2026 March
2025 Annual Change` / `Total issuance $556,854 $564,685 $579,863 -3.97%` / `Number of
households receiving SNAP benefits 1,489 1,507 1,515 -1.72%` / `Number of recipients
2,955 2,994 3,070 -3.75%` / `Average issuance per household $373.98 …` / `Average
issuance per recipient $188.44 …` / `Number of Applications 170 188 185 -8.11%`.
So each report gives the current month, the prior month and the same month a year
earlier for: benefits (dollars), households, recipients (persons), applications
(count), plus averages. Page 7: `SNAP - RECIPIENTS BY ZIP CODE` with `ZIP Code |
Households | Recipients` rows and `Totals`. Page 9: `HIP 2.0 and SNAP` (Medicaid
expansion members also on SNAP, and "HIP Members SNAP ABAWDs"). Page 10: IMPACT (E&T)
counts. Pages 2-5 are TANF. Charts on pages 5 and 8 leak axis labels into the text.

## 5. Months available

- Live county files: one month only (March 2026 as of 2026-10-02, with February 2026
  and March 2025 as comparison columns inside).
  Rechecked 2026-12-04: still one month per file; it is August 2026, with July 2026 and August 2025 as the comparison columns.
- Statewide archive: January 2024 to June 2026 (no county detail).
  Rechecked 2026-12-04: the project's archive holds the statewide reports for January 2024 to September 2026, 32 of the 33 months; July 2026 is not among them.
- July 2025 county data: recoverable from the Wayback 2025-08-31 captures (92 counties),
  and each later report's "same month last year" column gives July 2025 again in the
  July 2026 report, if that report is ever published.
- Months since March 2026 at county level: not published as of 2026-10-02. The statewide
  June 2026 report was published in September 2026, so county reports may have stopped
  or may be lagging by six months. Unconfirmed either way.
  Rechecked 2026-12-04: county reports were lagging and had not stopped. FSSA replaced all 92 files with the August 2026 reports (Last-Modified 2026-10-09 to 2026-10-21; archived 2026-10-24). No county report for April, May, June or July 2026 is in the archive or among the Wayback captures listed on 2026-10-24. The project made no fetch between 2026-10-04 and 2026-10-24, so whether any of them was posted in between is not known. July 2026 is read from the August reports' prior-month column; April to June 2026 have no county figure.

## 6. Hazards

- Overwrite-in-place: without an archive, only the current month exists per county.
  The project's own archive plus Wayback (captures in 2025-08, 2025-10, 2025-11,
  2025-12, 2026-04 at least) is the only history. Months with no capture are lost unless
  the "prior month" column of the following report fills them.
- Staleness: county files have not changed since 2026-04-14. March 2026 is still the latest;
  nothing newer at county level.
  Rechecked 2026-12-04: the county files changed between 2026-10-09 and 2026-10-21, to the August 2026 reports, and have not changed since (weekly fetches to 2026-11-30). August 2026 is the latest county month.
- Name quirks: `Dekalb`, `Laporte`, `Saint Joseph` (space), `Vermillion`; URL encoding
  of the space.
- Each report embeds three months; the same (county, month, measure) will be observed up
  to three times with possibly different values. Store each with its vintage and prefer
  the earliest "current month" value or flag disagreements.
- Fetch: 200 for both user agents on `www.in.gov` and `secure.in.gov`. Wayback `id_`
  URLs returned the original bytes (208,373 bytes for Shelby July 2025).
- The statewide report has no ZIP table. SNAP households and recipients by ZIP are printed only in each county report (page 7).
- **Suppression:** none found, and none would show in the caseload. No report mentions
  withheld counts, and the 92 counties sum to STATS Indiana's own Indiana row in every month
  from January 2023. The smallest figures are Ohio County's 123 households and 251 persons
  (November 2026) and 10 applications (September 2024). Checked 2026-12-24 by searching the text of every archived PDF for
  wording about withheld counts, and by the smallest figures printed in either publication.
- **Which copy is read.** For persons, households and dollars, the newest archived copy of
  STATS Indiana's table for the month; `parse in` prints any month whose copies differ. For
  applications, a month's own report comes first (*Pipeline notes*, below). If
  FSSA reissued a month's report with other figures, `parse in` would keep the copy
  archived first and print each cell that differs. No two archived reports differ in a
  cell so far.

## 7. Retrieval and structure check

Downloaded `MMR-Shelby-en-us.pdf` with curl and the project agent (HTTP 200,
application/pdf, 208,905 bytes, Last-Modified Tue, 14 Apr 2026 16:42:05 GMT; PDF
metadata Title "Monthly Management Report", CreationDate 2026-04-14). Page 1 cover:
"Shelby County / Monthly Management Report / March 2026 / State of Indiana / … Published
April 2026". Pages 2-10 each start "Monthly Management Report / Reporting Month: March
2026 Location: Shelby County" and end "Run Date: Apr 14, 2026 Page N of 9". The SNAP
block on page 6 is a six-row label-value table whose header row names the three months
("March 2026 February 2026 March 2025 Annual Change"); values carry `$` and commas. The
ZIP table on page 7 lists `ZIP Code | Households | Recipients` rows (20 ZIPs for Shelby)
and a `Totals 1,489 2,955` line equal to the page-6 counts. The Wayback July 2025 copy
has the identical layout with "July 2025 June 2025 July 2024".

## Parser brief

1. Scrape the statistics index for county hrefs (`MMR-*-en-us.pdf`) and statewide
   hrefs; fetch all 92 county files each run and archive; identical bytes are deduped by
   the archiver.
2. Backfill July 2025 (and other 2025 months) from Wayback `id_` captures listed by the
   CDX API (`url=in.gov/fssa/dfr/files/MMR-&matchType=prefix`); record the capture
   timestamp as the vintage.
3. Parse page text; find the page containing `SUPPLEMENTAL NUTRITION ASSISTANCE PROGRAM
   (SNAP)` and the line `Reporting Month: <Month YYYY> Location: <County> County`; raise
   if either is missing.
4. Parse the month header line into three months; rows `Total issuance`, `Number of
   households receiving SNAP benefits`, `Number of recipients`, `Number of Applications`
   → benefits_usd, households, persons, applications for each of the three months,
   flagging the prior-month and prior-year columns as `restated`.
5. Cross-check the ZIP table `Totals` against households and recipients.
6. County name from the cover ("Shelby County") → FIPS; handle "Saint Joseph" (St.
   Joseph), "Dekalb" (DeKalb), "Laporte" (LaPorte).
7. Reconcile the 92-county sum against FNA Indiana for the same month; also against the
   statewide MMR when available.

## Archived, 2026-10-03

`snap-panel fetch in` archives the statistics page, the 92 county reports
(March 2026) and 30 statewide reports. `--wayback` adds county captures from
2025 on: 523 of 609 stored (the other 86 are the 2025-10-30 captures Wayback will not serve) under `data/raw/in/<capture-date>/`, named
`<timestamp>_<file>`.

## Pipeline notes (2026-10-07)

Since 2026-12-24 the panel takes only applications from these reports; what follows on
persons, households and dollars describes the panel before that, and the comparison of
columns and the table of county-months still hold for applications.

`snap-panel parse in` reads every distinct PDF in the archive (640 of 645 files;
five are byte-identical copies under other names), not one fetch date, because
each file is one report month. A file's vintage is its earliest fetch-log
record, which for a Wayback copy is the capture date. It writes
`data/interim/in.parquet`: units `in:<fips>` for the 92 counties and `in:state`
for the statewide report (flag `state_total`), measures `benefits_usd`,
`households`, `persons` (recipients) and `applications`, 2023-01 to 2026-06
(state) and 2023-11 to 2026-03 (counties). It takes about two minutes, most of
it pdfplumber reading the chart pages.

Rechecked 2026-12-04: 2023-01 to 2026-09 (state) and 2023-11 to 2026-08 (counties).

Which column a value comes from. Each report prints its own month, the month
before and the same month a year earlier. A county-month is taken from the
report whose own month it is; else from a report where it is the prior month
(flag `from_prior_month_column`); else from the year-ago column (flag
`from_year_ago_column`). These replace the `restated` flag the parser brief
proposed: the flag says which column, and every printing is compared anyway.
Every other printing of the same cell is compared with the one kept. Across the
archive none differ: 336 county-month cells and 30 statewide cells per measure
are printed by two or three reports, all identically.

County-months available (all four measures):

| Month | Counties | Taken from |
| --- | --- | --- |
| 2023-11, 2023-12, 2024-01 | 92 | year-ago column |
| 2024-02 | 89 | year-ago column (no Wells, White, Whitley) |
| 2024-03 | 3 | year-ago column |
| 2024-04 | 1 | year-ago column |
| 2024-07 | 92 | year-ago column |
| 2024-09 | 2 | year-ago column |
| 2024-10 | 92 | prior-month column |
| 2024-11, 2024-12, 2025-01 | 92 | report month |
| 2025-02 | 89 | report month (no Wells, White, Whitley) |
| 2025-03 | 92 | 3 report month, 1 prior month, 88 year-ago column (March 2026 reports) |
| 2025-04 | 1 | report month |
| 2025-06 | 92 | prior-month column |
| 2025-07 | 92 | report month |
| 2025-08 | 2 | prior-month column |
| 2025-09 | 54 | 2 report month, 52 prior month |
| 2025-10 | 54 | report month |
| 2025-12 | 1 | prior-month column |
| 2026-01 | 1 | report month |
| 2026-02 | 92 | prior-month column |
| 2026-03 | 92 | report month |

Rechecked 2026-12-04, rows that changed: 2024-09, 88 counties, year-ago column (no Jackson, Knox, Parke, Putnam); 2025-08, 92 counties, 88 prior-month and 4 year-ago column; 2025-09, 90 counties, 88 report month and 2 prior month (no Parke, Putnam); new rows 2026-07, 92, prior-month column, and 2026-08, 92, report month. The other rows stand.

No county figures exist in the archive for 2023-01 to 2023-10, 2024-05, 2024-06,
2024-08, 2025-05, 2025-11 or 2026-04 on. Gaps are not filled and absent counties
get no rows. The statewide rows cover every month from 2023-01 to 2026-06
(2023-01 to 2023-11 from year-ago columns, 2023-12 from the January 2024
report's prior month).

Rechecked 2026-12-04: no county figures for 2023-01 to 2023-10, 2024-05, 2024-06, 2024-08, 2025-05, 2025-11, 2026-04 to 2026-06, or after 2026-08. The statewide rows run to 2026-09. Absent counties do get rows, since the decision of 2026-10-12 (Open questions, below): a null `not_reported` row for each measure in every month from November 2023 to August 2026 (1,239 per measure), with `partial_month` on every county row of such a month.

Checks:

- The county sum equals the statewide report exactly, for all four measures, in
  each of the 13 months with all 92 counties. No `component_mismatch`.
  Rechecked 2026-12-04: 16 months now have all 92 counties (the 13, and 2025-08, 2026-07 and 2026-08); the county sum equals the statewide report in all 16, for all four measures.
- The ZIP table Totals line equals the report month's households and recipients
  in all 610 distinct county reports. Large counties print the ZIP table in two
  columns, so Totals can sit mid-line.
- The cover name, the `Location:` on the table page and the file name agree in
  every report.

What the parser refuses (`ParseError` naming the file and page): a file name
that is neither a county nor a statewide report name (the message says where to
add a new one; the fetch leaves such a link unarchived and fails after archiving
the rest); a cover that is
not `<unit>` / `Monthly Management Report` / `<Month YYYY>`; a file whose name
implies another county; no SNAP table, or more than one (the chart page also
carries the SNAP heading, so the table page is the one followed by the column
header); a `Reporting Month` line that disagrees with the cover; column months
that are not the report month, the month before and the year before; a row label
out of order or changed, or a cell that is not a comma-grouped integer (`$` for
issuance); a county report without exactly one ZIP Totals line, or one that
disagrees with the table; a county name not in the crosswalk.

Reconciliation against FNA (FNA data to 2026-09). `build` sums the county rows.
In the 13 complete months the county sum is within 2% of FNA for every measure:
persons 0.9958 to 0.9996, households 0.9963 to 1.0000 (exact in 10 of 13),
benefits 1.0004 to 1.0183. July 2025: households 275,966 (FNA 275,966),
persons 577,054 (FNA 577,352), benefits $112,866,837 (FNA $112,236,049).
Every `fns_gap` month is a month with missing counties. February 2024 and
February 2025 (89 counties) pass the 2% tolerance although three counties are
missing, because Wells, White and Whitley hold under 1% of the caseload.

The statewide rows against FNA, 2023-01 to 2026-06: households 0.9963 to
1.0000, persons 0.9958 to 0.9996, never outside 2%. In about one month in three
both sit 0.3 to 0.4% below FNA instead of matching (2023-04, 2023-09, 2023-12,
2024-03, 2024-06, 2024-08, 2024-11, 2025-05, 2025-08, 2025-11, 2026-01, 2026-02,
2026-05); unexplained. Benefits run about 0.5% above FNA, and five months exceed
2%: 2023-04 (FSSA $112.2M, FNA $52.1M), 2024-03 ($122.4M, $96.9M), 2023-05
(1.045), 2023-01 and 2023-08 (1.026). FSSA's series is smooth through those
months, so the FNA figures look like the outliers (compare New York's net
issuance note).

Open questions:

- Decided 2026-10-12: from November 2023 to March 2026 every county has a row
  for every measure. A county no report covers is a null `not_reported` row,
  every county row of such a month carries `partial_month`, and `build` flags
  the month `fns_partial` instead of comparing it. 13 months are complete; the
  other 16 are partial, including February 2024 and 2025, which the 2% test
  used to pass with three counties missing.
  Rechecked 2026-12-04: 16 months are complete and 18 partial, of the 34 from November 2023 to August 2026.
  Since 2026-12-24 this holds for applications only. The other three measures are complete in every month and are compared with FNA in every month it has published.
- The two averages, the TANF pages, HIP 2.0 members on SNAP and "HIP Members
  SNAP ABAWDs" (page 9) and the IMPACT employment and training counts (page 10)
  are not parsed. The ABAWD count covers only HIP members, so it is not a
  county ABAWD count.
- The ZIP table (households and recipients by ZIP) is not parsed.
