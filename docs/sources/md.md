# Maryland (md) — source verification

Checked 2026-12-01 UTC. In the panel from 2026-12-02.

## In brief

Maryland (five reports, one per state fiscal year (SFY, July to June), 2023-01 to 2026-10,
from the Department of Human Services' statistical reports folder) equals FNA persons in 23 of the 45 compared months
and is within four persons in 36; households are equal in 27 and within four in 35. Three
months carry `fns_gap` on both counts: July 2023 (persons 1.034, households 1.032), August
2023 (0.967, 1.023) and November 2025 (1.049, 1.084). The SFY 2024 report's footnote says
July 2023 was revised when the August report was published, and November 2025 is the month
of the federal funding lapse; the cause of each gap is unconfirmed. July 2025: 663,803
persons and 369,307 households, equal to FNA. October 2026 is `fns_missing`.
Maryland is fetched by hand and is in no scheduled run. Each in-year edition is removed when
the next is posted, so an edition not fetched while it is listed is lost, and with it the
record of what the next edition revised (issue #7).

Benefits are what the report calls "Net Expenditures" ("Net Issuances" from SFY 2027). It
puts that label on every program's dollar table and does not define it for SNAP; its one
gloss, on the burial and emergency assistance pages, is that the amount "may include
recoupments that were resolved". The ratio to FNA is 0.99 to 1.02 in 35 of 45 months,
eleven of them below 1, with a median of 1.0004. Missouri's median is 1.0006 and
Indiana's, over its 16 months with every county reported, is 1.0053, so the ratio does
not show whether Maryland's dollars are net of returns. FNA's figure reads as net of
returns and expungements and leaves out some replacements
(`docs/notes/ny-benefits-gap.md`); neither FNA nor most states document it. The panel
treats Maryland's dollars as it does every state's. May and June
2023 are at 1.20 and April and May 2024 at 1.08; no month is outside 0.95 to 1.60.
November 2025 (1.028) includes $2,685,524 of state funds, by the report's footnote, and
would be at 1.006 without them; its 25 dollar rows carry `state_funds_in_benefits`. The
same footnote says "the state's typical share would have been $706,902", so some state
money for the $50 supplement it describes may be in other months' dollars too; the report
does not say. Dollars are printed to the
cent and rounded half up (`cents_rounded`), so the units' dollars can differ from the
state row's by a few dollars.

The 24 jurisdictions sum to State Totals (`md:state`) in every month and measure, to the
cent, except participants in September 2023, where the SFY 2024 report prints 681,825 under
rows that sum to 681,830. That total is kept as printed with `component_mismatch`, and the
parser stops if the cell ever prints anything else.

**August and September 2023** (decided 2026-12-22). Baltimore City's participants go from
147,824 in July 2023 to 144,718 and 137,265, and back to 152,293 in October, while its cases
hold at 89,698, 90,775, 90,464 and 92,363 and its participants under 18 and over 60 hold
steady. Against the mean of July and October, the city is 3.6 and 8.5 percent low in the two
months. Most of the counties are high, among them Talbot by 6.3 and 7.3 percent, Frederick
by 3.2 and 5.5 and Saint Mary's by 2.2 and 3.4. The report seems to count some of the city's participants in other
jurisdictions, and nothing in it says how many or where. Persons carry `doubtful_value` in all
24 jurisdictions in both months and are kept as printed. State Totals does not carry it: moving
people between jurisdictions leaves the total as it is. August 2023 is also one of the three
`fns_gap` months above, and no link between the two is shown. The parser names Baltimore City's
two figures and stops if an edition prints others.

The series starts in January 2023. July to December 2022 are in the SFY 2023 report and are
read and checked but not emitted; the folder also holds older year-named files, which are
not read.

Decisions (2026-12-02):

- The report for the year in progress is reissued each month under a new name, and the
  name before it is removed. Each edition is archived as its own file; `parse md` reads
  every archived edition, keeps the newest copy of each month, and prints the months an
  older edition had differently. The newest is the edition that prints the most of its
  fiscal year, and the later archive date between two that print the same months. None
  differ so far, since the archive holds one edition of each year.
- A row's cells do not say which months they are, so they are read in order from July, and
  two checks guard against a blank cell shifting the months after it. The tables must print
  as many months as the file name says the edition runs through (`-October-2026.pdf`), and
  the last cell of every row must be the average of the cells before it. The average is
  rounded to the whole count or cent; four rows of the SFY 2024 participants table round an
  exact half down where every other row rounds it up, so a tie is accepted either way.
- `fetch md` stops on a PDF in the folder that carries 2023 or a later year at the start of
  its name and is not named as the fiscal-year files are, so a renamed report is not passed
  over.
- July to December 2022, which the SFY 2023 report prints, are not emitted. The series
  starts in January 2023 (`FIRST_MONTH`), as Virginia's and Missouri's do.
- No `series_break`. The SFY 2027 report renames two labels ("Recipients", "Net
  Issuances") and the numbers continue the series.
- November 2025's dollars carry `state_funds_in_benefits` (Nathan's decision, 2026-12-02).
  The flag is on `benefits_usd` only, on all 24 jurisdictions and the state row, since the
  report gives the amount statewide. The parser names the month with the footnote's words
  and stops if an edition prints the month without them, or if a dollars footnote speaks of
  state funds for a month it does not name. `includes_state_funded` was not used, because it
  marks a whole series whose count of people includes a state program.
- The applications tables (pages 15 to 17) and the tables by age (pages 22 to 27) are not
  read yet (issue #8).

**Result: monthly SNAP cases, participants and net issuance for all 24 jurisdictions (23 counties and Baltimore City), July 2022 to October 2026, published by the SNAP agency.** The Maryland Department of Human Services (DHS), Family Investment Administration (FIA), posts an "All Program Monthly Statistical Report": one PDF per state fiscal year (July to June), reissued each month with one more column filled. Over the 43 months from January 2023 to July 2026, the state totals are within four of FNA's persons in 34 months and of its households in 33. Status `confirmed`. The inventory row had pointed at a Baltimore City dashboard and was marked `likely_unverified`.

## 1. Index and file discovery

- Listing: https://dhs.maryland.gov/documents/?dir=Data+and+Reports/FIA/Statistical+Reports (200, static HTML, page title "Directory listing of http://dhs.maryland.gov/documents/Data and Reports/FIA/Statistical Reports"). Each file is an `<a>` with a relative href, followed by its modified date and size. No JavaScript is needed.
- The series was found through a web search hit on one of the PDFs. The DHS documents page https://dhs.maryland.gov/business-center/documents/ (200) links categories ("Data and Reports", "Family Investment Administration") and not this folder directly.
- Files in the window, as listed on 2026-12-01 (all under `https://dhs.maryland.gov/documents/Data%20and%20Reports/FIA/Statistical%20Reports/`):

  | file | listed date | bytes | pages | months |
  |---|---|---|---|---|
  | `SFY-2023-All-Prg-MoStat-Public-Web-w-Charts-data-through-June-2023.pdf` | 08-14-2023 | 1,950,704 | 52 | 2022-07 to 2023-06 |
  | `SFY-2024-All-Prg-MoStat-Public-Web-w-Charts-data-through-June-2024.pdf` | 07-17-2024 | 2,305,912 | 59 | 2023-07 to 2024-06 |
  | `SFY-2025-All-Prg-MoStat-Public-Web-w-Charts-data-through-June-2025.pdf` | 07-09-2025 | 2,361,756 | 61 | 2024-07 to 2025-06 |
  | `SFY-2026-All-Prg-MoStat-Public-Web-w-Charts-June-2026.pdf` | 07-31-2026 | 2,482,885 | 61 | 2025-07 to 2026-06 |
  | `SFY-2027-All-Prg-MoStat-Public-Web-w-Charts-October-2026.pdf` | 11-30-2026 | 1,942,993 | 61 | 2026-07 to 2026-10 |

- **The current year's file name carries its latest month, and the previous name disappears.** `SFY-2026-All-Prg-MoStat-Public-Web-w-Charts-October-2025.pdf`, which a search engine still listed, was 404 on 2026-12-01; the folder holds only the June 2026 edition of that year. File names cannot be guessed (compare "data-through-June-2025" with "June-2026"), so each fetch must read the listing.
- Also in the folder, not opened: year-named files for 2015 to 2022 and `Statistical-Reports-2014.pdf` (`2022-All-Prg-MoStat-Public-Web-w-Charts-Final.pdf` and earlier; 2018, 2019 and 2020 in both PRELIMINARY and FINAL editions), and two subfolders, "COUNTIES (1996 - 2005)" and "State Totals Archive" (yearly "Statistical Reports" PDFs, 2006 to 2014). Whether the year-named files run by calendar or fiscal year was not checked. The file names gained the "SFY" prefix with SFY 2023.
- Not opened: an "H.R. 1 Data Dashboard" from DHS, which a web search result describes as giving monthly metrics by county. Neither the dashboard nor the press release naming it was opened, so what it holds is unconfirmed.

## 2. Format

- PDF printed from Excel (producer "Microsoft® Excel® for Microsoft 365"). The text layer is real: pdfplumber returns one line per jurisdiction with every number whole.
- One page per measure. Each page has a title line, two header lines (years, then month names July to June and "Average"), 24 jurisdiction rows, "State Totals", an optional footnote, and a page code such as "FSP2-18".
- The SNAP pages sit at the same page numbers in all five files:
  - 15 to 17: applications received, approved, not approved;
  - 18: cases; 19: participants; 20: net expenditures;
  - 21: a chart ("TOTAL SNAP PARTICIPANTS" in SFY 2026);
  - 22 to 27 (SFY 2024 on; absent from SFY 2023): households with children under 18, recipients under 18, households with a member 60 or over, recipients 60 or over, and the same pair for 62 or over.
- In a year still in progress, months not yet published are blank, so a row has one cell per published month plus the average: five cells in the October 2026 edition.
- No workbook or CSV is posted.

## 3. Geography

- 24 rows in every table of every file: Allegany, Anne Arundel, Baltimore Co, Calvert, Caroline, Carroll, Cecil, Charles, Dorchester, Frederick, Garrett, Harford, Howard, Kent, Montgomery, Prince George's, Queen Anne's, Saint Mary's, Somerset, Talbot, Washington, Wicomico, Worcester, Baltimore City. Baltimore City is printed last, out of alphabetical order.
- These are Maryland's 23 counties and its one independent city, one to one with Census county-equivalents ("Baltimore Co" is 24005, "Baltimore City" 24510, "Saint Mary's" is St. Mary's, 24037). No row spans counties and there is no unassigned or statewide-office row.
- "State Totals" closes each table. In the cases, participants and net expenditures tables of all five files, the 24 rows sum to State Totals in every month with one exception: participants for September 2023, where the rows sum to 681,830 and the total prints 681,825. The "Average" column is rounded and often differs from the sum by 1 to 4.

## 4. Measures

- Page 18, header verbatim (SFY 2026): "Supplemental Nutrition Assistance Program: Cases, Participants, & Issuances" / "SNAP 2025 2025 2025 2025 2025 2025 2026 2026 2026 2026 2026 2026 FY '26" / "Cases July August September October November December January February March April May June Average". Cases are households.
- Page 19: the same title, with "SNAP" / "Participants". Participants are persons.
- Page 20: "Net" / "Expenditures", in dollars and cents. The report does not say what is netted out for SNAP (*In brief*).
- **The labels changed in SFY 2027.** The title is "Supplemental Nutrition Assistance Program: Cases, Participants, & Net Issuances", page 19's row label is "Recipients" and page 20's is "Net" / "Issuances". The numbers continue the same series: July 2026 is 0.3% from FNA on all three measures.
- Footnotes that bear on the counts:
  - SFY 2023, pages 18 to 20: "* SNAP data contains regular ongoing SNAP and Emergency Assistance SNAP. February 2023 was the last month of Emergency Assistance SNAP." Net expenditures fall from $192,959,506.86 in February 2023 to $118,644,893.81 in March.
  - SFY 2024, pages 18 to 20: "* Data for July 2023 was revised at the time of publishing the August 2023 statistical report and data for October 2023 was revised at the time of publishing the November 2023 statistical report."
  - SFY 2026, page 20: "*Due to the 2025 federal shutdown, DHS provided the full $50 supplemental SNAP benefit typically paid in partnership with the federal government to MSS recipients at the end of October 2025. November 2025 includes $2,685,524 in state funds that were issued to make whole Marylanders who received only a partial SNAP benefit due to the shutdown." The report does not expand "MSS". November 2025's dollars therefore include state money.
- Other SNAP measures by jurisdiction and month, not needed for the panel's three: applications received, approved and not approved (pages 15 to 17), and the child and senior tables on pages 22 to 27.
- The report's other sections cover Temporary Cash Assistance, the Temporary Disability Assistance Program, Public Assistance to Adults, burial and emergency assistance, and Medical Assistance.

## 5. Months

- July 2022 to October 2026 with no gaps: 52 months, all 24 jurisdictions in each. In the panel's window, January 2023 to October 2026 is 46 months.
- July 2025: present (SFY 2026, first column). State Totals: 369,307 cases, 663,803 participants, $121,515,870.73. FNA has 369,307 households and 663,803 persons.
- Latest: October 2026 (355,616 cases, 630,399 recipients, $121,283,660.85), in a file created 2026-11-13 and listed 11-30-2026. The year-end files were listed 9 to 31 days after June ended.

## 6. Hazards

- Fetching: every request returned 200 to a browser user agent sent by curl. The site answers through Cloudflare (`server: cloudflare`) and set no challenge. `snap-panel fetch md` on 2026-12-02 got 200 for the listing and all five reports with the project user agent.
- Vintages: the file for the year in progress is replaced each month under a new name, so the only copy of an edition is the one archived when it was live. The Wayback Machine (its capture index, CDX, prefix `dhs.maryland.gov/documents/Data%20and%20Reports/FIA/Statistical%20Reports/`, 2023 on, status 200) holds three editions from inside a year: SFY 2025 "data-through-April-2025" (captured 2025-06-09), SFY 2026 "July-2025" (2025-08-31) and "September-2025" (2025-11-01). It holds the final SFY 2023, 2024 and 2025 files and no capture of the SFY 2026 June edition or of SFY 2027.
- Revisions: none found in SFY 2026. Cases, participants and net expenditures for July 2025 in the "July-2025" edition, and for July to September 2025 in the "September-2025" edition, equal the June 2026 edition in all 24 rows and the total. The SFY 2024 footnote shows DHS does revise a month in the next edition at times (July and October 2023).
- Against FNA (`fns_state_monthly`, vintage 2026-10-23), January 2023 to July 2026, 43 months:
  - Persons: ratio 0.967 to 1.049; equal to within four persons in 34 months. Outside the 2% tolerance in three: July 2023 (1.034), August 2023 (0.967) and November 2025 (1.049).
  - Households: 0.997 to 1.084; equal to within four in 33 months, and outside 2% in the same three (1.032, 1.023, 1.084).
  - Benefits: 0.991 to 1.205, with May and June 2023 at 1.20 and April and May 2024 at 1.08. No month is outside 0.95 to 1.60.
  - August to October 2026 have no FNA figure yet.
- Suppression: none seen. In all five files every row on the SNAP pages has a whole number for each published month, and no cell on pages 15 to 27 of SFY 2026 or SFY 2027 is dashed or starred.
- Row labels are abbreviated or spelled out differently from Census names ("Baltimore Co", "Saint Mary's").
- The file named `2022-All-Prg-MoStat-Public-Web-w-Charts-Final.pdf` was not opened, so whether it covers any of July to December 2022, the months the SFY 2023 file starts with, is not known. Only the SFY files were opened.

## 7. Download check

All five files were downloaded with curl and a browser user agent on 2026-12-01; sizes and page counts are in §1. SHA-256 prefixes: SFY 2023 `1911e62ff4881ac4`, SFY 2024 `f080606be9e22cc1`, SFY 2025 `52e22c96ba6d3e34`, SFY 2026 `144660be17766efa`, SFY 2027 `8b91bdc7bc09b0de`.

- SFY 2026, page 18, after the three header lines quoted in §4:
  - "Allegany 7,687 7,740 7,748 7,755 7,665 7,641 7,611 7,650 7,594 7,526 7,515 7,517 7,637"
  - "Baltimore Co 53,376 53,611 53,775 53,837 53,151 53,049 52,205 51,856 50,749 50,223 49,882 49,916 52,136"
  - "Baltimore City 89,213 90,023 89,874 88,299 85,952 85,747 84,853 85,380 83,732 82,982 83,412 83,413 86,073"
  - "State Totals 369,307 371,522 371,992 369,891 365,130 362,929 359,677 360,499 354,169 350,652 351,305 350,968 361,503"
  - "FSP2-18"
- SFY 2026, page 19:
  - "Allegany 13,732 13,784 13,762 13,797 13,598 13,564 13,511 13,555 13,430 13,311 13,301 13,304 13,554"
  - "Baltimore City 143,513 144,954 144,997 142,429 138,736 138,590 136,963 136,832 134,529 133,078 134,004 134,147 138,564"
  - "State Totals 663,803 668,162 669,322 665,503 656,757 651,954 644,472 641,973 631,300 624,351 625,202 624,548 647,279"
- SFY 2026, page 20: "Allegany $2,261,636.30 $2,272,512.06 $2,251,098.05 …" and "State Totals $121,515,870.73 $123,153,157.65 $123,028,215.31 $125,287,878.17 …".
- SFY 2027, page 18: "SNAP 2026 2026 2026 2026 2026 2026 2027 2027 2027 2027 2027 2027 FY '27", "Allegany 7,507 7,531 7,508 7,489 7,509", "Baltimore City 84,898 86,618 87,087 84,397 85,750", "State Totals 355,363 361,348 361,840 355,616 358,542". Page 19 ends "State Totals 629,934 639,073 638,607 630,399 634,503".
- SFY 2023, page 19: "State Totals 621,151 664,741 641,780 646,581 657,374 662,315 665,685 682,245 678,161 673,641 670,866 670,329 661,239".

## Parser brief

1. Fetch the listing and take every link matching `SFY-<YYYY>-All-Prg-MoStat-Public-Web-w-Charts-*.pdf`, SFY 2023 on. Refuse a listing with two files for one SFY. The current year's file arrives under a new URL each month, so the archive stores each edition as its own copy; the finished years dedupe.
2. Find the three pages by their text, not their number: first line starting "Supplemental Nutrition Assistance Program: Cases, Participants, &", then the first word of lines 2 and 3: "SNAP" + "Cases" (`households`), "SNAP" + "Participants" or "Recipients" (`persons`), "Net" + "Expenditures" or "Issuances" (`benefits_usd`). Refuse any other label.
3. Take the months from the two header lines (year above month name) and check them against the SFY in the file name: July to December are SFY−1, January to June are SFY. A row has one cell per published month plus the average; drop the last cell and refuse a table whose rows differ in length.
4. Row regex: a name, then cells of `\$?[\d,]+(\.\d\d)?`. Expect exactly the 24 names in §3 and "State Totals"; map the names to FIPS with a fixed table.
5. Emit "State Totals" as `md:state` with `state_total`. Assert the 24 rows sum to it for every month, naming participants in September 2023 (681,830 against a printed 681,825) as the one known exception.
6. Each edition restates its whole year. Read every archived edition and keep the newest copy of each month, as Virginia and Arizona do.
7. July to December 2022 are read and checked but not emitted. The series starts in January 2023 (`FIRST_MONTH`), as Virginia's and Missouri's do.
8. Net expenditures for January and February 2023 include emergency allotments, and November 2025 includes $2,685,524 of state funds. Neither changes what the counts mean, so neither is a `series_break`.
