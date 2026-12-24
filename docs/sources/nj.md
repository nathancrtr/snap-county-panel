# New Jersey (nj) — source verification

Checked 2026-10-03 UTC (evening of 2026-10-02 US).

## In brief

Reconciled 2026-10-07; the facts below were decided 2026-10-12. New Jersey runs 2 to 8%
above FNA in early 2023 and 0 to 3% below from mid-2024.

**July 2025** (decided 2026-12-22). Eight counties fall in July 2025 and are back in August:
Burlington, Camden, Cumberland, Mercer, Middlesex, Monmouth, Morris and Passaic. Against the
mean of June and August, their households are 3.8 to 5.9 percent low and their persons 3.7 to
6.0 percent; no other county is more than 1.2 percent off on either. The state goes from
810,939 persons to 793,116 and back to 812,966, and FNA's count does not dip. The report gives
no reason. Every July 2025 row of the eight carries `unexplained_spike`, and the values are
kept as printed. July 2025 is the baseline, so the page prints no change from it for the eight
or for the state; the other 13 counties keep theirs. NJ TOTAL does not carry the flag.

Burlington, Camden, Cumberland and Mercer dip in other months too: by 2.5 to 4.5
percent in February 2024, 4 to 6 in April 2025 and 3 to 4 in April 2026, on persons and
households, with no other county more than 2.5 percent low. They fall by 3.5 to 5 percent into
September 2026 too, the newest month, and no other county falls by more than 2.7. Those months
carry no flag: July 2025 is marked because every change on the page is measured from it.

**May 2026** (decided 2026-12-22). Table 7 prints fewer adults beside more households and more
children. The state's adults go from 447,388 in April to 432,344 and then 428,977 in June,
while its households go from 412,019 to 417,336 to 402,893, so adults per household fall from
1.086 to 1.036 and return to 1.065. Adults per household fall in every county, by 1.5 to 8.4
percent, except Cape May (0.2). FNA's persons are 775,119, 773,170 and 754,543 in the three
months, so they fall in June, when the state's households do. The adults may be counted at a
later date than the households, or some may be missing; the report does not say. `persons` and
`persons_adults` for May 2026 carry `doubtful_value` in the other 20 counties and on NJ TOTAL,
and are kept as printed. The counts of people 60 and over and of people with disabilities show the
same pattern more weakly (each is 2.6 to 2.9 percent low against households, compared with the
mean of April and June) and are not marked.

`parse/nj.py` names NJ TOTAL's persons for both months and stops if a reissued report prints
another figure.

## 1. Index and file discovery

- Index: https://nj.gov/humanservices/dfd/news/reports/cps.shtml ("DFD Current Program Statistics", linked from https://nj.gov/humanservices/dfd/news/reports/). It lists 66 PDFs from January 2021 to June 2026. An older archive, 2007–2020, is linked at https://nj.gov/humanservices/dfd/news/reports/cps_archives.shtml (link only; not opened).
- Pattern from 2024: `https://nj.gov/humanservices/dfd/news/reports/pdf/cps/<YYYY>/CPS_<Month><YYYY>.pdf`, e.g. https://nj.gov/humanservices/dfd/news/reports/pdf/cps/2026/CPS_June2026.pdf (latest) and https://nj.gov/humanservices/dfd/news/reports/pdf/cps/2025/CPS_July2025.pdf (baseline). Exception: `CPS_Dec2024.pdf`. 2021–2023 use lowercase `cps_<mon><yy>.pdf` with irregular abbreviations (`cps_aprr21.pdf`, `cps_july23.pdf`, `cps_june23.pdf`, `cps_sept23.pdf`). Scrape the index rather than guess.

## 2. Format

PDF, 24 pages, one report covering TANF, General Assistance, Emergency Assistance, NJ SNAP and child support. The county SNAP table is TABLE 7 (PDF page 12, printed "Page 8"). No machine-readable version.

## 3. Geography

21 counties (ATLANTIC … WARREN, upper case) plus `NJ TOTAL`.

## 4. Measures

Table 7 header verbatim: "NJ SNAP NUMBER OF PARTICIPATING HOUSEHOLDS, PERSONS, ADULTS / AND CHILDREN BY COUNTRY FOR JUNE 2026" (sic "COUNTRY"), columns "HOUSEHOLDS PERSONS" / "WFNJ/ Other TOTAL % Chng Adults Children TOTAL % Chng Age 60+ People with" / "County TANF low income (1 Yr) (1 Yr) a disability". So per county: households split WFNJ/TANF vs other low income with total and 1-year % change; persons split adults vs children with total and % change; age 60+ and people with a disability ("independent subsets of total persons"). No benefit dollars by county in this table. Table 6 (PDF page 11) is statewide NJ SNAP; Tables 10–11 give employable/unemployable recipients and cases by county (not examined).

## 5. Months

- Index covers January 2021 to June 2026; archive page for 2007–2020.
- Latest: June 2026 (NJ TOTAL 402,893 households, 739,593 persons). `CPS_July2026.pdf` and `CPS_August2026.pdf` were 404 on 2026-10-03.
- July 2025: present (NJ TOTAL 426,161 households, 793,116 persons).
- Four months have been posted since February 2026, the latest when the source was first listed.

## 6. Hazards

- Fetch: no blocking; 200 with both agents.
- pdfplumber's plain text splits some numbers with a space: in June 2026 county rows the persons total reads "2 8,218" (Atlantic), "1 03,737" (Essex); the NJ TOTAL row reads "7 39,593" (June 2026), "7 76,576" (Feb 2026) and "793116" without commas (July 2025). Extract with word positions or `extract_table`, not line splitting, and re-sum adults + children to check.
- `% Chng` cells carry markers (`∆`, `*`, `##`, `###`) that sit in their own tokens.
- Footnote: "Effective July 2013 this data query source was converted to the SDW." — a series break before our window.
- The report is a monthly snapshot; no evidence either way about revisions of past months.
- **Suppression:** none found, and none would show. No report mentions withheld counts, no county cell of Table 7 is blank, and the counties sum to `NJ TOTAL` in every month. The smallest figure is 11 households also on cash assistance (Sussex, August 2026); the smallest county has 1,987 households. The `*` and `#` marks sit in the percent-change column and are no part of a count. Checked 2026-12-24 by searching the text of every archived file for wording about withheld counts, and by the smallest figures printed.
- **Which copy is read.** `parse nj` reads each month's report as the latest fetch found it, so a report replaced at its address would replace the earlier copy. None has changed between fetches so far (October 7 to December 22, 2026).

## 7. Download check

`CPS_June2026.pdf` (1,257,894 bytes) via curl with the project agent, 24 pages. Page 12 begins "New Jersey Department of Human Services Division of Family Development Page 8", "TABLE 7 :", then the title quoted in §4, then one line per county such as "BERGEN 244 23,516 23,760 -6.6% 26,535 12,247 3 8,782 -8.9% 15,800 17,956" and "NJ TOTAL 8,858 394,035 402,893 -7.5% ### 428,977 310,616 7 39,593 -8.8% 176,981 243,951", followed by "∆=higher caseload % change *=lower caseload % change", "Total NJ SNAP Recipients", "JUNE 2026 by County" and the SDW footnotes. July 2025 (1,182,925 bytes) has the identical layout with Table 7 on page 12.

## Parser brief

1. Scrape `cps.shtml` for `pdf/cps/<YYYY>/` links; map file name to month via the index link text, not the file name.
2. Find the page whose text contains "TABLE 7" and "NJ SNAP NUMBER OF PARTICIPATING HOUSEHOLDS"; take the month from "FOR <MONTH> <YYYY>" in the title.
3. Use `extract_words` grouped by y-position; for each of the 21 county names take the numeric tokens in order: hh_tanf, hh_other, hh_total, pct, adults, children, persons_total, pct, age60p, disabled; drop `∆ * #` tokens; rejoin digit fragments by column x-position.
4. Assert hh_tanf + hh_other == hh_total and adults + children == persons_total per row; assert the 21 rows sum to the NJ TOTAL line.
5. Measures: `households`, `persons`, plus `households_tanf`, `persons_adults`, `persons_children`, `persons_age_60plus`, `persons_disabled` (renamed at integration to match Florida, Ohio and Oregon).

## Pipeline notes (2026-10-07)

`snap-panel fetch nj` archives `cps.shtml` and every report from January 2023
(`fetch/nj.py`); `snap-panel parse nj` reads Table 7 of each (`parse/nj.py`).

- **Coverage.** January 2023 to July 2026, 43 months. July 2026
  (`CPS_July2026.pdf`) was posted between 2026-10-03 and 2026-10-07; August
  2026 is not on the index yet. 21 counties plus `nj:state` (NJ TOTAL), seven
  measures: `households`, `persons`, `households_tanf`, `persons_adults`, `persons_children`,
  `persons_age_60plus`, `persons_disabled`. 6,622 rows. The 43 PDFs are 48 MB.
- **Discovery.** Month comes from the year heading on the index page and the
  month name in the link text; the href's `/pdf/cps/<YYYY>/` must agree with
  the heading. Each file is archived as `<YYYY-MM>_<name>` and the parser
  checks that label against the Table 7 title and the chart caption
  ("<MONTH> <YYYY> by County").
- **Layout.** Table 7 is on PDF page 12 in every issue from 2023-01 to
  2026-07 (23 or 24 pages). The page is drawn at a different scale in
  different issues, so column positions come from each page's own header
  words. In April 2023 the title breaks as "TABLE 7: NJ SNAP / NUMBER OF ...".
  In September 2023 Age 60+ is left-aligned.
- **Text-layer hazards, all handled.** Numbers split into touching fragments
  ("7" "39,593", "7" ",419") are rejoined. Totals can lack commas ("793116",
  July 2025; "787242", October 2023). A caseload marker can be glued to a %
  ("0.0%*", "9.5%∆") or to the next number ("∆23,125", Hudson Age 60+,
  September 2023). The NJ TOTAL % Chng marker cell sometimes holds the first
  day of the month as text ("4/1/2023", "-2.7%6/1/2025"), invisible on the
  rendered page; other issues show "##" or "###" there, which is what Excel
  prints for a date too wide for its cell, so the cell probably holds a date.
  June 2025 has an invisible "3" at two-thirds size under the NJ TOTAL
  persons; characters below 0.72 of the page's usual digit size are dropped
  (the smallest real text is 0.76 of it).
- **Flags.** `state_total` on NJ TOTAL; `component_mismatch` if a measure
  differs from the county sum (never set: the 21 counties equal NJ TOTAL for
  all seven measures in all 43 months); `suppressed` for a blank cell (none
  seen); `unexplained_spike` and `doubtful_value` in the two months named
  under *In brief*.
- **Refusals.** `ParseError` for: no page or more than one page with the
  Table 7 title; a changed page header, title or any of the three column
  header lines; the title month disagreeing with the chart caption or the
  index label; a word in a count column that is not an integer; two values in
  one column; a % column holding anything but one percentage (with an
  optional glued marker or date); a marker or date outside a % column; WFNJ/
  TANF + other low income != households TOTAL, or adults + children !=
  persons TOTAL; a row name that is not a New Jersey county or appears twice;
  a missing county or NJ TOTAL row. The fetch refuses an index link whose
  text is not a month name, or whose year folder disagrees with its heading.
- **Reconciliation against FNA** (`fns_state_monthly`, 2% tolerance):

  | measure | NJ / FNA range | `fns_gap` months | July 2025 NJ / FNA |
  |---|---|---|---|
  | persons | 0.968 to 1.079 | 2023-01 to 2023-04, 2023-07, 2024-06, 2025-04, 2025-07, 2026-04, 2026-05, 2026-09 | 793,116 / 816,778 (0.971) |
  | households | 0.975 to 1.061 | 2023-01 to 2023-04, 2023-06, 2023-07, 2024-06, 2025-07 | 426,161 / 436,977 (0.975) |
  | benefits_usd | not in Table 7 | none | none |

  In the build of 2026-12-21 every month to September 2026 is compared. The gap does not keep one sign. Early 2023 runs
  2 to 8% above FNA, with the peak in March and April 2023, just after the
  emergency allotments ended. From mid-2024 NJ mostly runs 0 to 3% below,
  with spikes either way (June 2024 3% above; May 2026 persons 3.2% below).
  Shifting NJ a month either way against FNA leaves 7 to 14 gap months, so a
  one-month offset does not explain it.
- **Open questions.**
  1. What does a CPS month count? Table 5's footnote, in all 44 archived
     issues, says "This Table is based on those Households & Persons that
     recived SNAP issuances (benefits) during the month", which is FNA's
     participation concept, and its row for the month equals Table 7's NJ
     TOTAL in every issue. The cause of the gap, which changes sign, is
     unknown.
  2. Measure names follow this note (`adults`, `children`); Ohio uses
     `persons_adults` and `persons_children` for the same split.
  3. 2021 and 2022 are on the index (and 2007 to 2020 on the archive page)
     but are out of scope.
