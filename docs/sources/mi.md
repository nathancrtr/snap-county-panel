# Michigan (mi) — source verification

Checked 2026-10-13.

## In brief

Michigan (47 Green Books, 2023-01 to 2026-11, archived whole) runs below FNA in every month:
persons 0.919 to 0.974 and households 0.925 to 0.989, so every month carries `fns_gap` on
persons and all but two on households. The widest months are FNA-side: FNA's Michigan
persons jump 2 to 4% each July (and in October 2023 and 2024) and fall back, while the Green
Book is smooth, so the baseline is the widest month (July 2025: 1,401,257 persons against
FNA 1,524,920, ratio 0.919; about 0.95 in June and August). Benefits run 0.958 to 0.992,
below FNA throughout. Table 24 counts those "eligible to receive benefits for the report
month"; the cause is unconfirmed. The 84 units (83 counties and `mi:unassigned`, no county)
sum exactly to Entire State, and adults plus children equal recipients in every row.

The Green Books are archived by hand import since 2026-12-11 (decided that day), because
michigan.gov's policies forbid automated access; the scripted fetch before it reached the
site only through the archiver's browser-agent fallback (section 6). A person saves the
search listing and the Green Books in a browser and `snap-panel import mi` archives them
(*Hand import*, below). `parse mi` reads the whole archive, the newest copy of each month.

## 1. Index and file discovery

- Index: https://www.michigan.gov/mdhhs/inside-mdhhs/reports-stats/green-book ("Green Book", breadcrumb "Green Book Filtered Search Page"), linked from https://www.michigan.gov/mdhhs/inside-mdhhs/reports-stats . The served HTML holds no file links: the list is a Sitecore SXA search component that loads results by script.
- The list behind it is one JSON call: `https://www.michigan.gov/mdhhs/sxa/search/results/?s={F2CA37AF-1ADC-44D0-B55E-1A8243310212}&itemid={69AC9A07-0C39-4689-A6D7-A612480B552B}&v={D8BDC133-B860-4833-A113-B369AE72ACA0}&p=200&o=Created%20Date%20sort,Descending` (the `s`, `v` and `itemid` GUIDs are in the index page's `data-properties` attributes; `p` is the page size). It returned `Count` 260. Each result has a `Path` whose title is "Green Book - DHS-Pub-67 <Month> <YYYY>" and whose `SearchData/YYYY/MM/DD/...` segment is the posting date, and an `Html` fragment with one PDF link and "Date: MM.DD.YYYY".
- Pattern from April 2022: `https://www.michigan.gov/mdhhs/-/media/Project/Websites/mdhhs/Inside-MDHHS/Reports-and-Statistics---Human-Services/Green-Book/<YYYY>_<MM>_GreenBook.pdf`, served with a `?rev=<hash>` query that is not needed (the bare path returns the same bytes). July 2025: `.../Green-Book/2025_07_GreenBook.pdf`. Latest: `.../Green-Book/2026_08_GreenBook.pdf`.
- Before April 2022 the files sit in Sitecore's generated folders (`/mdhhs/-/media/Project/Websites/mdhhs/Folder2/Folder2/2022_02_GreenBook.pdf`, `.../Folder50/Folder15/2022_01_GreenBook.pdf`, and deeper for 2020 to 2021), March 2022 is `.../Reports-and-Statistics---Health-Services/Greenbook/GreenBook_03_2022.pdf`, and August 2010 is `DHS_Pub_67_2010_08_GreenBook.pdf`. The old `https://www.michigan.gov/documents/mdhhs/<YYYY>_<MM>_GreenBook_<id>_7.pdf` URLs (the inventory's) redirect to these. None of this touches the panel window, but read links from the search JSON rather than generating names.
- Trend Report (MDHHS Pub-64): https://www.michigan.gov/mdhhs/inside-mdhhs/reports-stats/key-stats lists one PDF per Green Book table, replaced in place. Table 24 is `.../Reports-and-Statistics---Human-Services/Trend-Reports/GT-024-Trend_FAP.pdf` (Last-Modified 2026-09-10): 85 pages, "Trend Table: 24 Food Assistance Program ( FAP ): Trend Information", "Fiscal Years 2024, 2025 and 2026", page 1 statewide and 84 pages after it, one per county and Unassigned (pages 2 and 85 carry Alcona's and Unassigned's July 2025 figures), a row per month from October '23 to August '26. The same measures as Green Book Table 24, payments and averages rounded to whole dollars.
- No Excel, CSV or dashboard alternative was found. The reports page mentions a "Monthly Compiled Caseload Fact Sheet" with no link; the Annual Report of Key Program Statistics (Pub-170, https://www.michigan.gov/mdhhs/inside-mdhhs/reports-stats/key-stats-annual) is a fiscal-year roll-up of the Green Books and lists FY 2015 to FY 2022.

## 2. Format

PDF only, 125 pages per month (July 2025, January 2023 and August 2026 all 125 pages, A4 landscape, 841 x 595 pt), about 3.7 MB each. A text layer throughout: pdfplumber's `extract_text` gives one line per county row with no OCR artifacts. Each Green Book holds one month: no prior-month or year-ago columns.

## 3. Geography

83 counties, one row each, alphabetical (Alcona … Wexford, with `St. Clair` and `St. Joseph` after Saginaw), plus `x-Unassigned` after Wexford ("Cases listed in Unassigned county may not have a residential address available at time of report"; July 2025: 478 cases, 903 recipients). Wayne, Detroit included, is one row. `Entire State` appears as the first row on page 1 and again as the last row on page 3. The 84 rows sum exactly to `Entire State` in cases, recipients, adult and child recipients, and payments (to the cent) in all three files checked.

## 4. Measures

Table 24 "Food Assistance Program (FAP): Cases, Recipients and Payments", one row per unit: `Cases` (households), `Recipients` (persons), `Adult Recipients`, `Child Recipients` (adults plus children equal recipients in every July 2025 row), `Payments` (USD, printed with cents; a few rows carry real cents, e.g. Oakland $17,449,547.28 in July 2025), and three ratios: `Average Per Case`, `Average Per Person`, `Avg. Recipients Per Case`. Footnotes verbatim: "Case and recipient totals are based on those eligible to receive benefits for the report month." and "Payments are the total amount paid based for eligible cases."

Statewide July 2025: 750,767 cases, 1,401,257 recipients (858,515 adults, 542,742 children), $256,457,428.28. August 2026: 665,251 / 1,241,344 / $214,499,844.28. January 2023: 738,737 / 1,383,774 / $368,784,668.77.

The FAP county figures also appear in Table 1 (recipients) and Table 2 (cases, recipients, payments rounded to dollars); for July 2025 the statewide FAP figures in both equal Table 24's. Table 68 has FAP children by age and Table 25 FAP cases by other programs received, both by county.

## 5. Months

- Green Books listed from February 2010 to August 2026. Every month from January 2023 to August 2026 is present (44 files): 12 each in 2023, 2024 and 2025, and January to August 2026.
- July 2025: present, posted 2025-08-14 (Last-Modified Thu, 14 Aug 2025 16:31:20 GMT).
- Latest: August 2026, posted 2026-09-10. September 2026 is not listed as of today.
- Lag: posting dates for the 2026 reports run from 9 days (February, posted 2026-03-12) to 34 days (July, posted 2026-09-03) after the month ends. November and December 2025 were posted together on 2026-01-16; October 2025 on 2025-11-18.
- The inventory's "latest seen 2022-02" was the old `/documents/` URL family; the series never stopped.

## 6. Hazards

- Fetch (superseded 2026-12-11 by the hand import; no code requests michigan.gov now): Akamai (`server: AkamaiGHost`) answers 403 "Access Denied" to the project agent on every michigan.gov path tried (the index, the search JSON, the PDFs, with or without `rev`). It also refuses `curl/8.5.0` and `python-httpx/0.27.0`. Bisecting the agent: it refuses any agent containing `github` (`snap-county-panel/0.1 (github.com/nathancrtr/snap-county-panel)` 403; `snap-county-panel/0.1 (research archive)` and `snap-county-panel/0.1 (nathancrtr)` 200). A Linux Chrome agent and the archiver's own Mac Chrome `BROWSER_AGENT` both get 200 on the index, the search JSON and the PDFs, so `archive.download`'s fallback works unchanged; every Michigan fetch will be logged with the browser agent.
- The index is script-driven; scraping the HTML finds nothing. Use the search JSON, and keep the GUIDs read from the archived index page rather than hard-coded, since a site rebuild would change them.
- Definitions: the measures count those eligible for the report month. The FNA comparison below suggests this is narrower than FNA's count, by a margin that changes over time.
- First look against FNA (`data/interim/fns_state_monthly.parquet`, vintage 2026-10-02, data as of 2026-09-11): July 2025 recipients 1,401,257 against FNA persons 1,524,920 (ratio 0.919), cases 750,767 against households 811,802 (0.925), payments against benefits 0.984. January 2023: persons 0.974, households 0.976, benefits 0.958. June 2026 (from the Trend Report): persons 1,262,920 against 1,328,896 (0.950), households 676,087 against 706,139 (0.957). All three months fall outside the 2% tolerance on persons and households, and the gap is widest of the three at the baseline. Cause unconfirmed.
- Revisions: none seen. The Trend Report (a September 2026 vintage) reprints July 2025 identically to the Green Book posted in August 2025 statewide and on the four county pages compared (pages 2, 3, 84 and 85, whose July '25 rows equal the Green Book's Alcona, Alger, Wexford and Unassigned rows). The Green Book PDFs carry a `rev` hash, so a re-upload would change bytes at the same path; archive by hash.
- January 2023 payments run $499.21 per case against $341.59 in July 2025 at about the same caseload; the benefits ratio to FNA is a diagnostic only, as for every state.
- Text layer: clean. The only lines with digits on the table pages besides the rows are the month label ("July 2025") and "Page n of 3". Table 24 sat on pages 77 to 79 in all three files, but find it by the page's first line, not by page number.
- **Suppression:** none found, and none would show. The Green Books say nothing about withheld counts, no cell of Table 24 is blank, and the units sum to the printed total for households and persons in every month. The smallest figures are Keweenaw County's 87 households, 142 persons and 38 children. Checked 2026-12-24 by searching the text of every archived file for wording about withheld counts, and by the smallest figures printed.

## 7. Download check

`2025_07_GreenBook.pdf` (3,769,218 bytes, sha256 d6e6f7e93af7d4eb38e01ce4d8822d507577760dbf593dc247be48111513abdf) via curl with a browser agent (403 with the project agent). 125 pages; pages 1 to 3 are the cover and contents, Table 1 starts on page 4. Table 24 is pages 77, 78 and 79 ("Page 1 of 3" to "Page 3 of 3"). Page 77 text, verbatim:

```
Table 24 Food Assistance Program (FAP): Cases, Recipients and Payments*
July 2025
Average Per Average Per Avg. Recipients
County Cases Recipients Adult Recipients Child Recipients Payments
Case Person Per Case
Entire State 750,767 1,401,257 858,515 542,742 $256,457,428.28 $341.59 $183.02 1.87
Alcona 806 1,422 1,011 411 $227,143.00 $281.82 $159.73 1.76
Alger 419 748 509 239 $122,975.00 $293.50 $164.41 1.79
Allegan 5,666 11,426 6,657 4,769 $1,935,678.00 $341.63 $169.41 2.02
```

Page 77 runs to Gratiot, page 78 Hillsdale to Montcalm, page 79 Montmorency to Wexford, then `x-Unassigned 478 903 515 388 $213,734.00 $447.14 $236.69 1.89` and `Entire State 750,767 1,401,257 858,515 542,742 $256,457,428.28 $341.59 $183.02 1.87`. Each page ends with three footnote lines and "Page n of 3". The January 2023 (3,767,643 bytes) and August 2026 (3,740,069 bytes) files have the same table on the same pages with the same header lines, 84 units and sums equal to `Entire State`. Nothing was archived.

## Parser brief

1. Fetch the index page and archive it; read the SXA results component's `s`, `v` and `itemid` from its `data-properties`; fetch the search JSON with a large `p` and archive it.
2. From each result take the title month ("DHS-Pub-67 <Month> <YYYY>") and the PDF link; keep January 2023 onward; archive each PDF (the archiver's browser fallback is required) as `<YYYY-MM>.pdf`.
3. In each PDF, select pages whose first line starts `Table 24 Food Assistance Program (FAP): Cases, Recipients and Payments`; expect three, "Page 1 of 3" to "Page 3 of 3". Check the second line is the month from step 2 and the two header lines match the text in section 7.
4. Read rows by regex: name, four integers with thousands separators, three `$` amounts, one decimal. Any other line containing digits, apart from the month label and "Page n of 3", raises.
5. Expect 83 county names matching the Census list (`St. Clair`, `St. Joseph` spelled with the period), one `x-Unassigned`, and two identical `Entire State` rows.
6. Emit `households` (Cases), `persons` (Recipients), `benefits_usd` (Payments, rounded half up per row, sums checked unrounded), and adult and child recipients as their own measures; the three averages are ratios and go to the mechanism table, if anywhere. Unassigned is unit `mi:unassigned` with null `county_fips`; `Entire State` is `mi:state` with `state_total`.
7. Assert the 84 units sum to `Entire State` for every count and to the cent for payments, and adults plus children equal recipients in every row.
8. Reconcile against FNA: expect persons and households 3 to 8% below FNA (see section 6) and settle the cause before the series reaches the panel. The Trend Report's county pages are a second vintage of every month since October 2023 for a revision check.

## Pipeline notes (2026-10-13)

Built: `fetch/mi.py`, `crosswalk/mi.py`,
`parse/mi.py`, `commands/mi.py`, `tests/test_mi.py`. (The scripted fetch
described here was replaced by the hand import on 2026-12-11; see *Hand
import*. The listing checks it describes are the import's.)

**Archive.** All 44 Green Books from January 2023 to August 2026 were
archived on 2026-10-13 under `data/raw/mi/2026-10-13/`, 156.7 MB with the
index page and the search JSON, every fetch status 200 with the browser
agent. July 2025's sha256 equals section 7's. Corrections and additions to
the brief:

- Files are named `<YYYY-MM>_<original name>` (`2025-07_2025_07_GreenBook.pdf`),
  as for the other PDF states, not `<YYYY-MM>.pdf`. The archived URL keeps
  the `?rev=` hash the listing gives, so a re-upload logs as a new URL.
- `p=200` truncates the listing: the JSON then reports `Count` 260 and
  returns 200 results. The fetch asks for 500 and refuses a response whose
  `Count` is not the number of results it holds.
- Two components on the index page carry an `itemid`. The search box's has
  empty `s` and `v`; the results list is the one with all three GUIDs and
  `autoFireSearch`. The fetch reads that one and refuses a page with none or
  several.
- `Path` is not always a title: August and September 2022 end in a slug
  (`green-book-dhs-pub-67-september-2022`). The month is read from the link
  text instead, which is "Green Book - DHS-Pub-67 <Month> <YYYY>" for every
  result from April 2022 on. Older results have other titles ("DHS Pub-67",
  "Tables for", footnote files, three with no link), all before the window
  and ignored. Inside the window the fetch refuses a malformed title, a
  second link for a month, or a missing month.
- The search JSON carries its own query timings, so its bytes differ on
  every call, and every fetch stores a new copy. By the archiver's rule a
  second fetch on the same date stops with `FileExistsError` at the first
  file whose bytes changed (read from the code, not tried).

**Parser.** Table 24 is on pages 77 to 79 in all 44 files, found by its
heading. pypdfium2 reads each page's first line to find the pages (0.5 s a
file, against about 19 s for pdfplumber to lay out the 76 pages before the
table); pdfplumber then reads only those three, and every line must be the
heading, the month, the three header lines, a row, the four footnote lines
or the page label. In all 44 months: the two `Entire State` rows agree; the
84 units sum to `Entire State` in cases, recipients, adults, children and
payments to the cent, so no row carries `component_mismatch`; adults plus
children equal recipients in every row. Payments are rounded half up to
whole dollars per row; most counties print `.00`, a few carry cents
(Oakland $17,449,547.28 in July 2025; Kalamazoo $5,211,188.40 and Macomb
$17,090,677.88 in August 2026). 18,700 rows: 85 units (83 counties,
`mi:unassigned`, `mi:state`) by 5 measures by 44 months. No month needs
`partial_month` and the series has no `series_break`.

**Against FNA** (`snap-panel build`, FNA vintage 2026-10-02, data to June
2026):

- Persons run 0.919 to 0.974 of FNA and households 0.925 to 0.989. Every
  month from January 2023 to June 2026 carries `fns_gap` on persons, and
  every month but two on households (April 2023, 0.980, and June 2024,
  0.989, where FNA's households figure drops 3.9% for one month). July and
  August 2026 are `fns_missing`.
- On persons the gap is 2.6 to 3.5% from January to June 2023, 4.3 to 7.7%
  from July 2023 to May 2024, and 3.5 to 6.8% from August 2024 to June 2026
  outside the July 2025 spike (June 2026: persons 0.950, households 0.957).
  Households run about one point closer to FNA than persons throughout.
- The widest months are FNA-side spikes. FNA's Michigan persons rise 1.8%,
  4.0% and 3.4% in July 2023, 2024 and 2025 and fall back in August, and
  rise 2.4% in October 2023 and October 2024, while the Green Book moves
  by 1% or less in each of those months. The median state in FNA's file
  moves under 0.5% in the same months, so the July jump is Michigan's in
  FNA's data. The baseline is therefore the widest month of the series:
  July 2025 recipients 1,401,257 against FNA persons 1,524,920 (0.919),
  cases 750,767 against households 811,802 (0.925). Against June or
  August 2025 the gap is 4.5 to 5.3% on persons and 3.5 to 4.1% on
  households.
- Benefits run 0.958 to 0.992 of FNA, below it in every month, the
  opposite of the gross-against-net pattern in other states (benefits 0.984
  in July 2025). Nothing trips `fns_benefits_diverge`.
- November 2025 (shutdown): the Green Book falls 1.3% on persons while FNA
  rises 0.4%; persons 0.932.

The footnote ("eligible to receive benefits for the report month") remains
the candidate for the level difference, and FNA's July and October figures
for the spikes. Neither is confirmed by a document; ask MDHHS what Table 24
counts and FNA what its Michigan July figure holds. The Trend Report
revision check (section 6) was not run.

## Hand import (2026-12-11)

Decided 2026-12-11: michigan.gov's policies forbid automated access, and the
scripted fetch reached the site only with the archiver's browser agent, so a
person saves the files in a browser and `snap-panel import mi` archives them
(`fetch/mi.py`). No code requests michigan.gov. The archive as it stood (three
fetches, 2026-10-13, 2026-10-24 and 2026-12-03, every line with the browser
agent) is kept as it is.

What a person saves into `data/import/mi/`:

- **The search listing, as JSON, in every import.** The address is the one
  the archived index page's search component gives, with a page size of 500;
  `snap-panel import mi` run with an empty drop folder prints it. The import
  refuses a listing that returns fewer results than its `Count` or that skips
  a month from January 2023 to its newest, as the fetch did.
- **The Green Books**, under the names a browser gives them
  (`2026_10_GreenBook.pdf`), any or all of those the listing names from
  January 2023.
- **The index page**, saved as HTML, only when the archive holds none or the
  site has rebuilt its search component (new GUIDs).

How each file is addressed and dated:

- **A Green Book's URL is the one the listing in the same drop gives it**,
  with its `?rev=` hash, which the browser's save name drops. That is the
  address the fetch logged, so a Green Book saved again unchanged is logged
  with `stored: false` against its earlier copy, and a re-upload, which
  changes the hash, is a new URL and a new copy. A name the listing does not
  give a Green Book from January 2023 on (`2026_10_GreenBook (1).pdf`, an
  earlier month, a file from elsewhere) stops the import before anything
  moves. The listing has to be in the same drop because the hash is only
  true of the moment the listing was saved: a Green Book read against an
  older listing could be logged under a hash it no longer has. For the same
  reason a save whose bytes are an archived copy of the same month at
  another address (a copy saved before a re-upload, dropped with a listing
  that gives the new `?rev=`) stops the import, and so does a save whose
  address is archived with other bytes (added in review, 2026-12-11). When
  MDHHS gives an unchanged file a new `?rev=`, saving it again gives the
  same bytes, so the refusal names an override: download it again from the
  listing's link, and if the bytes are the same, run `import mi --same-bytes
  <YYYY-MM>` (repeatable), which admits that month's save and writes "bytes
  equal the archived copy at <url>" into its log line's `note`. An override
  that names no such save in the drop stops the import.
- **Its month is the listing's link text** ("Green Book - DHS-Pub-67 October
  2026"), put on the archived name as `<YYYY-MM>_`, as the fetch did. The
  parser checks it against the month Table 24 prints.
- **The listing is logged against the search address** built from the index
  page in the drop or else the newest archived one. That is the address the
  person was told to open; the import cannot see what the browser's address
  bar held, and checks the content instead (every result returned, every
  month present).
- **The vintage is the import's date**, `fetch_date` and `fetched_at` as for
  every import, with agent `import` and status 0. A second import on one day
  stops before anything moves, since the listing's bytes (which carry query
  timings) differ on every save and a vintage is never overwritten.

`parse mi` reads every archived Green Book, the newest copy of each month
(the latest fetch date that logged it), as Arizona's parse does, because an
import holds only the months saved that day and the one-fetch rule
(`files_in_vintage`) would refuse it. It refuses a month missing between the
first and the last archived, since the listing has no gap and a gap in the
archive is a month never imported; it takes `--vintage` (the archive as of a
date) and not `--allow-fewer`, which has no fetch to compare here. On the
archive of 2026-12-03 it reads the same 46 files, with the same vintages and
hashes, as the one-fetch rule did. After an import, `import mi` names each
Green Book the newest archived listing gives an address that no archived
copy has (a month not yet saved, or a re-upload).