# Montana (mt) — source verification

Checked 2026-10-15 UTC (about 05:40 to 05:50 UTC).

## In brief

Montana (DPHHS Tableau dashboard, added 2026-10-24, 112 months, 2017-07 to 2026-10;
inventory status `confirmed`, decided 2026-10-24 on South Dakota's precedent) has no file;
`fetch mt` reads one whole VizQL session, archived only once complete because each
response's values index a dictionary the earlier responses built (about 43 MB a fetch on
disk). State Totals (`mt:state`) equal FNA persons in 78 of 84 months and households in 79
(July 2025: 78,677 and 41,054, exact); the exceptions are FNA-side, one-month drops in
August, September and December 2020 (persons 1.261 in August) and March 2021, and on
persons September 2022 (+0.04%) and March 2026 (+0.15%). The 56 counties sum 0.06 to 0.44% below State Totals in every
month, so every state row carries `component_mismatch` and the panel's ratio sits near
0.998; `fns_gap` falls only on the 2020 months. A printed county 5 is the dashboard's floor
(persons, households, dollars) and is null with `suppressed`; none so far. Benefits run 0.97
to 1.05 of FNA with FNA-side outliers (August 2021 1.28, August 2020 0.71,
`fns_benefits_diverge`).

## 1. Index and file discovery

- The DPHHS SNAP page https://dphhs.mt.gov/hcsd/snap (resolves to `/hcsd/snap/`) links no reports or data files. Its only data links are `../../InteractiveDashboards` and `/StatisticalInformation/`. https://dphhs.mt.gov/StatisticalInformation/ lists no SNAP statistics; its SNAP link goes to `https://apply.mt.gov/`.
- https://dphhs.mt.gov/InteractiveDashboards/ → "All: Public Assistance" → **https://dphhs.mt.gov/InteractiveDashboards/PublicAssistance/publicassistancedashboard** ("Applications + Participation: Medicaid, SNAP, TANF"). That is the landing page. It embeds a Tableau Server view through `https://tableau-ext.mt.gov/javascripts/api/viz_v1.js` with `site_root` `/t/HHS` and `name` `PublicAssistance/PublicAssistance`. Its "FULL-SCREEN DASHBOARD" button goes to https://tableau-ext.mt.gov/t/HHS/views/PublicAssistance/PublicAssistance, which 302-redirects to `https://tableau-ext.mt.gov/#/site/HHS/views/PublicAssistance/PublicAssistance`.
- There are no files, so there is no URL pattern. One Tableau view holds every month and every county, and it is overwritten when DPHHS refreshes it. The banner says "Dashboard updated 9/11/2026 to include data for August 2026."
- Tableau's static exports of the dashboard (all fetched with the project agent):
  - `…/PublicAssistance/PublicAssistance.png`: 200, 218,837 bytes.
  - `….pdf`: 200, 199,738 bytes.
  - `….csv`: 200, but 2 bytes, because a dashboard has no CSV of its own.
  - The per-sheet CSV URLs (`…/views/PublicAssistance/AL300_Recips.csv`, `AL300_House.csv`, `AL300_Expend.csv`, `ChimesApps.csv`) each return 404 `"type":"missing-view"`. The worksheets are not published as views.
- What worked is the Tableau VizQL session API, the same calls the browser makes:
  1. GET `https://tableau-ext.mt.gov/t/HHS/views/PublicAssistance/PublicAssistance?:embed=y&:showVizHome=no` for cookies.
  2. POST `/vizql/t/HHS/w/PublicAssistance/v/PublicAssistance/startSession/viewing?:embed=y&:showVizHome=no`. This returns JSON with `sessionid`, `vizql_root`, `"allow_export_data": true` and `"allow_view_underlying": false`.
  3. POST `{vizql_root}/bootstrapSession/sessions/{sessionid}` (427,649 bytes, `<len>;<json><len>;<json>`). The state totals arrive in its `dataDictionary`.
  4. For each county, POST `{vizql_root}/sessions/{sid}/commands/tabdoc/categorical-filter` (multipart) with these fields:
     - `visualIdPresModel={"worksheet":"Title","dashboard":"PublicAssistance"}`
     - `globalFieldName=[federated.13zj09n1j1g2um1cqzhhq1dfjyf2].[none:County:nk]`
     - `membershipTarget=filter`
     - `filterValues=["<County>"]`
     - `filterUpdateType=filter-replace`
  5. To change the measure, POST `…/commands/tabdoc/set-parameter-value` with `globalFieldName=[Parameters].[Parameter 1]` and `valueString` set to `Recipients`, `Households` or `Benefits`.
- The crosstab download, `tabsrv/export-crosstab-server-dialog` followed by `export-crosstab-to-csvserver` or `export-crosstab-to-excel-server`, did not work with the parameters tried: 500 "LogicException", then 400 "Workbook sheet '' has a null identifier". So no file export from Tableau was confirmed.
- No other source was found:
  - https://data.mt.gov/ returned 200, but the Socrata catalog API (`api.us.socrata.com/api/catalog/v1?domains=data.mt.gov&q=SNAP`) returned 404, so the portal was not searched further.
  - An ArcGIS Hub search for "SNAP montana county" found only DPHHS's "SNAP Retailers in Montana" layer.

## 2. Format

- A Tableau dashboard (Tableau Server, build path `/vizql/v_202622607081337/`). No PDF tables, xlsx or csv files.
- The PDF export is one page of chart labels only. Month labels come out reversed ("7102", "guA"), and the only figures are the last-point labels "72,393" and "2,699". It is useless for data.
- The data is reachable only as VizQL JSON: per-worksheet `paneColumnsData` indices into a `dataDictionary` of `integer`, `real`, `cstring` and `datetime` columns. Counts arrive as formatted strings with commas ("11,680").

## 3. Geography

- The "Select County" quick filter (single-select dropdown, field `County`) has "State Totals" as its default.
- Filtering on each of the 56 Census 2020 county names returned a full 110-month series for every county, so the 56 values are exactly the Census names, including "Lewis and Clark", "Silver Bow", "Deer Lodge" and "McCone". The names came from the repo's Census list via `snap_panel.crosswalk.counties.counties_for_state('30')`.
- Units map one to one onto counties. No unit spans counties, and no reservation or office units were seen.
- The filter's domain list could not be read directly (`get-categorical-filter-domain` and similar returned 500). Two checks bound it instead:
  - Selecting all values (`filterUpdateType=filter-all`) gives "(Multiple values)", SNAP recipients 144,631 for Aug 2026. That equals State Totals 72,393 plus the 56-county sum 72,238, and the same holds for Jul 2026 (144,537) and Jun 2026 (144,058). So no other member carries data in those months.
  - Unknown names ("Unknown", "Out of State", "Other", "Statewide", "State Office", "Tribal", "Null" and others) return "(None)" and no rows.
- **The counties do not sum to State Totals.** The county sum is short in every month, Jul 2017 to Aug 2026. Over Jan 2023 to Aug 2026 the shortfall is:

  | measure | shortfall range | July 2025 shortfall |
  |---|---|---|
  | recipients | 47 to 173 (0.06–0.22%) | 173 |
  | households | 32 to 86 | 77 |
  | benefits | $6,141 to $31,119 | $28,581 |

  The cause is not stated. It may be cases without a county. Treat "State Totals" as a separate state row, not as the county sum.

## 4. Measures

- **Program and type.** The worksheets carry `Program`, which is SNAP or TANF for participation, and MEDICAID, SNAP or TANF for applications. The parameter "Select Type" (`TypeParameter`) has domain `["Recipients","Households","Benefits"]`; the aliases are `["Recipients",""],["Households",""],["Expenditures","Benefits"]`.
- **Worksheets.** One worksheet per type:

  | worksheet | measure | field captions |
  |---|---|---|
  | `AL300_Recips` | persons | `Program`, `MONTH(Reporting Month)`, `AGG(AdjustedTotals)`, `AGG(LessThan5Label)`, `AGG(LessThan5Label_AL300)` |
  | `AL300_House` | households | same pattern |
  | `AL300_Expend` | benefit dollars, whole dollars (e.g. "2,034,560") | same pattern |

  The chart title is "SNAP and TANF Participation / Recipients".
- **Applications.** `ChimesApps`, "Montana Public Assistance Applications", gives applications by program and county. For Yellowstone it returned 324 rows of TANF, SNAP and MEDICAID. It is not among the measures this note covers, and its month range was not checked.
- **Spot checks.**
  - State Totals SNAP for Aug 2026: 72,393 recipients, 38,176 households, $12,506,083.
  - Yellowstone SNAP for Jul 2025: 12,072 recipients, 6,342 households, $2,034,560.
- **Against FNA.** The comparison is with the repo's FNA file `data/raw/fns_state_monthly/2026-10-02/snap-zip-fy69tocurrent-9.zip` (FY23 to FY26, sheet MPRO, Montana), Jan 2023 to Jun 2026.
  - State Totals households and recipients equal FNA exactly in 41 of 42 months. July 2025: 41,054 households and 78,677 persons, both equal to FNA.
  - The exception is Mar 2026: the dashboard has 38,107 households and 71,844 persons, FNA has 38,048 and 71,740 (+0.15%).
  - Benefits do not match. Most months run 0.97 to 1.01 of FNA. The outliers are Jun 2023 at 1.110 and Sep 2023 at 1.257 (dashboard $13,560,810 against FNA $10,791,312). July 2025: $13,487,253 against $13,598,988 (0.992).

## 5. Months

- **Range.** Jul 2017 to Aug 2026: 110 months, monthly with no gaps, for State Totals and every county in all three measures. The bootstrap `datetime` column runs `2017-07-01` onward. The whole pull was 37,620 values: 3 types × 57 units × 2 programs × 110 months.
- **July 2025.** Present.
- **2026.** Jan to Aug 2026 present.
- **Lag.** "Dashboard updated 9/11/2026 to include data for August 2026", so about six weeks. September 2026 was not there on 2026-10-15.
- **Earlier vintages.** None are online. Wayback CDX has these captures:
  - one of the Tableau embed URL (`tableau-ext.mt.gov/t/HHS/views/PublicAssistance/PublicAssistance?:embed=y…`, 2025-01-31, 18,596-byte HTML shell)
  - one of the DPHHS dashboard page (2026-01-03).

  Neither holds data, which Tableau loads by POST.

## 6. Hazards

- **Fetch.** No blocking. The project agent got 200 on DPHHS, Tableau and every VizQL call, so a browser agent was not needed. No Cloudflare.
- **No file export.**
  - The data comes only through the VizQL session protocol, which is undocumented and changes with Tableau Server versions. The build path `v_202622607081337` and the multipart command format are what worked on 2026-10-15.
  - The filter field's federated datasource name (`federated.13zj09n1j1g2um1cqzhhq1dfjyf2`) will change if the workbook is republished.
  - The crosstab download was not made to work.
- **Overwritten in place.** One live view, refreshed monthly. Earlier months can be revised silently (the Mar 2026 difference from FNA may be one), and there is no history except what we archive. Archive the extracted series on every pull and diff vintages.
- **Suppression.** The footnote text, verbatim from the data: "*Due to privacy concerns all monthly counts for the individual \r\ncounties will have a minimum of 5 recipients reported." The measure is named `AdjustedTotals`. This suggests county counts below 5 are shown as 5, not blanked. No SNAP county value of 5 or below was seen in Jul 2017 to Aug 2026. The smallest values were 7 recipients (Petroleum, Jan–Mar 2022), 6 households (Carter, several months 2023–2024) and $844 (Petroleum, Sep 2021). The floor has not bound so far but could for Petroleum, Carter or Treasure. Rechecked 2026-12-24 through October 2026: nothing is at 5, and the smallest values are still 7 recipients, 6 households and $844.
- **County sum is short of State Totals** by up to 0.22% (§3).
- **Benefits differ from FNA** by −3% to +26% in some months (§4). This may be issuance timing or a definitional difference. Unconfirmed.
- **Text.** Counts are formatted strings with thousands separators. Months are strings like "Aug 2026"; the `datetime` dictionary holds `YYYY-MM-01`.
- **Which copy is read.** `parse mt` reads the newest archived session for every month, so a month DPHHS restates carries the restated figures. The earlier session stays in the archive and is not compared.

## 7. Download check

- **Static exports.** `PublicAssistance.png` (218,837 bytes) and `PublicAssistance.pdf` (199,738 bytes) came from `https://tableau-ext.mt.gov/t/HHS/views/PublicAssistance/` with the project agent. pdfplumber reads one page; its first lines are "Select County", "Dashboard updated 9/11/2026 to", "State Totals", "include data for August 2026.", "Questions or Issues with Dashboard?". Later: "Montana Public Assistance Applications", "Select Type SNAP and TANF Participation SNAP", "Recipients Recipients".
- **Bootstrap.** The bootstrap response is 427,649 bytes and begins `350949;{"sheetName":"PublicAssistance","layoutId":"12928211391834936715",…`. Its `cstring` dictionary holds "August 2026", "TANF", "SNAP", "MEDICAID", "Jul 2017" … and the State Totals recipients "72,393", "72,352", "72,094", "71,734", … ending "120,353" (Jul 2017).
- **Extracted values.** From the per-county filter responses, as `type,county,program,month,value`:
  - `Recipients,Yellowstone,SNAP,Aug 2026,"11,680"`
  - `Recipients,Yellowstone,SNAP,Jul 2025,"12,072"`
  - `Recipients,Big Horn,SNAP,Jul 2025,"2,932"`
  - `Recipients,Petroleum,SNAP,Jul 2025,19`
  - `Households,Yellowstone,SNAP,Jul 2025,"6,342"`
  - `Benefits,Yellowstone,SNAP,Jul 2025,"2,034,560"`

## Parser brief

1. **Session.** Start a session as in §1 (cookies GET, `startSession/viewing`, `bootstrapSession`). Read the State Totals series for Recipients from the bootstrap.
2. **Loop.** For each of `Recipients`, `Households` and `Benefits`, call `set-parameter-value`. Then, for each of the 56 Census county names and finally "State Totals", call `categorical-filter`. Read `AL300_Recips`, `AL300_House` or `AL300_Expend` from the response:
   - decode `paneColumnsData` against the accumulated `dataDictionary` segments, merging each response's segments into the bootstrap's
   - keep `Program == "SNAP"`
   - take `MONTH(Reporting Month)` and `AGG(AdjustedTotals)`.

   Re-filtering the value already selected returns no viz, so filter State Totals last. A pause of 0.3 s between commands was enough for 171 commands.
3. **Assertions.**
   - Each county has 110 months (or more), with no gaps.
   - A name that returns "(None)" is an error.
   - The `filter-all` total equals State Totals plus the county sum.
4. **Rows.**
   - Emit State Totals as `mt:state` with the `state_total` flag.
   - Emit `component_mismatch` whenever the county sum differs from it. That is expected in every month, so document it rather than refuse.
   - Measures are `persons`, `households` and `benefits_usd`.
   - Flag county values equal to 5 as `suppressed` (floor applied); none are expected.
5. **Archive.** Archive the raw JSON responses (bootstrap plus one per filter) with a vintage date. The source has no history, so revisions can only be seen across our own vintages.
6. **Breakage.** If the federated field name, worksheet names or parameter domain change, refuse and check the source again.

## Pipeline (built 2026-10-24)

Built in `fetch/mt.py`, `parse/mt.py` and `commands/mt.py`; tests in
`tests/test_mt.py` on the bootstrap and the first two county filters (Beaverhead,
Big Horn) of the 2026-10-24 session, plus hand-built views for the whole-session
checks.

- **What is fetched.** `fetch mt` runs one session: `startSession/viewing`, the
  bootstrap (State Totals, Recipients), then for Recipients, Households and
  Benefits in turn a `set-parameter-value` where the session is not already on
  the type, one `categorical-filter` per Census county name in alphabetical
  order, then "State Totals", then `filter-all`. That is 178 responses, 43 MB
  on disk (one response gzips from about 240 KB to 35 KB), and each fetch adds
  about as much again. Montana is fetched by hand and is in no scheduled run;
  the dashboard overwrites itself at each monthly refresh, so a refresh nobody
  fetches is lost (issue #7). The session's URLs carry its id, so each
  response is logged against `.../PublicAssistance/commands/<command>` with a
  fragment naming the step, type and unit (`#step=004&type=Recipients&unit=Big+Horn`),
  and named `<HHMMSS>_<step>_<command>_<type>_<unit>`.
- **A response cannot be read alone.** Each response's `dataSegments` adds to a
  dictionary the session accumulates. A county's month values and labels point
  into segment 0 and its counts into segments earlier responses sent: Big Horn,
  the second filter, sends only segment 2 and reads only after Beaverhead's.
  A null segment deletes one, and a parameter change sends segment 0 afresh and
  deletes segment 1. So the parser replays the session in step order, and the
  fetch holds every response in memory and writes the session only once it has
  completed. A dropped connection abandons the session and a new one starts
  after a wait; the first run on 2026-10-24 timed out at step 90 and was
  discarded before anything was committed.
- **Each view names itself.** The response's `Title` worksheet carries the
  selected County and Select Type, and the fetch refuses, before writing, any
  response that does not show the selection it asked for. An unknown name and
  a repeat of the current selection both come back with no worksheet data. A
  parameter change returns the current selection's data for the new type; the
  parser checks that it equals the later filter's.
- **Range.** 111 months, July 2017 to September 2026, in every unit and
  measure. The `TextInfo` worksheet reads "September 2026" on 2026-10-24.
- **All members.** `filter-all` lists exactly the 56 counties and State Totals,
  and its total equals State Totals plus the 56 counties in every month and
  measure, so no other member holds data in any month.
- **Floor.** The footnote differs by type: "minimum of 5 recipients", "minimum
  of 5 households", and for benefits "all monthly amounts ... minimum of 5
  dollars". The parser checks each county's footnote against these and makes a
  county value of 5 null with `suppressed`, so a floored county drops out of the
  sum instead of adding 5. It refuses a value below 5. No SNAP county value is
  5 or below in any month: the smallest are 7 persons, 6 households and $844.
  TANF values do sit at the floor (Petroleum).
- **The county sum is short of State Totals in every month and measure**, so
  every `mt:state` row carries `component_mismatch`: persons 47 to 523 short
  (0.06 to 0.44%), households 32 to 204 (0.08 to 0.36%), benefits $6,141 to
  $69,775 (0.04 to 0.49%). It is widest in the Augusts of 2017 to 2019 (0.44% of
  persons in August 2017). From 2023 it is within section 3's 0.06 to 0.22%.
- **Against FNA** (`fns_state_monthly`, October 2019 to July 2026, 82 months;
  July 2017 to September 2019 and August to September 2026 are `fns_missing`).
  State Totals equal FNA persons in 76 months and FNA households in 77. The
  exceptions:
  - Four months in 2020 where FNA drops for one month and returns:
    - persons in August, September and December, households in August,
      September and November
    - August 2020 persons: FNA 85,636, between 110,122 in July and 104,666 in
      October, where the dashboard equals FNA
    - the dashboard runs smoothly through all four (108,241 in August).
  - March 2021 persons: FNA 98,765, the dashboard 99,765, exactly 1,000 apart.
  - Small gaps in September 2022 persons (+36), August 2021 households (-118)
    and March 2026 (+0.15% on both, as section 4 found).
  
  The panel reconciles the county sum. Outside the 2020 months it is 0.9974 to
  1.0089 of FNA persons and 0.9953 to 1.0000 of households, so `fns_gap` falls
  only on the 2020 months. Persons:
  August 1.261, September 1.112, December 1.125. Households: August 1.346,
  September 1.141, November 1.212. July 2025: State Totals 78,677 persons and
  41,054 households, both equal to FNA; the county sum is 78,504 and 40,977
  (0.9978 and 0.9981).
- **Benefits** (State Totals over FNA) run 0.97 to 1.05 in most months. The
  outliers:
  - above: August 2021 1.282, August 2022 1.249, September 2023 1.257 and
    June 2023 1.110
  - below: August 2020 0.711, the one `fns_benefits_diverge` month, where FNA
    has $26.1 million against the dashboard's $18.6 million.

  July 2025 is $13,487,253 against FNA $13,598,988 (0.992). The cause is
  unconfirmed, as in section 6.
- **Corrections to the sections above.** September 2026 is now present (111
  months, not 110). The FNA match of 41 of 42 months holds for January 2023 to
  June 2026, and over the whole FNA file it is 76 and 77 of 82, with the 2020
  months far apart. The county shortfall reaches 0.44%, not 0.22%. The floor
  footnote covers households and dollars as well as recipients. The parser
  brief's floor flag is implemented as null with `suppressed`, under the
  repository's rule for suppressed cells, rather than keeping the 5.

## Status

`confirmed` (2026-10-24): monthly county persons, households and benefits for all
56 counties, July 2017 to September 2026, read by `fetch mt` through the VizQL
session API. There is still no file and no working export, and the extraction
depends on an undocumented protocol (section 6). As with South Dakota's Power BI
endpoint, the status records that the series is reachable by code.
