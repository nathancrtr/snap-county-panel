# Texas (tx) — source verification

Checked 2026-10-03 UTC (evening of 2026-10-02 US).

## In brief

Texas (45 months, 2023-01 to 2025-08 from Wayback workbooks and 2025-09 to 2026-09 from the
dashboard: the current month by URL each week, the eleven back months exported through the
dashboard UI on 2026-10-23 as County_Table crosstabs and archived by `import tx`) counts
cases and individuals eligible at month end, flagged `month_end_count`, and runs 0.5 to 5%
above FNA on persons and households, 2 to 4% in most months (eight months under 2%, January
2023 the lowest at 1.005; July 2025: 3,521,957 persons against FNA 3,446,051, 1.022; June
2026 1.040; the state note gives the same range). The ratio runs straight through
September 2025, the first dashboard month (1.023 in August, 1.028 in September), and no
county shifts there, so nothing shows the count changing with the source and the month is not a
`series_break` (decided 2026-12-01, issue #15; it was one until then; *The September 2025
change of source*, below). Benefits run below FNA and far below in January and February 2023, because HHSC
excludes supplemental issuance, by a footnote its workbooks print from May 2025, and FNA's figure holds the emergency allotments that ended
that February. July 2023 persons and July 2024 benefits are FNA-side outliers; the first is
35 county rows cut short in FNA's own file (*Reconciliation against FNA*, below). `tx:call-
centers` is a unit with no county. The
two dashboard shapes (URL CSV, UI crosstab) give identical numbers for September 2026.

**What the counts include** (read 2026-12-24 in every archived county workbook). Each of
the 32 workbooks the panel reads, January 2023 to August 2025, prints two notes under its
table: "Counts include cases with $0 authorized benefits." and "Eligible Individual =
individual determined eligible for SNAP. Counts include all eligible individuals,
regardless of receipt of benefit." To April 2025 the first follows "Case = designated group
of people determined eligible to receive the SNAP benefit (can be more than one person)."
So a case or a person in Texas's count need not have received a benefit that month, which
the panel's definitions of `households` and `persons` ("receiving SNAP in the month") do
not say. The workbooks do not give the number of such cases. The dashboard files read from
September 2025 carry no notes; the dashboard's title names the count in the workbooks'
words (*The September 2025 change of source*, below), and no county's count steps there.
The dictionary's entry for `month_end_count`, which every Texas row carries and the notes
page prints for Texas, says this from 2026-12-24.

## 1. Index and file discovery

- Landing page: https://www.hhs.texas.gov/about/records-statistics/data-statistics/supplemental-nutritional-assistance-program-snap-statistics . It has two series:
  - Monthly Excel files "SNAP Cases and Eligible Individuals by County", January 2022 to August 2025, at `https://www.hhs.texas.gov/sites/default/files/documents/snap-cases-eligible-ind-by-county-<mon>-<yyyy>.xls` (`.xlsx` for July 2025; June 2025 is misnamed `snap-cases-eligible-ind-by%3Dcounty-june-2025.xls`). July 2025: https://www.hhs.texas.gov/sites/default/files/documents/snap-cases-eligible-ind-by-county-july-2025.xlsx . Retention note on the page: "In accordance with our retention policy, reports from the current year and two previous years are posted."
  - From September 2025 a Tableau Server dashboard: "For statewide and county level SNAP data, beginning September 2025, please visit our interactive dashboard using the link below." → https://pmas-tableau-iamo.hhs.state.tx.us/#/site/PMD/views/SNAP_Web_Report/Instructions?:iid=1 , listed as "Monthly SNAP Cases and Eligible Individuals Statewide and County (Interactive Dashboard) (September 2025 – Current)". Sheets: `Instructions`, `County_SNAP`, `State_SNAP`.
- Machine route: `https://pmas-tableau-iamo.hhs.state.tx.us/t/PMD/views/SNAP_Web_Report/County_SNAP.csv` returns the County_SNAP sheet as CSV (200, text/csv, 113,518 bytes) with curl and the project agent, but only for the dashboard's default month (the latest). URL filter parameters (`Month=…`, the full field name URL-encoded, comma lists) were ignored in three attempts; other months need the UI's Download → Crosstab or a Tableau session.

## 2. Format

Files: XLS/XLSX through August 2025 (not inspected: see §6). Dashboard: Tableau with CSV export (long format), and in-UI Crosstab/Excel, Image, PDF, PowerPoint downloads per the Instructions sheet.

## 3. Geography

The CSV has 256 `County` values: the 254 Texas counties (upper case, e.g. `DE WITT`, `JIM HOGG`), `CALL CENTER` (cases not assigned to a county: 1,459 cases, 3,250 individuals in August 2026) and `All` (the statewide total; 1,329,745 cases, which equals the sum of the 254 counties plus CALL CENTER).

## 4. Measures

Dashboard title: "MONTH-END SNAP FOOD BENEFITS CASES and ELIGIBLE INDIVIDUALS by County". Measure Names (verbatim, note trailing spaces): `Number of Cases`, `Number of Eligible Individuals`, `Individuals: Age <5`, `Individuals: Age 5-17  `, `Individuals: Age 18-59  `, `Individuals: Age 60-64  `, `Individuals: Age 65+  `, `Total SNAP Payments `, `Average Payment/Case`. Units: cases (households), persons, USD. "Month-end" means a point-in-time count rather than anyone-served-in-month. Statewide August 2026: 2,832,758 eligible individuals, $475,002,087.

## 5. Months

- Files: January 2022 – August 2025 (36 months listed; the three-year retention window will drop 2022 next year).
- Dashboard month filter (seen in the browser): September 2025, October 2025, November 2025, December 2025, January 2026, February 2026, March 2026, April 2026, May 2026, June 2026, July 2026, August 2026. So 2026 months exist through August 2026. August 2025 was the end of the file series only.
- July 2025: exists as a file but could not be retrieved (403, §6).

## 6. Hazards

- hhs.texas.gov returns Akamai "Access Denied" 403 to curl for the landing page and for every file, with the project agent, a Chrome user agent, and full browser headers. WebFetch reads the HTML page but cannot download the xls files. A real browser can; the fetch pipeline cannot. The Tableau host does not block curl.
- Series break at September 2025: file format → dashboard, with the file series containing the July 2025 baseline and the dashboard containing every 2026 month. The two must be reconciled (same "month-end" definition? unconfirmed). (Checked 2026-12-01: no county's count jumps between the two, and the break is no longer flagged; *The September 2025 change of source*, below.)
- Retention policy deletes older files; archive 2022–2025 files soon by hand.
- CSV values are strings with thousands separators ("35,130") and `Average Payment/Case` is a float string; measure names carry trailing spaces.
- `All` and `CALL CENTER` rows must be excluded from county sums; `CALL CENTER` cannot be allocated.
- Only the default (latest) month is reachable by URL; the dashboard replaces it monthly, so the panel needs a monthly pull or a one-time UI export of the back months.
- **Suppression:** none. No workbook or export mentions withheld counts, and counts of 1 are printed in cases, persons and every age group (King County prints 1 case in May 2023 and 1 person in April 2026), as are zeros. The rows sum to the statewide row for cases and persons in every month. Checked 2026-12-24 by searching the text of every archived file for wording about withheld counts, and by the smallest figures printed.

## 7. Download check

`County_SNAP.csv` (August 2026) via curl with the project agent. Header verbatim: `County,Measure Names,"Month, Year of Fiscal Month (Months)",Measure Values`. 2,304 rows = 256 units × 9 measures, e.g. `ANDERSON,Number of Cases,August 2026,"2,985"` and `TRAVIS,Number of Eligible Individuals,August 2026,"67,835"`. `State_SNAP.csv` returned 4 bytes (empty). The 2025 xlsx files could not be downloaded (403), so their layout is unverified; the Instructions sheet's screenshot of the dashboard shows the same columns (Month, Year of Fiscal Month; County; Number of Cases; Number of Eligible Individuals; Individuals by age band; Total SNAP Payments; Average Payment/Case).

## Parser brief

1. Monthly: curl `County_SNAP.csv`, archive, parse long format; month from the third column; strip commas; drop `All` after checking it equals county + CALL CENTER sums.
2. Measures: `households` (Number of Cases), `persons` (Number of Eligible Individuals), `benefits_usd` (Total SNAP Payments), age bands as extra measures; store `CALL CENTER` as a unit with county_fips null.
3. Back months September 2025 – July 2026: one-time export through the dashboard UI (Download → Crosstab per month) by hand, archived with the fetch date; or a Tableau session script if the UI export is too slow.
4. Pre-September 2025 (incl. July 2025): download the xls files in a browser by hand into `data/raw/tx/`, then write a second parser once their layout is seen; `xlrd` is needed for `.xls`.
5. No `series_break` at 2025-09 (*The September 2025 change of source*, below); check September 2025 from both sources if the file series is ever extended.

## Archived, 2026-10-03

The workbooks did not need a browser after all: Wayback holds all 36
monthly county files from August 2022 to August 2025 (July 2025 as
`.xlsx`) plus four captures of the statewide workbook.
`snap-panel fetch tx --wayback` archived them under
`data/raw/tx/<capture-date>/`. `snap-panel fetch tx` archives the
dashboard's latest-month CSV (August 2026 on this date). The July 2025
workbook's title reads "... by COUNTY - July 2025 Benefit Month".

## Pipeline notes (2026-10-13)

Modules: `parse/tx.py`, `crosswalk/tx.py`, `commands/tx.py` (parse and
import added; fetch unchanged), `fetch/tx.py` (import rules). Tests in
`tests/test_tx.py` against four archived files under `tests/fixtures/tx/`:
the August 2025 and July 2025 workbooks, the November 2022 capture, and the
September 2026 dashboard CSV.

**Coverage.** 34 months at first: 2023-01 to 2025-08 from the Wayback
workbooks and 2026-08 and 2026-09 from the dashboard CSV (fetched
2026-10-03 and 2026-10-13). September 2025 to July 2026, eleven dashboard
months, were not archived: the CSV URL serves only the dashboard's current
month and ignores a month filter (tried again 2026-10-13). They were
exported through the dashboard UI on 2026-10-23 (next section), so the
series is 45 months, 2023-01 to 2026-09. `parse tx` reads every distinct
archived file and keeps, for each month, the file with the newest vintage,
and prints the months whose archived files disagree.

**Units.** `tx:<fips>` for the 254 counties; `tx:call-centers` (workbooks
"Call Centers", dashboard "CALL CENTER"; about 3,250 persons a month, no
county); `tx:state-office` (zero in every workbook month; the dashboard
has no such row, so its months carry null `not_reported` rows, keeping the
grid complete); `tx:state` ("State Total", dashboard "All", `state_total`). Names
are matched after dropping case and non-letters, so "De Witt", "DE WITT"
and Census's "DeWitt" are one county. Measures: `households` (Number of
Cases), `persons` (Number of Eligible Individuals), `persons_age_lt5`,
`persons_age_5_17`, `persons_age_18_59`, `persons_age_60_64`,
`persons_age_65p`, `benefits_usd` (Total SNAP Payments); the average is
dropped. Every row carries `month_end_count` (HHSC counts cases and
individuals eligible at month end; FNA counts participation during the
month). 2025-09, the first dashboard month, carried `series_break` until
2026-12-01 and carries nothing now (*The September 2025 change of source*).

**Corrections to §1 to §7.** The workbooks were not inspected before (§2);
they are: one sheet, title row, header on row 2 (to early 2025) or row 3
(from May 2025), 254 county rows plus Call Centers, State Office and State
Total, then footnotes; a footnote marker is a digit glued to a name
("Matagorda1", "State Total1"), stripped. Files to 2024 are .xls; July 2025
is a strict-conformance .xlsx that openpyxl opens with no sheets, read from
its XML (one `#DIV/0!` in the average column). The November 2022 capture
(`...-nov-2022.xls`, captured 2023-07-27) is titled "November 2023 Benefit
Month"; its State Total of 3,638,915 persons sits between October and
December 2022, so `TITLE_TYPOS` keys it by hash to 2022-11 and the parser
otherwise refuses a title that disagrees with the file name. Benefits in the
State Total carry cents while rows are rounded, so the component check
allows a dollar per row (August 2023 is $1 off); counts must sum exactly.
They do in every month of the window (August 2022, outside it, does not).

**Reconciliation against FNA** (`build`, 2023-01 to 2025-08; 2026-08 and
2026-09 `fns_missing`): 49 `fns_gap`, 10 `fns_benefits_diverge`. HHSC
persons and households run above FNA in every month, 1.005 in January 2023
rising to 1.02 to 1.05 from April 2023 on (July 2025: 3,521,957 persons
against FNA 3,446,051, 1.022; 1,613,772 households against 1,579,527,
1.022), which fits a month-end count of everyone eligible against
participation during the month. July 2023 is 1.12: FNA's figure dips to
2,988,630 between 3,241,755 and 3,283,526 while HHSC's is smooth. The dip is in
FNA's county rows (checked 2026-12-24). Its county file for the month
(FNS-388A) sums to exactly the state total, 2,988,630 persons and 1,355,604
households, and 35 of its rows, Tarrant and the 34 from Taylor to Zavala, are
cut short: they print 244,218 persons where HHSC counts 520,472
(`DEFECT_CELLS` in `parse/fns_county_biannual.py`). That shortfall of 276,254 is
the size of the dip. FNA's dollars for the state do not dip. Benefits
run *below* FNA: 0.92 to 1.00 in ordinary months, and 0.63 in January and
February 2023, when FNA's figure is about $967 million against HHSC's $614
million and falls to $602 million in March 2023. HHSC's footnote says Total
SNAP Payments excludes supplemental and retroactive issuance. Among the archived
workbooks it is printed from May 2025 on; the earlier ones do not define the
total, so reading 2023 and 2024 by it is an inference. The February
to March 2023 step in FNA's series is the size and timing of the end of
emergency allotments (see `docs/notes/ny-benefits-gap.md`). July 2024 is
0.69 (FNA $834 million against $573 million, persons ordinary): an FNA-side
jump, unexplained. Hurricane Beryl made landfall on July 8, 2024, and FNA approved
mass replacement of benefits lost to the power outages for 18 counties on
July 12, Harris among them, and for Fort Bend and Washington Counties on
July 23 (https://www.fna.usda.gov/disaster/texas, read 2026-12-24). If HHSC's
total left out supplemental issuance then, as its later footnote says, replacements
could be in FNA's figure and not in the state's. FNA's county file for the month
fits this in part: in those 20 counties its dollars are 1.64 times HHSC's, against
1.09 in the other 234, and 1.02 to 1.06 in the same 20 in the files for January
2024, January 2025 and July 2025. That is $101 million of the $261 million between
the two state totals. Another $125 million is in FNA's state total and in none of
its county rows, which nothing here explains. The cause is unconfirmed.

**Open questions.** What FNA's July 2024 benefits hold, above all the
$125 million in no county row. (The eleven dashboard months, and whether the
dashboard's count is the workbooks', are answered in the next section.)

## Dashboard export, 2026-10-23

The eleven back months were exported from the dashboard's `County_SNAP`
view in a Chrome session, one month at a time: Month filter (a checkbox
list of every month from September 2025 to the current month, September
2026 on this date), Apply, then Download > Crosstab > sheet `County_Table`
> CSV. September 2026 was exported the same way as a check against the URL
CSV of 2026-10-13. The twelve files went through `snap-panel import tx`
into `data/raw/tx/2026-10-23/`, logged against the view URL with agent
`import`. The Download menu's `Data` item is disabled on this view.

**Shape.** The UI's download is not the URL's. `County_Table.csv` (Tableau
names it after the sheet) is UTF-16 with a byte-order mark, tab-separated
and wide: `Month, Year of Fiscal Month (Months) | County | Number of Cases
| Number of Eligible Individuals | Individuals: Age <5 | Age 5-17 | Age
18-59 | Age 60-64 | Age 65+ | Total SNAP Payments | Average Payment/Case`
(the same trailing spaces as the URL's measure names), one row per unit:
254 counties, `CALL CENTER` and `Total` (the URL CSV's `All`). Counts carry
thousands separators and payments a dollar sign. `parse/tx.py` reads both
shapes into the same rows (`parse_crosstab_csv`, `parse_dashboard_csv`),
`fetch/tx.py`'s import rules accept either and name the copy
`County_Table_<YYYY-MM>.csv` or `County_SNAP_<YYYY-MM>.csv` by content,
refusing a file whose name says one shape and whose content is the other.
September 2026 from both shapes agrees in all 2,048 cells
(`tests/test_tx.py`). The crosstab fixture is September 2025.

**The months.** Every file has 256 units and sums to its Total exactly on
counts and within a dollar per row on payments (no `component_mismatch`).
September 2025 carried `series_break`, and the panel `after_series_break`
from it on, until 2026-12-01. Statewide persons: 3,552,204 in September 2025, 3,415,110 in
November, 2,924,703 in June 2026, 2,814,639 in September 2026; the fall
from the July 2025 workbook (3,521,957) to June 2026 is 17.0% on HHSC's
count and 18.4% on FNA's.

**Reconciliation against FNA**, September 2025 to June 2026 (FNA has no
Texas month after June 2026 on this date, so July to September 2026 are
`fns_missing`): persons 1.028, 1.029, 1.014, 1.030, 1.023, 1.028, 1.023,
1.027, 1.032, 1.040 and households 1.028, 1.030, 1.014, 1.027, 1.022,
1.028, 1.022, 1.027, 1.030, 1.035, so `fns_gap` on every month but November
2025, the shutdown month, when FNA's figure sits closer to HHSC's. The
ratio runs straight through the change of source (persons 1.023 in August 2025, 1.028
in September), which answers the open question: the dashboard counts what
the workbooks counted. Benefits run 0.977 to 1.008 of FNA, no
`fns_benefits_diverge`. The series now has 67 `fns_gap` and 10
`fns_benefits_diverge` month-measures.

FNA's vintage of 2026-10-23 adds July 2026: persons 1.039 (2,870,135
against 2,762,213), households 1.034 (1,349,741 against 1,305,124), both
`fns_gap`, and benefits 0.964 ($481,043,472 against $498,972,370), the
lowest dashboard month but inside the guard. August and September 2026 are
`fns_missing`. The series has 69 `fns_gap` and 10 `fns_benefits_diverge`
month-measures.

Rechecked 2026-12-04 (FNA's file of 2026-12-03, where August 2026 is FNA's
initial figure): August 2026 is persons 1.040 (2,832,758 against
2,724,902), households 1.034 (1,329,745 against 1,285,510), both `fns_gap`,
and benefits 0.964 ($475,002,087 against $492,799,169), inside the guard.
September and October 2026 are `fns_missing`. The series has 71 `fns_gap`
and 10 `fns_benefits_diverge` month-measures.

Rechecked 2026-12-21 (FNA's file of 2026-12-22 UTC): September 2026 is persons
1.042 and households 1.036 against FNA's initial figures, both `fns_gap`, and
benefits 0.951, just inside the guard and now the lowest dashboard month.
October and November 2026 are `fns_missing`. The series has 73 `fns_gap` and
10 `fns_benefits_diverge` month-measures.

**Still open.** Why Tableau labels the month "Fiscal Month" when the
figures are benefit months. The June 2026 ratio (1.040) is the widest
since February 2024 (1.048, the widest month apart from July 2023) and the widest of the
dashboard months, and July and August (1.039 and 1.040) hold level. Whether
the gap widens as the caseload falls is worth another look when FNA publishes
September 2026.

## The September 2025 change of source (2026-12-01)

HHSC published a workbook a month through August 2025 and a dashboard from September
2025, and the two share no published month, so there is no published month to match. The parser flagged
September 2025 `series_break` on that ground. Issue #15 asked whether any county shifts
between the last workbook month and the first dashboard month. No county's count jumps.

From the panel (`scripts/check_series_continuity.py tx 2025-09`), August to September 2025
against the 32 other pairs of consecutive months since January 2024, for units with 500 or
more at July 2025:

| Measure | State, Aug to Sep 2025 | Units | Spread of their changes (interquartile range) | Its rank among 33 pairs, tightest first | Units far from their own history |
|---|---:|---:|---:|---:|---:|
| Persons | +0.66% | 204 | 1.45 points | 11 | 0 |
| Households | +0.81% | 174 | 1.02 | 7 | 0 |
| Under 5 | +0.42% | 94 | 1.41 | 5 | 0 |
| 5 to 17 | +0.51% | 157 | 1.68 | 9 | 0 |
| 18 to 59 | +0.83% | 163 | 1.56 | 13 | 0 |
| 60 to 64 | +0.44% | 47 | 1.06 | 7 | 0 |
| 65 and over | +0.99% | 83 | 0.77 | 11 | 0 |
| Benefit dollars | +0.47% | 255 | 2.37 | 16 | 0 |

"Far from its own history" is more than five robust standard deviations from the unit's
usual monthly change, net of the state's; no other month has more than two such units. The
ratio of HHSC's persons to FNA's steps by +0.0053 into September (1.0228 to 1.0281), beside
a median monthly step of 0.0049, and it steps further in 13 of 30 months; households +0.0047
against 0.0054, further in 18 of 30. The ratio's level is the same on both sides: its
median over the 12 months before September 2025 is 1.0267 on persons and 1.0258 on
households, and over the 11 months from it 1.0281 and 1.0276. The 254 counties and the
call centers row are on both sides. The workbooks also print a State Office row, zero in
all 32 workbook months, that the dashboard does not have (`tx:state-office`, null and
`not_reported` from September 2025). The two sources name the count in the same words: the August 2025 workbook is titled "*MONTH END
SNAP FOOD BENEFITS CASES and ELIGIBLE INDIVIDUALS by COUNTY - August 2025 Benefit Month"
and the dashboard "MONTH-END SNAP FOOD BENEFITS CASES and ELIGIBLE INDIVIDUALS by County",
each with the columns `Number of Cases` and `Number of Eligible Individuals`.

So the source changes that month and none of these checks shows the count changing with it, and the
month carries no flag (decided 2026-12-01). What rests on it: Texas's and its counties'
change from July 2025, which compares a workbook month with dashboard months.

What the check can and cannot show. The spread and the count of units far from their own
history find a change that differs from county to county. They read only units with 500
or more at July 2025 (204 of the 256 on persons; the 52 left out hold 0.33 percent of the
state's persons), and a county is "far" only at five times its usual month-to-month
variation, so they show that no county's count jumps, which is less than showing that none
moved. A change that moved every county by the same proportion would show only in the
ratio to FNA, whose level differs by 0.14 percent on persons and 0.18 on households across
the month, so a lasting shift of that kind would have to be smaller than about two tenths
of a percent. The state rose 0.66 percent that month, after 0.20 in August and before a
fall of 0.76 in October, and 2.94 in the same month of 2024. A workbook for September
2025, if HHSC ever posts one, would settle it.
