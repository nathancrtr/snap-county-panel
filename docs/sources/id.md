# Idaho (id) — source verification

Checked 2026-10-15 UTC.

The Idaho Department of Health and Welfare (DHW) publishes a county table of
SNAP participants (persons) for **one month at a time**: a single PDF, "SNAP by
County", that is overwritten in place. On 2026-10-15 it held June 2026. No
earlier month is kept on the site. The Wayback Machine has none in the panel
window either: it captured the viewer page but never the PDF, and the old-site
files it holds end in September 2020. DHW replaced the PDF with August 2026 on
2026-11-13, and the weekly fetch archived that file on 2026-11-16. It archived the next,
November 2026, on 2026-12-14, so the archive holds three county months: June, August and
November 2026. July, September and October 2026 were never seen at county level, and DHW has
published only statewide figures for them. Status:
`partial`. The county measure is monthly persons, but only the latest posted
month can be had, posting skips months, and there is no July 2025 baseline.

## 1. Index and file discovery

- Landing page: https://healthandwelfare.idaho.gov/about-dhw/reports-and-statistics (200 with the project agent, Drupal 10, 217,259 bytes, `last-modified: Wed, 14 Oct 2026 21:24:30 GMT`). Under "Food Assistance" it links "SNAP by County (PDF)", with the text "The SNAP by county PDF provides a static snapshot view of the most current month's data."
- That link is a Laserfiche WebLink viewer page: https://publicdocuments.dhw.idaho.gov/WebLink/DocView.aspx?id=8491&dbid=0&repo=PUBLIC-DOCUMENTS. Without a cookie it returns an error page ("Cookies are not enabled for this website"). With a cookie jar it returns a JavaScript viewer shell with no data.
- **The file itself**: https://publicdocuments.dhw.idaho.gov/WebLink/ElectronicFile.aspx?docid=8491&dbid=0&repo=PUBLIC-DOCUMENTS (200, `application/pdf`, no cookie needed). It is served as `Content-Disposition: inline; filename="SNAP%20By%20County.pdf"`, `ETag: "8586Mon, 20 Jul 2026 11:03:04 GMT"`.
- Repository metadata, from a POST to `https://publicdocuments.dhw.idaho.gov/WebLink/DocumentService.aspx/GetBasicDocumentInfo` with `{"repoName":"PUBLIC-DOCUMENTS","entryId":8491}` (the endpoint name is taken from the viewer's `app/dist/doc-viewer/main.js`):
  - name "SNAP By County"; created "10/15/2020 7:17:57 PM"; modified "7/21/2026 12:02:02 AM";
  - path `\Services & Programs\Food Assistance\Supplemental Nutrition Assistance Program (SNAP)\SNAP by County\SNAP By County`;
  - field "Revision Date/#" = "July 2026 Report". This is the month it was posted, not the data month: the PDF holds June 2026.
  - Rechecked 2026-12-04: DHW replaced the file on 2026-11-13. `modified` now reads "11/13/2026 8:57:59 PM" and "Revision Date/#" still reads "July 2026 Report", for a file posted in November that holds August 2026. The field matched the posting month for the June file only. DHW did not update it, so it dates nothing. The `modified` date and the ETag date a posting, and the map title gives the data month.
- Folder listing: a POST to `FolderListingService.aspx/GetFolderListing2` with `folderId` 2865 ("SNAP by County") returns **one entry**, document 8491 (`totalEntries: 1`). So there is no monthly archive in the repository. The parent folder 1689 (SNAP) has four subfolders: "Flyers and Brochures", "P-EBT", "SNAP by County" and "Stolen Food Stamps Form". Folder browsing in the web UI is switched off (`"showBrowseLink":false`), but the listing service answers.
- Statewide only: the "Monthly Budget Transparency Reports" folder (https://publicdocuments.dhw.idaho.gov/WebLink/Browse.aspx?id=30519&dbid=0&repo=PUBLIC-DOCUMENTS) has a "Self-Reliance Budget Reports" folder (30521) of monthly *Self-Reliance Program Report* PDFs (subfolders 2024 and 2025, plus "2026-07 June …", "2026-08 July …" and "2026-09 August SR Benefits Programs Report"). The August 2026 issue (docid 37702, 197,100 bytes, 2 pages) gives statewide SNAP only: "Total number of individuals on the program 119,960", benefits $21,414,023. It has no county breakdown, so it is not a panel source.

## 2. Format

PDF, 2 pages, exported from a Tableau workbook (metadata `Creator: Tableau 20233.24.514.1218`, `Producer: Qt 5.15.15`, `CreationDate: D:20260714135216-06'00'`). Page 1 is a county table beside a choropleth map of Idaho. Page 2 is a statewide trend table and chart. The text layer is real text, not an image. However, the map's labels (the county counts and rotated county names) are interleaved with the table in plain `extract_text()`, and four table rows come out garbled. There is no Excel, CSV or Tableau export.

## 3. Geography

44 rows, one per Idaho county, upper case (`ADA` … `WASHINGTON`, including `BEAR LAKE`, `NEZ PERCE`, `TWIN FALLS`). They match the 44 Idaho counties in `data/raw/census_county_codes/2026-10-02/national_county2020.txt` exactly (checked with a script). No unit spans counties, there is no unknown or state-office row, and the table has no total row.

## 4. Measures

Page 1 headers verbatim: "SNAP by County", then "Participants % Of Total Population % Of Population o.." (the last header is truncated in the PDF; the map legend reads "% Of Population on Benefit"). The map title reads "SNAP Participants for:" / "June 2026".

- `Participants`: persons. The 44 counties sum to 122,025, equal to the page-2 statewide figure for June 2026. FNA has 121,642 persons for Idaho in June 2026 (`FY26.xlsx`, sheet WRO, in `data/raw/fns_state_monthly/2026-10-02/snap-zip-fy69tocurrent-9.zip`), a ratio of 1.0031. The households figure there is 62,918, so this is not households.
- `% Of Total`: the county's share of state participants (the 44 values sum to 100.03%).
- `Population`: a static county population. The footnote reads "All county population counts are taken from https://www.census.gov/library/stories/state-by-state/idaho-population-change-between-census-decade.html". **Two values are wrong**: BLAINE shows 24,655, identical to CASSIA, and MINIDOKA shows 62,613. The Census 2020 estimates base (`ESTIMATESBASE2020` in `data/raw/census_popest_county/2026-10-03/co-est2025-alldata.csv`) has Blaine 24,271, Cassia 24,688 and Minidoka 21,584. So the `% Of Population` column is wrong for those two counties. Do not use either column; use the project's own population data.
- `% Of Population o..`: participants divided by that population.
- No households and no benefit dollars by county.

Page 2: "SNAP Statewide Participants", then "Participants % Of Population on Benefit", one row a month from February 2025 to June 2026 (statewide only). There is also a chart, "SNAP Statewide Participant Trend", with an axis from 2010 to 2027.

## 5. Months

- Live: **June 2026 only** at county level (the PDF fetched 2026-10-15). It was posted 2026-07-20 or 21 (ETag and repository `modified` dates) and has not changed since. By 2026-10-15 DHW had published statewide figures for July and August 2026 (the Self-Reliance reports above), but no county table for those months.
  Rechecked 2026-12-04: DHW replaced the PDF with August 2026 on 2026-11-13 (ETag and repository `modified`; the PDF's own CreationDate is 2026-09-11), and the weekly fetch archived it on 2026-11-16 (`data/raw/id/2026-11-16/`, 428,883 bytes, sha256 `4f4e0a560c99149b91d6e2577b5b83bbb5e663c67558bdcd243e0be68a844a5d`). Since the file is overwritten in place, June 2026 is now kept only in the archive (`data/raw/id/2026-10-24/`). No July 2026 county table has been seen. The ETag was the same at every weekly fetch through 2026-11-09, so a July file could only have been up between then and 2026-11-13.
  Rechecked 2026-12-22: the weekly fetch of 2026-12-14 archived November 2026 (`data/raw/id/2026-12-14/`, 429,500 bytes, sha256 `e79752194d127cb1f6a4d0dbbed640d51dca20f51107b015fb245b38e74fbadd`). Its 44 counties sum to 118,127 persons, the page-2 statewide figure. The weekly fetch of 2026-12-07 found no new file, so a September or October county table was never seen; page 2 gives those months statewide (119,603 and 118,964).
- July 2025: **not present** at county level. The page-2 statewide table has it: "July 2025 131,649 7.00%" (FNA: 131,191 persons, ratio 1.0035).
- 2026: county-level June 2026 only. The statewide table on page 2 runs January to June 2026.
  Rechecked 2026-12-04: at county level the archive holds June and August 2026. The statewide table on page 2 of the August issue runs April 2025 to August 2026 and includes July 2026 (120,849).
- Wayback CDX:
  - `http://web.archive.org/cdx/search/cdx?url=publicdocuments.dhw.idaho.gov&matchType=domain&collapse=urlkey&output=json&filter=original:.*(8491|ElectronicFile|edoc|SNAP|Snap).*` finds **no capture of `ElectronicFile.aspx?docid=8491`**. The availability API (`http://archive.org/wayback/available?url=…ElectronicFile.aspx?docid=8491…&timestamp=20250815`) returns `"archived_snapshots": {}`.
  - The DocView page (`DocView.aspx?id=8491…`) was captured many times from 2020-10-29 to 2026-06-17, but those captures are 2 KB viewer shells with no data.
  - The old DNN site (`url=healthandwelfare.idaho.gov&matchType=domain`, filtered on `ounty|OUNTY|SNAP|nap`) holds earlier county PDFs: `Portals/0/FoodCashAssistance/FoodStamps/data_FSparticipationByCounty.pdf` (captured 2012-03-23), `…/SNAP%20by%20County.pdf` (2014-04-25), `…/SNAPbyCounty.pdf` (2016-08-04, 2017-02-16) and `…/SNAP%20By%20County%20PDF%20-%20September%202020.pdf` (2020-10-16).
  - All of those are before January 2023, and none was opened. Nothing from January 2023 onward exists in Wayback at county level.

## 6. Hazards

- **Overwritten in place, one month at a time**: the same docid and filename hold whatever month is current. Only archiving the file each time it changes, keyed on content hash and the month printed in it, can build a series. Any month DHW skips (as July and August 2026 appear to be) is lost.
  Rechecked 2026-12-04: August 2026 was not skipped. DHW posted it on 2026-11-13 and it is archived. July 2026 is the month that appears lost at county level. The file went from June to August.
- **Irregular updates**: the file was stale by three months on 2026-10-15 while the statewide reports kept up. The Laserfiche "Revision Date/#" names the posting month ("July 2026 Report"), not the data month (June 2026). Take the month from the "SNAP Participants for:" map title.
  Rechecked 2026-12-04: the field was left at "July 2026 Report" when August 2026 was posted in November; it names neither month.
- **Text layer**: the map's rotated county names and counts leak into the table text. `extract_text()` on the whole page garbles the LEWIS, LINCOLN, MADISON and MINIDOKA rows (for example "L L E IN W C I O S LN 3 3 3 3 8 5 0 0 . . 2 2 8 7 % % …"). Cropping to x 30–300 and y 58–432 and keeping only upright characters gives 44 clean rows.
- **Wrong population cells** (Blaine and Minidoka; see §4).
- Fetch: the project agent got 200 on the landing page, the PDF and the WebLink services. A browser agent also got 200 with an identical PDF (433,733 bytes). There is no Cloudflare. WebLink sits behind an F5-style firewall (cookie `TS01…`). One badly formed POST (`FolderListingService.aspx/GetDocumentInfo`) was answered "Request Rejected", and one `GetBreadCrumbs` call gave `curl: (56) Recv failure: Connection reset by peer`; it succeeded on retry. Pause between calls.
- No suppression of small cells: CLARK is 45 and CAMAS 55.
- Definition: persons, about 0.3% above FNA in both months checked (June 2026 and July 2025, statewide). Whether these are month-end counts or issuance counts is not stated in the PDF; unconfirmed.

## 7. Download check

`SNAP By County.pdf` (docid 8491), 433,733 bytes, sha256 `c0c346d73476434a9ec4132f006f6b2cbdb0a719dbfa622469972f2434ed3a67`, fetched with curl and the project agent into /tmp on 2026-10-15. pdfplumber page 1 text begins "SNAP by County SNAP by County Map" / "Participants % Of Total Population % Of Population o..". Data lines include "ADA 24,327 19.94% 494,967 4.91%", "BLAINE 353 0.29% 24,655 1.43% 916" (map label glued on) and "TWIN FALLS 8,086 6.63% 90,046 8.98%". The map title reads "SNAP Participants for:" / "June 2026". The footer reads "All county population counts are taken from https://www.census.gov/library/stories/state-by-" / "state/idaho-population-change-between-census-decade.html © 2026 Mapbox © OpenStreetMap". Page 2 begins "SNAP Statewide Participants" / "Participants % Of Population on Benefit" / "February 2025 135,363 7.20%" and ends its table with "June 2026 122,025 6.49%". Cropped and parsed: 44 rows, Participants sum 122,025.

## Parser brief

1. Fetch `ElectronicFile.aspx?docid=8491&dbid=0&repo=PUBLIC-DOCUMENTS` on a schedule (at least monthly). Also record `GetBasicDocumentInfo` (modified date, "Revision Date/#"); the modified date dates a posting, and "Revision Date/#" does not. Archive only when the content hash changes.
2. Month: the line after "SNAP Participants for:" on page 1 ("June 2026"). Cross-check it against the last row of the page-2 statewide table and require the two to match.
3. Page 1: crop to the table (x about 30–300, below the header, above the footer) and filter to `upright` characters. Regex per line: `^([A-Z][A-Z ]+?) ([\d,]+) ([\d.]+%) ([\d,]+) ([\d.]+%)`. Expect exactly 44 Idaho county names. Locate the crop box from the header words rather than fixed coordinates, since a Tableau re-layout would move it.
4. Assert that the county sum of Participants equals the page-2 figure for the same month. Emit a `persons` measure only. Ignore the Population and both % columns (Population is wrong for Blaine and Minidoka).
5. The page-2 statewide rows (February 2025 onward in this issue) can be kept as `state_total` rows for reconciliation, but they add nothing FNA lacks.
6. Expect gaps. A month that is never posted cannot be recovered; record it as missing rather than interpolating.

## Archived, 2026-10-24

`snap-panel fetch id` (`fetch/id_.py`) archives, under
`data/raw/id/<fetch-date>/`:

- `reports-and-statistics.html`, the DHW page that links the document, only when
  that link has changed;
- `SNAP By County.pdf`, docid 8491 from `ElectronicFile.aspx` (the name is
  the server's own, from `Content-Disposition`);
- `GetBasicDocumentInfo.json`, the Laserfiche metadata (modified date and
  "Revision Date/#"), only when a new PDF is stored or when none was
  archived for the current PDF. Every answer carries a fresh `__breach`
  token, so fetching it each run would store it each run.

The archiver keeps one copy per distinct PDF, so a weekly run stores the PDF,
and the metadata with it, only when DHW posts a new file. The reports page differs
on nearly every weekly run, because the site generates it again with a new element id
and new tokens on the addresses of its scripts and stylesheets. Until 2026-12-22 nearly every weekly run stored a
new copy of it, and those copies stay in the archive. Since then the PDF is fetched
first, and the page is stored only when its link to the PDF, the address or the
text, differs from the last archived copy's (issue #35). The page is read even when the
PDF fails, since it would show where a re-filed document went. If the page stops linking
docid 8491, the PDF is still archived if its old address serves it, and the run then fails (`LinkMoved`), so a re-filed
document is noticed without losing the month the old one holds. The first
run, 2026-10-24, stored the page (217,259 bytes), the PDF (433,733 bytes,
sha256 `c0c346d7…3a67`, the same file as the check in §7: June 2026, posted
"July 2026 Report", unchanged since 2026-07-20) and the metadata. A second
run the same day stored nothing. No parser yet.
