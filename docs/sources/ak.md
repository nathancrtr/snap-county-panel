# Alaska (ak) — source verification

Checked 2026-10-15 UTC (evening of 2026-10-14 US).

**Result: no sub-state monthly SNAP counts found.** The Department of Health,
Division of Public Assistance (DPA), administers SNAP. It publishes one
statistical product, the "DPA Dashboard", a 6-page PDF. That PDF gives SNAP
recipients only as a single statewide number. Its six regional counts ("Alaskans all
over the state receive assistance") are recipients of all DPA programs
combined, Medicaid included, not SNAP. No county (borough or census area),
office or region table of SNAP persons, households or benefits turned up on
the live site, on the state's ArcGIS hub, or in the Wayback Machine's copies
of the old DPA site. Status `unverified`. The yearly borough figures that Census
publishes (§6) are adjusted inputs to its SAIPE model, not DPA's counts, so the
README keeps Alaska among the states whose agency publishes nothing below the
state (confirmed 2026-12-08).

## 1. Index and file discovery

- Old SNAP page https://health.alaska.gov/dpa/Pages/snap/default.aspx 301s to
  https://health.alaska.gov/en/services/division-of-public-assistance-dpa-services/snap-nutrition-assistance/
  (200). That page links press releases, the COLA memo and benefit standards
  (`/media/wzalr0op/alaska-snap-standards.pdf`, `/media/apzdxrwr/snap-fy-2027-cola-memo.pdf`).
  It links no caseload data.
- The DPA page https://health.alaska.gov/en/division-of-public-assistance/
  (200) has a card "DPA Dashboard" linking
  https://health.alaska.gov/media/b54gx4ic/dpa-dashboard.pdf . It has a second card,
  "Medicaid Enrollment Dashboard" (https://apps.alaskamedicaidforecasting.net/dashboard/),
  and `/media/kk5orhkc/medicaid-enrollment-monthly-snapshot.pdf`. Neither was
  opened, since both are Medicaid.
- https://health.alaska.gov/en/topics/research-and-statistics/ (200) links
  the same Medicaid items, the DPH data hub
  (https://dph-data-hub-alaska-dhss.hub.arcgis.com/) and health-data pages. It has
  no SNAP data link.
- The old dashboard page https://health.alaska.gov/dpa/Pages/Dashboard.aspx is
  404 now. Wayback has a 200 capture of it from 2022-07-05.
- The DPH ArcGIS hub search API,
  `https://dph-data-hub-alaska-dhss.hub.arcgis.com/api/search/v1/collections/all/items?q=SNAP&limit=20`,
  answered 200 with `numberMatched` 0. A request to the same path on
  `gis.data.alaska.gov` was answered with a 301 that was not followed, so
  that portal was not searched.
- One URL holds the dashboard. It is a single file name that is replaced in
  place, at uneven intervals (see §6), so there is no per-month URL pattern and
  no assurance that every month is posted.

## 2. Format

PDF, Word-generated: `Creator` "Microsoft® Word for Microsoft 365",
`Author` "hss.dparesearch@alaska.gov", `Title` "DPA Dashboard". Pages 1 and 2
are one image each (512×655 and 512×667 px) with no text layer. They are the
graphic dashboards for two months, with a bar chart, pie charts and a map of
the six regions. Pages 3–4 and 5–6 are text-only versions of the same two
months, as bullet lists that pdfplumber extracts cleanly. No xlsx, csv or HTML
table was found.

## 3. Geography

- **SNAP: statewide only.** The only SNAP count is one figure under
  "Recipients in each program".
- The regional block ("Alaskans all over the state receive assistance")
  has six regions: `Anchorage/Mat-Su`, `Gulf Coast`, `Interior`, `Northern`,
  `Southeast`, `Southwest`. These count recipients of "the APA, ATAP, GA, HAP,
  IA, ME, SB, SNAP and WIC programs" together. Each region would span several
  of Alaska's boroughs and census areas, but the dashboard does not define
  which. Region membership was not confirmed.
- The three SNAP benefit areas (`SNAP Urban`, `SNAP Rural 1`, `SNAP Rural 2`)
  carry only an average benefit per person, not a count. The PDF's "SNAP
  Regions" hyperlink goes to http://dpaweb.hss.state.ak.us/manuals/fs/addenda/addendum_1.htm
  (not fetched).

## 4. Measures

From the text pages of `dpa-dashboard.pdf` (fetched 2026-10-15), headings verbatim:

- "Alaskans all over the state receive assistance:": unduplicated persons,
  all programs, by region.
- "Recipients in each program:", e.g. "• SNAP: 69,649": persons, statewide.
  The note under it reads "Individuals may receive assistance from multiple
  programs and be duplicated here."
- "Applications received:", e.g. "• SNAP: 2,815": "new applications for
  benefits received during the month".
- "Work Completed:", e.g. "• SNAP: 4,261": "case determinations made
  (applications and renewals approved or denied) during the month".
- "Average benefit per person:", e.g. "• SNAP Urban: $ 214.05", "• SNAP
  Rural 1: $ 297.30", "• SNAP Rural 2: $ 386.67".
- No SNAP households and no SNAP benefit dollars anywhere in the PDF.
- Demographic age bands ("Clients 0-18" … "Clients 65+") cover all DPA
  recipients, not SNAP.

## 5. Months

- The live file holds two months: "August 2026 Preliminary" (page 3) and
  "June 2026 Final" (page 5). In June 2026 Final, SNAP is 70,137 and the
  regions total 234,990.
- Wayback capture of the same URL, 2025-11-16
  (`http://web.archive.org/web/20251116044427id_/https://health.alaska.gov/media/b54gx4ic/dpa-dashboard.pdf`,
  1,098,247 bytes): "2025 September Preliminary" (SNAP 65,022) and **"2025 July
  Preliminary" (SNAP 67,313; Anchorage/Mat-Su 131,601, Gulf Coast 26,699,
  Interior 27,074, Northern 11,075, Southeast 20,358, Southwest 24,577 for all
  programs)**. That is the only edition the Wayback Machine holds at this URL
  (`http://web.archive.org/cdx/search/cdx?url=health.alaska.gov/media/b54gx4ic/dpa-dashboard.pdf&collapse=digest&output=json`).
- The older URL `https://health.alaska.gov/dpa/Documents/dpa/Dashboard/DPA-Dashboard.pdf`
  has 13 distinct captures from 2022-07-21 to 2024-11-12, then a 301
  (2025-04-24) and a 404 (2025-08-09). Its `DPA-Dashboard-text-only.pdf`
  sibling has 12 from 2022-07-21 to 2024-11-12, then a 301 (2025-04-27). These
  were not opened. They are statewide SNAP at best and cover a few scattered
  months only.
- July 2025 and 2026 months therefore exist only as statewide SNAP figures, so
  no county months were found at all.

## 6. Hazards

- **Fetching:** every request with the project agent returned 200 or a normal
  redirect. The site sits behind Cloudflare (`server: cloudflare`, a `__cf_bm`
  cookie), but no challenge was served, so the browser agent was not needed.
- **Overwritten in place:** the dashboard is one URL. On 2026-10-15 it had
  `last-modified: Wed, 14 Oct 2026 23:22:52 GMT` and PDF `CreationDate`
  2026-10-13. The 2025-11 capture held different months. Each month's figures
  survive only as long as the file isn't replaced (the project keeps no copy,
  because nothing in the pipeline reads it), and Wayback has a single
  edition since the 2025 move to `/media/`.
  Rechecked 2026-12-04: replacement is not monthly. Wayback's seven captures from
  2025-11-16 to 2026-04-23 all have one digest, the edition last modified 2025-11-04
  (September 2025 Preliminary and July 2025 Preliminary), so no edition was posted for
  more than five months. The later editions known, dated the same way by their
  Last-Modified header, are those of 2026-10-14 (August 2026 Preliminary and June 2026
  Final) and 2026-11-07 (September 2026 Preliminary and July 2026 Final). At the old
  address one edition (September 2024 Preliminary, July 2024 Final) was served
  unchanged from 2024-11-12 to 2025-03-09. The months in between may never have been
  posted.
- **Revisions:** each month first appears as "Preliminary", which excludes
  Child Care ("Preliminary version does not include Child Care"), and later as
  "Final". The SNAP count can change between the two (not compared here).
- **Definition:** the SNAP figure is recipients (persons). The PDF does not
  say whether it is a month-end count, a point-in-time count or an ever-in-month
  count. It was not reconciled with FNA.
- **Average benefit per person for June 2026 Final** reads "SNAP Urban: $
  437.06", "SNAP Rural 1: $ 649.35", "SNAP Rural 2: $ 1,308.03", roughly double
  the August 2026 values. The cause was not investigated.
- The only sub-state SNAP counts seen in searches were Census SAIPE (`saipe-snap`) annual
  borough/census-area series republished on FRED (e.g.
  https://fred.stlouisfed.org/data/CBR02110AKA647NCEN). They were not opened on
  2026-10-15. They are Census's inputs to its SAIPE model, by borough or census area.
  Census's SAIPE documentation says it takes county counts of SNAP participants, for
  most states in July, from USDA where it has them and otherwise directly from state
  offices. It then scales the county values to the state's 12-month average, and in
  Alaska and Hawaii it removes the recipients made eligible by those states' more
  lenient rules. The published borough figures are therefore adjusted model inputs,
  not DPA's counts. FNA's county file has a single statewide row for Alaska, so the
  counts behind them very likely come from DPA. The newest year was not checked (a
  Wayback copy of the Juneau series runs to 2021). A
  2023 SNAP-Ed needs assessment PDF
  (https://health.alaska.gov/dpa/Documents/dpa/programs/Nutrition/SNAP-ED/Alaska-2023-SNAP-Ed-Needs-Assessment.pdf)
  was described in a search snippet as having an FY2022 enrollment figure by
  borough/census area for two regions. It was not opened and is annual, before
  January 2023.

## 7. Download check

- `dpa-dashboard.pdf` from https://health.alaska.gov/media/b54gx4ic/dpa-dashboard.pdf,
  1,944,885 bytes, via curl with the project agent (HTTP/2 200,
  `application/pdf`, etag `"1dd5c32ef0cc335"`). 6 pages. Pages 1 and 2 have
  no text. Page 3 text begins "Division of Public Assistance Dashboard",
  "August 2026 Preliminary", "• 224,180 Alaskans receive public assistance.",
  "Alaskans all over the state receive assistance:", "• Anchorage/Mat-Su:
  121,639", "• Gulf Coast: 25,350", "• Interior: 24,839", "• Northern:
  11,635", "• Southeast: 17,653", "• Southwest: 23,064". Further down are
  "Recipients in each program:", "• APA: 12,060", …, "• ME: 197,419", "• SB:
  11,189", "• SNAP: 69,649", "• WIC: 13,183". Page 5 begins "June 2026
  Final", "• 234,990 Alaskans receive public assistance.". Page 4 ends
  "Prepared by DPA Research and Analysis Unit. Preliminary version does not
  include Child Care."
- Wayback copy of the same URL (2025-11-16), 1,098,247 bytes, 6 pages, text
  lines "2025 September Preliminary" and "2025 July Preliminary" as quoted in §5.

## Parser brief

No panel parser: Alaska has no sub-state SNAP measure to parse. If statewide
SNAP persons were ever wanted as a check on FNA, the text pages could be read
with these steps:

1. Find lines matching `^(\d{4} )?(January|…|December)( \d{4})? (Preliminary|Final)$`
   (the order of year and month varies: "August 2026 Preliminary" vs "2025 July
   Preliminary").
2. Take the first `• SNAP: ([\d,]+)` after "Recipients in each program:"
   in each month block. Later `• SNAP:` lines are applications and work
   completed.
3. Archive by content hash on every fetch, because the file is overwritten.

That would add nothing at county level. Alaska stays outside the panel unless
DPA supplies a county or region SNAP extract (the research unit is
`hss.dparesearch@alaska.gov`, per the PDF metadata) or a records request is
made.
