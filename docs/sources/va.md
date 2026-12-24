# Virginia (va) — source verification

Checked 2026-10-29 UTC.

The Virginia Department of Social Services (VDSS) publishes a SNAP
Participation Report every month: one Excel workbook with households,
persons and issuance for each of Virginia's localities (counties and
independent cities). The live page holds about three years, January 2024 to
July 2026 on 2026-10-29. The Wayback Machine holds the old site's copies of
every month of 2023. The inventory row said "State site archived; open data
ends 2021" until today. That described the old `geninfo/reports` address,
which now redirects. Status: `confirmed`. The panel series runs from January
2023 and covers the July 2025 baseline.

**Correction, 2026-10-29.** The first version of this note said
Amelia County had no row in November and December 2025, and its parser brief
proposed deriving Amelia from the Central subtotal. That was wrong. The
checking script took the fourth row of every sheet as the header. In those two
months the sheet has no "For the Month of" line, so the header is the third
row, and the script dropped Amelia, the first data row. Amelia is printed in
both months (798 households and 1,520 persons in November), and every
locality, subtotal and Statewide figure agrees. The one real defect of those
months, the Statewide NPA issuance cell, stands (§6). Nothing is derived.

## In brief

Virginia (VDSS monthly locality workbooks, added 2026-10-29, 47 months, 2023-01 to 2026-11:
2024 on from the live page, which keeps about three years, and 2023 from the old site's
Wayback captures, `fetch va --wayback`) runs above FNA by 4.9 to 10.1% on persons and 4.7
to 9.0% on households in every month to May 2026 but two (July 2025: 863,138 persons
against FNA 816,587, 1.057), and those months carry `fns_gap`. The two are November 2025, a
one-month FNA spike (persons 0.990), and January 2026, below. June and July 2026 equal the state's count within 0.2%.
They were FNA's preliminary and initial months in its file of 2026-10-23; in the file of
2026-12-03 those marks are on July and August, and June's figure (750,364 persons) is
unchanged and unmarked. So June and July are still FNA's first figures, and whether its
revisions are what bring Virginia down 5 to 10% waits on FNA revising them. August 2026
does not fit that reading: the state's count is already 2.1% above FNA's first figure
(`fns_gap`), and so is September's (persons and households 1.021). FNA has printed January
2026 three ways: 715,674 persons and 373,508 households in its files of 2026-10-02 and
2026-10-23; December 2025's 721,486 and 376,387 in that of 2026-12-03; and 780,193 and
419,608 in that of 2026-12-22, which the panel reads. January's dollars are the same in all
four. Virginia's own count is 777,246 persons and 402,136 households, so the state is 0.4%
below FNA on persons and 4.2% below on households (`fns_gap`), where the earlier figures put
it 7 to 9% above. FNA's other months to May 2026 have not moved, so this revision does not
say whether they will. `CORRECTED_REPEATS` in the parser keeps the record of the repeat. Benefits run 0.991 (September 2026) to 1.061
except two FNA-side dips (May 2023 1.638, `fns_benefits_diverge`; April 2024 1.214) and
August 2026, which is the state's: that month's workbook (run date 09/02/2026, one copy
archived, 2026-11-16) prints issuance at 2.2 to 3.6 times July's in every locality,
$356,289,434 statewide against $122,733,373 in July and $119,557,136 in September, beside
ordinary households and persons; FNA's initial figure is $120,500,716, which put the month
at 2.957 when it arrived on 2026-12-03. Nothing from VDSS explains the figures. The month's
`benefits_usd` is null with `source_defect` in every locality and Statewide (decided
2026-12-03); the parser names the month by the Statewide total it prints
(`ISSUANCE_DEFECT`), so a corrected reissue stops the parse and is taken up on purpose, and
it raises on any other month above twice or below half the one before. The
cause of the persons gap is unconfirmed. The 132 localities sum to Statewide (`va:state`) in
every month. Salem city has no row and is inside Roanoke County (`va:161`, a combined unit,
members in `crosswalk/va.py`). November and December 2025 have no month line, and their
Statewide NPA issuance cell is $100,000,000 short; both are named in `parse/va.py`.

## 1. Index and file discovery

- Page: https://www.dss.virginia.gov/relief/food-assistance/snap/snap-policy--procedures/snap-participation-reports/
  (200 with the project agent, 47,659 bytes). It is linked from Research and
  Planning's "Reports and Data" page as "Supplemental Nutrition Assistance
  Program (SNAP) Participation Reports".
- It links one `.xls` a month under
  `/media/vdss/benefit-programs/documents/snap/participation-reports/`:
  - `2026/` and `2025/` for the current and previous years;
  - `archived-participation-reports-3yr-only/2024/` for the year before.
  The folder name suggests a three-year limit, and the page holds three
  calendar years (2024 to 2026 now), so a month would stay two to three
  years. No month has been seen to leave it. The page also links a "SNAP
  Participation Reports Archive"
  (https://www.dss.virginia.gov/archives/benefit-programs-archives/), which
  on 2026-12-04 linked 36 workbooks, every month of 2021, 2022 and 2023
  (the 2021 and 2022 files renamed `ARC2026_<name>`).
- File names give the month, spelled inconsistently: `Jan`, `Feb`, `Mar`,
  `Apr`, `May`, `June`, `July`, `Aug`, `Sept`, `Oct`, `Nov`, `Dec`, then
  `_<YYYY>_Participation_Report.xls`. December 2024 has a hyphen,
  `Dec_2024-Participation_Report.xls`.
- **The old site.** Until early 2026 the same workbooks were linked from
  `https://www.dss.virginia.gov/geninfo/reports/financial_assistance/snap_participation.cgi`
  (and `snap_participation_archive.cgi`). The files themselves sat under
  `/files/about/reports/financial_assistance/food_stamps/participation/<year>/`.
  The Wayback Machine's May 2024 capture of the page links every month of
  2021 to April 2024. The old address `fs.cgi`, which Gray et al. (`gray2023-package`) and
  Pukelis (`pukelis2025`) downloaded from (§5), now redirects to `/research-and-planning/`.
- Old-site names: January to March 2023 drop "Participation_"
  (`January_2023_Report.xls`, `Feb_2023_Report.xls`, `Mar_2023_Report.xls`).
  2021 used forms such as `Jan_21.xlsx`, `08_2021.xls` and
  `SNAP_Participation_Report_092021.xls`.
- No CSV or open-data copy was found on the new site.

## 2. Format

One sheet (`Sheet1`), 12 columns. Title rows:
- "SNAP Monthly Participation Report";
- "Run Date:  08/02/2025";
- "For the Month of:  July". The month is usually printed alone. Some
  months add the year ("February 2024").

November and December 2025 have **no "For the Month of" line**, so their
header is the third row, not the fourth (153 and 152 rows against 154).

The header, verbatim with the line breaks as spaces: `REGION / LOCALITY /
FIPS / HOUSEHOLDS  (PA) / HOUSEHOLDS  (NPA) / HOUSEHOLDS  (TOTAL) / PERSONS
(PA) / PERSONS  (NPA) / PERSONS  (TOTAL) / ISSUANCE  (PA) / ISSUANCE  (NPA) /
ISSUANCE  (TOTAL)`.

Then come:
- the locality rows, grouped by region;
- nine "Multi FIPS" rows (§3);
- five region subtotals: Central, Eastern, Northern, Piedmont, Western;
- `Statewide`.

FIPS is text with leading zeros (`'007'`) in every month except November and
December 2025, where it is a number (`7.0`). Issuance carries cents in some
months. The layout is the same in every workbook from January 2023 to July
2026.

## 3. Geography

- **132 locality rows** against Census's 133 Virginia county-equivalents
  (`data/raw/census_county_codes/2026-10-02/national_county2020.txt`). Every
  workbook FIPS is a Census code.
- **Salem city (51775) has no row; Roanoke County carries it.** Two pieces
  of evidence:
  - The Gray et al. workbook (§5, `gray2023-package`) has a `Salem` row in 78 of its 181 months,
    scattered between November 2005 and May 2016. It holds 1 to 5 persons,
    never Salem's caseload (the city has about 25,000 people), and Roanoke
    County shows no jump when the row comes or goes.
  - Roanoke County's department of social services has its office at 220
    East Main Street in Salem. Virginia Navigator's listing
    (virginianavigator.org/node/53572, read 2026-10-29) gives its service
    area as "Roanoke County" and "Salem City".

  VDSS does not say so itself. `va:161` is a combined unit of 51161 and
  51775 with `county_fips` null (`crosswalk/va.py`).
- **Richmond County (159)** is printed "WARSAW AREA -Richmond County" in
  every workbook archived (Warsaw is its county seat). The crosswalk maps that
  one alias to the Census name, and refuses any other.
- **Nine "Multi FIPS" rows** combine localities served by one local
  department, for example `Alleghany/Covington Multi FIPS`,
  `Fairfax County/Fairfax/Falls Church Multi FIPS` and `York/Poquoson Multi
  FIPS`. Each is the sum of its members' own rows: Greensville County 2,067
  + Emporia City 1,781 = 3,848 persons in July 2025, and York County 3,201 +
  Poquoson City 439 = 3,640. They are memo rows, not extra units, and the
  132 locality rows alone sum to Statewide.
- Regions: Central 27, Eastern 25, Northern 28, Piedmont 30, Western 22
  localities.

## 4. Measures

- `HOUSEHOLDS`, `PERSONS` and `ISSUANCE`, each as PA, NPA and TOTAL. PA and NPA
  are presumably public-assistance (TANF) and non-public-assistance cases,
  as in FNA's own split. The workbook does not define them.
- In every workbook from January 2023 to July 2026, to the cent:
  - PA + NPA = TOTAL on every locality and region row;
  - each region subtotal equals the sum of its localities;
  - the localities, and separately the regions, sum to Statewide.
  
  The one exception is Statewide NPA issuance in November and December 2025
  (§6).
- **Against FNA's Virginia series** (`fns_state_monthly`, the vintage
  archived 2026-10-23; the panel's reconciliation, run 2026-10-29):
  - **Revised months:** VDSS persons run 1.049 to 1.101 of FNA, and
    households 1.047 to 1.090, in every month from January 2023 to May 2026
    except November 2025. July 2025: 863,138 persons and 444,114 households
    against FNA's 816,587 and 420,992 (1.057 and 1.055). Every such month
    carries `fns_gap`.
  - **FNA's two flagged months:** June 2026 (`fns_preliminary`) and July
    2026 (`fns_initial`) are within 0.2%: persons 0.998, households 1.000.
    One reading is that FNA's first figures are the state's own count and
    its revisions bring persons down 5 to 10%. No archived FNA file shows
    such a revision. In FNA's file of 2026-10-02, May 2026 was the
    Preliminary month at 704,588 persons and 367,519 households, already
    6.3% and 5.9% below the state's, and it has not changed since. June
    2026 was Initial in that file at the 750,364 persons it still prints.
    Checked 2026-12-22 against the four archived files, for every
    jurisdiction: the first archived count of persons for May to August 2026
    has since changed in one or two of the 51 for each month, upward each
    time, and in none of these months for Virginia. The files show no revision
    that brings persons down, in Virginia or elsewhere (`docs/methods.md`,
    *Checking each state against FNA*). June, July and August were archived at
    their initial figure, so for them the reading fails. May was already
    preliminary, and already below the state's count, in the first file, so a
    cut to May before October 2 would not show.
    Rechecked 2026-12-04 against FNA's file of 2026-12-03: June 2026 is
    unmarked and unchanged, July is Preliminary and unchanged, and August is
    Initial at 736,146 persons and 381,314 households, 2.0% below the
    state's (`fns_gap`). The ranges for January 2023 to May 2026 are
    unchanged. The one Virginia figure that differs between the three
    archived FNA files is January 2026, which rose from 715,674 persons and
    373,508 households to exactly December 2025's 721,486 and 376,387.
  - **November 2025:** persons 0.990. FNA's November figure (834,680) is a
    one-month spike above its October (768,115) and December (721,486).
  - **Issuance:** 0.9995 to 1.061 of FNA benefits in every month except two
    FNA-side dips:
    - May 2023, 1.638: FNA has $89,983,540 against VDSS's $147,381,644. This
      is the one `fns_benefits_diverge`.
    - April 2024, 1.214: FNA has $122,985,949 against $149,286,154.
  - The cause of the persons gap is unconfirmed. Issuance agrees, so the two
    count people differently; neither says how.

## 5. Months

- **Live:** January 2024 to July 2026, 31 workbooks, no gaps. Each is run on
  the 2nd of the following month, except November 2025 (12/24/2025) and
  December 2025 (01/09/2026).
- **2023, from the Wayback Machine** (the old site's captures, archived
  2026-10-29 by `fetch va --wayback`):
  - January to March 2023 were captured 2023-05-09, April 2023-06-22, May
    2023-07-26, and June to December 2024-02-18.
  - The old site's copies of 2024 and 2025 months (captured 2024-02 to
    2026-03) are byte-identical to the live page's copies. So VDSS has not
    revised a month after posting it.
  - The captures run back to 2019 under the same folder. Months before 2023
    are outside the panel's window and were not archived.
- **Earlier, for checking only:**
  - The Gray, Leive, Prager, Pukelis and Zaki (2023) replication package
    (`gray2023-package`, openICPSR 148041, `external_data/raw/monthly_dss_counts/SNAP_Particpation_2005_07_to_2020_07.xls`)
    holds VDSS's cumulative workbook, July 2005 to July 2020, 24,265
    locality-month rows with the same twelve columns plus a Month column.
    It was downloaded from the old address on 2021-06-01.
  - Pukelis, ICPSR 39331 (`pukelis2025`), has Virginia by county from September 2001 to May
    2024 from the same address. Its terms bar redistribution.
  - The package's `exemptions/snap_timelimits.xlsx` is Virginia's
    locality-by-fiscal-year waiver status, FY2007 to FY2017. It is not a
    national history.

## 6. Hazards

- **Rolling window.** The page holds three calendar years. The folder name
  (`archived-participation-reports-3yr-only`) suggests a month leaves it
  after that, though none has been seen to. A month that leaves the page
  stays on VDSS's site: the archive page (section 1) lists 2021 to 2023,
  and its January 2023 workbook is byte-identical to the Wayback capture
  the panel reads (the other 35 were not downloaded). `fetch va` does
  not read the archive page. The weekly job fetches the participation
  page, so each month is archived while it is there.
- **November and December 2025 are a different build** (run late, after the
  shutdown months):
  - There is no "For the Month of" line. The month rests on the file name
    and the run date.
  - FIPS is a number.
  - Statewide `ISSUANCE (NPA)` is exactly $100,000,000 below the sum of the
    localities' NPA issuance, and below TOTAL minus PA, as if the leading
    digit were dropped. November prints $26,506,576.85 for $126,506,576.85,
    and December $20,696,842 for $120,696,842. The localities, the regions
    and Statewide TOTAL agree. The cell feeds no measure.
- **The month line** is the month alone, or the month and year (§2).
- **Multi FIPS rows** must not be added to the localities (§3).
- **Salem** has no row and is inside Roanoke County (§3).
- **Richmond County** is printed under its county seat's name (§3).
- **Suppression:** none found, and none would show. No workbook mentions withheld
  counts, the parser stops on a blank or marked cell, and the localities sum to the
  statewide row for persons and households in every month. The smallest locality is
  Highland County, with 85 households and 148 persons. Checked 2026-12-24 by searching
  the text of every archived file for wording about withheld counts, and by the smallest
  figures printed.

## 7. Download check

`July_2025_Participation_Report.xls`, 48,640 bytes, sha256
`162d2b4774ceb5a0288aab1ce458fe479b9fac757c45919c253f8db616fa47e1`. It was
fetched with curl into scratch on 2026-10-29, and the same bytes came again
from `fetch va` that day. It is an OLE2 workbook ("Author: Watkins, Brandi
(VDSS)", "Last Saved Time/Date: Tue Aug 12 17:15:07 2025"). The first data
row reads `Central / Amelia County / 007 / 128 / 717 / 845 / 150 / 1441 /
1591 / 20699 / 226946 / 247645`. Statewide reads `74851 / 369263 / 444114 /
105540 / 757598 / 863138 / 16336612 / 129914795 / 146251407`.

## Archived, 2026-10-29

`snap-panel fetch va` (`fetch/va.py`) archives the page as `index.html`, and
each workbook it links as `<YYYY-MM>_<original name>`, under
`data/raw/va/<fetch-date>/`. The month comes from the file name. A
participation-reports link whose name gives no month is not guessed at: the
run archives the rest and then raises `UnreadLinks`, naming it. The first run,
2026-10-29, stored the page and 31 workbooks (2024-01 to 2026-07, 48,128 to
55,296 bytes each, every one distinct).

`fetch va --wayback` adds the old site's captures from 2023 on, each under
its capture date as `<timestamp>_<original name>`, with the CDX listing as
`wayback-cdx-va-<HHMMSS>Z.json` (`wayback-cdx-va.json` before 2026-12-23).
Its first run, 2026-10-29, stored 34 captures. The
first try that day failed on a CDX 504 from the Wayback Machine, just back
from an outage, and the retry succeeded.

From 2026-10-29 the weekly job (Mondays) runs
`fetch va` with Indiana, Texas, Kentucky and Idaho. A new month is stored
when VDSS posts it, and the unchanged workbooks are logged, not stored again.

## Pipeline (built 2026-10-29)

`snap-panel parse va` (`parse/va.py`, `crosswalk/va.py`) reads every archived
workbook. For each month it takes the copy seen most recently, and it prints
any month whose copies differ (none do) -> `data/interim/va.parquet`.

- **Coverage:** 43 months, 2023-01 to 2026-07, 133 units (132 localities and
  `va:state`), `households`, `persons` and `benefits_usd` from the TOTAL
  columns. Dollars are rounded half up, with `cents_rounded` where the cents
  were not zero.
- **Checks:** every identity in §4 is checked on every workbook, to the cent,
  with the November and December 2025 Statewide NPA shortfall allowed by name
  only (`STATEWIDE_NPA_SHORT`). If either month is reissued corrected, the
  parser raises, so the correction is taken up on purpose. The missing month
  line is allowed in those two months only (`NO_MONTH_LINE`). The printed
  month must match the file's, and the run date must fall after the month and
  within four months of it. August 2026's issuance is null with
  `source_defect` while its workbook prints the Statewide total named in
  `ISSUANCE_DEFECT`; across months, Statewide issuance above twice or below
  half the last month with a figure stops the parse (the widest ordinary
  moves are 1.054 and, at the end of emergency allotments in March 2023,
  0.605).
- **Build, 2026-10-29:** of 129 month-measures, 80 carry `fns_gap` (persons
  and households in every revised month) and one `fns_benefits_diverge` (May
  2023).
- **Tests:** `tests/test_va.py` reads three archived workbooks (July 2025;
  November 2025, the other build; August 2026, the issuance defect), values
  read by eye. Five mutations of
  the parser and crosswalk each turn a test red: the Richmond alias, the
  November shortfall, half-up rounding, Salem's place in Roanoke County, and
  November's missing month line.
