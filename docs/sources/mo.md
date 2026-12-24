# Missouri (mo) — source verification

Checked 2026-10-13; the dashboard, 2026-12-23 and 24.

## In brief

Missouri has 47 months, 2023-01 to 2026-11, from two sources. The monthly PDF report carries
January 2023 to May 2026 (dss.mo.gov to February 2026, the DSS Records Request Center after),
and DSS's Tableau dashboard, which has the same tables, carries June 2026 on. Of the 45 months
FNA has, persons equal FNA's in 43 and households in 40. May and June 2024 are transposed on
the FNA side (ratios 0.991 and 1.009), inside the tolerance, so no month carries `fns_gap`, and
in June, July, and August 2026 the dashboard prints one household fewer than FNA. July 2025:
662,806 persons and 326,153 households, equal to FNA. Benefits run 0.987 to 1.015 of FNA except
four FNA-side dips (May 2024 1.188). The 116 units, `mo:not_available` among them, sum exactly
to STATEWIDE (`mo:state`) on counts in every month.

**Where the two sources overlap, the report is the panel's.** Over the 17 months both hold for
participation (January 2025 to May 2026), 13,917 of 13,923 figures are equal. The six are three
corrections of one, each in a county and in the state's total: Phelps's persons in April 2025
(4,755 on the dashboard, 4,754 in the report) and Jackson's households in April and May 2026.
FNA's totals equal the report's in all three. Applications received and expedited are equal in
every county compared. Applications approved, rejected and processed equal the report's
statewide from November 2024 on, and differ by a few in about a third of the county figures
(section 8). `parse mo` compares every shared month and stops at any other difference.

**Applications expedited break in November 2024.** The state prints 14,405 in October 2024 and
9,114 in November, and the count stays down. As a share of the applications received in the same
month, statewide, it is 22.3 to 29.4 percent from January 2023 to October 2024 and 15.3 to 26.8
percent from November 2024 to November 2026 (the 26.8 is July 2026; the next highest is 23.6). Two
comparisons show how widely it falls:

- *The count, October against November 2024.* It is lower in 106 of the 115 counties (St. Louis city
  among them), equal in one and higher in eight. The row for no county is lower too, so 107 of 116 units.
- *The share of applications received, November 2023 to October 2024 against November 2024 to October
  2025, each unit's twelve months added together.* It is lower in 114 of the 115 counties and in the
  row for no county, 115 of 116 units; Worth County is the exception. The median unit's share in the
  second year is 0.70 of its share in the first. Applications received fall 5 percent statewide.

No report remarks on it, the tables' headings, notes and
glossary are the same on both sides, and later reports repeat both figures. The dashboard's
expedited column is blank in every county from January to October 2024 and starts in November
2024, the month of the fall. A sudden and statewide step at the month DSS's own
later series begins fits a change in how the applications are counted, or in which system counts them, better
than a change in need. DSS has published nothing that says so and has not been asked. The
measure's November 2024 rows carry `series_break` and its earlier rows `before_series_break`
(`panel.MEASURE_BREAKS`); no other measure does (decided 2026-12-24).

**Jefferson County, June 2025 on.** The county prints 16,472 persons in May 2025, then 17,805,
22,832, 34,766 and 42,863 in September, 32,788 in October and 25,697 in November, and 24,600 in
May 2026. Households, children and benefit dollars move with it (households 7,862 in May 2025,
20,500 in September and 11,129 in May 2026). No other county moves the opposite way: in July,
August and September 2025 the largest fall in any other county is 1,093 persons, against
Jefferson's rises of 5,027, 11,934 and 8,097. The other 115 units together fall 1.1 percent in
August and 1.2 percent in September, rise 0.3 percent in October as Jefferson falls by 10,075,
and fall 1.6 percent in November. That would fit cases from many counties being counted in
Jefferson for a time, and nothing in the report confirms it. FNA's state totals equal the
report's throughout, so the comparison with FNA cannot show it. The rows are kept as printed
with no flag, and a change measured across these months in Jefferson is not a change in the
county's participation alone (checked 2026-12-22).

The dashboard's months continue the decline without returning to the old level: 23,955 persons
in June 2026, 24,085 in July, 24,039 in August, 24,169 in September, 23,518 in October and
22,310 in November, 35 percent above May 2025. The county held 2.5 percent of the state's
recipients before the rise, 6.4 percent in September 2025, and 3.8 to 3.9 percent in every month
since June 2026.

Its applications moved first. Table 8 prints 1,037 applications received in Jefferson in May
2025 and 4,939 in June, 7,949 in July, 5,654 in August, 5,232 in September, 1,405 in October,
4,736 in November and 1,555 in December, against 1,037 to 1,594 in every month from January 2023
to May 2025. The other 115 units together received 45,843 in May, 42,571 in June, and 28,139 in
November, a month in which they had received 47,218 a year earlier. The dashboard also places
fewer processed applications in Jefferson than the reports did, by 29 to 80 in each month from
June to September 2025, and more in other counties. Both fit applications from elsewhere being
recorded under Jefferson; neither proves it (checked 2026-12-24).

## 1. Index and file discovery

- The report is the "Family Support Division / MO HealthNet Division Monthly Management Report" (PDF title " Monthly Management Report"), published by DSS. It now lives in two places, neither of them the old Research and Evaluation index.
- https://dss.mo.gov/re/ redirects to https://dss.mo.gov/reports ("DSS Reports"), which carries the notice: "Monthly Management Reports for the Children's Division and Family Support/MO HealthNet Division have moved. You can now find these records on the DSS Records Request Center under the "Trending Topics" section." The old index https://dss.mo.gov/re/fsd_mhdmr answers 403 with a body that still lists four reports (November 2025 to February 2026). The inventory URL https://dss.mo.gov/re/pdf/fsd_mhdmr/0226-family-support-mohealthnet-report.pdf, and with it the whole `/re/pdf/fsd_mhdmr/` pattern, is 404.
- **DSS Records Request Center (March to May 2026).** https://dssmo.govqa.us/WEBAPP/_rs/BusinessDirectory.aspx (GovQA; redirects to a session URL `_rs/(S(<id>))/...`). "Trending Topics", category "Public Records (37)". Each record is `BusinessDisplay.aspx?did=<n>` with one link `DownloadFile.aspx?sSessionID=&aid=<a>&fid=<f>`, which 302s to an Azure Government blob with a signed URL (`1dssmo.blob.core.usgovcloudapi.net/dssmo/<uuid>.pdf?...&se=<expiry>&...`, expiry three days out). Family Support records found by walking did=1 to 50 (51, 55, 60, 70, 100 empty):

  | did | title | file name (Content-Disposition) | bytes | Last-Modified |
  | --- | --- | --- | --- | --- |
  | 18 | FSD MMR 2021 | FSD_MMR_2021.pdf | 18,829,791 | 2026-05-06 |
  | 19 | FSD MMR 2022 | FSD_MMR_2022.pdf | 19,600,270 | 2026-05-06 |
  | 20 | FSD MMR 2023 | FSD_MMR_2023.pdf | 24,481,106 | 2026-08-10 |
  | 21 | FSD MMR 2024 | FSD_MMR_2024.pdf | 18,911,089 | 2026-05-06 |
  | 22 | FSD MMR 2025 | FSD_MMR_2025.pdf | 25,644,710 | 2026-05-06 |
  | 23 | FSD MMR January 2026 | January_2026__1_.pdf | 3,323,009 | 2026-05-06 |
  | 24 | FSD MMR February 2026 | February_2026__1_.pdf | 3,358,300 | 2026-05-06 |
  | 25 | FSD MMR March 2026 | March_2026__1_.pdf | 3,855,100 | 2026-05-06 |
  | 35 | FSD MMR March 2026 | (no file) | | |
  | 38 | FSD MMR April 2026 | FSD_MMR_April_2026.pdf | 6,662,796 | 2026-07-09 |
  | 39 | FSD MMR May 2026 | FSD_MMR_May_2026.pdf | 3,498,812 | 2026-07-09 |

  (aid/fid: 2021 23338/201615, 2022 23339/201616, 2023 23340/229459, 2024 23341/201618, 2025 23343/201623, Jan 2026 23344/201624, Feb 2026 23345/201625, Mar 2026 23346/201797, Apr 2026 25207/220222, May 2026 25208/220225.) The Children's Division series on the same directory runs to "CD MMR August 2026" (did 41); the FSD series stops at May 2026.
- **dss.mo.gov media pages (January 2023 to February 2026, one file per month).** The Drupal sitemap (https://dss.mo.gov/sitemap.xml, four pages, 7,203 URLs) lists `https://dss.mo.gov/family-support-division-mo-healthnet-management-report-<month>-<yyyy>` back to 2010; the same page also answers at `/media/pdf/<slug>`. Each page embeds a PDF viewer whose `file=` parameter is the real file, `https://dss.mo.gov/sites/mydss/files/media/pdf/<upload yyyy>/<upload mm>/<name>.pdf`. The file name has two forms, `fsd-mohealthnet-report-MMYY.pdf` (February to December 2023) and `MMYY-family-support-mohealthnet-report.pdf` (January 2023, 2024 onward), and the directory is the upload month, not the report month (2023 and most 2024 files under `2026/02/`, January and February 2024 and 2025 under `2025/09/`, March to December 2025 under `2026/01/`, January 2026 under `2026/02/`, February 2026 under `2026/03/`). Examples: July 2025 https://dss.mo.gov/sites/mydss/files/media/pdf/2026/01/0725-family-support-mohealthnet-report.pdf ; February 2026 https://dss.mo.gov/sites/mydss/files/media/pdf/2026/03/0226-family-support-mohealthnet-report.pdf .
- Two irregular months: September 2023 has no page in the sitemap and its slug 404s, but the file https://dss.mo.gov/sites/mydss/files/media/pdf/2026/02/fsd-mohealthnet-report-0923.pdf answers 200 (3,841,614 bytes). March 2024 has no `march-2024` page; its file `2026/02/0324-family-support-mohealthnet-report.pdf` is served from the page slugged `...-january-2024-0`.
- **Tableau.** https://dss.mo.gov/press/fsd-monthlypublishedreports ("FSD/MHD Monthly Published Reports", linked from https://dss.mo.gov/press/public-data) embeds https://dataviz.mo.gov/t/missouri/views/MonthlyPublishedReporting-FSDMHD/CoverPage (Tableau Cloud, server 2026.2.6). New months land here since June 2026. Section 8 has what it holds and how it is read. `CoverPage.csv` and `CoverPage.png` redirect to a sign-in page.
- Not found: no "Food Stamp Program county data" page, Excel or CSV series on dss.mo.gov. data.mo.gov (Socrata catalog API, queries "SNAP", "food stamp", "food assistance", "family support") has no SNAP participation dataset; the only DSS hit is "Family Support Division Resource Centers" (dsx5-5mwh), office locations. https://dss.mo.gov/re/fsdar holds the FSD Annual Report FY 2021 to FY 2025 (annual, not used).

## 2. Format

PDF, one report per month, 77 pages, generated from Word ("Microsoft® Office Word 2007"). The yearly Records Center files (2021 to 2025) are 18 to 26 MB and presumably the year's reports bound together; their internal structure was not inspected in this check. Text layer is clean on the table pages (pdfplumber `extract_text` and `extract_tables` both read the county tables with no OCR); the May 2026 cover page has a spacing glitch ("MonthlyM anagement"), the tables do not. Page size 612 × 792.

## 3. Geography

116 rows below `STATEWIDE` in Table 9, in both files read: 114 counties, `ST LOUIS CITY`, and `NOT AVAILABLE` (the report does not define the row; read here as cases with no county on file). Names are upper case without punctuation (`ST CHARLES`, `ST LOUIS COUNTY`, `STE GENEVIEVE`, `MCDONALD`). No combined units or sub-county offices. `NOT AVAILABLE` is inside `STATEWIDE`: July 2025 178 households, 479 persons, $93,468; May 2026 184, 464, $97,069.

## 4. Measures

SNAP section, Tables 7 to 10 (PDF pages 21 to 27, printed pages 17 to 23):

- **Table 7, SNAP PROGRAM PARTICIPATION** (statewide only): report month, the two before it and the same month a year earlier, for applications received, approved, rejected, expedited, average days to process, households receiving, persons receiving, children, disabled, adults 18-59, adults 60+, total benefits issued (to the cent), average benefit per household and per person, with percent changes.
- **Table 8, SNAP APPLICATIONS** (county, two pages): RECEIVED, APPROVED, REJECTED, PROCESSED, EXPEDITED APPLICATIONS.
- **Table 9, SNAP PARTICIPATION** (county, two pages): HOUSEHOLDS, PERSONS, TOTAL BENEFITS ISSUED (whole dollars), AVERAGE BENEFITS PER HOUSEHOLD, AVERAGE BENEFITS PER PERSON (dollars and cents).
- **Table 10, SNAP PERSONS** (county, two pages): CHILDREN, DISABLED, ADULTS AGE 18-59, ADULTS AGE 60+, TOTAL PERSONS. The four categories sum to TOTAL PERSONS (Adair July 2025: 914 + 384 + 801 + 339 = 2,438).
  - *What DISABLED holds (checked 2026-10-23, decided: keep the printed columns and note this).* The ADULTS heading spans only the two age columns; DISABLED stands beside CHILDREN with no age; the glossary is acronyms only. Against the FNA Quality Control microdata for Missouri, FY 2024 (793 households; participants weighted by FYWGT): children 44.4 percent of persons, of whom 1.9 points have a disability (DISi = 1); adults 18 to 59 with a disability 12.2; without 29.9; 60 and over 13.5. Table 10's FY 2024 months print children 41.8, DISABLED 13.1 to 13.5, 18-59 31.7 to 32.2, 60+ 13.0 to 13.2. The printed shares fit a DISABLED column that holds disabled persons of any age, with CHILDREN excluding them (children 42.5 expected against 41.8 printed), better than a CHILDREN column of every child (44.4 against 41.8, about 1.5 standard errors off). Suggestive, not decisive. So `persons_children` is probably the non-disabled children, about 2 percent of persons short of the other states' definition, and `persons_adults` (persons less children) long by the same; the share is stable across months (disabled 12.7 to 13.5 percent from January 2024 to May 2026), so a log change in either series is barely moved. DSS has not been asked.

Units: households, persons, USD, application counts. Statewide July 2025 (Table 7 and Table 9): 326,153 households, 662,806 persons, $130,476,675 issued. May 2026: 300,721 households, 614,331 persons, $120,900,852.

## 5. Months

- dss.mo.gov: every month January 2023 to February 2026 (38 files, each resolved and HEAD-checked today, returning a PDF length and Last-Modified; September 2023 and March 2024 by the irregular routes above).
- Records Center: March, April and May 2026 as single reports, January and February 2026 again, and 2021 to 2025 as yearly files.
- Latest: May 2026 (Records Center, uploaded 2026-07-09). Nothing for June 2026 or later in either place; the Children's Division series on the same directory has reached August 2026, so the FSD series is running about two months behind it.
- Checked again 2026-12-01: both routes still end at May 2026 (38 dss.mo.gov files and five Records Center files, every one unchanged), so the series is now more than six months behind the calendar.
- The dashboard has June to November 2026 (seen 2026-12-23), and the panel reads every month after May 2026 from it. It lists participation from January 2025 and applications from January 2024; the months the reports also carry are read from the reports, and compared.
- July 2025: present (dss.mo.gov file above, 5,149,019 bytes, Last-Modified 2026-01-20).
- The county tables carry the report month only, so each month needs its own report. Table 7's extra columns are statewide.

## 6. Hazards

- Fetch: no blocking. dss.mo.gov (Imperva CDN, sets `incap` cookies) answered 200 to both the project agent and a Chrome agent for pages and PDFs; the Records Center answered 200 to both, and `DownloadFile.aspx` works without a session or cookie through the sessionless `_rs/` path. Tableau's CSV and image exports need a sign-in; the dashboard itself does not (section 8).
- The Records Center download is a redirect to a signed blob URL that expires in three days. Log the `DownloadFile.aspx?aid=&fid=` URL as the source and the blob URL only as a header; never store the blob URL as the address.
- A record can be replaced in place: FSD MMR 2023 carries fid 229459 and Last-Modified 2026-08-10, three months after the others (fids 2016xx, 2026-05-06). There is also a second "FSD MMR March 2026" record (did 35) with no file. Archive each fetch as a vintage.
- February 2026 exists as two different files: dss.mo.gov 4,666,555 bytes (Last-Modified 2026-03-19) and the Records Center 3,358,300 bytes. January 2026 is the same size in both (3,323,009). The two February files were not compared; they may differ only in rendering, or in figures.
- Revisions at statewide level look absent where checked: May 2025 households 322,265, persons 655,940, benefits $128,936,308 in the July 2025 report's Table 7 and in the May 2026 report's Table 7 alike. County revisions cannot be seen, since each county figure appears in one report only.
- Benefits in Table 9 are whole dollars, so the county sum misses `STATEWIDE` by rounding: $130,476,676 against $130,476,675 in July 2025, $120,900,849 against $120,900,852 in May 2026. Households and persons sum exactly in both months.
- dss.mo.gov file names and upload directories are irregular (two naming forms, upload-month directories, a missing sitemap page for September 2023, March 2024 under a January slug). Read the viewer `file=` from each month's page, and keep the two irregular months as explicit cases; do not generate URLs.
- The FSD series has moved once already (Research and Evaluation index, then dss.mo.gov media pages, then the Records Center) within the window, and the old URLs are dead. Expect another move.
- October and November 2025 (the federal shutdown, which cut Ohio's October issuance to a tenth) were not opened here. File sizes vary widely (2.7 MB for February 2025 to 10.0 MB for August 2025, against 77 pages in both files read), so size says little about content.
- **Suppression:** none. No report mentions withheld counts, and the application rows print zeros and every small count (Worth County prints 1 rejected application in November 2024). So does the dashboard. The units' households and persons sum to the state total in all 47 months, January 2023 to November 2026. The smallest county caseload is Worth's, with 67 households and 116 persons. Checked 2026-12-24 by searching the text of every archived file for wording about withheld counts, and by the smallest figures printed.
- **Which copy is read.** `parse mo` reads each month through May 2026 from its report, as the latest fetch found it, and each later month from the newest archived copy of the dashboard's tables (section 8). It prints each figure a later copy of the dashboard changed. A month on both sites (January and February 2026) is read from dss.mo.gov, and two files for one month from the same site stop the parse.

## 7. Download check

`0725-family-support-mohealthnet-report.pdf` (5,149,019 bytes, sha256 `a383ced3dd9e2437f09fb91fe311e6424efda5223677e1d63af8e40c532574e2`) via curl with the project agent from dss.mo.gov. 77 pages. Table 9 is PDF pages 24 and 25 (printed 20 and 21). Page 24 text, verbatim:

```text
TABLE 9
SNAP PARTICIPATION
JULY 2025
TOTAL AVERAGE AVERAGE
BENEFITS BENEFITS BENEFITS
HOUSEHOLDS PERSONS ISSUED PER HOUSEHOLD PER PERSON
STATEWIDE 326,153 662,806 $130,476,675 $400.05 $196.85
ADAIR 1,251 2,438 $444,515 $355.33 $182.33
ANDREW 468 1,010 $191,603 $409.41 $189.71
ATCHISON 178 375 $64,708 $363.53 $172.55
```

`extract_tables` gives the header row `['', 'HOUSEHOLDS', 'PERSONS', 'TOTAL\nBENEFITS\nISSUED', 'AVERAGE\nBENEFITS\nPER HOUSEHOLD', 'AVERAGE\nBENEFITS\nPER PERSON']`. Page 24 runs ADAIR to LIVINGSTON; page 25 repeats the title and header and runs MACON to WRIGHT, then `NOT AVAILABLE 178 479 $93,468 $525.10 $195.13`, then the footer `DSS FSD/MHD Monthly Management Report 21`. There is no total row at the bottom; `STATEWIDE` at the top of page 24 is the total. St. Louis: `ST LOUIS CITY 31,559 56,241 $12,072,864 $382.55 $214.66`, `ST LOUIS COUNTY 47,872 98,513 $20,620,212 $430.74 $209.31`. Table 8 (pages 22 and 23) and Table 10 (pages 26 and 27) have the same two-page layout, `STATEWIDE` first, and each carries a `NOT AVAILABLE` row. Table 7 (page 21) header: `Jul-2025 Jun-2025 May-2025 Jul-2024 LAST MONTH 2 MONTHS AGO LAST YEAR`.

Second file, the latest: `FSD_MMR_May_2026.pdf` from the Records Center (3,498,812 bytes, sha256 `2e1ee7b003e37537bb35b8b26a0d6d318761bddaabc55813fded1eebddf5e8d4`), 77 pages, the same page map: Table 9 on pages 24 and 25 with `MAY 2026`, `STATEWIDE 300,721 614,331 $120,900,852 $402.04 $196.80`, `ADAIR 1,092 2,145 $391,739 $358.74 $182.63`, 116 rows below `STATEWIDE`, last `NOT AVAILABLE 184 464 $97,069 $527.55 $209.20`. Table 7 header `May-2026 Apr-2026 Mar-2026 May-2025 ...`. Both files were deleted after reading; nothing was archived.

## 8. The dashboard

Read 2026-12-23 and 24, in a browser and through its own requests.

**Access.** The page's script asks https://webservices.mo.gov/oa/tableau-jwt for a guest token,
which the address gives any visitor and any origin (`access-control-allow-origin: *`; good for
about ten minutes, scope `tableau:views:embed`), and posts it to dataviz.mo.gov to open the
view. A fresh browser profile with no account makes the same two calls. `fetch/mo_dashboard.py`
makes them with the project's agent, and holds no credential of its own. Without the token the server sends
the visitor to a sign-in page, and the fetch stops there. dataviz.mo.gov has no robots.txt (404);
those of dss.mo.gov and mo.gov exclude only administrative, search and account paths. Neither
the Privacy Policy nor the Data Policy of mo.gov has a rule on automated access. The Data Policy
(https://mo.gov/data-policy, read 2026-12-24) says that "applications using data supplied by this site must include" its
disclaimer. Missouri's notes page prints it, word for word (`disclaimer` in
`docs/site/state-notes.yaml`; decided 2026-12-24).

**Contents.** The workbook keeps the report's table numbers, 1 to 21. The three county tables have
the report's 117 rows; Table 8 calls the row for no county `STATE COUNTY`, where Tables 9 and 10
call it `NOT AVAILABLE`, and DeKalb is `DEKALB`, or `DE KALB` as in the report in
all but one month of Table 10. Each table has one DATE list.

| table | months listed | columns |
| --- | --- | --- |
| 8, applications | 2024-01 to 2026-11 | received, approved, rejected, processed, expedited (blank before 2024-11) |
| 9, participation | 2025-01 to 2026-11 | households, persons, benefits issued, two averages |
| 10, persons | 2025-01 to 2026-11 | children, disabled, adults 18-59, adults 60+, total |

November 2026: 288,381 households, 589,824 persons, $120,976,268; Adair 1,023, 1,962 and
$379,644. The workbook was last published 2026-12-22, 22 days after November ended, and says that
expedited data are "not available until mid-month".

**Comparison with the reports**, by unit name, in each month both hold.

| table | months | figures | equal | different |
| --- | --- | --- | --- | --- |
| 9: households, persons, benefits | 17 | 5,967 | 5,961 | 6, each by one |
| 10: children, disabled, 18-59, 60+ | 17 | 7,956 | 7,956 | 0 |
| 8: received | 22 | 2,574 | 2,574 | 0 |
| 8: expedited | 15 | 1,755 | 1,755 | 0 |
| 8: approved | 22 | 2,574 | 1,573 | 1,001 |
| 8: rejected | 22 | 2,574 | 2,025 | 549 |
| 8: processed | 22 | 2,574 | 1,428 | 1,146 |

The decided applications (approved, rejected, processed) are placed in other counties by a few,
and the state's totals are equal in the 15 months compared from December 2024. The largest
differences there are Jefferson's 80 of 5,093 in August 2025, and 10 in 2026. In January to May and October 2024
the state's totals differ too: by 1 to 423 processed, except in January 2024, where the dashboard has 30,483 processed
against the report's 58,593, so its first month is incomplete. The panel takes no 2024 or 2025 application count from the dashboard.

**Blank cells.** Table 8 leaves a cell blank where the report prints 0, and leaves Processed blank
where approved or rejected is. Every blank expedited cell in the 15 months compared is 0 in the
report. The parser reads a blank as 0 only where the printed cells already sum to TOTAL, and
computes a blank Processed as approved plus rejected, flagged `derived` (Worth County, September
2026, the one so far); in the reports processed equals the two in all 4,797 rows.

**Months of Table 8 that are not archived.** In seven months (June, July, September and November
2024, and October to December 2025) Table 8 has a row headed by an eight-digit number where a
county's name belongs, with one application in it. The number may identify a case. The fetch
therefore asks Table 8 for nothing before January 2026 (`FIRST_READ`), and the archive holds none
of those rows; the reports carry the months.

A later month may have such a row. Before a response is stored, the names of its rows must be
exactly the 115 counties' and the two others above. The count of rows would not do, since in a month
when one county has no row the count is still 117. The refusal says how many names are not known and which known ones are
missing, and prints none of the unknown ones, because the hosted fetch's output is public.
The rows are not the only place such a number could be, since the three tables come from one workbook. So a
response is refused in the same way, and the number is not printed, when a string anywhere in its data
dictionary or its DATE list is five or more digits with nothing else but spaces. The dashboard's figures are strings too, but a figure of
that size has commas, and no string in those places in the 57 archived responses is a bare number.
Two things are not checked: the ids Tableau gives its own objects elsewhere in every response, which
are bare numbers of that length, and a number sent as an integer, which looks like any benefit total.
In Table 9 or 10 it stops the fetch before anything is stored. In Table 8 it leaves that table, every
month of it, out of the pull: Tables 9 and 10 are stored, their addresses in the log say `without=8`, and the command
exits 1, so that a person looks. `parse mo` then keeps the copy of Table 8 it already has for each
month, and for a month it has none of it prints a line and writes every application count as null,
`not_reported` and citing no file. Every later fetch that reads the month leaves the whole table out
again, the newer months with it, until DSS corrects the row or `FIRST_READ` is moved past the month, which then stays null.

## Parser brief

1. Fetch: for January 2023 to February 2026, read each month's dss.mo.gov page (sitemap slugs `family-support-division-mo-healthnet-management-report-<month>-<yyyy>`), take the viewer `file=` URL and fetch it; September 2023 (`2026/02/fsd-mohealthnet-report-0923.pdf`, no page) and March 2024 (page `...-january-2024-0`) are explicit cases. From March 2026, walk the Records Center directory for titles `FSD MMR <Month> <YYYY>` and fetch `DownloadFile.aspx?sSessionID=&aid=&fid=` through the sessionless `_rs/` path, logging that URL rather than the expiring blob URL. Archive everything as vintages; prefer the dss.mo.gov copy where both exist, and record that February 2026 has two different files.
2. Locate tables by content, not page number: a page whose first three lines are `TABLE 9`, `SNAP PARTICIPATION`, `<MONTH> <YYYY>`. Expect exactly two such pages; take the report month from line 3 and check it against the file name or record title.
3. Check the header line is `HOUSEHOLDS PERSONS ISSUED PER HOUSEHOLD PER PERSON` (with the two lines above it); refuse otherwise.
4. Read rows `NAME count count $dollars $avg $avg` from both pages; skip the repeated header and the footer. Expect `STATEWIDE`, 114 counties, `ST LOUIS CITY` and `NOT AVAILABLE`, 117 rows in all; refuse an unknown or missing name. Map names to FIPS through a crosswalk (`ST LOUIS CITY` 29510, `ST LOUIS COUNTY` 29189, `STE GENEVIEVE`, `MCDONALD`); `NOT AVAILABLE` becomes unit `mo:not_available` with null `county_fips`.
5. Emit `households`, `persons`, `benefits_usd` per county; `STATEWIDE` as `mo:state` with `state_total`. Averages are ratios: mechanism table or drop.
6. Assert county households and persons (including `NOT AVAILABLE`) sum exactly to `STATEWIDE`; allow benefits to differ by a few dollars of rounding, and check `STATEWIDE` against Table 7's report-month column.
7. Optional in the same pass: Table 10 (persons by children, disabled, 18-59, 60+; assert they sum to TOTAL PERSONS) and Table 8 (applications received, approved, rejected, processed, expedited) to the mechanism table, both located the same way.

## Pipeline notes: the dashboard (2026-12-24)

Built in `fetch/mo_dashboard.py` and `parse/mo_dashboard.py`, with `parse/mo.py` making the rows
from both sources; tests in `tests/test_mo_dashboard.py`, on the archived session from November
back to May 2026, cut to the parts the parser reads.

- `fetch mo` reads the dashboard and then the reports, and a failure of one does not stop the
  other; `--only dashboard` or `--only reports` takes one. A run opens each of the three tables, reads the
  latest month, and steps back five more (18 responses, about 90 seconds). `--all-months` reads the
  whole list.
- A pull is stored whole, but for a Table 8 left out (section 8), and only when a figure in it is new or changed. A response is 1.2 MB,
  0.3 MB gzipped, so a routine pull that finds something is about 5.5 MB. The token, the sign-in and the reply that opens a session, which
  names the guest account and the workbook's owner, are never stored.
- The first two responses of each session carry a Mapbox key of Tableau's own, sent to every visitor
  for drawing maps. It is replaced with filler of the same length before the response is stored, and the
  log line's `note` says so. A response that still holds a Mapbox key or a JSON web token stops the fetch
  before anything is stored.
- The first pull is 57 responses, 17 MB. Its session went on past January 2026 in Table 8, for the
  comparison above, and those later responses were not archived. The log's `fetched_at` is the time they were archived,
  within four minutes of when they were served.
- A fetch stopped while it is storing leaves an incomplete pull in the archive. The next fetch counts it for nothing
  and stores a whole one, even where no figure is new. `parse mo` refuses while the newest pull is
  incomplete, and once a later one is whole it passes over the incomplete one and prints a line saying so.
- A reply that is not what the page sends (a maintenance page, a changed layout) fails the dashboard with an
  error that does not repeat the reply, and the reports are still fetched.
- `parse mo` reads every report, compares the months both hold, and adds each later month from the
  newest archived copy of its three tables. It refuses a month missing from the run or short of a table (Table 8 left out apart), and a
  difference from a report other than the six corrections named in `REVISED` and county counts of
  decided applications within 15.
- If DSS posts a report for June 2026 or later, the panel's figures for that month will come from
  the report, but `parse mo` will probably stop first. In June, July, and August 2026 the dashboard is one household below
  FNA, whose figures have equaled the report's where the dashboard was one lower before, and `REVISED` does not name
  those months. Compare the two, add the corrections to `REVISED`, and parse again.

## Pipeline notes (2026-10-13)

Built in `fetch/mo.py`, `crosswalk/mo.py`, `parse/mo.py` and
`commands/mo.py`; tests in `tests/test_mo.py` on the July 2025 (dss.mo.gov)
and May 2026 (Records Center) files.

- Archive: 43 PDFs, 165 MB, fetch date 2026-10-13. dss.mo.gov gave the 38
  months January 2023 to February 2026 (the sitemap's pages plus September
  2023 from its explicit file, March 2024 from the `january-2024-0` page);
  the Records Center gave January to May 2026. Each is
  `<YYYY-MM>_<original name>`; the Records Center name is the
  Content-Disposition name, which arrives on the blob response, so the
  fetcher reads it with a HEAD first. The log carries the
  `DownloadFile.aspx?sSessionID=&aid=&fid=` address; the blob URL is not
  logged at all, since the fetch log has no field for redirect headers.
- Neither route's HTML is archived. The dss.mo.gov pages differ on every
  request (an Imperva script token) and the Records Center pages carry a
  session; the PDF and its logged URL are the record.
- The Records Center directory shows 15 records a page through ASP.NET
  postbacks, so the fetcher walks `BusinessDisplay.aspx?did=` from 1 and
  stops after 15 empty ids; on this run the last record was did 41. A
  record titled "Sample Trending Topic" carries four files; only titles
  `FSD MMR <Month> <YYYY>` are taken, and yearly `FSD MMR <YYYY>` records
  are passed over. did 35 (a second "FSD MMR March 2026") still has no file.
- January 2026 is byte-identical on both routes. The two February 2026
  files (4,666,555 and 3,358,300 bytes) agree in all 1,404 parsed figures.
  The parser reads the dss.mo.gov copy where both exist.
- Corrections to the sections above: the report prints DeKalb as
  `DE KALB` (Census `DeKalb County`), the one county name besides
  `ST LOUIS COUNTY` that needs an alias. STATEWIDE's issuance in Table 9
  is printed without `$` in August to October 2023 and with `.00` in
  January and February 2024; county rows always print `$` and whole
  dollars. Table 7's issuance is whole dollars without cents in 2023 and
  without `$` in April 2025, and its column heading is upper case
  (`JAN-2023`) in January 2023 against `Jul-2025` later. The May 2025
  report's Table 7 misprints its last-year column as `May-2025`.
- STATEWIDE in Table 9 and the report-month column of Table 7 agree on
  households and persons in every month; issuance differs by $1 in November
  2023 and $2 in September 2023. Households and persons of the 116 units
  sum exactly to STATEWIDE in every month; issuance misses by rounding,
  between $8 under and $5 over.
- Table 10's categories sum to its TOTAL PERSONS in every row, and that
  total equals Table 9's persons everywhere except April 2025: Phelps
  4,755 in Table 10 against 4,754 in Table 9 (and so STATEWIDE 652,428
  against 652,427, Table 7 agreeing with Table 9). The parser keeps Table
  9's persons and flags Phelps' and STATEWIDE's four category rows
  `component_mismatch`. Table 10's total is not emitted.
- The federal shutdown months are ordinary in Missouri: issuance
  $133,522,968 in October 2025 and $129,963,719 in November, against
  $131,521,057 in September.
- Reconciliation against FNA (persons and households, 41 months): exact in
  39 months. May and June 2024 are transposed on the FNA side: Missouri's
  May (649,299 persons, 319,706 households) is FNA's June and the reverse,
  and Missouri's July 2024, May 2025 and June 2025 reports all repeat
  Missouri's order. The ratios (persons 0.991 and 1.009, households 0.993
  and 1.007) are inside the 2% tolerance, so no month carries `fns_gap`,
  and none `fns_missing` (FNA runs to September 2026). July 2025: 662,806
  persons and 326,153 households, equal to FNA; benefits $130,476,676 (the
  units' sum) against FNA $130,866,279, ratio 0.997.
- Benefits ratio 0.988 to 1.188, median 1.001, below 1 in 17 months, so
  Missouri does not show New York's steady gross-above-net gap. Above 2% in
  September 2023 (1.028), May 2024 (1.188), June 2024 (1.044) and August
  2024 (1.061), where FNA's figure dips; within 0.988 to 1.015 in the other
  37. No month trips `fns_benefits_diverge`.
