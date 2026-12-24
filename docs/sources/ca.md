# California (ca) — source verification

Checked 2026-10-02 (UTC). Agency: California Department of Social Services (CDSS).
Two publications carry monthly county CalFresh participation: the CF 256 "CalFresh
Participation and Benefit Issuance Report" data table, and the CalFresh Data Dashboard
raw-data workbook. Both are Excel. Two more workbooks, CF 296 and CF 18, carry
applications, the caseload's movement and renewals; they have their own section at the
end of this note.

## In brief

California's participation (CF 256; *Pipeline findings (built 2026-10-04)*, below)
counts CalFresh and the California Food Assistance Program (CFAP), the state-funded
program for some non-citizens, which FNA does not count. So every CF 256 row carries
`includes_state_funded`, Statewide and suppressed rows too, except those of
`persons_federal` and `benefits_usd_federal`, the federal parts FNA counts (issue #1).
Households count CFAP as well: 17,979 of July 2025's 3,266,277 statewide households
are state-only. Persons run about 1 percent above FNA because of CFAP, inside the 2
percent tolerance in 25 of the 26 months compared (the 29 months both hold, less April,
June and November 2025, below). July 2024 is 2.07 percent above
(5,503,471 against 5,391,640) and its persons rows carry `fns_gap`. FNA's figure that
month equals CF 256's federal persons less Imperial County's 50,152. Federal persons
equal FNA exactly in 15 of the 26 months; September 2026, FNA's initial month, is 15,459 below.

Three CF 256 county rows are copies. Tehama's June 2025 row is its July 2025 row with its
benefit issuances excluding replacements (Item 10 and its federal and state parts, 10a
and 10b, Cells 38 to 40) multiplied by 100, which put California's June dollars about $205
million high. Solano's April 2025 row is its April 2026 row in all 50 cells, 2,124
persons below the dashboard's April 2025. Tulare's November 2025 row is its October 2025
row in all 50 cells, where the dashboard prints zero. Each row, and its month's Statewide row that
CDSS sums from it, are null with `source_defect` and carry `partial_month`, so the
state's April, June and November 2025 are neither summed nor compared with FNA. The other 57
counties' rows of those months carry neither flag and keep their counts
(`CF256_DEFECT_ROWS` in `parse/ca.py`; decided 2026-12-04 for Tehama, 2026-12-08 for
Solano and for which rows carry `partial_month`, 2026-12-22 for Tulare; *Pipeline findings*, below). Other CF 256 rows
that repeat the same county's row of another month are otherwise kept as printed and listed
there and under *Flags and refusals*. Three more county rows print their dollars wrong: the
state-funded dollars of Tulare's July 2024 and Marin's October 2024, with a zero too many, and both parts of
Plumas's August 2024, whose federal dollars are a tenth of its usual. The wrong parts and the total, and the
state's, are null with `source_defect` and `partial_month`, so the state's dollars for those three months are not
compared with FNA (`CF256_DEFECT_DOLLARS`; decided 2026-12-22).

California's data on applications, caseload movement and renewals (decided 2026-10-15;
*Parser brief and pipeline findings (built 2026-10-15)*, below): CF 296 gives applications and their disposal, expedited service, the certified
caseload's movement and recertifications, by county and month, and CF 18 the SAR 7 and RRR
renewal outcomes, reapplications after a lapse and days to approve. Every CF 296 item's
total is one measure (43 in the 2025-07 form, 33 in the 2016-07 form), no PACF/NACF or
funding sub-columns; CF 296 owns `applications`, `denials` and `denials_procedural`, and the
dashboard's three counts are read only to check it. Cells are found by label text and must
land on the documented cell number. The CF 296 flow identities (open = brought forward +
added = discontinued + end of month; disposed = approved + denied + withdrawn) hold in every
row from FY 2023-24, so entries and exits are both there. `series_break` at 2025-07 goes on
the four measures whose count steps with the new form and stays there,
`applications_expedited`, `applications_expedited_not_entitled`,
`recertifications_ineligible` and `recertifications_overdue` (decided 2026-12-08). The
caseload (Part C) and the other application and recertification measures carry
through. A county the `Release Summary` names as not reporting is
`not_reported` and its month `partial_month`, with Statewide checked as the sum of the rest.
A negative or fractional count is `source_defect`, and so are twelve CF 18 county rows CDSS
printed wrong whole and the Statewide cells built from them (`DEFECT_ROWS` in
`parse/ca_cf18.py`; decided 2026-11-07 for four, 2026-12-04 for Sacramento's rows of
March 2025 and March 2026, which print Ventura's, and 2026-12-22 for Contra Costa's of July
and September 2026, Glenn's of September 2026, and Madera's and Mariposa's of January 2026 and
Fresno's of January 2025, which print the county's own row of a distant month), with guards that refuse any other
county month over five times the county's median and any other county row of zeros. One CF 296 county row
is null the same way, with that month's Statewide row: Plumas's December 2020, which prints its December
2021 row in all 123 cells (`DEFECT_ROWS` in `parse/ca_cf296.py`; decided 2026-12-22). In nineteen more
CF 296 county rows only some items are wrong, and those items are null in the county's row and in the month's
Statewide row (`DEFECT_CELLS`; decided 2026-12-22; *Flags and refusals*, below). Every parser also refuses a county row
equal to another county's in every cell unless it is named (decided 2026-12-04).
CF 18's renewal items (1 to 16) are dated by the month the SAR 7s and RRRs fell due, four
months before the Report Month the form prints, through which it counts their outcomes
(decided 2026-12-04). Four months is the form's rule, and the parser applies it to every
county (decided 2026-12-09). In 22 to 36 of the 58 counties, though, by the month, the
archive's rows run one month later, so those counties' renewal rows
are one month after the due month and each Statewide renewal row mixes two neighboring
cohorts. Nineteen counties change between the two, Plumas and Sonoma in July 2026 the
latest, and `parse ca` refuses a county that moves off the month recorded for it
(*The CF 18's month by county*, below). The renewal rows run from March 2024 to
May 2026, and a row's flags move with it. The applications and days-to-approve items
(17 to 38) keep the Report Month, and in the same counties they count the month before it.
Only the renewal rows carry `cohort_month` (decided 2026-12-09). `DEFECT_ROWS`, the
not-reporting check and every refusal name a row by the month the form prints
(*Definitions*, under *Hazards*, and *Flags and refusals*, below).
Every fiscal-year file is archived; the ones that
refuse (CF 296 before FY 2020-21, CF 18 before FY 2024-25) are named in `commands/ca.py`
with the source's own reason, and any other refusal fails `parse ca`.

CF 296's caseload and recertification counts (Parts C and D) include CFAP cases, so their
rows carry `includes_state_funded` too (decided 2026-12-01, issue #29): 18,278 of July
2025's 3,303,120 statewide open cases are pure state cases. The measures the form limits to
cases with federal funding carry no flag. The application counts (Parts A and B) carry
none either, because the form does not say whether they include applications for CFAP
alone; that half of issue #29 is open.

The page computes its two timeliness rates from the CF 296 rows in the panel and no longer reads the dashboard's, which repeat January's 30-day rate in June (decided 2026-12-04; *CF 296: applications, denials and timeliness*).

## 1. Index and file URLs

- CF 256 (primary, the official monthly county report):
  index `https://www.cdss.ca.gov/inforesources/Research-and-Data/CalFresh-Data-Tables/DFA256`
  (reached from `https://www.cdss.ca.gov/inforesources/research-and-data/calfresh-data-tables`).
  One workbook per fiscal year plus one rolling file:
  - `https://www.cdss.ca.gov/Portals/9/Additional-Resources/Research-and-Data/DSSDS/Tables/CF256%20May%202024%20and%20Ongoing.xlsx`
    (May 2024 through the latest month; page says "Updated 07/29/2026"; HTTP
    Last-Modified Mon, 31 Aug 2026 23:29:01 GMT; 828,959 bytes). This single file holds
    July 2025 and the latest month.
  - `…/Tables/DFA256FY23-24.xlsx` … `DFA256FY15-16.xlsx` for SFY 2015-16 to SFY 2023-24
    (through April 2024). The page says: "As of May 2024, the DFA 256 was discontinued
    and replaced with the CF 256."
- Dashboard raw data (secondary, wider measures):
  index `https://www.cdss.ca.gov/inforesources/data-portal/research-and-data/calfresh-data-dashboard`
  ("Raw Data (Excel) | Updated: 9/8/2026"), file
  `https://www.cdss.ca.gov/Portals/9/Additional-Resources/Research-and-Data/DSSDS/Master%20data%20PUBLIC%20ACCESSIBLE.xlsx`
  (12,392,785 bytes). Tableau dashboard:
  `https://public.tableau.com/views/CFdashboard-PUBLIC/Home`.
  The dashboard file is one rolling URL; there is no per-month file.

## 2. Format

xlsx, machine-readable. CF 256 rolling file: sheets `Release Summary` and
`Data_Internal` (long table, one row per county-month, 57 columns). Dashboard file:
sheets `Updates`, `Monthly` (8,970 rows × 303 columns, county-month long table),
`Point in Time`, `Quarterly` (churn), `Annual`, `PRI`.

## 3. Geography

58 counties plus a `Statewide` row (59 units). CF 256 carries `County Code` as a
two-digit text ("00" statewide, "01" Alameda … "58" Yuba, alphabetical). The dashboard
carries `FIPS` as "US-06001" style.

## 4. Measures

CF 256 `Data_Internal` columns (row 6 headers): `Date, County Name, (blank), County
Code, SFY, FFY, Report Month, Cell 1 … Cell 50`. Row 5 names each cell; Part A
"Participation During the Month": Item 1 Public Assistance Households (Cell 1), Item 2
Persons in PA Households (Cell 8), Item 3 Non-PA Households (Cell 15), Item 4 Persons in
Non-PA Households (Cell 16), with sub-items by PA program; Part B repeats the split by
Federal / Federal-State / State-only (Cells 17-36; "State Only" is CFAP, the state-funded
program for some non-citizens); Part C Benefit Issuances: Cell 37 EBT issuances (count),
Cell 38 total value of issuances excluding replacements (dollars), 39 federal, 40 state,
41-44 replacements; Part D Disaster CalFresh (Cells 45-50).
Total households = Cell 1 + Cell 15; total persons = Cell 8 + Cell 16. July 2025
statewide: 1,079,215 + 2,187,062 households; 1,966,476 + 3,543,101 = 5,509,577 persons;
$1,059,228,306 issued. The dashboard `Monthly` sheet gives `CalFresh Persons` 5,509,577
and `CalFresh Households` 3,266,281 for July 2025 statewide (households differ by 4 from
the CF 256 sum).
Dashboard `Monthly` extra columns of interest: `Applications Received`, `Online
Applications Received`, `Applications_Approved`, `Applications_Denied`,
`Procedural_Denials`, `Timeliness 30 day Percentage`, `Timeliness Expedited Services
Percentage Monthly`, `Negative Error Rate`, `Active Error Rate`, `Child Only Households`,
`Unemployment Monthly`, `Medi-Cal Enrollement`. `Quarterly` sheet: `30 Day Churn Pct of
Reapplications`, `90 Day Churn …`, `30/90 Day Percentage of Scheduled Recertifications`,
`Average Days to Approve` (county × calendar quarter). Work registrants were not
found as a column.

## 5. Months available

- CF 256 rolling file: May 2024 to July 2026 (27 months; every row in `Release Summary`
  says "All reporting", all released 2026-07-29). Older DFA 256 workbooks reach back to
  SFY 2015-16; the dashboard `Monthly` sheet runs January 2014 to July 2026 for
  participation (its date column goes to 2026-08 but only unemployment is filled there).
- July 2025: present in both. Latest: July 2026 in both (checked 2026-10-02). Lag is
  about two months.

## 6. Hazards

- Suppression: CF 256 cells print `*` where de-identified (864 `*` in Cell 19 alone;
  Alpine Item 1b is `*` in July 2025). The dashboard leaves cells blank "to meet
  de-identification guidelines", and the page warns "County data may be missing for some
  variables or months due to data validation concerns, please see the Updates tab". Treat
  `*` and blank as null with a `suppressed` flag.
- **The threshold is 11.** The CF 256, CF 296 and CF 18 pages each say: "Cells that could
  identify an individual with a value of less than 11 have been replaced with a “*”" (every
  archived copy, 2026-10-04 to 2026-12-22). The files apply it unevenly. The CF 256, and the
  CF 296 for FY 2020-21, 2021-22 and 2023-24, print zeros and no county figure from 1 to 10.
  The CF 296 for FY 2022-23, for FY 2024-25 and from July 2025 prints those figures, and so
  does the CF 18. In the years that apply it some Statewide cells are starred too, and in the
  CF 296 many of those are far above 11 (the unstarred counties alone sum to more than 100),
  so a `*` does not always mean a value under 11.
- **At the threshold** (checked 2026-12-24): each CF 296 value of 11 or 12 in the panel was
  compared with its own column of the workbook, and every one equals the printed cell. Every
  value the panel marks `suppressed` in those columns is a `*` there, so no star was read as
  a number.
- Revisions: the dashboard `Updates` sheet logs each refresh. A month's first posting
  is labeled "Final" for February 2022 to December 2023 and April 2024 (for example
  "Final CF Persons data (August 2022)" posted 2022-10-26) and "Preliminary" for January
  to March 2024 and every month from May 2024. No month is posted as preliminary and
  later relabeled final, so by the log every dashboard month from May 2024 on is still
  preliminary. The CF 256 file
  is re-released whole (all 27 months on one release date), so vintages must be kept.
- Series break at May 2024: DFA 256 → CF 256 with renumbered items. Within the study
  window (July 2025 on) only CF 256 applies.
- The emergency-allotment note on the DFA 256 page: April to July 2020 issuance is
  inconsistent; irrelevant to the window but applies to any pre-period.
- Households total differs by 2 to 76 between CF 256 and the dashboard in 24 of the
  29 months both hold in the copies archived 2026-12-03 (4 in July 2025). In five months
  it differs by more: 25,650 in July 2024, where the dashboard prints Imperial as 0;
  20,200 in December 2024, where every county's households differ; 861 in April 2025
  (Solano); 62,656 in November 2025, where the dashboard prints Tulare as 0; and 9,929
  in September 2026, where CF 256's Statewide row leaves Mendocino out. CF 256 is the
  series the panel uses.
- Fetch: both hosts returned 200 to the project agent and the browser agent; no block.
- Some county-month rows may be absent rather than starred; the parser should count rows
  per month (expect 59).
- **Which copy is read.** `parse ca` reads the newest archived copy of each workbook, so
  a month that a re-release restates carries the re-released figures. A fiscal-year file
  that has not been released again is read from the copy first archived.

## 7. Retrieval and structure check

Both files downloaded with curl and the project agent (HTTP 200, correct Excel MIME
type). CF 256 `Data_Internal`: rows 1-4 hold the report title ("CalFresh Participation
and Benefit Issuance Report (CF 256)"), part headings and the "Public Assistance" /
"Non-Public Assistance" group labels; row 5 holds the item descriptions ("Item 1.
Public Assistance Households", "Item 1a. Households in Item 1 receiving SSI/SSP only",
…); row 6 is the machine header `Date | County Name | | County Code | SFY | FFY |
Report Month | Cell 1 | … | Cell 50`; data start at row 7, first row `2024-05-01,
Statewide, None, "00", "2023-24", 2024, 2024-05-01, 1064126, 555667, …`, ordered by month
then county with Statewide first; `*` marks suppressed cells. The dashboard `Monthly`
sheet has a one-cell description in row 1 and the header in row 2 (`County, FIPS, County
Center X, County Center Y, Consortium, Month, Date, Calendar Year, Federal Fiscal Year,
State Fiscal Year, Unemployment Monthly, Federal Public Assistance Households, …`), with
Statewide and the 58 counties repeated for each month from 2014-01.

## Parser brief

1. Fetch the CF 256 rolling workbook (one URL, re-released whole) and archive each
   vintage; also archive the dashboard master workbook for the mechanism measures.
2. Read `Data_Internal` with header row 6; map `Cell N` to measure names from row 5;
   require row 5 text for Cells 1, 8, 15, 16, 38 to match the expected item labels.
3. households = Cell 1 + Cell 15; persons = Cell 8 + Cell 16; benefits_usd = Cell 38;
   also keep PA/non-PA splits and the CFAP (state-only) persons from Part B.
4. `*` → null + `suppressed`; a sum with a suppressed addend is null.
5. County key: `County Code` "01"-"58" → FIPS 06001 + 2×(code−1); "00" → state total
   (exclude from panel rows, use for the internal sum check).
6. From the dashboard `Monthly` sheet take `Applications Received`, `Procedural_Denials`,
   `Applications_Denied`, `Timeliness 30 day Percentage`; from `Quarterly` the churn
   percentages (quarterly, not monthly).
7. Reconcile persons against FNA California; note that households differ between
   the two CDSS files (section 6, *Hazards*) and pick CF 256 as canonical.
8. Flag `includes_state_funded` on every row of a measure that counts CFAP: all of
   them but federal persons (Cells 22 + 24 + 32 + 34) and federal dollars (Cell 39),
   Statewide and suppressed rows included (added 2026-11-21, issue #1).

## Pipeline findings (built 2026-10-04)

`snap-panel fetch ca` archives both index pages and both workbooks
(`data/raw/ca/2026-10-04/`, 13,275,433 bytes; project agent, no block). The CF
256 page URL in section 1 answers 301 to the lowercase path
`/inforesources/research-and-data/calfresh-data-tables/dfa256`, which the
fetcher uses. `snap-panel parse ca` writes `ca.parquet` (CF 256 and dashboard
counts) and `ca_mechanism.parquet` (rates).

What the source note did not say, or said differently:

- **FNA counts federal persons only.** Part B's federal persons (Items 6a +
  6b1 + 8a + 8b1, Cells 22 + 24 + 32 + 34) equal FNA California persons
  exactly in 15 of 26 months from May 2024 to June 2026 and within 2% in all
  26. The brief's persons (Cell 8 + Cell 16) include state-only CFAP persons
  (Cells 25 + 26 + 35 + 36, 60,145 in July 2025) and run about 1.1% above
  FNA. Likewise Cell 38 includes state CFAP dollars (Cell 40); Cell 39
  (federal) is the comparable figure. The parser follows the brief for
  `persons` and `benefits_usd` and also emits `persons_federal`,
  `persons_state_only`, `benefits_usd_federal` and `benefits_usd_state`.
  Federal persons are not usable by county: a Part B cell is `*` in 277 of
  754 county-months from July 2025 (25 counties).
- **Households count CFAP too.** Part A's items are Part B's totals: Item 1
  equals Item 5 (Cell 1 = Cell 17) and Item 3 equals Item 7 (Cell 15 = Cell
  27), and Items 5 and 7 each sum Federal Only, Federal/State and State Only
  households (5c and 7c, Cells 20 and 30, are State Only). Persons are the
  same: Items 2 and 4 equal Items 6 and 8, which hold the state-only 6b2, 6c,
  8b2 and 8c. In July 2025 statewide 17,979 households are State Only (1,998 +
  15,981); the Federal Only and Federal/State households (Cells 18 + 19 + 28
  + 29, 3,248,298) sit 0.3% above FNA's 3,237,802, the total (3,266,277) 0.9%
  above. The parser keeps no federal households measure, so every measure but
  `persons_federal` and `benefits_usd_federal` carries `includes_state_funded`,
  the PA and non-PA splits and the `_state` measures (CFAP alone) included.
- **Benefits spike in June 2025.** CF 256 statewide issuance is $1,269,175,112
  in June 2025 against about $1.06 billion either side; FNA shows $1.04
  billion. Tehama's June 2025 row explains it. The row repeats Tehama's July 2025 row
  in 47 of its 50 cells (households 7,008 and persons 12,021 in both), and its
  benefit issuances excluding replacements, Item 10 and its federal and state parts
  (Cells 38 to 40), are July's multiplied by 100 ($207,100,100 against $2,071,001 in
  July). Its replacement issuances (Cells 41, 42 and 44; $508, $203 and $305) equal
  July's.
  The dashboard workbook prints 7,068 households, 12,164 persons and $2,072,373 for
  Tehama's June, and $1,064,147,385 for the state's. The Statewide row is the sum of the
  county rows with the copy in it, so the parser's check of Statewide against the
  county sum passes, and the benefits ratio of 1.220 is inside the guard of 0.95 to
  1.60. Rechecked 2026-12-04 in the releases of 2026-07-29 and 2026-11-04 (archived
  2026-10-04 and 2026-12-03), which print the row the same. `parse/ca.py` names the row
  in `CF256_DEFECT_ROWS` with its printed cells (decided 2026-12-04): its eleven
  measures and June's Statewide row are null with `source_defect`, the two rows carry
  `partial_month` and the other 57 counties' rows of June carry neither flag (decided
  2026-12-08), and a release that prints the row otherwise stops the parse. Without the row the other 57
  counties' June dollars are 2.1 percent above FNA, like the other months (median
  1.022, December 2025 among them). CF 256's federal persons statewide for June
  (5,477,070) equal FNA's June figure exactly, with Tehama's copied cells in
  them; the dashboard's federal persons for June are 134 higher.
- **Solano's April 2025 row is its April 2026 row.** The two rows agree in all 50
  cells (32,297 households, 52,088 persons and $10,102,921 in both) in both archived
  releases, of 2026-07-29 and 2026-11-04; no earlier copy is archived, so the panel has
  no other April 2025 row for Solano and substitutes none. The dashboard workbook
  prints the April 2026 figures for April 2026 and 33,155 households, 54,212 persons
  and $10,443,012 for April 2025, and CF 256's own March and May 2025 have 54,325 and
  54,616 persons, so the April 2025 row is the copy. The Statewide row of April 2025 is
  the sum of the county rows with the copy in it (1,080,176 in Cell 1, $1,069,333,899
  in Cell 38), and its persons are 2,124 below the dashboard's. Its federal persons
  (5,493,715) are 2,110 below FNA's April figure. `CF256_DEFECT_ROWS` names the row
  as it names Tehama's (decided 2026-12-08), with the same flags on it and on April's
  Statewide row.
- **Rows that repeat the same county's row of another month are kept as printed, but for Tulare's.**
  The guard below looks for one county's row printed for another, so these pass it.
  In the CF 256 (both archived releases): Tulare's November 2025 row is its October
  2025 row in all 50 cells (62,661 households, 127,309 persons, $24,625,397), and the
  dashboard prints Tulare's November 2025 as 0 households and 0 persons with no
  dollars. The row is null as Solano's is, and November's Statewide row with it (decided
  2026-12-22). CF 256's federal persons statewide for November (5,268,346), with Tulare's
  copied cells in them, equal FNA's figure exactly. Monterey's June 2024 row is its May 2024 row (30,536 households, 59,987
  persons, $11,414,706), and so is Alpine's (92 households, 161 persons, $33,825); the
  dashboard repeats both. Plumas prints 1,423 households and 2,198 persons in August
  and September 2024 and differs in two dollar cells, $44,659 in August and $404,659
  in September (Cell 38), 43,067 and 403,067 (Cell 39); the dashboard prints 1,467
  households, 2,263 persons and $369,648 for August and 1,423, 2,198 and $44,659 for
  September. Yolo's August and September 2024 rows agree in 49 of 50 cells and
  differ only in EBT issuances (Cell 37, 18,285 and 18,527), so the panel has 17,416
  households, 26,483 persons and $5,368,576 for both months; the dashboard prints
  the same households and dollars for both. Of these, only Tulare's row and Plumas's August
  dollars are null. Plumas's August row may be an early version of its September one, since the dashboard prints
  its counts and its dollars under September, but its persons and households are close to the dashboard's for August and
  are kept (decided 2026-12-22).
- `*` never appears in Cells 1, 8, 15, 16, 38, 39 or 40 in this vintage, so
  households, persons and benefits are printed for every county-month. The panel
  nulls three of them as copies, Tehama's June 2025, Solano's April 2025 and Tulare's
  November 2025. `*`
  appears in the PA sub-items and in Part B.
- The 58 counties sum exactly to the Statewide row in every cell where no
  county is `*`, in all 27 months.
  Rechecked 2026-12-04: in the release of 2026-11-04 (29 months) the September 2026
  Statewide row leaves Mendocino out. The 58 counties sum to more than Statewide by
  exactly Mendocino's value in 15 cells (9,923 households, 15,527 persons, $2,919,051),
  though the Release Summary says "All reporting"; the parser flags that month's
  Statewide rows `component_mismatch`. The other 28 months sum exactly.
- `Release Summary` lists June 2025 twice (28 rows for 27 months).
  `Data_Internal` holds 27 months × 59 rows with no gaps.
- **Churn ends in 2020.** The dashboard `Quarterly` sheet runs 2014 Q1 to 2020
  Q4 only, so it has no churn for the study window. It is parsed anyway, as
  quarterly mechanism rows.
- Dashboard rates are printed as fractions (0.9847); mechanism rows store
  percent (98.47). Timeliness cells sometimes hold Excel errors (`#VALUE!`,
  `#DIV/0!`) and, from July 2016 to April 2018, `n/a`; these become null with `source_error`
  and `not_reported`. Blank count cells are empty strings, not empty cells.
- Two procedural-denial columns exist. `Procedural_Denials` (52,570 statewide
  in July 2025, never above `Applications_Denied`) is the one parsed as
  `denials_procedural`; `Denial Reason - Procedural` (1,549) sits among the
  SSI and student columns and is a different series.
- Column start dates in `Monthly`: `Applications Received` and
  `Procedural_Denials` from July 2016, `Applications_Approved` December 2020,
  `Applications_Denied` January 2024. The parser reads from May 2024 (the CF
  256's first month). The sheet's last month (August 2026) carries only
  unemployment and is dropped as unpublished.
- `Updates` logs months that were missing for some counties at first release
  (for example Contra Costa applications, March 2026) and filled later, so
  the dashboard is revised in place; each fetch is a vintage.

## Applications, caseload movement and renewals: CF 296 and CF 18

Checked 2026-10-15 (UTC). Two more county-reported workbooks on the CalFresh Data Tables
page are in the panel, and the page's California panels on applications, cases opened and
closed, and renewals are drawn from them:

- **CF 296**, the monthly caseload movement report: applications received, approved,
  denied (ineligible or procedural) and withdrawn; expedited processing in 1-3, 4-7 and
  over 7 days; approvals over 30 days; cases added and discontinued; recertifications
  disposed of, continued and found ineligible; overdue recertifications.
- **CF 18**, the monthly churn report: SAR 7 (semi-annual report) and RRR (redetermination,
  recertification or reapplication, the annual renewal; CDSS ACL 18-117) households due,
  and whether they were submitted timely, untimely or late, and deemed eligible or
  ineligible; non-renewers who reapply 1 to 4 months later; applications from recently
  discontinued households; and days to approve.

Both cover 58 counties plus `Statewide`, by month. Every page and file below answered
HTTP 200 to the project user agent.

**No series gives closures by reason.** No county or state table splits discontinuances
into procedural, income and sanction reasons, and none counts closures for the ABAWD time
limit. Beyond ineligible against procedural, no denial reasons are published for all
applications. A third workbook on the same page, STAT 47 (quarterly, with monthly cells:
new work registrants, new ABAWDs, discretionary exemptions, E&T participants), is
published and not read.

### Index and files

| Page | URL | What it holds |
|---|---|---|
| CalFresh Data Tables index | `https://www.cdss.ca.gov/inforesources/research-and-data/calfresh-data-tables` | Links to CF 18, CF 296, CF 256, CF 358F, CF 358S, STAT 47, WINS 2, the dashboard, and Report Forms and Instructions |
| CF 18 page | `https://www.cdss.ca.gov/inforesources/data-portal/research-and-data/calfresh-data-tables/cf-18` | "CF 18: CalFresh Churn Monthly Report". One workbook per state fiscal year, FY 2020-21 to FY 2025-26; "Fiscal Year 2025-26 … 09/23/26" |
| CF 296 page | `https://www.cdss.ca.gov/inforesources/Research-and-Data/CalFresh-Data-Tables/CF296` (redirects to lowercase `…/calfresh-data-tables/cf296`) | "CF 296 - CalFresh Monthly Caseload Movement Statistical Report". "July 2025 and Ongoing" (updated 08/25/26) plus FY files FY 2016-17 to FY 2024-25 |
| Report Forms and Instructions | `https://www.cdss.ca.gov/inforesources/research-and-data/report-form-and-instructions` | Blank county forms: `CF296v2025_07.xls` and `CF296v2016_07.xls`, `CF18v2021_02.xls`, `STAT47v2024_07.xls` |

File base for the data tables:
`https://www.cdss.ca.gov/Portals/9/Additional-Resources/Research-and-Data/DSSDS/Tables/`.

Both workbooks share CF 256's layout. A `Release Summary` sheet lists each report month
with its release date and "All reporting" or "Not reporting: <county>". A long data
sheet has one row per county-month: rows 1-5 hold labels (part, item and column), the
machine header is in the last header row, and the data rows follow. They are ordered by
month, then `Statewide` followed by the 58 counties alphabetically. Every month has 59
rows. The metadata columns are
`Date | County Name | (blank) | County Code | SFY | FFY | Report Month` ("00" is
Statewide, "01" Alameda … "58" Yuba).

### CF 296: applications, denials and timeliness

- Current file: `…/Tables/CF%20296%20July%202025%20and%20Ongoing.xlsx`. Sheets
  `Release Summary` and `Data_External`. The header is in row 6 (`Cell 1` … `Cell 135`),
  data start at row 7, and the sheet runs 2025-07 to 2026-07 (13 months × 59 rows; all
  released 2026-08-24).
  Rechecked 2026-12-04: the current file is
  `…/Tables/CF296%20July%202025%20and%20Ongoing.xlsx` (no space after CF; 950,191
  bytes, archived 2026-12-03; 2025-07 to 2026-09, 15 months × 59 rows, every month
  released 2026-10-26). The address above gave the August copy (863,451 bytes, to
  2026-07) at the fetches of 2026-10-16 and 2026-10-24. The curl line under *Download
  check* uses the old address.
- Earlier: `…/Tables/CF296FY24-25.xlsx` (2024-07 to 2025-06). It is laid out
  differently: the header is in row 5, data start at row 6, and cells are labeled bare
  `1` … `123` rather than `Cell N`. File names follow `CF296FY<YY>-<YY>.xlsx` back to
  `CF296FY16-17.xlsx`.
- Items in the July 2025 file, verbatim from rows 2-5 (sub-columns `PACF (A)`, `NACF (B)`,
  `TOTAL (C)`, i.e. public assistance, non-assistance and total, unless noted):
  - `PART A.  APPLICATIONS FOR CALFRESH`: `1. Applications received during the month`
    (Cell 1); `1.a. Online applications received during the month` (Cell 2);
    `2. Applications disposed of during the month ` (Cell 3); `2.a. Applications approved`
    (Cells 4-6); `2.a.1) Applications approved in over 30 days (CWD caused) ` (7-9);
    `2.b. Applications denied ` (10-12);
    `2.b.1) Applications denied because determined ineligible` (13-15);
    `2.b.2) Applications denied for procedural reasons` (16-18);
    `2.b.3) Applications denied in over 30 days (CWD caused)` (19-21);
    `2.c. Applications withdrawn` (22-24).
  - `PART B.  APPLICATIONS PROCESSED UNDER EXPEDITED SERVICES (ES)`:
    `3. Of the applications disposed of during the month in Item 2, applications processed under ES `
    (25-27); `3.a.  Found entitled to ES ` (28-30); `3.a.1) Benefits issued in 1-3 days`
    (31-33); `3.a.2) Benefits issued in 4-7 days` (34-36);
    `3.a.3) Benefits issued in over 7 days` (37-39); `3.b. Found not entitled to ES` (40-42).
  - `PART C.  CERTIFIED CASELOAD MOVEMENT`: Items 4-6 (cases brought forward, added,
    open); `5.a.1) Of those applications approved in Item 5a, those approved Overdue Applications with federal funding …`
    (Cell 64) with aging `5.a.1)I. 1-30 days` … `5.a.1)IV. 91+days` (65-68).
- Denial reasons: the only split is ineligible against procedural (Items 2.b.1 and
  2.b.2). Statewide in July 2025: 73,700 denied = 21,130 ineligible + 52,570 procedural;
  10,025 withdrawn.
- Timeliness: approvals over 30 days caused by the county (Item 2.a.1) and expedited
  issuance in 1-3, 4-7 and over 7 days (Item 3.a.1-3). The dashboard's two rates are
  ratios of these cells. For July 2025 statewide, `Timeliness 30 day Percentage`
  0.98471 = 1 − Cell 9 / Cell 6 (1,694 / 110,809), and
  `Timeliness Expedited Services Percentage  Monthly` 0.95969 = Cell 33 / Cell 30
  (57,230 / 59,634). Both equalities are arithmetic on the cells; neither the workbook
  nor the dashboard's page states them. So the 30-day rate counts as late only the approvals
  the county caused to take over 30 days. A delay the household caused counts as on time,
  and denials are not in it. The expedited rate is benefits issued in 1 to 3 days over
  the applications found entitled to expedited service.
  The dashboard's `Applications Received`, `Applications_Approved`,
  `Applications_Denied` and `Procedural_Denials` equal Cells 1, 6, 12 and 18.
- The page computes both rates from these cells in the panel, with the panel's flags, and
  no longer reads the dashboard's (decided 2026-12-04). The dashboard's copy of the CF
  296 is not always the report's. Over the 15 months from July 2025 to September 2026
  (dashboard and CF 296 both of 2026-12-03), its Statewide 30-day rate equals the cell
  ratio (to ten decimal places of a percent) in every month but June 2026, and its
  expedited rate in every month but February, April, May and June 2026.
  - June 2025 and June 2026 print January's 30-day rate in June's rows, in every county
    with a value (56 of 59 rows in 2025, 59 of 59 in 2026). Statewide June 2025 prints
    0.97056 where the cells give 0.98550, and June 2026 0.98585 where they give 0.98599.
  - The expedited rate differs in four county-months, and the Statewide rate with them.
    February 2026's (0.95841 against 0.95972) uses Siskiyou's 146 applications found
    entitled from the CF 296 of 2026-10-16, which the copy of 2026-12-03 revises to 73,
    so the dashboard's 0.5 for Siskiyou is 73 / 146. The other three are not traced.
    April 2026's (0.96292 against 0.96623) is what 180 more found entitled in Yolo would
    give (566 against 386), and May and June 2026's, which differ by 0.00002, what one
    fewer issued in 1 to 3 days in Trinity would give. The dashboard prints only the
    rates, so no file shows those counts.
  - From May 2024 to June 2025 every month is partial (Alameda did not report the CF
    296), and one Statewide rate or both differ in seven of those 14 months. In August
    2024 and January 2025 the dashboard's Statewide rates are the CF 296's less the
    counties it prints no rate for (San Diego; Siskiyou and Trinity), and so is July
    2024's 30-day rate (less Imperial, Lake and San Diego); July 2024's expedited rate is
    not traced. June 2025's expedited rate leaves out Mariposa, and its 30-day rate is
    January's. From October to December 2024 the dashboard's 30-day rate for Santa
    Barbara is what 12, 7 and 14 more late approvals than the report's would give, and
    its Statewide rate moves with it. The page draws none of these months.
- Statewide monthly series from this file (Cells 1 / 12 / 15 / 18 / 100), received /
  denied / ineligible / procedural / discontinued: 2025-07 177,783 / 73,700 / 21,130 /
  52,570 / 196,527; 2025-11 123,791 / 52,178 / 13,235 / 38,943 / 197,808; 2026-07
  183,020 / 67,477 / 19,452 / 48,025 / 179,112.

### CF 296: closures and recertifications

- CF 296 `7. Cases discontinued during the month` (Cells 98-100) is a total with no
  reason breakdown. The only reason-specific discontinuance is
  `7.a. Households discontinued due to recipient failure to complete application process for ongoing benefits (ES only)`
  (Cells 101-103; 911 statewide in July 2025).
- Closures at recertification are split by eligibility outcome in CF 296 Part D and in CF 18
  (both below). CF 18 lets one separate households found ineligible on a
  submitted SAR 7 or RRR from households that submitted nothing. The second group is
  not printed: it is households due minus all submissions. For July 2025 statewide, SAR 7:
  222,338 − (63,618 + 4,902 + 53,339 + 4,189 + 32,249 + 2,535) = 61,506; RRR: 184,038 −
  126,771 = 57,267. This is arithmetic on the printed cells, not a published figure.

`PART D.  RECERTIFICATIONS`: `9. Recertifications disposed of during the month`
(107-109); `9.a. Determined continuing eligible` (110-118, also by Federal / Fed/State
/ State); `9.a.1) Of the recertifications from Item 9a, those approved Overdue recertifications with federal funding …`
(119) with aging `9.a.1)I. 1-30 days` … `9.a.1)IV. 91+days` (120-123);
`9.b. Determined ineligible` (124-132);
`10. Overdue recertifications (CWD caused) during the month` (133-135). July 2025
statewide: 146,406 disposed, 142,297 continued, 4,109 ineligible, 2,053 overdue (CWD
caused). Items 5.a.1 and 9.a.1 (the overdue aging) are in the July 2025 file only. The
FY 2024-25 file's last items are `9A`, `9B` and
`10. Overdue recertifications (CWD caused) during the month` (cells 121-123).

### CF 18: renewal outcomes, churn and days to approve

- Files: `…/Tables/CF18FY25-26.xlsx` (2025-07 to 2026-06; all released 2026-09-23;
  299,421 bytes) and `…/Tables/CF18FY24-25.xlsx` (2024-07 to 2025-06), back to
  `CF18FY20-21.xlsx`. Sheets `Release Summary`, `DataDictionary` (cell → measurement,
  part, item, column) and `Data_Internal`. The header is in row 6
  (`Cell 1` … `Cell 68`) and data start at row 7. The FY 2026-27 file (archived
  2026-12-22, last modified 2026-12-08) holds July to September 2026.
- Columns `SAR 7` and `RRR` (odd and even cells). Items verbatim from row 4:
  - `CHURN MEASUREMENT 1`: `1. CalFresh and CFAP households scheduled for submission within the Data Cohort Month`
    (Cells 1-2). Timely submissions deemed eligible (`2.`, 3-4) or ineligible (`3.`, 5-6).
    Untimely submissions deemed eligible with no loss of benefits (`4.`, 7-8) or
    ineligible (`5.`, 9-10). Late submissions in the following month deemed eligible
    (`6.`, 11-12), split by no loss (`6a.`, 13-14) and loss of benefits (`6b.`, 15-16).
    `7. Average number of days where benefits were lost …` (17-18). Late submissions
    deemed ineligible (`8.`, 19-20). Under `SAR 7s and RRRs Not Renewed`: households
    that do not renew but submit a new application in the first, second, third or fourth
    following month, deemed eligible or ineligible (`9.`-`16.`, Cells 21-36).
  - `CHURN MEASUREMENT #2`: `17. CalFresh and CFAP applications disposed of during the Data Cohort Month`
    (37). `18. … from a household who participated in CalFresh/CFAP within the prior four full calendar months`
    (38). Applications from households with a SAR 7 or RRR due in the prior four
    months (`19.`, 39-40). Denied applications after a restoration (`20.`, 41-42).
    Denied or approved applications from households whose case was closed or
    discontinued 1, 2, 3 or 4 months earlier (`21.`-`28.`, 43-58).
  - `Average Days to Process (ADP)`:
    `29. Average number of days to approval of initial CalFresh and CFAP applications with expedited service …`
    (59), then counts approved in 1-3, 4-7 and over 7 days (60-62).
    `33. … non-expedited service …` (63), then counts approved in 1-7, 8-15, 16-22, 23-30
    and over 30 days (64-68).
- This is the current, monthly version of the churn the panel takes from the dashboard
  `Quarterly` sheet, and it is richer. That sheet still ends in 2020: its Statewide
  calendar years run 2014 to 2020 in the file fetched today.

### Hazards

- **New form at July 2025 in CF 296.** The form changed (`CF296v2025_07.xls` replaced
  `CF296v2016_07.xls`). The July 2025 file has 135 cells; FY 2024-25 has 123, with the
  header in row 5 not row 6 and labels `1`, `2` rather than `Cell 1`. Items were
  renumbered (for example discontinuances are Cell 100 now, cell `93` in FY 2024-25), and
  Items 2.a split by PACF/NACF, 5.a.1 and 9.a.1 are new. Map cells by row-4 text, not by
  number.
- **Not reporting.** CF 296 FY 2024-25 `Release Summary` says "Not reporting:  Alameda"
  for all 12 months, and Alameda's rows are blank. In the July 2025 file, Alameda's
  `4.a. Item 8 from last month's report` is 0. In CF 18, San Joaquin is "Not reporting"
  for January 2026 (68 blank cells; its renewal cells are the September 2025 cohort's).
  One Monterey May 2026 CF 18 cell holds the text `BLANK`.
- **Excel errors.** CF 296 FY 2024-25 has `#REF!` in Statewide and Marin September 2024,
  in three cells (columns 51-53).
- **Suppression is uneven.** CF 296 July 2025 has 576 `*` cells, all in the state-person
  Cells 88, 89, 93 and 94. CF 18 FY 2025-26 and FY 2024-25 have
  none, even though the page says values under 11 are starred; small counts such as 3 and
  7 are printed. Section 6 lists which years apply the rule.
- **Overwrites and revisions.** Each file is re-released whole: CF 296 July 2025 onward,
  every month released 2026-08-24; CF 18 FY 2025-26 on 2026-09-23. The CF 296 FY 2024-25 file was re-released on 2025-12-08 and
  last modified 2026-06-24. The pages say "County revisions for current and prior years
  are anticipated for this report". Keep every vintage.
- **Lag.** CF 296 reaches 2026-07 and CF 18 2026-06 (a fiscal-year file, so the next
  months arrive in a new file name), both checked 2026-10-15.
- **Definitions.** CF 18 is a cohort report. A row's `Date` and `Report Month` are the
  month the county selects on the form. The form's instructions, CDSS All County Letter
  18-117 (`https://www.cdss.ca.gov/portals/9/acl/2018/18-117.pdf`, the CF 18 of September
  2018, with 78 cells; checked 2026-12-08), define the renewal items' Data Cohort Month as
  "the month that is five calendar months prior to the CF 18 Submission Month", the month
  the county sends the report, and say of their two charts of due dates "For both
  measurements, Column 5 is also the Report Month that should be selected at the top of
  the CF 18 dropdown menu on the automated form." Column 5 is the fourth month following
  the Data Cohort Month in the chart for the renewal items (Churn Measurement #1) and the
  Data Cohort Month itself in the chart for the application items (Churn Measurement #2).
  By that rule a renewal row counts the households whose SAR 7 or RRR fell due four
  months before its Report Month, with late submissions in the month after and
  reapplications in the first to fourth months after counted through the Report Month,
  and an application row counts the applications disposed of in its Report Month. The
  letter as read gives no month for the days-to-approve items (29 to 38). The workbook's
  `DataDictionary` sheet puts Cells 37 and 38 under Churn Measurement 1, where row 2 of
  `Data_Internal` puts them under #2. The counts settle it, since in every county with a CF 296 to compare, Cell 37
  tracks the CF 296's applications disposed of in the same month or the month before,
  never four or five months earlier.
- **What the archive shows of the month.** The file dates show only that a row is
  printed at least three months after its due month. `CF18FY24-25.xlsx`, Last-Modified
  11 September 2025, holds June 2025 rows whose fourth-month reapplication cells are
  filled, and `CF18FY25-26.xlsx`, Last-Modified 25 September 2026 and first fetched
  2026-10-16, holds June 2026's (1,243 found eligible and 141 ineligible for SAR 7s,
  over the counties less Contra Costa, whose row is a defect). Those cells are filled at
  the usual size in every month, the latest included, so no published row waits on
  outcomes still to come, and a re-release adds counties that had not reported and
  revisions. The cells show the form's rule in about half the counties and rows a month
  later in the rest (*The CF 18's month by county*, below). The parser dates the renewal
  items by the rule for every county (decided 2026-12-04, and 2026-12-09 for keeping four
  months everywhere; *CF 18 measures and cells*, below). CF 18 counts CalFresh and CFAP
  (state-only) households.

### Download check

`curl -A 'snap-county-panel/0.1 (…)' 'https://www.cdss.ca.gov/Portals/9/Additional-Resources/Research-and-Data/DSSDS/Tables/CF%20296%20July%202025%20and%20Ongoing.xlsx'`
returned HTTP 200, `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`,
863,451 bytes, Last-Modified Mon, 31 Aug 2026 23:25:22 GMT. Read with openpyxl:

- Sheets: `Release Summary`, `Data_External` (773 × 142).
- Row 1, column A: `Accessible data table begins in Cell A6. Item descriptions are contained within input messages in Row 6.`
- Column H rows 2-5: `PART A.  APPLICATIONS FOR CALFRESH` / `1. Applications received during the month` / (blank) / `TOTAL`.
- Row 6: `Date | County Name |   | County Code | SFY | FFY | Report Month | Cell 1 | Cell 2 | Cell 3 | … | Cell 134 | Cell 135`
- Row 7: `2025-07-01 | Statewide | None | 00 | 2025-26 | 2025 | 2025-07-01 | 177783 | 100938 | 194534 | 17817 | 92992 | 110809 | 227 …`
- Row 8: `2025-07-01 | Alameda | None | 01 | 2025-26 | 2025 | 2025-07-01 | 6173 | 3930 | 6961 | 525 | 3032 | 3557 | 3 …`

Also downloaded: `CF18FY25-26.xlsx` (299,421 bytes; Last-Modified Fri, 25 Sep 2026;
row 7 `2025-07-01 | Statewide | None | 00 | 2025 - 26 | 2025 | 2025-07-01 | 222338 | 184038 | 63618 …`),
`CF18FY24-25.xlsx` (301,026 bytes) and `CF296FY24-25.xlsx` (519,773 bytes).

### Parser brief and pipeline findings (built 2026-10-15)

`snap-panel fetch ca` archives the CF 296 and CF 18 index pages and every
workbook they link (ten CF 296 files, FY 2016-17 to the rolling "July 2025 and
Ongoing" file; six CF 18 files, FY 2020-21 to FY 2025-26; 7.6 MB, first vintage
`data/raw/ca/2026-10-16/`), beside the CF 256 and dashboard workbooks. `snap-panel parse ca` reads them with `parse/ca_cf296.py` and
`parse/ca_cf18.py`, which share `parse/ca_common.py` with the CF 256 parser, and
writes the counts into `ca.parquet` as StateRows and the four CF 18 averages into
`ca_mechanism.parquet` as MechanismRows in days. Decisions, all 2026-10-15:

- **Every CF 296 item's total is one measure, no sub-columns.** The PACF / NACF
  split and the Federal / Fed-State / State split are not carried, nor are the
  signed bookkeeping items 4.a, 4.b, 5.b and 5.c. 43 measures in the 2025-07
  layout, 33 in the 2016-07 layout.
- **Parts C and D carry `includes_state_funded`** (decided 2026-12-01, issue #29).
  The certified caseload the two parts count holds CFAP cases. Item 6, cases
  open, is the sum of 6.a pure federal, 6.b Federal/State combined and 6.c pure
  state cases: statewide in July 2025, 3,303,120 = 3,256,261 + 28,581 + 18,278
  (Cells 83, 86, 92, 97). Items 4 + 5 and 7 + 8 each add up to Item 6 (3,107,248
  + 195,872 and 196,527 + 3,106,593), so cases brought forward, added,
  discontinued and carried to the end of the month are counted over the same
  caseload. Items 5.a, 9.a and 9.b print a State column inside their totals (in
  July 2025, 755 of 110,809 approvals, 520 of 142,297 recertifications continued
  and 19 of 4,109 found ineligible), and Item 9 is 9.a + 9.b. Items 5.d, 5.e,
  7.a and 10 print PACF, NACF and TOTAL only; they are parts of, or drawn from,
  the same caseload, and nothing on the form limits them to federal cases, so
  they carry the flag as well. Left without it are the measures whose cases all
  have federal funding: `cases_open_federal` (6.a), `persons_federal_cases`
  (6.a.1), `cases_open_federal_state` (6.b, whose cases have federally funded
  members and are cases FNA counts), and Items 5.a.1 and 9.a.1 with their aging
  rows, which the form derives from the Federal and Fed/State columns ("derived
  from Cells 55, 56, 58, 59" and "110, 111, 113, 114"). Both layouts count this
  way; the 2016-07 form's September 2024 statewide Item 6 is 3,164,095 =
  3,117,201 + 27,557 + 19,337. The flag goes on Statewide, suppressed and
  not-reported rows too. Parts A and B carry no flag: the CF 296 does not print
  whether an application for CFAP alone is counted in Item 1 or Item 2, though
  the CF 18 labels its own count "CalFresh and CFAP applications". The form's
  instructions have not been read for it.
- **CF 296 owns `applications`, `denials` and `denials_procedural`.** The
  dashboard's three count columns are still read, but only to check CF 296
  (`compare_with_dashboard`, printed by `parse ca`), and are no longer written.
  The dashboard's timeliness rates and the quarterly churn stay as before.
- **Every linked fiscal-year file is archived.** The parsers read the rolling
  file and CF 296 FY 2020-21 to FY 2024-25 (the 2016-07 layout, header in row 5),
  and CF 18 FY 2024-25 to FY 2026-27. The rest refuse, each for a reason the
  file itself gives (below), and `commands/ca.py` names them in
  `KNOWN_UNPARSED`; a refusal of any other file, or one of these parsing, fails
  the command.

#### CF 296 measures and cells

Cells are found by label text, not number: the item's label in row 3 and the
`TOTAL (C)` column label in rows 4 and 5 (row 4 in the 2016-07 layout, where it
is printed `Total (C)`), or the item's only column. The parser then requires the
column found to be the one in this table, so the table and the labels check each
other. The 2025-07 layout's cell is first, the 2016-07 layout's second; `—` is an
item that layout does not have.

| measure | item | 2025-07 | 2016-07 |
|---|---|---:|---:|
| `applications` | 1. Applications received | 1 | 1 |
| `applications_online` | 1.a. Online applications received | 2 | 2 |
| `applications_disposed` | 2. Applications disposed of | 3 | 3 |
| `applications_approved` | 2.a. Applications approved | 6 | 4 |
| `applications_approved_over_30d` | 2.a.1) Approved in over 30 days (CWD caused) | 9 | 7 |
| `denials` | 2.b. Applications denied | 12 | 10 |
| `denials_ineligible` | 2.b.1) Denied because determined ineligible | 15 | 13 |
| `denials_procedural` | 2.b.2) Denied for procedural reasons | 18 | 16 |
| `denials_over_30d` | 2.b.3) Denied in over 30 days (CWD caused) | 21 | 19 |
| `applications_withdrawn` | 2.c. Applications withdrawn | 24 | 22 |
| `applications_expedited` | 3. Applications processed under ES | 27 | 25 |
| `applications_expedited_entitled` | 3.a. Found entitled to ES | 30 | 28 |
| `applications_expedited_issued_1_3d` | 3.a.1) Benefits issued in 1-3 days | 33 | 31 |
| `applications_expedited_issued_4_7d` | 3.a.2) Benefits issued in 4-7 days | 36 | 34 |
| `applications_expedited_issued_over_7d` | 3.a.3) Benefits issued in over 7 days | 39 | 37 |
| `applications_expedited_not_entitled` | 3.b. Found not entitled to ES | 42 | 40 |
| `cases_brought_forward` | 4. Cases brought forward at the beginning of the month | 45 | 43 |
| `cases_added` | 5. Cases added during the month | 54 | 52 |
| `cases_added_approved` | 5.a. Applications approved | 63 | 61 |
| `cases_added_approved_overdue_federal` | 5.a.1) Overdue applications approved, federal funding | 64 | — |
| `cases_added_approved_overdue_1_30d` … `_31_60d`, `_61_90d`, `_91d_plus` | 5.a.1) I to IV | 65-68 | — |
| `cases_added_reinstated` | 5.d. Eligibility reinstated and benefits pro-rated | 77 | 70 |
| `cases_added_other` | 5.e. Other approvals | 80 | 73 |
| `cases_open` | 6. Total cases open during the month | 83 | 76 |
| `cases_open_federal` | 6.a. Pure federal cases | 86 | 79 |
| `persons_federal_cases` | 6.a.1) Federal persons in Item 6a and 6b cases | 87 | 80 |
| `cases_open_federal_state` | 6.b. Federal/State combined cases | 92 | 85 |
| `cases_open_state` | 6.c. Pure state cases | 97 | 90 |
| `closures` | 7. Cases discontinued during the month | 100 | 93 |
| `closures_es_incomplete_application` | 7.a. Discontinued, failure to complete the application process (ES only) | 103 | 96 |
| `cases_end_of_month` | 8. Cases brought forward at the end of the month | 106 | 99 |
| `recertifications` | 9. Recertifications disposed of | 109 | 102 |
| `recertifications_continued` | 9.a. Determined continuing eligible | 118 | 111 |
| `recertifications_continued_overdue_federal` | 9.a.1) Overdue recertifications approved, federal funding | 119 | — |
| `recertifications_continued_overdue_1_30d` … `_91d_plus` | 9.a.1) I to IV | 120-123 | — |
| `recertifications_ineligible` | 9.b. Determined ineligible | 132 | 120 |
| `recertifications_overdue` | 10. Overdue recertifications (CWD caused) | 135 | 123 |

All are cases (households) except `persons_federal_cases`. Four sum identities
are checked on every row and flag the total `component_mismatch` when they fail:
disposed = approved + denied + withdrawn; denied = ineligible + procedural;
recertifications = continued + ineligible; open = brought forward + added =
discontinued + end of month. **They hold in every row of the rolling file and
FY 2023-24 and FY 2024-25**; the last identity fails in 4 to 11 rows a year in
FY 2020-21 to FY 2022-23. So the report is a complete flow account: `cases_added`
are the month's entries, `closures` its exits, and the two reconcile to the
caseload. The 58 counties sum to Statewide in every cell checked.

#### CF 18 measures and cells

One layout from FY 2020-21: the item label in row 4 at the item's first cell,
the column (`SAR 7`, `RRR`, `TOTAL`) in row 5, and the parser requires both at
every cell. SAR 7 and RRR are two measures, suffixed `_sar7` and `_rrr`.

| cells | measure | item |
|---|---|---|
| 1-2 | `renewals_due` | 1. households scheduled for submission in the cohort month |
| 3-4, 5-6 | `renewals_timely_eligible`, `renewals_timely_ineligible` | 2, 3 |
| 7-8, 9-10 | `renewals_untimely_eligible`, `renewals_untimely_ineligible` | 4, 5 |
| 11-12, 13-14, 15-16 | `renewals_late_eligible`, `_no_loss`, `_loss` | 6, 6a, 6b |
| 17-18 | `renewals_late_days_lost_avg` (mechanism, days) | 7 |
| 19-20 | `renewals_late_ineligible` | 8 |
| 21-36 | `renewals_not_renewed_reapplied_m<1-4>_eligible` / `_ineligible` | 9 to 16 |
| 37, 38 | `churn_applications_disposed`, `churn_applications_recent_participant` (no SAR 7/RRR split) | 17, 18 |
| 39-40 | `churn_applications_recent_renewal` | 19 |
| 41-42 | `churn_denials_after_restoration` | 20 |
| 43-58 | `churn_denials_closed_m<1-4>`, `churn_approvals_closed_m<1-4>` | 21 to 28 |
| 59 | `adp_expedited_days_avg` (mechanism, days) | 29 |
| 60-62 | `adp_expedited_approved_1_3d`, `_4_7d`, `_over_7d` | 30 to 32 |
| 63 | `adp_nonexpedited_days_avg` (mechanism, days) | 33 |
| 64-68 | `adp_nonexpedited_approved_1_7d`, `_8_15d`, `_16_22d`, `_23_30d`, `_over_30d` | 34 to 38 |

The renewal rows, Cells 1 to 36, are dated by the month the SAR 7 or RRR fell
due by the form's rule, the printed Report Month less four (`due_month` in
`parse/ca_cf18.py`; decided 2026-12-04). So the FY 2024-25 file's July 2024 to
June 2025 are dated March 2024 to February 2025, the FY 2025-26 file's March
2025 to February 2026, and the FY 2026-27 file's, so far, March to May 2026. In the counties listed under *The CF 18's month by
county*, below, each renewal row is one month after the due month. Cells 37 to
68 keep the Report Month. A consumer who wants the form's own month for a
renewal row adds four months to `month`. The renewal rows carry `cohort_month`
and the rest do not (decided 2026-12-09); every CF 18 row carries
`includes_state_funded` (CalFresh and CFAP households together). The count of households that submitted nothing (due minus every
submission) is not a printed figure; the page computes it for its renewals
panel (`site/mechanism.py`).

#### The CF 18's month by county

In about half the counties the CF 18's rows run one month later than the form's rule.
The parser keeps the rule's four months for every county and the documents say where
the archive departs from it (decided 2026-12-09). The archive shows it two ways.

**The applications.** Cell 37, applications disposed of, is the count the CF 296 prints
as applications disposed of. Each county's Cell 37 on the row printed in a month was
compared with the CF 296's figure for that month and for the month before, as the
median absolute log ratio over the file's months, and a side was called when its median
was under two-thirds of the other's (the `DEFECT_ROWS` left out).

| File | Same month as the CF 296 | The month before | Unclear |
|---|---|---|---|
| FY 2024-25 | 22 counties, 26 percent of households due | 31 counties, 69 percent | Alpine, Napa, San Benito and San Joaquin, 2 percent; Alameda, 3 percent, reported no CF 296 that year |
| FY 2025-26 | 33 counties, 46 percent | 25 counties, 54 percent | none |

In FY 2025-26 the 25 counties a month behind are Alameda, Alpine, Amador, Butte, Calaveras, Colusa,
Humboldt, Imperial, Inyo, Kings, Lake, Los Angeles, Mariposa, Mendocino, Modoc, Napa,
Orange, Plumas, San Bernardino, Santa Cruz, Shasta, Solano, Sonoma, Yolo and Yuba.

In FY 2024-25 the 31 are Amador, Butte, Calaveras, Colusa, Fresno, Humboldt,
Imperial, Inyo, Kern, Kings, Lake, Los Angeles, Madera, Mariposa, Mendocino, Modoc,
Nevada, Orange, Placer, Plumas, San Bernardino, San Diego, San Luis Obispo, Santa
Barbara, Santa Cruz, Shasta, Solano, Sonoma, Sutter, Yolo and Yuba.

`scripts/ca_cf18_alignment.py` prints these lists from the archive, and any county's rows
one by one. The FY 2026-27 file holds three months so far, too few for a median: by that
measure Merced and Nevada would fall a month behind on near ties. Its counties are placed
by the rows since July 2024 taken together, as follows.

**When counties change.** A file's median hides a change inside the file. Read row by row
across the three files (checked 2026-12-22), 20 counties are a month behind throughout:
the 25 of FY 2025-26 less Alpine, Butte, Napa, Plumas, and Sonoma. Nineteen change, and
the other 19 follow the form's rule throughout. The record is `LATE_ROWS` in
`parse/ca_cf18_alignment.py`, by the month the form prints. For Alameda, "throughout" is an
inference: the CF 296 has no figure for it from May 2024 to June 2025. Its rows printed January to April 2024
are a month behind, and so are those from August 2025 on.

| County | Rows a month behind | How well the change is dated |
|---|---|---|
| Lassen | to July 2024 | clear: July's row holds 121 applications, against 119 for June and 136 for July, and August's 77, against 74 for August and 136 for July |
| San Francisco | July 2024 | one row, which repeats its June 2024 row in every cell (4,050 applications, against 4,137 for June and 4,790 for July) |
| San Benito | to November 2024 | the best fit |
| San Joaquin | to December 2024 | or November |
| Kern | to April 2025 | anywhere from February to May |
| Nevada | to May 2025 | March or April are nearly as good |
| Placer | to May 2025 | anywhere from April to August |
| San Luis Obispo | to May 2025 | clear |
| Sutter | to May 2025 | or April |
| San Diego | to June 2025 | July fits as closely, but its count is 2 to 3 percent under the CF 296's for July, as it is under the CF 296's for the same month in every row from August 2025 to June 2026 |
| Santa Barbara | to June 2025 | or July |
| Fresno | to August 2025 | September and October are nearly as good |
| Madera | to August 2025 | or July or September |
| Plumas | to June 2026 | clear |
| Sonoma | to June 2026 | by its expedited approvals, below; Cell 37 alone does not tell |
| Butte | to July 2026 | uncertain, below |
| Napa | from February 2025 | its February row repeats January's in every cell |
| Alpine | from April 2025 | its April row repeats March's in every cell; 1 to 14 applications a month |
| Monterey | January and February 2026 | its January row repeats December's in every cell, February's counts January (2,585 against 2,500 for January and 1,966 for February), and March's counts March |

The first two rest on the FY 2023-24 file, which the parser refuses and which was read for this
(2026-12-22). Lassen's rows printed January to June 2024 are a month behind (median log ratio
0.021 to the month before and 0.237 to the same month). San Francisco's follow the rule from
April 2024. No other county's July 2024 row repeats its June row, and none
that the CF 296 can place contradicts the record. The file also shows that counties changed before July 2024: Contra Costa, Del
Norte, Merced, and Tuolumne were a month behind in most of its later rows and follow the rule by
July 2024, and Amador followed the rule for some months that spring.

Other rows repeat the row before too (listed under *Flags and refusals*), San Francisco's of
October 2024 among them. A single repeated row is not in the record,
because the guard sees the repeat and leaves the row out. San Francisco's July 2024 row is in
it because the row it repeats is in a file the parser does not read.

**The summer of 2026.** Two counties changed with the July 2026 row, and a third may have
a month later. The approvals of expedited applications (Cells 60 to 62) help to place them. In
34 counties those cells are zero in every row printed from October 2025 to June 2026, and the
first row above zero is July's in 16 counties that follow the rule and August's in 14 of
those a month behind. The other four are Plumas and Sonoma, July's; Alpine, September's;
and Santa Barbara, which has reported no row since. The reports do not say why the cells were zero.

- **Plumas** follows the rule from July 2026. Its rows of July to September hold 90, 78,
  and 192 applications, against the CF 296's 85, 69, and 190 for the same months and 49, 85, and 69
  for the months before. Its expedited approvals start again on the July row.
- **Sonoma** follows the rule from July 2026, on less evidence. Its July row holds 1,654
  applications against 1,652 for July and 1,579 for June, its August row repeats July's in
  every cell, and its September row (1,673 against 1,717 and 1,648) fits either. Its
  expedited approvals start again on the July row, as in the 16 counties that follow the rule.
- **Butte** is uncertain. Its July row counts June (1,441 against 1,477 for June and 1,570
  for July, with no expedited approvals). August's 1,744 and September's 1,891 are nearer the CF 296's for
  the same months (1,717 and 1,834) than for the months before (1,570 and 1,717), but its count
  may instead have risen against the CF 296's by about a tenth, as Sutter's did. It is
  recorded as following the rule from August.
- **Sutter**'s three rows are 7 to 15 percent above the CF 296 for either month, so Cell
  37 no longer places it. Its expedited approvals start again on the July row, so it is
  recorded as following the rule still, and the guard skips its rows from July 2026 (`CANNOT_PLACE`).
- **Ventura**'s July row (3,003 against 2,919 and 2,865) and September row (3,004 against
  2,902 and 2,975) lean opposite ways, and it did not report August. Its count is
  3 to 4 percent above the CF 296's for the same month, against 1 to 3 percent in the year before, so it has not shifted as Sutter's has. **Santa Barbara** reported
  none of the three months. Nothing shows that either changed, and nothing shows that they did not.
- **Shasta** and **San Bernardino** are near ties too, and are recorded as a month behind still.
  Shasta's expedited approvals start again on the August row.

**The November 2025 fall.** The funding lapse cut applications, and the CF 296 puts the
fall in November. Los Angeles's CF 296 prints 49,307, 50,253, 32,725, 44,371 and 44,856
applications disposed of from September 2025 to January 2026, and its CF 18 rows printed
in those months hold 44,134, 47,669, 49,079, 32,130 and 43,589 in Cell 37, the fall on
the row printed December. Riverside's is on the row printed November (8,929 in the
CF 296, 8,741 in the CF 18). The renewal cells move with the application cells. A
household that did not renew and applied again in November 2025 is counted in the
fourth-month reapplication cells of the cohort due in July, the third-month cells of
August's, the second of September's and the first of October's, so the fall runs down a
diagonal of the four columns (Items 9 to 16, eligible and ineligible, SAR 7 and RRR
summed). Riverside's starts on the row printed November (58 in the fourth month against
114 and 113 on the rows either side), four months after the July due month. Los
Angeles's starts on the row printed December (480 against 705 and 809), five months
after. Of the 24 counties with a median of at least 10 a month in each of the four
columns and no faulty or unreported row on either diagonal, 23 put the fall on the diagonal their applications predict, four months for
the counties that track the CF 296's month and five for those a month behind; in Kings
the two diagonals fall about equally (0.88 and 0.90 of the county's median). FY 2024-25
holds no such event, and its lists rest on the applications alone.

**What follows.** In the counties a month behind, a renewal row is dated one month after
the cohort it counts (Los Angeles's row at 2025-07 is its June 2025 cohort), and their
application and days-to-approve rows count the month before the month they carry,
before and after the re-date alike (the days-to-approve counts, summed, fall in November on the
same row as Cell 37 in nearly all of the counties with at least 300 applications a month).
Each Statewide renewal row sums two neighboring cohorts. The counties a month behind hold 66 to
76 percent of the households due in the rows printed in FY 2024-25, 51 to 60 percent in
FY 2025-26, and 53 to 58 percent in the three rows of FY 2026-27.

A county that changes from a month behind to the rule skips a month. The applications of the
month printed on its last late row are in no row, and neither is the cohort due four months
before that. For Lassen these are July 2024's applications and the March 2024
cohort. For Plumas and Sonoma they are June 2026's applications and the February
2026 cohort; for Butte, if it changed, July 2026's and the March 2026 cohort. For San Diego and
Santa Barbara they are June 2025's applications and the February 2025 cohort. San Diego's
row printed June 2025 holds 18,058 applications against the CF 296's 18,624 for May, and its row printed
July 2025 16,647 against 17,203 for July. For Kern, Nevada, Placer, San Luis Obispo, and Sutter they
are a month or more earlier, and for Fresno and Madera about two months later, as the table dates
them. (Until 2026-12-22 this note gave June 2025 for all nine.) In the
panel's dating the missing cohort leaves no empty month: the last late row carries the
missing cohort's month and holds the cohort before it.

A county that changes the other way counts a month twice, by printing one row for two months.
Napa's applications of January 2025 and its September 2024 cohort are in its rows of both January and
February 2025, Alpine's of March 2025 and its November 2024 cohort in March's and April's, and
Monterey's of December 2025 and its August 2025 cohort in December's and January's. Monterey's change back leaves February 2026's
applications and its October 2025 cohort in no row. San Francisco's repeated row does both
at once: June 2024's applications and the February 2024 cohort are in its rows printed June and July, and July 2024's
applications and the March 2024 cohort are in neither. The panel begins with the row printed July 2024,
so it holds them once, dated July 2024 and March 2024.

**The lapse in the renewals counts.** It shows among the households that did not renew
and applied again, in the cohorts due from July to October 2025, whose November
reapplications are counted. In the panel's dating those are the rows of July to October
2025 in the counties that follow the rule and of August to November 2025 in the rest.
`shutdown_nov2025` stays on the renewals rows dated November 2025, the cohort due in
November, as on every row of that month (decided 2026-12-09). The page's renewals shares
do not use the reapplication counts. They do use late reports, which are counted in the
month after the due month. On the Statewide rows, late reports are 12.6 percent of the
households due in the row dated October 2025 (47,518 of 376,147) and 13.8 to 15.9
percent in the fifteen other rows whose Statewide figure is complete. The share not submitted
counts a late report as submitted, so that row's share, 30.8 percent and the highest
drawn, may be about a point higher for the lapse. That reading rests on the timing and
on no statement of the state's.

**The guard.** `parse ca` refuses when a county's rows fit the other month better than the one
`LATE_ROWS` records (`check_alignment` in `parse/ca_cf18_alignment.py`; 2026-12-22). It sums the
absolute log ratios of Cell 37 to the CF 296 over every four comparable rows, across the fiscal
years, and refuses when the recorded month's sum is more than 0.2 above the other's. Rows that
repeat the row before, rows of fewer than 25 applications, and rows that lack a CF 296 figure for one of the two
months are left out, so Alpine and Sierra are never compared. The largest excess in the 1,264 runs of
four is 0.125 (Mariposa, November 2024 to February 2025). (There were 1,271 runs, and the table below was
computed on them, before the applications disposed of Siskiyou's February, May and June 2025 and Imperial's July 2026 were nulled, *Flags and refusals*.)

The guard needs months whose counts differ, so it is slow, and slower in one direction. With each
county's own rows moved a month at each month of the archive, it refuses as follows (over the
changes with that many rows after them, in the 56 counties compared):

| Change | By the third printed row | By the fourth | By the sixth |
|---|---|---|---|
| From a month behind to the rule | 40 percent | 80 percent | 94 percent |
| From the rule to a month behind, which begins with a repeated row | 17 percent | 40 percent | 85 percent |

It would not yet have refused Sonoma or Butte.

A refusal has two possible causes. Read the county with `scripts/ca_cf18_alignment.py`, which prints each
row's log ratio to both months.

- **The county moved.** The ratio to the other month holds steady at the county's usual level, and the ratio to
  the recorded month varies. Correct `LATE_ROWS`, the table above, and the months lost or counted twice.
- **Its count shifted against the CF 296's.** The ratio to the recorded month holds steady at a
  new level, and the other month's varies. In a county that follows the rule, a count that runs high looks like the month
  before's when the CF 296 falls from month to month; in a county a month behind, it looks like the same
  month's when the CF 296 rises. A shift of
  10 percent up, made at each month of the archive, is refused within six rows 4 percent of the
  time, and one of 15 percent 9 percent. Name the county in `CANNOT_PLACE` with the first such month, and leave
  `LATE_ROWS`. The guard then skips the county until it is taken out, so look at it again as months are added.

In refusals simulated on the archive's rows, the steadier ratio named the right cause in 355 of 362 shifts and all
but 3 of 965 moves (2026-12-22). When both ratios are steady, as when the CF 296 falls evenly, Cell 37 cannot tell; look at
the expedited approvals (Cells 60 to 62) and for a month repeated or skipped.

Sutter is the one county in `CANNOT_PLACE`, from July 2026. Without it, the guard would refuse Sutter's
November 2026 row if its count stayed 10 percent high while the CF 296 fell 8 percent a month.
Ventura is a near tie, which the guard does not refuse, and Santa Barbara has no rows to skip.

#### Flags and refusals

- **`series_break` at 2025-07 on four measures** (decided 2026-12-08). The flag
  goes on the measures whose count steps with the new form and stays there,
  Items 3 and 3.b of Part B and Items 9.b and 10 of Part D. The figures here are
  over the 57 counties that filed both June and July 2025 (Alameda did not file
  in June; below), and each year's comparison over the counties that print the
  item in all twelve of its months.
  Part B: applications processed under expedited service (Item 3) fall from
  176,780 to 65,895 and those found not entitled (3.b) from 125,273 to 8,167.
  Statewide, Item 3 is 81 to 100
  percent of Item 2, the applications disposed of, in the 44 of the 60 months
  read from the 2016 form (July 2020 to June 2025) whose Statewide row prints
  both, and 35 to 45 percent in every month of the new one; 3.b is Item 3 less
  3.a in both. The items' labels are worded the same in both forms, and no
  instructions for either form are archived, so what the change of level comes
  from is not known.
  Part D: recertifications found ineligible (9.b) go from 885 to 3,984 and
  overdue recertifications (10) from 4,999 to 1,890. The mean of July to December
  over the mean of January to June is 3.84 for 9.b in 2025, against 2.00, 1.12,
  0.37 and 1.09 in 2021 to 2024, and 0.34 for Item 10, against 1.70, 1.02, 1.52
  and 1.25. The earlier years are a thin comparison, because only 12 to 23
  counties print 9.b and 19 to 29 print Item 10 in every month of those years;
  all 57 do in 2025.
  Recertifications disposed of (9) and those continued (9.a) carry no flag. They
  go from 110,164 to 141,170 and from 109,279 to 137,186, but they rise every
  July, and 2025's ratio, 1.16 and 1.13, is inside 2021 to 2024's (1.44, 1.13,
  1.24 and 1.28 for Item 9, over 52 to 54 counties; 1.35, 1.12, 1.28 and 1.26
  for 9.a, over 10 to 21). The overdue age bands of Items 5.a.1 and 9.a.1 begin
  in July 2025, so they have no earlier level and no flag (decided 2026-10-12
  for a series that starts after the baseline).
  Part A runs continuously (applications 180,818 to 171,610, denials 72,826 to
  70,616), and so do the other four Part B measures. Applications denied as
  ineligible (Item 2.b.1) carry no flag, but their share shifts. On the Statewide
  row they are 12.6 to 15.9 percent of the applications disposed of in the 30
  of the 36 months from July 2022 to June 2025 that print both, and 9.9 to 11.7
  percent in every month from July 2025 to September 2026; the move from June to
  July itself is an ordinary one, and the cause is not known.
  The caseload (Part C) carries through, so it has no flag. July's cases brought
  forward (Item 4) are June's cases at month end (Item 8) within 0.13 percent
  (3,001,110 against 3,004,915). By county the difference is under 1 percent
  everywhere but Sacramento (1.5 percent); an ordinary pair of months, August to
  September 2025, differs by 0.02 percent. Item 4.b's adjustment of 469,760
  statewide in July 2025 is where Alameda (106,138) and 16 counties that printed
  0 in Item 4.a (367,414) entered the caseload brought forward, less the other 41
  counties' adjustments, which net to −3,792. Item 4 is 4.a plus 4.b in every
  July 2025 row, and neither sub-item is carried. The four measures' rows
  before July 2025 carry `before_series_break` (`panel.MEASURE_BREAKS`, from
  2026-12-22); no other California row does.
- **Not reporting.** The `Release Summary` names the counties missing from a
  month ("Not reporting: Alameda"; CF 18 joins two with "and"). The parser
  requires the counties whose every cell is blank to be exactly those, gives
  their rows null with `not_reported`, puts `partial_month` on every row of the
  month, and checks Statewide against the sum of the reporting counties, which
  it equals: CDSS sums what was reported. In CF 18 the check is made in the
  printed month, and the renewal rows then move with their flags, so San
  Joaquin's January 2026 puts `not_reported` and `partial_month` on the
  September 2025 cohort's renewal rows and on January 2026's other rows. Alameda is absent from all of
  FY 2024-25, two county-months are absent in FY 2023-24, and San Joaquin from
  CF 18 January 2026. So June to July 2025 also adds Alameda back (6,173
  applications, about 3% of the state).
- **Impossible counts are `source_defect`.** A negative or fractional number
  in a count cell is null with that flag: CF 18 Item 20 holds −1 and −2 in a few
  county-months (14 in FY 2024-25, 3 in FY 2025-26), CF 18 Statewide November
  2025 Cell 61 is 446.63 because Tehama's is 4.63, and CF 296 FY 2022-23 prints
  −631 other approvals for San Luis Obispo in April 2023. `*` is `suppressed`,
  an Excel error `source_error` (the `#REF!` cells are in Item 4.a, which is not
  carried), the printed word `BLANK` `not_reported`.
- **Twelve CF 18 county rows are wrong whole, and Statewide with them.** Merced
  prints 155,480 SAR 7s and 115,831 RRRs due in May 2025 and 140,872 and
  125,722 in December 2025, against about 2,000 of each in its other months;
  Contra Costa prints 148,968 and 110,057 in June 2026, against about 3,500.
  In those three rows every count of Items 1 to 28 is 30 to 70 times the
  county's usual size, applications disposed (Item 17) included, while Items
  29 to 38 (days to approve) are at it. The FY 2026-27 file (archived 2026-12-22)
  does it to Contra Costa twice more (decided 2026-12-22): 144,054 and 111,348 in July
  2026, with Items 29 to 38 at their usual size, and 133,632 and 91,355 in September
  2026, with Items 29 to 38 inflated as well (19,798 expedited approvals in 1 to 3 days
  against about 340 in July and August). Its August 2026 is at its usual size. Glenn in September
  2026 prints 0 in all 68 cells and is not among the counties the Release Summary says did
  not report; it printed 126 SAR 7s due and 131 applications disposed in August, and CF 296
  has 130 disposed for it in September. Alpine in October 2025 prints
  Amador's row in all 68 cells. Sacramento in March 2025 and March 2026 (the month
  the file prints) prints Ventura's row in all 68 cells, 2,597 and 2,519 SAR 7s due
  against 7,998 to 9,822 in its other months; Ventura's own row is at Ventura's usual
  size. The fiscal-year files that refuse print the same copy in March 2023 and March
  2024, and in March 2021 Ventura prints Tuolumne's row (rechecked 2026-12-04 in the
  files of 2026-10-16). Three rows print the county's own row of a distant month (decided
  2026-12-22): Madera in January 2026 its February 2023 row in all 68 cells, Mariposa in January
  2026 its January 2025 row in Cells 1 to 58, and Fresno in January 2025 its July 2024 row in 56
  cells, Cells 1 to 16 among them. In each pair the later row is the copy. Mariposa and Fresno run a
  month late in both rows, and Madera did until August 2025. The earlier rows' applications disposed
  (962, 93 and 7,328) fit CF 296's for the month before (1,002, 92 and 7,245). The later rows' do not fit the
  month each should count: 809 for Madera (January 2026), 62 for Mariposa (December 2025; its 93 is also
  January 2026's figure, by coincidence) and 8,181 for Fresno (December 2024). CF 296 prints all twelve county-months at their
  usual size, so the defect is in CF 18. Statewide is the sum of the counties
  for the counts and the unweighted mean of the 58 county averages for the
  averages, so it carries the bad values: its May 2025 SAR 7s due read 361,653
  against 183,423 and 218,940 in April and June. `parse/ca_cf18.py` names the
  twelve rows in `DEFECT_ROWS` (Sacramento's decided 2026-12-04) and nulls with
  `source_defect` Cells 1 to 58 of four of the inflated rows (the two averages
  there are taken over the inflated Item 6b), all 68 of Contra Costa's and Glenn's
  September 2026, of Alpine's, of Sacramento's and of the three distant copies, and the same cells of each month's Statewide row; a named row
  that prints other due counts raises, so a corrected re-release is noticed.
  The rows are named, and the refusals worded, by the month the file prints.
  The renewal cells among them land on the cohorts four months earlier:
  Sacramento's on November 2024 and November 2025, Merced's on January and
  August 2025, Alpine's on June 2025, Contra Costa's on February, March
  and May 2026, Glenn's on May 2026, Madera's and Mariposa's on September 2025, and Fresno's on
  September 2024. The
  November 2025 cohort is also the government shutdown month, so it carries
  both flags. `check_spikes`, run by `parse ca` over every CF 18
  file it reads, refuses a county month whose SAR 7s due, RRRs due or
  applications disposed exceed five times the county's median month. Outside
  the twelve rows the largest such ratio from July 2024 to September 2026 is 2.8
  (Plumas's applications disposed, October 2024; 4,635 county-month values, 99th
  percentile 1.7); inside the inflated rows and Alpine's the smallest is 27.
- **A county row that prints another county's is refused.** Every parser of
  these files and of the dashboard's `Monthly` sheet refuses a county row equal
  to another county's in every cell, blank and `*` alike, with at least ten
  cells neither blank nor zero, unless one of the two is named as a defect
  (`check_copied_rows` in `parse/ca_common.py`; decided 2026-12-04). In every
  archived CF 256, CF 296 and CF 18 file and both dashboard workbooks, the
  pairs of counties that agree in every cell are the copies named here (48 to
  66 cells neither blank nor zero), those in the CF 18 files that refuse
  (above), and counties blank or zero throughout. The `Quarterly` sheet prints
  five cells a row and is not checked. A county row that repeats the same
  county's row of another month, as Tehama's, Solano's and Tulare's CF 256 rows do, is
  outside this check (decided 2026-12-08). `parse ca` lists those instead (from 2026-12-22,
  `parse/ca_repeats.py`): every county month whose counts all equal an earlier month's of the
  same county, in any file it reads, compared in CF 18 on the renewal counts alone, where at least five are
  neither null nor zero. A new one is named as new and stops nothing. The list misses a row copied only in
  part, and a CF 296 row copied across July 2025, when the new form added counts.
- **Rows that repeat the same county's row of the month before or after are kept
  as printed, and one of a distant month is not.** In CF 296, Plumas's December 2020 row is its December 2021
  row in all 123 cells. The caseload each month brings forward (Item 4) from the month before (Item 8) says
  which is the copy: December 2021 brings forward the 1,179 cases November ended with and ends with the
  1,249 January brings forward, while December 2020 follows a month that ended with 1,161 and precedes one
  that brings forward 1,217. The CF 18 agrees: Plumas ran a month late, and its January 2022 row prints the
  same 173 applications disposed. The FY 2020-21 file gives September 16, 2021 as the row's release date, before
  December 2021, but the workbook itself was made on June 23, 2026, so it could hold the later row. December 2020's row is null with `source_defect`, and so is the month's Statewide
  row, which CDSS sums from it (`DEFECT_ROWS` in `parse/ca_cf296.py`; decided 2026-12-22). Napa's January
  2021 row holds much of its January 2022 row, applications disposed (478) among it, and by the same test is
  the copy (3,989 brought forward after 3,758, and 4,207 at its end before 3,890, where January 2022 has 3,992 and
  4,075 on both sides). It is a copy in part and is kept as printed. Besides the CF 256 rows above, CF 296 FY 2021-22 prints Napa's June
  2022 row as its May 2022 row (57 cells neither blank nor zero; 462 in Cell 1) and
  Tuolumne's the same way (52 cells; 315 in Cell 1). Four more CF 296 rows repeat the month before in
  every cell but Item 4.a and its adjustment (Cells 44 to 49): Marin October 2020, Glenn December 2021, Trinity
  March 2023, and Tehama October 2024. In the CF 18 files the panel
  reads, 20 county rows equal the same county's row of the month before, in all 68
  cells (SAR 7s and RRRs due, as printed): FY 2024-25, Alameda November and December
  2024 (6,005 and 5,859), Alpine October and November 2024 (6 and 3) and March and
  April 2025 (3 and 2), Glenn September and October 2024 (181 and 112), Napa August
  and September 2024 (358 and 228) and January and February 2025 (352 and 317), San
  Francisco September and October 2024 (3,665 and 2,784), San Joaquin April and May
  2025 (4,176 and 3,955), Santa Barbara February and March 2025 (1,809 and 2,422);
  FY 2025-26, Alameda April and May 2026 (5,997 and 5,583), Alpine April and May 2026
  (6 and 2), Calaveras November and December 2025 (269 and 197), Glenn September and
  October 2025 (173 and 132), Kings April and May 2026 (1,014 and 940), Mendocino
  February and March 2026 (556 and 576), Monterey December 2025 and January 2026
  (1,758 and 1,575), Sierra August and September 2025 (15 and 5), Trinity August and
  September 2025 (93 and 90) and January and February 2026 (103 and 116);
  FY 2026-27, Sonoma July and August 2026 (1,730 and 1,318). The CF 18
  files that refuse hold more (10 in FY 2020-21, 16 in FY 2021-22, 15 in FY 2022-23,
  10 in FY 2023-24). Which month of each pair is the copy, if either, the files do
  not say, and none is null or flagged. Two more rows repeat the month before in Cells 1 to
  58 only: Napa's August 2025 and Shasta's September 2026 (1,097 and 878). Siskiyou's August 2025 and
  February 2026 rows repeat the month before's renewal counts, and 63 and 65 of its 68 cells. Fresno's
  November 2025 row repeats October's in all but seven cells (Cells 1, 2, 11, 12, 15, and 16, each 3
  higher, and Cell 63), so it does not show the fall in applications the CF 296 prints
  for November (4,616 after 7,227).
- **Items printed wrong in rows that are otherwise right.** Found by language models reading
  the workbooks without the parser's output, and by a scan of the CF 256 and CF 296 county months for the
  same patterns (decided 2026-12-22). It is not a full list; the figures below that look wrong and are kept are others. The wrong items are null with `source_defect` in the county's row and in the month's
  Statewide row, which CDSS sums from the counties; every other item of both rows is kept. A named item
  that prints another value stops the parse. In the CF 256 (`CF256_DEFECT_DOLLARS`), where the wrong
  dollars also carry `partial_month`:

  | County, month | Printed | Months before and after |
  |---|---|---|
  | Tulare, July 2024 | $1,438,010 of state-funded dollars (Item 10b), and $26,067,433 in all (Item 10) | $141,469 and $146,393 |
  | Marin, October 2024 | $944,500 of state-funded dollars, and $4,121,437 in all | $88,805 and $90,797 |
  | Plumas, August 2024 | $43,067 of federal dollars (Item 10a), and $44,659 in all | $394,990 and $403,067; the dashboard has $368,591, and $1,057 of state-funded dollars where the row has September's $1,592 (Item 10b), so all three are null |

  In the CF 296 (`DEFECT_CELLS`):

  | County, month | Printed | Evidence |
  |---|---|---|
  | Siskiyou, December 2022 | 88,576 federal persons (Item 6.a.1) | 8,545 in November and 8,473 in January; the dashboard has 8,559 persons |
  | Santa Barbara, August 2025 | 34,340 federal persons | Its federal cases, 34,197 and 143 federal/state; the CF 256 has 54,664 federal persons |
  | Yolo, February 2026 | 21,668 federal persons | 27,274 in January and 27,384 in March; the CF 256 has 27,247 |
  | San Diego, May 2026 | 188 recertifications continued (Item 9.a), 376 in all (Item 9) | Every column of 9.a repeats 9.b, those found ineligible; 7,420 continued in April and 6,828 in June. Item 9.b and the 1,286 continued late are kept |
  | San Diego, July 2023 | 105 cases brought forward (Item 4), 210,748 other approvals (Item 5.e), 219,789 added (Item 5) | June ended with 210,192, which is in 5.e. Items 6 to 8 are kept |
  | Madera, January 2023 | 11,090 applications received (Item 1) | 885 in December and 1,002 in February; 1,002 disposed of and 506 online in the month, which are kept |
  | Imperial, July 2026 | 371 denied as ineligible (2.b.1), 104 for procedure (2.b.2), 267 late (2.b.3), 6 withdrawn (2.c) | One item down, below; 82, 214, 1 and 87 in June |
  | Siskiyou, May 2025 | 72, 22 and 50 denied | One item down; 23, 62 and 0 in April |
  | Del Norte, September 2023 | 45, 17 and 28 denied | One item down; 18, 38 and 0 in August |
  | Tehama, October 2021 | 218, 29 and 189 denied | One item down; 32, 185 and 0 in November |

  In the last four, all the denials are on the line for ineligibility, the ineligible ones on the line for
  procedure and the procedural ones on the line for denials over 30 days, so 2.b.1 is the sum of 2.b.2 and
  2.b.3, in each assistance column where the columns are printed. Item 2.b counts the ineligible ones twice and Item 2 with it, so both
  are null as well (Imperial's 475 denied is about 371). Imperial's withdrawals moved too; the other three
  rows' are at their usual size and are kept. In those three, the applications the form counts by speed of
  service (Item 3, the same as Item 2 in most rows of the 2016-07 form) equal those approved, the denials on
  line 2.b.1 and those withdrawn: 510 for Tehama, 260 for Siskiyou and, with 8 withdrawn (suppressed, from Item 2), 162 for Del
  Norte. The dashboard prints the right procedural denials for Tehama, 189, and repeats the wrong ones for the
  other three, with the wrong total where it prints one (Siskiyou and Imperial). Mono's rows of February and March 2023 and September 2024 meet the same sum (7 = 6 + 1,
  10 = 8 + 2, 7 = 5 + 2), but at that size it may be chance, and they are kept.

  Nine more rows count some denials twice. In each, Item 2.b.1 holds all the denials and Item 2.b adds 2.b.2
  to it again, so Items 2.b and 2 are too high by 2.b.2, and the Statewide row with them. Item 3 equals those
  approved, 2.b.1 and those withdrawn exactly in all nine (Siskiyou's April 2022 with 8 withdrawn, a suppressed
  figure), and the Statewide row's Items 2 and 3 of February and June 2025 differ by exactly Siskiyou's 95 and 51.
  Items 2, 2.b and 2.b.1 are null. In seven rows 2.b.2 is the procedural denials, at the county's usual size, and is
  kept. In Tuolumne's and Stanislaus's rows of 2022 it is the ineligible ones, one item down as above: 48, where the
  months beside it have 86 and 84 procedural denials, and 568, where they have 1,345 and 1,237. It is null in those two.
  The late denials (2.b.3) are at their usual size and are kept.

  | County, month | Item 2 | Item 3 | 2.b.1 | 2.b.2 | 2.b.1 the months before and after |
  |---|---|---|---|---|---|
  | Siskiyou, April 2022 | 399 | 323 | 112 | 76 | 30 and 29 |
  | Colusa, August 2022 | 166 | 134 | 41 | 32 | 11 and 9 |
  | Shasta, August 2022 | 2,401 | 1,757 | 808 | 644 | 152 and 786 (September looks wrong too, below) |
  | Tuolumne, September 2022 | 421 | 373 | 146 | 48 | 44 and 57 |
  | Madera, November 2022 | 1,244 | 1,057 | 330 | 187 | 144 and 138 |
  | Stanislaus, November 2022 | 4,302 | 3,734 | 1,607 | 568 | 692 and 503 |
  | Stanislaus, December 2023 | 3,795 | 3,080 | 1,213 | 715 | 540 and 568 |
  | Siskiyou, February 2025 | 407 | 312 | 112 | 95 | 21 and 26 |
  | Siskiyou, June 2025 | 308 | 257 | 85 | 51 | 72 (May, above) and 7 |

  On the page, only the denials line of the applications panel, for July 2026, is lost to all of these.
- **Other figures look wrong and are kept, unflagged.** CF 18 Merced June
  2025 prints 1,957 SAR 7 late submissions found eligible (Item 6; 1,786 of
  them in 6a), against about 400 in other months, and its SAR 7 outcomes then
  exceed the 2,112 due by 1,205. In every other county-month the outcomes are
  at most the households due, and Item 6 is 6a plus 6b in every one. CF 296
  Shasta September 2022 prints 786 denied as ineligible (Item 2.b.1) against 173 in October, which would be all
  its denials if 200 were for ineligibility and 586, as printed, for procedure. But Item 3 (2,011) equals neither
  Item 2 (2,237) nor the 1,651 that reading gives, so the row does not say what is wrong with it.
  Seven more rows print denials that look wrong with nothing in the row to confirm how: Madera October 2021
  (361 ineligible and 252 procedural, against 116 and 259 in September; Item 2 is 245 above Item 3), Fresno May 2022
  (2,824 and 0, against 892 and 1,840 in April), Fresno August 2023 (2,075 and 1,179, against 869 and 1,965 in July),
  Glenn November 2022 (56 and 16, against 15 and 51 in October; Item 2 is 11 above Item 3), Del Norte April 2025
  (101 and 44, against 29 and 50 in March; Item 2 is 90 above Item 3), and
  Siskiyou October 2025 (73 and 59) and January 2026 (57 and 46), each against 10 to 17 and 42 to 69 in the months around
  them. The last two look like rows that count denials twice, but Item 3 on the form of July 2025 counts other applications
  and cannot confirm it.
- **Files that refuse, and why.** CF 296 FY 2016-17 to FY 2019-20 keep their
  data in a `FinalData` sheet of another shape. CF 18 FY 2020-21's Release
  Summary lists February to May 2021 while the data run to June; FY 2021-22's
  comment for one month reads "Not reporting: San Luis Obispo Under review:
  Alameda"; FY 2022-23's `Report Month` column says 2020 in rows dated 2022;
  FY 2023-24 has Tulare blank in November 2023 without naming it. Every one of
  them ends before July 2024.
- **Dashboard check.** Of 5,018 county-month counts both sources print (5,030, of which 27 differed, before the
  denials of Siskiyou's February, May and June 2025 and Imperial's July 2026 and the state's were nulled; May
  2024 to September 2026, files of 2026-12-03), 26 differ: the Statewide row in
  July and August 2024, January, February, June, August, September and December
  2025, Contra Costa (code 07) in December 2025, and Fresno (code 10) in August
  and September 2025. Fresno's two months and their Statewide rows are new:
  the CF 296 archived 2026-12-03 has one more disposed application and one
  more denial for Fresno in each than the copy of 2026-10-16, and the
  dashboard has the earlier figures. The county rows agree everywhere else.
  `parse ca` prints the first ten. (On the files of October 2026 it was 19 of
  4,676, and this note named the December 2025 county as Butte; the unit was
  `ca:07`, Contra Costa.)
- **Two renames by CDSS, seen 2026-12-03.** The CF 256 workbook's data sheet
  is `Data_External` from the release of 2026-11-04 (it was `Data_Internal`);
  its six header rows and all 1,593 earlier data rows are unchanged, and the
  parser reads whichever of the two names the workbook has, refusing a
  workbook with both or neither. The rolling CF 296 workbook is "CF296 July
  2025 and Ongoing.xlsx" (it was "CF 296 July 2025 and Ongoing.xlsx", with a
  space), at a new address, so the archive holds it under both names; `parse
  ca` treats names that differ only in spacing or case as one workbook and
  reads the newest.

#### Fixtures

`tests/fixtures/ca/CF256_2025-07_2026-09.xlsx` (the CF 256 of 2026-12-03, sheet
`Data_External`, July 2025 and September 2026),
`tests/fixtures/ca/CF296_2025-07_2026-07.xlsx` (the rolling file, July 2025 and
July 2026), `CF296FY24-25_2024-09_2025-06.xlsx` (September 2024 with the Alameda
gap and the `#REF!` cells, and June 2025) and
`CF18FY25-26_2025-07_2026-01_2026-05.xlsx` (July 2025, January 2026 with San
Joaquin absent, Tehama's −1 and Madera's and Mariposa's copies, May 2026 with Monterey's `BLANK`) and
`CF18FY25-26_2025-10_2025-12_2026-06.xlsx` (the months of Alpine's copy of
Amador, Merced's December and Contra Costa's June) and
`CF18FY25-26_2026-03.xlsx` (March 2026, Sacramento's copy of Ventura) and
`CF18FY26-27_2026-07_2026-09.xlsx` (July to September 2026, Contra Costa's two and Glenn's zeros), each the
archived workbook's Release Summary and data sheet cut to those months, and
`CF256_2025-06_2025-07.xlsx` (the CF 256 of 2026-12-03, June and July 2025, Tehama's
copy), `CF256_2025-04_2026-04.xlsx` (the same CF 256, April 2025 and April 2026,
Solano's copy), `CF256_2025-10_2025-11.xlsx` (the same CF 256, October and November 2025,
Tulare's copy), `CF256_2024-07_2024-10.xlsx` (the same CF 256, July and October 2024, Tulare's and
Marin's state-funded dollars), `CF256_2024-08.xlsx` (the same CF 256, August 2024, Plumas's
dollars), `CF296_2025-08_2026-02_2026-05_2026-07.xlsx` (the rolling CF 296 of
2026-12-03, the months of its four wrong items), `CF296FY21-22_2021-10.xlsx`, `CF296FY21-22_2022-04.xlsx`,
`CF296FY22-23_2022-12.xlsx`, `CF296FY22-23_2022-08_2022-09_2022-11_2023-01.xlsx`,
`CF296FY23-24_2023-07_2023-09.xlsx`, `CF296FY23-24_2023-12.xlsx`, `CF296FY24-25_2025-02.xlsx` and
`CF296FY24-25_2025-05.xlsx` (the months of the others, but for June 2025, above), `CF18FY24-25_2025-03.xlsx` (March 2025, Sacramento's copy of
Ventura), `CF18FY24-25_2025-01.xlsx` (January 2025, Fresno's copy) and
`CF296FY20-21_2020-12.xlsx` (December 2020, Plumas's copy), with a
`.json` beside it naming the archive, its hash and the trim. The tests assert
cells read from the workbook, not parser output.

### On the page

California's applications page (`/state/ca/flows/`, linked from the state page) draws four
statewide panels from these files (`src/snap_panel/site/mechanism.py`; `docs/site/design.md`,
*Applications and closures*):

| Panel | Source | Measures |
|---|---|---|
| Applications | CF 296 Part A | `applications`, `applications_approved`, `denials`, with `denials_procedural`; the approval rate is approved over approved plus denied, and the procedural share is procedural denials over denials |
| Cases opened and closed | CF 296 Part C | `cases_added` and `closures`, and their difference. Drawn from July 2025, because Alameda did not report the months before it. Both count CFAP cases and carry `includes_state_funded` |
| Renewals | CF 18 | Of the SAR 7s and RRRs due in a month, the share with nothing submitted (due minus every submission) and, of those submitted, the share found ineligible. Dated by the month the reports fell due by the form's rule, March 2024 to May 2026 (the last drawn is January 2026's), with all four months of outcomes counted; in about half the counties the rows run a month later (*The CF 18's month by county*) |
| Timeliness | CF 296 Parts A and B | Applications approved less those the county caused to take over 30 days, over applications approved; and applications found entitled to expedited service whose benefits were issued in 1 to 3 days, over those found entitled. The two rates CDSS's dashboard prints, computed from the cells (*CF 296: applications, denials and timeliness*; decided 2026-12-04). Drawn from July 2025 |

A month in which a county did not report is not drawn, and the panel names the county.
