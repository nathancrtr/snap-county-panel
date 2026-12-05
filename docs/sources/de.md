# Delaware (de) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US).

**Result: Delaware's SNAP agency publishes no monthly county counts.** The
Division of Social Services (DSS, within DHSS) publishes no sub-state SNAP
counts on its current site, and none were found in the Wayback Machine's copy
of its old site. The only sub-state series found from the state or a third party
is an annual table: KIDS COUNT in Delaware's SNAP participation by **ZIP code**, labeled
"November <YYYY>", for 2017 to 2025, with DHSS as its data source. FNA's own
county file (form FNS-388A, source `fns_county_biannual`, archived 2026-10-02)
prints Delaware's three counties for every January and July from January 2015
to July 2025: persons, households and benefits. It covers two months a year and
stops at July 2025, so it does not make Delaware a panel state; it does give the
July 2025 baseline by county (section 5). Status
`annual_only`.

## 1. Index and file discovery

- **DSS (the SNAP agency).** Landing page https://dhss.delaware.gov/dss/ (200);
  SNAP page https://dhss.delaware.gov/dss/division-of-social-services/snap/
  (200); publications https://dhss.delaware.gov/dss/division-of-social-services/forms-and-publications/
  (200). The site is WordPress. Neither the landing page nor the publications
  page links any statistics or caseload page or file; the publications page
  links forms, the TANF state plan and
  `/wp-content/uploads/sites/2/2026/06/SNAP-Employment-and-Training-State-Plan-FFY2025.pdf`.
  The DSS page sitemap https://dhss.delaware.gov/dss/wp-sitemap-posts-page-1.xml
  lists 26 pages and none is a reports or statistics page; the post sitemap
  holds only `/dss/hello-world/`.
- The WordPress REST API is closed: `https://dhss.delaware.gov/dss/wp-json/wp/v2/pages?search=statistics`
  (and `media?search=snap`, `media?search=caseload` and others) return 401
  `{"code":"rest_not_logged_in","message":"REST API restricted to authenticated users."}`.
- **DHSS-wide.** https://dhss.delaware.gov/office-of-the-secretary/publications/
  links budget-hearing PDFs, among them
  `https://dhss.delaware.gov/wp-content/uploads/2025/03/dss2026hearing.pdf`,
  which returned **404** (an HTML page of 258,411 bytes) on 2026-10-15. Not
  examined further.
- **Old DSS site (pre-2025, `dhss.delaware.gov/dhss/dss/`)**, via Wayback CDX
  `http://web.archive.org/cdx/search/cdx?url=dhss.delaware.gov/dhss/dss/&matchType=prefix&collapse=urlkey&output=json`
  (1,595 distinct URLs). Its "Reports & Statistics" page, `repstats.html`,
  was last captured with status 200 on 2025-05-26
  (http://web.archive.org/web/20250525020513id_/https://dhss.delaware.gov/dhss/dss/repstats.html).
  It lists only TANF ACF-202 caseload reduction credit reports (FFY 2012 to
  2015), TANF activity summaries from 2011 and a 2015 child care market rate
  study, and **no SNAP figures**. From 2025-06-08 it is a 301. The rest of the
  old tree has TANF statistics pages for 2002 to 2007 (`tanfstats/…`), SNAP
  flyers and fact sheets (`SNAPFacts1.29.19.pdf`), but no SNAP caseload file.
- The new DSS uploads folder in Wayback (`dhss.delaware.gov/wp-content/uploads/sites/2/`,
  183 distinct URLs) holds no caseload or statistics file.
- **State open data.** The Socrata catalog
  `https://api.us.socrata.com/api/catalog/v1?domains=data.delaware.gov&q=SNAP`
  returns 0 results. Searches for "food" and "social services" return Food
  Bank of Delaware datasets and Medicaid enrollment, but no SNAP dataset.
- **Third-party, sourced from DHSS (the only sub-state series found from the
  state or a third party).** KIDS COUNT Data Center table 7485, "Child and adult participation in
  Supplemental Nutrition Assistance Program":
  https://datacenter.aecf.org/data/tables/7485-child-and-adult-participation-in-supplemental-nutrition-assistance-program?loc=9&loct=2 .
  Its raw-data link is `https://datacenter.aecf.org/rawdata.axd?ind=7485&loc=9`.
- **A misattribution to avoid.** Web search summaries repeatedly give
  "SNAP counts by county as of July 2021: New Castle 50,994, Kent 19,034,
  Sussex 18,629, total 88,657" and cite `https://dhss.delaware.gov/dcss/repstats`.
  That URL is 404 now. The Wayback capture
  (http://web.archive.org/web/20250329160957id_/https://dhss.delaware.gov/dhss/dcss/repstats.html)
  shows these are **"NUMBER OF OPEN (IV-D) CHILD SUPPORT CASES IN DELAWARE'S
  CHILD SUPPORT SYSTEM (DCSS)"**, not SNAP.

## 2. Format

- DSS: nothing to describe; no SNAP statistics are published.
- KIDS COUNT 7485: an xlsx download (`Child and adult participation in
  Supplemental Nutrition Assistance Program.xlsx`), one sheet `Kidscount
  Export`, in long format. There is also an HTML table view.

## 3. Geography

- KIDS COUNT 7485 offers only "For the State" and "By Zip Codes". The workbook
  has 70 ZIP codes plus `Delaware`, and **no county rows**. Delaware has three
  counties (New Castle, Kent, Sussex). Turning ZIPs into counties would need a
  ZIP/ZCTA-to-county crosswalk, and whether any of the 70 ZIPs crosses a
  county line was **not checked**.
- On the ABAWD waiver: the FFY 2025 SNAP E&T state plan (page 12 of
  https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/06/SNAP-Employment-and-Training-State-Plan-FFY2025.pdf)
  says "Delaware is applying for an ABAWD waiver in FY 2025 for the city of
  Wilmington, Kent County and Sussex County". The waiver area inside New
  Castle County is therefore a city, not a county, and county units could not
  separate it. Whether the waiver was granted in that form was not confirmed
  here.

## 4. Measures

KIDS COUNT 7485 workbook header verbatim: `LocationType`, `Location`, `Child
and Adult Populations`, `TimeFrame`, `DataFormat`, `Data`. `Child and Adult
Populations` takes the values `Adults`, `Children`, `Families` and `Total
Population`; `DataFormat` is always `Number`. The definition on the table page
reads: "Number of Children/Adults/Families/Total Individuals who Receive Food
Assistance through Delaware's Supplemental Nutrition Assistance Program
(SNAP). S: Data Suppressed. Data Source Delaware Department of Heath and Social
Service [sic] Last Updated February 2026". `Total Population` is persons.
`Families` is probably SNAP cases or households, but the definition does not
say. There are no benefit dollars.

## 5. Months

- KIDS COUNT 7485: one month a year, labeled `November 2017` to `November
  2025` (nine years). Delaware `Total Population`: November 2024 128,942;
  November 2025 120,051. Whether a "November" value is a count for the whole
  month or a point-in-time count is not stated.
- **July 2025: not present** in any state or third-party source found. FNA's
  county file has it (`JUL 2025.xlsx` in
  `data/raw/fns_county_biannual/2026-10-02/snap-zip-fns388a-2.zip`, sheet `Page`,
  rows 289 to 291; FNA dates the data 2026-02-12): persons Kent 29,561, New Castle
  70,180, Sussex 19,826, which sum to 119,567, FNA's state figure for the month;
  households 15,288, 35,640 and 9,740, which sum to 60,668, also FNA's figure.
  Read those rows by name. The parsed table (`data/interim/fns_county_biannual.parquet`)
  puts Sussex's figures under New Castle's county code (10003) and leaves New
  Castle with no county code and the flag `unmatched_county`, because FNA numbers
  Delaware's counties 1 to 3 (issue #3). **No 2026 month** in any source found.
  The newest month in FNA's county file is July 2025 (refetched 2026-12-03,
  unchanged).
- DSS: none.

## 6. Hazards

- **No source from the state agency.** The panel cannot get Delaware county
  months from DSS's public site. A public records request is the remaining
  route; the FOIA page is https://dhss.delaware.gov/office-of-the-secretary/foia/
  (listed in the DHSS sitemap; not opened).
- Fetching: every page requested with the project agent returned 200 or a
  plain 404, and none was refused, so the browser agent was not needed. The
  WordPress REST API needs authentication (401).
- Site migration in 2025: old `/dhss/dss/…` and `/dhss/dcss/…` URLs now 404 or
  301, and the budget-hearing PDF still linked from the publications page is
  404. Links on the new site are not reliable.
- KIDS COUNT: 369 ZIP-level cells are `S` (suppressed), out of 2,504 ZIP rows.
  It is a third party republishing DHSS data, so revisions and vintages are
  under its control. The page says it was last updated February 2026.
- Search engines attribute DCSS child support case counts to SNAP; see §1.
- Statewide monthly: DSS publishes no statewide monthly SNAP figure either.
  Its SNAP page says only "Approximately 120,000 Delaware residents rely on
  SNAP". FNS is the only monthly statewide series.

## 7. Download check

- `Child and adult participation in Supplemental Nutrition Assistance
  Program.xlsx` from `https://datacenter.aecf.org/rawdata.axd?ind=7485&loc=9`,
  65,872 bytes, via curl with the project agent (200,
  `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`).
  Opened with openpyxl: sheet `Kidscount Export`, 2,541 rows including the
  header (36 State rows, 2,504 Zip Codes rows). Header row: `('LocationType',
  'Location', 'Child and Adult Populations', 'TimeFrame', 'DataFormat',
  'Data')`. Data rows: `('State', 'Delaware', 'Adults', 'November 2017',
  'Number', '75077')`, `('State', 'Delaware', 'Total Population', 'November
  2025', 'Number', '120051')`, `('Zip Codes', '19801', 'Total Population',
  'November 2025', 'Number', '6749')`, `('Zip Codes', '19901', 'Families',
  'November 2025', 'Number', '3563')`. The values are strings. The
  unsuppressed ZIP `Total Population` cells for November 2025 sum to 119,833,
  against 120,051 for the state.
- Also downloaded and inspected: the FFY 2025 SNAP E&T state plan PDF (623,010
  bytes, 91 pages). It has no county caseload table.

## Parser brief

There is no monthly county source to parse. If the annual ZIP table is
wanted as a cross-check:

1. GET `https://datacenter.aecf.org/rawdata.axd?ind=7485&loc=9`. Read sheet
   `Kidscount Export` and assert the six-column header above.
2. Keep `LocationType == 'Zip Codes'`. Parse `TimeFrame` as `November YYYY`
   to `YYYY-11`. Treat `S` as `suppressed`. Cast `Data` to int.
3. Measures: `persons` (`Total Population`), `persons_adults`,
   `persons_children` and `families` (undefined; do not equate with
   households without confirmation).
4. Aggregating to counties needs a ZIP-to-county crosswalk. Suppressed cells
   leave county sums short (218 persons statewide in November 2025).
   Reconcile `State` rows against FNA for November of each year.
