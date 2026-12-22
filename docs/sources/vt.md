# Vermont (vt) — source verification

Checked 2026-10-15 UTC (server `Date: Thu, 15 Oct 2026 06:04:28 GMT`). Rechecked on 2026-12-04 UTC, when `snap-panel fetch vt --wayback` archived every month then reachable (§5, *Archive*). In the panel from 2026-12-04, read from the archive without a new fetch.

Vermont's SNAP is called 3SquaresVT, run by the Economic Services Division (ESD) of the Department for Children and Families (DCF).

## In brief

Vermont (DCF's 3SquaresVT report by county, one page a month at one fixed address; 18 archived copies, one for each month they report; 43 months in the panel, 2023-04 to 2026-10, 18 of them with counts) equals FNA's persons in all 17 months both have, April 2023 to September 2026 (July 2025: 63,852 on both). Its households are 3 to 11 above FNA's in every one of them (ratios 1.00008 to 1.00028; July 2025: 38,759 against 38,755), so no month carries `fns_gap`. FNA's August 2026 households, 36,419, are the figure DCF's statewide Participation Report gives for the month, where the county report prints 36,424 (section 4). October 2026 is `fns_missing`.

Benefits are the report's Monthly Allotments, whole dollars. They are 0.5 to 1.8 percent above FNA's cost in 14 of the 17 months compared and below it in three: September 2025 (0.996), February 2026 (by $464) and September 2026 (0.975, against FNA's initial figure). August 2026, 0.999 against FNA's initial figure, is 1.012 since FNA revised it down. None is outside the `fns_benefits_diverge` guard.

The window starts in April 2023, the first month any archived copy reports; FNA's series starts in October 2019, and the window starts at the source's first month where that is later, as Georgia's does. 25 of the 43 months from April 2023 to October 2026 are in no archived copy: May 2023 to August 2024, October and November 2024, and February, March, May, June, August, October and November 2025. Each is null with `not_reported` in every row, Unknown County and State Total included, and cites no file (`raw_sha256` null), as Indiana's counties with no report on file do. The one flag covers both a month the cited file does not print and a month no archived file holds, and there is no second flag: the page tells the two apart by whether the row cites a file (decided 2026-12-04). With no row counted, the build marks those months `fns_partial` and does not compare them. FNA has all 25. No archived file holds any of them, and whether DCF posted each is known only for three. One, August 2025, is known to have been posted and lost: it was read from the version history on 2026-10-15 and dropped from it before it was archived (section 5). Two, October and November 2025, appear never to have been posted: the version history runs from 42.0 (September 2025) to 43.0 (December 2025), and Wayback has neither (section 5; cause unconfirmed). The other 22, all before December 2025, are in no Wayback capture, and the version history no longer reaches back to them; the file is overwritten each month and SharePoint keeps only its last ten versions, but no one has seen those months posted. Nothing is interpolated.

What the page prints follows. July 2025 is archived (a Wayback capture), so the change from July 2025 is printed for the state and every row. October 2025 is not, so no change over twelve months is printed for the latest month, October 2026, and none will be for November 2026; December 2026's will be, against December 2025. The chart draws the 18 months with gaps between them.

The units are the 14 counties, `vt:50001` (Addison) to `vt:50027` (Windsor), one to one with Census counties; `vt:unknown`, the report's UNKNOWN COUNTY row, which names no county (`county_fips` null; 65 to 113 households and 89 to 220 persons in the 18 copies), a unit of its own as Iowa's DHS row is and not drawn on the map; and `vt:state`, the State Total row (`state_total`). The 15 rows above State Total sum to it on all four counts in all 18 copies. The measures are households, persons (Recipients), `persons_children` (Children Under 18, printed, so not `derived`) and `benefits_usd`; the Allotments Percentage column is not read.

Each archived copy is the live file of its day (the copy of 2026-12-04, and the seven Wayback captures) or a version SharePoint kept (versions 43.0 to 52.0). Each month has one copy today. When DCF uploads, the month it replaces is archived again as a version, and the newer copy is read, by when each copy was the current file: a version from the time SharePoint created it (the feed's `Created`, which the fetch log's note keeps), the live file from the time it was fetched and a capture from the time it was taken (`parse/vt.py`, `ranks`). A capture therefore never outranks a version created after it was taken, even one archived the same day.

`fetch vt` is to join the weekly scheduled fetch: that is decided and not yet done, and issue #7 tracks it. Until then it is run by hand. A month is lost only if no fetch runs between its upload and its eleventh successor's (section 6).

## 1. Index and file discovery

- Landing page: https://dcf.vermont.gov/esd/data, which redirects (200) to https://dcf.vermont.gov/esd/resources/data ("Benefits Data"). Under 3SquaresVT it links four PDFs on the state's public SharePoint, all in `https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Reports/`:
  - "Monthly Report by County": https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Reports/3SqVT-County.pdf
  - "Monthly Report by District Office": https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Reports/3SqVT-District.pdf
  - "Monthly Participation Report": https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Reports/3SqVT-Participation-Report.pdf (statewide)
  - "Participation and Benefits": https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Reports/3SVT-Participation-Benefits.pdf (statewide, by state fiscal year)
  - It also links "Vermont cities/towns", https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Reports/Towns-County-District.pdf (`Last-Modified: Thu, 16 Jun 2022`), a lookup table from town to county to district office.
- **Each file name is fixed and the file is overwritten every month.** The live site shows only the latest month. Headers for `3SqVT-County.pdf` on 2026-10-15: `Last-Modified: Mon, 05 Oct 2026 11:43:05 GMT`, `ETag: "{96CCB1CB-DE61-4720-A52C-4B07AD65B2CB},51"`. The `,51` is the SharePoint version number. On 2026-12-04 the ETag ended `,53` and `Last-Modified` was `Tue, 24 Nov 2026 15:41:54 GMT` (October 2026). The fetch log shows three downloads of that file within 92 seconds (04:50:10, 04:51:24 and 04:51:42 UTC) with the same bytes: the file changes only when DCF uploads.
- **Past months are in the SharePoint version history, which anonymous users can read.**
  - The REST call `https://outside.vermont.gov/dept/DCF/_api/web/GetFileByServerRelativeUrl('/dept/DCF/Shared%20Documents/ESD/Reports/3SqVT-County.pdf')/Versions` returned 200 (`application/atom+xml`, 11,074 bytes) to the project agent. It lists 10 prior versions, 41.0 to 50.0 on 2026-10-15 and 43.0 to 52.0 on 2026-12-04. Each entry has `d:ID`, `d:VersionLabel`, `d:Created`, `d:Length` and `d:Url`. The feed's own bytes differ on every request (its `<id>` and `<updated>` elements are made for the request), though the versions it lists do not.
  - Each `d:Url` has the form `_vti_history/<ID>/Shared Documents/ESD/Reports/3SqVT-County.pdf`, where ID = 512 × major version (41.0 → 20992 … 50.0 → 25600). Each URL fetched with 200 as `application/pdf`, for example https://outside.vermont.gov/dept/DCF/_vti_history/25600/Shared%20Documents/ESD/Reports/3SqVT-County.pdf (July 2026). A version keeps its ID and address while it is kept: 43.0 was 22016, created 2026-01-20, on both dates.
  - The same call for `3SqVT-District.pdf` also returns versions 41.0 to 50.0, created at the same times.
  - This route is not linked from DCF's pages. It is a standard SharePoint feature that the server serves without authentication. It is the only source for most of the post-baseline months (§5). Decided 2026-12-04: the versions are archived (§6, *Undocumented route*). `https://outside.vermont.gov/robots.txt` answered 404 on 2026-12-04 (its 101-byte body is the text of an HTTP 200 header block, with no robots directives), so the site states no rule for any agent on `/dept/DCF/`, `_api` or `_vti_history`.
- The version history only keeps the **last 10 major versions**. On 2026-10-15 the oldest was 41.0 (August 2025, created 2025-10-02); July 2025 (version 40, by sequence) had already been dropped and survives in the Wayback Machine (§5). On 2026-12-04 the oldest was 43.0 (December 2025): 41.0 and 42.0 dropped out with the uploads of 2026-11-03 and 2026-11-24.

## 2. Format

PDF only, one page. Each file is a Word document saved with "Microsoft: Print To PDF". PDF metadata `Title` is `Microsoft Word - <YYYY-MM>.docx`, for example `Microsoft Word - 2026-08.docx`. pdfplumber extracts clean text with one line per unit. Counts have no thousands separators and dollars have `$` and commas. There is no Excel, CSV or dashboard for the county series. The statewide Participation Report is made from an `.xlsx` (metadata `3SVT Participation Report.xlsx`), but only the PDF is published.

## 3. Geography

- **County report**: 14 rows, `ADDISON COUNTY` … `WINDSOR COUNTY`, one for each of Vermont's 14 counties, in alphabetical order. They map one to one onto Census counties. They are followed by `UNKNOWN COUNTY`, which has no FIPS code (94 households and 167 recipients in August 2026), and `State Total`. In all 18 county files archived on 2026-12-04 (§5), the 15 rows above the total sum exactly to `State Total` on households, recipients, children and allotments. (The 17 files read on 2026-10-15 did too; one of them, August 2025, is now lost.)
- **District report**: 12 DCF district offices: ST. ALBANS, BURLINGTON, HARTFORD, ST. JOHNSBURY, BRATTLEBORO, BARRE, NEWPORT, RUTLAND, SPRINGFIELD, BENNINGTON, MORRISVILLE, MIDDLEBURY. These are followed by `UNKNOWN DISTRICT` and `State Total`. Districts cut across county lines; `Towns-County-District.pdf` shows, for example, Orange County towns split between Hartford (Bradford) and Barre (Braintree, Brookfield), and Essex County towns assigned to Newport (Averill, Bloomfield, Brighton). Use the county report; the district report is useful only as a cross-check of the state total.

## 4. Measures

County report header, verbatim as extracted: "3SquaresVT" / "Households, Recipients and Benefits" / "By Vermont County for August 2026" / "Children Monthly Allotments" / "Households Recipients Under 18 Allotments Percentage". The columns are:

- `Households` (households)
- `Recipients` (persons)
- `Children Under 18` (persons under 18)
- `Monthly Allotments` (benefit dollars, whole USD)
- `Allotments Percentage` (the county's share of the state allotment)

District report columns: "Households Recipients Benefits" (no children column).

Footer on both: "These figures are not fully reconciled with accounting totals." / "Prepared by the Economic Services Division" / "Vermont Dept for Children and Families - 9/16/2026". The district report spells out "Vermont Department for Children and Families".

**Cash-Out.** The statewide Participation Report ("3SquaresVT and Cash-Out Participation and Issuance", "Month Prepared: September 2026") splits households, recipients and dollars into `EBT` and `CO` (Cash-Out). For August 2026 it gives TOTAL recipients 58,411 (40,367 EBT + 18,044 CO). That equals the county report's State Total Recipients of 58,411, so the county figures include Cash-Out participants. The household totals differ slightly: 36,419 in the Participation Report against 36,424 in the county report.

## 5. Months

All months below were read from the title line "By Vermont County for <Month> <YYYY>". Each title agrees with the `Microsoft Word - YYYY-MM.docx` metadata. The table is as of 2026-12-04; the archived copies are listed under *Archive* below.

| month | where found | State Total households / recipients / allotments |
|---|---|---|
| 2023-04 | Wayback 20230612050934 | 41513 / 70766 / $13,206,222 |
| 2024-09 | Wayback 20241102135413 | 38869 / 64886 / $12,448,994 |
| 2024-12 | Wayback 20250207135654 | 39292 / 65525 / $12,756,957 |
| 2025-01 | Wayback 20250321081715 | 39482 / 65808 / $12,717,485 |
| 2025-04 | Wayback 20250529090431 | 39354 / 64938 / $12,531,916 |
| **2025-07** | Wayback 20250902005414 | 38759 / 63852 / $12,379,870 |
| ~~2025-08~~ | **lost**: version 41.0 (ID 20992, created 2025-10-02), read on 2026-10-15 and dropped from the version history on 2026-11-03; no Wayback capture, no copy kept | 38715 / 63744 / $12,406,743 (as read on 2026-10-15) |
| 2025-09 | Wayback 20251031190501 (192,689 bytes); version 42.0 (21504, 2025-10-30) dropped on 2026-11-24 | 38616 / 63480 / $12,328,167 |
| 2025-12 | version 43.0 (22016, 2026-01-20) | 37783 / 61409 / $12,093,382 |
| 2026-01 | version 44.0 (22528, 2026-03-10) | 37779 / 61272 / $12,056,533 |
| 2026-02 | version 45.0 (23040, 2026-04-13) | 37782 / 61039 / $11,941,052 |
| 2026-03 | version 46.0 (23552, 2026-05-06) | 36768 / 59305 / $11,541,914 |
| 2026-04 | version 47.0 (24064, 2026-06-05) | 36572 / 58866 / $11,507,578 |
| 2026-05 | version 48.0 (24576, 2026-06-30) | 36485 / 58742 / $11,458,886 |
| 2026-06 | version 49.0 (25088, 2026-08-04) | 36448 / 58520 / $11,436,563 |
| 2026-07 | version 50.0 (25600, 2026-09-03) | 36469 / 58465 / $11,423,397 |
| 2026-08 | version 51.0 (26112, 2026-10-05; footer date 9/16/2026) | 36424 / 58411 / $11,425,432 |
| 2026-09 | version 52.0 (26624, 2026-11-03; footer 10/16/2026) | 36492 / 58626 / $11,443,080 |
| 2026-10 | live file (version 53, `Last-Modified` 2026-11-24; footer 11/16/2026) | 36606 / 58770 / $12,006,504 |

- Earliest seen: April 2023 (Wayback). Latest: October 2026 (live, 2026-12-04).
- **July 2025 is present**, but only in the Wayback Machine. Wayback has the full one-page county table for it.
- **2026**: January through October are present, all except October from the version history.
- **Gaps in Jan 2023 to Aug 2026**:
  - Not found anywhere: 2023-01 to 2023-03, 2023-05 to 2024-08, 2024-10, 2024-11, 2025-02, 2025-03, 2025-05, 2025-06, 2025-08, 2025-10 and 2025-11: 28 of the 46 months from January 2023 to October 2026.
  - **August 2025 was lost between October and December 2026.** It was read from version 41.0 on 2026-10-15 (the row above), but the copies went to `/tmp` and none survives; the version history dropped it on 2026-11-03, and Wayback never captured it. Only FNA's statewide figure remains.
  - The **district** report fills two of these at district level only: June 2023 (Wayback 20230805181149) and February 2025 (Wayback 20250325215522).
- **October and November 2025.** The version history has no version between 42.0 (September 2025, created 2025-10-30) and 43.0 (December 2025, created 2026-01-20), and Wayback has no capture between 20251031 and 20260717. The two months are not found anywhere; they appear never to have been posted as their own versions, but the cause is unconfirmed. The FNA state file shows odd Vermont benefit figures for those months ($8,090,953 and $16,823,029).
- Wayback CDX (`http://web.archive.org/cdx/search/cdx?url=outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Reports/3SqVT-County.pdf&output=json`) holds 7 captures with status 200, from 20230612 to 20251031, each a different month. It also holds one 301 at 20260717011125, which Wayback replays as a 302 to the 20251031 capture. The district file has 8 captures with status 200 (20230612 to 20251031). Unchanged on 2026-12-04.

### Archive

`snap-panel fetch vt --wayback` (`fetch/vt.py`) archived 18 files on 2026-12-04, one per month, each with the month read from its page in the fetch log's `note`, plus the version feed (`versions.xml`) and the CDX listing (archive commit `fbd697c` in `nathancrtr/snap-county-panel-sources`, 3.76 MB):

- the live file, `vt/2026-12-04/3SqVT-County.pdf` (October 2026);
- the 10 versions the feed listed, `vt/2026-12-04/version-<label>_3SqVT-County.pdf` (43.0, December 2025, to 52.0, September 2026), each logged against the `_vti_history/<ID>/...` address that served it;
- the 7 Wayback captures, under their capture dates as `<timestamp>_3SqVT-County.pdf` (April 2023 to September 2025).

A rerun stores nothing until DCF uploads: the live file is deduplicated by its bytes, the feed is stored only when the versions it lists change, and a version or capture already archived is not requested again. When DCF uploads, the new live file is stored and the month it replaces is stored again as a new version, at its `_vti_history` address. Months now archived: 2023-04, 2024-09, 2024-12, 2025-01, 2025-04, 2025-07, 2025-09, 2025-12 and 2026-01 to 2026-10.

## 6. Hazards

- **Overwritten in place.** One fixed URL per report. A month not archived before the next upload survives only in the version history, and only for 10 more months.
- **Version-history retention of 10 major versions.** Version 41.0 (August 2025) was dropped when the September 2026 report was uploaded (2026-11-03), before it was archived. December 2025 onward were archived on 2026-12-04 (§5, *Archive*); a month now survives the overwrite only if `fetch vt` runs between its upload and its eleventh successor's (version 41.0 went when 52 was uploaded). DCF uploaded twice in November 2026 (the 3rd and the 24th). There may be minor or unpublished versions that the `/Versions` feed does not show; this was not checked.
- **Undocumented route.** `_api/.../Versions` and `_vti_history/` are not linked from DCF and could be locked down without notice. Settled 2026-12-04: `fetch vt` uses them, and logs each version against the `_vti_history` address that served it. It refuses a version whose size differs from the feed's `d:Length` and any DCF response that came through a redirect, so a dropped version's address answered with the current file cannot be archived as that version; all ten versions archived on 2026-12-04 have the size the feed lists. Once the live file is fetched every month, the route matters only for the backlog.
- **Fetching.** No blocking. Every `outside.vermont.gov` and `dcf.vermont.gov` request returned 200 to the project agent, on 2026-10-15 and on 2026-12-04; a browser agent also returned 200 on the county PDF. `fetch vt` sends only the project agent. `web.archive.org` refused plain HTTP on port 80 for a few minutes ("Failed to connect … port 80"); the same requests over https succeeded. On 2026-12-04 its CDX server answered one request 503, so `fetch vt` retries the listing.
- **Lag.** The August 2026 report is dated 9/16/2026 in its footer but was uploaded 2026-10-05. Versions are uploaded 3 to 8 weeks after the benefit month ends (September 2026 on 2026-11-03, about 5 weeks; October 2026 on 2026-11-24, about 3.5).
- **"Not fully reconciled with accounting totals."** Compared with the FNA state file (`FY25.xlsx` / `FY26.xlsx` from `data/raw/fns_state_monthly/2026-10-02/snap-zip-fy69tocurrent-9.zip`, read without copying it):
  - **Recipients** equal FNA persons exactly in every month compared: July 2025 63,852; December 2024 65,525; December 2025 61,409; January 2026 61,272; June 2026 58,520.
  - **Households** run 3 to 11 above FNA in all 16 months compared, against the FNA file the panel reads (archived 2026-12-03): July 2025 38,759 against 38,755; March 2026 36,768 against 36,760; September 2024 38,869 against 38,858.
  - **Allotments** differ from FNA in both directions, by up to about 2%: July 2025 $12,379,870 against $12,312,247; March 2026 $11,541,914 against $11,335,980; February 2026 $11,941,052 against $11,941,516.
- **Cash-Out is included** (§4). FNA persons equal the county total, so FNA counts Cash-Out too.
- No small-cell suppression; every cell is filled in every file seen. `UNKNOWN COUNTY` is a non-geographic remainder (65 to 113 households in the 18 archived copies).
- The statewide Participation Report's text layer splits numbers ("JUL 1 9,556 … 4 0,434"), as New Jersey's does. This does not affect the county file.

## 7. Download check

`3SqVT-County.pdf` (live, August 2026, 240,526 bytes) via curl with the project agent; 1 page. Full text:

```
3SquaresVT
Households, Recipients and Benefits
By Vermont County for August 2026
Children Monthly Allotments
Households Recipients Under 18 Allotments Percentage
ADDISON COUNTY 1471 2305 632 $446,450 4%
BENNINGTON COUNTY 2744 4553 1343 $881,595 8%
...
CHITTENDEN COUNTY 6788 10847 3329 $2,212,868 19%
...
WINDSOR COUNTY 3082 4891 1348 $947,476 8%
UNKNOWN COUNTY 94 167 58 $31,116 0%
State Total 36424 58411 16762 $11,425,432 100%
These figures are not fully reconciled with accounting totals.
Prepared by the Economic Services Division
Vermont Dept for Children and Families - 9/16/2026
```

The July 2025 Wayback capture (https://web.archive.org/web/20250902005414id_/https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Reports/3SqVT-County.pdf, 192,636 bytes) has the same layout. Two of its lines: "ADDISON COUNTY 1554 2505 695 $472,455 4%" and "State Total 38759 63852 18689 $12,379,870 100%". Also downloaded: the 10 `_vti_history` versions (192,650 to 239,965 bytes), the district PDF (237,620 bytes) and the 8 district captures in Wayback. On 2026-10-15 all went to `/tmp` and nothing was archived; none of those copies survives. That is how August 2025 (version 41.0) was lost (§5). The county versions 43.0 to 50.0 among them, and the county captures, were archived on 2026-12-04 from the site (§5, *Archive*); the district files were not.

## Parser brief

(Written 2026-12-04, before the parser. `parse/vt.py` follows it, with these additions: a copy ranks by when it was the current file, not by its label and archive date as step 1 has it (a version by its `created` time, the live file by the time it was fetched, a capture by the time it was taken; decided 2026-12-04 after review, since a capture taken earlier on the day a fetch archives a revision of its month outranked the revision; of a version and a capture or the live file taken in the same second, the version ranks higher, as the site's own record of the file, and a capture and the live file of the same second that differ stop the parse); two copies of one month that rank alike and print it differently stop the parse; the window starts at the first month any copy reports, `FIRST_MONTH`, and the months in it that no copy reports are named in `ABSENT_MONTHS`, the parse stopping when the archive and that list disagree; and the page is refused unless it is one page whose title, header, 16 rows in printed order and footer line are as below.)

When a month is skipped (DCF never posts it, or it leaves the version history before a fetch archives it), the next month archived after it makes `parse vt` stop, naming the month and saying that `ABSENT_MONTHS` gains it once someone has confirmed the copy is lost. Until someone answers it, this refusal stops the post-merge site refresh (`scripts/refresh-site-data.sh`) for every state, since the refresh stops when any parser fails. That is wanted: a month DCF published and no copy holds is lost for good, and it should not pass quietly into the panel as a null.

1. Discover: done by `fetch vt` (§5, *Archive*). The archive's layout does not fit `commands/_util.py` `files_in_vintage`: the captures sit under their capture dates and the versions and live file under the fetch date, so the first vintage holds 11 of the 18 PDFs; and a weekly rerun logs one line (the live file, `stored: false`) where the first fetch logged eleven, which `files_in_vintage` refuses as a fetch that stopped partway. So `parse vt`:
   - reads the whole fetch log, as Virginia, Maryland and Indiana do (`commands/va.py`, `commands/md.py`), every `vt` line whose path ends `.pdf`;
   - drops the repeated unchanged lines (`stored: false`, the same path as an earlier line), keeping one record per archived file;
   - takes each file's month from its page, as in step 2, not from the log's `note`;
   - where a month has two copies, prefers the higher version: a `version-<label>` file by its label, with the live file newer than every version stored on or before its fetch date. Once a new upload lands, the month it replaces is archived twice, as the live file and then as a version, with the same bytes expected; order by version, not by `fetch_date`, since two versions of one month fetched in one run share a date.
   - The protection against a partial fetch is the fetcher's: it raises on any refusal or failed DCF request.
2. Month: parse `By Vermont County for <Month> <YYYY>` from line 3. Assert it agrees with the PDF metadata `Title` `Microsoft Word - <YYYY-MM>.docx`. Never use upload or capture dates as the month.
3. Rows: regex `^([A-Z ]+ COUNTY|State Total) (\d+) (\d+) (\d+) \$([\d,]+) (\d+)%$`. Expect exactly 14 named counties plus `UNKNOWN COUNTY` plus `State Total`. Strip ` COUNTY` and map names to FIPS 50001 … 50027 (odd codes; the 14 Vermont rows of `data/raw/census_county_codes/*/national_county2020.txt`, Addison 001 to Windsor 027).
4. `UNKNOWN COUNTY` is a non-geographic remainder unit with `county_fips` null. `State Total` is the state row. Assert that the 15 rows sum to it on all four count columns.
5. Measures:
   - `households`
   - `persons`
   - `persons_children` (Children Under 18)
   - `benefits_usd` (Monthly Allotments)
   Drop the percentage column.
6. Months to expect from the archive of 2026-12-04: 2023-04, 2024-09, 2024-12, 2025-01, 2025-04, 2025-07, 2025-09, 2025-12, and 2026-01 to 2026-10, a total of 18. Flag the gaps listed in §5. Do not interpolate.
