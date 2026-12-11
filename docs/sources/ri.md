# Rhode Island (ri) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US).

**Result: Rhode Island's SNAP agency publishes no monthly sub-state SNAP
counts.** The Department of Human Services (DHS) has published only an
annual "Rhode Island SNAP Report", for 2019, 2020 and 2021. It gives SNAP
cases by city/town as a March point-in-time count, and none has been posted
since 2021. The only current sub-state series is third-party and annual: the
Rhode Island KIDS COUNT Factbook's table of **children** receiving SNAP by
city/town for the month of October (latest October 2025), sourced from the
DHS RI Bridges database. Status `annual_only`.

## 1. Index and file discovery

- **DHS (the SNAP agency).** Home page https://dhs.ri.gov/ (200). SNAP page
  https://dhs.ri.gov/programs-and-services/supplemental-nutrition-assistance-program-snap
  (200). Neither links a data, statistics or caseload page.
  https://dhs.ri.gov/data-reports is 404. The site is Drupal ("ecms"), and its
  sitemap https://dhs.ri.gov/sitemap.xml (200, 330 URLs) has no data,
  statistics, caseload or dashboard page.
- The SNAP side menu's "Research, Reports and Newsletters" item is
  https://dhs.ri.gov/programs-and-services/nutrition-assistance-snap/supplemental-nutrition-assistance-program-snap
  (200). It says: "The Rhode Island SNAP Report provides a snapshot in time
  for caseload and demographic data as well as other helpful program
  information for that year." It lists three PDFs:
  - "2021 Rhode Island SNAP Report": https://dhs.ri.gov/media/2581/download?language=en
    (`SNAP Report 2021_final.pdf`, 788,776 bytes)
  - "2020 Rhode Island SNAP Report": https://dhs.ri.gov/media/946/download?language=en
    (`SNAPReportJuly2020final.pdf`, 632,769 bytes)
  - "2019 Rhode Island SNAP Report": https://dhs.ri.gov/media/941/download?language=en
    (`SNAPReportJuly2019.pdf`, 594,145 bytes)

  File names come from the `content-disposition` header. Drupal media IDs
  are opaque, so a scraper has to read the page.
- **Wayback, the reports page.** CDX for that URL (`output=json`) shows 46
  captures from 2021-07-06 to 2026-05-14. The captures of 2021-07-06,
  2023-02-01, 2025-08-02 and 2026-05-14 all list the same three reports
  (2019 to 2021) and nothing later. **The series stopped after 2021.**
- **Wayback, the whole domain.** CDX `url=dhs.ri.gov&matchType=domain&collapse=urlkey`,
  filtered on `SNAP|aseload|tatist|eport|Data`, returns 1,382 URLs. The only
  SNAP data files are the same annual reports at older paths:
  `http://www.dhs.ri.gov/Documents/SNAPReportJuly2019.pdf` and
  `http://www.dhs.ri.gov/Documents/SNAPReportJuly2020final.pdf` (captured
  2020-10-16/17), and `http://www.dhs.ri.gov/Documents%20Forms/SNAPReportJuly2019.pdf`.
  The rest is pre-2010 `/dhs/reports/` material (FIP, Medicaid, RIte Care),
  SNAP forms, and "Aggregate Data 2021" to "2024" PDFs under
  `/sites/g/files/xkgbur426/files/2022-06/` … `2025-05/`. Those were not
  opened, but they sit in the child care "Research, Reports, Surveys & News"
  context, not SNAP's. **No monthly SNAP caseload file was found.**
- **State open data.** `data.ri.gov` redirects to
  https://municipalfinance.ri.gov/municipal-transparency (with the project
  agent; plain curl got 403). The Socrata catalog answers `{"error":"Domain
  not found: data.ri.gov"}`. No SNAP dataset was found.
- **Third-party, sourced from DHS (the only current sub-state series).** The
  Rhode Island KIDS COUNT Factbook's "Children Receiving SNAP Benefits"
  pages:
  - 2026 Factbook: https://rikidscount.org/wp-content/uploads/2026/04/2026_rhode-island-kids-count-factbook_snap-benefits.pdf
  - 2024 Factbook: https://rikidscount.org/wp-content/uploads/2024/04/children-receiving-snap-benefits.pdf

  The full 2026 Factbook, https://rikidscount.org/wp-content/uploads/2026/04/2026-Rhode-Island-Kids-Count-Factbook.pdf,
  turned up in search but was not opened. The 2025 edition's SNAP page was
  not located.
- **Other leads that are not sources.**
  - RIDOH's https://health.ri.gov/data/social-services-data (200) is a
    health-equity measure (SNAP recipients over income-eligible residents by
    city/town). It says the numerator is "reported annually by city and town
    directly from the RI SNAP program". Its "Key Findings" are for 2016, and
    it links no data file.
  - Economic Progress Institute,
    https://economicprogressri.org/publications/supplemental-nutrition-assistance-program-snap-data-by-ri-county-state-house-districts-state-senate-districts
    (200), gives county figures that are **estimates**: "FY 2024 average
    monthly household participation from USDA was allocated to counties using
    SNAP participation estimates from the U.S. Census Bureau's 2023 American
    Community Survey 5-year estimates". These are not counts.

## 2. Format

- DHS annual SNAP Report: PDF, 11 pages (2021 edition). The city/town table
  is on page 4 as text, but the two-column layout means pdfplumber
  interleaves the two halves on each line (see §7). Other pages are mostly
  charts. No Excel or CSV.
- KIDS COUNT: PDF extract of the Factbook, 3 pages. Table 12 (2026) is
  laid out beside sidebar text, which pdfplumber interleaves on each line.

## 3. Geography

- Both series use **cities and towns**: 39 named municipalities. The KIDS
  COUNT table adds `Unknown` and the summary rows `Five Core Cities`,
  `Remainder of State` and `Rhode Island`. The DHS 2021 table has 39 towns
  and `Total`.
- Census 2020 has 5 Rhode Island counties (Bristol 001, Kent 003, Newport
  005, Providence 007, Washington 009), all with FUNCSTAT `N`
  (non-functioning), per https://www2.census.gov/geo/docs/reference/codes2020/cou/st44_ri_cou2020.txt .
  The county-subdivision file https://www2.census.gov/geo/docs/reference/codes2020/cousub/st44_ri_cousub2020.txt
  lists 39 towns/cities, each in exactly one county (Providence 16,
  Washington 9, Newport 6 plus a "County subdivisions not defined" row,
  Kent 5, Bristol 3). Towns would therefore aggregate cleanly to counties,
  except for the `Unknown` row.
- On the ABAWD waiver: Rhode Island's waivers have been granted
  by **city/town**, not county. A DHS press release of 2020-02-24
  (https://dhs.ri.gov/press-releases/attention-snap-recipients-12-additional-ri-communities-lose-waiver-and-impact-snap)
  names 12 towns losing the waiver on 2020-04-01, with New Shoreham alone
  remaining waived. DHS's ABAWD page
  (https://dhs.ri.gov/programs-and-services/supplemental-nutrition-assistance-program-snap/supplemental-nutrition-3)
  and its 2026-07-29 notice (https://dhs.ri.gov/sites/g/files/xkgbur426/files/2026-07/abawd%20update%202026.final_.pdf)
  name no waived areas for 2025 or 2026. Only that a new 36-month clock
  began 2026-09-01 is stated. FNA's approval letters name the towns (`data/raw/fns_abawd_waivers/2026-10-03/`;
  `docs/abawd/waiver_facts.yaml`, `ri-fy2024` and `ri-fy2025`). The last partial
  waiver ran from 2025-03-01 through 2026-02-28 and covered New Shoreham and one
  combined area of eight towns: Central Falls, Charlestown, Foster, Johnston,
  Pawtucket, Providence, West Warwick and Woonsocket. The one before it, from
  2024-06-01, covered New Shoreham and a combined area of Central Falls,
  Charlestown, Providence and Woonsocket, until the new approval replaced it.
  FNA's status list as of 2026-01-01 still shows Rhode Island with a partial
  waiver, and the list as of 2026-03-01 shows none. No county was wholly waived,
  so a county panel would mix waived and unwaived towns in Providence,
  Washington and Kent counties.

## 4. Measures

- DHS annual SNAP Report, page 4 header (verbatim, as extracted): "SNAP
  CASELOAD BY CITY OF RESIDENCE", columns "2020 Cases", "2021 Cases",
  "Percent increase/ decrease". Footnote: "* Point in time data from March
  2020 & 2021". `Cases` means SNAP cases (households). Page 5 defines "HH LD
  = Household of one or more persons that is participating in SNAP". The
  point in time is "a point in time snapshot of SNAP participation numbers
  from 11:34 AM on March 1, 2021". The table has no persons and no benefit
  dollars by town. Page 5 has a ZIP chart ("NEW SNAP CASELOAD BY ZIP
  CODES") whose text layer is unusable.
- KIDS COUNT Table 12 (2026): "Children Under Age 18 Receiving SNAP
  Benefits, Rhode Island, October 2025", columns "CITY/TOWN NUMBER
  PARTICIPATING". These are **persons under 18 only**. The methodology note
  says: "Supplemental Nutrition Assistance Program (SNAP) data are from the
  Rhode Island Department of Human Services, RI Bridges Database, October
  2025. Due to changes in the availability of data, we report participation
  for the entire month of October, rather than October 1". Statewide only
  (in the text): "Of the 135,991 Rhode Islanders enrolled in SNAP in October
  2025, 69% were adults and 31% were children." There are no all-ages
  persons, households or dollars by town.

## 5. Months

- DHS annual report: one month a year, March 2020 and March 2021 in the 2021
  edition. The 2019 and 2020 editions are titled "July" in their file names
  but were not opened. **No month from 2023 onward**, no July 2025, no 2026.
- KIDS COUNT: one month a year, October. October 2023 (2024 Factbook, Table
  13; state 46,286 children) and October 2025 (2026 Factbook, Table 12;
  state 41,555 children) were seen. October 2024 presumably sits in the 2025
  Factbook, which was not located. **No July 2025, no 2026 month.**
- Latest seen sub-state month: October 2025 (children only).

## 6. Hazards

- **No source from the state agency for our window.** DHS's own sub-state
  series ended with the 2021 report, and Wayback shows nothing later. A data
  request to DHS is the remaining route. RIDOH's note shows DHS supplies
  town counts to other agencies, and KIDS COUNT's shows the RI Bridges
  database can produce whole-month town counts.
- Fetching: every page requested with the project agent returned 200 or a
  plain 404, and none was refused, so the browser agent was not needed.
  (`data.ri.gov` returned 403 to curl's default agent only.)
- KIDS COUNT is a third party, so its table definitions can change between
  editions. The 2026 page warns that the measure "cannot be compared with
  Factbooks prior to 2016" (the switch from October 1 to the whole month).
  It counts children only.
- The DHS 2021 report's March figure is a point-in-time count (11:34 AM on
  March 1), not a monthly participation count like FNA's.
- Statewide monthly: no DHS-published statewide monthly SNAP series was
  found on dhs.ri.gov. FNA is the only monthly statewide source located.

## 7. Download check

- `SNAP Report 2021_final.pdf` from https://dhs.ri.gov/media/2581/download?language=en ,
  788,776 bytes, `application/pdf`, via curl with the project agent; 11
  pages. Page 4 text begins "SNAP CASELOAD BY CITY OF RESIDENCE", "Percent
  Percent", "2020 2021 2020 2021", "City/Town increase/ City/Town increase/",
  "Cases Cases Cases Cases". Data lines carry two towns each, e.g.
  "Barrington 248 265 6.85%" / "Newport 1,751 1,797 2.63%" and "Pawtucket
  10,228 10,018 -2.05%", and the total line reads "Total 89,031 89,209
  .001%". Two-word names can break across lines ("East" … "3,510 3,599
  2.54% Smithfield 588 610 3.74%" … "Providence"). Page footer: "4 – RI DHS
  May 2021 SNAP Report".
- `2026_rhode-island-kids-count-factbook_snap-benefits.pdf` from the URL in
  §1, 141,542 bytes, via curl with the project agent; 3 pages. Page 2 has
  "Table 12. Children Under Age 18 Receiving SNAP Benefits,", "Rhode Island,
  October 2025", "CITY/TOWN NUMBER PARTICIPATING". Rows are interleaved with
  sidebar text, e.g. "Barrington 121 Source of Data for Table/Methodology",
  "Bristol 223", "Pawtucket 4,834", "Providence 15,109", "Unknown 74", "Five
  Core Cities 26,563", "Remainder of State 14,918", "Rhode Island 41,555
  (continued on page 176)". The 39 town values sum to 41,481; with `Unknown`
  (74) they equal the `Rhode Island` row, 41,555.
- Also downloaded: the 2024 KIDS COUNT SNAP pages (110,702 bytes, Table 13,
  October 2023, "Rhode Island 46,286"), the DHS ABAWD notice of 2026-07-29
  (100,434 bytes, 1 page, no area list), and the two Census reference files
  cited in §3.

## Parser brief

There is no monthly county source to parse. If the annual town tables are
wanted as a cross-check:

1. KIDS COUNT: fetch each Factbook's "Children Receiving SNAP Benefits" PDF
   (URLs are per edition under `rikidscount.org/wp-content/uploads/<YYYY>/<MM>/`
   and irregular, so discover them, don't guess). Find the table by "Children
   Under Age 18 Receiving SNAP Benefits," and read the month from the next
   line ("Rhode Island, October <YYYY>").
2. Because sidebar text shares lines with the table, match each of the 39
   town names (plus `Unknown`, `Rhode Island`) followed by one integer, and
   guard against the prefix collisions Providence/East Providence/North
   Providence, Kingstown, Smithfield and Warwick. Assert the towns plus
   `Unknown` equal `Rhode Island`.
3. Map towns to counties with the Census 2020 county-subdivision file (every
   town is in one county). `Unknown` has no county.
4. Measure: `persons_children` only, October only. Do not treat it as
   persons or households, and do not compare it with Factbooks before 2016.
5. The DHS annual reports (March 2020 and 2021 cases by town, point in time)
   are before January 2023 and are not worth parsing for the panel.
