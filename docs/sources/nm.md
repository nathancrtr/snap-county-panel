# New Mexico (nm) — source verification

Checked 2026-10-15 UTC.

## 1. Index and file discovery

- Landing page: https://www.hca.nm.gov/public-information-and-communications/monthly-statistical-reports/ ("Monthly Statistical Reports", New Mexico Health Care Authority, formerly the Human Services Department; https://www.hca.nm.gov/lookingforinformation/monthly-statistical-report/ redirects there). It has year headings 2026 back to 2013. The HTML holds no file links. Under each heading is an empty `<div class="rf-table" data-public=1 data-account-guid="6c91aefc960e463485b3474662fd7fd2" data-folder-id="…" data-widget-id="…">` that a third-party script fills in ("RealFile", https://prod.realfile.rtsclients.com/js/rf-tables.js and https://prod.realfile.rtsclients.com/js/rf_sdk.js).
- File lists come from a JSON API (200 with the project agent, no key):
  `https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/GetWidgetFiles?widgetId=<widget>&folderId=<folder>&rootFolderId=<folder>&accountGUID=6c91aefc960e463485b3474662fd7fd2`
  It returns `data.files[]` with `name` ("August 2026"), `uploaded` (epoch ms), `type` ("pdf") and `fileId`.
- Download link: `https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/GetWidgetFileLink?fileId=<fileId>&widgetId=<widget>&accountGUID=6c91aefc960e463485b3474662fd7fd2` returns `data` = `https://api.realfile.rtsclients.com/PublicFiles/<accountGUID>/<fileId>/<name URL-encoded>`. That URL works directly; it is not signed and does not expire, as far as seen.
- Widget and folder ids by year (taken from the landing page):

  | year | widget id | folder id | files listed |
  |---|---|---|---|
  | 2026 | cf8e7329-d47d-4fc5-a859-d8ba56320c3e | a86f953c-15a8-43ab-889c-9e6250cb131f | January 2026 … August 2026 (8) |
  | 2025 | 739f2004-9f2b-4757-a7d6-d803650a2154 | 7ff8fc91-02e4-4e9b-b781-01e86f48ab8d | January 2025 … December 2025 (12) |
  | 2024 | 28fbc7c6-946a-4db3-8f75-755ff23c7e01 | 55062968-f36d-4c04-8bca-472df42bee90 | "January" … "December" (12; no year in the name) |
  | 2023, 2022, 2021 | none | 1eb2128e-…, 5de513cd-…, d874d4fc-… | the API answers `{"status":"error","message":"Could not find widget."}` |
  | 2020 … 2013 | present | present | old `January.pdf` … files, all uploaded 2020-12-18 |

- Examples: August 2026 (latest) https://api.realfile.rtsclients.com/PublicFiles/6c91aefc960e463485b3474662fd7fd2/0cf99c12-6240-4618-9522-89b9fb80d947/August%202026 ; July 2025 https://api.realfile.rtsclients.com/PublicFiles/6c91aefc960e463485b3474662fd7fd2/575300e4-ef3d-4fc8-8eb6-03b6c7b070d5/July%202025 ; January 2024 https://api.realfile.rtsclients.com/PublicFiles/6c91aefc960e463485b3474662fd7fd2/370903ed-9d7c-447d-89ba-5861ab9c808d/January .
- Reliable discovery: scrape the landing page for `data-widget-id`/`data-folder-id` pairs, call `GetWidgetFiles` for each one, and take the year from the heading. The 2024 file names carry no year.

## 2. Format

PDF only, 68 pages (69 in January 2024): the agency-wide *Monthly Statistical Report* covering Medicaid, SNAP, TANF, GA, LIHEAP and child care. pdfplumber extracts the tables cleanly, one line per row. Chart axis labels come out reversed ("22-luJ 22-guA …"), and some timeliness tables are letter-spaced ("O ct- 2 5"). Neither affects the SNAP caseload table. No Excel or CSV.

## 3. Geography

- **Not counties.** The SNAP table is "SNAP Cases by Field Office" (PDF page 21 in January 2024, July 2025, August 2025 and August 2026). It has 34 Income Support Division offices plus "Centralized Units" and "Statewide Total". The 35 rows sum exactly to the Statewide Total in all four files checked (235,792; 249,670; 249,815; 249,952).
- Offices are named for 27 of New Mexico's 33 counties (county list from the Census code file archived at `data/raw/census_county_codes/2026-10-02/national_county2020.txt`). Bernalillo has four offices (Northeast, Northwest, Southeast, Southwest), Doña Ana three (East, South, West), Eddy two (Artesia, Carlsbad) and Valencia two (North, South). **Catron, De Baca, Harding, Los Alamos, Mora and Union have no office row.**
- The counts are cases *assigned to an office*, not cases by county of residence. Hidalgo County ISD has 9 cases in July 2025 and Roosevelt County ISD 46. In the January 2024 report, Jan-23 → Jan-24 moves are Sierra 0 → 2,777, Torrance 543 → 1,943, Valencia South 39 → 1,242 and Southeast Bernalillo 3,908 → 7,154, which is caseload reassignment, not population change. Even aggregated to county names, the units cannot be mapped one to one onto Census counties.
- PDF page 22, "SNAP Cases by Region", has 5 regions ("Region 1 - NW" … "Region 5 - SW") plus Centralized Units.

## 4. Measures

- Page 21 header (verbatim, August 2026): "SNAP Cases by Field Office" / "Percent Change" / "Aug-25- Jul-26-" / "Office Aug-25 Jul-26 Aug-26 Aug-26 Aug-26". The columns are the same month a year earlier, the prior month, the current month, then % change on the year and % change on the month. The title carries footnote 6: "ASPEN Report DQ-180: Length of Time Cases are Open (for reporting month)" (References, PDF page 65).
- **Cases only** (households). No persons and no benefit dollars by office.
- Statewide only (PDF page 3, "Program Summary"): SNAP "Expenditures5", "Cases6", "Recipients7" (persons, from "ASPEN Report EY-180: Individual Demographics by State and Age"), "Adults", "Children". For July 2025: cases 249,670, recipients 459,088. That is the FNA-independent statewide figure, and it is not a panel source.
- Other by-office SNAP tables (not counts of participants): initial applications approved/denied/withdrawn, disposition rates, expedite timeliness, renewals.

## 5. Months

- Live monthly reports: January 2024 to August 2026, no gaps (2024: 12, 2025: 12, 2026: January to August). The August 2026 report was uploaded 2026-10-08.
- July 2025: present (Statewide Total 249,670 cases).
- 2026: January to August present.
- 2021 to 2023: headings exist but have no widget, so nothing can be listed. The archived landing pages of 2023-12-18 (hsd.state.nm.us) and 2024-06-15 (hca.nm.gov) show the same widget-less folders for 2021 to 2023. However, every report carries a year-ago column, so **January to December 2023 office counts can be recovered from the year-ago column of the twelve 2024 reports**. The January 2024 report gives Jan-23 (statewide 255,089); the other eleven 2024 reports were not opened, so February to December 2023 by this route is expected but unconfirmed.
- Wayback (CDX): `api.realfile.rtsclients.com/PublicFiles/6c91aefc960e463485b3474662fd7fd2` has 1,064 distinct URLs. Filtering for month-named or "statistical"/"MSR" names found only one MSR, February 2024 (fileId 3a05a98a-…, captured 2025-05-13). The old HSD store `hsd.state.nm.us/wp-content/uploads/FileLinks/` holds MSRs from 2018 to February 2021 (`MSR_February_2021.pdf`, captured 2021-06-16), with nothing for 2022 or 2023. Those files were not opened.

## 6. Hazards

- Fetch: no blocking. 200 with the project agent for the landing page, the API, the PDFs and Wayback, so the browser agent was not needed. The file lists depend on a third-party AWS API Gateway endpoint and on widget ids embedded in the page. The 2021 to 2023 folders are already broken this way, which suggests the setup is fragile.
- Upload timestamps suggest late posting or replacement in place. April, May and June 2026 all show 2026-08-26 14:23, and October 2024 shows 2025-03-26, after November and December 2024. Whether a replacement keeps its `fileId` is unknown. Archive by content hash.
- Revisions: the August 2025 value in the August 2026 report matches the August 2025 report (statewide 249,815; Northeast Bernalillo 23,380; Santa Fe 13,962). That is one comparison only.
- Office reassignments (see §3) make office series discontinuous. Zeros appear in active offices (Jan-23: Guadalupe 0, Roosevelt 0, Sierra 0).
- Definitions: cases are from ASPEN DQ-180 "for reporting month". It is unconfirmed whether that is a month-end count or how it compares with FNA households. A state-funded "State SNAP Supplement" is reported separately (PDF page 41: e.g. Jul-25 31,152 cases, $1,774,905; "During the month of November 2025 NMHCA issued $28,086,121 in state funded food benefits"). It is not known whether the field-office cases include supplement-only cases.
- No small-cell suppression seen (single-digit counts are printed).
- Other HCA county material is not usable. The HCA Data Book's "Percent of Households Receiving Food Stamps/SNAP … NM Counties" (https://www.hca.nm.gov/data-book-2025-food-security-indicators/) links to Census ACS table S2201, which is survey-based and annual. The Data Book's Power BI "HCA Interactive Customer Map" (https://www.hca.nm.gov/2025-data-book/) was not opened; it is JS-rendered and has no export.

## 7. Download check

`August 2026` (1,317,386 bytes, `application/pdf`, 68 pages) was downloaded with curl and the project agent from the PublicFiles URL above. Page 1 reads "Monthly Statistical Report", "August 2026". Page 21 reads:

```
6
SNAP Cases by Field Office
Percent Change
Aug-25- Jul-26-
Office Aug-25 Jul-26 Aug-26 Aug-26 Aug-26
Chaves County ISD 8,573 8,365 8,403 -1.98% 0.45%
...
Hidalgo County ISD 8 12 14 75.00% 16.67%
...
Northeast Bernalillo County ISD 23,380 21,862 22,016 -5.83% 0.70%
...
South Dona Ana ISD 10,151 9,854 9,832 -3.14% -0.22%
...
Centralized Units 0 0 0 N/A N/A
21
Statewide Total 249,815 247,364 249,952 0.05% 1.0%
```

Also downloaded: `July 2025` (1,676,763 bytes), `August 2025` (1,537,085 bytes) and `January` 2024 (1,890,186 bytes). July 2025's header wraps differently: "Jul-24-Jul- Jun-25-" / "Office Jul-24 Jun-25 Jul-25 25 Jul-25". Its first data line is "Chaves County ISD 8,846 8,551 8,572 -3.10% 0.25%" and its last is "Statewide Total 260,361 249,433 249,670 -4.11% 0.1%".

## Parser brief

Only build this if field-office cases are wanted (status `partial`):

1. Discovery: scrape the landing page for widget/folder ids, call `GetWidgetFiles`, take the year from the heading and the month from `name`, then fetch `PublicFiles/<account>/<fileId>/<name>`.
2. Find the page whose text contains "SNAP Cases by Field Office". Check the report month against page 1 ("Monthly Statistical Report" / "<Month> <YYYY>").
3. Row regex: `^(.+? ISD|Centralized Units) ([\d,]+) ([\d,]+) ([\d,]+) (\S+) (\S+)$`. The third number is the current month and the first is the year-ago month (use it to backfill 2023 from the 2024 reports). Assert the 35 rows sum to "Statewide Total".
4. Measure: `households` (cases) by office only. Any county roll-up (Bernalillo = 4 offices, Doña Ana = 3, Eddy = 2, Valencia = 2; six counties absent) is office assignment, not residence. Flag it, and do not treat it as county participation.
