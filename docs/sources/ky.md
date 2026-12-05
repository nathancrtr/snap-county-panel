# Kentucky (ky) — source verification

Checked 2026-10-15 UTC.

The only sub-state SNAP series Kentucky itself is known to publish is a pair
of Tableau dashboards published by the Cabinet for Health and Family Services (CHFS), Department
for Community Based Services (DCBS). They give households (all 120 counties at
once, on a map) and persons (one county at a time) for a **rolling 12 months**:
October 2025 to September 2026 on the check date. July 2025 has already
rolled off, and the Wayback Machine holds no data for it. The dashboard has
no data export, but its Tableau session API returns exact integers to the
project agent.

FNA's twice-yearly county file (FNS-388A, `parse fns-county`) is the other county
series for Kentucky. It has all 120 counties for July 2025 (593,703 persons, 284,529
households, no nulls) and for each January and July from January 2015 to July 2024. It
is on FNA's basis. The dashboard runs 6 to 10 percent above FNA's state households in
the months both cover, so the two do not join into one series.

## 1. Index and file discovery

- Landing page: https://www.chfs.ky.gov/agencies/dcbs/dfs/nab/Pages/snapkentuckydata.aspx
  ("Monthly Data Summary Data - SNAP Participation Data at a Glance … This
  data is refreshed each month."). It is linked as "SNAP Participation Data"
  from https://www.chfs.ky.gov/agencies/dcbs/dfs/nab/Pages/snap.aspx, which is
  linked as "Food Stamps (SNAP)" from https://www.chfs.ky.gov/agencies/dcbs/Pages/default.aspx.
  All three returned 200 to the project agent.
- The page links two dashboard views:
  - "Household Summary": https://www.chfs.ky.gov/agencies/dcbs/dfs/nab/Pages/householdsummary.aspx,
    which embeds `<tableau-viz src='https://dashboard.chfs.ky.gov/views/SNAPHouseholdSummary_Dashboard_17441192063230/SNAPHouseholdDashboard' … toolbar='hidden'>`.
  - "Demographic Summary": https://www.chfs.ky.gov/agencies/dcbs/dfs/nab/Pages/demographicsummary.aspx,
    which embeds `https://dashboard.chfs.ky.gov/views/SNAPDemographicSummary_Dashboard_17441188149910/SNAPDemographicsDashboard`.
- Each page holds a "Definitions" section (quoted in §4) beneath the viz.
- There are no files. Data comes from the Tableau Server at
  `dashboard.chfs.ky.gov` (response headers `Server: Tableau`,
  `X-Tableau: Tableau Server`; client version path `/vizql/v_202532606050333/`).
  The sequence that worked with the project agent:
  1. `POST https://dashboard.chfs.ky.gov/vizql/w/<workbook>/v/<view>/startSession/viewing?:embed=y&:showVizHome=no`
     returned 200, a JSON config (53,080 bytes) and the header `X-Session-Id`.
     Config: `"is_guest":true`, `"current_user_name":"guest"`,
     `"allow_export_data":false`, `"allow_export_image":true`,
     `"allow_view_underlying":false`, `"workbookName":"SNAP Household Summary_Dashboard"`.
  2. `POST …/vizql/w/<workbook>/v/<view>/bootstrapSession/sessions/<session id>`
     with form field `sheet_id=SNAP Household Dashboard` (or `SNAP Demographics Dashboard`)
     returned 200: 2,126,874 bytes for the household view, 1,079,453 for the
     demographic view. The body is length-prefixed JSON (`<n>;{…}<n>;{…}`).
     The second part holds the data dictionary and each worksheet's mark values.
  3. `POST …/vizql/w/<workbook>/v/<view>/sessions/<session id>/commands/tabdoc/set-parameter-value`,
     multipart fields `globalFieldName`, `valueString` and `useUsLocale=true`,
     returned 200 and the new mark values for the chosen month or county. Its
     data dictionary arrives in numbered segments. Most responses add one; a
     response that sends a segment number again replaces that segment, and a
     segment sent as null is deleted. In the capture of 2026-10-24 the household
     session's January and May 2026 responses, and 40 of the 120 county
     responses, send a new segment 0 with the others null, which starts the
     dictionary again; the first county response (Adair) also resends segment 0.
- Wayback: CDX for `dashboard.chfs.ky.gov/views/SNAP` (prefix) holds 4
  captures, all HTML shells with no data: the two view URLs at 20250831083021
  and 20250831100122 (status 302), and embed URLs at 20260318000821 and
  20260724120957 (200). The landing page `snapkentuckydata.aspx` has 13
  captures, from 20250425094100 to 20260518094205. The dashboard therefore
  existed by 2025-04-25. CDX for `chfs.ky.gov/agencies/dcbs/dfs/nab/` (prefix)
  lists no data document: under `Documents/` there are only language flyers and
  `DSNAPflyer.pdf`.

## 2. Format

- Tableau dashboards; no CSV, xlsx or PDF report.
- `…/SNAPHouseholdDashboard.csv` returned 404 with JSON `"type":"missing-view"`
  (CSV export needs a worksheet, and guests are refused data export).
- `…/SNAPHouseholdDashboard.pdf` (200, 341,015 bytes, one page) and `.png` (200,
  602,392 bytes, 950 × 3050) render the default view. The PDF's text layer
  reads the headline tiles and charts cleanly, but its map labels are
  scrambled and rounded to "K", so the PDF is not a county source.
- The session API (§1) is the usable route. The mark values arrive as exact
  integers in `secondaryInfo.presModelMap.dataDictionary…dataSegments`, indexed
  from `vizData…presModelMap[<worksheet>].presModelHolder.genVizDataPresModel.paneColumnsData`.
- Household view worksheets (verbatim): `2. Pie 2`, `3.Avg Issuance Per HH by Age Group`,
  `4. Avg Issuance Per HH by Size`, `5. HH receiving benefits per Month`,
  `6. Total benefit amount received per Month`, `Avg Iss per HH`,
  `Avg SNAP HH Size`, `Map`, `Pie Caption`, `Reset`, `Total Active SNAP HH`,
  `Total SNAP Issuances`.
- Demographic view worksheets: `2. Total recipients per Month`,
  `3. SNAP Demo Caption`, `3a1./3a2. Perc of recipients by Gender`,
  `3b1./3b2. … by Ethnicity`, `3c1./3c2. … by Race`, `3d1./3d2. … by Age group`,
  `Recipients Age 18 and over(18-59)`, `Recipients Age 60 and above`,
  `Recipients under Age 18`, `Reset`, `Reset local`, `Total SNAP recipients`.

## 3. Geography

- 120 counties. The household view's `Map` worksheet returns all 120 at once,
  field `[none:County:nk]` (caption `County1`), in upper case and reverse
  alphabetical order (`WOODFORD` … `ADAIR`), with spaces dropped (`MCCRACKEN`,
  `MCCREARY`, `MCLEAN`, `LARUE`). The 120 names match the 120 Kentucky
  counties in the Census file `data/raw/census_popest_county/2026-10-03/co-est2025-alldata.csv`
  (`STATE` 21) once case and spaces are ignored, with no extras and none
  missing. The field is "County of Residence", so units are counties, not
  offices, and none spans counties.
- The County parameter domain is `Statewide` plus the same 120 names in title
  case (`Mccracken`, `Mccreary`, `Mclean`, `Larue`): 121 values in each view.
- The September 2026 map's 120 values sum exactly to the statewide tile
  (266,058). October 2025's sum to 307,115 and July 2026's to 286,858, both
  equal to their statewide tiles. No county value is suppressed or blank; the
  smallest is ROBERTSON at 152 households (September 2026).

## 4. Measures

Definitions are quoted from the landing pages. Both pages say: "Data reported
is based upon US Census requirements to capture standard monthly SNAP
issuances and does not include Supplementals, Restorations, or Replacement
issuances."

- **Households** (household view). "Total Number of Active SNAP Households —
  The count of total number of active SNAP cases for a given month." The map
  is "Count of active SNAP households by county displayed on a map of
  Kentucky". Map field caption `AGG(2Filters SUM Active Households)`, with
  integer values. The trend sheet `5. HH receiving benefits per Month`
  (`AGG(1Filter SUM Active Households)`) gives 12 monthly values for the
  selected county or the state.
- **Persons** (demographic view). "Total Number of SNAP Recipients — The total
  number of active SNAP individuals for a given month", plus "Recipients under
  Age 18", "Recipients Age 18 and over (18-59)" and "Elderly Recipients (Age 60
  and Above)". With a county selected, `2. Total recipients per Month` returns
  that county's 12-month trend (`AGG(Line_Graph_Axis)`, integers). There is no
  persons map: each county needs one parameter call.
- **Benefits.** "Total SNAP Issuance for a Given Month … *We will only consider
  regular monthly SNAP issuances." (tile `Total SNAP Issuances`,
  `AGG(2Filters Total Issuance Amount)`). The trend chart "Total Amount of SNAP
  benefits issued per Month … *We will consider all SNAP issuances for the
  month." (`AGG(1filter SUM Total Benefit Amount)`). The two differ: September
  2026 tile $88,263,210 against trend $88,926,238; October 2025 tile
  $104,480,770 against trend $105,657,323. Whole dollars ("Rounded to the
  nearest whole number"). These were read statewide only. By county they would
  need the household view's County parameter, which was **not tested**.
- Other measures: `Avg SNAP HH Size` (e.g. 2.05572093302964), `Avg Iss per HH`
  (332), households returning after a break of under a year or of a year or
  more (1,419 and 575, September 2026), average issuance by head-of-household
  age group and by household size, and the share of persons by gender, race,
  ethnicity and age group. There is no ABAWD or work-registrant measure.

## 5. Months

- The month parameter (`[Parameters].[Parameter 2]` in the household view,
  `[Parameters].[Parameter 1]` in the demographic view, caption
  `MonthYear Parameter`) is a fixed list of 12 values: `October 2025` …
  `September 2026`. The default is September 2026. The trend charts cover the
  same 12 months.
- **Earliest online: October 2025. Latest: September 2026.**
- **July 2025: not present.** `set-parameter-value` with `July 2025` (and with
  `7/1/2025`) returned `"valid": false`,
  `"errorMessage": "Error in parameters for command 'set-parameter-value'\nbad value: value-string"`.
  `July 2026` was accepted. The window rolls, so July 2025 has dropped off. The
  Wayback captures (§1) are page shells without query responses, so they
  cannot recover it.
- 2026: January to September present.
- Statewide households, October 2025 to September 2026 (trend sheet):
  307,115; 299,034; 297,110; 294,197; 293,146; 290,153; 289,263; 287,362;
  286,619; 286,858; 284,188; 266,058. Statewide persons: 627,164; 612,623;
  608,039; 602,499; 599,302; 592,784; 591,570; 589,580; 589,184; 589,272;
  584,325; 546,542.
- Both views print "Data Last Updated : 09/15/2026". In the demographic view
  that text is drawn from a parameter, `[Parameters].[Parameter 3]`, so it is
  set by hand. On 2026-10-15 the latest month was still September 2026.

## 6. Hazards

- **Rolling 12-month retention.** Each refresh drops the oldest month. Nothing
  before October 2025 is online, and the panel window from January 2023 to
  September 2025, including the July 2025 baseline, is not recoverable from
  this source. To build a series, capture the full window every month from now
  on.
- **Overwritten in place; possible revision.** Every month is re-served from
  the live extract, and there are no dated vintages. September 2026 drops 6.4%
  in households (284,188 to 266,058) and 6.5% in persons from August, while it
  is dated "Data Last Updated : 09/15/2026", in the middle of that month.
  Whether September 2026 is a partial month that a later refresh will restate
  is **unconfirmed**. Archive each pull with its date and compare vintages.
- **TLS chain.** `dashboard.chfs.ky.gov` serves its leaf (issuer "DigiCert
  Global G2 TLS RSA SHA256 2020 CA1") with an unrelated Entrust intermediate,
  so curl fails with `(60) unable to get local issuer certificate`. The fix
  used here keeps verification: fetch the right intermediate from
  http://cacerts.digicert.com/DigiCertGlobalG2TLSRSASHA2562020CA1-1.crt (200,
  1,228 bytes, DER) and append it to the system CA bundle. Do not use `-k`.
  `www.chfs.ky.gov` itself verifies normally.
- **No sanctioned export.** `allow_export_data:false`. The session API is
  undocumented and the workbook ids (`…_17441192063230`) may change on
  republication. The parameter names differ between the two views (month is
  `Parameter 2` in one and `Parameter 1` in the other). Discover them from the
  bootstrap each time rather than hard-coding them.
- No fetch blocking. The project agent got 200 from every CHFS and dashboard
  URL, with no Cloudflare challenge, so no browser-agent retry was needed.
- Definitions: "active" households and individuals, based on standard monthly
  issuance and excluding supplementals, restorations and replacements. The
  dashboard does not say whether a count is month-end or ever-in-month. No
  reconciliation against FNA was done here.
  Rechecked 2026-12-04: against FNA's state figures (`fns_state_monthly`, the file
  archived 2026-12-03), the dashboard's statewide households in §5 are 1.061 to 1.096
  of FNA's and its persons 1.035 to 1.066 in the 11 months both cover, October 2025 to
  August 2026 (October 2025: 307,115 households against FNA's 285,568). Under the 2
  percent rule every month would carry `fns_gap`. The cause is not known.
- No small-cell suppression was seen. The demographic total's field is named
  `SNAP_Recepients_Label_Threshold (copy)…`, so a display threshold may exist,
  but the smallest county (Robertson) showed 288 persons. Gender, race or
  ethnicity filters could hit a threshold; they were not tested.
  Rechecked 2026-12-04: the capture of 2026-10-24 answers this. The demographic view
  carries the footnote "* Some values in this dashboard are hidden to protect sensitive
  information, maintain confidentiality, and prevent the identification of individuals
  where small populations exist." In the county responses the race and ethnicity charts
  print `Small Population*` in place of some counts, with the bar's value set to 0; no
  other chart in the capture carries the label. A parser that reads the breakdowns
  should store a hidden count as null with a flag, never as 0.
- No other state-published sub-state source was found on the three CHFS pages in
  §1. FNA's county file (see the top of this note) has Kentucky's counties twice a
  year, July 2025 included. A web search
  ("Kentucky SNAP recipients by county monthly report CHFS DCBS") surfaced
  only these dashboards and FRED/Census series that were not opened.

## 7. Download check

- `SNAPHouseholdDashboard.pdf`: 341,015 bytes, sha256 `a9968a47…82c9c1`,
  fetched with the project agent and the CA bundle above. pdfplumber text
  (verbatim): "1. Who received SNAP benefits in Kentucky for a given month?",
  "266,058 2", "$88,263,210 $332", "Oct 2025 Nov 2025 Dec 2025 Jan 2026 Feb 2026
  Mar 2026 Apr 2026 May 2026 Jun 2026 Jul 2026 Aug 2026 Sep 2026",
  "307,115 299,034 297,110 294,197 293,146 290,153 289,263 287,362 286,619
  286,858 284,188", "Data Last Updated : 09/15/2026",
  "Household Summary Dashboard", "September 2026 Statewide". The map labels
  come out scrambled ("6 3 43 2 9 20 5 8 5 5 4K 2K …").
- Household bootstrap (2,126,874 bytes), `Map` worksheet, September 2026:
  `County1` = `['WOODFORD', 'WOLFE', 'WHITLEY', …, 'JEFFERSON', …, 'FAYETTE', …, 'ADAIR']`
  paired with `AGG(2Filters SUM Active Households)` = `[734, 1028, 4088, …, 43513, …, 13357, …, 1524]`.
  There are 120 values summing to 266,058.
- `set-parameter-value` to `October 2025` (1,143,101 bytes): 120 values
  starting `[860, 1140, 4601, 770, 2536, 1150, 8341, 786, 375, 792, 713, 2319]`,
  sum 307,115. To `July 2026`: sum 286,858, starting
  `[793, 1081, 4392, 729, 2450, 787, 7785, 770, 341, 780, 668, 2158]`.
- Demographic view, County `Adair`: the persons trend from October 2025 to
  September 2026 is `[3715, 3620, 3584, 3558, 3617, 3606, 3591, 3591, 3578, 3536, 3467, 3199]`.
  The September 2026 tiles are `'3,199'` total, `'1,194'` under 18, `'1,370'`
  aged 18 to 59 and `'635'` aged 60+, which sum to the total. County
  `Robertson`: `[374, 370, 343, 323, 324, 327, 340, 320, 324, 319, 308, 288]`.
- This check archived nothing.

## Parser brief

1. HTTPS to `dashboard.chfs.ky.gov` with a CA bundle that includes the DigiCert
   G2 2020 CA1 intermediate (§6).
2. Household view: `startSession/viewing`, then `bootstrapSession` with
   `sheet_id=SNAP Household Dashboard`. Read the month parameter's
   `formattedValues` (12 months) from the bootstrap. For each month, call
   `set-parameter-value` and decode the `Map` worksheet: `County1` names
   against `AGG(2Filters SUM Active Households)`. Replay the responses in file
   order and keep the data dictionary by segment number. A segment sent again replaces
   the old one, and a segment sent as null is deleted (§1). `parse/mt.py`'s `Session` already
   does this for Montana's dashboard. Resolve value indices against the segments
   held after each response. Appending segments in arrival order misreads every
   response after one that starts the dictionary again (January and May 2026 in the
   household capture of 2026-10-24). Assert 120 counties and that
   their sum equals `Total Active SNAP HH`.
3. Demographic view: same bootstrap with `sheet_id=SNAP Demographics Dashboard`.
   For each of the 120 County parameter values, call `set-parameter-value` once
   and read `2. Total recipients per Month` (12 months × persons). Optionally
   read the three age tiles for the selected month. Assert that the county
   persons sum to the `Statewide` trend for each month.
4. County benefits (not yet tested): set the household view's County parameter
   and read `6. Total benefit amount received per Month`. Note that it counts
   all issuances, while the `Total SNAP Issuances` tile counts regular ones
   only.
5. Measures: `households`, `persons`; optional `benefits_usd`,
   `persons_children`, `persons_age_18_59`, `persons_age_60plus`. Map county
   names upper-case with spaces removed (`MCCRACKEN` → McCracken, `LARUE` →
   LaRue).
6. Run monthly. Store each pull as a dated vintage of the full 12-month
   window, because older months disappear and the latest may be restated.
   Refuse a run whose month list is not 12 consecutive months or whose county
   list is not exactly the 120 Census names.

## Archived, 2026-10-24

`snap-panel fetch ky` (`fetch/ky.py`) captures both views through the
session API in §1, one guest session per view, and archives every response
of the session in request order under `data/raw/ky/<fetch-date>/`:

- `household_000_startSession.json.gz`, `household_001_bootstrapSession.txt.gz`
  (the default month, September 2026), then `household_002_October_2025.json.gz`
  … `household_012_August_2026.json.gz`: one `set-parameter-value` per other
  month the month parameter lists. Each holds that month's `Map`, all 120
  counties' households.
- `demographic_000_…`, `demographic_001_bootstrapSession.txt.gz` (Statewide),
  then `demographic_002_Adair.json.gz` … `demographic_121_Woodford.json.gz`:
  one `set-parameter-value` per county the County parameter lists, each with
  that county's 12-month persons trend (`2. Total recipients per Month`) and
  the September 2026 age tiles.
- `householdsummary.html`, `demographicsummary.html`, `snapkentuckydata.html`:
  the pages, with the definitions in §4. `www.chfs.ky.gov` refuses the
  project agent (403, "The request is blocked."), so the archiver's browser
  agent fetched them.

How it works, and why:

- TLS: the DigiCert intermediate is shipped as
  `src/snap_panel/fetch/certs/DigiCertGlobalG2TLSRSASHA2562020CA1-1.crt`,
  fetched once from the URL in §6 (DER, 1,228 bytes, sha256
  `c8025f9fc65fdfc95b3ca8cc7867b9a587b5277973957917463fc813d0b625a9`, checked
  to chain to DigiCert Global Root G2 in certifi's bundle; valid to
  2031-03-29). `ky.ssl_context()` adds it to certifi's roots and refuses a
  file with any other hash. Verification stays on.
- The workbook and view are read from each page's `<tableau-viz>` embed
  (falling back to the ids above if a page cannot be read) and the
  parameters from the bootstrap, by caption.
- Most responses add one numbered segment to their session's data dictionary,
  and from time to time one starts it again (2 of the household session's 11
  month responses, 40 of the demographic session's 120 county responses; §1), so
  most responses cannot be read without the ones before them. That is why a view
  is archived only once its whole session has succeeded, and a dropped request
  begins the session again rather than retrying one call.
  The first run needed that: the demographic session's server disconnected
  partway and the second session completed.
- Size and cadence. The responses are 0.7 to 2.3 MB each and differ byte for
  byte between sessions even when nothing has changed, so the archiver's
  dedupe never applies. Each is stored gzipped (deterministic, as LAUS;
  the log's sha256 and size describe the `.gz`), and a run captures only
  when the distinct values in either bootstrap's data dictionary differ from
  the last archived bootstrap's (`ky.fingerprint`): the month list, the
  statewide trends and the latest month's county map. An unchanged dashboard
  stores nothing; `--force` captures regardless. A revision that moved
  county values without changing any statewide figure or the latest map
  would wait for the next refresh. Two live sessions on 2026-10-24 had
  different bytes and the same fingerprint.

The first run, 2026-10-24: 138 files, 14,878,408 bytes (13 household and 122
demographic responses, three pages). The window was still October 2025 to
September 2026 ("Data Last Updated : 09/15/2026"). Replaying the archived
sessions (a scratch decoder, not a parser): each of the 12 month maps has
120 counties summing to that month's statewide households (307,115 …
266,058, as in §5), and the 120 county persons trends sum to the statewide
trend in every month (627,164 … 546,542). Adair and Robertson equal §7.

Not captured: benefits by county (the household view's County parameter
would add 120 responses of about 1.6 MB each, about 200 MB a capture before
gzip, and was never tested), the age, gender, race and ethnicity breakdowns
for any month but the latest, and anything before October 2025. No parser
yet.
