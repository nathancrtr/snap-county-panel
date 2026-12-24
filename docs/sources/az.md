# Arizona (az) — source verification

Checked 2026-10-02 (UTC). Agency: Arizona Department of Economic Security (DES),
Division of Benefits and Medical Eligibility (DBME), Family Assistance Administration.
Publication: the monthly "Family Assistance Administration Statistical Bulletin" PDF.

## In brief

Arizona (47 bulletins, 2023-01 to 2026-11: 44 imported 2026-10-13, September 2026 on
2026-10-25, the first from DES's new address, `files/document-center/DBME-...`, which
`url_for_import` maps by the upper-case prefix, October 2026 on 2026-12-03 and November 2026 on 2026-12-22) runs above
FNA on persons in every month, and on households in every month but March 2026 (FNA's
outlier, below): a steady 2.2 to 3.3% on persons and households to August 2025, then
diverging, to 12.0% above on persons by June 2026, 15.9% in July, 9.8% in August and 8.1% in
September, FNA's latest month (its preliminary and initial months are August and September).
Both series bottom in April 2026 and rise: DES persons by 19.0% to November (435,196 to
518,035; 15.1% to September) and FNA's by 15.7% to September (400,641 to 463,403). FNA's March 2026 households
figure is its own outlier. The decline from July 2025 to September 2026 is 44.9% on DES's
count and 47.5% on FNA's; which series a reader uses matters most here. Cause unconfirmed. Persons equal
adults plus children in every row; benefits run 0.4 to 1.7% above FNA.

**Gila County** (recorded 2026-12-24, from the meaning read of 2026-12-22,
`docs/validation/meaning-read.md`; each row read again in its bulletin). The bulletins print
three stretches for Gila that stand apart from the months on either side. The panel keeps
them as printed. Gila's adults and children carry `unexplained_spike` in August 2024 and
May 2026 (decided 2026-12-24; `parse/az.py` `SPIKE_CELLS`, which names the four figures, so a
bulletin printing others stops the parse). Its persons, households, and dollars of those
months carry no flag, and neither does anything of August or September 2025. On the page
the event is Gila's and not the state's, because a jump or dip that one county alone carries
stays with that county (`site/pages.py` `ONE_ROWS_OWN`, decided 2026-12-24). Gila's page marks
the two months, the state's notes list them with Gila named, and Arizona's own page gives its
changes for adults and children in those months as in any other. Gila holds 1.2 to 1.3
percent of the state's adults in the months on either side, and the state's adults run
557,569, 556,245, 553,243 around August 2024 and 266,348, 273,490, 279,858 around May 2026.

- August 2024: 7,108 adults and 3,193 children, between 6,486 and 4,032 in July and 6,465
  and 3,997 in September. Persons (10,518, 10,301, 10,462) and households (5,379, 5,288,
  5,350) stay level, and dollars dip 7 percent ($1,891,944, $1,754,952, $1,888,664).
- May 2026: 4,120 adults and 1,550 children, between 3,518 and 1,985 in April and 3,533 and
  2,034 in June, with persons 5,503, 5,670, 5,567 and dollars $946,292, $878,173, $949,926.
- August and September 2025: persons run 10,311 in July, then 9,445, 10,985 and 8,717 in
  October. The state falls 1.3, 4.7 and 9.3 percent in those three steps, and no other
  county rises in September. Children run 3,901, 3,130, 3,626 and 3,157, and adults 6,410,
  6,315, 7,359 and 5,560.

Children are 31.0 and 27.3 percent of Gila's persons in August 2024 and May 2026 and 36 to
38 percent in the months beside them. Those are the two largest one-month departures in any
county's share of children in the 47 months, 7.3 and 9.0 points from the mean of the months
either side; the next largest outside Gila and Greenlee (a county of 359 to 852 persons) is
2.7 points. Gila's September 2025 persons, 21 percent above the mean of August and October,
are the largest such departure of any county. In each row adults plus children equal
persons, so nothing printed in the bulletin contradicts these figures, and the bulletins
give no reason for them. What happened is not known. In August 2024 and May 2026 about 600
more recipients appear as adults and about 450 to 850 fewer as children than in the months
beside them, which is what a month of children classed as adults would look like, but the
dollars dip in the same months, which a mislabeled column alone would not cause. A reader comparing Gila's adults
or children across months should leave those two months out, and should not read Gila's
August or September 2025 as its first change from the July 2025 baseline.

## 1. Index and file URLs

- Index: DES Documents Center, Reports tab, keyword search `"Statistical Bulletin"`:
  `https://des.az.gov/documents-center?qt-content-tab=1&combine=%22Statistical+Bulletin%22&page=0,N`
  (N = 0, 1, 2, …; 10 rows per page; 44 bulletins on 5 pages on 2026-10-02). Each row
  gives the bulletin name, the PDF link and a "posted" date. The older address
  `https://des.az.gov/reports` redirects to this Documents Center.
  `https://des.az.gov/services/basic-needs/food-assistance/nutrition-assistance-statistics`
  (the first address tried) does not exist; it falls through to site search.
- File URL pattern (all under `https://des.az.gov/sites/default/files/dl/`):
  - Jan 2023 to Dec 2025: `dbme-statistical_bulletin-MM-YYYY.pdf`, zero-padded month
    (`dbme-statistical_bulletin-07-2025.pdf` = July 2025, posted 08/25/2025).
  - Jan to May 2026: `dbme-statistical_bulletin-M-2026.pdf`, no zero padding
    (`-1-2026` … `-5-2026`; the padded form returns an HTML page, not a PDF).
  - Jun 2026 onward: `dbme-StatisticalBulletin-M-2026.pdf` (camel case, no underscore):
    `dbme-StatisticalBulletin-8-2026.pdf` = August 2026, posted 09/21/2026, the most
    recent on 2026-10-02.
  Links in the listing carry a cache-buster `?time=…` that can be dropped.
  Discovery should come from the listing, not from the pattern, because the naming has
  changed twice in nine months.

## 2. Format

PDF, 8 or 9 pages, one bulletin per month. No Excel, CSV or dashboard found. The text
layer is glyph-by-glyph (pdf.js returned one item per character), so a text extractor
needs a small intra-word tolerance; pdfplumber `extract_text` defaults should be
checked on a downloaded copy (see 7).

## 3. Geography

15 counties, grouped into four DES regions on the county page: Maricopa (Maricopa only);
Northern (Apache, Coconino, Mohave, Navajo); Central (Gila, La Paz, Pinal, Yavapai,
Yuma); Southern (Cochise, Graham, Greenlee, Pima, Santa Cruz). Each region has a
"Total" row and the page ends with "GrandTotal". County names print without internal
spaces in the text layer ("LaPaz", "SantaCruz").

## 4. Measures (SNAP county detail page)

Header text verbatim (July 2025 bulletin, page 6): "July2025SNAPDetail" /
"Households Persons Adults Children TotalIssuance Issuance/ Issuance/" / "Household
Person" (the last two are "Average Issuance / Household" and "Average Issuance / Person"
split across two lines). Units: households (cases), persons, adults, children (counts);
total issuance (US dollars); average issuance per household and per person (dollars).
The statewide "SNAP Summary" page (page 3) adds month-over-month and year-over-year
changes, and from 2026 a "SNAP Timeliness" block (dispositions, timely dispositions,
timeliness %, expedited dispositions, timely expedited, expedited timeliness %; August
2026: 51,576 dispositions, 69.7% timely, 93.7% expedited timely). That block is state
level only. The SNAP Summary page's footnote says P-EBT and S-EBT (Summer EBT) benefits
"are not SNAP benefits and are excluded", and that "P-EBT/S-EBT families also receiving
SNAP are included in families, persons, and children, but benefits issued are excluded."
A family is counted because it receives SNAP; the footnote does not say a family with
Summer EBT and no SNAP is counted. From June 2024 the same page prints each month's S-EBT
dollars, families and children; before that the footnote names P-EBT only.

Checks: July 2025 GrandTotal 455,652 households, 908,989 persons, 534,918 adults,
374,071 children, $162,481,089 issuance (matches Overstreet's 908,989, `overstreet2026`). August 2026
GrandTotal 253,764 households, 492,065 persons, 290,771 adults, 201,294 children,
$82,948,889.

## 5. Months available

- Earliest in the Documents Center: January 2023 (`dbme-statistical_bulletin-01-2023.pdf`,
  posted 02/28/2023). Web search surfaces a December 2019 bulletin URL of the same
  pattern, but that URL now returns an HTML page, not a PDF; nothing before 2023 is
  confirmed retrievable.
  Rechecked 2026-12-04: the Wayback Machine's copy of the Documents Center from
  2025-10-16 offers Statistical Bulletin years from 2006 to 2025, and its copy from
  2026-10-22 offers only 2023 to 2026. The Wayback Machine holds the bulletins from May
  2015 to December 2022 as PDFs, 92 months; none is archived here.
- Latest: August 2026 (posted 09/21/2026). July 2025 exists. All months Jan 2026 to Aug
  2026 exist. Publication lag is roughly 3 to 7 weeks after month end.

## 6. Hazards

- Fetch blocked. `des.az.gov` is behind Cloudflare's JS challenge: every curl request
  (project agent, browser agent, full browser header set) and WebFetch returned 403
  "Just a moment…" for both HTML and PDF URLs. A real Chrome session loads the pages and
  PDFs. The Wayback Machine has no captures of the index or the July 2025 and June 2026
  PDFs (availability API checked 2026-10-02). Archiving needs a browser-driven fetch
  (Playwright with a persistent profile, or a manual download), not httpx.
  Rechecked 2026-12-04: the Wayback Machine held the July 2025 bulletin from
  2025-10-19, the same bytes as the archived copy, and the June 2026 one from
  2026-09-11 under its `?time=` address. It holds 39 of the 46 archived months.
  October and November 2025, May 2026 and July to October 2026 have no capture, so
  each new bulletin still needs a browser-driven fetch.
- File naming changed in Jan 2026 (padding dropped) and Jun 2026 (camel case).
- Page layout changed: the county detail sat on page 6 in July 2025 (after a "rolling
  10 year view" chart) and on page 5 in August 2026 ("rolling 5 year view"). Locate the
  page by the "SNAPDetail" heading, not by page number.
- The 2026 bulletins add the SNAP Timeliness block; the TANF pages at the end vary in
  count (9 pages in July 2025, 8 in August 2026).
- The July 2025 PDF's HTTP Last-Modified (15 Sep 2025) is three weeks after its posted
  date (08/25/2025), so files are sometimes re-uploaded after posting; the bytes may
  differ from a first-day download.
- No revision log. Whether earlier months are restated in later bulletins is unknown;
  each bulletin reports one month plus a chart, so only the vintage archive can tell.
- The "Issuance" excludes P-EBT and S-EBT dollars; S-EBT families are in the counts only
  when they also receive SNAP (footnote, section 4). No cell
  suppression seen (smallest county, Greenlee, prints 203 households in August 2026).

## 7. Retrieval and structure check

curl could not retrieve any file (403 at every URL). Confirmed retrievable in Chrome and
read with pdf.js inside the page: July 2025 bulletin 629,597 bytes
(Last-Modified Mon, 15 Sep 2025 23:46:20 GMT, nine pages: cover; TANF Summary; SNAP
Summary; Medical Summary; Tuberculosis Control; SNAP Cases rolling view + county detail;
TANF Cases; two TANF diversion pages); August 2026 bulletin 490,497 bytes, eight pages,
county detail on page 5. The county page holds a line chart (its tick labels and
rotated axis label "Cases" leak into the text layer as stray tokens) and then one table:
a header line "Households Persons Adults Children TotalIssuance Issuance/ Issuance/", a
second header line "Household Person", then rows of the form `Region County h p a c $i
$avg_h $avg_p` where the region label appears only on the first county of its group
("Region Maricopa 234,052 474,490 …", then "Northern Apache 10,374 21,662 13,370 8,292
$3,955,476 $381.29 $182.60", "Coconino 8,303 …"), a "Total …" row per region and a
final "GrandTotal 455,652 908,989 534,918 374,071 $162,481,089 $356.59 $178.75". No
pdfplumber run was possible because no copy reached disk; the parser's fixture must come
from a browser download.

## Parser brief

1. Discover months from the Documents Center listing (paged, `combine="Statistical
   Bulletin"`); parse the name ("Statistical Bulletin August 2026") for the month and take
   the href as-is. Do not synthesize URLs.
2. Fetch with a real browser (Playwright, persistent context) because of Cloudflare;
   archive bytes and the listing HTML.
3. Find the county page by regex `SNAP ?Detail` on page text; raise if absent or if more
   than one page matches.
4. Expect exactly 15 county rows, 4 region "Total" rows and 1 "GrandTotal"; strip the
   leading region word (Maricopa/Northern/Central/Southern) when present; map
   "LaPaz" → La Paz and "SantaCruz" → Santa Cruz.
5. Measures: households, persons, adults, children, benefits_usd; drop the two average
   columns (derivable). Check persons = adults + children and GrandTotal = sum of counties
   per column; raise on mismatch.
6. Set pdfplumber `x_tolerance` low (text is per glyph) or use `extract_words` with
   `keep_blank_chars`; verify on the July 2025 file first (persons 908,989).
7. Reconcile persons against FNA Arizona; statewide SNAP Summary page gives the same
   totals and can be a second internal check.

## Pipeline notes (2026-10-13)

Modules: `fetch/az.py` (no network: import rules only), `parse/az.py`,
`crosswalk/az.py`, `commands/az.py`; tests in `tests/test_az.py`.

**Browser probe, 2026-10-13.** From a Linux container with headless
Chromium (Playwright): the Documents Center listing loads and lists the
bulletins with their `/sites/default/files/dl/` hrefs, but every PDF route
returns Cloudflare's "Just a moment" page: `context.request`, a `fetch()`
run inside the loaded page, and direct navigation (no download event, 403,
`text/html`). A persistent real-browser profile was not tried. So the
bulletins come from a person's browser: download into `data/import/az/`
and run `snap-panel import az`, which archives each file against
`https://des.az.gov/sites/default/files/dl/<name>` (the download name is
the URL's last segment, §1), agent `import`, status 0, and refuses any name
not in the three known shapes.

**Import, 2026-10-13.** The 44 bulletins (January 2023 to August 2026)
were downloaded in a browser from the Documents Center and archived with
`snap-panel import az` under `data/raw/az/2026-10-13/`, each logged against
`https://des.az.gov/sites/default/files/dl/<name>`, agent `import`, status
0; 25 MB. Three name shapes (§1), all accepted.

**Parser, verified against all 44.** pdfplumber's default word grouping
reads the text layer cleanly: "La Paz", "Santa Cruz", "Grand Total" and
"July 2025 SNAP Detail" come out as words with spaces, so §2's glyph worry
did not materialise (the pdf.js reading was per character; pdfplumber's is
not). The county page is found by the heading, not the page number: page 6
in the nine-page bulletins to 2025, page 5 in the eight-page ones from 2026.
One surprise: the Maricopa row begins with the word "Region", the table's
column header printed on the same line because the header spans two lines;
it is read as the Maricopa group label. Persons equal adults plus children
in every county and month; every region Total is the sum of its counties;
Grand Total is the county sum in every month (`component_mismatch` never
set). Fixtures: the July 2025 and August 2026 bulletins under
`tests/fixtures/az/`, values asserted by eye.

**Coverage.** 2023-01 to 2026-08, 44 months, no gaps. 15 counties
(`az:<fips>`) and `az:state` (Grand Total, `state_total`). Measures
`households`, `persons`, `persons_adults`, `persons_children`,
`benefits_usd` (Total Issuance; P-EBT and Summer EBT dollars excluded by
DES's footnote, which counts those families only when they also receive SNAP).
No other flags.

**Reconciliation against FNA** (`build`, 2023-01 to 2026-06; July 2026
added below from FNA's vintage of 2026-10-23; August 2026 `fns_missing`).
DES runs above FNA in every month. From
January 2023 to August 2025 the ratio is steady: persons 1.022 to 1.033,
households 1.022 to 1.033 (July 2025: 908,989 persons against FNA 882,419,
1.030; 455,652 households against 443,106, 1.028). Then the two series
diverge. September and October 2025 narrow to 1.014; from December 2025
the DES figure is further and further above FNA: persons 1.043 (December),
1.081 (February 2026), 1.103 (May), 1.120 (June 2026, 471,871 against
421,147). In plainer terms: both series bottom in April 2026 and rise to
July 2026, DES persons from 435,196 to 502,673 (plus 15.5%) and FNA's from
400,641 to 433,841 (plus 8.3%, on its preliminary June and initial July),
so the two agree on a rebound and disagree on its size. March
2026 households show 0.941, but that is FNA's figure jumping (255,263
between 241,458 in February and 221,107 in April) while DES's 240,252 sits
in line with its neighbors. So the decline since July 2025 is 48.1% in
persons on DES's count to June 2026 and 52.3% on FNA's, and the gap is
still widening at the last FNA month. July 2026 widens it again: persons
1.159 (502,673 against 433,841) and households 1.114 (257,920 against
231,538), benefits 1.016; the decline from July 2025 to July 2026 is 44.7%
on DES's count and 50.8% on FNA's. Which series a reader
uses matters here more than in any other state; the cause is unconfirmed.
By county, DES persons fall 33.7% (Apache) to 48.1% (Greenlee) from July
2025 to August 2026, Maricopa 47.9%: the same roughly uniform pattern the
PoliMetrics Arizona analysis reported (`overstreet2026` in `docs/literature.md`, which gives
his range as 38 to 50 percent in all fifteen counties; the range here runs to August 2026),
which is the project's starting observation.
Benefits are 0.4 to 1.7% above FNA, rising through 2026, with FNA-side
dips in August and September 2023 (ratio 1.17, 1.05) and May and June 2024
(1.05, 1.06), as in Florida and Indiana.

**Open questions.** Why DES and FNA diverge from late 2025, and whether
the DES count includes a population FNA's does not. Summer EBT does not
explain it. The footnote counts only S-EBT families "also receiving SNAP",
who are SNAP households in FNA's count too, and the bulletins' own S-EBT line
prints 0 families in each of January to May 2026, when DES persons ran 4.5 to
10.3% above FNA. The summers of 2024 and 2025 (250,695 and 51,074 S-EBT
families in July) left the ratio at 1.031 and 1.030. A state-funded group is
a guess with no source behind it. From September 2025 to July 2026 DES persons
rise from 1.4% to 15.9% above FNA's while DES benefits stay 0.8 to 1.7% above;
the difference in persons grew by 57,068 and the difference in dollars by
$119,673. Either DES counts people with little or no SNAP benefit that FNA
does not, or FNA's person count is low while its dollars are complete; neither
file says which. What FNA's
March 2026 households figure is. The statewide SNAP Summary page (§4) is not
parsed; it would give a second internal check and, from 2026, the
timeliness block.

**Each new month.** Download the new bulletin from the Documents Center
listing (§1) keeping DES's file name, drop it in `data/import/az/`, run
`snap-panel import az`, then `snap-panel parse az` and `build`. A
re-uploaded bulletin (§6: the July 2025 file was re-uploaded three weeks
after posting) archives as a new vintage under the same name.
