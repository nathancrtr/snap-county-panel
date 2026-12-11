# Arkansas (ar) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US).

**Result: `annual_only`.** Arkansas DHS (Division of County Operations, DCO) publishes no monthly SNAP counts by county from January 2023 on. The only county SNAP table online is the state-fiscal-year table in the *Annual Statistical Report*, which gives unduplicated cases and persons and benefits issued per county over the whole SFY. The latest is SFY 2024, posted 12/16/2025. Arkansas's state fiscal year runs July to June, so SFY 2024 is July 2023 to June 2024; the report itself does not state the span on the table page. The monthly *County Office Operational Report* (COOR) had exactly the panel's format (cases, persons and coupons by county), but it stopped at August 2019.

## 1. Index and file discovery

- Landing page: https://humanservices.arkansas.gov/data-reports/statistical-reports/ ("Statistical Reports", 200, WordPress/Elementor, `dateModified` 2026-04-16). Its only content is "For reports published before April 2026, click here", linking to https://humanservices.arkansas.gov/data-reports/statistical-reports/statistical-reports-archive/ . The landing page has no report table and no document links, so nothing has been posted there since April 2026.
- The archive page holds a wpDataTables table (`data-wpdatatable_id="81"`, server-side). Static HTML shows only the first 25 rows. The full list comes from `POST https://humanservices.arkansas.gov/wp-admin/admin-ajax.php?action=get_wdtable&table_id=81` with the page's hidden `wdtNonceFrontendServerSide_81` value as `wdtNonce` plus DataTables `draw/start/length/columns[i]` fields. With `length=1000` it returned 55 rows. The annual reports in the window:
  - "Annual Statistical Reports 2022", posted 07/10/2023: https://humanservices.arkansas.gov/wp-content/uploads/Annual-Statistical-Report-v7.pdf
  - "Annual Statistical Reports 2023", posted 09/04/2024: https://humanservices.arkansas.gov/wp-content/uploads/Annual-Statistical-Report-2023.pdf
  - "Annual Statistical Reports 2024", posted 12/16/2025: https://humanservices.arkansas.gov/wp-content/uploads/Annual-Statistical-Report-2024-12_01_25_FINALDRAFT.pdf

  Earlier years go back to 2003, including per-division `.xls` files for 2008 to 2010 such as `DCO-2010---Statistical-Report---final.xls`. File names are irregular and must be taken from the table, not guessed.
- DCO's own reports page, https://humanservices.arkansas.gov/divisions-shared-services/county-operations/reports-publications/ , has the same "before April 2026" notice. Its table (id 148, same AJAX endpoint) returned `recordsTotal: "1"` with one empty row. Its archive, https://humanservices.arkansas.gov/divisions-shared-services/county-operations/reports-publications/reports-publications-archive/ ("This page is archived, and will not be updated after April 2027."), holds table id 64. The AJAX call returned 142 rows: the monthly COOR from "01/2008 County Office Operational Report" (`COORJan2008.pdf`) to "08/2019 County Office Operational Report" (https://humanservices.arkansas.gov/wp-content/uploads/COORAugust2019_Final.pdf , posted 08/31/2019), plus "Act 780 of 2021 Report: SFY 2022" (`Act-780-of-2021-Report-Final.pdf`, 07/08/2022). It lists no COOR after August 2019.
- DHS Performance Center: https://performance.dhs.arkansas.gov/ is an Angular app. Its bundle (`main.839948422e11249f4823.bundle.js`, 907,969 bytes) links 21 Power BI Gov dashboards (`app.powerbigov.us/view?r=...`) and one PDF labelled "Monthly County Office Operations Report", which points to the old path https://humanservices.arkansas.gov/images/uploads/dco/COORApril2019_final.pdf . In the bundle's own text, SNAP appears only in the description of COOR and of the Office of Appeals and Hearings dashboard ("SNAP: Handles SNAP hearings ..."). No SNAP participation dashboard is labelled. The Power BI views were not opened (they need a JavaScript renderer), so whether any of them shows SNAP by county is unconfirmed.
- Other places checked, none with SNAP county data:
  - WordPress media search (`/wp-json/wp/v2/media?search=statistical` and `?search=snap`): empty arrays.
  - DHS news (`/wp-json/wp/v2/news?search=SNAP`): 50 items, 2014 to 2026-07-23, with no monthly figures series.
  - "Medicaid, ARHOME, and Other Reports" (https://humanservices.arkansas.gov/newsroom/medicaid-arworks-and-other-reports/): Medicaid enrollment reports. `Monthly-Enrollment-and-Expenditures-August-2026.pdf` (359,006 bytes, 2 pages) contains no "SNAP" text.
  - Web searches for an Arkansas SNAP county monthly series found only third-party annual or survey figures (Arkansas Advocate, Aspire Arkansas, CBPP, FRED/SAIPE (`saipe-snap`)).

## 2. Format

- Annual Statistical Report: PDF with a clean text layer that pdfplumber reads directly. The SFY 2024 file has 217 pages and the SNAP county table is on PDF page 119 (printed "DCO - 12" / "DCO-16"). The SFY 2023 file has 261 pages and the table is on page 160. The table runs in two side-by-side column blocks (ARKANSAS … LAWRENCE on the left, LEE … YELL on the right), so each text line carries two counties.
- COOR (2008 to 2019, for reference): PDF, 63 pages in August 2019. SNAP participation by county is on pages 19 to 20, grouped by DCO Area with "Area n Total" rows.
- No Excel, CSV or open-data version was found.

## 3. Geography

- Annual table: 75 rows, one per Arkansas county, in upper case (`SAINT FRANCIS`, `HOT SPRING`, `LITTLE RIVER`, `VAN BUREN`), plus `State Total`. These map one to one onto the 75 Census counties, and no unit spans counties.
- The August 2019 COOR has counties in mixed case grouped by Area, with "Area 1 Total" … rows and a unit "APCU*" (0 0 0 in Area 1). It is out of window and was not examined further.

## 4. Measures

- SFY 2024 header, verbatim: "SUPPLEMENTAL NUTRITION ASSISTANCE PROGRAM" / "PARTICIPATION" / "SFY 2024" / "Unduplicated Unduplicated Coupons" / "County Cases Persons* Issued**". Footnotes: "*Based on household size, which could include household members not eligible for the SNAP Program."; "**Does not include adjustments due to cancellations"; "Sources: ANSRPT Database (for coupon info) & ARIES Database".
- Unduplicated Cases means households served at any point in the SFY, Unduplicated Persons means persons served in the SFY, and Coupons Issued is benefit dollars for the SFY. None of these is a monthly or average-monthly count, so they are not comparable with FNA monthly participation.
- SFY 2024 State Total: 192,853 cases, 377,312 persons, $525,649,705. SFY 2023 (page 160): 200,962 cases, 402,521 persons, "$ 533,190,249". Cases and coupons are the sum of the 75 counties in both years; SFY 2024 persons are not (the counties sum to 378,574, 1,262 more).
- The next page (SFY 2024 page 120) is "SNAP RECIPIENTS BREAKDOWN BY AGE" by county, with columns `0 - 6 7 -18 19 - 30 31 - 45 46 - 64 65 & Over Recipients`.
- August 2019 COOR header, for reference: "SNAP" / "Participation" / "August 2019" / "County Cases Persons Coupons".

## 5. Months

- No monthly county series exists from January 2023 on. The COOR is monthly from January 2008 to August 2019 only.
- Annual county tables were confirmed for SFY 2023 and SFY 2024. The SFY 2022 report is listed but was not opened.
  Rechecked 2026-12-04: the SFY 2022 report has the same table on page 159 (State Total 236,854 cases, 462,877 persons, $585,107,157), and its counties sum to all three. SFY 2025 is not posted. July 2025 falls in SFY 2026. The last three reports were posted about 12 to 18 months after their SFY ended (07/10/2023, 09/04/2024, 12/16/2025), so a report covering July 2025 should not be expected before late 2027.
- July 2025: absent. 2026 months: absent.

## 6. Hazards

- No fetch blocking: every page, AJAX call and PDF answered 200 to the project user agent. The browser agent was not needed.
- The report lists live in wpDataTables tables that load through admin-ajax with a per-page nonce. Static HTML shows only the first 25 rows, so a scraper must fetch the page, read the nonce and POST to `get_wdtable`.
- The site was reorganised in April 2026: new "current" pages with empty tables, and the old tables moved to archive pages. The DCO archive says it "will not be updated after April 2027", which may mean it will be removed after that date. Old links under `/images/uploads/dco/` (still used by the Performance Center) are from an earlier site layout. The file name `...FINALDRAFT.pdf` for SFY 2024 hints that the file could be replaced in place.
- Definitional differences from FNA: unduplicated annual counts, persons "based on household size" (which can include ineligible members), and coupons issued before cancellation adjustments.
- Wayback (CDX, 2026-10-15):
  - `humanservices.arkansas.gov/wp-content/uploads/COOR` (prefix): 29 URLs, the latest month `COORAugust2019_Final.pdf`.
  - `humanservices.arkansas.gov/images/uploads/dco/` (prefix): 226 URLs, with COOR files up to `COORAugust2019_Final.pdf` and nothing later.
  - `humanservices.arkansas.gov/about-dhs/dco/reports` (prefix): 2 captures (2017 and 2020).
  - `wp-content/uploads/` filtered on SNAP / caseload / county / COOR / Operational / Participation: 398 URLs. None is a SNAP caseload or participation report after 2019. The 75 `<County>-County.xlsx` files captured 2023-10-25 are a "Provider Freedom of Choice List" (`Pulaski-County.xlsx` opened from Wayback, 26,646 bytes; it is 404 live), and `DCFS_County_Data_*.pdf` are 404 captures.

## 7. Download check

`Annual-Statistical-Report-2024-12_01_25_FINALDRAFT.pdf` (5,049,344 bytes, 217 pages), fetched with curl and the project agent. Page 119 reads "ARKANSAS DHS STATISTICAL REPORT", "SUPPLEMENTAL NUTRITION ASSISTANCE PROGRAM", "PARTICIPATION", "SFY 2024", then the two header lines quoted in §4. Data lines look like "ARKANSAS 1,155 2,201 $3,126,577 LEE 1,179 2,112 $3,526,003" and "DREW 1,375 2,590 $3,613,349 PULASKI 31,495 60,688 $85,489,289", the left column ends alone with "LAWRENCE 1,551 3,024 $4,020,431", and the total line is "State Total 192,853 377,312 $525,649,705". A regex found 75 county entries. Also downloaded: `Annual-Statistical-Report-2023.pdf` (6,049,365 bytes, 261 pages, the same layout on page 160) and `COORAugust2019_Final.pdf` (1,123,679 bytes, 63 pages; page 19 begins "SNAP", "Participation", "August 2019", "County Cases Persons Coupons", "Area 1 Total 33,126 76,040 $8,019,621", "Baxter 2,005 4,024 403,784").

## Parser brief

Not a panel source: no monthly county counts in 2023 to 2026, no July 2025, and no 2026 months. If annual county figures are wanted as a cross-section:

1. Get the archive table through `get_wdtable&table_id=81` (nonce from the archive page) and take rows titled "Annual Statistical Reports <YYYY>".
2. Find the page whose text contains "SUPPLEMENTAL NUTRITION ASSISTANCE PROGRAM", "PARTICIPATION" and "SFY <YYYY>". Apply `([A-Z][A-Z\. ]+?) ([\d,]+) ([\d,]+) \$ ?([\d,]+(?:\.\d\d)?)` to each line, allowing for two counties per line, the "$ " with a space and the `.00` cents in SFY 2023.
3. Expect 75 counties. Assert that cases and coupons sum to `State Total`. Do not assert it for persons: in SFY 2024 the 75 counties sum to 378,574 and the report prints 377,312 (1,262 fewer), while SFY 2023 and SFY 2022 sum exactly. Page 121 prints each year's statewide "SNAP Unduplicated Persons" (462,856 for SFY 2022, 400,862 for 2023, 377,312 for 2024, with the note "The total count of clients served each year was unduplicated within this program."). The SFY 2022 and 2023 tables print the county sums as their State Totals (462,877 and 402,521), and the SFY 2024 table prints the statewide unduplicated figure, which counts once a person served in two counties. Measures: `cases_unduplicated_sfy`, `persons_unduplicated_sfy`, `benefits_usd_sfy`. Do not mix these with the monthly measures.

Arkansas needs a public records request to DHS/DCO for monthly SNAP cases and persons by county, January 2023 onward. That would be the continuation of the COOR "SNAP Participation" table if DCO still produces it internally, which is unconfirmed.
