# District of Columbia (dc) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US).

**Result: DC's SNAP agency publishes no monthly SNAP counts below the
District level.** The District is a single Census county (FIPS 11001), so a
District-wide monthly series would be its one panel row. But the Department of
Human Services (DHS, Economic Security Administration) publishes no monthly
SNAP count on its site, not even a District-wide one. The sub-District SNAP
counts that exist are tables by **ward** (8 wards) that come out once a year:

- DHS's answers to the DC Council's performance oversight pre-hearing
  questions, published each February or March.
- KIDS COUNT table 11506, built by DC Action from DHS data requests and those
  answers, giving yearly averages for 2017 to 2025.

Neither has July 2025 as a month, and neither has a 2026 month. DHS's FY2025
Performance Accountability Report gives a District-wide "Average SNAP Caseload
(Per Month)" **by quarter**. Status `annual_only`.

## 1. Index and file discovery

- **DHS (the SNAP agency).** Home page https://dhs.dc.gov/ (200). Its menu
  links "Data and Storymaps", https://dhs.dc.gov/page/data-and-storymaps
  (200). That page holds a homelessness storymap
  (https://storymaps.arcgis.com/stories/993e532a43bd4af3a2bf1b69d54dc704) and
  a link to https://dhs.dc.gov/page/fns-366b-report (200). The FNS-366B page
  lists five quarterly timeliness forms (FY24-Q2, FY24-Q4, FY25-Q1, FY25-Q2,
  FY25-Q3), for example
  `https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/FNS366B%20Form%20-%20FY%2025%203rd%20Qtr.pdf`.
  These count applications processed, not participants. The Public Benefits
  page https://dhs.dc.gov/page/public-benefits (200) links only forms and
  guides. No page or file on the site is a SNAP caseload or participation
  report.
- `https://dhs.dc.gov/page/data-and-reports` returns **403** "Access denied |
  dhs" with both the project agent and a browser agent. It has no Wayback
  captures (CDX returned 0 rows), so it may never have existed. The site
  search `https://dhs.dc.gov/search/node?keys=caseload` (and `keys=ward SNAP`,
  `keys=SNAP data`) is 403 to the project agent, and `keys=caseload` is
  also 403 to a browser agent. `https://dhs.dc.gov/sitemap.xml`
  is 404.
- **Wayback, DHS.** CDX for
  `dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/`
  (`matchType=prefix`, `collapse=urlkey`) lists 537 distinct URLs: SNAP forms,
  flyers, E&T documents and ABAWD fact sheets, but no caseload or statistics
  file. A domain-wide CDX query on `dhs.dc.gov/` filtered on
  `caseload|ward|statistic|participation|enrollment` (489 URLs) turned up only
  press releases, calendar pages and ward photos. There is no SNAP report.
  `dhs.dc.gov/page/esa` (prefix, 14 URLs) holds FAQ and policy manual pages
  only.
- **DC open data.** The ArcGIS Hub search
  `https://opendata.dc.gov/api/search/v1/collections/all/items?q=SNAP`
  (12 hits), `q=food stamps` (6) and `q=economic security` (12) find only ACS
  economic-characteristics layers (SNAP receipt from the survey, not
  administrative counts) and unrelated layers. There is no DHS SNAP dataset.
- **DHS oversight answers to the DC Council (ward tables, once a year).** The
  Council's WordPress media API,
  `https://dccouncil.gov/wp-json/wp/v2/media?search=DHS%20responses&per_page=50&after=2024-06-01T00:00:00`,
  lists:
  - https://dccouncil.gov/wp-content/uploads/2026/03/DHS-Responses-to-Pre-FY25-POH-Questions-FINAL.pdf
    (posted 2026-03-13)
  - https://dccouncil.gov/wp-content/uploads/2025/03/DHS-Combined-POH-Responses-3.3.2025.pdf
    (2025-03-06)
  - https://dccouncil.gov/wp-content/uploads/2024/08/Pre-Hearing-Responses-DHS-02.28.2024.pdf
    (2024-08-22)

  Searching `DHS pre-hearing` and `DHS Performance Oversight` adds the 2023
  files (`2023/03/Pre-Hearing-Question-Responses-DHS-2.20.2023.pdf`), 2022
  (`2022/02/DHS-FY21-22-Performance-Pre-Hearing-Responses.pdf` plus an
  attachments PDF), 2021
  (`2021/02/DHS_2021-Performance-Oversight-Pre-Hearing-Responses.pdf`), 2020
  and 2017. File names change every year, so search the media API rather
  than guess.
- **DHS Performance Accountability Report (District-wide, quarterly).**
  https://oca.dc.gov/sites/default/files/dc/sites/oca/FY25%20PAR%20-%20DHS.pdf
  (200, "Department of Human Services FY2025 Performance Accountability Report
  January 15, 2026"). This file was found by web search; the Office of the
  City Administrator's index page was not opened.
- **Third party, from DHS data.** KIDS COUNT Data Center table 11506,
  "Families, children and adults receiving SNAP (Supplemental Nutrition
  Assistance Program) by ward starting in 2017":
  https://datacenter.aecf.org/data/tables/11506-families-children-and-adults-receiving-snap-supplemental-nutrition-assistance-program-by-ward-starting-in-2017
  (200 with both agents). Raw data: `https://datacenter.aecf.org/rawdata.axd?ind=11506&loc=10`.
  Its predecessor, table 7320 ("… by ward up through 2014"), turned up in web
  search but was not opened.

## 2. Format

- DHS site: nothing to describe; no SNAP statistics are posted.
- Oversight answers: one long PDF a year (the 2026 one is 241 pages; the
  2025 one is 183 pages). The SNAP tables are question-and-answer text with a
  clean text layer. Question numbers and wording change from year to year
  (Q177 in 2026, Q161 in 2025).
- PAR: an 18-page PDF. The SNAP measures sit in a table with the columns
  `Measure` / `Directionality Q1 Q2 Q3 Q4 Annual Target` (page 12). In
  pdfplumber's text the measure names lose their spaces
  ("SNAP:AverageSNAPCaseload(PerMonth)").
- KIDS COUNT: an xlsx file, one sheet `Kidscount Export`, in long format.

## 3. Geography

- The District is one county (11001). The panel holds it only as FNA's
  state row (`fns:11`, `county_fips` null), which is also the county figure,
  though the panel does not label it 11001.
- The only sub-District unit is the **ward** (Ward 1 to Ward 8). Wards do not
  match counties or any other Census unit.
- KIDS COUNT says DHS assigns wards by geocoding addresses. That leaves
  ungeocoded households, so "the 'Total' fields will add up to more than the
  sum of the ward-specific fields". It also notes that new ward boundaries
  took effect in FY22. The oversight answers carry an "Address Not
  Found/Non Geocoded" row (2026) or "Non geocoded" row (2025).

## 4. Measures

- **Oversight answers, 2026** (page 162 of the 2026 PDF), "177. For FY25 and
  FY26 to date, respectively, please provide the following for households
  receiving SNAP":
  - "a. Total number of individuals and households served": `Total
    Individuals Fiscal Year` 171,780 FY 25 and 146,188 FY 26 (Oct-Dec).
    `Caseload (# of Households) Fiscal Year` 108,219 FY 25 and 88,813 FY 26
    (Oct-Dec).
  - "b. Number of households served, by ward": columns `Ward #`, `SNAP
    Caseload (Households)`, `Fiscal Year`.
  - The ward rows plus the non-geocoded row sum exactly to the totals
    (108,219 and 88,813).
  - FY25 108,219 households is well above the PAR's FY25 annual "Average SNAP
    Caseload (Per Month)" of 86,521. So these are probably households served
    at any time in the period, not a monthly count. That is an inference; the
    document does not define the measure.
  - Also on that page: children in SNAP households (FY2025 56,668) and mean
    and median benefit by household size. There is no benefit total by ward.
- **Oversight answers, 2025** (pages 150–151 of the 2025 PDF), "161. …
  a. Number of households served, by ward;": columns `Ward FY24 FY25
  (Oct-Dec)`.
  - Ward 1 is 6,093 (FY24) and 6,295 (FY25 Oct-Dec). The FY24 ward rows plus
    "Non geocoded" sum to 83,955, and the FY25 Oct-Dec rows to 86,620.
  - Those totals are close to monthly-average levels, so the 2025 and 2026
    answers seem to use different bases (an inference).
- **PAR FY2025** (page 12): `SNAP:AverageSNAPCaseload(PerMonth)` Q1 86,618,
  Q2 86,667, Q3 86,674, Q4 86,125, Annual 86,521. Also new households
  approved, recertifications and applications per month. District-wide,
  households only.
- **KIDS COUNT 11506.** Workbook header: `LocationType`, `Location`,
  `Recipient type`, `TimeFrame`, `DataFormat`, `Data`.
  - `Recipient type` is `Families`, `Adults` or `Children`. The definition
    reads: "Yearly average of SNAP recipients households (families),
    children, and adults."
  - Provider "DC Action". Data source: "DC Department of Human Services
    responses to data requests and performance oversight responses".
  - There is no total-persons measure (adults plus children would have to be
    summed), and no benefit dollars.

## 5. Months

- **There is no monthly series anywhere below the District level.**
- Oversight answers: one fiscal year plus the first quarter of the next,
  published once a year. The 2026 answers cover FY25 (October 2024 to
  September 2025) and FY26 Oct–Dec 2025. The 2025 answers cover FY24 and FY25
  Oct–Dec 2024. July 2025 appears only inside the FY25 aggregate.
- KIDS COUNT: years 2017 to 2025, page "Last Updated July 2026".
  - 2025, District of Columbia: Families 86,440, Adults 85,610, Children
    44,375.
  - 2024: Families 83,867.58333, Adults 89,263, Children 48,182.
  - Whether "2025" is a fiscal or calendar year is not stated, though the
    notes refer to "FY22" and "FY2020".
- PAR: four FY2025 quarters (October 2024 to September 2025).
- **July 2025: not present as a month** in any source. **No 2026 month** in
  any source; the latest period covered is October–December 2025.

## 6. Hazards

- **No monthly source from the state agency.** DC's monthly series is FNA's.
  No request has been made as of 2026-12-04. Three routes exist: a public records request to
  DHS, a data request of the kind DC Action makes for KIDS COUNT (its data
  source is "DC Department of Human Services responses to data requests and
  performance oversight responses"), or a Council oversight question.
  Any of them could bring ward detail or a second count of the District; the
  panel's District figure would not change. DHS clearly has
  monthly ward data: the KIDS COUNT ward "Families" values are twelfths
  (6,369.41667 for Ward 1 in 2025), that is, averages of 12 monthly counts.
- DHS site: `page/data-and-reports` and the site search are 403 even with a
  browser agent. Other pages were 200 with the project agent.
- The basis of the oversight answers changes between years (see §4), and so
  does the question wording. KIDS COUNT warns that its ward numbers "may not
  exactly match" the oversight answers because DHS matches more addresses
  later. For example, Ward 1 is 6,083.75 for 2024 in KIDS COUNT but 6,093 for
  FY24 in the 2025 answers.
- Ward geocoding is incomplete (927 to 1,366 non-geocoded households in the
  2026 answers; 13,184 in 2021 per KIDS COUNT), and ward boundaries changed
  in FY22.
- KIDS COUNT is a third party that republishes DHS data, so revisions are
  under its control.
- Statewide monthly: DHS publishes none. The PAR's quarterly "average
  caseload per month" is the nearest DHS-published figure that does not come
  from FNA.

## 7. Download check

- `DHS-Responses-to-Pre-FY25-POH-Questions-FINAL.pdf` from the 2026 URL in §1,
  2,165,203 bytes, `application/pdf`, via curl with the project agent; 241
  pages. Page 162 text begins "Supplemental Nutrition Assistance Program
  (SNAP)", "177. For FY25 and FY26 to date, respectively, please provide the
  following for households receiving SNAP:", "a. Total number of individuals
  and households served;", "Total Individuals Fiscal Year", "171,780 FY 25",
  "146,188 FY 26 (Oct-Dec)". Ward lines look like "Ward 1 7,884 FY 25",
  "Ward 8 26,433 FY 25", "Address Not Found/Non Geocoded 1,366 FY 25" and
  "Ward 8 22,108 FY 26 (Oct-Dec)".
- `kc11506.xlsx` (saved from `rawdata.axd?ind=11506&loc=10`; the server's
  file name is "Families, children and adults receiving SNAP (Supplemental
  Nutrition Assistance Program) by ward starting in 2017.xlsx"), 9,642 bytes,
  read with openpyxl. Sheet `Kidscount Export`, 244 rows. Header `('LocationType',
  'Location', 'Recipient type', 'TimeFrame', 'DataFormat', 'Data')`. Rows
  `('City', 'District of Columbia', 'Families', '2025', 'Number', '86440')`
  and `('Ward', 'Ward 8', 'Families', '2025', 'Number', '21350.08333')`. The
  values are strings.
- Also downloaded: the 2025 oversight answers (2,328,964 bytes), the 2024
  answers (5,585,212 bytes, not examined), the 2021 answers (2,809,577 bytes;
  its Q93 asks for "Number of SNAP household by ward", but no answer table
  appears in the main PDF's text) and the FY25 PAR (2,244,977 bytes, 18
  pages).

## Parser brief

There is no monthly source to parse. The panel's District rows are FNA's state
totals (`fns:11`). If the ward tables are wanted as a once-a-year cross-check:

1. Discover the year's file through the Council media API (`search=DHS
   responses`, `search=DHS pre-hearing`). Find the SNAP question by its text
   ("households receiving SNAP", "by ward"), not by its number.
2. Parse lines `^Ward ([1-8]) ([\d,]+) (FY \d\d.*)$` plus the non-geocoded
   row. Assert that the ward rows plus non-geocoded equal the stated total.
3. Record the period ("FY 25", "FY 26 (Oct-Dec)") and do **not** treat the
   value as a monthly count. The basis differs between years.
