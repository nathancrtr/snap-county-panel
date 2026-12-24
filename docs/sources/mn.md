# Minnesota (mn) — source verification

Checked 2026-10-03 UTC (evening of 2026-10-02 US). All URLs below were opened on that date unless noted.

## In brief

Minnesota's counts include state-funded food (MFAP, and food through MFIP), which FNA does
not count, so every Minnesota row carries `includes_state_funded`. The series nonetheless
sits *below* FNA: persons 0.964 to 0.984 and households 0.970 to 0.988 of FNA in every month
from January 2023 to March 2026, while benefits match within 0.5% in most months (July 2025:
436,518 persons against FNA 451,007, ratio 0.968). Persons carry `fns_gap` in 36 of the 39
months and households in 35; the cause is unconfirmed. Two joint agencies (MNPrairie, WPHS)
have null `county_fips` with their member counties in `crosswalk/mn.py`; the three tribal
units (88, 92, 93) have null `county_fips` and no members, since they overlap county
geography and nothing is allocated; OTHER is unit `mn:other`, inside TOTAL.

**Southwest Minnesota** (decided 2026-12-22). In four stretches, cases move between Lincoln,
Murray, Pipestone, Redwood and Rock Counties while the five and Lyon County together hold
steady (5,561 persons in August 2025, 5,621 in September, 5,627 in October). The workbooks do
not say why. The largest shift: Redwood goes from 1,060 persons in August 2025 to 534 in
September, and Rock from 667 to 889; Lincoln goes from 233 in September to 99 in October.

| Stretch | Counties marked |
|---|---|
| July to September 2023 | Lincoln, Murray, Pipestone |
| April to June 2024 | Lincoln, Pipestone, Rock |
| December 2024 to April 2025 | Lincoln, Murray, Pipestone, Rock |
| September 2025 to March 2026 | Lincoln, Murray, Pipestone, Redwood, Rock |

A stretch is the months in which Lincoln's or Redwood's share of the six counties' persons is
15 percent or more under its median over the series. The counties marked are those whose persons
moved by more than 5 percent into it; Lyon moves by about 4 at most and is not marked. A county is
marked for the whole stretch, so Lincoln's January to March 2026 rows are marked though its share
is back at its median. All
three measures carry `doubtful_value` and are kept as printed (`parse/mn.py` `SHIFTED`, which
names each count and stops the parse if a workbook prints another). July 2025, the baseline, is
in none of the stretches. The last one runs to the newest month in the archive, when Redwood
was at 885 and had not returned to its earlier count, so April 2026 and later need a ruling of
their own: `parse mn` stops at a month after `RULED_THROUGH` until someone has made it. To compare the area across these months, sum the six counties.

## 1. Index and file discovery

- Landing page: https://mn.gov/dhs/about-us/forms-resources/reports/financial-reports-and-forecasts/ , section "SNAP statewide and county level statistics" (anchor `#SNAP-county-state`, chosen from the page's "-- select one --" section selector). Still on the DHS site even though SNAP moved to the Department of Children, Youth and Families (DCYF) in 2025; the page footer says "Updated: 2016-03-09", which is stale.
- One PDF and one XLSX per calendar year, re-issued whole each month. Links as of 2026-10-03:
  - CY2026 (through March 2026): https://mn.gov/dhs/assets/snap-cy2026-0326_tcm1053-742428.pdf and https://mn.gov/dhs/assets/snap-cy2026-0326_tcm1053-742429.xlsx
  - CY2025: https://mn.gov/dhs/assets/snap-cy2025_tcm1053-725254.pdf and https://mn.gov/dhs/assets/snap-cy2025_tcm1053-725257.xlsx (July 2025 is the `July` sheet of this file)
  - CY2024: snap-cy2024v2_tcm1053-718683.pdf / snap-cy2024v2_tcm1053-718684.xlsx
  - CY2023: snap-cy2023-1223v3_tcm1053-606516.pdf / snap-cy2023-1223v3_tcm1053-606518.xlsx
  - CY2022: snap-cy2022v3_tcm1053-606517.pdf / snap-cy2022v3_tcm1053-606519.xlsx
- There is no stable URL pattern: the `tcm1053-NNNNNN` id changes with every re-issue and the old id goes 404. An address recorded earlier (`snap-cy2026-0226_tcm1053-734745.pdf`, the "through February" issue) returned 404 on 2026-10-03, as did `snap-cy2026_tcm1053-725253.pdf`, `snap-cy2025-0425_...` and `snap-cy2025-1225_...` that search engines still index. Discovery must re-read the landing page each run.

## 2. Format

XLSX (machine-readable) and a 25-page PDF of the same tables. The XLSX has 13 sheets: `Summary by Month` (columns `Report Month, Nbr Cases, Nbr People, Net Expenditure`, one row per month of the year, zeros for months not yet published) and one sheet per month named `January` … `December`.

## 3. Geography

87 unit rows per month sheet, keyed by a numeric county code in column A: 84 county-level units plus 3 tribal units, then an `OTHER` row (all zeros in 2025 and 2026) and a `TOTAL` row.

- Combined agencies (verbatim footnotes in every sheet): "* Effective January 1, 2015, Dodge, Steele, and Waseca county human services are now combined in the Minnesota Prairie County Alliance (MNPrairie)." and "Counties 20 and 81 deleted and combined with County 74 Eff Jul 2015" — so code 74 `MNPRAIRIE` = Dodge (20) + Steele (74) + Waseca (81). "** Effective January 1, 2022, Grant and Pope counties are now combined in the Western Prairie Human Services (WPHS)" — code 61 `WPHS` = Grant (26, absent) + Pope (61).
- Tribal units: 88 `MILLE-LACS-BAND TRIBE`, 92 `WHITE EARTH NATION`, `93` `RED LAKE INDIAN RESV` (code is the string '93', not an int; "Red Lake Indian Resv Began August 2015"). These are tribal-administered caseloads, not places, so they overlap county geography. They cannot be allocated to a county FIPS from this file. The state's page on the program (https://dcyf.mn.gov/snap-food-assistance-minnesota, to which `dcyf.mn.gov/node/4026` redirects; read 2026-12-22) says "Three tribal nations (Mille Lacs Band, Red Lake Nation, and White Earth Band) administer food assistance. Members of other tribal nations receive assistance through their county of residence." It also says that members "who are not part of the three Tribal Nations' service areas" are "served by their county of residence", and it names no county of a service area. So every county's page says its count leaves these rows out, and only Mahnomen's names a tribe, on the evidence of the comparison with `pukelis2025` (`docs/site/state-notes.yaml`, `left_out`).
- County names are upper case with Minnesota's own numbering (1 AITKIN … 87 YELLOW MEDICINE); `ST. LOUIS` has a period, `LAC QUI PARLE` and `LAKE OF THE WOODS` have spaces.

## 4. Measures

Per unit per month: `Nbr_of_Cases` (cases, i.e. households), `Nbr_of_People` (persons), `Net Expenditure` (USD; integers except Dakota and Hennepin which carry cents). The sheet title says the data "includes stand-alone food issued through SNAP (federally-funded) and MFAP (state-funded), and SNAP and state-funded food issued through MFIP" (MFIP is Minnesota's TANF program; MFAP is the state-funded food program for people ineligible for federal SNAP). So the counts are SNAP plus state-funded food. On 2026-10-03 that was expected to put them above FNA; they run below it in every month (*In brief*).

## 5. Months

- Earliest on the page: January 2022 (CY2022 file). Earlier years are not linked.
- Latest: March 2026 (TOTAL 226,055 cases, 421,422 people, $71,310,693.74). The `April` … `December` 2026 sheets exist with unit rows and empty value cells; the summary sheet shows zeros.
- July 2025: present (TOTAL 231,053 cases, 436,518 people, $72,517,991.71).
- The current issue is the `0326` one and ends at March 2026; no issue reaches April. Six months of 2026 lag as of early October.

## 6. Hazards

- Bot manager: every HTML page on mn.gov and dcyf.mn.gov redirects curl (project agent, browser agent, and full browser headers) and WebFetch to `validate.perfdrive.com` (Radware). Asset files under `/dhs/assets/` download fine with curl once the URL is known (200, application/pdf and application/vnd.openxmlformats). A real browser was needed to read the landing page.
- The whole-year file is replaced on every monthly update and the URL changes; `v2`/`v3` suffixes on older years show whole-year revisions. Archive every issue; treat each issue as a vintage of all months it contains.
- Counts include state-funded food (see §4). The gap this was expected to open above FNA's persons did not appear. Persons run 1.6 to 3.6% below FNA in every month (*In brief*).
- `OTHER` row exists (0 to 3 households or persons, and dollar adjustments); `TOTAL` row has `None` in column A.
- Tribal units overlap counties; MNPrairie and WPHS are many-to-one.
- The Internet Archive was offline on 2026-10-03, so no Wayback fallback was checked for the dead URLs.
- **Suppression:** none found. No workbook mentions withheld counts and no cell is blank. The `OTHER` row prints 0, 1, 2 and 3, but it is no county, so a floor under the smallest county's counts would not show. The units sum to the state total for households and persons in all 39 months. The smallest county is Lincoln, with 71 households and 84 persons. Checked 2026-12-24 by searching the text of every archived file for wording about withheld counts, and by the smallest figures printed.
- **Which copy is read.** `parse mn` reads each year's workbook as the latest fetch found it, so a month DHS restates in a reissued workbook carries the restated figures.

## 7. Download check

`snap-cy2026-0326_tcm1053-742429.xlsx` (115,444 bytes) downloaded with curl and the project agent. The `March` sheet is A1:K101 (nothing beyond column E). Rows 1–3 are the title: "Supplemental Nutrition Assistance Program (SNAP) and State-Funded Food" / "Use by Minnesota Residents (former Food Stamps/Food Support program) " / "– statewide and county level statistics, by month " with the year in D3 ("2026") and the month in E3 ("March"). Row 4 is the header: `County | County_Name | Nbr_of_Cases | Nbr_of_People | Net Expenditure`. Rows 5–91 are the 87 units (first: `1 | AITKIN | 765 | 1360 | 218873`; last: `93 | RED LAKE INDIAN RESV | 1498 | 3053 | 659721`), row 92 `OTHER | OTHER | 0 | 0 | 0`, row 93 `None | TOTAL | 226055 | 421422 | 71310693.74`, then the footnotes quoted in §3. The PDF's page 1 is the summary table ("Report Month Nbr Cases Nbr People Net Expenditure") followed by one block per month.

## Parser brief

1. Each run: fetch the landing page with a real browser or a prior-known asset URL; parse hrefs matching `/dhs/assets/snap-cy(\d{4})[^"]*\.xlsx`; archive each as a vintage (the year file is re-issued whole and its URL changes).
2. For each month sheet with any non-null `Nbr_of_Cases`, read rows after the `County | County_Name | ...` header until the `TOTAL` row; stop at the first row whose column B is blank.
3. Emit measures `cases`, `persons`, `benefits_usd`; the unit id is the MN county code (int or '93') and name.
4. Crosswalk: 84 county units map to FIPS, except `74 MNPRAIRIE` → Dodge+Steele+Waseca and `61 WPHS` → Grant+Pope (county_fips null, members listed). Codes 88, 92, 93 are tribal units with county_fips null.
5. Drop `OTHER` when all zeros, else raise. Check that unit sums equal `TOTAL`; store `TOTAL` as the state row.
6. Flag the series as including state-funded food when reconciling against FNA.

## Pipeline notes (2026-10-13)

Modules: `fetch/mn.py`, `parse/mn.py`, `crosswalk/mn.py`, `commands/mn.py`;
tests in `tests/test_mn.py` against the archived 2024, 2025 and 2026
workbooks (`tests/fixtures/mn/`, with sidecars).

**Fetch.** The landing page is the one blocked piece (Radware, §6); the
workbooks download by plain HTTP. So `snap-panel import mn` archives a
landing page saved from a browser into `data/import/mn/` against the landing
URL, and `snap-panel fetch mn` reads the newest archived landing page for the
`snap-cy<YYYY>..._tcm1053-<id>.xlsx` links and archives each workbook under
its DHS name. The archive was seeded on 2026-10-13 with `fetch mn --url`
from the five URLs in §1, which all still resolved (headless Chromium
reached the landing page once that day and the bot wall on four later
tries). The same day the landing page was saved from a Mac browser as
plain HTML (655 KB, title "Financial reports and forecasts / Minnesota
Department of Human Services"), imported against the landing URL, and
`fetch mn` read from it the same five workbook links, all unchanged. The
real page carries the bot manager's (perfdrive) script, so the import check
tests only for a `snap-cy` workbook link, which the bot wall never has. The
page also links a PDF of each year's tables; those are not archived. Each
workbook is a vintage of every month it holds; a re-issue under a new id is
a new file and a new vintage.

**Coverage.** 2023-01 to 2026-03, 39 months, no gaps. The 2022 workbook is
archived and not emitted (`FIRST_MONTH` 2023-01). Units: 84 county-level
rows (`mn:<code>`; code n is FIPS 27 followed by 2n-1), 3 tribal rows
(`mn:88`, `mn:92`, `mn:93`, `county_fips` null), `mn:other` (the OTHER row,
`county_fips` null) and `mn:state` (TOTAL, flag `state_total`). MNPRAIRIE
(`mn:74`) and WPHS (`mn:61`) have `county_fips` null with members in
`crosswalk/mn.py`. Measures: `households` (Nbr_of_Cases), `persons`
(Nbr_of_People), `benefits_usd` (Net Expenditure, rounded half up from
cents). Every row carries `includes_state_funded`.

**Corrections to the brief.** The OTHER row is not always zero: 1 to 3 cases
in nine months, and a *negative* expenditure in three (March 2023 -516,
October 2024 -291, September 2025 -184), so it is emitted as a unit, read
with negatives allowed, rather than refused. The 2024 workbook has an extra
`CY 2024` sheet and the 2022 and 2023 ones a `Summary by County`; both are
ignored. The 2026 workbook's `Summary by Month` rows are formulas (cached
values present).

**Checks.** The Summary by Month row equals TOTAL in every published month
(exactly for counts, to the cent for expenditure), or the parse raises. The
units plus OTHER sum to TOTAL in every month; `component_mismatch` is never
set. Unpublished months (April to December 2026) are empty in every unit
with TOTAL zeros and are skipped.

**Refused.** A missing Summary or month sheet; a row-3 year or month that
disagrees with the file name and sheet; a changed header; a unit list that
is not the crosswalk's 87 codes and names in order, then OTHER, then TOTAL;
a non-integer or negative count or amount (OTHER excepted); a published
month after an unpublished one; a partly filled month; a TOTAL that differs
from the Summary sheet; a workbook name without `snap-cy<YYYY>`.

**Reconciliation against FNA** (`build`, 2023-01 to 2026-03, 117
month-measures: 71 `fns_gap`, 1 `fns_benefits_diverge`). The brief expected
the series above FNA because the counts include state-funded food. It is
*below*: persons 0.964 to 0.984 and households 0.970 to 0.988 of FNA in
every month, with no trend. Persons carry `fns_gap` in 36 of the 39 months and
households in 35; January to March 2023 are inside the tolerance on both, and
November 2025 on households.
Benefits match within 0.5% in most months (July 2025: $72,517,992 against
FNA $72,185,948, 1.0046) and are 10 to 32% above FNA in February, April, May and July 2023
and April 2024 (12.1, 28.0, 10.0, 31.6 and 16.3%), months where FNA's figure dips
(as for Florida and Indiana). In four of them Minnesota's figure moves less than 2% from
the month before. April 2023 is the exception, when Minnesota's dollars fall 42% from
March and FNA's fall 54%. In June and August
2023 FNA's figure is the higher one. Minnesota is 4.0% and 8.6% below, and August
2023 is the one `fns_benefits_diverge` month. July
2025: 231,053 households (FNA 237,003), 436,518 persons (FNA 451,007). The
cause of the shortfall is unconfirmed.

**Open questions.** Why persons and households sit below FNA (persons 1.6 to 3.6% and households 1.2 to
3.0% below in each of the 39 months compared, January 2023 to March 2026)
when the counts include food FNA does not. Whether any of the three tribal
units' people also appear in county rows (the rows sum to the printed TOTAL, and the state's
page counts members of other nations with their county, section 3). What the negative OTHER expenditures
adjust.
