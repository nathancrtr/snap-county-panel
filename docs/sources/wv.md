# West Virginia (wv) — source verification

Checked 2026-10-15 UTC.

**Result: `annual_only`.** West Virginia publishes SNAP cases, recipients and benefits for every county, but only as a **monthly average for a state fiscal year** (July to June), one table per year. No single-month county table was found for any month after December 2013, on a state site or in the Wayback Machine. The Wayback Machine holds 25 single-month editions of the same report under its earlier title, "Food Stamp - Provisional Cases, Recipients, and Expenditures", for months between July 2004 and December 2013 (section 5). The monthly reports the state does publish (the BFA Secretary's Report and the LOCHHRA report) give SNAP statewide only; the LOCHHRA report breaks out TANF, not SNAP, by county.

## 1. Index and file discovery

- Landing page: https://www.wvdhhr.org/oamr/reports.php (Office of Shared Administration, "Reports"; 200 with the project agent). Under the heading "SNAP (Supplemental Nutrition Assistance Program) Cases, Recipients, and Expenditures" it links four pages, "SFY 2023" to "SFY 2026":
  - https://www.wvdhhr.org/oamr/documents/reports/snap/2023.htm
  - https://www.wvdhhr.org/oamr/documents/reports/snap/2024.htm
  - https://www.wvdhhr.org/oamr/documents/reports/snap/2025.htm
  - https://www.wvdhhr.org/oamr/documents/reports/snap/2026.htm
  
  The same page links Emergency Assistance, Medicaid and TANF/ADC tables in the same pattern (`documents/reports/{ea,medicaid,tanf}/<YYYY>.htm`). The site's home page is https://www.wvdhhr.org/oamr/ (link "Reports" → `reports.php`).
- Pattern: `https://www.wvdhhr.org/oamr/documents/reports/snap/<SFY>.htm`, where SFY 2026 = July 2025 to June 2026. It is regular, but scrape `reports.php` for links rather than guessing.
- **The URLs have moved.** Search engines still index the old pattern, `https://www.wvdhhr.org/oamr/OAMRReports/SFY<YYYY>/SNAPsfy<YYYY>_MthAvg.htm`, whose file names are irregular (`SNAP2024_MthAvg.htm`, `MthAvg_SNAPsfy2022.htm`). Today `https://www.wvdhhr.org/oamr/OAMRReports/SFY2026/SNAPsfy2026_MthAvg.htm`, `.../OAMRReports/SFY2026/` and `.../OAMRReports/` all return 404.
- Other state sources checked; none gives SNAP by county for a single month:
  - BFA "Monthly Report to the Secretary" (Secretary's Report), e.g. https://bfa.wv.gov/media/2291/download ("BFA March 2023 Secretary's Report.pdf") and https://bfa.wv.gov/media/2811/download ("September 2022 Secretary's Report.pdf"). Each is one page, statewide only: "Supplemental Nutrition Assistance Program (SNAP)" Households and Benefits for two months (January 2023: 175,002 households, $87,642,365).
  - BFA "LOCHHRA Report", e.g. https://bfa.wv.gov/media/40000/download ("July 2026 LOCHHRA Report.pdf", 11 pages), https://bfa.wv.gov/media/39988/download (June 2026), https://bfa.wv.gov/media/39979/download (May 2026). Page 2 of each is "WV WORKS Caseload" by county with monthly columns Jan to Dec. That table is TANF. SNAP appears only in two statewide lines about WV WORKS cases ("Cases receiving Medicaid but not SNAP.").
  - https://bfa.wv.gov/ and https://bfa.wv.gov/photo-call-out/supplemental-nutrition-assistance-program-snap have no data or reports links; https://bfa.wv.gov/reports and https://bfa.wv.gov/data are 404. https://dohs.wv.gov/ links no SNAP data. Rechecked 2026-12-04: the DoHS home page now links "Program Measures" (https://dohs.wv.gov/human-services-program-measures-0), which embeds a Tableau dashboard, "Programs at a Glance", last updated December 1, 2026. Its default view gives statewide SNAP recipients for the last 13 months (October 2025 to October 2026: total, adults and children; 244,865 in October 2026) and benefits issued, and names its source as "PATH eligibility system (SNAP OAMR Report)". It shows no county figures. Its other views were not opened. The link is not on the Wayback Machine's capture of the home page from 2026-10-15.
  - A web search turned up a 2025 SNAP-Ed plan letter (https://bfa.wv.gov/media/39881/download?inline=) that quotes county counts from "Bi-Annual County Level SNAP Participation and Issuance Data". That is FNA's federal semiannual county file, not a state series. The letter itself was not opened.

## 2. Format

HTML: an Excel worksheet saved as a web page (`<meta name=ProgId content=Excel.Sheet>`, `<meta name=Generator content="Microsoft Excel 15">`, `charset=windows-1252`, CRLF). One `<table>` per page; each data row is a `<tr>` with 19 non-empty `<td>` cells (a label plus 18 numbers with thousands commas). The `<link rel=File-List href="SNAPsfy2026_MthAvg_files/filelist.xml">` target is 404, which does no harm because the table is complete without it. No PDF, xlsx or csv version was found.

## 3. Geography

- 55 county labels in four BFA regions (`Region 1:` … `Region 4:`, each with a subtotal row), plus a `Total` row. West Virginia has 55 counties.
- **Brooke is not reported separately.** The row `Brooke*` is empty, and `Hancock/Brooke` carries both counties. Footnote verbatim: "* Brooke county data is consolidated with Hancock county". So there are 54 data units, 53 of them one-to-one with a county and one, `Hancock/Brooke`, spanning two (FIPS 54029 + 54009). The same footnote is on all four SFY pages.
- Region membership (SFY 2026 page): Region 1: Brooke*, Calhoun, Clay, Doddridge, Gilmer, Hancock/Brooke, Jackson, Marion, Marshall, Monongalia, Ohio, Pleasants, Ritchie, Roane, Tyler, Wetzel, Wirt, Wood; Region 2: Boone, Cabell, Kanawha, Lincoln, Logan, Mason, Putnam, Wayne; Region 3: Barbour, Berkeley, Braxton, Grant, Hampshire, Hardy, Harrison, Jefferson, Lewis, Mineral, Morgan, Pendleton, Preston, Randolph, Taylor, Tucker, Upshur; Region 4: Fayette, Greenbrier, Mercer, Mingo, Monroe, McDowell, Nicholas, Pocahontas, Raleigh, Summers, Webster, Wyoming. The labels are identical across SFY 2023 to 2026.
- SFY 2026: the 54 county rows sum to 140,986 cases, 261,689 recipients and $44,449,785. The `Total` row reads 140,982, 261,691 and 44,449,783, and the four region rows sum to 140,982, 261,692 and 44,449,783. The differences come from rounding the averages.

## 4. Measures

Title lines verbatim (SFY 2026): "West Virginia Department of Health and Human Resources" / "Supplemental Nutrition Assistance Program (SNAP) - Provisional Cases, Recipients, and Expenditures" / "Monthly Average for State Fiscal Year 2026".

Column groups verbatim: `Total SNAP` | `Public Assistance SNAP` | `Non - Public Assistance SNAP`. Each group has the same six columns: `Cases Assisted`, `Adult Recipients`, `Children Recipients`, `Total Recipients`, `Benefit Amount`, `Average SNAP Per Case`.

- `Cases Assisted` = cases (households), `Total Recipients` = persons, split into `Adult Recipients` and `Children Recipients`. `Benefit Amount` = USD, whole dollars; it is the monthly average, not the annual sum (SFY 2026 total $44,449,783, against FNA's $42,751,609 to $46,229,065 a month over the same 12 months). `Average SNAP Per Case` = dollars.
- Every value is a **12-month average**, not a count for any one month.
- Agreement with FNA. This compares the 12-month mean of FNA state monthly figures with the OAMR `Total` row. FNA figures are from the repository's `data/raw/fns_state_monthly/2026-10-02/snap-zip-fy69tocurrent-9.zip`, sheets `FY24.xlsx`, `FY25.xlsx`, `FY26.xlsx`, tab `MARO`, row "West Virginia", read only and extracted to /tmp.

  | SFY | OAMR cases / FNA | OAMR persons / FNA | OAMR benefits / FNA |
  |---|---|---|---|
  | 2025 (Jul 2024–Jun 2025) | 147,240 / 146,661 (1.0039) | 275,109 / 274,560 (1.0020) | 46,846,701 / 46,880,863 (0.9993) |
  | 2026 (Jul 2025–Jun 2026) | 140,982 / 140,345 (1.0045) | 261,691 / 260,981 (1.0027) | 44,449,783 / 44,587,731 (0.9969) |

  The close match shows each page covers the whole fiscal year. The SFY 2026 page's `Last-Modified` is "Fri, 07 Aug 2026 20:31:42 GMT", after the year closed.

## 5. Months

- Online: SFY 2023 (July 2022–June 2023) to SFY 2026 (July 2025–June 2026), one annual average per year. **No individual month is online**: July 2025 is not available on its own, and no 2026 month is either. July 2025 falls inside the SFY 2026 average, which also contains the 11 months after it, so the page cannot separate the pre-period from the decline.
- SFY 2026 statewide: 140,982 cases, 261,691 recipients, $44,449,783. SFY 2023: 169,537 cases, 315,494 recipients, $72,593,928 (the year emergency allotments ended).
- SFY 2027 (July 2026 on) is not linked on `reports.php`. Expect it after the year closes, around August 2027, if the timing of SFY 2026 holds.
- Wayback (CDX, `url=wvdhhr.org/oamr/&matchType=prefix&collapse=urlkey`, 551 rows): under the old path it holds the pages named SNAP for SFY 2017, 2018, 2019, 2020, 2022, 2023, 2024 and 2025 (e.g. `https://www.wvdhhr.org/oamr/OAMRReports/SFY2025/SNAPsfy2025_MthAvg.htm`, captured 20250916153713 and 20250916211902, same digest). Every one of those is a fiscal-year average. The same index holds the report under its earlier title, "Food Stamp - Provisional Cases, Recipients, and Expenditures": fiscal-year pages for SFY 2009 to 2014 under `OAMRReports/SFY<YYYY>/FS/` and for SFY 1999 to 2004 under `DAMRReports/`, and **25 single-month county pages**: July to December 2004 (`DAMRReports/SFY2005/FS/fs_Jul04.htm` to `fs_dec04.htm`), September 2010, February 2011, July 2011 to April 2012, May 2013 and July to December 2013 (e.g. `http://wvdhhr.org/oamr/OAMRReports/SFY2014/FS/FS_Dec2013.htm`, captured 20140413085748: "December 2013", the same 18 columns, Brooke and Hancock as separate rows, Total 168,014 cases and 347,442 recipients). Three were opened (July 2011, January 2012, December 2013); the other 22 are known by file name and a capture with status 200. **No monthly county file appears for any month after December 2013**, and none with SNAP in its name. Nothing is captured under `wvdhhr.org/oamr/OAMRReports/SFY2026/` or `wvdhhr.org/oamr/documents/reports/snap/` (empty CDX results).
- Wayback for the old DHHR SharePoint sites: `dhhr.wv.gov/bfa/` (1,254 URLs) and `dhhr.wv.gov/bcf/Reports/` (588 URLs) hold Secretary's Reports (2011 to 2025) and LOCHHRA Reports (from 2011), plus Family Resource Network and child-care documents. Nothing found there has SNAP by county. `bfa.wv.gov/media/` (669 URLs) includes, for example, `https://bfa.wv.gov/media/23681/june-2025-bfa-secretarys-report`, which was not opened.

## 6. Hazards

- Fetch: no blocking. 200 with the project agent on `reports.php`, all four SNAP pages, and the BFA media files (nginx). The wvdhhr.org server is Microsoft-IIS/10.0. A browser agent was not needed.
- URLs moved from `OAMRReports/SFY<YYYY>/…_MthAvg.htm` to `documents/reports/snap/<YYYY>.htm` at some point after the Wayback captures of 2025-09-16, and the old paths now return 404. Expect more moves.
- Labelled "Provisional". The live SFY 2025 page parses to exactly the same 66 rows as the Wayback capture of 2025-09-16, so it has not been revised in the year since. Each page is a single file, which could be overwritten in place; nothing else is known about revision practice. `Last-Modified`: SFY 2023 "Tue, 11 Jul 2023 18:08:37 GMT", SFY 2026 "Fri, 07 Aug 2026 20:31:42 GMT".
- Brooke is folded into Hancock (§3).
- The page header still reads "West Virginia Department of Health and Human Resources". DHHR was split in 2024, and BFA is now under the Department of Human Services (DoHS, dohs.wv.gov).
- No small-cell suppression: the smallest cells are single digits (e.g. Calhoun Public Assistance SNAP `Children Recipients` 7, SFY 2026).
- The Public Assistance / Non-Public Assistance split is a state category, and the state does not define it on the page.

## 7. Download check

`2026.htm` (SFY 2026) via curl with the project agent: 69,656 bytes, sha256 `2777314a693edeebd5ff9a14b33a4588a8764cc4f289120b26d04c42ff3189c5`, HTTP 200, ETag `"5a44ecc1ab26dd1:0"`. With the tags stripped, the cells read:

- Title: "West Virginia Department of Health and Human Resources" | "Supplemental Nutrition Assistance Program (SNAP) - Provisional Cases, Recipients, and Expenditures" | "Monthly Average for State Fiscal Year 2026"
- Header: "Total SNAP | Public Assistance SNAP | Non - Public Assistance SNAP", then "Cases Assisted | Adult Recipients | Children Recipients | Total Recipients | Benefit Amount | Average SNAP Per Case" three times
- "Total | 140,982 | 170,486 | 91,205 | 261,691 | 44,449,783 | 315 | 29,464 | 30,523 | 2,220 | 32,743 | 5,041,866 | 171 | 111,517 | 139,963 | 88,985 | 228,948 | 39,407,917 | 353"
- "Region 1: | 34,060 | 40,992 | 21,686 | 62,678 | 10,732,224 | 315 | …"
- "Brooke*" (no values)
- "Calhoun | 860 | 1,086 | 379 | 1,464 | 219,524 | 255 | 222 | 236 | 7 | 243 | 34,295 | 155 | 639 | 850 | 371 | 1,221 | 185,229 | 290"
- "Hancock/Brooke | 3,092 | 3,599 | 1,990 | 5,589 | 916,139 | 296 | 528 | 537 | 12 | 549 | 81,883 | 155 | 2,565 | 3,062 | 1,978 | 5,040 | 834,256 | 325"
- "Wyoming | 2,085 | 2,716 | 1,187 | 3,903 | 630,352 | 302 | 546 | 585 | 14 | 599 | 78,443 | 144 | 1,539 | 2,131 | 1,173 | 3,304 | 551,908 | 359"
- Last cell: "* Brooke county data is consolidated with Hancock county"

The 2023, 2024 and 2025 pages (69,815, 69,710 and 69,695 bytes) have the same 66 non-empty rows and labels.

## Parser brief

Not a panel source: no monthly county counts. If annual county averages are ever wanted (for example as a cross-check on county shares around the FNA semiannual county file):

1. Scrape `https://www.wvdhhr.org/oamr/reports.php` for `documents/reports/snap/<YYYY>.htm`. Read the fiscal year from the title cell "Monthly Average for State Fiscal Year <YYYY>" and check it against the file name.
2. Decode as cp1252 and walk `<tr>`/`<td>`. Keep rows with exactly 19 non-empty cells. `Total` is the state row, `Region n:` rows are subtotals, and the rest are counties. Expect 54 county rows plus an empty `Brooke*` row; map `Hancock/Brooke` to {54029, 54009}.
3. Measures (averages over SFY): `households` (Cases Assisted), `persons` (Total Recipients), `persons_adults`, `persons_children`, `benefits_usd`, each also split into public-assistance and non-public-assistance SNAP. Allow a rounding difference of a few units between the county sum and `Total`.
4. Refuse a changed header, a 20th or missing column, a new or missing county label, or a populated `Brooke*` row (that would mean Brooke is no longer consolidated).

**Open question.** Monthly county tables presumably exist inside DoHS, since the averages are built from them, but they are not published. A public records request to DoHS/BFA (or OSA Finance, OSAFinanceDCAM@wv.gov, the contact on `reports.php`) for monthly "Provisional Cases, Recipients, and Expenditures" by county, January 2023 onward, is the remaining route.

Statewide monthly SNAP outside FNA: the BFA "Monthly Report to the Secretary" gives statewide SNAP households and benefits for two months per issue (e.g. https://bfa.wv.gov/media/2291/download). It has no county breakdown. Rechecked 2026-12-04: the DoHS Program Measures dashboard (section 1) is a second one, with recipients for 13 months through October 2026.
