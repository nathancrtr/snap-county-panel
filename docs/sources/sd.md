# South Dakota (sd) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US).

South Dakota has published monthly county SNAP counts in two ways. First, as one
PDF per month on the Department of Social Services (DSS) statistics page; the
live site no longer serves these, but the Wayback Machine holds every month from
January 2023 to March 2026. Second, from mid-2026, as a public Power BI dashboard
whose county page runs from July 2021 to September 2026. The dashboard's
report-level export is switched off, but its public query endpoint returns the
county table for any month. Both series have households and persons for all 66
counties.

## In brief

South Dakota (dashboard, 64 months, 2021-07 to 2026-10; 39 Wayback PDFs, 2023-01 to 2026-03,
as the check) takes the Power BI dashboard as its series (decided 2026-10-15, confirmed
2026-12-08). The dashboard counts under one definition from July 2021 on, so no PDF month is
spliced into it, and its statewide persons and households are within 0.4 percent of FNA's in
every month compared. Its inventory
status is `confirmed`, though the report offers no file and no export, because code reaches
the series through the dashboard's query endpoint. Montana's status rests on the same rule,
which `AGENTS.md` states (decided 2026-12-08). The dashboard serves one live
version of the whole series, so each `fetch sd` stores every month again and the panel's
rows carry the date of the latest pull. No past month has been seen to change. The first
three archived pulls (2026-10-15, 2026-10-24, 2026-12-03) span one model refresh, on 2026-11-16,
which added October 2026 and left the 63 earlier months identical in every county and
measure. The pull of 2026-12-23 added November 2026 and changed no earlier month. Whether DSS revises past months is not known. The dashboard runs above FNA in every month but one: households 1.0007 to 1.0035 and persons
1.0008 to 1.0039, so no month carries `fns_gap` (July 2025: 75,056 persons and 37,591
households against FNA 74,956 and 37,543, ratio 1.0013). The PDFs equal FNA persons in 38 of
39 months and households in 37: FNA publishes the PDF's count, and the dashboard's count for the
same month is 0.1 to 0.3% higher statewide and differs by county in both directions
(Pipeline, below); the cause is not documented. December 2025 is FNA-side: FNA repeats November's figures (persons
ratio 0.998). Benefits, from the dashboard's per-case payment measure, run 0.994 to 1.041 of
FNA except July 2021 (0.703, `fns_benefits_diverge`: FNA has $16.2 million against $11.4
million and falls to $10.9 million in August, probably emergency allotments, which the
regular-benefit field excludes) and January 2023 (1.128; FNA is below the PDF by as much, so
FNA-side). October and November 2026 are `fns_missing` (FNA's vintage of 2026-12-22 has
September: persons 1.0016). The PDF's adults and children are carried for its months, flagged
`pdf_series`.

## 1. Index and file discovery

- Landing page: https://dss.sd.gov/keyresources/statistics.aspx ("DSS Statistical Information"; 200, 45,528 bytes, project agent). It is linked from https://dss.sd.gov/ and from the SNAP page https://dss.sd.gov/economicassistance/snap.aspx (which itself has no data links).
- **The SNAP PDF table is commented out.** In the live HTML the block that starts `<!--  <h2>SNAP</h2>` ("For households certified to participate during the following years:") is inside an HTML comment, so it is not rendered. The commented-out table still links `../docs/statistics/snap_data/<YYYY>/<Month>.pdf` for January 2023 to April 2026 (May and June 2026 are plain text without links). The TANF table on the same page is live, through `tanf_data/2026/August.pdf`.
- URL pattern (2021 on): `https://dss.sd.gov/docs/statistics/snap_data/<YYYY>/<Month>.pdf` with the full month name capitalized, e.g. `.../snap_data/2025/July.pdf`. Older years used `snap_<mon>.pdf` (e.g. `2018/snap_april.pdf`, `2020/snap_mar.pdf`, `2021/snap_feb.pdf`), per the CDX listing below.
- **Every SNAP PDF is now 404** on the live site: 2023, 2025 and 2026 × January, April, May to October all returned 404 (1,245-byte HTML) with the project agent. 2025/July.pdf and 2026/April.pdf were also 404 with a browser agent. A control file on the same path tree, `https://dss.sd.gov/docs/statistics/tanf_data/2026/August.pdf`, returned 200 (168,685 bytes, application/pdf), so this is the files being removed, not blocking.
- When it changed: Wayback captures of the statistics page (`http://web.archive.org/web/<ts>id_/https://dss.sd.gov/keyresources/statistics.aspx`) show the SNAP table live, with no SNAP dashboard tile, on 20260310013738 (2026 links: January) and 20260515195509 (January to March). On 20260713055049, 20260804035224 and 20260914231337 the table is commented out (with April added) and the "Dashboards" block has a `SNAP.png` tile. So the switch came between 2026-05-15 and 2026-07-13.
- **Dashboard** (the current source), the SNAP tile on the landing page: https://app.powerbigov.us/view?r=eyJrIjoiODAwN2VkYjctNzJjYS00OTIzLWJmZTktZGU4ODhlODA5OWFjIiwidCI6IjcwYWY1NDdjLTY5YWItNDE2ZC1iNGE2LTU0M2I1Y2U1MmI5OSJ9 (200, 29,101-byte JS shell, project agent). The `r` parameter decodes to resource key `8007edb7-72ca-4923-bfe9-de888e8099ac`, tenant `70af547c-69ab-416d-b4a6-543b5ce52b99`. The shell names the cluster `wabi-us-gov-iowa-redirect.analysis.usgovcloudapi.net`.
  - Report definition: `GET https://wabi-us-gov-iowa-api.analysis.usgovcloudapi.net/public/reports/8007edb7-72ca-4923-bfe9-de888e8099ac/modelsAndExploration?preferReadOnlySession=true` with header `X-PowerBI-ResourceKey: <key>` gave 200 (250,040 bytes JSON). The same request to the `-redirect` host gave 403. The model is `SNAPDashboard`, model id `1012807`, `LastRefreshTime` 2026-10-14T21:37:49 UTC. Its pages are "SNAP State Fiscal Year Data by Month", "SFY Totals Data", "Main Menu", "Monthly SNAP Data by County", "SFY Characteristics" and "Monthly SNAP Data". The report settings include `"exportDataMode":"None"`.
  - Data: `POST https://wabi-us-gov-iowa-api.analysis.usgovcloudapi.net/public/reports/querydata?synchronous=true` (same header, `modelId` 1012807) answers semantic queries with the project agent. Schema: `POST .../public/reports/conceptualschema` with `{"modelIds":[1012807]}`.
- Wayback CDX for the PDFs: `http://web.archive.org/cdx/search/cdx?url=dss.sd.gov/docs/statistics/snap_data/&matchType=prefix&collapse=urlkey&output=json` (21,553 bytes). It has 200 `application/pdf` captures of `<YYYY>/<Month>.pdf` for **all 12 months of 2023, 2024 and 2025, and January, February and March 2026**, plus 2018 to 2022 (many 2018 to 2020 entries are `warc/revisit` only). April 2026 was never captured. Capture timestamps used: January 2023 `20230323073838`, July 2025 `20250901201128`, March 2026 `20260515202515`. One junk entry, `2025/September.pdf%5C%5C%5C`, is a revisit; ignore it. Fetch with the `id_` form: `http://web.archive.org/web/<ts>id_/https://dss.sd.gov/docs/statistics/snap_data/<YYYY>/<Month>.pdf`.

## 2. Format

- PDFs: 2 pages, one table split across the pages, same layout in January 2023, July 2025 and March 2026. Text extracts cleanly with pdfplumber, one line per county. No Excel or CSV was ever linked.
- Dashboard: Power BI (US Government cloud), built on a person-level table `AllSNAPData` (one row per recipient per benefit month: `BENEFIT PERIOD`, `CASE NUMBER`, `RECIPIENT ID`, `COUNTY`, `PAID MTD REG BENEFIT`, `ELIG STATUS`, `RECEIVED BENEFIT`, `AGE`, `ABAWD STATUS`, `SNAP WORK REG CODE`, and others) plus a `County` table (`County Name`, `Co Number`). The UI has no data export (`exportDataMode: None`). The querydata endpoint returns compressed DSR JSON: rows in `results[0].result.data.dsr.DS[0].PH[0].DM0`, each `{"C":[...]}`, where an `R` or `Ø` bitmask marks repeated or null cells (none occurred in the queries below).

## 3. Geography

- 66 county rows in both series. The names match the 66 South Dakota counties in Census 2020 `national_county2020.txt` exactly (checked for the July 2025 PDF and the September 2026 dashboard query). There is no sub-county or multi-county unit and no "unknown/out of state" row: the dashboard's county rows sum exactly to its statewide distinct count (below).
- Oglala Lakota (FIPS 46102, formerly Shannon) is spelled "Oglala Lakota". **In the PDF it sits where Shannon used to be in alphabetical order, between Sanborn and Spink**, so parse by name, not by position.
- PDF state row: `State Totals` (first data line, page 1). For July 2025, March 2026 and January 2023 the 66 county rows sum exactly to it on households, persons, adults, children and dollars.

## 4. Measures

**PDF** (title lines and header, verbatim, repeated on both pages):
`Supplemental Nutrition Assistance Program Data` / `Households Participating` / `Average Monthly Benefit per Household is $395.94` / `July 2025 Data` / `Totals Adults Children` / `County Households Persons 18 & Over Under 18 Total`.
- `Households` = households; `Persons` = persons; `Adults 18 & Over` and `Children Under 18` split persons (adults + children = persons in every county row of the three files checked); `Totals … Total` (printed with `$`) = benefit dollars, whole dollars.
- Footnote: `~SNAP Emergency Allotment & P-EBT expenditures are not included.`

**Dashboard** page "Monthly SNAP Data by County": a pivot table with rows `County.County Name` and values "Households" (aggregation function 2 over `AllSNAPData.CASE NUMBER`; the queryRef reads `Sum(AllSNAPData.CASE NUMBER)`, but on a person-level table it gives about the PDF household count, so it is a distinct count), "Individuals" (measure `AllSNAPData.RID`) and "Average Payment" (measure `MatrixPaymentDisplay`). A slicer "Eligibility Month/Year" filters `AllSNAPData.BENEFIT PERIOD`. Page-level filters are `RECEIVED BENEFIT = 'Y'` and `ELIG STATUS = 'E'`. The page also has cards for % of cases with elderly, disabled or children, average age and average monthly payment, plus a county shape map of households. No benefit-dollar total is shown by county; `PAID MTD REG BENEFIT` exists in the model but was not queried.
- `ABAWD STATUS` (single-letter codes, unlabelled) is in the model. A statewide query of distinct individuals by code returned, for July 2025, `""` 62,246, `W` 5,832, `R` 3,807, `H` 1,483, `Y` 834 and smaller codes. For September 2026 it returned `""` 49,160, `I` 10,290, `W` 9,171, `Y` 715 and smaller codes. The code meanings are not published on the dashboard. This may give a county ABAWD measure; it is out of scope for this note.

## 5. Months

- PDFs (Wayback): January 2023 to March 2026 monthly with no gaps (CDX, §1), and 2018 to 2022 before that. April 2026 was linked on the live page but was never captured and is now 404. Nothing later was published as PDF.
- Dashboard `BENEFIT PERIOD` values (querydata, distinct): 63 months, 2021-07-01 to 2026-09-01, with no gaps (epoch ms 1625097600000 … 1788220800000). October 2026 is not yet present.
- **July 2025 present in both.** PDF: State Totals 37,543 households, 74,956 persons, 41,404 adults, 33,552 children, $14,864,904 (average benefit $395.94). Dashboard (queried 2026-10-15): 37,591 households, 75,056 individuals.
- **2026 months present.** PDF January to March 2026 (March: 35,595 households, 69,955 persons, $14,068,778). Dashboard January to September 2026; statewide 2026-03 35,643 / 70,070, 2026-04 35,728 / 70,018, 2026-08 35,887 / 70,368, 2026-09 35,716 / 69,859 (households / individuals).

## 6. Hazards

- **Retention and removal.** All SNAP PDFs were removed from dss.sd.gov in mid-2026 (404 for every year tried), and the index block is commented out. Months before April 2026 exist only in the Wayback Machine. April 2026 exists nowhere as PDF.
- **Dashboard values are live.** The model is refreshed (last 2026-10-14T21:37:49 UTC) and recomputes past months. Its counts run slightly above the PDFs for the same month: July 2025 +48 households / +100 persons (0.13%); January 2023 34,564 / 71,504 against the PDF's 34,507 / 71,390; March 2026 35,643 / 70,070 against 35,595 / 69,955. County cells differ by a few units (Beadle July 2025: dashboard 1,093 / 2,304, PDF 1,096 / 2,309). The cause (later extract, retroactive benefits, filter definitions) is not documented. Treat the two as separate vintages and do not splice them without a reconciliation step. Each dashboard pull is a new vintage.
  Rechecked 2026-12-04: the model was refreshed again on 2026-11-16, which added October 2026. No past month changed. The pulls of 2026-10-15, 2026-10-24 and 2026-12-03 agree in every county and measure for the 63 months July 2021 to September 2026 (4,158 county-months, three measures). That the dashboard recomputes past months was inferred from the gap to the PDFs and has not been observed.
- **No sanctioned export.** `exportDataMode: None`. The querydata endpoint is undocumented, can change without notice, and needs the resource key in a header. It answered the project agent without challenge. The `-redirect` cluster host returns 403; use the `-api` host.
- No user-agent or Cloudflare blocking on dss.sd.gov, web.archive.org or the Power BI hosts (project agent throughout).
- PDF text layer: pdfplumber splits the dollar column with stray spaces ("$ 1 4,864,904", "$ 4 18,407" in July 2025; "$ 9 ,283", "$ 3 ,196,359" in March 2026; none in January 2023 "$13,882,437"). Strip spaces after `$` before parsing. The count columns were not split in the three files checked.
- Definitions: the PDF header says "Households Participating", and dollars exclude Emergency Allotments and P-EBT. The dashboard counts eligible (`ELIG STATUS = 'E'`) recipients who received a benefit (`RECEIVED BENEFIT = 'Y'`) by benefit month. Neither states whether a count is month-end or ever-in-month. No reconciliation against FNA was done here.
- No small-cell suppression seen: Sully, July 2025, prints 6 households, 16 persons.
- **Which copy is read.** `parse sd` reads the newest dashboard pull for every month
  from July 2021, so a month the dashboard recomputes carries the recomputed figures.
  Each month's adults and children come from the one PDF archived for it, and two
  different PDFs for a month would stop the parse.

## 7. Download check

- `jul2025.pdf` = Wayback `http://web.archive.org/web/20250901201128id_/https://dss.sd.gov/docs/statistics/snap_data/2025/July.pdf`, 167,581 bytes, PDF 1.7, 2 pages, sha1 `1d92c248c565ef03c1a7fcbdb9d1ee2dd4a0f683`, fetched with curl and the project agent. Page 1 text begins:
  ```
  Supplemental Nutrition Assistance Program Data
  Households Participating
  Average Monthly Benefit per Household is $395.94
  July 2025 Data
  Totals Adults Children
  County Households Persons 18 & Over Under 18 Total
  State Totals 37,543 74,956 41,404 33,552 $ 1 4,864,904
  Aurora 33 71 36 35 $ 1 1,951
  Beadle 1,096 2,309 1,128 1,181 $ 4 18,407
  ```
  Page 1 ends at `Meade 635 1,130 696 434 $ 2 16,640`. Page 2 repeats the six header lines, then runs Mellette to Ziebach, including `Minnehaha 9,185 17,222 9,645 7,577 $ 3,393,864`, `Sanborn 35 69 39 30 $ 1 3,533`, `Oglala Lakota 2,532 5,838 3,092 2,746 $ 1,255,466` and `Spink 142 251 161 90 $ 4 8,825`, and ends with `Ziebach 401 1,028 511 517 $ 2 17,294` and the footnote.
- `mar2026.pdf` (Wayback 20260515202515, 307,115 bytes) and `jan2023.pdf` (Wayback 20230323073838, 97,344 bytes): same header. 66 county rows each, summing to State Totals (`State Totals 35,595 69,955 39,196 30,759 $ 14,068,778`; `State Totals 34,507 71,390 37,602 33,788 $13,882,437`). The page break moves: Meade / Mellette in July 2025, Hyde / Jackson in March 2026, Miner / Minnehaha in January 2023, so do not assume a fixed break.
- Dashboard query, September 2026 (County Name × Households × Individuals × Average Payment, page filters plus `BENEFIT PERIOD = 2026-09-01`): 66 rows, 3,795-byte JSON. First rows `["Aurora", 34, 93, "465.35294117647061"]`, `["Beadle", 888, 1806, "349.57770270270271"]`; last `["Ziebach", 394, 963, "524.79695431472078"]`. The sum is 35,716 households and 69,859 individuals, equal to the statewide query.

## Parser brief

1. **2023-01 to 2026-03 (PDF, Wayback).** List captures with the CDX query in §1, filter `statuscode=200` and `<YYYY>/<Month>.pdf` names, and fetch each `id_` URL. Take the month from the `<Month> <YYYY> Data` title line and assert it matches the URL. Archive by content hash.
2. Per line, after collapsing the spaces inside the dollar field: `^(.+?) ([\d,]+) ([\d,]+) ([\d,]+) ([\d,]+) \$ ?([\d,]+)$` → name, households, persons, adults, children, benefits_usd. `State Totals` is the state row. Assert adults + children = persons, 66 counties matched by name to Census (Oglala Lakota → 46102), and the county sums equal State Totals.
3. **2021-07 to latest (dashboard).** POST querydata once per `BENEFIT PERIOD` with the page's filters (`RECEIVED BENEFIT='Y'`, `ELIG STATUS='E'`), grouping by `County.County Name` with distinct `CASE NUMBER` (function 2) and measure `RID`. Decode the DSR, handling the `R` and `Ø` bitmasks. Assert 66 rows and that they sum to the ungrouped statewide query. Archive the raw request and response JSON as a dated vintage, and record the model's `LastRefreshTime`.
4. Measures: `households`, `persons`, plus from the PDF `persons_adults`, `persons_children` and `benefits_usd`. Keep PDF and dashboard as distinct sources (they differ by about 0.1 to 0.2%). The panel uses the dashboard for every month (In brief).
5. Optional: `ABAWD STATUS` by county from the same model, once the codes are documented.

## Pipeline (built 2026-10-15)

Built in `fetch/sd.py`, `parse/sd.py` and `commands/sd.py`; tests in
`tests/test_sd.py` on the July 2025 and October 2025 PDFs and the July 2025
and statewide dashboard queries of the 2026-10-15 pull.

- **What is fetched.** `fetch sd` archives the Wayback CDX listing and every
  200 capture of `<YYYY>/<Month>.pdf` from January 2023: 39 PDFs, January
  2023 to March 2026, one capture each (Wayback holds one digest per month,
  so no PDF was ever revised), 5.6 MB, each dated by its capture. When
  the listing cannot be read (a 503 on 2026-12-21), the captures are left for the next
  run and the fetch goes on. It then
  pulls the dashboard: the report definition (`modelsAndExploration.json`,
  which carries `LastRefreshTime` and the county page's two filters), one
  statewide query grouped by benefit month, which lists the months, and one
  county query per month, 63 of them, July 2021 to September 2026. The query
  endpoint takes a POST, so each response is logged against the querydata
  URL with a fragment naming the query (`#benefit_period=2025-07`, `#...=all`);
  the fragment is not sent. A response carries a job id and timestamps, so its
  bytes differ on every pull. From 2026-12-22 a pull is stored, whole, only when a
  figure in it differs from the last pull's; until then each pull stored a new
  copy of every month. Set side by side without the ids and times, the pulls of
  2026-10-15, 2026-10-24 and 2026-12-03 differ only in the month the last one added.
- **The query.** Rows `County.County Name` and `BENEFIT PERIOD`; values a
  distinct count of `CASE NUMBER` (households), the `RID` measure (persons)
  and the `Total Distinct Payment Monthly` measure (dollars); filters
  `RECEIVED BENEFIT = 'Y'` and `ELIG STATUS = 'E'`, as on the page. The
  month is a grouping column, so every response names its own month. With
  two groupings the county names come dictionary-encoded and the month by
  the `R` bitmask; the parser decodes both.
- **Dollars.** A plain sum of `PAID MTD REG BENEFIT` counts a case's payment
  once per person ($45,365,941 for July 2025). `Total Distinct Payment
  Monthly` gives $14,877,818, 0.09% above the PDF's $14,864,904, so the
  panel takes dashboard dollars for every month. The measure's DAX is not
  published; its county values sum to the statewide figure in every month.
- **Canonical series: the dashboard** (decided
  2026-10-15). One live vintage under one definition, July 2021 to September 2026,
  so it covers June 2026 and the months after the PDFs stop. The PDFs are
  the archived check, compared cell by cell on every `parse sd`, never
  spliced in, and there is no `series_break`. The PDF's adults (18 and over)
  and children (under 18) are carried into the panel table for its 39 months
  as `persons_adults` and `persons_children`, flagged `pdf_series`; the
  dashboard's own split is "Children 18 and Under" (34,641 in July 2025
  against the PDF's 33,552 under 18), so it was not used.
- **PDF against dashboard, 39 months, 2,574 county-months.** Statewide the
  dashboard is above the PDF in every month: households 1.0007 to 1.0032,
  persons 1.0008 to 1.0032, dollars 1.0005 to 1.0023. The gap does not grow
  with the age of the month (August 2025 is the widest). By county, the median
  absolute difference is 0.32% on households, 0.35% on persons and 0.34% on
  dollars. The dashboard is *below* the PDF in 567 household cells, 674
  person cells and 781 dollar cells, and more than 1% away in 570, 636 and
  655. Each month the dashboard adds 135 to 317 persons across counties and
  removes 40 to 168 from others, which looks like recipients reassigned
  between counties after publication, though that is not confirmed. The
  multi-percent gaps are all in small counties: the largest are Harding
  in December 2023 (14 persons in the PDF, 17 on the dashboard) and Hyde
  in August 2023 (21 households, 25). Every county of 2,000 persons or more
  is within 1.2% (Brown, June 2025: 2,741 and 2,774).
  **This is wider than the 0.13% section 6 found from one month, and has
  county sign flips and multi-percent gaps. The dashboard remains the series
  (In brief).**
- **FNA settles which count is the published one.** The PDF's State Totals
  equal FNA persons in 38 of 39 months and FNA households in 37. The
  exceptions are October 2024 households (FNA 37,751, PDF 37,794) and
  December 2025, where FNA repeats November's 35,890 households and
  70,961 persons; the PDF has 35,869 and 70,685. The dashboard series runs
  above FNA in every month, households 1.0007 to 1.0035 and persons 1.0008
  to 1.0039, except December 2025 persons (0.9977, FNA's repeat). Both
  series are far inside the 2% tolerance.
- **The dashboard against itself.** The counties sum to the statewide query
  on every measure in every month except persons in November 2021 and May
  2026, one person over (one recipient in two counties that month,
  presumably); those state rows carry `component_mismatch`.
- **Corrections to the sections above.** The PDF title shortens the month
  from August 2024 to April 2025 ("Aug 2024 Data", "Sept 2024 Data"). Some
  months print the footnote's hyphen as U+2010. October 2025 prints Sully's
  dollar cell as a lone "a" with no amount (5 households, 15 persons); the
  parser reads it as null with `source_defect`, and refuses any other
  unreadable cell. The counties' other dollars sum below State Totals that
  month, as they must. Each PDF's printed average benefit equals State Totals
  dollars over households to the cent, and the parser checks it.
