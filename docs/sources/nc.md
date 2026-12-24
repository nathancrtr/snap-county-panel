# North Carolina (nc) — source verification

Checked 2026-10-03 (UTC). Agency: NC Department of Health and Human Services (NCDHHS),
Division of Social Services (DSS). SNAP is called Food and Nutrition Services (FNS) in
North Carolina. Publication: "FNS Caseload Statistics Reports", a DSS page with three
county-by-month Excel workbooks and links to weekly application timeliness and monthly
recertification timeliness reports.

## In brief

North Carolina reports by county: 100 counties, with the workbook's Summary row kept as
`nc:state`. The panel holds persons and households from January 2023 to November 2026
in the build of 2026-12-21, and no benefit dollars, which the state does not publish by
county. Both measures are within 1.2% of FNA in every compared month except October 2024
(persons 0.898, households 0.908), which carries `fns_gap`; the cause is not established.
August 2026 persons are 0.985 against FNA's first figure, unchanged since, which rises 19,699 from July
while the state's persons and both household counts fall (households 1.001); it is inside
the tolerance and carries no flag.
July 2025: 1,357,112 persons against FNA 1,353,090 (1.003) and 674,009 households against
672,676 (1.002). October and November 2026 are `fns_missing`. The Summary row differs
from the county sum in two months (households, April 2023 and March 2025, digit
transpositions) and carries `component_mismatch` there. Ten rows name the month before
their sheet in the report-month column; the sheet's month is kept and the rows are
flagged `reportmonth_mismatch`.

The panel also holds the state's monthly ABAWD counts, `abawd_active` and `abawd_closed`,
from January 2021. No public document defines either column, and they are not compared
with anything (*ABAWD definitions*, below). Weekly application timeliness is kept out of
the panel in `nc_mechanism.parquet` and drawn on the page (*On the page*, below). One
weekly file was published with a sheet of application-level records; `fetch nc` drops
that sheet before the file is stored (decided 2026-10-28; section 6).

## 1. Index and file URLs

- Index: `https://www.ncdhhs.gov/divisions/social-services/reports-and-statistics/fns-caseload-statistics-reports`
  (the older `/divisions/social-services/program-statistics-and-reviews/...` paths
  redirect here). Reached from "Reports and Statistics" on the DSS menu. The FNS program
  page itself (`/divisions/child-and-family-well-being/food-and-nutrition-services-food-stamps`)
  links no data.
- County caseload workbook, link text "FNS Cases and Participants":
  `https://www.ncdhhs.gov/fns-cases-and-participants-website-data-thru-08-2026/download?attachment`
  (Content-Disposition `FNS-Cases-and-Participants-Website-Data-thru-08-2026.xlsx`,
  Last-Modified Fri, 04 Sep 2026, 580,153 bytes). The slug carries the latest month, so
  it changes with every update; discover it by link text.
- Same page, same pattern: "FNS Application by County by Month"
  (`/fns-applications-county-month-thru-08-2026/download?attachment`,
  `FNS-Applications-By-County-By-Month-thru-08-2026_0.xlsx`, 458,691 bytes) and "FNS
  Monthly ABAWD Counts" (`/fns-abawds-month-county-thru-08-2026/download?attachment`,
  `FNS-ABAWDS-By-Month-By-County-thru-08-2026.xlsx`, 292,428 bytes).
- Weekly timeliness index: `https://www.ncdhhs.gov/divisions/social-services/reports-and-statistics/fns-caseload-statistics-reports/fns-application-timeliness-weekly-reports`
  ("FNS Application Timeliness Weekly Reports"), one accordion panel per year (`<div
  id="Tab-2025-8028" ...>`, 2026 back to 2017) with one link per week, oldest first in
  2026 and newest first in earlier years. The week spanning New Year is linked from both
  years' panels; deduplicate by href.
- Weekly file URLs: `https://www.ncdhhs.gov/<slug>/download?attachment`. The slug does not
  follow one pattern: mostly `fns-weekly-timeliness-<mon><dd>-<mon><dd>-<yyyy>`, but
  `fns-weekly-timeliness-jul06-jul12` (no year, 2026), `timeliness-jul07-jul13` (2025),
  `sept01-sept07` style months in September 2025, and older reports under
  `/documents/files/dss/statistics/`. Take hrefs from the index; do not construct them.
- Monthly recertification timeliness: `.../fns-recertification-timeliness-monthly-reports`,
  one report per month in year panels back to 2017 (September 2017 on; August 2024 has no
  link); the files from January 2025 have county rows
  (`County Name | Number of Timely Recerts | Percent of Timely Recerts | Number of
  Untimely Recerts | Percent of Untimely Recerts | Total Number of Recerts`).
- Not data: "Food and Nutrition Services Participation Reports" stops at FFY 2013. The
  "Food and Nutrition Services Dashboard" on the Transparency and Wellness Dashboards page
  is Tableau (`dashboards.ncdhhs.gov/t/DSS/views/FoodandNutritionServicesDashboard_.../LANDING`);
  the `.csv` view export answers 404 without a browser session, so its contents are
  unchecked. The UNC "Management Assistance" site (`ma-dept-ma.cloudapps.unc.edu`) was
  last updated August 2022. No NC open-data portal dataset for FNS was found.

## 2. Format

- Caseload: xlsx, one workbook rewritten each month. Sheet `Summary` (statewide by month:
  `Report Month | Cases | Participants | Change in Cases | Change in Participants`, values
  typed in, change columns as text formulas), then one sheet per month named `YYYYMM`,
  newest first (`202608` … `202101`).
- Applications and ABAWD: same shape (Summary plus `YYYYMM` sheets).
- Weekly timeliness: PDF exported from Excel (PDF metadata Creator "Acrobat PDFMaker 17
  for Excel" in 2025, "Microsoft Excel for Microsoft 365" in 2026), clean text layer. One week,
  July 7 to 13, 2025, is published as the source xlsx instead of a PDF.

## 3. Geography

All 100 counties, each named once as Census prints it without "County" ("McDowell",
"New Hanover"). Caseload sheets end with a `Statewide Total` row (spelled `Statewide
Totals` in `202512` and `Total` in `202307`); the applications sheets add `Not
Assigned` and `StateTotal`; the timeliness reports end with `All Counties`.

## 4. Measures

- Caseload sheet header (verbatim, every sheet from `202301`): `REPORTMONTH | COUNTYNAME
  | CASES | PARTICIPANTS`. Cases are FNS cases (households); participants are persons.
  No benefit dollars by county anywhere on the page. The page's note: on January 25,
  2018 DSS removed the participants series because some participants were not being
  counted; the current series runs from January 2021.
- Applications sheet: a month date in A1, then county (upper case) and applications
  received; `Summary` header `Month | Applications Received`. ABAWD sheet: `COUNTY |
  ACTIVE COUNT | CLOSED COUNT`.
- Weekly timeliness, title `NORTH CAROLINA FNS APPLICATION PROCESSING TIMELINESS RATE BY
  COUNTY FOR THE WEEK ENDING JULY 12, 2026`, header (verbatim, three lines):
  `Not Expedited Expedited All Approved` / `Timely Untimely Timely Untimely Timely
  Untimely` / `Count Percent Count Percent Count Percent Count Percent Count Percent Count
  Percent`. Both counts and percentages: twelve values per county. The last page is a
  state summary `NORTH CAROLINA FNS APPLICATION PROCESSING FOR THE WEEK ENDING ...` with
  rows `Not Expedited`, `Expedited`, `ALL` and columns `Timely Count Percent Untimely
  Count Percent ALL`.
- Definition (the xlsx week's `Instructions` sheet): "APT Rate = # Applications Approved
  Timely/Total Applications Approved X 100"; "Only approved applications are used to
  calculate the Timeliness Rate"; timely means certified by the 7th day (expedited) or
  30th day (not expedited) from application, measured to the Benefits Availability Date.
  So the counts are approved applications only; there are no denials in the weekly
  reports.

## 5. Months available

- Caseload: January 2021 to August 2026 (68 monthly sheets). July 2025: 674,009 cases,
  1,357,112 participants (FNS for July 2025: 672,676 households, 1,353,090 persons;
  ratios 1.002 and 1.003). August 2026: 624,008 cases, 1,244,479 participants. Lag:
  August data posted September 4, 2026.
- Applications and ABAWD: January 2021 to August 2026.
- Weekly timeliness: the 2025 and 2026 sections link 64 files with weeks ending July 6,
  2025 to September 27, 2026 (65 weeks). Two weeks are missing: December 15 to 21, 2025
  has no link (guessed slugs `fns-weekly-timeliness-dec15-dec21-2025`, `-dec15-dec21`,
  `timeliness-dec15-dec21` all 404), and the "December 1 - December 7" link serves
  `November 2025.pdf`, the November 2025 recertification timeliness report. So 63
  weekly reports, 62 PDF and one xlsx. Lag: posted the Wednesday after the week ends
  (week ending July 12, 2026, Last-Modified July 15). Earlier years go back to at least
  2018 on the same index.

## 6. Hazards

- The caseload `REPORTMONTH` column disagrees with its sheet in ten rows across nine
  sheets from 2023 on, always naming the month before (`202509` sheet, Macon row says
  `202508`). The values are not the previous month's, and the sheet sums equal the
  Summary totals with those rows included: the column is a typing slip, the sheet name is
  the month. `REPORTMONTH` is a string in some sheets and an integer in others.
- The Summary sheet differs from the county sums in two months: March 2025 cases 735,466
  against 735,446, April 2023 cases 820,522 against 820,552 (digit transpositions;
  participants agree). Summary `Report Month` dates carry odd days (`2025-10-25`,
  `2024-12-24`); only year and month mean anything.
- `Statewide Total` cells are `=SUM(C2:C101)` formulas; the cached values are present.
  Sheets from `202212` back to `202112` and some 2021 sheets have extra rows and stray
  columns; 2023 onward is uniform.
- Weekly timeliness: when a county approved nothing in a group, the four cells print `0
  0 0 0`: the percentages are undefined, not zero. Page count varies between issues (3
  to 5 pages).
- Index labels are hand-typed: `December 29 - January 04 2026` appears under both 2025
  and 2026; February 3 to 9, 2025 is labeled `January 3 - January 9`; some labels omit
  the year; one contains `&nbsp;`; November 30 to December 6, 2026 has no hyphen
  (`November 30 December 6`, seen 2026-12-21), which `fetch nc` accepts. The
  report for December 7 to 13, 2026 cuts the month in its title (`DEC 13, 2026`). The mislinked December 1 to 7, 2025 entry above.
- The July 7 to 13, 2025 xlsx is published with a `Detailed Data` sheet of 16,736
  application-level rows (application id, county, application, interview and
  disposition dates, expedite indicator, disposition including denials and
  withdrawals). No names, but it is record-level case data published by mistake or by
  design. Decided 2026-10-28: the archive holds the workbook without that sheet.
  `fetch nc` drops it before the bytes are stored (`fetch/nc.py`, `REDACT` and
  `redact_workbook`, deterministic so a refetch dedupes), the log line's `note` says
  so, and the archived copy of 2026-10-04 was replaced the same way (original
  sha256 `355fbe3236688675ec0b7e216384aa162a2234ee116ceaa2490cb83efffab123`,
  1,189,804 bytes; redacted `1ed187f25f36…`, 15,234 bytes). The file as served is
  kept off git in the evidence store, `<EVIDENCE_DIR>/nc/2026-10-04/`. No
  commit in this repository holds the original.
- Fetch: `www.ncdhhs.gov` answered 200 to the project user agent for pages, workbooks
  and PDFs, and HEAD returns the Content-Disposition filename.
- **Suppression:** none. No workbook or report mentions withheld counts. The ABAWD
  workbook prints zeros and every number from 1 to 10, and its counties sum to `Grand
  Total` in every month. The caseload workbook's smallest county is Tyrrell, with 292
  cases and 470 participants, so a floor there would not show. Checked 2026-12-24 by
  searching the text of every archived file for wording about withheld counts, and by
  the smallest figures printed.
- **Which copy is read.** `parse nc` reads the newest archived caseload workbook for
  every month, with the ABAWD workbook and the weekly reports logged by the same fetch,
  so a restated month carries the restated figures.

## 7. Retrieval and structure check

Downloaded with curl and the project user agent: the caseload, applications and ABAWD
workbooks, the weekly index, and all 64 weekly links from the 2025 and 2026 sections
from June 30, 2025 on. Caseload sheet `202508`: row 1 header above; rows 2 to 101 one
county each in alphabetical order (`202608, Alamance, 10778, 22331`); row 102
`Statewide Total, , =SUM(C2:C101), =SUM(D2:D101)`. Every `YYYYMM` sheet from `202301`
has exactly those 100 names, matching the Census 2020 county list for state 37. Weekly
PDF for the week ending July 12, 2026: pages 1 to 4 carry the title, the three header
lines and county rows (`Alamance 87 91.58 8 8.42 34 100.00 0 0.00 121 93.80 8 6.20`),
page 4 ends `All Counties 5693 95.50 268 4.50 3512 97.75 81 2.25 9205 96.35 349 3.65`,
page 5 the state summary (`ALL 9205 96.35 349 3.65 9554`). The xlsx week's `County`
sheet has the same title, header and rows in cells (row 7 `Alamance, 82, 96.47, 3,
3.53, ...`) and a `Weekly` sheet with the summary.

## On the page: weekly application timeliness

North Carolina's applications page (`/state/nc/flows/`, linked from the state page) draws one
statewide panel (`src/snap_panel/site/mechanism.py`; `docs/site/design.md`, *Applications and
closures*) from the weekly timeliness reports described in sections 1, 4,
5 and 6: for each week, the share of approved applications that were approved on time,
computed from the `All Counties` timely and untimely counts, which equals the percentage
the report prints. The table under the chart, behind "Show the weeks as a table", gives the timely
and untimely counts for all approved applications and the on-time share for expedited and
for other applications; it has no counts by group. The series is weekly, is kept out of the panel in
`nc_mechanism.parquet`, and is not reconciled against anything.

What a reader of that panel should know:

- The counts are approved applications only. A denied or withdrawn application is in no
  weekly report, so the rate says nothing about how long a denial took.
- North Carolina publishes no approvals or denials as a series, no closure or denial
  reasons and no churn. The applications workbook counts applications received only;
  approved applications appear only as the denominator of these reports.
- Two weeks are missing at the source (December 1 to 7 and December 15 to 21, 2025;
  section 5).
- Published and not read: "FNS Recertification Timeliness Monthly Reports", one file per
  month by county, giving timely, untimely and total recertifications for the households
  whose certification ends in that month. The page links a report for every month from
  September 2017 except August 2024 (109 links on 2026-12-04). The files from January 2025
  were opened on 2026-10-15; whether the earlier ones have the same columns has not been
  checked (issue #8). Its
  format drifts from month to month (one month is a workbook, the total row has four
  spellings, and in two months the text layer puts a county's numbers and its name on
  separate lines).

## Parser brief

1. Scrape the FNS Caseload Statistics Reports page; take the "FNS Cases and
   Participants" href by link text. Take weekly hrefs from the timeliness index's 2025
   and 2026 sections, deduplicated, with the week from the link text and section year;
   keep weeks ending on or after July 1, 2025. Get each file's name from a HEAD
   request's Content-Disposition.
2. Caseload: for each `YYYYMM` sheet from `202301`, require the four-column header, 100
   county rows matching the Census list and a total row. Sheet name is the month.
   cases → households, participants → persons. A `REPORTMONTH` naming the month before
   is flagged, anything else raises. Emit the Summary row as a `state_total` unit, flagged
   `component_mismatch` where it differs from the county sum.
3. Timeliness: read the week ending from the title, check it against the index label,
   period start six days earlier. Header lines must match verbatim. Each county row:
   name, then six count/percent pairs. Counts are integers; a percent is `dd.dd`, or `0`
   only when its group's count total is zero, which gives null with a flag. Check each
   percent against its counts, the `All Approved` counts against the two groups, `All
   Counties` against the county sums and against the summary page.
4. Refuse a file whose title is not the weekly timeliness title (the mislinked December
   1 to 7, 2025 entry) unless it is known by hash.
5. Reconcile caseload persons and households against FNA's North Carolina figures; the timeliness
   series is a mechanism table and is not reconciled.

## Pipeline notes (2026-10-07): ABAWD counts

- `snap-panel fetch nc` now archives the "FNS Monthly ABAWD Counts" workbook
  too, its href taken from the caseload page by link text. The first fetch
  (2026-10-07) found the September update already posted: every slug on the
  page moved from `thru-08-2026` to `thru-09-2026`, so the archived file is
  `FNS-ABAWDS-By-Month-By-County-thru-09-2026.xlsx` (295,921 bytes,
  Last-Modified Tue, 06 Oct 2026). The August workbook was never archived.
- `parse nc` reads it from the same fetch as the caseload workbook and adds
  `abawd_active` and `abawd_closed` StateRows to `data/interim/nc.parquet`,
  January 2021 to September 2026: 69 months, 100 counties plus `nc:state`
  (the Summary row, unit name "Grand Total"), 13,938 rows. A vintage without
  the ABAWD workbook (2026-10-04) writes the caseload rows only and says so.
  Caseload and timeliness rows are unchanged by the addition (row counts and
  a content hash compared before and after on both vintages).
- The page's description: "a statewide count of active ABAWD (Able-Bodied
  Adults Without Dependents) participants and includes a count of closed
  ABAWD participants". Neither term is defined further.
- Shape: Summary header `REPORT MONTH | ACTIVE COUNT | CLOSED COUNT`, typed
  values, dates with noise days as in the caseload Summary. Every month sheet
  has `COUNTY | ACTIVE COUNT | CLOSED COUNT`, the same 100 county names in
  the same order, and a `Grand Total` row of `=SUM(B2:B101)` formulas. All
  counts are integers; there are no blank cells.
- The Summary equals the county sums in all 69 months for both measures, and
  so does each sheet's Grand Total. No `component_mismatch`.
- Stray cells right of the counts, under no header: Richmond has `2` in
  column E in every sheet from `202307` to `202404`; Vance has `34` in column
  L in `202502` and `202503`; Wilkes has a run of spaces in column M in every
  sheet. The sums match without them, so they are ignored; the Richmond and
  Vance cells are listed in `ABAWD_STRAY_CELLS` and any other value outside
  the three columns raises.
- Refused: a changed sheet or Summary header, a county count other than
  100, an unknown or repeated county, a non-integer count, a missing Grand
  Total row, rows after it, a month sheet with no Summary row, a Summary
  month with no sheet, an unknown sheet name. A blank count would be null
  with `not_reported`. Flags used: `state_total`, `component_mismatch`,
  `not_reported`; no new flags.
- Reconciliation does not apply: FNA publishes no monthly count of ABAWDs by
  state. Its annual *Characteristics of SNAP Households: Fiscal Year 2024*
  prints, in Table B.15 ("Distribution of participants by disability status
  and by state"), columns headed "Adults age 18-52 without a disability in
  childless households" and "Adults age 18-52 without a disability not
  subject to work requirements or a time limit", in thousands, estimated for
  the year from its quality-control sample. Neither column is headed
  ABAWDs, and neither is monthly. `build` gives the same NC reconciliation table as before the ABAWD
  rows: 90 month-measures, 2 `fns_gap` (October 2024 persons and
  households), 6 `fns_missing`.
- July 2025 statewide: 20,797 active, 5,209 closed.
- The series, statewide active: about 2,100 to 2,700 a month in 2021; 0 to
  23 from January 2022 to June 2023 (0 in January 2023); 94,084 in July
  2023, falling to about 19,000 by November 2023; 17,000 to 35,000 since,
  except November 2025: 1,245 active and 112 closed (the shutdown month; the panel
  flags it `shutdown_nov2025`). Closed is unusually low in January,
  February and May 2025 (1,133, 853, 225).

Open questions:

- What "closed" counts: closures for the time limit only, or any closure of
  an ABAWD's case. And whether "active" is ABAWDs on the caseload or only
  those subject to the time limit (the near-zero 2022 to mid-2023 months
  suggest the latter, during the public health emergency suspension).
- Why November 2025 and the January, February and May 2025 closures are so
  low: a reporting gap or real.
- What the Richmond `2` and the Vance `34` were meant to say.

## ABAWD definitions, desk check 2026-10-12

A reading of public NCDHHS and federal documents against the "FNS Monthly
ABAWD Counts" series. No code or flag changed. Documents were fetched on
2026-10-12 and are not archived under `data/raw/`.

What the workbook counts:

- No source defines `ACTIVE COUNT` or `CLOSED COUNT`. The caseload page's
  one-sentence description (above) is the only text DSS publishes about the
  workbook. No data dictionary, administrative letter or Dear County
  Director letter mentioning the report was found. Both definitions are
  unconfirmed.
- The NC Food and Nutrition Services manual, section FNS 260, had three
  versions in the period. The September 20, 2021 version (Change #18-2021,
  still served at its old address,
  `https://policies.ncdhhs.gov/wp-content/uploads/fns-260-able-bodied-adults-without-dependents-abawd.pdf`,
  though it stopped being the manual on March 1, 2024):
  "an Able-Bodied Adult between ages 18 and 49 without child/ren in the FNS
  household". A person meeting an exemption in 260.01 "is not subject to
  the ABAWD time-limit"; the text does not say whether they remain an
  ABAWD. The March 1, 2024 version (Change #01-2024,
  `https://policies.ncdhhs.gov/wp-content/uploads/FNS-260-Able-Bodied-Adults-without-Dependents-ABAWD-3.1.2024.pdf`),
  in force until December 1, 2025 (EFS-FNSEP-20-2025), has no one-sentence
  definition. Its 260.00 gives the age range by date, 18 to 50 from
  September 1, 2023, 18 to 52 from October 1, 2023 and 18 to 54 from
  October 1, 2024. Its countable-month test is the 2021 one. The December 1,
  2025 version (Change
  #02-2025, `https://policies.ncdhhs.gov/wp-content/uploads/FNS-CN-02-2025a1-1.pdf`,
  change notice `.../FNS-CN-02-2025.pdf`): "a FNS applicant or recipient,
  aged 18 to 64, who does not meet the criteria for an exemption from the
  general SNAP work registration requirements ... or the exceptions from the
  ABAWD time limit". Under the 2025 text an ABAWD is by definition subject
  to the time limit.
  Rechecked 2026-12-04: a fourth revision (Change Notice FNS-CN-06-2026, sent
  with EFS-FNSEP-19-2026 of November 9, 2026) took effect November 1, 2026. It
  has not been read against the series.
- Countable month, 2025 manual 260.03 B: "a month during which an
  individual receives FNS benefits for the full benefit month while not
  fulfilling the ABAWD work requirements, without good cause, and without
  otherwise being exempt". 260.04 A restates it as three conditions: a full
  (not prorated) month of benefits, not exempt, work requirement not met.
  The 2021 manual (260.03 A), whose test the March 2024 version keeps, lists
  the first two and makes a month in
  which the work requirement is met non-countable (260.03 B).
- Fixed clock. NC measures the 36 months on a fixed calendar clock: January
  2019 to December 2021 (2021 manual 260.02 A), January 2022 to December
  2024 (DSS "Lifting of the Federal Public Health Emergency, Question and
  Answer", April 2023, question 17,
  `https://www.ncdhhs.gov/fns-cqi-training-lifting-federal-phe-qa/open`),
  January 2025 to December 2027 (2025 manual 260.03).
- Separate tracking. None of the three versions names a count of "ABAWDs
  subject to the time limit" apart from all ABAWDs. All three say NC FAST
  tracks, for each
  ABAWD member, the 36-month period, countable months, bonus months,
  compliant and non-compliant months, exemption status and good cause
  (260.06 B in 2021 and 2024, 260.07 B in 2025). The 2021 and 2024 lists
  also have "months county operates under a waiver"; the 2025 list drops it. Exemptions are
  recorded in NC FAST as "work non-participation evidence" with a reason.
  The PHE question and answer names one county report, "ABAWD Ineligibles
  Without Work Non-Participation", published monthly in FAST Help (question
  24). Whether the public workbook is drawn from it is unconfirmed.

Timeline, each step matched against the series:

- Families First Coronavirus Response Act (P.L. 116-127, approved March 18,
  2020), section 2301: from the first month after enactment through the end
  of the month after the month the public health emergency (PHE) is lifted,
  the time limit does not apply; from the following month states disregard
  all earlier months (`https://www.govinfo.gov/content/pkg/PLAW-116publ127/html/PLAW-116publ127.htm`).
  DSS Administrative Letters EFS-FNS-AL-2-2020 (March 25, 2020) and
  AL-3-2020 (amended, March 27, 2020) applied it from April 1, 2020: on
  March 29, 2020 NC FAST added work non-participation evidence "COVID-19"
  to every ABAWD in free or bonus months, and caseworkers entered it for
  new applicants (`https://policies.ncdhhs.gov/wp-content/uploads/efs_fns_al-2-2020.pdf`,
  `.../efs_fns_al-3-2020.pdf`).
- The Consolidated Appropriations Act, 2023 (P.L. 117-328) did not end the
  suspension. Its Division HH section 503(b) amends FFCRA section 2302 to
  end emergency allotments after February 2023 benefits and leaves section
  2301 alone (`https://www.govinfo.gov/content/pkg/PLAW-117publ328/html/PLAW-117publ328.htm`).
  The suspension ended on section 2301's own terms.
- PHE lifted May 11, 2023; COVID-19 evidence end-dated June 30, 2023; NC
  FAST removed all countable months and every ABAWD started with three, the
  first countable month July 2023 (Dear County Director letter
  EFS-FNSEP-17-2023, May 24, 2023, `https://ncdhhs.gov/efs-fnsep-17-2023/open`;
  PHE question and answer, questions 14 and 24). For a client meeting
  neither the work requirement nor an exemption the three countable months
  were July, August and September 2023 (question 14), and notices of
  adverse action go out during the third free month (EFS-FNSEP-17-2023).
  Series: active 11 in June 2023, 94,084 in July, 81,253 in September,
  19,201 in November. Closed is 8,837 in September 2023, the third month.
  NC's resumption date is July 1, 2023: confirmed.
- Waivers. FNS's quarterly "Status of State ABAWD Time Limit Waivers" lists
  North Carolina among states without a waiver in every quarter from FY2021
  Q1 (as of October 1, 2020) to FY2024 Q4 (as of July 1, 2024), files under
  `https://fns-prod.azureedge.us/sites/default/files/` as linked from the
  archived `timelimit-index.html` (not archived themselves), and
  `docs/abawd/waiver_facts.yaml` has it without one from FY2025 Q1 to FY2026
  Q3. No waiver explains any part of the series.
- Age steps, 2023 and 2024. The range widened to 50 on September 1, 2023,
  to 52 on October 1, 2023 and to 54 on October 1, 2024 (2024 manual
  260.00). Active rose from 17,177 in September 2024 to 20,251 in October
  2024; the 2023 steps fall inside the restart. Nothing beyond the timing
  was tested.
- November 2025. FNS told states on November 13, 2025 not to assign
  countable months for November 2025 (Kansas DCF, "FedGov Shutdown Ends",
  `https://www.dcf.ks.gov/Newsroom/Pages/FedGov-Shutdown-Ends.aspx`, and
  Kansas EES Policy Memo 25-12-11; the FNS memo itself was not found). NC
  applied it as an NC FAST exemption named "Nov 2025 ABAWD – Not Countable
  Month per USDA" (Dear County Director memo EFS-FNSEP-04-2026, February
  20, 2026, `https://www.ncdhhs.gov/efs-fnsep-04-2026/download`). Separately
  NC used discretionary exemptions for anyone screened as a non-exempt
  ABAWD at application or recertification in November 2025
  (EFS-FNSEP-20-2025, November 3, 2025,
  `https://www.ncdhhs.gov/efs-fnsep-20-2025/download`). The More Than A Job
  work program was suspended for the shutdown and its participants given
  good cause (EFS-FNSEP-17-2025, `https://www.ncdhhs.gov/efs-fnsep-17-2025/download`).
  Active 1,245 and closed 112 in November 2025 fit a count that leaves out
  exempt or non-countable people. A reporting gap is not ruled out.
- H.R. 1 (One Big Beautiful Bill Act). NC began screening under the new
  rules (ages 18 to 64, child under 14, veteran, homeless and foster-youth
  exceptions removed) on December 1, 2025, at application and
  recertification only (EFS-FNSEP-20-2025; 2025 manual 260.03 C). The
  November 2025 cohort, about 6,886 people, got discretionary exemptions for
  each month of their certification period (EFS-FNSEP-04-2026). Active rose
  by 6,599 from April to May 2026 (25,583 to 32,182), the month six-month
  certifications from November 2025 run out. The match is a coincidence of
  size and timing only.
- January 2022 and January 2025 are fixed-clock boundaries. Active falls
  from 2,561 in December 2021 to 0 in January 2022. Closed is 1,133 in
  January 2025 and 853 in February, then 9,237 in March, the first month in
  which anyone could reach a third countable month on the new clock. The
  January and February 2025 dips fit the clock reset. May 2025 (closed 225)
  has no documented explanation.

What the documents leave open:

- What `ACTIVE COUNT` counts. The PHE months, November 2025 and the
  July 2023 restart all fit "ABAWDs with no exemption on file in the month"
  or "ABAWDs in a countable month". Neither reading is confirmed, and the
  two differ on ABAWDs meeting the work requirement.
- What `CLOSED COUNT` counts. From July to November 2023 active fell by
  74,883 while closed summed to 21,814, so most of the fall is not in the
  closed column. Closures for the time limit only, any closure of an
  ABAWD's case, or individuals removed from a case: unconfirmed. The month
  a closure is dated (notice or effective) is also unconfirmed.
- Why 2021 runs at 2,100 to 2,700 active during the suspension. AL-18-2020
  (June 4, 2020, `https://policies.ncdhhs.gov/wp-content/uploads/efs_fns_al-18-2020-1.pdf`)
  found about 2,100 ABAWDs whose other exemption had ended without a
  COVID-19 exemption being entered, so they were being given countable
  months in error. A population of that kind would explain the 2021 level
  and its drop at the January 2022 clock reset; unconfirmed.
- Whether May 2025 closures and November 2025 are complete.
