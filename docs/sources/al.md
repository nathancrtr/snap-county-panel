# Alabama (al) — source verification

Checked 2026-12-01 UTC. In the panel from 2026-12-02.

## In brief

Alabama (43 monthly reports, 2023-01 to 2026-07, from the Department of Human Resources'
Facts and Figures page) sums to FNA persons exactly in all 43 months and to FNA households
in 42; February 2025 is 373,805 against FNA's 373,508. No month carries `fns_gap`. July
2025: 730,758 persons and 366,546 households, equal to FNA. Benefits are the report's
"benefits issued", which it does not define; read as gross, they run 1.003 to 1.019 of FNA
in 36 months; seven are outside 2 percent, and March 2023 (0.687) carries
`fns_benefits_diverge`, the month the state's dollars fall and FNA's do not yet.

The 68 units are the 67 counties and `al:aesap`, the Alabama Elderly Simplified
Application Project, whose cases Table 19 assigns to no county (`county_fips` null, no
member counties). They sum to TOTAL (`al:state`) in every month and all five columns, and
the parser stops if they do not. AESAP held 99,137 of 366,546 households in July 2025, so
the 67 counties alone are 27 percent short of the state's households and 14 percent short
of its persons. The footnote gives the project's name and nothing else; the table prints no
ages.

Decisions (2026-12-02):

- **May 2026 is a `series_break` on the 67 counties and AESAP**, and `panel.SERIES_BREAKS`
  marks every Alabama row from May 2026 `after_series_break` (Nathan's decision,
  2026-12-02). What the table shows from April to May 2026:

  | | Households | Persons |
  |---|---|---|
  | AESAP | 91,260 to 69,633 (−21,627) | 94,187 to 71,557 (−22,630) |
  | The 67 counties together | 243,943 to 251,112 (+7,169) | 573,272 to 577,363 (+4,091) |
  | Counties that rose | 67 of 67 | 58 of 67 (8 fell, 1 unchanged) |
  | TOTAL | 335,203 to 320,745 (−14,458, −4.31%) | 667,459 to 648,920 (−18,539, −2.78%) |

  The counties' households had fallen in each of the nine months before (by a median 0.7
  percent a month) and rose 2.9 percent in May. The total's fall is the largest of the 42
  month-to-month changes on both measures; the next largest are −2.46 percent (households,
  October 2023) and −2.10 percent (persons, November 2025). So about a third of AESAP's
  household fall reappears in county rows and the rest leaves the count. The report prints
  no explanation for either and DHR has not been asked; the cause is unconfirmed, and
  whether the total's fall is a change in participation or in what is counted is not known.
- The continuity check that Texas and Louisiana were put through
  (`scripts/check_series_continuity.py` on the branch of pull request #38, run against this
  panel) agrees with the table above and adds little to it. It measures each unit's change
  net of the state's, and here AESAP's own fall drives the state's change, so its count of
  units far from their own history (on households, all 67 it reads, which are AESAP and
  the 66 counties above its floor of 500; on persons, 44 of 68) overstates how far the
  counties moved. Its spread of unit changes is the widest of the 30 month pairs since
  January 2024 on both measures. Its ratio to FNA does not move, which for a state whose
  total equals FNA's in every month shows nothing.
- The panel's break is by source, so `al:state` and the state's sum carry
  `after_series_break` too, and the page prints no change from July 2025 for Alabama after
  April 2026. Given the unexplained fall in the total, that is the cautious reading of the
  state's line as well as the counties'. A break on units and not on their sum would print
  a statewide change across that fall.
- Recipients in public assistance and non-public-assistance households are kept as
  `persons_pa` and `persons_non_pa`. The report does not define public assistance, and it
  is more than the state's cash program (§4, recorded 2026-12-24).
- The month comes from the file name and must equal the month Table 19's heading prints.

**Result: monthly SNAP households, recipients and benefits for all 67 counties, January 2023 to July 2026 with no gaps, published by the SNAP agency. A quarter of the state's households are in a row with no county.** The Alabama Department of Human Resources (DHR) posts a monthly statistical report as one PDF per month; its Table 19, "Food Assistance Program" (Alabama's name for SNAP), has a row per county, a statewide total, and a row for the Alabama Elderly Simplified Application Project (AESAP), whose cases are not assigned to counties. The printed total equals FNA's persons in all 43 months and its households in 42. Status `confirmed`. The inventory row had said `annual_only`, latest FY2016.

## 1. Index and file discovery

- Landing page: https://dhr.alabama.gov/facts-and-figures/ ("Facts and Figures", 200, WordPress, static HTML). Under the heading "Detailed Monthly Statistical Reporting for DHR Services" each month is a link whose text is the month's abbreviation ("Jan", "Feb", …), newest year first. The page links 43 files for January 2023 to July 2026 and earlier years back to 2010.
- File names are `STAT<MM><YY>.pdf` under the upload month's folder, which is not the report month: July 2025 is https://dhr.alabama.gov/wp-content/uploads/2025/09/STAT0725.pdf and July 2026 is https://dhr.alabama.gov/wp-content/uploads/2026/10/STAT0726.pdf. Two months carry a suffix: the page links `STAT1124-2.pdf` and `STAT1224-2.pdf` for November and December 2024. Take the links from the page; do not build them.
- Cross-check: the WordPress media API, `https://dhr.alabama.gov/wp-json/wp/v2/media?search=STAT&per_page=100&page=<n>` (200, 262 items over three pages), lists 198 `STAT<MM><YY>` files from August 2010 to July 2026, with every month of January 2023 to July 2026 present. It also lists the annual reports `StatFY2010.pdf` to `StatFY2025.pdf` (not opened) and duplicate uploads for late 2024 (§6).
- The series was found through a web search hit on the 2026 files.

## 2. Format

- PDF with a real text layer; pdfplumber returns one line per county. The reports run 43 to 53 pages. Page numbers move between months: Table 19's rows are on PDF pages 33 to 34 in the 43-page files (August 2025 on), 38 to 40 from August 2023 to July 2025, 35 to 36 in May to July 2023, and spread over three pages in January to April 2023 (42 to 44 in January).
- Table 19 does not keep to its own pages. In July 2025 its heading sits at the foot of one page under the end of Table 18, the rows fill the next page and a half, and Table 20 starts below its last row. Find the table by its heading and stop at "Average Per Recipient".
- Counties run alphabetically in one column. In the two-page files Autauga to Franklin are on the first page and Geneva to Winston on the second, with the header repeated.
- The January 2023 file's header text is letter-spaced ("P UBLIC", "AS S IS TANC E", "Average P er R ecipient"); the county rows are clean.
- No workbook or CSV is posted.

## 3. Geography

- 67 rows, one per Alabama county, the same 67 names in all 43 files, one to one with Census counties. Table 19 prints "DeKalb" and "St. Clair".
- A "TOTAL" row opens the table, above Autauga.
- **An "AESAP" row closes it, after Winston.** The footnote reads "(AESAP) Alabama Elderly Simplified Application Project." Its cases have no county in this table. In July 2025 the row holds 99,137 of 366,546 households (27%), 102,471 of 730,758 recipients (14%) and $16,119,234 of $142,061,525 (11%).
- In every one of the 43 months, the 67 counties plus AESAP equal TOTAL exactly, for households, both recipient columns, total recipients and benefits. The counties alone are therefore short of the state by the AESAP row, every month, and short by more among the elderly than among anyone else.

## 4. Measures

- Heading and header, verbatim (May 2026, page 33): "TABLE 19." / "FOOD ASSISTANCE PROGRAM" / "MAY 2026" / "FOOD ASSISTANCE RECIPIENTS" / "NON-" / "HOUSE- PUBLIC PUBLIC TOTAL BENEFITS" / "COUNTY HOLDS 1/ ASSISTANCE ASSISTANCE Total ISSUED".
- Five numbers per row:
  - households;
  - recipients in public assistance households;
  - recipients in non-public-assistance households;
  - total recipients, which equals the two before it in every row of every file;
  - benefits issued, whole dollars printed with ".00".
- Households = households; total recipients = persons; benefits issued = benefit dollars, read as gross; the report does not define the column (§6).
- Footnote 1 gives the statewide split of households, e.g. "1/ Re: Households:" / "Public Assistance - 19.73%" / "Non-Public Assistance - 80.27%" (May 2026). The table closes with "Average Per Recipient $194.54".
- **What "public assistance" counts** (read 2026-12-24 in the May 2024 report). The report does not define the column: the words appear only in Table 19's header and footnote 1. It is not the state's cash assistance program. In May 2024 Table 19 prints 101,160 recipients in public assistance households statewide, and Table 6, "Family Assistance", prints 13,164 recipients in 5,713 families; Baldwin County has 1,293 in Table 19 and 183 in Table 6. The AESAP row, the elderly project, holds 33,183 of the 101,160. The statewide figure equals, to the person, the public-assistance persons that FNA's county file (`fns388a`) sums to for Alabama in every month both hold from 2023: 104,158 in January 2023, 101,981 in July 2023, 101,758 in January 2024, 100,665 in July 2024 and 99,529 in July 2025. So the column is the split the state reports to FNA, and FNA's form defines it: "PA households are those SNAP households in which all members are receiving income or benefits from TANF, SSI, or means-tested GA program. All other SNAP households are considered NA." (Form FNS-388, edition 11-13, special instructions for items 3(g), 3(h), 4(g) and 4(h), as filed with OMB under control number 0584-0081; reginfo.gov document 43248301, read 2026-12-24. The document is not in the archive, which holds pipeline inputs only, so the quotation rests on that reading. Whether a later edition words it differently was not checked.) A household whose members all receive SSI is a public assistance household under that rule, which fits the AESAP row's share. The dictionary's definition of `persons_pa` said "public (cash) assistance" until 2026-12-24 and now gives the form's rule.
- Table 1, "Cases Under Care - Human Resources", repeats the statewide households beside the prior month and the same month a year earlier: "FOOD ASSISTANCE TOTAL 320,393 XXX 321,268 XXX 366,546 XXX" in the July 2026 report.
- The report's other tables cover cash assistance, child care, foster care, child support and adult services. Whether Table 10, "Applications Which Were in Process of Investigation by County Departments", counts food assistance applications was not checked.

## 5. Months

- January 2023 to July 2026, 43 months, no gaps, 67 counties in each. Each report prints one month; the month in the Table 19 heading matches the file name in all 43.
- July 2025: present. TOTAL 366,546 households, 730,758 recipients, $142,061,525.00. FNA has 366,546 households and 730,758 persons.
- Latest: July 2026 (320,393 households, 645,376 recipients, $125,041,540.00), posted 2026-10-15 with June 2026. Reports arrive two and a half to five months after their month ends, often several at a time: April and May 2026 were both posted 2026-08-24, and October to December 2025 all on 2026-03-23.
- Reports before 2023 are on the same page back to 2010 and were not opened.

## 6. Hazards

- Fetching: every page, API call and PDF returned 200 to a browser user agent sent by curl (`server: nginx`). `snap-panel fetch al` on 2026-12-02 got 200 for the page and all 43 reports with the project user agent.
- **AESAP fell by a quarter in May 2026.** The row falls from 91,260 households in April 2026 to 69,633 in May, while the 67 counties together rise from 243,943 to 251,112 and TOTAL falls from 335,203 to 320,745. Recipients: AESAP 94,187 to 71,557, counties 573,272 to 577,363. The counties regain about a third of AESAP's household fall, so some AESAP cases appear to have been moved into county rows that month, and the total's fall of 4.3 percent is its largest in the 43 months. The report prints no note about either. A county's change across April to May 2026 is not comparable with its other months until this is explained.
- Against FNA (`fns_state_monthly`, vintage 2026-10-23), January 2023 to July 2026, 43 months, using the printed TOTAL (counties plus AESAP):
  - Persons: equal in all 43 months.
  - Households: equal in 42; February 2025 is 373,805 against FNA's 373,508.
  - Benefits: 1.003 to 1.019 in 36 months, the ratio most states show against FNA, which is why the column is read as gross. FNA's figure reads as net of returns and expungements and leaves out some replacements (`docs/notes/ny-benefits-gap.md`); neither FNA nor most states document it. Seven months are outside 2%: March 2023 at 0.687, May 2023 at 1.322, May 2024 at 1.149, August 2023 at 1.084, and three between 1.02 and 1.04. March 2023 is the only one outside 0.95 to 1.60: the state's figure falls from $217.8M in February to $148.5M in March, and FNA's stays at $216.1M in March and falls to $143.1M in April.
- Old files were re-uploaded in April 2026: the media API dates every file for January 2023 to July 2025 at 2026-04-17 or 2026-04-20, and `STAT0725.pdf` has `Last-Modified: Mon, 20 Apr 2026`, although it sits in the `2025/09` folder. Posting dates are reliable only from August 2025 on. Whether the contents changed in the re-upload is unknown.
- Duplicate uploads: the media library holds `STAT1024.pdf`, `STAT1024-1.pdf` and `STAT1024-2.pdf` for October 2024, and the same three for November and December. The copies the page does not link differ in bytes from the linked ones, and their Table 19 is identical row for row. January 2023 also has an older upload under `2023/06/` (not opened); the page links the `2023/08/` copy.
- Suppression: none seen. Every county row has five whole numbers in all 43 files; the smallest is 137 (Coosa's recipients in public assistance households, November 2025), so a floor, if there is one, is never reached.
- Revisions: not tested. Each month has one file and the Wayback Machine was not checked for earlier copies.
- **Which copy is read.** `parse al` reads each month's report as the latest fetch found it, so a report replaced at its address would replace the earlier copy. None has changed between fetches so far (December 2 and 23, 2026).

## 7. Download check

All 43 files were downloaded with curl and a browser user agent on 2026-12-01.

- `STAT0725.pdf` (659,808 bytes, 50 pages, SHA-256 prefix `076e0100e770b478`), July 2025:
  - "TOTAL 366,546 99,529 631,229 730,758 $142,061,525.00"
  - "Autauga 2,635 643 6,123 6,766 1,350,988.00"
  - "Jefferson 37,954 9,728 77,015 86,743 17,883,990.00"
  - "Winston 1,172 299 2,608 2,907 555,692.00"
  - "AESAP 99,137 33,695 68,776 102,471 16,119,234.00"
  - "Average Per Recipient $194.40"
- `STAT0726.pdf` (922,117 bytes, 43 pages, SHA-256 prefix `a379fe82ad6a187e`), July 2026:
  - "TOTAL 320,393 93,683 551,693 645,376 $125,041,540.00"
  - "Autauga 2,498 675 5,491 6,166 1,230,193.00"
  - "Jefferson 34,599 9,957 68,042 77,999 16,035,508.00"
  - "AESAP 68,442 22,757 47,582 70,339 10,414,629.00"
- `STAT0123.pdf` (719,780 bytes, 53 pages), January 2023, page 42: "TABLE 19." / "FOOD ASSISTANCE PROGRAM" / "JANUARY 2023", "TOTAL 392,726 104,158 674,727 778,885 $216,913,039.00", "Autauga 2,874 744 6,365 7,109 1,890,184.00"; page 44 ends "AESAP 91,115 32,059 62,229 94,288 28,254,540.00".

## Parser brief

1. Fetch the Facts and Figures page and take the links whose file name matches `STAT<MM><YY>(-<n>)?.pdf`, 2023 on. The month comes from the name; refuse a file whose Table 19 heading prints a different month.
2. Find the line "TABLE 19." followed by "FOOD ASSISTANCE PROGRAM" (skip the table of contents) and read rows until "Average Per Recipient", across page breaks and repeated headers. Row regex: `^([A-Z][A-Za-z. ]+?) ([\d,]+) ([\d,]+) ([\d,]+) ([\d,]+) \$?([\d,]+\.\d\d)$`.
3. Expect TOTAL, exactly the 67 county names, and AESAP; refuse anything else. Map names to FIPS with a fixed table ("DeKalb" 01049, "St. Clair" 01115).
4. Measures: `households`, `persons` (total recipients), `benefits_usd`. The public assistance split is an extra measure.
5. Emit TOTAL as `al:state` with `state_total`. Emit AESAP as a unit of its own with a null `county_fips`, as Michigan's unassigned cases and Mississippi's state office are, so that the units sum to the state and reconcile with FNA. Assert counties plus AESAP equal TOTAL in all five columns, and public assistance plus non-public-assistance equal total recipients in every row.
6. May 2026 is a `series_break` on the county rows and AESAP (decided 2026-12-02; *In brief*). DHR has not been asked what changed; the report does not say.
7. Benefits are read as gross; the report does not define them. March 2023 will set `fns_benefits_diverge`, which is FNA's month, not Alabama's.
