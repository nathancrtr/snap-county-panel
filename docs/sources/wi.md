# Wisconsin (wi) — source verification

Checked 2026-10-03 UTC (evening of 2026-10-02 US).

## In brief

Reconciled 2026-10-07; the facts below were decided 2026-10-12. Wisconsin is within 2%
except three 2023 benefits months; August 2026 is a one-month spike in every measure,
which the state does not explain, and its rows carry `unexplained_spike`. FNA's
initial figures for August 2026 jump with it (persons 654,525 in July to 676,440,
households 353,585 to 361,787), and the state's sums are 0.8 and 0.3 percent above
them.

In the panel as of 2026-12-21 (to November 2026), persons and households are within 2% of FNA in every month
FNA has published, and no row carries `fns_gap`. The three benefits months are March, April
and September 2023 (1.034, 1.027, 1.026). Dollars do not set `fns_gap`, so those months
carry no flag.

Wisconsin's eight tribal units other than Menominee have null `county_fips`; Menominee is
county 55078.

## 1. Index and file discovery

- Index: https://www.dhs.wisconsin.gov/foodshare/rsdata.htm ("FoodShare Wisconsin: Reports and Data"). Page text: "We publish monthly and yearly data about FoodShare in Wisconsin. Data is reported by county and tribe."
- Monthly Excel files, one per calendar year and measure, stable names: `https://www.dhs.wisconsin.gov/foodshare/fs-recipients-cy<YY>.xlsx` (persons), `fs-assistance-cy<YY>.xlsx` (assistance groups = cases), `fs-benefits-cy<YY>.xlsx` (USD). 2011–2024 are `.xls`; 2025 and 2026 are `.xlsx`. Older name slips: `fs-recipient-cy14/15/16.xls`, `fs-benefit-cy14.xls`. Yearly unduplicated files (`fs-unduplicated-recipients-cy<YY>`, `fs-unduplicated-assistance.xls` 1995–present) also exist.
- Examples: latest and July 2025 are both inside year files: https://www.dhs.wisconsin.gov/foodshare/fs-recipients-cy26.xlsx (January–August 2026) and https://www.dhs.wisconsin.gov/foodshare/fs-recipients-cy25.xlsx (July 2025 is column H).
- Dashboards ("FoodShare at a Glance") on Tableau Server: Case Summary https://bi.wisconsin.gov/t/DHS/views/PublicFoodShareataGlanceCaseSummary/CaseSummary , Individual Summary https://bi.wisconsin.gov/t/DHS/views/PublicFoodShareataGlanceIndividualSummary/IndividualSummary , plus 1-year and 5-year trend views linked from /foodshare/1year.htm and /foodshare/5year.htm.

## 2. Format

XLSX/XLS (machine-readable) for persons, cases and benefits. Tableau dashboards need JavaScript; curl gets a 1,340-byte vizportal shell, and `CaseSummary.csv` returns only a 337-byte ABAWD summary, not county data.

## 3. Geography

80 units per file plus `State Total*`: 71 counties listed alphabetically (Adams … Wood; `St.Croix` without a space) and 9 tribal units listed after Wood: `Menominee` (the Menominee Tribe administers FoodShare for Menominee County, which is otherwise absent), `Red Cliff`, `Stockbridge-Munsee`, `Potawatomi`, `Lac du Flambeau`, `Bad River`, `Sokaogon Tribe`, `Oneida Nation`, `Lac Courte Oreilles`. Each tribal unit other than Menominee is the caseload of a tribe's own agency, and DHS does not publish where its members live. Its yearly unduplicated file (`https://www.dhs.wisconsin.gov/foodshare/fs-unduplicated-recipients-cy25.xlsx`, read 2026-12-04) heads the same list of units "AGENCY" and says "Tribal members are counted in the county that administers services regardless of their county of residence". So only Menominee, which is also a county, maps to a FIPS code. By Census 2020 reservation land, Oneida spans Brown and Outagamie, and Red Cliff (Bayfield), Sokaogon (Forest) and Stockbridge-Munsee (Shawano) each lie in one county.

Movers: the file's footnote is "* The State Total is an unduplicated count of recipients. Recipients that move within the month may be counted as receiving benefits in more than one county or tribe, but are only counted once statewide. Because of this, the sum of all counties and tribes may be greater than the State Total." Measured: July 2025 units sum 674,463 vs State Total 674,250 (213 over); August 2026 units sum 682,097 vs 674,442 (7,655 over, 1.1%). The index page adds, for the monthly cases and recipients reports, "We count some caseloads in more than one month."

## 4. Measures

Three files per year: `RECIPIENTS` (persons), `ASSISTANCE GROUPS` (cases/households), `BENEFITS` (USD, some with cents). Each sheet also has a "Calendar YTD Monthly Avg." column. The dashboard's Case Summary tile set for August 2026 shows "356,741 Number of Assistance Groups (AGs)", "4,240 Number of first time AGs", "1.8 Average household size", "50.4% Percent of AGs who are EBD", "32.7% Percent of AGs with minors", "$116,700,452 Total Allotment", "$327 Average allotment per household", "$131,608,669 Total Issuance", with filters "Month Year" and "County of Residence". This first-time-AGs count is the only measure of returning against first-time households, and it lives only in the dashboard. Whether it is available per county was not confirmed: the browser tool was not permitted to interact with bi.wisconsin.gov, so only the statewide view was seen.

## 5. Months

- Monthly files from January 2011 (cy11) to August 2026 (cy26 has January–August filled, September–December empty).
- July 2025: present (State Total 674,250 recipients). 2026: January–August present.

## 6. Hazards

- Fetch: no blocking; 200 with both agents.
- Double-counting of movers across counties and tribes (§3); use State Total or FNA for the state row and never sum units.
- August 2026 recipients jump from 652,645 (July) to 674,442 while the duplicate excess jumps from under 1,000 to 7,655 — unexplained; confirm before using August 2026.
- Year files are rewritten monthly; archive each download as a vintage of all months in it.
- `.xls` (2011–2024) needs `xlrd`, which is not in the venv; `openpyxl` reads only 2025+.
- Header month cells are `datetime` values, not strings. The ASSISTANCE sheet has 14 columns, RECIPIENTS 16, BENEFITS 15 — do not assume width.
- Tribal units are listed by tribe name with no code; names may change (e.g. "Sokaogon Tribe" vs "Sokaogon").
- **Suppression:** none found. No workbook mentions withheld counts and no cell in a published month is blank. The smallest figures are 9 assistance groups and 28 recipients in the Potawatomi unit (April 2024), so a floor under 9 would not show; the smallest county prints 279 assistance groups (Pepin, November 2025). Checked 2026-12-24 by searching the text of every archived file for wording about withheld counts, and by the smallest figures printed.
- **Which copy is read.** `parse wi` reads each year's three workbooks as the latest fetch found them, so a month restated in the file for the year in progress carries the restated figures.

## 7. Download check

`fs-recipients-cy26.xlsx` (20,603 bytes) via curl with the project agent. One sheet `fs-recipients-cy2026`, range A1:P88. Rows 1–3: `WISCONSIN`, `STATE FOOD STAMP/FOODSHARE BENEFITS AND PARTICIPATION DATA`, `RECIPIENTS`. Row 5 header: `County/Tribe | 2026-01-01 | 2026-02-01 | … | 2026-12-01 | Calendar YTD\nMonthly Avg.\n2026`. Row 6: `Adams | 3309 | 3271 | 3256 | 3246 | 3292 | 3270 | 3191 | 3368 | None × 4 | 3275`. Rows run through `Wood`, then the nine tribal rows ending `Lac Courte Oreilles | 612 | 624 | …`, then `State Total* | 655020 | 652752 | 651995 | 650776 | 651071 | 651210 | 652645 | 674442 | …`, a blank row, and the mover footnote quoted in §3. `fs-assistance-cy26.xlsx` and `fs-benefits-cy26.xlsx` have the same shape with titles `ASSISTANCE GROUPS` and `BENEFITS` ("STATE FOOD STAMP/FOOD SHARE BENEFITS AND PARTICIPATION DATA" in the benefits file).

## Parser brief

1. For each year ≥ 2025 fetch the three `.xlsx` files (add `xlrd` before extending to `.xls` years); archive as vintages.
2. Find the row whose A cell is `County/Tribe`; month columns are those whose header is a `datetime`; stop reading at the first `State Total` row.
3. Units: the 71 county rows map to FIPS; `Menominee` maps to 55078; the other eight tribal rows get `county_fips` null with a tribe id.
4. Emit `persons` (recipients), `households` (assistance groups), `benefits_usd` (benefits); months with `None` are unpublished, not zero.
5. Store `State Total*` as the state row with flag `unduplicated`; never derive the state from unit sums (expect sums above the total by 0.03–1.1%).
6. Leave the first-time-AGs dashboard measure out of v1; it has no file and needs a browser.

## Pipeline notes (2026-10-07)

Built: `fetch/wi.py`, `parse/wi.py`, `crosswalk/wi.py`, `commands/wi.py`, `tests/test_wi.py`. Coverage January 2023 to September 2026 (45 months), 80 units plus `wi:state`, measures `persons`, `households`, `benefits_usd`. The index lists the three workbooks for 2023 to 2026 and the fetch takes hrefs from it (12 workbooks, 528 KB with the page).

### Facts found while building

- The three `fs-*-cy24.xls` files are `.xlsx` packages with an `.xls` name. The parser sniffs the bytes (xlrd for OLE2, openpyxl for zip) and ignores the extension. 2023 is a true `.xls`; `xlrd` was already in `pyproject.toml`.
- cy26 was extended on 2026-10-07: September 2026 is present (the 2026-10-03 check saw January to August). October to December are None in every row.
- Widths: assistance 14 columns, recipients 16 (two empty trailing headers), benefits 15 (YTD average and YTD total). Row 3 is `BENEFITS*` in 2023 and `BENEFITS` after. The benefits State Total row is `State Total` (no star), and its cells are formulas in the xlsx files (the cached value is read; a copy saved by openpyxl without `data_only` loses them).
- Benefit cells: whole dollars mostly, cents in some unit cells, float noise in totals (`193217213.38000003`). Stored as whole dollars, half up. The unit cells sum to the State Total to the cent in every month through November 2025. From December 2025 the total is a typed number, not a formula; it equals the unit sum in January 2026 and is the larger by $24.00 in December 2025 and by $23.80 to $48.15 in February to September 2026. The parser does not compare them. Rechecked 2026-12-04: in October 2026 (fetched 2026-12-03) the unit sum is $66.00 under the total, so the difference is no longer within $50.
- The footnote for 2023 and 2024 says "Beginning in July 2021, the State Total is an unduplicated count"; the 2025 on text drops that clause.
- No unit prints 0 in any month; no cell is text.

### Mover double counting (unit sum minus State Total)

Persons: 2023-01 +2,005, 2023-02 +2,065, 2023-03 +711, 2023-04 +462, then 137 to 516 per month to 2025-05 (2023-08 +516 and 2024-02 +372 are the high ones), 2025-06 +662, 2025-07 +213, 2025-08 +589, 2025-09 +1,384, 2025-10 to 2025-12 +173, +153, +163, 2026-01 **0**, 2026-02 +205, 2026-03 +207, 2026-04 +537, 2026-05 +833, 2026-06 +470, 2026-07 +322, **2026-08 +7,655 (1.1%)**, 2026-09 +243. Households: +908 and +923 in January and February 2023, 34 to 134 afterwards, 2026-01 **0**, **2026-08 +1,132**, 2026-09 +67. The excess is never negative; the parser refuses a persons or households unit sum below the State Total. January 2026 is the only month with no duplication, which is odd given 34 to 94 households in every other month from May 2023 on; nothing in the file explains it.

### August 2026 (unexplained, not explained away)

FNA's count has the same jump (the FNA file archived 2026-12-03, July preliminary
and August initial): persons 654,525 to 676,440 (+3.3%), households 353,585 to
361,787 (+2.3%), benefits $117,238,738 to $132,432,776, which equals the state's
August dollars. The state's sums of its rows rise 4.5% and 2.6% (652,967 to 682,097
persons, 353,692 to 362,936 households), so August is 0.8% and 0.3% above FNA's. FNA
has not yet published September. That FNA's figures carry the jump does not explain it.

State Total persons 651,210 (Jun), 652,645 (Jul), **674,442 (Aug)**, 647,734 (Sep). Households 353,470, 353,604, **361,804**, 352,272. Benefits $109.05M, $117.24M, **$132.43M**, $116.16M. So the spike is one month wide in all three measures and reverts in September; it is in the file, not an artifact of the parser. Against the mean of July and September, persons are up in 44 of 80 units by more than 5% (median unit +5.1%, Milwaukee +4.5%), households up more than 5% in 3 units (median +3.3%), benefits up more than 5% in 76 units (median +16.9%), so it is broad rather than one county. The unit sum rose by about 31,600 persons against about 21,800 in the State Total, which is why the mover excess jumps. `docs/sources/wi.md` section 4 quotes the dashboard's August 2026 tiles: 356,741 AGs, Total Allotment $116.7M, Total Issuance $131.6M. The file's August benefits ($132.4M) sit near the dashboard's Total Issuance, not its Total Allotment, and the file's September ($116.2M) near the allotment; the file's August households (361,804) are 5,063 above the dashboard's 356,741. That is a reading of numbers from the note, not a confirmed cause. July 2026 benefits ($117.2M against $109.1M in June) are also high; July 2025 persons dipped 11,000 (685,340 to 674,250) and benefits $3.7M below June, then recovered in August. Decided 2026-10-12: every August 2026 row carries `unexplained_spike` until the cause is known.

### Reconciliation against FNA (`parse fns`, `parse wi`, `build`)

FNA state monthly runs to 2026-06, so 2026-07 to 2026-09 are `fns_missing` (9 month-measures); the other 126 are 42 months by 3. Ratios are the unit sum over FNA; the unit sum includes the double counting above.

| measure | ratio range | `fns_gap` months | July 2025 unit sum / FNA |
| --- | --- | --- | --- |
| persons | 0.9960 to 1.0114 | none | 674,463 / 676,206 (0.9974) |
| households | 1.0001 to 1.0170 | none | 361,541 / 361,438 (1.0003) |
| benefits_usd | 1.0000 to 1.0344 | 2023-03 (1.0344), 2023-04 (1.0267), 2023-09 (1.0265) | $109,818,244 / $109,185,052 (1.0058) |

Rechecked 2026-12-04: the three ratios are unchanged, but the months are not flagged. Since the 2026-10-12 decision benefit dollars never set `fns_gap`, and all three ratios are inside the 0.95 to 1.60 guard for `fns_benefits_diverge`. No Wisconsin row carries either flag.

The State Total row alone against FNA: persons 0.9958 to 1.0085, households 1.0000 to 1.0146, benefits 1.0000 to 1.0344 (same three months). July 2025 State Total: 674,250 persons, 361,464 households, $109,818,243. Benefits run above FNA in the same direction as New York and South Carolina, the direction expected if FNA's "Cost" is net and the state's figure is not. The reading the evidence best supports is that FNA's figure is net of returns and expungements and leaves out some replacements (`docs/notes/ny-benefits-gap.md`); neither FNA nor most states document it. The three months more than 2% above FNA follow the end of the emergency allotments in February 2023 and are probably the same definitional difference, unconfirmed. The county sum does not equal the State Total for persons and households (that is the movers footnote), so there is no exact internal check as for SC; the only check the parser makes is the sign (a persons or households unit sum below the total is refused). The benefits unit sum is not compared with the State Total; by hand it is within $50 of it through September 2026 and $66 under it in October 2026.

### Flags and refusals

The parser sets `state_total` on `wi:state` and `unexplained_spike` on every August 2026 row, the 80 units and `wi:state` (decided 2026-10-12). The build adds `shutdown_nov2025` to every November 2025 row and `fns_missing` to the months FNA has not published (September and October 2026 in the build of 2026-12-04). No row carries `fns_gap` or `fns_benefits_diverge`. The parser brief's `unduplicated` was not used, because `state_total` already carries the fact that the row is not a unit sum and the brief for this build named `state_total`. Nothing is `suppressed`, `not_reported` or `preliminary`.

The parser raises `ParseError` naming the file, sheet and cell for: bytes that are neither xlsx nor xls; more than one sheet or a sheet not named `fs-<series>-cy<YYYY>`; moved title rows; no or several `County/Tribe` header rows; a month header that is not the first of the expected month; changed YTD headers or stray header cells; a unit name that is unknown, duplicated or missing, or a unit count other than 80; a row with no name; content below the State Total row other than blanks and a `*` footnote; a non-count, negative or non-integer count; a benefit not in dollars and cents; an empty cell in a published month; values after an unpublished month; a persons or households unit sum below the State Total.

### Geography

71 counties plus Menominee equal the Census 2020 list of 72 (checked against `tests/fixtures/census/national_county2020_wi.txt`). Menominee is unit `wi:55078` with `county_fips` 55078. The eight other tribal units are `wi:tribe-<slug>` with `county_fips` null. DHS prints `St.Croix` and the crosswalk aliases it to Census `St. Croix`. The page prints the row "St. Croix" in the county table and wherever else it names it (`site/words.py` `DISPLAY_NAMES`, decided 2026-12-11), and the notes page says the source prints "St.Croix". `crosswalk/wi.py` lists the tribal units; only Oneida Nation has member counties (Brown, Outagamie, from section 3 above), the others are empty meaning not established. Nothing is allocated.

### Open questions

- Whether August 2026 persons, households and benefits are data errors, a one-month inclusion (for example a supplement) or real.
- Why January 2026 has no mover double counting.
- Which counties each tribal unit spans, and whether tribal recipients also appear in county units (the footnote says movers can).
- Whether the benefit gap in March, April and September 2023 is the net-versus-gross issuance difference found for New York.
