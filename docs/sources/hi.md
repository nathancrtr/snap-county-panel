# Hawaii (hi) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US). Checked again 2026-12-04 UTC, when the
source was first archived: the landing page, both media listings and every summary they list
from SFY 2020 (project agent, all 200, no challenge from Cloudflare). In the panel from
2026-12-04. Archived by hand import from 2026-12-11, because Hawaii's terms of use forbid
access by scripts (*Hand import*, at the end).

**Result: monthly SNAP persons, households and benefits by branch, published
by the SNAP agency, October 2019 to September 2026 with three gaps (May and
June 2021, June 2026).** The Department of Human Services (DHS), Benefit, Employment and
Support Services Division (BESSD), posts a "SNAP Monthly Participation"
summary for each state fiscal year (SFY, July to June), re-posted as each month is
added. Three branches are one county each; the Maui Branch covers Maui County
and Kalawao County, which has no row. Status `confirmed`.

## In brief

Hawaii (48 summaries, one or more editions of each state fiscal year from SFY 2020 to SFY
2027, in PDF, xls and xlsx; 84 months in the panel, 2019-10 to 2026-09, 81 with figures)
equals FNA's persons in 70 of the 81 months both have and households in 69, and is within
0.1 percent in all but four months for persons and five for households. July 2025: 165,536
persons and 84,847 households, equal to FNA. September 2023 carries `fns_gap` on both:
164,975 persons and 88,431 households against FNA's 173,570 and 91,581 (ratios 0.950 and
0.966), the month the two counts of persons are furthest apart, while Hawaii's
benefits that month are 14 percent above FNA's. Hawaii's count rose into September 2023 in
every branch (persons from August: Oahu 4.2 percent, Hawaii 3.5, Kauai 4.0, Maui Branch 10.4;
households 4.1, 3.7, 4.5 and 10.9), and FNA's September figures are close to Hawaii's for
October (172,031 persons and 92,286 households). Neither file says why, and no cause is
claimed. Two leads have not been checked: disaster SNAP after the Maui wildfires of August
2023, and a count dated a month apart in one of the two files. The other months over 0.1 percent apart are January 2024 (persons 1.016,
households 1.014), July 2024 (0.992 and 0.992) and, for households, September 2021 (0.998).
The July 2024 difference is on FNA's side. Its persons and households for the month, 156,352
and 83,772, are its own July 2023 figures to the unit, while its dollars differ; Hawaii's July 2024 is
155,035 and 83,126.
September 2026 carries `fns_gap` on both and `fns_benefits_diverge`: 157,065 persons,
77,580 households and $50,303,195 against FNA's initial 163,252, 80,677 and $70,824,474
(0.962, 0.962 and 0.710). FNA's figures rise from August by 3.1, 3.2 and 39.6 percent while
the state's fall by 0.8, 0.7 and 1.0. Neither file says why, and no cause is claimed.
The import of 2026-12-22 found no newer summary: the listings and the SFY 2027 file were
unchanged from 2026-12-04.

FNA's figure reads as net of returns and expungements and leaves out some replacements
(`docs/notes/ny-benefits-gap.md`); neither FNA nor most states document it. Hawaii's
benefits are the summaries' "COUPON ISSUANCE", whole dollars, which no file defines; read as
gross (the project's convention for state issuance, and the dollars sit above FNA's figure
in most months), they run 0 to 2 percent above FNA's figure in 62 of the 81 months
compared (median 0.7 percent above), 2.5 to 5.2
percent above from February to June 2022 and 3.5 in March 2024, and less than 1 percent below
in six months (2020-02, 2020-05, 2020-07, 2020-08, 2026-03, 2026-04). August 2021 is 0.740 (FNA $111,129,861 against
the state's $82,247,744) and carries `fns_benefits_diverge`; February 2023 (0.950), January
2022 (1.126), April and May 2023 (1.066, 1.083) and September 2023 (1.144) are inside the
guard. No cause is claimed for any of them.

May and June 2021 and June 2026 are published nowhere: the last SFY 2021 summary, posted
2021-05-04, runs through April, and neither media listing nor Wayback holds a later one;
the SFY 2026 summary leaves June blank and no later SFY 2026 file was posted. Each of the
three months is null with `not_reported` in every row. FNA has all three.

The units (decided 2026-12-04) are the Oahu, Hawaii and Kauai branches, which are
Honolulu, Hawaii and Kauai counties by island, and `hi:maui_branch`, the Maui Branch, which
"consists of Maui, Molokai and Lanai" (the files' acronym key) and so spans Maui County and
Kalawao County, on Molokai, which has no row: `county_fips` null, its two counties listed in
`crosswalk/hi.py` and `crosswalk/members.py` as New York City's are. The map draws it as the
two counties merged and its population is theirs summed. The map's drawn extent is cut at
161 degrees west, leaving out the Northwestern Hawaiian Islands, part of Honolulu County; the
Oahu Branch's count and population stay the whole county's (`site/geo.py` `DRAWN_EXTENT`;
decided 2026-12-04). The island rows (Maui, Molokai,
Lanai) are checked to sum to the Maui Branch and are not units. The STATE row is `hi:state`
(`state_total`); the four branches sum to it in every month and measure.

The Hawaii Branch's households for September 2021 (decided 2026-12-22). The SFY 2022 summary
prints 362 TANF households for the branch, between 662 in August and 630 in October, beside
1,972 TANF persons, between 2,062 and 1,912. Reading 632 for 362 would add 270 households and
make the state's 108,417 equal FNA's 108,687. That is the one month households are 0.2 percent
apart and persons are not. The branch's total (26,422) and the state's carry `doubtful_value`
and are kept as printed, because no file prints the other figure (`parse/hi.py`
`DOUBTFUL_TOTALS`, which stops the parse if the summary prints another).

Households before April 2023 (decided 2026-12-04). From May 2020 to March 2023 the
summaries count households on another basis, and no file says why. The GA and SSI
categories, about 4,300 and 13,200 households in April 2020, fall to 1,275 and 528 in May
2020 and to a few dozen from July 2021, and come back in April 2023 (3,105 and 12,422). Households rose 8.0 percent into
May 2020 while persons rose 3.6, and fell 4.4 percent into April 2023 while persons fell 0.4,
so the average household was about 4 percent smaller for the stretch. Persons were not
affected. FNA's file prints the same households, so the ratio to FNA is 1 on both sides.
There is no `series_break`: the stretch ends before the July 2025 baseline. The evidence for
the stretch is the household-size arithmetic alone. `scripts/check_series_continuity.py hi
2023-04 --first 2019-10` (and at 2020-05) cannot judge it: its output says that fewer than 10
units with 500 or more at 2025-07 have a value in both months, so it has no usable state
sum, and its ratio to FNA steps by +0.0000 because FNA prints the same households. Average
household size (persons per household) changed by branch, in percent:

| | Oahu | Hawaii | Kauai | Maui Branch | State |
|---|---|---|---|---|---|
| April to May 2020 | -4.1 | -3.1 | -5.9 | -5.8 | -4.1 |
| March to April 2023 | +4.0 | +3.9 | +5.5 | +5.3 | +4.2 |

The same direction in every branch, and larger in the two small branches both times. That
does not make it a series break: households from May 2020 to March 2023 carry none (decided
2026-12-04).

Decisions (2026-12-04):

- **The window starts in October 2019**, so the SFY 2020 to 2022 PDFs are read too.
- **Every summary the media listings offer from SFY 2020 is archived** and the newest copy of
  each month is read: the edition posted last, by the listing's `modified` date, then the
  archive date. April 2020 is the one month two readable editions print differently.
- **The category columns are not parsed**; they are read only to check each table.
- **The source is to join the weekly scheduled fetch** (decided 2026-12-03; superseded
  2026-12-11, when the scripted fetch was replaced by a hand import, *Hand import*). The
  import names each listed summary whose address has no archived copy or whose listing dates
  its last modification after its last archiving, which is what the fetch used to download.

What the parser names (`parse/hi.py`), each stopping the parse if it changes:

- `NOT_A_SUMMARY`: `wp-content/uploads/2023/03/SFY-2023-SUMMARY-dec.pdf` is DHS's financial
  and compliance audit for the year to June 30, 2022, 126 pages; December 2022 is in the BESSD
  site's file of the same name. The copy archived on 2026-12-04, before this was known, stays
  in the archive and is not read. The import refuses it by its archived name, and reads the
  name the two files share as the BESSD site's summary (`fetch/hi.py` `NOT_SUMMARIES`).
- `REVISED`: April 2020, whose Kauai Branch GA issuance the SFY 2020 summary of June 2020
  prints as 474,410 and that of July 2020 as 47,410 (section 6). An edition that prints any
  other month differently from the edition posted before it stops the parse, because the year
  comes from the file's name and a file posted under another year's name would otherwise
  replace that year's months. A cumulative edition that does not report a month an earlier
  edition of its year reports stops it too, unless `NOT_READ` names the page.
- `OUT_OF_ORDER`: the SFY 2025 summary posted in March 2025 prints January's pages first.
- `NOT_READ`: February 2020's issuance table in the SFY 2020 summary of June 2020 (rows of
  four or five figures; the July 2020 edition prints it whole), and August 2020 in the SFY
  2021 summary of August 2020 (not yet reported, but with one TAONF household in the MB and
  STATE rows).
- `DEFECT_CELLS`: three GA cells of the issuance table that repeat another row's figure
  (July 2019 STATE; November 2020 MB and STATE). Every TOTAL sums.
- `BLANK_CELLS`: April 2021's persons table prints Lanai's ABD cell empty.

## 1. Index and file discovery

- Landing page: https://humanservices.hawaii.gov/bessd/snap/ (200). Near the
  foot of the page, under the text "Monthly Participation Rates SFY 2027
  (Updated Monthly)" and "ARCHIVE – SNAP Monthly Participation Rates", it
  links one file per state fiscal year, SFY 2027 back to SFY 2009, next to the
  "Monthly Application Timeliness Rates" files. The DHS-wide reports page
  https://humanservices.hawaii.gov/reports/ does not link them.
- Links in the panel window, as on the page on 2026-10-15:
  - SFY 2027 (July 2026 to June 2027): https://humanservices.hawaii.gov/bessd/files/2026/10/SFY-2027-SUMMARY-1.xls
  - SFY 2026 (July 2025 to June 2026): https://humanservices.hawaii.gov/wp-content/uploads/2026/06/Partic-SFY-2026-WCAG.xlsx
  - SFY 2025: https://humanservices.hawaii.gov/wp-content/uploads/2025/07/SFY-2025-SUMMARY.xls
  - SFY 2024: https://humanservices.hawaii.gov/wp-content/uploads/2025/03/SFY-2024-SUMMARY.pdf
  - SFY 2023 (July 2022 to June 2023): https://humanservices.hawaii.gov/wp-content/uploads/2023/10/SFY-2023-SUMMARY.pdf
- Files live on two WordPress sites: the main DHS site (`/wp-content/uploads/YYYY/MM/`)
  and the BESSD sub-site (`/bessd/files/YYYY/MM/`). Names are irregular
  (`SFY-2027-SUMMARY-1.xls`, `Partic-SFY-2026-WCAG.xlsx`, `SFY-2024-SUMMARY-apr.pdf`,
  `SNAP-Participation.SFY-2018-SUMMARY.-as-of-June.pdf`). Scrape the landing
  page rather than guess.
- The WordPress REST API is open on both sites and lists every upload with its
  dates: `https://humanservices.hawaii.gov/wp-json/wp/v2/media?search=SFY&per_page=100`
  and `https://humanservices.hawaii.gov/bessd/wp-json/wp/v2/media?search=SFY&per_page=100`
  (both 200, JSON). They show the cumulative workbook re-uploaded under new
  paths as months are added: SFY 2026 at `wp-content/uploads/2025/09/`,
  `2025/11/`, `2025/12/`, `2026/03/` (all `SFY-2026-SUMMARY.xls`),
  `bessd/files/2026/02/SFY-2026-SUMMARY.xls`, and finally
  `wp-content/uploads/2026/06/Partic-SFY-2026-WCAG.xlsx` (dated
  2026-06-08T16:25:42); SFY 2027 at `bessd/files/2026/08/SFY-2027-SUMMARY.xls`
  (date 2026-08-11, modified 2026-10-09) and `bessd/files/2026/10/SFY-2027-SUMMARY-1.xls`
  (2026-10-09). Older SFY 2023 and SFY 2024 snapshots carry the month in the
  name (`SFY-2023-SUMMARY-jul.pdf` … `SFY-2023-SUMMARY-may.pdf`,
  `SFY-2024-SUMMARY-aug.pdf`, `SFY-2024-SUMMARY-apr.pdf`).
- Wayback was not queried in October: the live site has January 2023 and July 2025. On
  2026-12-04 its CDX index for `wp-content/uploads/2021/` and `bessd/files/2021/` held no SFY
  2021 summary beyond the five the media listing names, so May and June 2021 are not there
  either.
- On 2026-12-04 the landing page linked SFY 2027 (`bessd/files/2026/10/SFY-2027-SUMMARY-1.xls`)
  back to SFY 2020 (`wp-content/uploads/2020/07/SFY-2020-PART-SUMMARY.pdf`), SFY 2021
  (`2021/05/SFY-2021-SUMMARY.pdf`) and SFY 2022 (`2022/12/SFY-2022-SUMMARY.pdf`), and the two
  listings named 49 files as summaries from SFY 2020 on (37 on the main site, 12 on the BESSD
  site), every one answering 200: 48 summaries and DHS's 2022 audit, posted on the main site
  as `SFY-2023-SUMMARY-dec.pdf`. `fetch hi` archived the two listings and all 49 that day.
  It then passed over the audit and downloaded a summary only when its address was new or the
  listing dated it after its last fetch, and it read the landing page without storing it,
  because Cloudflare's per-request tokens change its bytes on every request, stopping if the
  page linked a summary the listings did not name. The hand import replaced it on 2026-12-11
  (*Hand import*).

## 2. Format

Three formats across the window, the same report underneath. Each file's
source line reads "HAWI REPORT KHQA3C2R (FSP MONTHLY SUMMARY)" (PDF footer).

- **SFY 2020 to SFY 2022: PDF** too (checked 2026-12-04), ten pages a month as SFY 2023,
  with a temporary file name ("a22c2e7b-….xls") or "SFY 2021 SUMMARY" as the first line;
  months not yet reported print each island and branch row as a lone "0". One-month PDFs
  (`SFY-2023-SUMMARY-may.pdf`, ten pages) sit beside the cumulative files for SFY 2020 to
  2024. The two summaries posted in March 2025, of SFY 2024 and SFY 2025, are 63 pages, three
  a month, with the acronym key printed beside the rows; the other SFY 2024 and SFY 2025
  cumulative PDFs (187 and 203 pages) print ten pages a month, nothing beside the rows. SFY
  2025 has PDF editions (March, April and June 2025) before its xls ones.
- **SFY 2023, SFY 2024: PDF**, a print of the workbook with a clean text
  layer. SFY 2023 is 121 pages (an acronym page, then ten pages per month:
  "NUMBER OF PERSONS" with households and issuance, then breakdown pages); the final SFY
  2024 file (posted March 2025) is 63 pages (state totals, three pages per month, island
  totals, the 388A sheets). Each page heads "SFY 2023 SUMMARY" / "(JAN)".
- **SFY 2025, SFY 2027: xls** (BIFF, `application/vnd.ms-excel`), 23 sheets:
  `Acronym Key`, `JUL` … `JUN`, `STATE TOTALS`, `OAHU TOTALS`, `HAWAII
  TOTALS`, `KAUAI TOTALS`, `MAUI (ISLAND) TOTALS`, `MOLOKAI TOTALS`, `LANAI
  TOTALS`, `MAUI COUNTY TOTALS`, `JAN 388A`, `JUL 388A`. Month sheets are 145
  rows by 16 columns; months not yet reported are present and filled with 0.
- **SFY 2026: xlsx** (an accessibility re-make, "WCAG"), 14 sheets:
  `Title Page`, `JUL 2025` … `JUN 2026`, `SFY 2026 Summary`. Long descriptive
  text in column A, spelled-out labels ("Oahu Branch", "SNAP ONLY"); months not
  reported are blank (None), not 0. The earlier xls vintage of SFY 2026
  (https://humanservices.hawaii.gov/wp-content/uploads/2026/03/SFY-2026-SUMMARY.xls,
  839,168 bytes) has the SFY 2025 xls layout and runs July 2025 to February
  2026.

## 3. Geography

Eight rows per table: three branches, the three islands of Maui County, their
branch subtotal, and the state.

| xls / PDF label | xlsx label | Census county (https://www2.census.gov/geo/docs/reference/codes2020/cou/st15_hi_cou2020.txt) |
|---|---|---|
| `OB` | `Oahu Branch` | Honolulu County, 15003 |
| `HB` | `Hawaii Branch` | Hawaii County, 15001 |
| `KB` | `Kauai Branch` | Kauai County, 15007 |
| `Maui` | `Maui Island` | part of Maui County |
| `Molokai` | `Molokai Island` | part of Maui County |
| `Lanai` | `Lanai Island` | part of Maui County |
| `MB` | `Maui Branch` | Maui County (15009) and Kalawao County (15005), no single code |
| `STATE` | `STATE` | state total |

- The acronym key defines `MB` as "Maui Branch (consists of Maui, Molokai and
  Lanai)". `MB` is a subtotal: in all 78 table blocks checked (persons,
  households, issuance; SFY 2025, SFY 2026 xlsx, SFY 2027 to date)
  Maui + Molokai + Lanai = MB and OB + HB + KB + MB = STATE exactly.
- **Kalawao County (15005) has no row.** It lies on Molokai; no file mentions Kalawao,
  so whether recipients there are counted under Molokai and MB is not stated. The files
  name no county for the Oahu, Hawaii and Kauai branches; that mapping is by island. For
  the Maui Branch some files do. The xls workbooks have a sheet named "MAUI COUNTY
  TOTALS", and some of the PDF summaries (SFY 2024 and SFY 2025 among them) have pages
  headed "(MAUI COUNTY TOTALS)", holding the MB row's figures (July 2026 persons 17,242).
- The 388A sheets aggregate to four rows, `OAHU`, `HAWAII`, `KAUAI`, `MAUI`,
  plus `TOTAL`.
- So the panel gets three county units and the Maui Branch, one unit spanning Maui and
  Kalawao counties, since its islands include Molokai, where Kalawao lies (corrected
  2026-12-04: this note first gave the branch Maui County's code and said no unit spans
  counties; see *In brief*, on the units). The island detail inside the branch is not a unit.
  The Maui Branch unit stands (confirmed 2026-12-08) although some files title its tables
  "MAUI COUNTY TOTALS", because Molokai, one of its islands, holds Kalawao County as well.

## 4. Measures

Each month has three tables with the same columns, by Island/Branch and
assistance category.

- xls (SFY 2025, SFY 2027), titles verbatim `NUMBER OF PERSONS`, `NUMBER OF
  HOUSEHOLDS`, `COUPON ISSUANCE`; header row `ISL/BR | TANF | TAONF | GA | SSI
  | ABD | NPA | TOTAL`. The key defines `NPA` as "Non-Public Assistance (SNAP
  only cases)" and `PEOPLE` as "Number of Individuals".
- xlsx (SFY 2026), titles verbatim "Number of Participants Receiving SNAP
  Benefits, by Island/Branch and Category/Programs", "Number of Households
  Receiving SNAP Benefits, by Island/Branch and Category/Programs", "SNAP
  Benefits Issued, by Island/Branch and Category/Programs"; header row
  `Island/Branch | TANF | TAONF | GA | SSI | ABD | SNAP ONLY | TOTAL`.
- PDF (SFY 2023, 2024): as the xls, with comma-separated numbers.
- `TOTAL` of the persons table = persons; of the households table =
  households; issuance = benefits in whole USD. The category columns split
  each total by the other program the household receives (TANF, TAONF, GA,
  SSI, ABD) or none (`NPA` / `SNAP ONLY`).
- Further down each month sheet: average household size and benefit per
  person and per household by area, overall, for SNAP-only, and per category
  (`HHs`, `PEOPLE`, `AVE HH SIZE`; xlsx "Number of Participants", "Number of
  Households", "Average Household Size", "Total Benefits", "Average Benefits
  per Participant", "Average Benefits per Household").
- `JUL 388A` / `JAN 388A`: `PEOPLE`, `HOUSEHOLDS`, `ISSUANCE`, each as
  `SUBTOTAL`, `PA`, `NPA`, plus an unlabelled-in-the-key `AMA` column (one
  value, 39,081,799 in July of both SFY 2025 and SFY 2027). Not needed.

## 5. Months

- **Window coverage:** October 2019 to September 2026 (the window was moved to October
  2019 on 2026-12-04), except May and June 2021 and June 2026, which no file holds: 81
  months. Files back to SFY 2009 are linked but out of scope.
- **Latest:** September 2026, in `SFY-2027-SUMMARY-1.xls` (uploaded
  2026-10-09): STATE 157,065 persons, 77,580 households. October 2026 to June
  2027 sheets are present and all 0.
- **July 2025: present** (SFY 2026 xlsx, sheet `JUL 2025`): STATE 165,536
  persons, 84,847 households, $57,751,636 issued; Oahu Branch 98,047 persons,
  Hawaii Branch 40,884, Kauai Branch 8,516, Maui Branch 18,089. The SFY 2026
  xls of 2026/03 has the same July 2025 figures.
- **2026:** January to May present (SFY 2026 xlsx; January 2026 STATE 161,115
  persons, 80,900 households; May 2026 STATE 157,954 persons). July, August and
  September 2026 present (SFY 2027).
- **Gap: June 2026 is not published.** The `JUN 2026` sheet of the SFY 2026
  xlsx is blank and its summary row for June is 0. No later SFY 2026 file
  exists: the media API on both sites lists no SFY 2026 upload after
  2026-06-08, and the SFY 2027 file starts at July 2026. June 2026 is the last
  month of the panel's headline cut.
- January 2023 (SFY 2023 PDF, page 62): STATE 154,477 persons, 86,984
  households, $79,394,179.

## 6. Hazards

- **Fetching** (superseded 2026-12-11 by the hand import; no code requests hawaii.gov now):
  every request with the project agent returned 200 (pages,
  REST API, all files); the browser agent was not needed. Pages carry
  Cloudflare's email-obfuscation links (`/cdn-cgi/l/email-protection`) but no
  challenge was served.
- **Overwritten in place.** `bessd/files/2026/08/SFY-2027-SUMMARY.xls` has a
  media "modified" date of 2026-10-09, and on 2026-10-15 it was byte-identical
  to `SFY-2027-SUMMARY-1.xls` (836,608 bytes, same SHA-256 prefix
  `ccc1ddf2bf5eb075`), holding July to September 2026. So the same URL can
  serve different months over time. Elsewhere the agency uploads a new path
  each time. Archive every vintage by content hash.
- **Revisions:** April 2020 is the one month two readable editions print differently. The
  Kauai Branch's GA issuance is 474,410 on page 92 of the SFY 2020 summary posted 2020-06-24
  (`SFY-2020-july-may-SUMMARY.pdf`) and 47,410 on page 92 of the one posted 2020-07-17
  (`SFY-2020-PART-SUMMARY.pdf`), so KB's TOTAL goes from 2,694,032 to 2,267,032 and STATE's
  from 41,674,753 to 41,247,753; persons and households are the same in both. February 2020
  prints differently too: on page 72 of the June 2020 edition the issuance table is
  incomplete (only TANF, TAONF and GA in most rows, a STATE TOTAL of 5,072,932 against
  36,121,493 in the July 2020 edition), and two figures it does print differ (OB's SSI
  2,000,537 against 2,022,537, KB's TANF 64,699 against 67,699); its persons and households
  are the same. That page is not read (`NOT_READ`). Every other month that two or more
  archived editions report prints alike in all of them (compared 2026-12-04 over every
  archived file).
- **Year is not in the xls sheets.** Sheet names are `JUL` … `JUN` and rows 1
  and 2 are empty; the year comes only from the SFY in the file name or link
  text (SFY 2027 = July 2026 to June 2027). The xlsx titles carry month and
  year ("Participation Report for July 2025, by Island/Branch"); the PDFs carry
  "SFY 2023 SUMMARY" and "(JAN)".
- **Unreported months:** 0 in the xls, blank in the xlsx. A 0 STATE row means
  not yet reported, not zero recipients.
- **Category break in April 2023.** (2026-12-04: the stretch began in May 2020; see *In
  brief*, on households before April 2023.) In the SFY 2023 PDF, March 2023 shows GA
  3 and SSI 91 households; April 2023 shows GA 3,105 and SSI 12,422, with NPA
  households falling from 85,459 to 65,532 and total households from 86,953 to
  83,110, while persons barely moved (155,789 to 155,150). The category split,
  and possibly the household count, changed basis then. Check the households
  series against FNA across March/April 2023.
- **No suppression:** small cells are printed (Lanai TAONF 0, Lanai ABD 0).
  The xlsx averages show `#DIV/0!` where a count is 0.
- **Count basis** (issuance month, point in time, or month-end) is not stated.
  FNA reconciliation was not done here. (Done 2026-12-04: persons and households equal
  FNA's in about 70 of 80 months; see *In brief*.)
- **Format changes** between years (PDF, xls, xlsx with different labels)
  mean three readers.

## 7. Download check

- `SFY-2027-SUMMARY-1.xls` from https://humanservices.hawaii.gov/bessd/files/2026/10/SFY-2027-SUMMARY-1.xls,
  836,608 bytes, via curl with the project agent (200, `application/vnd.ms-excel`).
  Opened with xlrd: 23 sheets as in §2. Sheet `JUL`, rows as read: row 3
  `['NUMBER OF PERSONS']`; row 4 `['ISL/BR', 'TANF', 'TAONF', 'GA', 'SSI',
  'ABD', 'NPA', 'TOTAL']`; row 5 `['OB', 2212.0, 39.0, 1890.0, 7902.0, 351.0,
  81863.0, 94257.0]`; row 11 `['MB', 351.0, 5.0, 333.0, 1029.0, 20.0,
  15504.0, 17242.0]`; row 12 `['STATE', 4135.0, 48.0, 3183.0, 12517.0, 494.0,
  137758.0, 158135.0]`; row 14 `NUMBER OF HOUSEHOLDS`; row 23 `['STATE',
  1308.0, 10.0, 3145.0, 11853.0, 445.0, 61470.0, 78231.0]`; row 25 `COUPON
  ISSUANCE`; row 34 `['STATE', 1480859.0, 17200.0, 1524375.0, 4170912.0,
  237220.0, 43307192.0, 50737758.0]`. Acronym text sits in columns N to P of
  the same rows.
- `Partic-SFY-2026-WCAG.xlsx`, 172,756 bytes (200,
  `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`), opened
  with openpyxl. Sheet `JUL 2025`: B1 "The Supplemental Nutrition Assistance
  Program (SNAP) Participation Report for July 2025, by Island/Branch"; row 7
  `['Island/Branch', 'TANF', 'TAONF', 'GA', 'SSI', 'ABD', 'SNAP ONLY',
  'TOTAL']`; row 8 `['Oahu Branch', 2277, 12, 1984, 8162, 418, 85194, 98047]`;
  row 15 `['STATE', 4228, 24, 3339, 12735, 582, 144628, 165536]`; row 145 `End
  of worksheet`.
- `SFY-2023-SUMMARY.pdf`, 671,915 bytes, 121 pages, pdfplumber. Page 62 text
  begins "SFY 2023 SUMMARY", "(JAN)", "NUMBER OF PERSONS", "ISL/BR TANF TAONF
  GA SSI ABD NPA TOTAL", "OB 2,708 0 11 58 2 87,931 90,710", … "STATE 4,688 0
  18 130 3 149,638 154,477", and ends "SOURCE:", "HAWI REPORT KHQA3C2R (FSP
  MONTHLY SUMMARY)", "Page 62 of 121".
- Also downloaded: `SFY-2025-SUMMARY.xls` (842,240 bytes), `SFY-2024-SUMMARY.pdf`
  (979,333 bytes, 63 pages), the SFY 2026 xls of 2026/03 (839,168 bytes) and
  the SFY 2027 xls of 2026/08 (836,608 bytes).

## Parser brief

(Written 2026-10-15, before the parser. `parse/hi.py` follows it with these differences: the
window starts in October 2019, so the PDF reader covers SFY 2020 to 2025; the Maui Branch is
`hi:maui_branch` with no county, not 15009; the year comes from the SFY in the file's name,
and the months must print in fiscal order; the category columns are not emitted.)

1. Scrape https://humanservices.hawaii.gov/bessd/snap/ for the links under
   "Monthly Participation Rates" and the archive; take the SFY from the link
   text ("SFY 2027"). Cross-check with the two media API listings, which also
   reveal superseded vintages. Keep SFY 2023 to the current SFY.
2. Three readers:
   - xls (SFY 2025, 2027, and the 2026/03 SFY 2026 vintage): month sheets
     `JUL` … `JUN`; month = sheet name, year = SFY − 1 for JUL–DEC, SFY for
     JAN–JUN. Blocks at rows 3–12 (persons), 14–23 (households), 25–34
     (issuance), columns A–H. Assert the titles and header row verbatim.
   - xlsx (SFY 2026 WCAG): sheets `JUL 2025` … `JUN 2026`; assert B1 month
     matches the sheet; blocks with headers at rows 7, 18 and 29; map the
     spelled-out labels to the xls codes.
   - PDF (SFY 2023, 2024): find pages whose second line is "(MON)" and third is
     "NUMBER OF PERSONS"; parse the 8-row blocks with
     `^(OB|HB|KB|Maui|Molokai|Lanai|MB|STATE) ([\d,]+ ){6}([\d,]+)` (the SFY
     2024 pages have acronym text appended after the numbers).
3. Skip a month whose STATE row is all 0 or blank (not reported). Expect June
   2026 to be missing; refuse silently filling it.
4. Emit OB → 15003, HB → 15001, KB → 15007, MB → 15009, STATE → `hi:state`
   (`state_total`). Keep Maui, Molokai, Lanai as sub-county rows (or drop
   them); assert they sum to MB and the four branches to STATE. Kalawao (15005)
   is not reported.
5. Measures: `persons`, `households`, `benefits_usd` from TOTAL; optionally
   `persons_snap_only` / `households_snap_only` from NPA. Watch the April 2023
   category break.

## Hand import (2026-12-11)

Decided 2026-12-11: Hawaii's statewide terms of use
(https://portal.ehawaii.gov/page/terms-of-use/) forbid access "through any automated means
(including … scripts …)" without a written agreement, so a person saves the files in a
browser and `snap-panel import hi` archives them (`fetch/hi.py`). No code requests a
hawaii.gov page or file. The archive of 2026-12-04, fetched with the project agent, is kept
as it is.

What a person saves into `data/import/hi/`, all in one sitting, the page and the listings
first and the summaries after them (*What is left to save*, below, says why):

- **The SNAP page** (https://humanservices.hawaii.gov/bessd/snap/), as HTML, in every
  import. It must link a summary, and every summary it links from SFY 2020 must be one the
  listings name, the check the fetch ran so that a file posted under a name the listings'
  search misses stops the import. It is archived as `snap.html` (the fetch only read it); a
  browser's save differs from the last on every visit, so each import stores one. `parse hi`
  does not read it.
- **Both media listings, as JSON, in every import**, from the addresses in `LISTINGS`
  (`search=SFY&per_page=100` on the main site and on the BESSD site). Each is told apart by
  its content, the uploads folder every upload it lists sits under, so its saved name does
  not matter; it is logged against its site's address and archived as
  `media-<site>.json`, as the fetch did, and refused if it lists 100 uploads, the page's
  maximum.
- **The summaries** the listings name that are new or modified: after each import, `import
  hi` names every listed summary not yet archived in its listed form, with its archived
  name and address.

How each summary is addressed and dated:

- **Its URL is the upload the listings in the same drop name.** A browser saves a summary
  under its address's last segment, and five uploads share `SFY-2026-SUMMARY.xls`
  (four folders on the main site and one on BESSD's), so the name alone may not say which.
  A name several listed uploads share stops the import, which names their archived-form
  names (`<site>-<YYYY>-<MM>_<name>`); the person saves the file under the one it is, and a
  summary saved under one of those is that upload. The bytes cannot settle it: a browser's
  save of the SNAP page's link to one upload looks like any other (found in review,
  2026-12-11, where the first version of the import read a shared name as the upload not
  yet archived). `SFY-2023-SUMMARY-dec.pdf` is shared too, with DHS's audit. A summary whose
  bytes are an archived copy of another upload and of no copy of its own stops the import,
  since it may have been saved from the wrong link; the bytes archived at two addresses (two
  such pairs on 2026-12-04) are a copy of each. BESSD has posted one file at two addresses
  before, so the refusal names an override: download the file again from its own upload's
  link, and if the bytes are the same, run `import hi --same-bytes <archived-form name>`
  (repeatable), which admits that save and writes "bytes equal the archived copy at <url>"
  into its log line's `note`. An override that names no such save in the drop stops the
  import. Another save in the same drop counts as an archived copy for this check, so one
  file saved under two uploads' names stops the import unless the option names one of
  them, which then carries the note (added in review, 2026-12-11). A summary replaced in place (new bytes at an archived address) needs nothing: the
  archive stores the new bytes as a new copy. A name no listed summary from SFY 2020 has
  stops the import before anything moves.
- **Its posting date is the listing's `modified`**, read by `parse hi` from the archived
  listings, as before. The listings have to be in the same drop as the summaries because
  that date is only true of the moment they were saved.
- **The vintage is the import's date**, with agent `import` and status 0. A second import
  on one day stops before anything moves if a listing or the page changed in between, since
  a vintage is never overwritten.
- **What is left to save.** A listed summary is not yet archived in its listed form when
  its address has no archived copy, or when the listing in hand dates its last change
  (`modified_gmt`) other than the listing archived on the day of its newest copy did. That
  compares two listings, so it does not depend on when the import ran. The fetch compared
  the listing's date with its own `fetched_at`, which an import cannot use, since its
  `fetched_at` is when it ran, not when the browser saved the file. The rule holds only when
  the listings are saved before the summaries. A summary saved first (bytes X, listed date
  T0) and replaced before the listings are saved (bytes Y, T1) is filed beside T1, so the
  next import takes X for Y and never names Y. Saved in that order, a summary replaced after
  the listings were saved keeps T0 in the archive, and the next import names it. Nothing in
  the drop says which was saved first, so the order is the person's to keep; `import hi`
  says so when its folder is empty. A check on the files' modification times was considered
  and not added (2026-12-11): what time a browser gives a saved file was not observed here,
  and a tool that sets it from the server's `Last-Modified` (wget does by default, curl with
  `-R`) would give every summary its upload time, earlier than any listing, so the check
  would refuse correct saves; a copy between folders may keep or reset the time.

Against the archive of 2026-12-04 an import of the two listings, the page and
`SFY-2027-SUMMARY-1.xls` logs the listings and the summary as unchanged and names nothing
left to save (tried on a scratch copy, 2026-12-11). `parse hi` reads what it read before.
