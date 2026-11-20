# Utah (ut) — source verification

Checked 2026-10-15 UTC.

## 1. Index and file discovery

- Landing page: https://jobs.utah.gov/wi/data/misstats/pubassist/ ("Public Assistance Recipients", Utah Department of Workforce Services (DWS), Workforce Research & Analysis menu, under "Workforce Statistics"). It embeds a Tableau Public workbook three times, once each for desktop, tablet and phone: `PublicAssist_extended/PublicAssistance`, `PublicAssist_extended_tablet/PublicAssistance` and `PublicAssist_extended_phone/ShareofCounty_Assistance` (from `<param name="name" ...>` in the page source). The page links a help sheet, https://jobs.utah.gov/wi/resources/handouts/downloadtableau.pdf ("Downloading Tableau Data", 200, 238,372 bytes; not read).
- Workbook metadata: https://public.tableau.com/profile/api/single_workbook/PublicAssist_extended (200, JSON) gives `"authorDisplayName":"Utah DWS Management Information Systems"`, `"authorProfileName":"mpjensen"`, `"allowDataAccess":true`, `"firstPublishDate":1428933644030` (2015-04-13) and `"lastPublishDate":1790866242332` (2026-10-01 14:50 UTC).
- **The reliable route is the whole-workbook download**: https://public.tableau.com/workbooks/PublicAssist_extended.twb (200, `content-type: application/x-twb`, `content-disposition: attachment; filename="workbook"`). Despite the `.twb` URL the body is a packaged workbook (a zip, i.e. `.twbx`) that contains the data extract with the full monthly history. One stable URL; there are no per-month files.
- The workbook's own text says "Updated: Oct 1st, 2026" and "Next update:  Nov 1, 2026", so it is republished monthly around the 1st.
- Not usable: per-view CSV export (`https://public.tableau.com/views/PublicAssist_extended/PublicAssistance.csv`, also `ShareofCounty_Assistance.csv`) redirects to `https://public.tableau.com/app/profile/mpjensen/viz/PublicAssist_extended/PublicAssistance.csv` and returns 404 with both user agents. The viz page `https://public.tableau.com/views/PublicAssist_extended/PublicAssistance?:embed=y&:showVizHome=no` returns 200 (6,765 bytes) but its `tsConfigContainer` is empty. It is a JavaScript app with no session data in the HTML.

## 2. Format

Tableau packaged workbook (zip) with three members (names, sizes and timestamps from the zip directory):

| member | bytes | zip timestamp |
|---|---|---|
| `Data/Public Assistance/HEAT (TableauLegislative).hyper` | 65,536 | 2026-10-01 08:37:04 |
| `Data/Public Assistance/Public Assistance (TableauLegislative).hyper` | 655,360 | 2026-10-01 08:39:06 |
| `PublicAssist_extended.twb` | 129,789 | 2026-10-15 06:04:40 |

The SNAP data is in the second member, a Tableau Hyper database with one table, `"Extract"."Extract"`, of 20,402 rows. It has no text layer: reading it needs a Hyper reader. `tableauhyperapi` 0.0.26784 (run through `uv run --no-project --with tableauhyperapi`) read it without trouble. The HEAT extract is a separate annual series (`Funding Year`, `Data type`, `Area`, `Customer Type`, `Data`, `Federal Allotment`, ...; first row `Date(2005, 1, 1), 'Historical', 'State', 'Total Households Served', 32861, ...`), unrelated to SNAP. No PDF, xlsx or CSV of the county series was found on jobs.utah.gov.

Worksheets in the `.twb`: `Filled Map`, `Households`, `Recipient Counts`, `Sheet 8`, `Statewide`; dashboard `Public Assistance`. Captions include "Recipients as a Share of County Population", "Recipient Counts by County", "Households by Month," and "Source: Utah Department of Workforce Services, U.S. Census Bureau."

## 3. Geography

Column `COUNTY_NAME`: 29 county names plus `State of Utah` (30 rows per benefit type per month). The names are Beaver, Box Elder, Cache, Carbon, Daggett, Davis, Duchesne, Emery, Garfield, Grand, Iron, Juab, Kane, Millard, Morgan, Piute, Rich, Salt Lake, San Juan, Sanpete, Sevier, Summit, Tooele, Uintah, Utah, Wasatch, Washington, Wayne and Weber. Each is a plain county name, so the mapping to Census counties is one to one by name. There are no sub-county units, no unit that spans counties, and no "unknown" or out-of-state row.

Column `ESA` (DWS Economic Service Area: Bear River, Castle Country, Central Utah, Mountainland, Southeast, Southwest, Uintah Basin, Wasatch Front North, Wasatch Front South, and `State` for the state row) is a grouping of whole counties. It is not a stable key: Wayne is `Central Utah` in all 170 SNAP months, but one Child Care row (202010) tags it `Southwest`. Key on county name, not ESA.

`State of Utah` is a statewide row, not a separate unit. It usually equals the county sum but not always (see §6).

## 4. Measures

Hyper columns verbatim: `YEAR`, `MONTH_ID`, `MONTH_CAPTION`, `ESA`, `COUNTY_NAME`, `BENEFIT_TYPE`, `NUM_CASES`, `NUM_INDIVIDUALS`, `NUM_CHILDREN`, `Annual Estimate`, `Percent_Individuals`, `Note`. The `.twb` captions these "Num Cases", "Num Individuals", "Num Children", "Month Caption", "County Name" and "Benefit Type".

- `BENEFIT_TYPE` values: `Child Care`, `Financial Assistance`, `Medical`, `SNAP (Food Stamps)`. Keep only `SNAP (Food Stamps)`.
- `NUM_CASES` = SNAP cases (households; the dashboard titles the chart "Households by Month"). `NUM_INDIVIDUALS` = recipients (persons). `NUM_CHILDREN` = child recipients. The extract carries no age definition for SNAP; the only `Note` text is for Child Care.
- `Annual Estimate` = county population (the denominator: July 2025 state 179,172 / 3,205,958 = 0.05589 = `Percent_Individuals`). It is not a SNAP measure.
- No benefit dollars by county.
- The about sheet https://jobs.utah.gov/wi/data/misstats/pubassist/aboutpubassist.pdf (200, 56,930 bytes, 1 page) names the source system, "System:eREP–DWSEligibilityServicesDivision", and says "LastUpdated:January31,2024". It describes the program only as "SNAP/Foodstampprogram." and does not say whether counts are month-end, unduplicated or issuance-based.

## 5. Months

All from the extract downloaded 2026-10-15.

- SNAP: `MONTH_ID` 201207 to 202608, 170 distinct months, which is every month in that span with no gaps. 30 rows in every month and no null measures. `MONTH_CAPTION` is the first of the month and agrees with `MONTH_ID` on every SNAP row.
- July 2025: present. State of Utah 86,962 cases, 179,172 individuals, 79,188 children.
- 2026: January through August present. State of Utah rows: January 2026 79,829 cases, 162,998 individuals, 71,170 children; June 2026 73,423 / 151,283 / 66,851; August 2026 (latest) 72,174 / 149,137 / 66,130. January 2023 (window start): 77,508 / 163,947 / 75,392.
- Panel window January 2023 to August 2026: 44 months, all present.

## 6. Hazards

- **Fetch.** jobs.utah.gov and public.tableau.com answered the project user agent (200) for everything used here; no browser agent was needed. The 404 page that public.tableau.com serves for the `.csv` URL loads an AWS WAF captcha script (`c17315bd03da.edge.captcha-sdk.awswaf.com`), so a challenge on the public.tableau.com side is possible, though none was met. Several jobs.utah.gov pages linked from its own `/wi/data/` page return 500 or 404 with both agents (`/wi/data/vizcentral/index.html`, `/wi/data/demographic/index.html`, `/wi/pubs/specialreports.html`). `http://jobs.utah.gov/wi/statewide/benefitreport.pdf`, linked from inside the workbook, returns 500.
- **Overwritten in place; one vintage only.** The workbook is republished monthly at the same URL with the whole history. Any revision of a past month silently replaces the old value. The zip is repackaged on each request (`last-modified` equals the request time; the inner `.twb` timestamp was 2026-10-15 06:04), so the zip's hash changes even when the data does not. **Hash the `.hyper` member**, not the download. Spot check of history stability: a Salt Lake Tribune article of 2019-12-06 (https://sltrib.com/news/politics/2019/12/06/just-utahns-may-be-among) quotes DWS: "As of October, 170,190 Utahns were receiving SNAP assistance ... That included 2,951 in San Juan County." The current extract has exactly 170,190 (state) and 2,951 (San Juan) for 201910.
- **Wayback.** CDX for `public.tableau.com/workbooks/PublicAssist_extended` (prefix) returned no captures, so no older vintage exists for revision checks. CDX for `jobs.utah.gov/wi/data/misstats/pubassist/` has captures from 2019-02-09 (HTML landing pages only).
- **State row ≠ county sum in some months.** Within the window (2023-01 to 2026-08), cases and children match in every month, and individuals match in every month except 2025-04, where the state row has 181,446 individuals against a county sum of 181,466. Before the window there are larger breaks, e.g. 202212 state 73,815 cases against a county sum of 77,395, 202210 69,371 against 75,605, and 2012–2015 discrepancies of up to about 1,700 cases (201406 state 94,876 against sum 93,157). Use county rows and flag the state row.
- **No suppression.** The smallest SNAP values in the whole series are 7 cases, 14 individuals and 3 children. Daggett is the smallest county (July 2025: 14 cases, 29 individuals, 14 children).
- **Definitional difference from FNA.** FNA state data (`FY25.xlsx` and `FY26.xlsx` from the project's archived `data/raw/fns_state_monthly/2026-10-02/snap-zip-fy69tocurrent-9.zip`, sheet SWRO, "P-EBT/Other Excluded", columns "Household" / "Persons"):

  | month | DWS cases | FNA households | ratio | DWS individuals | FNA persons | ratio |
  |---|---|---|---|---|---|---|
  | 2025-07 | 86,962 | 88,002 | 0.988 | 179,172 | 173,585 | 1.032 |
  | 2026-06 | 73,423 | 74,504 | 0.985 | 151,283 | 145,780 | 1.038 |

  Cases run about 1.2–1.5% below FNA households, while individuals run about 3.2–3.8% above FNA persons. That opposite-sign gap suggests a different counting rule (for example, counting all members on an eREP case rather than SNAP-eligible participants, or a different reference date). It is unconfirmed; the about sheet does not say. Expect `fns_gap` on persons at a 2% tolerance.
- The `Note` and ESA columns differ by benefit type; filter on `BENEFIT_TYPE` before anything else.

## 7. Download check

`PublicAssist_extended.twb` from https://public.tableau.com/workbooks/PublicAssist_extended.twb via curl with the project agent on 2026-10-15: 307,473 bytes, a zip (`file`: "Zip archive data ... last modified Oct 01 2026 08:37:04"), sha256 `5032761e4350ead8d2b0b3fdb2cc106ce0f77e9fa3f824d9bbde791e397da3b9` (this hash will differ per request, see §6). Member `Data/Public Assistance/Public Assistance (TableauLegislative).hyper`: 655,360 bytes, sha256 `47ae8fb362e0c4060c4b32367b6800eafe243d859a3ca6969e2db2aa1aaa4652`.

Table definition as printed by `tableauhyperapi`:

```
"Extract"."Extract" [('YEAR', 'BIG_INT'), ('MONTH_ID', 'BIG_INT'), ('MONTH_CAPTION', 'DATE'), ('ESA', 'TEXT'), ('COUNTY_NAME', 'TEXT'), ('BENEFIT_TYPE', 'TEXT'), ('NUM_CASES', 'BIG_INT'), ('NUM_INDIVIDUALS', 'BIG_INT'), ('NUM_CHILDREN', 'BIG_INT'), ('Annual Estimate', 'BIG_INT'), ('Percent_Individuals', 'DOUBLE'), ('Note', 'TEXT')]
```

First rows (`SELECT * ... LIMIT 5`) include:

```
[2019, 201908, Date(2019, 8, 1), 'Southwest', 'Beaver', 'SNAP (Food Stamps)', 209, 517, 269, 6463, 0.07999381092371964, None]
```

July 2025 SNAP rows (`COUNTY_NAME, NUM_CASES, NUM_INDIVIDUALS, NUM_CHILDREN, Annual Estimate, Percent_Individuals, MONTH_CAPTION`):

```
['Beaver', 215, 506, 234, 6710, 0.07540983606557378, Date(2025, 7, 1)]
['Salt Lake', 36355, 70799, 30083, 1160437, 0.06101063651021124, Date(2025, 7, 1)]
['State of Utah', 86962, 179172, 79188, 3205958, 0.05588719502875584, Date(2025, 7, 1)]
['Weber', 9726, 18618, 7733, 260213, 0.07154907710222011, Date(2025, 7, 1)]
```

June 2026: `['Daggett', 13, 22, 6]`, `['Piute', 42, 94, 42]`, `['Rich', 21, 63, 35]`, `['State of Utah', 73423, 151283, 66851]`.

## Parser brief

1. Fetch https://public.tableau.com/workbooks/PublicAssist_extended.twb with the project agent. Also save https://public.tableau.com/profile/api/single_workbook/PublicAssist_extended (its `lastPublishDate` is the vintage stamp). Unzip, and archive the `.hyper` member keyed by its own sha256. A new hash means a new vintage, and every month in it should be compared with the previous vintage to log revisions.
2. Read `"Extract"."Extract"` with `tableauhyperapi` (a new dependency; it ships its own `hyperd` binary). Filter `BENEFIT_TYPE = 'SNAP (Food Stamps)'` and `MONTH_ID >= 202301`.
3. Month from `MONTH_ID` (YYYYMM); assert `MONTH_CAPTION` is the first of that month and `YEAR` agrees.
4. Expect exactly 29 county rows plus `State of Utah` per month; refuse unknown names, duplicates, nulls or negative counts. Map county name to Census county FIPS by name; ignore `ESA`.
5. Measures: `NUM_CASES` → `households`, `NUM_INDIVIDUALS` → `persons`, `NUM_CHILDREN` → `persons_children`. Drop `Annual Estimate` and `Percent_Individuals`.
6. Emit `State of Utah` as `ut:state` with `state_total`; set `component_mismatch` where it differs from the county sum (2025-04 persons is the one known case in the window).
7. Refuse a changed column list or a changed `BENEFIT_TYPE` vocabulary.
