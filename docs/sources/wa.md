# Washington (wa) — source verification

Checked 2026-12-01 UTC.

**Result: `annual_only`.** Washington's Department of Social and Health Services (DSHS) publishes no monthly Basic Food counts by county from January 2023 on. Basic Food is the state's name for SNAP together with the state-funded Food Assistance Program for Legal Immigrants (FAP). The only county table is one point-in-time month a year. The Economic Services Administration (ESA) Briefing Book, one edition per state fiscal year (SFY, July to June), has a "Basic Food Caseload by County of Residence" table for June of that year: cases and clients for 39 counties, SNAP and FAP together. Editions online cover June 2023, June 2024 and June 2025. July 2025 is not published by county. The June 2026 table will be in the SFY 2026 edition, which was not posted on 2026-12-01; the earliest Wayback captures of earlier editions are 7 to 12 months after their June, so each was posted no later than that. Monthly Basic Food counts exist only statewide: the Briefing Book's month-by-month SFY table, and the Caseload Forecast Council's (CFC) monthly caseload workbook. The DSHS Research and Data Analysis (RDA) "Client Data" tool has Basic Food by county, but as unduplicated clients over a whole fiscal year, latest FY 2024. A legislative briefing shows that DSHS's internal reporting system produces county figures for single months (July 2025), but none of them is published as counts.

## 1. Index and file discovery

- ESA "Reports and Publications": https://www.dshs.wa.gov/administrations-and-offices/dshs-administrations/economic-services-administration/reports-and-publications (200). It links four things: "ESA Briefing Book", "Cash, Food and Medical Households by Primary Language", "WorkFirst Performance Measures" and "Client (ACES) Letters", plus about 20 program one-page fact sheets (`/sites/default/files/2026-04/25-08xx-...pdf`). ACES is ESA's Automated Client Eligibility System. None of the links is a caseload report by county or office.
- Briefing Book, current edition: https://www.dshs.wa.gov/administrations-and-offices/dshs-administrations/economic-services-administration/reports-and-publications/briefing-book (200). It links the SFY 2025 book whole and by chapter:
  - Full document: https://www.dshs.wa.gov/sites/default/files/2026-04/2025ESA_Briefing_Book_Full.pdf (200, 8,341,556 bytes, 531 pages).
  - "Basic Food" chapter: https://www.dshs.wa.gov/sites/default/files/2026-04/2025Basic_Food_Assistance.pdf (200, 918,896 bytes, 39 pages).
- Briefing Book archives: https://www.dshs.wa.gov/administrations-and-offices/dshs-administrations/economic-services-administration/esa-briefing-book-archives (200). It lists one page per edition, from "Briefing Book SFY 2024 (July 2023 - June 2024)" back to "Briefing Book 2002 (July 2001 - June 2002)". Two of them were opened:
  - https://www.dshs.wa.gov/manuals/briefing-book-sfy-2024-july-2023-june-2024 (200) links https://www.dshs.wa.gov/sites/default/files/2026-05/2024Basic_Food_Assistance.pdf (200, 1,306,262 bytes, 35 pages).
  - https://www.dshs.wa.gov/manuals/briefing-book-2023-july-2022-june-2023 (200) links https://www.dshs.wa.gov/sites/default/files/2026-05/2023Basic_Food_Assistance.pdf (200, 866,625 bytes, 34 pages).
- The inventory's URL, https://manuals.dshs.wa.gov/sites/default/files/ESA/briefing-manual/2025Basic_Food_Assistance.pdf, now returns 301 to https://www.dshs.wa.gov/node/1509. That page is the DSHS manuals index, not the file. The old `www.dshs.wa.gov/sites/default/files/ESA/briefing-manual/<YYYY>Basic_Food_Assistance.pdf` paths also return 301: 2024 goes to the `2026-05/` copy, and 2023 and 2025 go to `/media/8971` and `/media/396`. File locations have to be read from the edition pages, not guessed.
- "Cash, Food and Medical Households by Primary Language" (EMAPS report M5410): https://www.dshs.wa.gov/administrations-and-offices/dshs-administrations/economic-services-administration/reports-and-publications/cash-food-and-medical-households-primary-language (200). EMAPS is ESA's internal reporting system; the reports are numbered "assignments". The page says it "provides the state totals for the number of unique Head of Household members and the number of unique clients receiving cash, food or medical benefits, broken down by the clients' primary language. A new report will be posted every month (Please note there is a three month lag in data)." It lists monthly PDFs from July 2021 to September 2026. The July 2025 file (200, 588,682 bytes, 1 page) is titled "Statewide Households on Cash, Food, or Medical Assistance1 Programs in Washington State by Primary Language2, July 2025". Its first line is "Total Households 1,317,667 100.0% 2,173,170 100.0%". The report is statewide, and it combines cash, food and medical, so Basic Food cannot be separated from it.
- RDA "Client Data": https://www.dshs.wa.gov/ffa/research-and-data-analysis/client-data redirects to https://www.dshs.wa.gov/administrations-and-offices/reports-publications-and-manuals/research-and-data-analysis/client-data (200). The page says it gives "the unduplicated number of clients served (clients are counted once in each category of service they used during the year ...)" and that "Data are updated quarterly ... a new year of numbers for the entire agency is published about January 15 of each year." The county report is https://clientdata.rda.dshs.wa.gov/Home/ShowReport?reportMode=2 (200). It is a JavaScript viewer backed by JSON services:
  - `/Services/GetFiscalYears` returned 2024 down to 2001.
  - `/Services/GetPlaceTypes` returned "City", "County", "Legislative District" and "School District".
  - `/Services/GetStateClientSvcsByAge?fiscalyear=2024&cats=fun&agegroup=All%20Ages&geotype=County&geoname=King` (200) returned the row `"Basic Food Program", "", "276,505", "12%", "$ 466,151,919", "$ 1,686"`.

  These are annual unduplicated clients, so the tool is `annual_only`. The RDA FAQ (https://www.dshs.wa.gov/sites/default/files/2026-04/faq.pdf, 200) gives its examples in state fiscal years ("Basic Food Program in State Fiscal Year 2008"). The same page links `BasicFoodByYear09-14.xlsx` (200), titled "Washington State Basic Food Program", "Clients and Dollars by County", "July 2008-June 2014 (SFY2009-SFY2014)". It is annual and out of window.
- RDA "Dashboards": https://www.dshs.wa.gov/administrations-and-offices/reports-publications-and-manuals/research-and-data-analysis/dashboards (200). The only Basic Food item is "ESA Service Trends Before and After COVID", a 21-page PDF covering January 2018 to March 2023 (https://www.dshs.wa.gov/sites/default/files/2026-04/DASHBOARD_ESA_covid.pdf, 200). It has statewide monthly charts ("Monthly Counts of Basic Food Recipients") and percent changes by DSHS Region ("Monthly Percent Change of Recipient Counts in Each Region Relative to February 2020"). It has no counties, and its figures are charts, not tables. The page's one Power BI link is a first-episode-psychosis dashboard, which is unrelated.
- Caseload Forecast Council (CFC), Basic Food: https://cfc.wa.gov/public-assistance/basic-food (200), "Tracking Report | Data | Council Handouts":
  - https://cfc.wa.gov/sites/default/files/Monitoring/ESA_Food_Total.xlsx (200, 9,399 bytes, `Last-Modified: Tue, 01 Dec 2026 01:21:36 GMT`). One sheet `ESA_Food_Total` with header `Month, Actual, Feb 2026, Jun 2026, Nov 2026`. Statewide monthly actual caseload from "JUL 2019" to "SEP 2026" (e.g. "JUL 2025" 543,781), then forecasts. No geography.
  - `ESA_Food_Total.pdf` (200) is the same series as a chart ("CFC Monthly Monitoring Report").
  - `Handouts/ESA_BasicFood.pdf` (200) is the statewide forecast narrative.
  - The CFC data warehouse page (https://cfc.wa.gov/data-warehouse, 200) links no other Basic Food file.
- data.wa.gov: the catalog API (`https://data.wa.gov/api/catalog/v1?q=...`, 200) returned no dataset for "basic food" and nothing relevant for "food", "DSHS" or "caseload". The Socrata-wide catalog limited to data.wa.gov returned nothing for "basic food", "food assistance" or "food stamps", and one unrelated hit for "SNAP".
- Legislature: "Impacts of H.R. 1 on Washington State's Food Assistance Programs", ESA, October 2025, https://app.leg.wa.gov/committeeschedules/Home/Document/289762 (200, 20 slides). Slide 3 gives "920,000 people receive assistance purchasing food through Basic Food each month". Slide 6, "Every County Will Be Impacted", is a county map shaded in four bins of "SNAP/FAP adults [who] may lose access" (200 or fewer; 201–1,000; 1,001–3,000; 3,001 or more). It is captioned "Source: EMAPS #6435D and 6456 using the ACES Data Warehouse as of August 2025. Data represents July 2025." So county-month figures exist inside ESA's reporting system, but this slide publishes only bins of a subgroup, not counts.
- Secondary, not a state publication: a press release from Senator Cantwell's office dated 2025-11-03 (https://www.cantwell.senate.gov/news/press-releases/county-by-county-data-where-in-wa-will-snap-cuts-hit-hardest, 200) prints a 39-county table with columns "County | County Population | # of SNAP Clients | % of Population Receiving SNAP Benefits". It says "The data, provided by the State of Washington, is for March 2025", with "Statewide Total 8,035,700 903,541 11.2%", King 197,255 and Pierce 115,065. That is one month, from a third party, with no definition of "SNAP Clients" (whether FAP is included is unstated).
- Not SNAP counts: the Washington State Department of Agriculture's "EFAP 2025 SNAP Response - County Allocations" (https://cms.agr.wa.gov/WSDAKentico/Documents/FSCS/FoodAssistance/EFAP-2025-SNAP-ResponseCountyAllocations.pdf, 200) allocates money by "2019-2023 ACS Data" residents below 200% of poverty. A search result for "FINAL_DSHS_Federal_Shutdown_SNAP_Impacts_Toolkit.pdf" under `/sites/default/files/ooc/documents/` returned 404.
- No Tableau, Power BI or ArcGIS view of Basic Food was found on the ESA, RDA or CFC pages, or in web searches. That means none was found, not that none exists.

## 2. Format

- Briefing Book Basic Food chapter: PDF with a clean text layer that pdfplumber reads. The county table is one page, laid out in two side-by-side column blocks (Adams … Klickitat on the left, Lewis … Yakima on the right), so each text line carries two counties. It is on chapter page 21 in SFY 2025 and page 19 in SFY 2024 and SFY 2023, which is page 97 of the SFY 2025 full book. The printed footer reads "21 ESA Briefing Book".
- The chapter also has statewide month-by-month tables for the SFY: "Basic Food Caseload, SFY 2016 – 2025" (chapter page 6) and "Basic Food Caseload Receiving SNAP and FAP, SFY 2025" (page 14).
- No Excel, CSV or open-data version of the county table was found. The CFC statewide series is `.xlsx`, and the RDA tool exports PDF, Excel or CSV (options in its page HTML; not exercised).

## 3. Geography

- The county table has 39 rows, one per Washington county, in title case (`Grays Harbor`, `Pend Oreille`, `San Juan`, `Walla Walla`), plus `Not Reported/ Unidentifiable` (June 2025: 79 cases, 134 clients) and `State Total`. They map one to one onto the 39 Census counties.
- In all three editions, the 39 counties plus Not Reported sum exactly to State Total:

  | snapshot | cases | clients |
  |---|---|---|
  | June 2025 | 544,759 + 79 = 544,838 | 938,877 + 134 = 939,011 |
  | June 2024 | 539,605 + 79 = 539,684 | 942,276 + 150 = 942,426 |
  | June 2023 | 519,880 + 60 = 519,940 | 915,048 + 105 = 915,153 |

- The same chapter has the same June snapshot by office: "Basic Food Caseload by DSHS Region and Office of Issuance and Residence". It gives Region 1, 2 and 3 Community Services Offices (CSOs) by name, plus Customer Service Contact Centers, Home and Community Living Administration offices and tribal locations. "Office of Residence" is "Based on the CSO coverage area in which a client lives." CSOs do not map one to one onto counties: King County is split among several CSOs (`KING EASTSIDE`, `KING NORTH`, `KING SOUTH`, among others), and some CSOs appear to cover more than one county. KENNEWICK's residence count (23,665 cases) is within 2 of Benton plus Franklin (16,128 + 7,535); that is an inference, not a published crosswalk. The SFY 2025 Appendix 2, "Geographical Maps", was not opened. The office table is a June snapshot as well, so it adds no months.

## 4. Measures

- County table header, verbatim (SFY 2025, chapter page 21): "Basic Food Caseload by County of Residence, June 2025 Snapshot" / "# of % of # of % of # of % of # of % of" / "County Cases Total Clients Total County Cases Total Clients Total". The total line reads "# of Cases % of Total # of Clients % of Total" / "State Total 544,838 100.0% 939,011 100.0%".
- Cases are Basic Food assistance units (households) and Clients are persons. The chapter's technical notes say: "Unless otherwise noted, both the federally-funded SNAP program and the state-funded FAP program are reported jointly in this chapter", and "The majority of the data covered in this chapter was based on the ESA's Automated Client Eligibility System (ACES) in August 2025."
- No benefit dollars by county.
- Statewide, the SNAP and FAP table splits June 2025 cases into "SNAP Only" 520,632, "Both SNAP & FAP" 9,835 and "FAP Only" 14,371. The county table has no such split, so FAP-only cases (2.6% of the state total in June 2025, 3.6% in June 2024, 1.8% in June 2023) cannot be removed county by county.
- Statewide monthly, SFY 2025 (chapter page 6), header "SFY 2025 Total Caseload Total Clients Grant Expenditures Average Payment Per Case". For example, "June 544,838 939,011 $175,980,581 $323.00". The June row of that monthly table equals the county snapshot's State Total.
- Comparison with FNA (`fns_state_monthly`, Washington):

  | month | Washington figure | FNA figure | ratio |
  |---|---|---|---|
  | June 2025 | cases 544,838 | households 529,632 | 1.029 |
  | June 2025 | clients 939,011 | persons 903,442 | 1.039 |
  | June 2025 | SNAP Only + Both 530,467 | households 529,632 | 1.002 |
  | June 2024 | cases 539,684 | households 518,320 | 1.041 |
  | June 2024 | clients 942,426 | persons 894,394 | 1.054 |
  | June 2024 | SNAP Only + Both 520,307 | households 518,320 | 1.004 |
  | June 2023 | cases 519,940 | households 508,714 | 1.022 |
  | June 2023 | clients 915,153 | persons 888,140 | 1.030 |
  | June 2023 | SNAP Only + Both 510,603 | households 508,714 | 1.004 |
  | July 2025 | CFC actual 543,781 | households 529,169 | 1.028 |
  | July 2026 | CFC actual 511,446 | households 498,353 | 1.026 |

  The excess over FNA is FAP: cases with any SNAP member come within 0.5% of FNA households. Grant expenditures less state FAP expenditures for June 2025 ($175,980,581 − $8,379,577) against FNA benefits ($166,162,299) give 1.009. The Cantwell March 2025 statewide figure (903,541) is 0.995 of FNA persons (908,497), so it may be a SNAP-only count. That is unconfirmed.

## 5. Months

- No monthly county series exists from January 2023 on. County figures exist for three single months: June 2023 (SFY 2023 edition), June 2024 (SFY 2024) and June 2025 (SFY 2025). Earlier editions back to SFY 2002 are listed on the archives page; they were not opened.
- July 2025: absent at county level. It is present statewide (CFC 543,781 cases). The H.R. 1 briefing's July 2025 county map gives bins of a subgroup, not counts.
- 2026: no county months. The June 2026 snapshot will be in the SFY 2026 Briefing Book, which was not posted on 2026-12-01. Earliest Wayback captures of each chapter: SFY 2023 on 2024-06-28, SFY 2024 on 2025-02-03, SFY 2025 on 2026-03-07. So the SFY 2026 edition should be expected around the first half of 2027.
- The M5410 listing on the primary-language page skips August 2023 and February to March 2026. That does not matter for this panel, since the report is statewide.

## 6. Hazards

- Fetching: every request was made with curl and a generic browser user agent; the project user agent was not tried. Every DSHS, CFC and legislative request answered 200, apart from the redirects in §1 and the one 404. No Cloudflare challenge was seen. The Wayback Machine was intermittent: an unfiltered prefix query on `dshs.wa.gov/sites/default/files/ESA/` returned 503 "Temporarily Offline", and a regex-filtered query returned 500. Single-term filtered queries worked.
- Site migration: DSHS moved its files in 2026 into dated Drupal folders (`/sites/default/files/2026-04/`, `2026-05/`). The old `ESA/briefing-manual/` and `manuals.dshs.wa.gov` paths now redirect, one of them to an index page instead of the file. All three chapters return `Last-Modified: Fri, 31 Jul 2026 18:57:04 GMT`, which is the migration date, not the publication date.
- Revisions: none seen. The SHA-1 of each live chapter equals the Wayback digest of its earlier capture: SFY 2023 `UWTD5ZLOERFH5T3OTLKQSNCFAPB2DENN`, SFY 2024 `WYRD5V2O4XJ7BTHINPLH44GOY57RGRIP`, SFY 2025 `N6PPOVYM5QFPBYZMN53HMOG2Y5WDDYPL`.
- Definition: Basic Food = SNAP + FAP. The counties' sum runs 2 to 5 percent above FNA's state figure because state-funded FAP is in them and cannot be removed by county (§4).
- Text layer:
  - The two-column layout splits the `Not Reported/ Unidentifiable` label across lines. Its numbers sit on the Klickitat line: "Klickitat 2,041 0.4% 3,378 0.4% 79 <0.1% 134 <0.1%".
  - Shares print as `<0.1%` for small counties (Garfield).
  - Later pages (demographics) print suppressed cells as `<50 -`. The county table has none.
- Wayback (CDX, 2026-12-01):
  - `dshs.wa.gov/sites/default/files/` filtered on "EMAPS": 86 URLs. All are either M5410 primary-language PDFs or "EMAPS Q5905a/b_WF Performance Measures" quarterly files (`.xlsx`/`.pptx`, 2023 Q3 to 2026 Q1; WorkFirst is TANF, not opened). No EMAPS caseload-by-county report was ever posted at those paths.
  - `dshs.wa.gov/sites/default/files/ESA/` filtered on "ounty" (10 URLs), "aseload" (4), "CSO" (4) and "ood" (147): county guides for refugees, a workfare site list, training modules, and the 2013–2020 `Cash_Food_Medical_By_Prim_Language_<Month>_<Year>.pdf` series. None is a Basic Food caseload by county.
  - The old ESA reports page `www.dshs.wa.gov/esa/reports-and-publications` has captures in every year from 2015 to 2026. Those of 2023-01-10 and 2025-08-06 were opened. Both list only the Briefing Book, the primary-language report and the one-page fact sheets.

## 7. Download check

- `2025Basic_Food_Assistance.pdf` (918,896 bytes, 39 pages, sha256 prefix `0f9c43e4b86a690b`), fetched with curl and the browser agent. Page 2 is the chapter contents, listing "Basic Food Caseload by County of Residence, June 2025 Snapshot ....... 21". Page 21 has the title and header lines quoted in §4. Data lines read:
  - "Adams 1,876 0.3% 4,210 0.4% Lewis 8,555 1.6% 13,953 1.5%"
  - "King 125,533 23.0% 213,242 22.7% Whatcom 15,684 2.9% 24,556 2.6%"
  - "Klickitat 2,041 0.4% 3,378 0.4% 79 <0.1% 134 <0.1%"
  - "State Total 544,838 100.0% 939,011 100.0%"

  A regex found 39 unique counties summing as in §3.
- `2024Basic_Food_Assistance.pdf` (1,306,262 bytes, 35 pages), page 19: "Basic Food Caseload by County of Residence, June 2024 Snapshot", "Adams 1,900 0.4% 4,411 0.5% Lewis 8,376 1.6% 13,797 1.5%", "King 125,536 23.3% 213,929 22.7% Whatcom 15,489 2.9% 24,701 2.6%", State Total 539,684 / 942,426.
- `2023Basic_Food_Assistance.pdf` (866,625 bytes, 34 pages), page 19: "Basic Food Caseload by County of Residence, June 2023 Snapshot", "Adams 1,903 0.4% 4,553 0.5% Lewis 8,223 1.6% 13,875 1.5%", "King 118,333 22.8% 201,747 22.0% Whatcom 15,036 2.9% 24,206 2.6%", "Klickitat 2,058 0.4% 3,502 0.4% 60 <0.1% 105 <0.1%", "State Total 519,940 100.0% 915,153 100.0%".
- `2025ESA_Briefing_Book_Full.pdf` (8,341,556 bytes, 531 pages). Page 97 is identical in text to chapter page 21.

## Parser brief

Not a panel source: no monthly county counts in 2023 to 2026, and no July 2025 by county. If the June snapshots are wanted as a cross-section:

1. Take each edition's "Basic Food" chapter link from its Briefing Book page: the current-edition page for the newest, and the `/manuals/briefing-book-...` pages listed on the archives page for older ones.
2. Find the page whose text contains "Basic Food Caseload by County of Residence, <Month> <YYYY> Snapshot". Apply `([A-Z][a-z]+(?: [A-Z][a-z]+)?) ([\d,]+) (?:<0\.1|[\d.]+)% ([\d,]+) (?:<0\.1|[\d.]+)%` to each line, allowing two counties per line. Read Not Reported from the two trailing numbers on the Klickitat line.
3. Expect 39 unique counties. Assert that counties plus Not Reported equal State Total for cases and clients. Measures: `households` (Cases) and `persons` (Clients), point-in-time for the snapshot month, with SNAP and FAP together (flag as including state-funded FAP).

Monthly county counts would take a public records request to DSHS ESA. The October 2025 legislative briefing cites "EMAPS #6435D and 6456" for July 2025 county figures, so the request can name those assignments and ask for Basic Food cases and clients by county of residence, monthly from January 2023, split SNAP and FAP.
