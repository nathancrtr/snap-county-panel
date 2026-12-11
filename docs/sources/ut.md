# Utah (ut) — source verification

Checked 2026-10-15 UTC; the workbook, its record, the DWS page and the about sheet were fetched again on 2026-12-04 UTC, and what that changed is marked "December 2026" below. In the panel from 2026-12-04.

## In brief

Utah (one workbook holding every month, read from 2023-01 to 2026-10; the Department of
Workforce Services' Public Assistance Recipients workbook on Tableau Public) runs above FNA
on persons in all 44 compared months, by 1.96 to 4.10 percent with a median of 3.28, so 43
months carry `fns_gap` on persons; November 2025 (1.96 percent) is the one inside the
tolerance.
Households run the other way: below FNA in 40 of the 44 months, median 0.986, and within 2
percent in 37. July 2025: 179,172 persons against FNA's 173,585 (1.032) and 86,962
households against 88,002 (0.988). Neither the extract nor the DWS about sheet says what a
case or an individual counts or on what date, so the cause of both differences is
unconfirmed. September and October 2026 are `fns_missing`.

Seven months carry `fns_gap` on households. In five of them the state's series moves 1.31
percent or less from the month before while FNA's steps away from its neighbors: March
2023 (0.974; FNA up 4.0 percent in the month), April 2023 (0.963; FNA falls 3.3 percent the
month after), October 2023 (0.965; FNA up 3.6), February 2024 (1.039; FNA down 4.3, then up
7.2) and October 2024 (0.965; FNA up 4.8). In the other two neither series jumps and they
drift apart: October 2025 (0.980; the state down 1.5 percent, FNA up 0.4) and August 2026
(0.969, against FNA's initial figure). No cause is confirmed for any of the seven.

The source prints no benefit dollars. It prints children and no adults; `persons_adults` is
persons less `persons_children`, flagged `derived` (July 2025: 79,188 children, 99,984
adults). The extract gives no age at which a SNAP recipient stops being a child.

The 29 counties sum to `State of Utah` (`ut:state`) in every month and measure of the
window except persons in April 2025, where the state row prints 181,446 and the counties
add to 181,466; that row and its derived adults carry `component_mismatch`. The panel's
state sum is the counties'.

Decisions (2026-12-03, and 2026-12-04 for the workbook's record):

- `tableauhyperapi` is a core dependency. The extract is a Hyper database, which nothing
  else in the project can read, and the package ships the `hyperd` binary that reads it
  (Apache-2.0; wheels for macOS, Linux and Windows).
- The workbook is stored as served, whole, and only when its data changed (Kentucky's
  rule): the zip is packaged anew on every request, so the fetcher compares the sha256 of
  the extract inside it with the newest archived copy's and stores nothing when they are
  equal. This replaces the brief's "archive the `.hyper` member".
- Tableau Public's record of the workbook (`single_workbook.json`) is archived beside each
  stored workbook, though no parser reads it: its `lastPublishDate` is when DWS published
  that vintage, and Tableau Public replaces the record with each publication, so no other
  copy of it is kept anywhere. AGENTS.md's rule that `data/raw/` holds pipeline inputs only
  admits a record that dates an input and exists nowhere else, and this is the case it
  names (decided 2026-12-04).
- `persons_adults` is derived as above, as Missouri and Oregon do.
- The window starts in January 2023. The archived workbook holds every month from July
  2012; before the window the state row and the counties part by thousands of cases in
  some months (section 6).
- `fetch ut` is to join the weekly scheduled fetch, since each republication replaces the
  last and nothing else keeps a vintage. This is decided and not yet done: the job changes
  after the pending state pull requests merge, and issue #7 tracks it. Until then a copy is
  archived only when someone runs `fetch ut` by hand, and a month DWS publishes and then
  replaces before that is lost.
- The program label is matched without regard to case, as the extract's own collation
  matches it (section 4).

## 1. Index and file discovery

- Landing page: https://jobs.utah.gov/wi/data/misstats/pubassist/ ("Public Assistance Recipients", Utah Department of Workforce Services (DWS), Workforce Research & Analysis menu, under "Workforce Statistics"). It embeds a Tableau Public workbook three times, once each for desktop, tablet and phone: `PublicAssist_extended/PublicAssistance`, `PublicAssist_extended_tablet/PublicAssistance` and `PublicAssist_extended_phone/ShareofCounty_Assistance` (from `<param name="name" ...>` in the page source). The page links a help sheet, https://jobs.utah.gov/wi/resources/handouts/downloadtableau.pdf ("Downloading Tableau Data", 200, 238,372 bytes; not read).
- Workbook metadata: https://public.tableau.com/profile/api/single_workbook/PublicAssist_extended (200, JSON) gives `"authorDisplayName":"Utah DWS Management Information Systems"`, `"authorProfileName":"mpjensen"`, `"allowDataAccess":true`, `"firstPublishDate":1428933644030` (2015-04-13) and `"lastPublishDate":1790866242332` (2026-10-01 14:50 UTC). December 2026: `"lastPublishDate":1796145886621` (2026-12-01 17:24 UTC), `"revision":"25.0"`; the record also carries a `viewCount`, so its bytes are not stable between requests.
- **The reliable route is the whole-workbook download**: https://public.tableau.com/workbooks/PublicAssist_extended.twb (200, `content-type: application/x-twb`, `content-disposition: attachment; filename="workbook"`). Despite the `.twb` URL the body is a packaged workbook (a zip, i.e. `.twbx`) that contains the data extract with the full monthly history. One stable URL; there are no per-month files.
- The workbook's own text says "Updated: Oct 1st, 2026" and "Next update:  Nov 1, 2026", so it is republished monthly around the 1st. December 2026: "Updated: Dec 1st, 2026" and "Next update:  Jan 1, 2027". The copy between the two, if DWS published one about November 1, was not fetched by this project.
- December 2026: the page's three embeds name three workbooks (`PublicAssist_extended`, `PublicAssist_extended_tablet`, `PublicAssist_extended_phone`); only the first was downloaded. The fetcher checks on every run that the page still embeds `PublicAssist_extended/`.
- Not usable: per-view CSV export (`https://public.tableau.com/views/PublicAssist_extended/PublicAssistance.csv`, also `ShareofCounty_Assistance.csv`) redirects to `https://public.tableau.com/app/profile/mpjensen/viz/PublicAssist_extended/PublicAssistance.csv` and returns 404 with both user agents. The viz page `https://public.tableau.com/views/PublicAssist_extended/PublicAssistance?:embed=y&:showVizHome=no` returns 200 (6,765 bytes) but its `tsConfigContainer` is empty. It is a JavaScript app with no session data in the HTML.

## 2. Format

Tableau packaged workbook (zip) with three members (names, sizes and timestamps from the zip directory):

| member | bytes | zip timestamp |
|---|---|---|
| `Data/Public Assistance/HEAT (TableauLegislative).hyper` | 65,536 | 2026-10-01 08:37:04 |
| `Data/Public Assistance/Public Assistance (TableauLegislative).hyper` | 655,360 | 2026-10-01 08:39:06 |
| `PublicAssist_extended.twb` | 129,789 | 2026-10-15 06:04:40 |

December 2026 (the copy archived at `data/raw/ut/2026-12-04/PublicAssist_extended.twbx`): the same three members, the two extracts stamped 2026-12-01 09:53:38 and 09:55:38 and still 65,536 and 655,360 bytes, the `.twb` 129,855 bytes and stamped with the request time.

The SNAP data is in the second member, a Tableau Hyper database with one table, `"Extract"."Extract"`, of 20,402 rows (20,642 in December 2026). It has no text layer: reading it needs a Hyper reader. `tableauhyperapi` 0.0.26784 (run through `uv run --no-project --with tableauhyperapi`) read it without trouble; the project now depends on it (0.0.27579 in the lockfile). The parser copies the member to a temporary directory and starts `hyperd` with telemetry off and `log_config` empty, without which it writes a `hyperd.log` into the working directory. The HEAT extract is a separate annual series (`Funding Year`, `Data type`, `Area`, `Customer Type`, `Data`, `Federal Allotment`, ...; first row `Date(2005, 1, 1), 'Historical', 'State', 'Total Households Served', 32861, ...`), unrelated to SNAP. No PDF, xlsx or CSV of the county series was found on jobs.utah.gov.

Worksheets in the `.twb`: `Filled Map`, `Households`, `Recipient Counts`, `Sheet 8`, `Statewide`; dashboard `Public Assistance`. Captions include "Recipients as a Share of County Population", "Recipient Counts by County", "Households by Month," and "Source: Utah Department of Workforce Services, U.S. Census Bureau."

## 3. Geography

Column `COUNTY_NAME`: 29 county names plus `State of Utah`. SNAP has exactly 30 rows in every month (5,160 rows over 172 months in December 2026); the other three programs do not (Child Care 5,163 rows, Financial Assistance 5,158, Medical 5,161), which was not looked into. The names are Beaver, Box Elder, Cache, Carbon, Daggett, Davis, Duchesne, Emery, Garfield, Grand, Iron, Juab, Kane, Millard, Morgan, Piute, Rich, Salt Lake, San Juan, Sanpete, Sevier, Summit, Tooele, Uintah, Utah, Wasatch, Washington, Wayne and Weber. Each is a plain county name, so the mapping to Census counties is one to one by name. There are no sub-county units, no unit that spans counties, and no "unknown" or out-of-state row.

Column `ESA` (DWS Economic Service Area: Bear River, Castle Country, Central Utah, Mountainland, Southeast, Southwest, Uintah Basin, Wasatch Front North, Wasatch Front South, and `State` for the state row) is a grouping of whole counties. It is not a stable key: Wayne is `Central Utah` in all 170 SNAP months, but one Child Care row (202010) tags it `Southwest`. Key on county name, not ESA.

`State of Utah` is a statewide row, not a separate unit. It usually equals the county sum but not always (see §6).

## 4. Measures

Hyper columns verbatim: `YEAR`, `MONTH_ID`, `MONTH_CAPTION`, `ESA`, `COUNTY_NAME`, `BENEFIT_TYPE`, `NUM_CASES`, `NUM_INDIVIDUALS`, `NUM_CHILDREN`, `Annual Estimate`, `Percent_Individuals`, `Note`. The `.twb` captions these "Num Cases", "Num Individuals", "Num Children", "Month Caption", "County Name" and "Benefit Type".

- `BENEFIT_TYPE` values: `Child Care`, `Financial Assistance`, `Medical`, `SNAP (Food Stamps)`. Keep only `SNAP (Food Stamps)`.
- December 2026: the four text columns (`ESA`, `COUNTY_NAME`, `BENEFIT_TYPE`, `Note`) carry the collation `en_US_CI`, which ignores case, so an SQL `=` or `GROUP BY` on them hides spelling variants. Read as bytes, `BENEFIT_TYPE` has six values: the four above, `sNAP (Food Stamps)` on one row (State of Utah, April 2018: 79,934 cases, 193,732 individuals, 100,966 children) and `child Care` on seven rows (August 2017 to February 2018, all zeros). The counts above (30 SNAP rows a month) include the April 2018 row. The parser compares the label without case, as the extract does, and refuses any label outside the four. County names have no such variants.
- `NUM_CASES` = SNAP cases (households; the dashboard titles the chart "Households by Month"). `NUM_INDIVIDUALS` = recipients (persons). `NUM_CHILDREN` = child recipients. The extract carries no age definition for SNAP; the only `Note` text is for Child Care.
- `Annual Estimate` = county population (the denominator: July 2025 state 179,172 / 3,205,958 = 0.05589 = `Percent_Individuals`). It is not a SNAP measure.
- No benefit dollars by county.
- The about sheet https://jobs.utah.gov/wi/data/misstats/pubassist/aboutpubassist.pdf (200, 56,930 bytes, 1 page) names the source system, "System:eREP–DWSEligibilityServicesDivision", and says "LastUpdated:January31,2024". It describes the program only as "SNAP/Foodstampprogram." and does not say whether counts are month-end, unduplicated or issuance-based. December 2026: the same 56,930 bytes (`last-modified` 2024-09-28), read again; it gives no counting rule and no age for children.

## 5. Months

All from the extract downloaded 2026-10-15, except where December 2026 is named.

- December 2026: `MONTH_ID` 201207 to 202610, 172 months with no gaps, 30 SNAP rows in each and no null measure. State of Utah: September 2026 71,689 cases, 148,052 individuals, 65,634 children; October 2026 (latest) 72,008 / 148,635 / 65,736. The panel window, January 2023 to October 2026, is 46 months. Every cell this note quotes from the October copy (July 2025, January 2023, January, June and August 2026, Beaver in August 2019, October 2019, and the December 2022, October 2022 and June 2014 state rows and county sums) is the same in the December copy.

- SNAP: `MONTH_ID` 201207 to 202608, 170 distinct months, which is every month in that span with no gaps. 30 rows in every month and no null measures. `MONTH_CAPTION` is the first of the month and agrees with `MONTH_ID` on every SNAP row.
- July 2025: present. State of Utah 86,962 cases, 179,172 individuals, 79,188 children.
- 2026: January through August present. State of Utah rows: January 2026 79,829 cases, 162,998 individuals, 71,170 children; June 2026 73,423 / 151,283 / 66,851; August 2026 (latest) 72,174 / 149,137 / 66,130. January 2023 (window start): 77,508 / 163,947 / 75,392.
- Panel window January 2023 to August 2026: 44 months, all present.

## 6. Hazards

- **Fetch.** jobs.utah.gov and public.tableau.com answered the project user agent (200) for everything used here; no browser agent was needed. The 404 page that public.tableau.com serves for the `.csv` URL loads an AWS WAF captcha script (`c17315bd03da.edge.captcha-sdk.awswaf.com`), so a challenge on the public.tableau.com side is possible, though none was met. Several jobs.utah.gov pages linked from its own `/wi/data/` page return 500 or 404 with both agents (`/wi/data/vizcentral/index.html`, `/wi/data/demographic/index.html`, `/wi/pubs/specialreports.html`). `http://jobs.utah.gov/wi/statewide/benefitreport.pdf`, linked from inside the workbook, returns 500.
- **Overwritten in place; one vintage only.** The workbook is republished monthly at the same URL with the whole history. Any revision of a past month silently replaces the old value. The zip is repackaged on each request (`last-modified` equals the request time; the inner `.twb` timestamp was 2026-10-15 06:04), so the zip's hash changes even when the data does not. **Hash the `.hyper` member**, not the download. December 2026: two downloads 57 seconds apart were both 310,496 bytes with different sha256 (`192580ba…`, `aad45bd1…`); all three members' bytes were identical between them, and only the `.twb` member's timestamp differed. Spot check of history stability: a Salt Lake Tribune article of 2019-12-06 (`davidson2019`, https://sltrib.com/news/politics/2019/12/06/just-utahns-may-be-among) quotes DWS: "As of October, 170,190 Utahns were receiving SNAP assistance ... That included 2,951 in San Juan County." The current extract has exactly 170,190 (state) and 2,951 (San Juan) for 201910.
- **Wayback.** CDX for `public.tableau.com/workbooks/PublicAssist_extended` (prefix) returned no captures, so no older vintage exists for revision checks. CDX for `jobs.utah.gov/wi/data/misstats/pubassist/` has captures from 2019-02-09 (HTML landing pages only).
- **State row ≠ county sum in some months.** Within the window (2023-01 to 2026-08), cases and children match in every month, and individuals match in every month except 2025-04, where the state row has 181,446 individuals against a county sum of 181,466. Before the window there are larger breaks, e.g. 202212 state 73,815 cases against a county sum of 77,395, 202210 69,371 against 75,605, and 2012–2015 discrepancies of up to about 1,700 cases (201406 state 94,876 against sum 93,157). Use county rows and flag the state row. December 2026: 37 of the 172 months have a state row that differs from the county sum on some measure, 31 of them from July 2012 to January 2015, then 202101, 202108, 202112, 202210, 202212 and 202504.
- **No suppression.** The smallest SNAP values in the whole series are 7 cases, 14 individuals and 3 children. Daggett is the smallest county (July 2025: 14 cases, 29 individuals, 14 children). December 2026: still 7, 14 and 3; inside the window the smallest are Daggett's 12 cases, 17 individuals and 3 children in April 2026. No SNAP cell is zero or null. The parser would read a printed zero as zero, and a county-month whose individuals are all children as 0 adults. A null, negative or fractional count, or more children than individuals, in any one county-month of the window stops the whole parse, households and persons included, rather than nulling that one cell; this is deliberate (refuse rather than guess), and no such cell exists today.
- **Definitional difference from FNA.** Against the FNA file archived 2026-10-02 this note had July 2025 at 0.988 on households and 1.032 on persons, and June 2026 at 0.985 and 1.038. FNA's figures for those two months are unchanged in the file archived 2026-12-03 (88,002 and 173,585; 74,504 and 145,780). The whole window, from the panel built on that file, is under *In brief*: persons 1.96 to 4.10 percent above FNA in every month, households below FNA in 40 of 44 months. That opposite-sign gap suggests a different counting rule (for example, counting all members on an eREP case rather than SNAP-eligible participants, or a different reference date). It is unconfirmed; the about sheet does not say.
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

December 2026, the archived copy: `data/raw/ut/2026-12-04/PublicAssist_extended.twbx`, 310,496 bytes, sha256 `929cd93e56c36985d15ab72d3ee3e48dd416afc0e1002d703ecab4e34204fdf9`, fetched with the project agent (200, `content-type: application/x-twb`). Member `Data/Public Assistance/Public Assistance (TableauLegislative).hyper`: 655,360 bytes, sha256 `79acc4e8fcf042f184838e8383b6c9130d94e2a1ae3680772b7b6606f667f42a`. The table definition is the one above. July 2025 reads as above, with `['Daggett', 14, 29, 14]`; January 2023 `['Beaver', 214, 499, 237]` and `['State of Utah', 77508, 163947, 75392]`; April 2025 `['State of Utah', 88162, 181446, 80104]`; October 2026 `['Daggett', 19, 27, 7]`, `['Utah', 9800, 22652, 10901]`, `['State of Utah', 72008, 148635, 65736]`.

## Parser brief

As first written, 2026-10-15. Three points were changed by the decisions under *In brief*: the workbook is archived whole and only when its extract's hash is new (step 1), `persons_adults` is derived (step 5), and the `BENEFIT_TYPE` vocabulary is compared without case (step 7). `parse ut` reads the newest archived workbook and prints the cells that differ from the workbook archived before it. It refuses the workbook when it lacks a cell that any earlier archived copy holds (a republication cut short at the end), naming the months, unless given `--allow-fewer`.

1. Fetch https://public.tableau.com/workbooks/PublicAssist_extended.twb with the project agent. Also save https://public.tableau.com/profile/api/single_workbook/PublicAssist_extended (its `lastPublishDate` is the vintage stamp). Unzip, and archive the `.hyper` member keyed by its own sha256. A new hash means a new vintage, and every month in it should be compared with the previous vintage to log revisions.
2. Read `"Extract"."Extract"` with `tableauhyperapi` (a new dependency; it ships its own `hyperd` binary). Filter `BENEFIT_TYPE = 'SNAP (Food Stamps)'` and `MONTH_ID >= 202301`.
3. Month from `MONTH_ID` (YYYYMM); assert `MONTH_CAPTION` is the first of that month and `YEAR` agrees.
4. Expect exactly 29 county rows plus `State of Utah` per month; refuse unknown names, duplicates, nulls or negative counts. Map county name to Census county FIPS by name; ignore `ESA`.
5. Measures: `NUM_CASES` → `households`, `NUM_INDIVIDUALS` → `persons`, `NUM_CHILDREN` → `persons_children`. Drop `Annual Estimate` and `Percent_Individuals`.
6. Emit `State of Utah` as `ut:state` with `state_total`; set `component_mismatch` where it differs from the county sum (2025-04 persons is the one known case in the window).
7. Refuse a changed column list or a changed `BENEFIT_TYPE` vocabulary.
