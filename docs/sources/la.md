# Louisiana (la) — source verification

Checked 2026-10-02 (UTC). Agency: Louisiana Department of Health (LDH) since October 1,
2025; before that the Department of Children and Family Services (DCFS). Publication:
"Program Statistics" PDFs by state fiscal year (July to June), by parish and region.

## In brief

Louisiana reports by parish (its counties): 64 parishes and one unit with no parish,
`la:other_virtual`, the reports' Other and Virtual rows. The panel holds July 2024 to
November 2026 in the build of 2026-12-21, with closures effective August 2024 to December
2026. Persons and households are within 2% of FNA in every month except November 2025
(persons 0.952, households 0.970; the federal funding lapse) and March 2026 (0.957 on
both), which carry `fns_gap`. July 2025: 805,633 persons against FNA 800,046 (1.007) and
396,857 households against 393,849 (1.008). Benefits are within about 1% of FNA except
September and October 2024 (0.918, `fns_benefits_diverge`, and 0.952), the months after
Hurricane Francine, and August 2026 (0.977). February 2026's are not compared, because most
of the month's parish dollars are left out as misprinted. October and November 2026 are
`fns_missing`.

Three of the reports print parish figures that are wrong, and those cells are null with
`source_defect` (decided 2026-12-22; section 12). February 2026's benefit dollars, from
Plaquemines to the end of the alphabet, are each the row before's. January 2026's SNAP
applications, certifications and rejections, from Ouachita on, have the same slip. Eight parishes
in November 2024 and East Feliciana in June 2025 print zero applications. November 2024's
statewide applications leave the eight out, so they are null too.

The people and households of Cameron, East Feliciana and St. Helena look too low in every month and
carry `doubtful_value` (decided 2026-12-22; section 12): the report's benefits come to more than $300
for each person there and less than $220 elsewhere, and FNA has the same dollars for far more people.

The program moved from DCFS to the Louisiana Department of Health on October 1, 2025, and
the published series did not change with it, so October 2025 is not a `series_break`
(decided 2026-12-01, issue #15; it was one from 2026-10-12 until then, and every later row
carried `after_series_break`). The old department's site went on serving the
participation, age and applications reports, its copies equal LDH's in every cell through
October 2025, and no parish's count jumps between September and October (section 11). The
ratio to FNA runs through the move (persons 1.014 in September 2025, 1.004 in October).
The closures report is the exception: LDH has published three of its months two ways.
Its file of December 2025, like DCFS's copies, and its file of July 2026, the one the parser
reads, head two of the same pages a month apart; the July file's September 2025 figures are
in no earlier copy, and the December file's November 2025 figures are in no month of the
July file. Closures effective September, October and November 2025 keep the July file's
values and carry `effective_month_disputed` (decided 2026-12-02). The values stay until LDH
says which dating is right (decided 2026-12-08; section 11, issue #46). Closures are statewide only and dated by the month they took effect
(`closure_effective_month`). Closures effective December 2025 and February 2026 print the
same page, so both are null with `source_defect` (decided 2026-10-23). Closures effective
September 2026 carry `redets_extended_storm`; the deferred cases came due in October, whose
report prints no footnote, so October carries no flag and the page's note says to read the two
months together (decided 2026-11-21). Benefits printed with cents are rounded half
up and flagged `cents_rounded`. Section 10 says what the page's two Louisiana panels draw.

## 1. Index and file URLs

- Index pages (one per SFY): `https://ldh.la.gov/page/program-statistics-2025-2026`
  (SFY 2026, July 2025 to June 2026), `https://ldh.la.gov/page/program-statistics-2026-2027`
  (SFY 2027, July 2026 on), and `…-2024-2025`, `…-2023-2024`, `…-2022-2023`,
  `…-2021-2022` (200); `…-2019-2020` and earlier return 404. The older URL
  `https://www.ldh.la.gov/supplemental-nutrition-assistance-program/program-statistics-2025-2026`
  returns 404; the `/page/` path is the live one. The LDH resources listing
  `https://ldh.la.gov/resources?cat=178&d=0&y=0&s=0&q=` also lists the same PDFs.
- File pattern: `https://ldh.la.gov/assets/docs/searchable/OFS/Statistics/Stats<YY>-<YY+1>/SNAP/fy<YYYY+1>_FS_<Report>.pdf`
  where the report keys are `SFY_Totals`, `Rec_Pov`, `Cases`, `Redets`, `Cases_Rec`,
  `Part_Reg`, `Ben_FY`, `Closures`, `Apps`, `Age`, `Apps_Reg`, `HH_Earned_Income`,
  `Apps_Mon`. Case differs between years (`fy2025_fs_Part_Reg.pdf` lower-case `fs` in
  SFY 2025, `fy2026_FS_Part_Reg.pdf` upper-case in SFY 2026; SFY 2026 `Age` is
  `fy2026_FS_Age.pdf`); take hrefs from the index page.
- July 2025 and the latest SFY 2026 month (June 2026):
  `https://ldh.la.gov/assets/docs/searchable/OFS/Statistics/Stats25-26/SNAP/fy2026_FS_Part_Reg.pdf`
  (Last-Modified Mon, 13 Jul 2026, 911,307 bytes; 24 pages, June 2026 first, July 2025
  last). Latest month overall (August 2026):
  `https://ldh.la.gov/assets/docs/searchable/OFS/Statistics/Stats26-27/SNAP/fy2027_FS_Part_Reg.pdf`
  (Last-Modified Wed, 09 Sep 2026, 4 pages: August 2026, July 2026).

## 2. Format

PDF only; text layer clean (pdfplumber returns one parish per line). Each SFY file is
cumulative and re-published as months are added (the SFY 2027 file already has two
months). No Excel or CSV.

## 3. Geography

64 parishes grouped into nine regions (Region 1 - Orleans … Region 9 - Monroe), each
with a "<Region> Region Totals" row, then `Other`, `Virtual 1`, `Virtual 2`, `Virtual 3`,
their subtotal and `STATE TOTALS`. The subtotal prints as `Other/Virtual Totals` or
`Others Totals`, varying by month within one file. "Other" holds a few hundred cases with
no parish.

## 4. Measures

- `Part_Reg` "REGIONAL SNAP PARTICIPATION REPORT <MONTH YYYY>", header verbatim:
  `PARISH SNAP LACAP TOTAL HH RECIPIENTS BENEFITS BENEFITS REINSTATED` with a line above
  reading `BENEFITS` / `REINSTATED MINUS` (the last three columns are Benefits, Benefits
  Reinstated, and Benefits minus Reinstated). Units: SNAP cases, LaCAP cases (Louisiana
  Combined Application Project: a simplified SNAP for one-person households aged 60 or
  over who receive SSI, per DCFS's LaCAP 2 brochure and policy K-1310, checked 2026-10-28), total households, recipients
  (persons), dollars. Two pages per month, newest month first.
- `Cases` "SNAP CASES BY PARISH & REGION / STATE FISCAL YEAR 2025-2026": one wide table,
  header `July 2025 Aug 2025 … June 2026 CASE CHANGE PERCENT CHANGE CASE CHANGE PERCENT
  CHANGE` (month-over-month and year-over-year; the text layer garbles one header word as
  "CIANIE"). Households (total cases) only.
- `Age` "SNAP RECIPIENTS BY CHILDREN AND ADULTS <Month YYYY>": `PARISH CHILDREN (UNDER
  AGE 18) ADULTS TOTAL RECIPIENTS`, two pages per month.
- `Apps` "SNAP APPLICATIONS PROCESSED <MONTH YYYY>": `Applications Received
  Certifications Rejections % %` over `PARISH SNAP LaCAP Total SNAP LaCAP Total SNAP
  LaCAP Total Certified Rejected`, by parish, two pages per month (24 pages for SFY 2026).
- `Closures` "SNAP - Cases Closed by Reason / June Report - Closures Effective July
  2026": state-level only, reason × count × percent (e.g. "Procedural Reasons Total
  18,466 64.11%", "Failure to complete redet 5,594 19.42%", "Failed to complete interview
  958 3.33%"). Not by parish.
- `Apps_Mon`: state-level applications received by month with LaCAP split.
  `Redets`, `Rec_Pov`, `HH_Earned_Income`, `Ben_FY`, `SFY_Totals`, `Cases_Rec`: state or
  annual summaries (not inspected in full).

## 5. Months available

- On LDH: index pages exist from SFY 2022 (July 2021; contents of the 2022-2024 pages
  not inspected) through August 2026 (checked 2026-10-02). July 2025 is in
  the SFY 2026 file (STATE TOTALS July 2025: 396,857 cases; 805,633 recipients in the Age
  report). Latest: August 2026 (SFY 2027 file). June 2026: 320,603 cases, 635,406
  recipients, $118,390,311.60 benefits.
- Lag: the SFY 2026 file was last modified 2026-07-13 (June data); the SFY 2027 file on
  2026-09-09 (August data). About one to six weeks.

## 6. Hazards

- Program move: SNAP moved from DCFS to LDH on October 1, 2025 (LDH news "snap to ldh";
  DCFS "transition2025"). LDH now hosts the pre-move SFY files too, under the same path
  scheme, and the SFY 2026 tables run July 2025 to June 2026 without a visible break
  (October 2025 387,703 cases → November 361,823 → December 371,568; the November dip
  is the federal shutdown month, not the transfer). Record the break date anyway; the
  reporting system may have changed. (Checked 2026-12-01, section 11: it did not, as far
  as the published counts show, and the break is no longer flagged.)
- Fetch: `ldh.la.gov` returns 403 to the project user agent (118-byte body) and 200 to a
  browser user agent for the index pages. Directory listing is 403. On 2026-10-04 the
  PDFs were served to the project agent; `archive()` falls back to the browser agent
  when refused and logs which agent was used.
- SFY files are cumulative and overwritten; vintages must be kept. The SFY 2027 index
  page exists before the year is over, so discovery must handle a partial file.
- The `Cases` wide table has blank-looking spacer rows that extract as "0 0" and region
  header rows with trailing "0 0"; and in `Part_Reg` a value split by a space
  ("Shreveport Region Totals 45,770 771 4 6,541 94,381 …" in July 2025, where 46,541
  broke into "4 6,541"). Parse by token count per line and raise on surprises.
- Parish names include spaces and periods ("St. John the Baptist" prints as "St. John";
  "East Baton Rouge"; "LaSalle" prints "Lasalle"). Match on a fixed 64-name list.
- `Other` and `Virtual` rows have no parish; include in state total checks only.
- Filename case varies by year; use index hrefs.
- **Suppression:** none. No report mentions withheld counts, and small counts are
  printed: Cameron Parish prints 4 applications (November 2025) and 2 rejected (December
  2025), and the LaCAP columns print every number from 0 to 10. The zero applications of
  November 2024 and June 2025 are misprints (section 12). Checked 2026-12-24 by
  searching the text of every archived file for wording about withheld counts, and by
  the smallest figures printed.
- **Which copy is read.** `parse la` reads the files of the newest LDH fetch, so a month
  LDH restates in the file for the year in progress carries the restated figures. Closed
  years are read from the one copy archived of each, and the Wayback Machine's copy of
  the closures report gives no row (section 11).

## 7. Retrieval and structure check

Downloaded nine SFY 2026 PDFs and three SFY 2027 PDFs with curl using a browser user
agent (HTTP 200, application/pdf); the project agent got 403 on every one.
`fy2026_FS_Part_Reg.pdf`: 24 pages, two per month from June 2026 back to July 2025. Each
page starts `REGIONAL SNAP PARTICIPATION REPORT` / `JUNE 2026` / `BENEFITS` / `REINSTATED
MINUS` / `PARISH SNAP LACAP TOTAL HH RECIPIENTS BENEFITS BENEFITS REINSTATED`, then
`Region 1 - Orleans` followed by parish lines such as `Jefferson 24,033 367 24,400 46,349
$8,872,309.00 $0.00 $8,872,309.00`, a `Orleans Region Totals …` line, and so on through
Region 9 on the second page, ending `Other 159 2 161 302 $607.00 $0.00 $607.00`, three
`Virtual n 0 0 0 0 $0.00 $0.00 $0.00` lines, `Others Totals …` and `STATE TOTALS 315,608
4,995 320,603 635,406 $118,390,311.60 $0.00 $118,390,311.60`. `fy2026_FS_Age.pdf` has
the same page structure with three numeric columns (`Jefferson 20,503 25,846 46,349`).
`fy2026_FS_Cases.pdf` is two pages with 12 month columns plus four change columns per
parish.

## 8. Pipeline findings (2026-10-04)

From building `fetch/la.py` and `parse/la.py` against the SFY 2026 and SFY 2027 files
fetched 2026-10-04 (4,784,657 bytes: two index pages, eight PDFs).

- Link text is not unique on the index page: the FITAP section repeats "Applications
  Processed" and "Cases Closed By Reason". Links are taken only from the SNAP section (the
  `<h2>` anchored `id="SNAP"` to the next `<h2>`).
- Last-Modified: SFY 2026 files 2026-07-13, SFY 2027 files 2026-09-09. The SFY 2027 files
  hold July and August 2026; its Closures file holds the reports effective August and
  September 2026.
- Split numbers: every case in these files is on the `Shreveport Region Totals` row of
  Part_Reg (July, September, October, November, December 2025, May and June 2026, July
  2026). The cause is a space glyph drawn over the number's first digit, so the two words
  touch (gap −0.06 pt). The parser joins touching words and flags the cell
  `split_number_joined`. Region totals are checked, not emitted, so no emitted row carries
  the flag yet. Age and Apps have no splits.
- February 2026 Part_Reg prints the Shreveport region's BENEFITS as `19,064,931`, with no
  `$` and no cents. The parser reads that as whole dollars; the row and region checks
  confirm it.
- Benefits carry cents in 33 parish-months and 8 statewide months across both files (for
  example Caddo July 2025, `$8,944,944.80`). Emitted as whole dollars, rounded half-up, flagged
  `cents_rounded`. Benefits Reinstated is $0.00 in every row and month.
- Checks: every region total equals its parishes, every subtotal its Other and Virtual
  rows, STATE TOTALS the regions plus the subtotal, and the Age report's total recipients
  equal Part_Reg recipients for every parish and month, in all 14 months. The one
  disagreement is January 2026 Apps certifications: Other prints `34 1 36` and STATE
  TOTALS `11,605 462 12,068`. The printed total is kept and flagged `component_mismatch`.
- Virtual 1-3 are zero in every report and month; Other and Virtual go to one non-county
  unit, `la:other_virtual`.
- Closures pages are headed "<Month> Report - Closures Effective <MONTH YYYY>". The
  parser dates them by the effective month (flag `closure_effective_month`), so SFY 2026
  covers August 2025 to July 2026 and closures effective July 2025 are in the SFY 2025
  file, which is not fetched. Six category totals (earned income, unearned income, other
  eligibility, procedural, sanction, other reasons) each equal their reasons, and State
  Total equals the categories. "Application Withdrawal" falls under the sanction total.
  The May 2026 report prints "Failure to comply with SIEVS" with no figures (null,
  `not_reported`); no other month prints that reason. The August 2026 report carries the
  footnote "*August REDETS & SRs were extended one month due to Tropical Storm Arthur*"
  (flag `redets_extended_storm`); its procedural closures fall to 4,996 from 18,657.
- The September 2026 report (closures effective October 2026) prints no footnote, but the
  deferred cases close there: "Failure to complete redet" and "Failure to complete SR" are
  6,248 and 2,620 in August, 56 and 42 in September, and 9,158 and 5,718 in October
  (8,868, 98 and 14,876 together). Procedural closures are 24,126, the most since April
  2026, and the State Total 30,899. The caseload moves the other way: households rise from
  311,341 in August to 324,244 in September and persons from 620,176 to 651,543, the
  month the closures were put off, and fall back in October, when the deferred closures took
  effect, to 311,072 households and 620,937 persons (LDH posted October on 2026-11-17;
  archived 2026-12-03). The parser puts no flag on October, because the flag means the source printed the footnote;
  the closures panel's note in `docs/site/state-notes.yaml` says to read September and
  October together (decided 2026-11-21).
- The SFY 2026 closures file prints the November Report (effective December 2025,
  page 8) twice: the January Report (effective February 2026, page 6) has the same
  State Total (27,643), category totals and reasons, except "Individual does not meet
  Program Requirement" (2 on page 8, 2,336 on page 6) and "Other" (2,397 and 63), which
  trade 2,334 cases inside Other Eligibility's 3,589. The pages run newest first. Which
  month the figures belong to is unknown, so since 2026-10-23 the parser
  nulls every closure count of both months and flags them `source_defect`
  (`repeated_closure_months`: two months of one report with the same State Total and
  category totals). A later vintage of the PDF may correct one.
- Reconciliation against FNA (persons, households, benefits; tolerance 2%): July 2025 to
  June 2026 are within 2% except November 2025 (persons 0.952, households 0.970: the
  shutdown month) and March 2026 (persons 0.957, households 0.957). In March, Louisiana
  falls from 686,237 to 643,292 persons while FNA goes from 681,120 to 672,465; in April
  the two agree again (637,574 against 632,015). Benefits are within 1% in every month
  (February 2026 0.990 by the state's printed total; section 12). Months FNA has not yet published carry `fns_missing` (August and
  September 2026 in the build of 2026-11-19).

## 9. The year before the window (2026-10-24)

`fetch la` starts at SFY 2025 since 2026-10-24 (`FIRST_SFY`), so every vintage `parse la`
reads holds July 2024 onward: participation, ages and applications from July 2024, closures
effective August 2024 onward, so closures effective July 2025 are now in the panel. The
SFY 2025 index page and its four PDFs (`fy2025_fs_*.pdf`; 4,122,823 bytes together) were archived
2026-10-24 under the same LDH URL pattern; the SFY 2027 files were re-issued with months to
October 2026 the same day. The 2021-2024 index pages are still unopened.

- Two SFY 2025 printing quirks, each now handled with a test. January 2025's Part_Reg page 12
  prints the Shreveport region's BENEFITS as "17,739,340" beside "$17,739,340.49": a bare
  cell cannot show cents, so it takes them from reinstated plus the net when within a dollar
  (anything further still raises). July 2024's Apps page 23 prints Pointe Coupee's
  percentages as "- -" beside 83 certified and 92 rejected: the percentages are checked when
  printed and dropped either way, so a dash passes.
- No SFY 2025 closures page repeats another; the only `source_defect` months remain December
  2025 and February 2026.
- Reconciliation, July 2024 to June 2025: persons and households within 2 percent of FNA in
  every month. Benefits are 0.918 of FNA in September 2024 (`fns_benefits_diverge`) and 0.952
  in October 2024, the months after Hurricane Francine (September 2024); FNA's
  figure probably holds disaster replacements, unconfirmed.
- Closures effective November and December 2024 are 9,535 and 5,502 against 23,000 to
  31,000 in the months around them, with no footnote on either page; cause unexamined
  (Francine's redetermination extensions are a candidate). January 2025 is 40,012, of which
  10,409 are "Individual does not meet Program Requirement", that row's largest month; the
  row runs 883 to 10,409 through July 2025 and 2 to 301 after (the August 2025 recoding,
  section 10).

## 10. Closures by reason and applications: what the page draws (2026-10-15)

Louisiana's applications page (`/state/la/flows/`, linked from the state page) draws two
statewide panels (`src/snap_panel/site/mechanism.py`; `docs/site/design.md`, *Applications and
closures*): cases closed by reason, from `Closures`, and applications
certified and rejected, from `Apps`. This section holds what a reader of those panels
needs beyond sections 4, 8 and 9.

**Closures (`Closures`).** State only, one page per report month, dated in the panel by
the month the closures took effect. By effective month the three files run August 2024 to
October 2026 (checked 2026-10-15). Header verbatim: `SNAP - Cases Closed by Reason` /
`<Month> Report - Closures Effective <MONTH YYYY>` / `PERCENTAGE` / `REASON TOTAL OF TOTAL`.
The rows, verbatim from the October 2026 page, under their six category totals:

- `Earned Income Total`: `Failed Net Income Test`.
- `Unearned Income Total`: `Failed Gross Income Test`, `Individual is Not receiving SSI`.
- `Other Eligibility Total`: `Failed Resource Test`, `Failed due to Resource Transfer`,
  `Failure due to Voluntary Withdrawal`, `Failed Residency Requirement`, `Individual is
  Out of Home`, `Failed due to Incarcerated Applicant`, `No Eligible Children`, `Case Name
  Deceased`, `Failed Citizenship Requirement`, `Individual does not Purchase and Prepare
  Meals Together`, `Disqualified due to an IPV`, `Individual does not meet Program
  Requirement`, `Other`, `Individual does not meet Age Requirement`, `Individual is
  Receiving Benefits in Another Case`, `ABAWD Individual Failed to Meet Requirements to
  Work 20 Hrs/Week`, `Not a One Person Household Ineligible for LaCAP`.
- `Procedural Reasons Total`: `Failed to Provide required information within specific
  timeframe`, `Failure to complete redet`, `Failed to complete interview`, `Failure to
  complete SR`.
- `Sanction Reasons Total`: `Failure due to E&T Sanction`, `Failure due to non
  cooperation with Quality Control`, `Fail to register for Work - HiRE`, `Application
  Withdrawal`.
- `Other Reasons Total`: `Client Request`.

The panel stacks the six categories, prints procedural closures as a share of the State
Total, and tabulates the four procedural reasons and the ABAWD row. There is no parish
breakdown of closures.

- **The ABAWD row is zero in every month.** `ABAWD Individual Failed to Meet Requirements
  to Work 20 Hrs/Week` reads `0 0.00%` on every page from closures effective August 2024
  to October 2026 (27 pages checked 2026-10-15). `Failure due to E&T Sanction` is 0 in
  every month as well, and `Fail to register for Work - HiRE` runs 0 to 5. Nothing in the
  files shows whether closures for the time limit are coded under this row, under
  `Individual does not meet Program Requirement`, or under `Other`. A zero here is
  therefore not evidence that no case closed for the time limit.
- **Two reasons trade places in August 2025.** `Individual does not meet Program
  Requirement` runs 883 to 10,409 a month through closures effective July 2025, then 2 to
  301 from August 2025 on (except the February 2026 page, a `source_defect` month). `Other`,
  under Other Eligibility, runs 30 to 82 through July 2025, then 810 to 9,537 (9,537 in
  March 2026, 7,557 in July 2026). This looks like a reclassification between the two rows.
  Neither the file nor the index page explains it. Both rows sit inside `Other Eligibility
  Total`, so the category the panel draws is not moved by it; a rise in `Other` alone is
  not new closures.
- **Low months.** Closures effective November and December 2024 (9,535 and 5,502) are far
  below the months around them, and the files give no reason (section 9).

**Applications (`Apps`).** Monthly, by parish; the panel uses the STATE TOTALS row. Outcomes
are certified and rejected only. Withdrawn applications have no column, and no denial
reasons are published; `Application Withdrawal` appears only as a closure reason, under
`Sanction Reasons Total`. The panel's certification rate is certified over certified plus
rejected, which is the percentage the report prints. LaCAP applications fall to 12 in May
2026 and 0 in June 2026 (`Apps_Mon`, the statewide monthly summary), so the LaCAP columns
are not a stable series; the panel draws the totals.

**Published and not read.** `Redets` ("Redeterminations Processed") gives cases
re-certified and cases closed at redetermination, by parish and month, from July 2024. Its
"Closures" column is not defined and does not reconcile to the closure-reason table, which
counts by effective month. `Apps_Mon` and `Apps_Reg` are statewide and year-to-date
summaries of `Apps`; on the SFY 2026 index page the `Apps_Reg` link serves a
redeterminations report instead, so a file's page title should be checked against its
link text before it is parsed. LDH publishes no timeliness measure, no churn series and
no counts of ABAWDs, exemptions or work registrants.

## 11. The October 2025 move is not a series break (2026-12-01; the closures account 2026-12-08)

The parser flagged October 2025 `series_break` from 2026-10-12 because the program changed
agencies that month and the reporting system might have changed with it. Issue #15 asked for
a parish-by-parish comparison across the month. Two of the three checks below are against it
being a break, and the third found a discrepancy of another kind in one report.

**Three of the four files are the same files.** DCFS's site went on serving the SFY 2026 participation
report after the move, under the path LDH uses, and the Wayback Machine holds four captures
of it. Each was read with `parse/la.py` and set beside LDH's copy as archived on 2026-10-04
(`data/raw/la/2026-10-04/fy2026_FS_Part_Reg.pdf`), month by month: 64 parish rows, the
Other and Virtual rows and STATE TOTALS, seven columns each, 483 cells a month.

| Capture (UTC) | Host | SHA-256 | Months | Cells that differ |
|---|---|---|---|---:|
| 2025-10-06 10:24:43 | www.dcfs.louisiana.gov | `3f7af265eb5ccdb82cc513a575f1857a89d9bec638602603fbfff94fcfed53b1` | July, August 2025 | 0 |
| 2025-10-31 01:37:38 | dcfs.louisiana.gov | `fd5fb187b98992799779891db6bbcdfe7bcbb4c3b725fdbf476791440a26113e` | July to September 2025 | 0 |
| 2025-12-17 06:46:06 | www.dcfs.louisiana.gov | `2479f2b033e9b883a72a9cbdfe6448630d5b5baf74a428ffe9ca87208c17caf1` | July to October 2025 | 0 |
| 2026-02-14 01:59:10 | www.dcfs.louisiana.gov | the same bytes | July to October 2025 | 0 |

The capture address is
`https://web.archive.org/web/<timestamp>id_/https://<host>/assets/docs/searchable/OFS/Statistics/Stats25-26/SNAP/fy2026_FS_Part_Reg.pdf`.
All four captures were made after the move, so they show that the months before it are, at
LDH, what DCFS's site was serving after October 1, and that October 2025, the first month
under LDH, was printed in the same report on DCFS's own site. They show that no month was
restated. They cannot show how October was counted, which rests on the comparison of
parishes below. The age and applications
reports are the same files too: DCFS's copies captured 2025-12-17 06:46:12
(`fy2026_FS_Age.pdf`, SHA-256 `bb3dcf114585025fead97f0f3343fb02fbe30a35e80a2fd3890313d93268d1d2`;
`fy2026_FS_Apps.pdf`, `577402a98cb10c2c39c642f1d7b1b39578fe85d4f00f61f918c1129f03f06b47`)
equal LDH's for July to October 2025 in all 207 and 759 cells a month. These captures are
not archived, because no parser reads them (the one closures capture that is archived, LDH's
own, is below); `scripts/check_series_continuity.py la 2025-10 --la-capture <file>` repeats
the comparison on a downloaded copy of any of the four reports.

**The closures file is not the same: LDH has published three of its months two ways.**
DCFS's site went on serving the closures report too. The Wayback Machine holds four captures
of DCFS's copy, and one of LDH's copy, at the address the parser reads, from before LDH's
file of July 2026. Each figure is a page's State Total, under the effective month its
heading gives:

| Copy | Captured (UTC) | SHA-256 | Effective Aug 2025 | Sep 2025 | Oct 2025 | Nov 2025 |
|---|---|---|---:|---:|---:|---:|
| DCFS, www.dcfs.louisiana.gov | 2025-10-06 10:24:43 | `bb3c0207cb26aa6ad573cd0d9b6cab68d8789135d1ebcbb03689bd8e79b442d1` | 25,941 | | | |
| DCFS, dcfs.louisiana.gov | 2025-10-31 01:37:35 | `e13319a78b61a086b1570bdaccf63eab8f8a5cc5b60144a5299183998dd7ffcb` | 25,941 | 23,539 | | |
| DCFS, www.dcfs.louisiana.gov | 2025-12-17 06:46:06 and 2026-02-14 00:34:33 | `cf3e9a05a213797d07ffeaabc700769380cc7bfc26cc4b6861dcd1e30c26966b` | 25,941 | 23,539 | 23,254 | |
| LDH's file of December 2025, ldh.la.gov | 2026-01-16 00:40:51 | `579f2991cf0a0ef3ceaad8d673982ce485a1cf23038fc519d10b6d35dc483275` | 25,941 | 23,539 | 23,254 | 22,012 |
| LDH's file of July 2026, archived 2026-10-04 | | `a8fd8869aed83183c15f2c0b83882ec6b1a74342fa0c3b08c3dde1428c773d7b` | 25,941 | 26,468 | 23,539 | 23,254 |

The capture address is
`http://web.archive.org/web/<timestamp>id_/https://<host>/assets/docs/searchable/OFS/Statistics/Stats25-26/SNAP/fy2026_FS_Closures.pdf`.
LDH's file of December 2025 is 172,091 bytes. The capture's response gives its original
Last-Modified as Mon, 15 Dec 2025 18:10:31 GMT, the PDF's creation date is 2025-12-15, and LDH
was still serving it when it was captured on 2026-01-16. LDH's file of July 2026 has
Last-Modified Mon, 13 Jul 2026 14:12:59 GMT; every LDH fetch since 2026-10-04 has found it,
and so has every capture the Wayback Machine serves from 2026-08-06 on. The Wayback Machine
lists no capture of the address between 2026-01-16 and 2026-08-06. The file is cumulative and
replaced each month, so the headings changed in one of the files between those two captures,
and which one first held the July file's September figures is not known.

The pages match reason by reason. LDH's file of December 2025 equals DCFS's copy of
2025-12-17 for August to October. Its pages for September and October are the July file's
pages for October and November. The July file's September figures (26,468) are in no earlier
copy from either department, and the December file's November figures (22,012; 16,368
procedural, 9,220 of them for a semi-annual report not completed) are in no month of the
July file. So the two datings are two files of LDH's own, not the two departments', and
neither file says why its headings are what they are. Which dating is right is not known
from the files.

The panel reads LDH's file of July 2026, the newest LDH fetch, and the closures panel's note
on the page says so. Closures effective September, October and November 2025 carry
`effective_month_disputed` (decided 2026-12-02): the values are as that file prints them,
the months are drawn and marked, and the parser names each month with its State Total
(26,468, 23,539 and 23,254) and stops if LDH's file ever prints another, so a changed file is
looked at before the flag is dropped. The December file stops at November 2025, so whether
later months moved too cannot be checked, and they carry no flag; the July file's December
2025 page is the one it prints twice (section 8). This is a question about the labels in one
report; nothing in either file changes what a closure is.

DCFS's captures of the four reports are not archived, because no parser reads them. LDH's
file of December 2025 is: `fetch la --wayback` stores it as
`data/raw/la/2026-01-16/20260116004051_fy2026_FS_Closures.pdf`, because `parse la` compares it
with the file it reads (`parse/la.py` `compare_closure_editions`). The parse takes no row from
it, prints the months the two print differently, and stops if one of those that the panel
publishes lacks `effective_month_disputed` (decided 2026-12-08; `AGENTS.md`, on `data/raw`).
The values and the flag stay as they are, and LDH is to be asked which dating is right, what
the 26,468 figures are and what became of the 22,012 figures before any number moves (decided
2026-12-08; issue #46).

**No parish's count jumps.** From the panel (`scripts/check_series_continuity.py la 2025-10 --first
2024-07`), September to October 2025 against the 25 other pairs of consecutive months since
July 2024, for units with 500 or more at July 2025:

| Measure | State, Sep to Oct 2025 | Spread of the parishes' changes (interquartile range) | Its rank among 26 pairs, tightest first | Parishes far from their own history |
|---|---:|---:|---:|---:|
| Persons | −0.85% | 0.68 points | 2 | 0 |
| Households | −0.96% | 0.67 | 6 | 0 |
| Children | −0.66% | 1.01 | 5 | 0 |
| Adults | −1.01% | 0.76 | 9 | 0 |

The statewide change follows −0.86 and −0.74 percent in the two months before. "Far from
its own history" is more than five robust standard deviations from the parish's usual
monthly change, net of the state's. The ratio of the state's persons to FNA's steps by
−0.0099 into October (1.0136 to 1.0037), beside a median monthly step of 0.0095, and it
steps further in 10 of 24 months; households the same (−0.0083 against 0.0082).

The same 65 units report on both sides. Applications received fall from 34,449 in
September 2025 to 26,693 in October, the month of the move and the first of the federal
funding lapse, after falling from 40,169 to 34,927 a year earlier; certifications (17,240
to 16,293) and rejections (17,607 to 16,717) move less. That is a month's count inside one
unchanged report, so the applications rows lose the flag with the rest, and the closures
rows lose `series_break` and take the flag described above.

The level of the ratio does not move either: over the 12 months before October 2025 its
median is 1.0062 on persons and 1.0067 on households, and over the 11 months from it 1.0063
and 1.0060.

What this can and cannot show. The spread and the count of parishes far from their own
history find a change that differs from parish to parish. A change that moved every parish
by the same proportion would show only in the ratio to FNA, and the ratio's level differs
by a tenth of a percent or less across the move (+0.0001 on persons and -0.0007 on
households, the 11 months from October 2025 against the 12 before), so it did not move by
anything like a percent. The check cannot see a uniform change under about 1 percent, and it
cannot see one at all if the change also reached the monthly report Louisiana sends FNA,
which is where FNA's figure comes from. Nothing in the files or on either agency's page
describes a change in how cases are counted.

One other month in the window does stand out on this check, and it is before the baseline:
from December 2024 to January 2025 the state's households fell 4.74 percent, 15 parishes
were far from their own history on households and 19 on adults, and the spread was the
widest of the 26 pairs. It carries no flag and has not been looked into.

## Parser brief

1. Discover SFY index pages `https://ldh.la.gov/page/program-statistics-<Y>-<Y+1>` for
   Y ≥ 2021; collect the SNAP hrefs by link text (Participation Report by Parish and
   Region; SNAP Recipients by Age; Applications Processed; Cases Closed by Reason).
2. Fetch with a browser user agent; archive every vintage (files are cumulative).
3. `Part_Reg`: split pages in pairs; month from line 2 (`JUNE 2026`); parish lines →
   tokens: name (may contain spaces), then 4 integers and 3 dollar amounts; households =
   TOTAL HH, persons = RECIPIENTS, benefits_usd = BENEFITS, plus snap_cases and
   lacap_cases.
4. `Age`: same pairing; children, adults, persons. `Apps`: applications,
   certifications, rejections (SNAP, LaCAP, total) per parish.
5. Validate: region totals equal their parish sums; `STATE TOTALS` equals regions +
   `Others Totals`; the Age `TOTAL RECIPIENTS` equals `Part_Reg` RECIPIENTS per parish.
6. Fixed 64-parish list with FIPS; `Other`/`Virtual` rows go to a non-county unit.
7. No `series_break` at October 2025, the first month under LDH (section 11). The panel
   builder puts `shutdown_nov2025` on November 2025. Reconcile persons against FNA
   Louisiana.

## 12. Parish figures printed on the wrong row, or as zero (2026-12-22)

A reading of the published files by language models that had not seen the panel or this note
raised each of these, and each was then checked on the page. The totals LDH prints add up in all
of them, so the parser's checks pass. A comparison of every parish measure with the months on
either side, July 2024 to November 2026, finds no other slip of a row and no other parish
printing zero where it usually has figures.

**February 2026, benefits (`fy2026_FS_Part_Reg.pdf`, pages 9 and 10).** In alphabetical order of
parish, the BENEFITS from Plaquemines to Winn are each the amount of the row before, and Other has
Winn's. Page 10 prints `Tensas 511 34 545 959 $4,617,381.00`, where Tensas has $175,441 in January
and $162,607 in March, and Tangipahoa, the parish before it, about $4.6 million. Plaquemines has
$255, which is Other's. Moved back one row, all 27 parishes' amounts are within 7 percent of their
usual share of the state's. Households and recipients are on their own rows. The 28 cells are null
with `source_defect`. They carry `partial_month` too, so that the sum of the other 37 parishes is
not compared with FNA's dollars (the month is `fns_partial`). STATE TOTALS, $127,691,339.45, adds
the same amounts in another order, so it is right and is kept: it is 0.990 of FNA's.

**January 2026, applications (`fy2026_FS_Apps.pdf`, pages 11 and 12).** The three SNAP columns
slip the same way from Ouachita to Winn, and Other has Winn's. Page 12 prints
`Tensas 1,068 1 1,069`, where Tensas has 25 applications in December and 35 in February. The LaCAP
columns stay on their own rows, so each Total adds one parish's SNAP count to the next one's LaCAP
count. The SNAP columns and the Totals, for 28 parishes and Other, are null with `source_defect`;
the LaCAP columns and STATE TOTALS are kept.

**Zero applications (`fy2025_fs_Apps.pdf`).** Allen, Ascension, East Carroll, Jefferson, Pointe
Coupee, St. Landry, Tangipahoa and Vermilion print `0 0 0 0 0 0 0 0 0 - -` for November 2024 (pages
15 and 16), and East Feliciana for June 2025 (page 1). Jefferson has 2,856 applications in October
2024 and 2,173 in December. The caseloads of all nine are at their usual size. Their nine columns
are null with `source_defect`. STATE TOTALS adds the rows as printed. November 2024's, 23,206
applications, leaves out parishes that hold about 18 percent of the state's in the months beside
it, so the state's nine columns are null for that month. June 2025's, 36,817, leaves out about 50
and is kept as printed. The page's applications chart starts in January 2025, so it does not draw
November 2024; its June 2025 point is the printed total, about 50 short.

`SLIPPED_ROWS` and `ZERO_ROWS` in `parse/la.py` name the cells. If LDH corrects a page, or prints
another parish as zero in every column, the parse stops.

**Three parishes' people against FNA's county file.** FNA's county file (form FNS-388A) holds July
2024, January 2025 and July 2025 of the panel's months, none of them a month above.
`scripts/compare_fns_county.py` sets the two side by side. Benefit dollars agree within 0.1 percent
in every parish. Recipients in Cameron are 0.43 to 0.51 of FNA's, in East Feliciana 0.59 to 0.60
and in St. Helena 0.59 to 0.60, and households are as low; no other parish is more than 10 percent
from the median in all three months. In July 2025 East Feliciana has 1,420 recipients here and
2,427 in FNA's file, with $438,835 in both.

The report's own dollars say the same without FNA (checked 2026-12-22, July 2024 to November 2026).
Benefits for each recipient are $367 to $557 in Cameron, $302 to $337 in East Feliciana and $305 to
$341 in St. Helena, and $159 to $219 in the other 61 parishes. On FNA's count of people the three
are $182, $181 and $188 in July 2025. Benefits for each household are high in the same way ($549 to
$1,037, against $293 to $443), so households are short with people.
The state's total is within 1 percent of FNA's that month, so the people may be counted in other
parishes; which ones is not known, nor why.

The three parishes' people, children, adults and households are therefore kept as printed with
`doubtful_value` in every month, and their dollars are not in doubt (decided 2026-12-22). The parser
names the parishes (`SHORT_PARISHES`) and no month: it stops if one of them falls to 1.4 times the
state's benefits for each recipient that month, or another parish rises above it. St. Helena's February 2026 dollars are another row's,
so that month is flagged and not tested. A share of population for the three is low too.
