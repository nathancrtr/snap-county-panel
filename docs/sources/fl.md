# Florida (fl) — source verification

Checked 2026-10-02 (UTC). Agency: Florida Department of Children and Families (DCF),
Economic Self-Sufficiency (ESS). Publication: "ESS Standard Reports", the "Caseload"
workbook (Public Assistance Caseload Report).

## In brief

Reconciled against FNA's file of 2026-12-22. Florida's persons run 0.1 to 1.4% above FNA
and its households 0.3 to 1.5% above in 41 of the 45 months compared. The other four are
below FNA: January 2023 (persons 1.2% below, households 0.4%; no flag); November and
December 2024, after Helene and Milton (4.5 to 10% below; `disaster_period`, decided
2026-10-12, and `fns_gap`); and June 2026 (persons 3.1% below, households 4.6%; `fns_gap`),
on an FNA figure unchanged since it was first published. Benefit dollars never set
`fns_gap`. FNA's dollars dip furthest in July and August 2023, April and June 2024 and
February 2026, when Florida's run 5 to 88 percent above them, and July 2023 and November
and December 2024 carry `fns_benefits_diverge`.
Florida's `persons_fa_only` stays; neither the workbook nor the page that links it defines
it (DCF's policy manual not searched).

## 1. Index and file URLs

- Index: `https://myflfamilies.com/services/public-assistance/additional-resources-and-services/ess-standard`
  ("Standard Data Reports"). The "Caseload" row ("Excel opens in a new window",
  dated 07/14/2026 on the page) links to
  `https://www.myflfamilies.com/documents/57226.xlsx` (HTTP Last-Modified Mon, 21 Sep
  2026 16:55:42 GMT, 4,541,766 bytes). One rolling file holds every month since 1993,
  so the same URL serves July 2025 and the latest month. The page date lags the file.
- Other rows are TANF-only (Flash Points, Hardship Extensions, Open/Closed TANF,
  Participation Rate) except "Performance Summary" (`documents/53241.xlsx`, by circuit,
  last data 2023: caseload change, food-assistance error rate, approval timeliness; stale).

## 2. Format

xlsx, machine-readable. Sheets: `Report` and `Report2` (VLOOKUP presentation sheets),
`Lookup`, `Lookup2` (code tables), `Data` (the wide table: one block per element, one
row per county, one column per month).

## 3. Geography

67 counties, coded 1-67 in the `Lookup` sheet (`County, County Name, Circuit`:
1 Alachua, 2 Baker, … 13 Miami-Dade (alphabetical as "Dade"), … 67 Washington) plus
judicial circuit numbers. Each block then has region rows (Northwest, Northeast,
Central, Southeast, Southern, Suncoast) and a `State` row built from SUM formulas, and
some blocks carry circuit subtotal rows with formulas. The `RFAs Received` block has an
extra row coded `99` (not in the Lookup county list; presumably unassigned).

## 4. Measures

`Data` sheet blocks (block title in column A, header row below it with `County` then
month dates): `TANF Families`, `TANF Clients`, `TANF Issuance`, `Medicaid Clients (Jan
93 - Jun 98 data includes Federal SSI recipients; Jul 98 to date excludes Federal SSI
recipients)`, `Food Assistance Households`, `Food Assistance Clients`, `Food Assistance
Issuance`, `RFAs Received` (requests for assistance; nothing in the workbook or on its page
limits them to food assistance, and the page describes the workbook as covering cash, Food
Assistance and Medicaid), `Food
Assistance Adults`, `Food Assistance Children`, `Unemployment Compensation Claims`
(ends 2009-07), `Food Assistance "Only" Clients`, `Total Clients (Unduplicated)`, `TANF
Adults`, and a `Miscellaneous` block of approvals. Units: households, clients
(persons), issuance (dollars; from 2002-01), RFAs (count), adults, children (from
2002-02). The `Lookup` element list names them `Food Assistance Households`, `Food
Assistance Clients`, `Food Assistance Issuance`, `RFAs Received`.

## 5. Months available

- Food Assistance Clients and Households: January 1993 to August 2026 (county 1 July
  2025 = 26,648 clients; August 2026 = 19,934). Header columns run on to 2028-05 but are
  empty after the latest month.
- July 2025 present. Latest: August 2026 (checked 2026-10-02). Lag about one month.
  Rechecked 2026-12-04: the latest month is still August 2026; the fetch of 2026-12-03
  returned the bytes archived 2026-10-07. September 2026 is unpublished more than two
  months after it ended, so the lag is not a steady month.
  Fetched again 2026-12-22 (UTC): the workbook, Last-Modified 10 Dec 2026, now has September,
  October and November 2026, and changes no figure the panel holds for January 2023
  to August 2026. November has 2,082,131 persons in 1,184,695 households. October and
  November are `fns_missing`: FNA's file fetched the same day stops at September, where
  Florida's persons and households are 0.9% above it.
- `RFAs Received` rises from 162,257 in October 2026 to 255,587 in November, as printed.
  The block is not limited to food assistance (section 4), and it rises in November and
  December of every year from 2023; this November is its highest month since December 2024.
- St. Lucie's `RFAs Received` for February 2026 is 7,564 (sheet `Data`, row 760, the row of
  county 56), between 3,021 in January and 2,669 in March, in a month when the state's
  count fell from 178,322 to 156,195 and St. Lucie's households ran on evenly (22,545,
  21,929, 21,219). At 2.7 times the mean of the months either side it is the largest
  one-month departure of any county's count from January 2023 on; the next, 2.0 times, is
  in December 2023, when the whole state rose. The workbooks archived 2026-10-07 and
  2026-12-22 print the same figure. The State row is a sum, so it carries the figure and
  cannot test it, and the workbook says nothing of the month. The figure is kept as
  printed and carries `unexplained_spike` (decided 2026-12-24; `parse/fl.py` `SPIKE_CELLS`
  names it, so a workbook printing another stops the parse). The State row's figure for the month
  carries no flag. It may be mistyped, 2,564 for one, or a month's
  backlog entered at once; nothing published says which.

## 6. Hazards

- Official disclaimer on the index page: "This caseload data is for informational
  purposes only. Data may vary from official federal caseload data due to federal
  reporting protocols." Expect FNS gaps.
- Report sheet notes: "*April 2020 issuance amounts include a supplemental benefit
  issuance … for the months of March 2020 and April 2020" and "*August 1, 2021 monthly
  benefits allotments for Food Assistance return to normal". Pre-window only.
- One rolling file overwritten in place; revisions to earlier months are silent. Keep
  vintages and diff.
- Region/circuit/State rows are Excel formulas (`=SUM(OO592:OO597)`); openpyxl returns
  the formula string unless `data_only=True`, and cached values may be stale. Compute
  totals from county rows instead.
- Month header columns extend past the data; latest month must be detected from the
  last non-empty county cell, not from the header.
- County rows are numeric codes, not names; the name map lives in `Lookup`. Miami-Dade
  sorts at 13 under its old name "Dade".
- Fetch: 200 for both user agents; no block. The host also serves `www.` and bare
  `myflfamilies.com`.
- **Suppression:** none found. No text in the workbook or the page mentions withheld
  counts, the parser stops on a blank cell in a published month, and the county rows sum
  to the printed state row for persons, households and applications in every month. The
  applications table prints 1 and 3 (code 99, no county), but the smallest county
  figures are 280 households and 28 applications (Lafayette), so a floor below those
  would not show in the county rows. Checked 2026-12-24 by searching the text of every
  archived file for wording about withheld counts, and by the smallest figures printed.

## 7. Retrieval and structure check

Downloaded with curl and the project agent (HTTP 200, Excel MIME type). `Data` sheet:
1,506 rows × 427 columns. Row 3 `TANF Families` starts the first block; row 4 is its
header `County | 1993-01-01 | 1993-02-01 | …`; rows 5+ hold county codes 1-67 then
region and State rows. The food-assistance blocks start at row 403 (`Food Assistance
Households`, header row 404), row 503 (`Food Assistance Clients`, header 504), row 603
(`Food Assistance Issuance`), row 703 (`RFAs Received`), row 803 (`Food Assistance
Adults`), row 903 (`Food Assistance Children`), row 1103 (`Food Assistance "Only"
Clients`). Each block has 94 or 95 rows: 67 counties, circuit subtotals (formulas),
six regions and `State`. Example row (`Food Assistance Clients`, county 1 Alachua): July
2025 = 26,648; August 2026 = 19,934.

## Parser brief

1. Fetch `documents/57226.xlsx` from the ESS Standard Reports page (confirm the
   "Caseload" link still points there; the numeric id may change); archive vintages.
2. Open `Data` with openpyxl (formulas not needed); walk column A for block titles;
   require the five food-assistance blocks plus `RFAs Received` to exist.
3. Within a block, header row = block row + 1; month = each datetime cell; data rows
   until the first blank A cell; keep rows whose A is an int 1-67; treat text rows
   (regions, State, circuit formulas) as checks only.
4. Latest month = last column where all 67 county cells are numeric; raise on a
   partially filled month.
5. Measures: households, persons (Clients), benefits_usd (Issuance), applications (RFAs
   Received), adults, children; FA-only clients and unduplicated totals optional.
6. County code → name via `Lookup` (cols D-F); name → FIPS by crosswalk (Miami-Dade
   12086).
7. Reconcile persons to FNA Florida; DCF warns totals differ from federal counts.

## Pipeline notes (2026-10-07)

Built from the vintage fetched 2026-10-07 (`data/raw/fl/2026-10-07/57226.xlsx`,
sha256 `6777709d…`, Last-Modified 21 Sep 2026, the same file as the 2026-10-02
check). `snap-panel fetch fl` archives the workbook the index page's "Caseload" link
points at, and the page (from 2026-12-22, only when a document it links or a date it prints changes); `snap-panel parse fl` reads the latest vintage.

**Correction to the parser brief.** Step 3 ("keep rows whose A is an int
1-67") would read the circuit subtotal rows as counties: each block's 20
circuit rows carry the plain integers 1 to 20 in column A (only their month
cells are formulas). The parser takes rows by position instead: the 67 rows
under the header must be codes 1-67 in order, then 1-20, the six regions and
`State`, then code 99 in `RFAs Received` only; anything else raises.

**Cached values.** The archived bytes carry cached values for every formula
row, so the State row is read from them (openpyxl `data_only`). One is an
error: `Food Assistance Children` State for July 2024 caches `#REF!` (circuit
8's formula and the Northeast region inherit it). That row is null with
`not_reported`. Every other State value in the window equals the county sum,
counting code 99 in `RFAs Received` (the State formula includes row 99; code
99 is nonzero in 2023-07, 2025-04 and 2025-06).

**Coverage.** January 2023 to August 2026 (44 months) for every measure; the
header runs on to 2028 with empty cells. 67 counties, equal to the Census 2020
list, plus `fl:state` and `fl:99`. Measures: households, persons (Clients),
benefits_usd (Issuance, cents rounded half up), applications (RFAs Received),
persons_adults, persons_children, persons_fa_only (`Food Assistance "Only"
Clients`; not defined in the workbook or on the page that links it, always at or below
Clients). Adults plus
children exceed Clients by 1 to 25 persons in 290 of the 2,948 county-months
(67 counties, January 2023 to August 2026), between 2 and 24 counties in each
month, so the State row differs in all 43 months that have a children figure. No
component check is made. The `Miscellaneous` block (statewide approvals,
population) is empty in the window. Lookup prints "St Johns" and "St Lucie"
without the period; `crosswalk/fl.py` aliases them.

**Flags.** `state_total` on `fl:state`; `not_reported` on a State cell with no
cached value or an Excel error; `component_mismatch` on a State value that
differs from the county sum (none in this vintage). No new flags.

**Refusals.** A required block title missing or repeated; a month header that
is not a first-of-month date or skips a month; a block whose rows are not the
expected sequence (a county row missing or added, a circuit or region out of
place, a row after State); a month in which some but not all county cells are
filled, or a filled month after an empty one; a county cell that is text,
negative, non-integer, or (issuance) finer than cents; Lookup codes other than
1-67 or a name that is not a Florida county.

**Reconciliation against FNA** (`snap-panel build`, FNA vintage 2026-12-03; 44 months,
January 2023 to August 2026):

| measure | ratio range | months outside 2% (`fns_gap` on persons and households only) |
|---|---|---|
| persons | 0.901-1.014 | 2024-11, 2024-12, 2026-06 |
| households | 0.930-1.015 | 2024-11, 2024-12, 2026-06 |
| benefits_usd | 0.864-1.879 | 2023-07, 2023-08, 2023-09, 2024-04, 2024-06, 2024-11, 2024-12, 2025-10, 2026-02, 2026-07, 2026-08 |

In the months within tolerance DCF's persons run 0.1 to 1.4% above FNA and its households
0.3 to 1.5% above, except January 2023, when DCF is below FNA (persons 1.2%, households 0.4%).
July 2025: persons 2,886,838 vs FNA 2,849,238 (1.0132); households 1,627,312
vs 1,605,158 (1.0138); benefits $527,008,012 vs $520,945,659 (1.0116).

Where the gaps come from, as far as the numbers show: in every benefits gap
except November-December 2024 DCF's series is smooth and FNA's jumps (July
2023 FNA is $280.8M against $527.6M; April 2024 $459.7M; June 2024 $497.0M;
February 2026 $406.8M). In November and December 2024 FNA is higher on all
three measures (FNA persons 11% and 8% higher), the months after Hurricanes Helene and
Milton; disaster SNAP counted by FNA and not in DCF's caseload would explain
it, unconfirmed. Every row of those two months carries `disaster_period`
(decided 2026-10-12). June 2026 FNA households jump 4.5% and persons 3.0% over May while
DCF's fall; FNA's June figure may be preliminary. The October 2025 shutdown
leaves no mark in DCF's issuance (2.4% above FNA; November 0.1% below).
Rechecked 2026-12-04: FNA's June 2026 figure was its first when this was written (headed
Initial in the 2026-10-02 file). It has passed both revisions with persons and households
unchanged (2,358,796 and 1,355,536) and carries no mark in the 2026-12-03 file. The gap
stands at 3.1% on persons and 4.6% on households with `fns_gap`; the cause is unknown.

Nine counties' counts step in October or November 2023 and stay at the new level, with
no flag and nothing from DCF to explain it (kept as a note without a flag, decided
2026-12-22). In October Alachua falls 10.9%
(31,781 to 28,312 persons) while Gilchrist rises 48.3%, Levy 17.8%, Columbia 10.5% and
Lafayette 9.5%. In November Hernando falls 14.7% and Baker 21.8% while Citrus rises
21.6%, Jefferson 59.7% and Levy another 12.8%. The state's total rises 1.4% and falls
1.0% in those two months.

**Open questions.** What code 99 is in RFAs Received. What "Food Assistance
Only" clients excludes (the measure stays in the panel; decided 2026-10-12). Whether DCF's issuance month is the benefit month (it
is assumed). Whether to record DCF's silent revisions by diffing vintages.
