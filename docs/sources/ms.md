# Mississippi (ms) — source verification

Checked 2026-10-03 UTC (evening of 2026-10-02 US).

## In brief

Reconciled 2026-10-07; the facts below were decided 2026-10-12. Mississippi matches FNA
within 0.1% (benefits 0.5 to 0.7% above).

## 1. Index and file discovery

- Landing page: https://www.mdhs.ms.gov/reports/snap-caseload-reports/ with two sections, "2026 SNAP Caseload Report" (Jan 26 … Aug 26) and "SNAP Caseload Report Archive" (Dec 24 … Dec 25). Each item is a WordPress document page `https://www.mdhs.ms.gov/document/<slug>/` that 302-redirects to the PDF under `/wp-content/uploads/YYYY/MM/`.
- Slugs are hand-typed and irregular: `jul-25-snap-caseload`, `sept-25-snap-caseload`, `june-26-snap-caseload`, `aug-26-snap-caseload-report`. File names too: `Jul25_D20250802_SNAP_CASE_LOAD_FS300A.pdf`, `D20260802_SNAP_CASE_LOAD_FS300A.pdf` (July 2026, no month prefix), `Aug26_SNAP_CASE_LOAD_FS300A.pdf` (no run date). `jun-26-snap-caseload` is 404 (it is `june-26`).
- Reliable discovery: the WordPress REST API, `https://www.mdhs.ms.gov/wp-json/wp/v2/document?search=caseload&per_page=100` (200, JSON), returns 21 documents with `slug`, `link`, `title.rendered` ("Jul 25 – SNAP Caseload") and `acf.revisions[0].document.url` (the PDF). All 21 were posted 2026-07-28 or later, so the archive itself is new.
- Examples: most recent https://www.mdhs.ms.gov/document/aug-26-snap-caseload-report/ → https://www.mdhs.ms.gov/wp-content/uploads/2026/10/Aug26_SNAP_CASE_LOAD_FS300A.pdf ; July 2025 https://www.mdhs.ms.gov/document/jul-25-snap-caseload/ → https://www.mdhs.ms.gov/wp-content/uploads/2026/07/Jul25_D20250802_SNAP_CASE_LOAD_FS300A.pdf .

## 2. Format

PDF only, 2 pages, a mainframe report ("Pgm Name: HESIR340", "Report : FS300A SNAP CASELOAD DATA REPORT"). Text extracts cleanly with pdfplumber as one line per unit. No Excel or CSV.

## 3. Geography

82 rows, one per Mississippi county (all 82 counties), each labelled `<code> <NAME> COUNTY DHS`; two are "EAST AND WEST BOLIVAR DHS 60+830" and "EAST AND WEST CHICKASAW DHS 90+840", and several carry sub-office codes after the name ("HINDS COUNTY DHS 250+251+252", "MADISON COUNTY DHS 450+451", "MONROE COUNTY DHS 480+481", "SUNFLOWER COUNTY DHS 670+671"). Final row `SO STATE OFFICE` is the state total; for July 2026 the 82 county rows sum exactly to it (156,788 cases, 311,940 individuals, $56,556,516.00).

## 4. Measures

Columns (header verbatim, two lines): `TOTAL FS` / `COUNTY CASES INDIVIDUALS ISSUANCES`. `CASES` = households, `INDIVIDUALS` = persons, `ISSUANCES` = benefits in USD with cents.

## 5. Months

- Earliest: December 2024. Latest: August 2026 (posted 2026-10-01). Monthly without gaps between.
- July 2025: present (state 176,952 cases, 356,054 individuals, $64,115,604.00; run date 08/02/2025).
- 2026: January through August present. July 2026 was the latest month when the source was first listed.

## 6. Hazards

- No fetch blocking: 200 with the project agent and with a browser agent. One transient `curl: (56) Recv failure: Connection reset by peer` on a PDF; retry succeeded.
- Nothing before December 2024 is online.
- The run date in the header ("Run Date: 08/02/2026" for July 2026) is the 2nd of the following month; the month is in the title line ("JULY 2026"). Use the title, not the slug, for the benefit month.
- A document could be re-uploaded under the same slug (the API's `acf.revisions` is a list); archive by content hash.
- **Suppression:** none found, and none would show. No report mentions withheld counts, no cell is blank, and the 82 counties sum to the state row in every month. The smallest county is Issaquena, with 101 households and 174 persons. Checked 2026-12-24 by searching the text of every archived file for wording about withheld counts, and by the smallest figures printed.
- **Which copy is read.** `parse ms` reads each month's report as the latest fetch found it, so a report MDHS replaced at its address would replace the earlier copy. None has changed between fetches so far (October 7 to December 23, 2026).

## 7. Download check

`D20260802_SNAP_CASE_LOAD_FS300A.pdf` (July 2026, 7,753 bytes) via curl with the project agent. Each page starts with four header lines: "Job Name: MN3J760 Mississippi Department of Human Services Run Date: 08/02/2026", "Pgm Name: HESIR340 Mississippi Application Verification Eligibility Reporting and Information Control System Page: 1", "Report : FS300A SNAP CASELOAD DATA REPORT", "JULY 2026", then "TOTAL FS", "COUNTY CASES INDIVIDUALS ISSUANCES" and a dashed rule. Data lines look like "10 ADAMS COUNTY DHS 1,981 3,574 611,582.00" and "60 EAST AND WEST BOLIVAR DHS 60+830 3,257 6,237 1,106,078.00". Page 1 ends at Marion (code 460); page 2 runs Marshall (470) to Yazoo (820) and ends with "SO STATE OFFICE 156,788 311,940 56,556,516.00".

## Parser brief

1. Discover via the REST API query above; take `acf.revisions[0].document.url` and the title; parse month from the title text ("Jul 25") and verify against the PDF title line.
2. Regex per line: `^(\d+) (.+?) ([\d,]+) ([\d,]+) ([\d,]+\.\d\d)$`; the name group may end in office codes like `60+830`; strip ` COUNTY DHS` / ` DHS` and the codes; map "EAST AND WEST BOLIVAR" → Bolivar, "EAST AND WEST CHICKASAW" → Chickasaw.
3. The `SO STATE OFFICE` line is the state row; assert county sum equals it.
4. Measures: `cases`, `persons`, `benefits_usd`. Expect 82 units per month, raise otherwise.

## Pipeline notes (2026-10-07)

Built: `fetch/ms.py`, `parse/ms.py`, `crosswalk/ms.py`, `commands/ms.py`, `tests/test_ms.py`. Raw files under `data/raw/ms/2026-10-07/`: the REST listing (`documents.json`, 191 KB) and 21 PDFs (about 7 KB each, the August 2026 one 42 KB).

**Coverage.** December 2024 to August 2026, 21 months, 82 county offices plus the state office. The parser emits `households`, `persons` and `benefits_usd`. January 2023 to November 2024 is not online, and the Wayback Machine holds no copy of it either (see *Wayback* below). December 2024 is the first month available, so Mississippi's series starts there. The panel's first month is set source by source (rechecked 2026-12-04; decided 2026-12-08). Most sources start in January 2023. Georgia, Hawaii, Iowa and Kansas start in October 2019, FNA's first month. New York (January 2002) and Montana (July 2017) start earlier, and California (July 2020), North Carolina (January 2021) and South Dakota (July 2021) start between the two. Mississippi lacks 23 months counted from January 2023 and 62 counted from October 2019.

**Fetch.** The API returns 21 documents. `acf.revisions` held two entries for April 2026 (the second with `document: false`), so the first revision that has a document is used. Files are archived as `<YYYY-MM>_<original name>` with the month taken from the document title ("Jul 25", "Sept 25", "MAR 26 &#8211; SNAP Caseload", "Aug 26 SNAP Caseload Report"). The parser checks that month against the title line printed in the PDF. A pause of one second between requests; `archive_with_retries` throughout; no connection reset occurred in this run.

**The state office row.** `SO STATE OFFICE` is the statewide total, not a separate unit. In all 21 months the 82 county rows sum exactly to it on cases, individuals and issuances (for example July 2025: 176,952 cases, 356,054 individuals, $64,115,604.00). A separate unit would add to the county sum rather than equal it. It is emitted as `ms:state` with `county_fips` null and the flag `state_total`, and carries `component_mismatch` if the sum ever stops matching (none do).

**Geography.** The 82 county offices map one to one onto the 82 Census 2020 counties. "EAST AND WEST BOLIVAR DHS 60+830" and "EAST AND WEST CHICKASAW DHS 90+840" are single-county units (the second code is the other office of the same county), so no unit spans counties and no crosswalk member list is needed. The report misspells Itawamba as "ITAWAMBA"; `crosswalk/ms.py` aliases it. Unit ids are `ms:<leading office code>` (10 to 820, step 10) and are identical in all months.

**Reconciliation against FNA** (`snap-panel build`; no `fns_gap` in any month):

| measure | ratio to FNA, 2024-12 to 2026-06 | gap months |
|---|---|---|
| households | 1.0000 to 1.0006 | none |
| persons | 1.00002 to 1.0008 | none |
| benefits_usd | 1.0051 to 1.0073 | none |

July 2025: households 176,952 (FNA 176,951), persons 356,054 (FNA 356,044), benefits $64,115,604 (FNA $63,743,380, ratio 1.0058). July and August 2026 are `fns_missing` (FNA has not published them). Benefits run 0.5 to 0.7% above FNA, the same direction as New York and South Carolina and, as in New York, probably gross issuance against FNA's net figure; unconfirmed here.

**Flags used.** `state_total`, `component_mismatch`. No cell is suppressed or blank in any file seen, so `suppressed` and `not_reported` are not emitted. No new flags.

**The parser refuses** a file that does not have exactly two pages; a report line, column header or header rule that has changed; a title that is not "<MONTH> <YEAR>", differs between pages or differs from the fetch label; any line that is not a county row or the state row (including a non-integer count); a label that is not a Mississippi county; fewer or more than 82 county offices; a repeated office code or county; a county missing from the Census list; and any line after the state row. Errors from `parse ms` name the archived file and the page.

**Open questions.**
- Whether FS300A reports before December 2024 exist anywhere outside MDHS (Wayback has none; see below). A public records request is the remaining route.
- Whether MDHS re-uploads a month under the same slug (the API's `acf.revisions` is a list); the archive keys on content hash and a changed file for the same URL becomes a new vintage.
- Cause of the benefits gap against FNA.

## Wayback (2026-10-12)

Tried to fill January 2023 to November 2024 from the Wayback Machine. The CDX
API answered normally (no outage). **Nothing usable was found and nothing was
archived**; Mississippi coverage is unchanged.

**What was queried** (CDX, `matchType=prefix` or `domain`, `collapse=urlkey`,
all status codes; `mdhs.ms.gov` matches the `www.` host too):

| query | distinct URLs | FS300A / caseload report files |
|---|---|---|
| `mdhs.ms.gov/wp-content/uploads/` | 5,977 (upload folders 2015 to 2026/10) | none |
| `mdhs.ms.gov/wp-content/uploads/2024/`, `2025/`, `2026/` separately | | none |
| `www.mdhs.ms.gov/wp-content/uploads/` with `filter=original:.*FS300A.*` | 0 | none |
| `mdhs.ms.gov/document/` | 226 | none (SNAP forms and flyers only) |
| `mdhs.ms.gov/reports/` | 5 (`/reports/`, `annual/`, `audits/`, `legislation/`, `plans/`) | no `snap-caseload-reports/` page |
| domain `mdhs.ms.gov`, `filter=original:.*([Ss]tatist\|[Cc]aseload\|CASELOAD\|CASE_LOAD\|FS300\|MSR).*` | 107 | none |

Rechecked 2026-12-24: Wayback's index now lists 18 of the 21 live files, all
captured 2026-08-19 (not March, April or August 2026), and none for an earlier
month. The absence of the FS300A series from the
2023 and 2024 upload folders, which are otherwise well captured (635 and 190
URLs), suggests MDHS did not post it then.

**What did turn up**: MDHS's *Monthly Statistical Report* (MSR), a separate
agency-wide report. Captures exist for 2016 to 2017 (old `/media/` paths and
the 2014 to 2016 `/statistics/mdhs-monthly-statistical-reports/` pages),
February 2019 to July 2022 (`Feb19.MSR_.pdf` … `JULY22.MSR_.pdf`), and
October 2022 to January 2023 (`October-Monthly-Statistics.pdf`,
`November-Monthly-Statistics.pdf`, `december-Monthly-2022.pdf`,
`January-2023_Monthly-Statistics-1.pdf`). None after January 2023. The
January 2023 capture (2023-03-31, 9 pages, released 03/15/2023) is
**statewide only**: SNAP households 199,684, persons 394,077, benefit value
$69,631,768, with no county table anywhere in it. FNA has 199,684
households, 394,066 persons and $66,361,634 for that month, so the MSR adds
nothing the panel lacks. It was inspected in a temporary file and not
archived.

**Not tried**: a public records request to MDHS for FS300A reports from
January 2023 to November 2024.
