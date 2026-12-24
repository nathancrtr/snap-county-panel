# Georgia (ga) — source verification

Checked 2026-12-01 UTC, and again against the live report on 2026-12-04 UTC (the evening of 2026-12-03 US), when the first capture was archived. In the panel from 2026-12-03.

## In brief

Georgia (one Power BI table, 81 months, 2019-10 to 2026-06, from the Department of Human Services' Office of Family Independence report) has households and benefit dollars only, with no count of persons at any level, the one panel state without one. Households alone are its reconciliation gate. Its rows are in the panel and the downloads, and it has no page yet, because the page's figures are all of persons (`site/data.py` `NO_PAGE`).

Households are below FNA in 78 of the 80 compared months, by a median 1.8 percent (ratio 0.888 to 1.001), and 33 months carry `fns_gap`, every one on the low side: 13 of the 39 months to December 2022, 16 of the 23 in 2023 and 2024, and 4 of the 18 since January 2025, when the ratio is 0.972 to 0.993 (July 2025: 711,588 against FNA 719,514, ratio 0.989). December 2023 equals FNA exactly, at 651,249, and June 2020 is 0.1 percent above. The report never says what "Households Receiving SNAP" counts, and the cause of the shortfall is unconfirmed. A reading, side by side over the 12 months from July 2025 to June 2026: the state's dollars are 0.988 to 1.007 of FNA's, and its households 0.972 to 0.993. The households are the table's column `CountOfCase_Ct`, which has no description in the schema (§4). That is what is observed; nothing here says how the column is defined. From July 2025 to June 2026 the state's households fall 8.5 percent and FNA's 7.8 percent. FNA's latest month is August 2026 and the report's is June, so no month is `fns_missing`.

October 2024 is the lowest ratio, 0.888. That month 51 counties, Richmond, Chatham and Lowndes the largest, report 61 to 75 percent more households than in September (143,507 to 235,305 together) and fall back in November (147,883); the other 108 move by between -1.3 and +3.9 percent. The state's total rises 14.8 percent to 789,169 and FNA's 26.5 percent to 888,368. November 2024 is at 0.977, and dollars are 0.789 and 0.795 of FNA in the two months. All 51 counties are among the 55 that DFCS's flyer for disaster SNAP after Hurricane Helene names (section 6), though 27 of them rise in October before the flyer's sign-up dates for their phase. Both months keep `fns_gap` and `fns_benefits_diverge` and carry `disaster_period` on every row, as Florida's November and December 2024 do (decided 2026-12-08). The flag asserts no cause. What the October addition counts, and why FNA's is larger, is unconfirmed.

Benefits are the table's `Issuance`; whether it is gross or net of returns is not stated. The ratio to FNA is 0.95 to 1.05 in 65 of the 78 compared months, with a median of 0.980, and 0.968 to 1.007 since January 2025. Nine months carry `fns_benefits_diverge`, all on the low side (0.789 to 0.945): March and August 2020, March, June and October 2021, April 2022, December 2023, and October and November 2024. None is explained. Four months are 10 to 31 percent above FNA (January, September and October 2022, September 2023), where FNA's figure is low beside the months around it; none is outside the guard.

Two defects in the table are named in the parser, which stops if either changes or another appears:

- April 2023 has no row in any county. Every county is null with `not_reported` on both measures, and the month is `fns_partial`. DHS had the month in February 2024: the bar chart in its OFI deck of that date draws April 2023 at about 715,000 families (section 5).
- In November and December 2021, and again in April and May 2024, every county prints the same dollars in both months. The households differ in every county in 2021, and in all but two in 2024, when Echols (269) and Oconee (634) also print April's households. The table's per-household figure, one statewide number printed on every county's row (§4), tells the two months of each pair apart. In 77 of the 80 months from October 2019 it fits the month's statewide dollars over its statewide households (§4). November 2021 fits it ($497.18 a household against 497) and December 2021 does not ($486.64 against 495). May 2024 fits ($382.61 against 383) and April 2024 does not ($388.27 against 381). A month's dollars fit the figure of the month beside it by chance in 1 of 144 tries. So December 2021 holds November's dollars and April 2024 holds May's. That is inferred, on the reading that the figure was computed from the dollars the agency meant to print. The copies' figures are not carried over from a neighbor: 495 is neither November's 497 nor January's 493, and 381 is neither March's 379 nor May's 383. So they were computed from dollars the table does not print. A check that does not use the figure points the same way. If a month's dollars are its own, a county's dollars per household (against its average over the month before the pair and the month after) should not depend on its change in households between the two months of the pair; read as the wrong month, they move one for one with that change. Across the 159 counties the slope is -0.12 with the dollars read as November 2021's and -1.12 read as December's, and 1.11 read as April 2024's and 0.11 read as May's. The same slope for 130 ordinary months read as their own runs -0.22 to 0.19 in nine of ten, and passes 0.9 only in June and July 2022, when dollars per household fell by a third. That supports the reading; it does not prove it. Only the copies, December 2021 and April 2024, have `benefits_usd` null with `source_defect` in every county (decided 2026-12-04), and their households are kept. November 2021 and May 2024 keep the dollars the table prints, 0.967 and 1.013 of FNA's. FNA's dollars are silent on both pairs: the state's run 0.884 to 1.101 of FNA's from October 2021 to January 2022, and FNA's own April 2024 is high per household beside March and May ($393 against $357 and $367).
- A month outside the two pairs whose dollars do not fit the per-household figure is not refused and nulls nothing; `parse ga` reports it. In this capture that is December 2024 alone: $394.99 a household against a figure of 394, a miss of 0.25 percent. The figure is November's, and before October 2019 the table carried one figure unchanged for months at a time, which is what its two early misses are (§4). Nothing at the county level looks wrong: no county repeats November's dollars, every county's dollars per household are within 2.2 percent of its November figure, and the state's dollars are 0.952 of FNA's, inside the guard. The month's statewide total is exactly $288,170,000, the only one of the 104 months that is a whole thousand dollars; that is unexplained. The month has no flag and no null.
- A repeat in fewer than all 159 counties is not refused and nulls nothing. `parse ga` reports any month from October 2019 in which a quarter or more of the counties (40 of 159) print exactly the month before's households, or its dollars (`parse/ga.py` `REPEAT_SHARE`). In this capture none does: outside the two pairs' dollars, at most 9 counties repeat their households (August and December 2025), and one county its dollars (December 2025).

Decisions (2026-12-03, 2026-12-04 for the copied dollars, and 2026-12-08 for the disaster months):

- Georgia joins the panel and the downloads with households and benefit dollars. It gets no page in this change; `site data` leaves it out by name and says so in its output.
- The window starts in October 2019, the first month of FNA's series in `fns_state_monthly`. The table's months from October 2017 to September 2019 stay in the archive.
- October and November 2024 keep `fns_gap` and no cause is claimed. Both carry `disaster_period` on every row, as Florida's November and December 2024 do (decided 2026-12-08). The flag asserts no cause.
- The six applications and renewals columns are queried into every archived response and are not parsed.
- A capture is stored only when the table's rows or the "Data updated as of" card differ from the last capture's (Kentucky's rule), so a weekly fetch stores nothing in a week DHS has not republished.
- In each copied pair only the copy, the month whose dollars do not fit its per-household figure, has its benefit dollars null with `source_defect`: December 2021 and April 2024. The parser reads the figure as a standing check (decided 2026-12-04; above).
- `fetch ga` joins the weekly scheduled fetch. This is decided and not yet done: the job changes after these pull requests merge, and issue #7 tracks it. Until then `fetch ga` is run by hand.
- No `series_break`. The ratio to FNA is nearer 1 from 2025 than in 2024, and `scripts/check_series_continuity.py` over December 2024 and January 2025 puts the change at 0.009 (a median of 0.976 over the 12 months before, 0.985 over the 12 from), under the 1 percent it can tell from the ratio's usual monthly movement, with no county far from its own history in either month.

**Result: `confirmed` (households and benefit dollars; no persons).** Georgia publishes monthly SNAP households and issuance (benefit dollars) for all 159 counties. The publisher is the Department of Human Services (DHS), through its Division of Family and Children Services (DFCS). The figures are not in a file. They sit in a public Power BI report, "Office of Family Independence Data" (embed title "OFI OIG Data Source"), embedded on DHS's Office of Family Independence (OFI) data page. Its public query endpoint returns the whole county-by-month table in one request. The table runs from October 2017 to June 2026, 104 months, and has no row for April 2023. The report is refreshed about quarterly; the model was last refreshed 2026-11-02, and the page reads "Data updated as of 2026 Q4" (state fiscal year 2026, fourth quarter, April to June 2026). The report has no persons count at any level. The annual *Descriptive Data by County* report that the inventory row names stops at SFY 2020 and has no later edition, live or in the Wayback Machine. The Atlanta Journal-Constitution's October 2025 statewide household figure for June 2025 fits this report's, and the article does not name its source; its one county figure is a share, which this report cannot confirm.

## 1. Index and file discovery

- **The DFCS data pages carry no SNAP county file.**
  - https://dfcs.georgia.gov/data (200, Drupal) links "SNAP (Food Stamps) FNS Reports" to FNA's national data page. It also links "DFCS Descriptive Data Reports Year by Year" and "Click here for OFI data", which goes to the DHS page below.
  - https://dfcs.georgia.gov/data/reports (200) says "Many monthly and yearly reports are available publically through this public website (under reports)". Under "Family Independence Reports" it lists:
    - "Family Independence Outcome Measures and Results (2008-2016)";
    - the notice "The DFCS Office of Family Independence (OFI) no longer provides PDF versions of the Office of Family Independence Outcome Measures & Results Report. For current OFI data, please visit the OFI data page here", linking to the DHS page below;
    - "DFCS Descriptive Data by County (Annual, 2009 - current)".
- **Descriptive Data by County.** https://dfcs.georgia.gov/dfcs-descriptive-data-reports-year (200), "DFCS Descriptive Data Reports by Year - Related Files", lists twelve PDFs, FY 2009 to FY 2020. The newest is "DFCS Descriptive Data FY 2020" (PDF, 1.4 MB) at https://dfcs.georgia.gov/document/document/dfcs-descriptive-data-fy-2020/download. It is served as `Descriptive Data Report SFY 2020_12142020.PDF`, and its PDF creation date is 2020-12-14. The Wayback CDX for the prefix `dfcs.georgia.gov/document/` (1,707 URLs) holds no descriptive-data edition later than FY 2020. Annual only (§4).
- **The monthly county source.**
  - Page a person opens: https://dhs.georgia.gov/division-family-children-services-office-family-independence ("Division of Family & Children Services - Office of Family Independence", 200, Drupal node 17201). It has no static data and one iframe, `https://app.powerbigov.us/view?r=eyJrIjoiMTc4MmRmZDMtNWU5ZC00YTBmLTg3NmItNzM0ZGRjMjllNmIxIiwidCI6IjUxMmRhMTBkLTA3MWItNGI5NC04YWJjLTllYzQwNDRkMTUxNiJ9`, titled "OFI OIG Data Source".
  - The `r` parameter is base64 for `{"k":"1782dfd3-5e9d-4a0f-876b-734ddc29e6b1","t":"512da10d-071b-4b94-8abc-9ec4044d1516"}`. `k` is the report's public resource key and `t` the State of Georgia's Power BI tenant.
  - The report was not rendered in a browser. Its definition and data were read through Power BI Gov's public API, the same route `fetch/sd.py` uses for South Dakota.
  - On 2026-12-04 the page carried the same iframe and key, and the definition the same model id and `LastRefreshTime` (338,073 bytes).
- **The report definition.**
  - `GET https://wabi-us-gov-iowa-api.analysis.usgovcloudapi.net/public/reports/1782dfd3-5e9d-4a0f-876b-734ddc29e6b1/modelsAndExploration?preferReadOnlySession=true` with header `X-PowerBI-ResourceKey: 1782dfd3-5e9d-4a0f-876b-734ddc29e6b1` returned 200 (338,055 bytes). The same call to the `wabi-us-gov-virginia-api` host returned 401.
  - Model: id `335716`, name `OFI_OIG_Transparency_PROD_Automation`, `LastRefreshTime` `2026-11-02T17:30:28.63`, `refreshEnabled: false`. That last field suggests the model is republished by hand rather than on a schedule (unconfirmed).
  - The report is in the newer PBIR layout: its pages and visuals are in `exploration.explorationContent.explorationDocument`, a JSON string, not in `sections[].visualContainers[].config`.
  - Three pages are visible: "OFI", "OFI-New-KPI" and "OIG". The other 18 are hidden tooltip and drill pages.
  - Page "OFI" has a combo chart titled "Households Receiving SNAP" by `trans_ofi_sfy_dim.MONTH`, a county shape map (legend text "Households Receiving SNAP Lower … Higher"), slicers on `trans_ofi_sfy_dim.YEAR`, `trans_ofi_sfy_dim.MONTH` and `trans_county_dim.COUNTY_NAME`, and the text boxes "State Fiscal Year (July 1 - June 30)", "Data updated as of " and "Note: Beginning March 23,2020 additional SNAP benefits were allotted to Georgia families in response to the COVID-19 pandemic."
  - Its hidden "Tooltip" page has a card "Avg households receiving SNAP" and the text "The data shown represents monthly average of selected quarter(s)."
- **The schema.** `POST https://wabi-us-gov-iowa-api.analysis.usgovcloudapi.net/public/reports/conceptualschema`, body `{"modelIds":[335716],"userPreferredLocale":"en-US"}`, same header, returned 200. The SNAP table is `SRC_TRANS_OFI_SNAP_FS_CASES`. Its columns are:
  - identifiers: `COUNTY`, `SFY`, `Year`, `SFY Qtr`, `Month`, `MonthYear`;
  - counts: `CountOfCase_Ct`, `Issuance`, `PerHousehold`;
  - applications and renewals: `SNAP Approved`, `SNAP Denied`, `SNAP Processed`, `SNAP Renewals Approved`, `SNAP Renewals Terminated`, `SNAP Renewals Received`;
  - `Column15` … `Column34`, empty in July 2025.

  Its measures are `Selected County12`, `Households receiving SNAP1`, `Households receiving SNAP per1 1,000` and `New KPI Map1`. A separate card reads `SHAREPOINT_COMMON_QUARTER_UPD.CURRENT_QUARTER_UPDATE`, which returned "2026 Q4".
- **The request that returns the county table.** `POST https://wabi-us-gov-iowa-api.analysis.usgovcloudapi.net/public/reports/querydata?synchronous=true`, headers `X-PowerBI-ResourceKey: 1782dfd3-5e9d-4a0f-876b-734ddc29e6b1` and `Content-Type: application/json`, with this body (the `Window` count is raised past the 16,536 rows):

  ```json
  {"version":"1.0.0","modelId":335716,"cancelQueries":[],"queries":[{"Query":{"Commands":[{"SemanticQueryDataShapeCommand":{
    "Query":{"Version":2,"From":[{"Name":"t0","Entity":"SRC_TRANS_OFI_SNAP_FS_CASES","Type":0}],
      "Select":[
        {"Column":{"Expression":{"SourceRef":{"Source":"t0"}},"Property":"COUNTY"},"Name":"county"},
        {"Column":{"Expression":{"SourceRef":{"Source":"t0"}},"Property":"SFY"},"Name":"sfy"},
        {"Column":{"Expression":{"SourceRef":{"Source":"t0"}},"Property":"Year"},"Name":"year"},
        {"Column":{"Expression":{"SourceRef":{"Source":"t0"}},"Property":"Month"},"Name":"month"},
        {"Aggregation":{"Expression":{"Column":{"Expression":{"SourceRef":{"Source":"t0"}},"Property":"CountOfCase_Ct"}},"Function":0},"Name":"households"},
        {"Aggregation":{"Expression":{"Column":{"Expression":{"SourceRef":{"Source":"t0"}},"Property":"Issuance"}},"Function":0},"Name":"benefits_usd"}]},
    "Binding":{"Primary":{"Groupings":[{"Projections":[0,1,2,3,4,5]}]},"DataReduction":{"DataVolume":4,"Primary":{"Window":{"Count":30000}}},"Version":1},
    "ExecutionMetricsKind":1}}]}}]}
  ```

  It returned 200 with `IC: true` (complete) and 16,536 rows: 159 counties × 104 months, one row per county-month (a `Count` of `COUNTY` was 1 in every group). The response is Power BI's compressed DSR format (value dictionaries, repeat and null bitmasks); `parse/sd.py` `decode_dsr` decodes it.
- **The request `fetch ga` sends** (`fetch/ga.py` `table_body`) asks for more, so that each archived capture holds every named column of the table: it groups by `COUNTY`, `SFY`, `Year`, `SFY Qtr`, `Month` and `MonthYear`, sums `CountOfCase_Ct`, `Issuance`, `PerHousehold` and the six applications and renewals columns, and counts the table's rows behind each county-month (`rows`, 1 in all 16,536). On 2026-12-04 it returned 1,140,672 bytes, `IC: true`. A second request reads the "Data updated as of" card; its one-row result names its cell by column (`"G0":"2026 Q4"`) where a longer result lists cells under `C`.
- **How a response encodes the table**, as read in the archived file. The rows come county by county. The response's dictionary of county names holds the first 100; from Mitchell on, a county's first row gives its name as text. A row lists only the cells that differ from the row above, with a bitmask (`R`) naming the ones carried over, so a county's households can be absent from its row (Worth, November 2025, takes December's 2,019).
- **Identifiers.** None is minted per session. The resource key and tenant come from the iframe `src`; the model id comes from `modelsAndExploration`; no cookie, token or session call is needed. They are not permanent, though. The Wayback captures of the OFI page show the key changing:

  | capture | key |
  |---|---|
  | 2019-08-20 | `2d23b1c7-…` |
  | 2021-01-25 | `ddcc6833-…` |
  | 2022-12-04 to 2024-06-08 | `6d9ac9ea-…`, linked rather than embedded |
  | 2025-07-07 and 2026-10-21 | `1782dfd3-…`, the current one |

  Today the 2021 and 2022–2024 keys return 401 `UnableToFindKeyInDBorCacheException`. The 2019 key still answers, with a model last refreshed 2019-07-02 (see §5). A fetcher should read the key from the live page and the model id from `modelsAndExploration` on every run.
- **Other places checked:**
  - "OFI Monthly Data Report", https://dhs.georgia.gov/document/document/office-family-independence/download (200, served as `Office of Family Independence 2.27.24.pdf`, `Last-Modified` 2024-03-13, 19 pages): a slide deck with statewide charts only. Page 12, "SNAP Families", reads "There were 669,370 total SNAP families in January 2024. (Source: DFCS Transparency Data)". Page 11 reads "SNAP issuance in January 2024 totaled $259,492,630." Both equal the Power BI report's January 2024 statewide sums exactly, so "DFCS Transparency Data" is this model.
  - DHS board decks "dec-2022-division-family-and-children-services-office-family-independence" (13 pages) and "division-family-children-services-office-family-independence-august-2023" (14 pages), both 200: no "county" text.
  - https://dhs.georgia.gov/organization/about/dhs-data (200): links only the four division data pages.
  - https://dhs.georgia.gov/transparency and https://dfcs.georgia.gov/transparency: 404.
  - `data.georgia.gov` does not resolve. No state open-data portal was found.
  - Wayback CDX for `dhs.georgia.gov/document/` (1,997 URLs): no SNAP county report series; the OFI items are board presentations.
- **The Atlanta Journal-Constitution (AJC) article.** "1 in 8 Georgians get SNAP benefits. They'll lose them Saturday." (AJC, 2025-10-28, `lamm2025`, https://www.ajc.com/politics/2025/10/1-in-8-georgians-get-snap-benefits-theyll-lose-them-saturday, read through a fetch tool; curl got 202 with an empty body). It says "The latest county-level data available for June 2025 shows more than 705,000 households" and "Calhoun County, in southwest Georgia, has the highest share (45%) of households in the state receiving benefits as of June." It names no source for these. The other sources it names are "2024 data from the U.S. Department of Agriculture" and "2015-2017 U.S. Census data". The Power BI report gives 705,815 households statewide for June 2025 and 677 for Calhoun. FNA's June 2025 count is 715,300, and FNA's bi-annual county file covers January and July, not June. So the AJC very probably used this report, though that is inferred, not stated.

## 2. Format

- **Power BI report, read through the public `querydata` endpoint**; the response is JSON. No file download or export is offered on the page. The UI's export setting was not checked because the page was not rendered.
- **Values.** `CountOfCase_Ct` and `Issuance` are integers (whole dollars). `PerHousehold` is a decimal in some months ("370.39966992177926" in January 2023) and a whole number in others (381 in July 2025).
- **Calendar fields.** Each row carries `SFY` (state fiscal year, July to June), calendar `Year`, and `Month` as an English month name. July 2025 has `SFY` 2026 and `Year` 2025. `SFY Qtr` is text ("2026 Q1" for July 2025). `MonthYear` is the fiscal year followed by the month's place in it, July being 01: 202601 for July 2025 and 202612 for June 2026. All four agree with `Year` and `Month` in every row, and the parser refuses a row where they do not.
- **The report's own month dimension differs.** `trans_ofi_sfy_dim.YEAR` holds the SFY, not the calendar year. Querying the measure with `trans_ofi_sfy_dim.YEAR=2025, MONTH='July'` returns July **2024**. Use the fact table's own `Year` and `Month`.
- **Descriptive Data FY 2020** (for reference): an 85-page PDF made with Telerik Reporting, with a clean text layer. The SNAP county table is on pages 25 to 28.

## 3. Geography

- **Counties.** All 159 Georgia counties, every month, in title case: "Appling" … "Worth", with "Ben Hill", "Jeff Davis", "McDuffie", "McIntosh", and "Dekalb" (not "DeKalb"). These map one to one onto the 159 Census counties. No unit spans counties, and there is no statewide row: the statewide figure is the sum of the counties.
- **Units off the county grid.** No out-of-state, unknown-county or state-office units appear.

## 4. Measures

- **`CountOfCase_Ct` (households).** The report labels it "Households Receiving SNAP"; the OFI deck calls the same number "SNAP families". The schema gives no definition: whether it counts households active in the month, issued in the month, or on a given day is unconfirmed. The 2019 report's equivalent column was named "FS Household Counts (Avg active each month)".
- **`Issuance` (benefit dollars).** Benefit dollars issued per county-month. Whether this is gross or net of adjustments is not stated. The note on page "OFI" says the COVID-19 emergency allotments, from March 2020, are included; issuance per household rises from about $260 in February 2020 to about $363 in March 2020.
- **`PerHousehold` is a statewide figure repeated on every county row.** In July 2025 every county reads 381.0; the statewide issuance divided by households is $270,851,928 / 711,588 = $380.6. It is not a county measure. From October 2019 it is a whole number of dollars in 68 months, 65 of them the statewide ratio rounded to the nearest dollar, and unrounded in 12 (October 2019 to March 2020, January to March 2023, April to June 2025), each within $0.00054 of the ratio. The parser reads it as a check on the dollars and never emits it. It tells the two forms apart by value. A figure with no fractional part fits when it is within half a dollar of the statewide dollars over households, computed exactly; at an exact half both neighboring dollars fit, since no month shows which way the report rounds a half. Any other figure fits when it is within a cent. It fits in 77 of the 80 months; the three that miss, all whole-number months, are December 2021 and April 2024, by $8.36 and $7.27 (§6), and December 2024, by $0.99. Before October 2019 the table carried one figure unchanged for months at a time, 266.73 from March to August 2018 and 265.39 from March to July 2019, and the two months that miss, May 2018 and May 2019, by about 0.2 percent, are inside those runs.
- **No persons.** The table has no persons or recipients column at any level; `Column15` to `Column34` are empty. The panel would carry `households` and `benefits_usd` only.
- **Other measures, not panel measures:** `SNAP Approved`, `SNAP Denied` and `SNAP Processed` (applications), and `SNAP Renewals Approved`, `SNAP Renewals Received` and `SNAP Renewals Terminated`. July 2025 statewide: 32,635 approved, 23,972 denied, 56,607 processed; 11,971 renewals approved, 12,341 terminated, 24,312 received. They are in every archived capture and are not parsed (decided 2026-12-03). Unlike the two panel measures, they have empty cells: `SNAP Approved` in 17 of the 16,536 county-months, `SNAP Renewals Terminated` in 16, `SNAP Denied` in 5 and `SNAP Processed` in 1.
- **The dashboard's own statewide measure is not the sum.** With no county selected, the measure `Households receiving SNAP1` returns exactly one fifth of the county sum: 142,317.6 for July 2025 against 711,588. With one county selected, it equals that county's `CountOfCase_Ct` (Fulton, July 2024: 70,565). The divisor is unexplained. A parser should sum `CountOfCase_Ct` and never read this measure.
- **Descriptive Data FY 2020, county SNAP table** (pages 25 to 28), header lines verbatim: "FOOD STAMPS" / "STATE FISCAL YEAR 2020" / "MONTHLY AVERAGE MONTHLY AVERAGE" / "COUNTY TOTAL BENEFIT DOLLARS" / "HOUSEHOLDS RECIPIENTS". The rows read like "APPLING 1,638 3,554 $5,802,732", and the total line is "STATE TOTAL 659,211 1,396,081 $2,328,661,042".
  - Measures: SFY averages of monthly households and recipients, plus SFY total dollars. This is the only public Georgia source with county persons, and it ends with SFY 2020 (July 2019 to June 2020).
  - Page 29, "Georgia's Food Stamp Households", gives statewide households by month for SFY 2015 to SFY 2020, for example "SFY2020 604,289 610,439 …". These differ slightly from the Power BI model's months: July 2019 is 604,289 there and 604,768 in the model.

## 5. Months

- **In the model.** October 2017 to June 2026, 104 months. April 2023 is absent: no row for any county, with the statewide list going "March" then "May" in calendar 2023. Every other month has 159 county rows and no nulls. The smallest county-month count is 154 households.
- **In the panel.** October 2019, the first month of FNA's series, to June 2026: 81 calendar months, 80 with rows and April 2023 with none.
- **April 2023 was once published.** DHS's "OFI Monthly Data Report" of 2/27/2024 (section 1) charts "SNAP Families" by month from January 2023 to January 2024 and draws a bar for April 2023, between March's and May's. The slide prints one number, 669,370 for January 2024. Scaling the bars' heights in the PDF by that number gives the table's own figure for each of the other eleven months to within 75 households, and about 715,000 for April 2023 (FNA has 750,630). That is a reading of a chart and is not in the panel.
- **July 2025: present.** Rows (county, households, issuance):
  - Appling 1,690, $621,953
  - Calhoun 688, $234,135
  - Chatham 18,583, $6,970,579
  - Dekalb 55,114, $21,904,363
  - Fulton 75,554, $27,510,346
  - Worth 2,031, $687,776
  - Statewide sum of the 159 counties: **711,588 households, $270,851,928**.
- **Latest month: June 2026,** 651,309 households and $245,831,342. The page's "Data updated as of" card reads "2026 Q4" (SFY 2026 Q4 = April to June 2026). The model was refreshed on 2026-11-02, so the lag is about four to five months and updates come a quarter at a time (inferred from the card's wording; the dates of earlier refreshes are unknown).
- **Earlier vintages.** The 2019 report (key `2d23b1c7-…`, model `247244`, refreshed 2019-07-02) still answers. It had county data by quarter (`Summ_Qtr_for_FS_Cases (2)`) and statewide data by quarter only, for example "2018 Q2, Oct 2017 - Dec 2017, 735498". The current model's October to December 2017 months average 740,036, 0.6% higher. That points to revision or a changed definition between vintages (unconfirmed which).
- **No archive of past vintages exists.** The Wayback Machine holds no capture of the API, so the project's first fetch will be the first archived copy of the data.

## 6. Hazards

- **Fetching.**
  - The first check, on 2026-12-01, used curl with a generic browser user agent (Chrome 129 on macOS).
  - On 2026-12-04 every request was made with the project's own agent (`snap-county-panel/0.1 (research archive; ...)`): the DHS page answered 200 through Cloudflare with no challenge, and the definition, the schema and both queries answered 200. `fetch ga` sends no other agent and does not fall back to a browser's.
  - The Power BI API answered on the `wabi-us-gov-iowa-api` host only.
  - The rendered report was not opened in a browser.
  - **Bytes repeat for a while.** A response carries a job id and a timestamp, but four pulls of the table query over 13 minutes on 2026-12-04 returned the same bytes, job id and timestamp included, so the service was answering from a cache. How long it keeps an answer was not established. South Dakota's responses, from the same service, differ from pull to pull (`fetch/sd.py`). `fetch ga` therefore compares the decoded rows with the last capture's and does not rely on the bytes.
- **The key changes.** The embed key has changed at least three times since 2019, and dead keys return 401 (§1). Scrape the iframe `src` each run, and refuse if the model's table or column names change.
- **The data are overwritten in place.** The model is one live dataset, not a series of files, and an older model differs from the current one for the same months (§5). Each capture is a vintage of the whole series; one is stored whenever the table's rows or the card's value have changed since the last.
- **Missing month.** April 2023 is not in the model. Emit null `not_reported` rows for it, not zeros.
- **Copied issuance.** In two pairs of months every county prints the same issuance in both months, while households change:
  - November and December 2021, statewide $379,227,750 in each; December is the copy;
  - April and May 2024, statewide $250,892,968 in each; April is the copy.

  Both are in the panel's window. The per-household figure says which month of each pair the dollars belong to, November 2021 and May 2024 (*In brief*, and §4 for what "fits" means), so the copies, December 2021 and April 2024, have `Issuance` null with `source_defect`. The parser names each pair with its copy. It refuses a pair with the same dollars in every county that it does not name, and a named pair in which the month that does not fit the figure is not the named copy alone: both months fit, neither does, or the one that fits is the named copy. A repeat in fewer counties, or a month outside the pairs that does not fit the figure, is reported by `parse ga` and not refused.
- **Households against FNA.** This is a comparison of the table's statewide sums with FNA's Georgia rows in `data/interim/fns_state_monthly.parquet` (FNA's files archived 2026-12-03, data as of 2026-11-13), October 2019 to June 2026, the 80 months both have. The figures are from `snap-panel build`.

  | month | state households | FNA households | ratio | state issuance | FNA benefits | ratio |
  |---|---|---|---|---|---|---|
  | 2019-10 | 613,409 | 637,219 | 0.963 | 164,274,543 | 172,363,745 | 0.953 |
  | 2020-03 | 613,102 | 656,081 | 0.934 | 222,649,375 | 246,518,632 | 0.903 |
  | 2023-01 | 795,569 | 804,567 | 0.989 | 294,678,495 | 287,730,242 | 1.024 |
  | 2023-05 | 688,157 | 730,943 | 0.941 | 254,350,820 | 263,026,481 | 0.967 |
  | 2023-12 | 651,249 | 651,249 | 1.000 | 255,509,143 | 270,261,206 | 0.945 |
  | 2024-10 | 789,169 | 888,368 | 0.888 | 294,880,425 | 373,555,334 | 0.789 |
  | 2025-07 | 711,588 | 719,514 | 0.989 | 270,851,928 | 271,184,355 | 0.999 |
  | 2026-06 | 651,309 | 663,282 | 0.982 | 245,831,342 | 248,732,494 | 0.988 |

  - Households: median ratio 0.982, range 0.888 to 1.001. Thirty-three of the 80 months fall outside the 2% tolerance, all on the low side: 3 in 2019, 3 in 2020, 5 in 2021, 2 in 2022, 7 in 2023, 9 in 2024, 3 in 2025 and 1 in 2026. From October 2019 to March 2020 the ratio is 0.934 to 0.967; from April 2020 to February 2021 it is 0.982 to 1.001; since January 2025 it is 0.972 to 0.993.
  - December 2023 matches FNA exactly, although FNA's own persons that month (1,339,647) dip against the months either side. FNA may have taken that month's households from the same state system.
  - October and November 2024. The table's own households rise 14.8 percent in October 2024, from 687,664 to 789,169, and fall to 710,069 in November. The rise is in 51 counties, each 61 to 75 percent above its September count: Appling, Atkinson, Bacon, Ben Hill, Berrien, Brantley, Bryan, Bulloch, Burke, Camden, Candler, Charlton, Chatham, Clinch, Coffee, Colquitt, Columbia, Dodge, Echols, Effingham, Emanuel, Evans, Glascock, Glynn, Irwin, Jeff Davis, Jefferson, Jenkins, Johnson, Lanier, Laurens, Liberty, Lincoln, Long, Lowndes, McDuffie, McIntosh, Montgomery, Pierce, Richmond, Taliaferro, Tattnall, Telfair, Tift, Toombs, Treutlen, Ware, Warren, Washington, Wayne and Wheeler. Together they go from 143,507 households to 235,305 and back to 147,883, and their issuance from $54.8 million to $76.7 million and back to $57.0 million. The other 108 counties move by between -1.3 and +3.9 percent. FNA's October households rise further, from 702,215 to 888,368, which leaves the state 99,199 below FNA (0.888), and FNA's benefits are $373.6 million and $351.9 million in the two months against the state's $294.9 million and $279.6 million. So the table holds a one-month addition in those counties, and FNA's count holds a larger one.
  - The 51 counties are all among the 55 named by DFCS's flyer for disaster SNAP (D-SNAP) after Hurricane Helene. It was read once, on 2026-12-08, from the Wayback Machine's capture of 2024-11-10, https://web.archive.org/web/20241110090403/https://dfcs.georgia.gov/document/document/d-snap-flyerpdf/download (one page, created 2024-10-28 by its metadata). The pipeline does not read it, so it is not in the archive. The flyer runs D-SNAP in four phases by county, from October 21 to 26, 2024, for Bryan, Chatham, Effingham, Liberty and Long, from October 29 to November 4 for 22 counties, from November 7 to 14 for 12, and from November 18 to 23 for 16. The other four it names, Brooks, Cook and Thomas (the second phase) and Screven (the third), rise 0.3 to 1.6 percent. No county it does not name rises more than 3.9 percent. So the addition is in 51 of the 55 counties the flyer names and in no other county. What it counts is unconfirmed, and the flyer does not settle it. It says D-SNAP is for households not already on regular SNAP. And 27 of the 51 rise in October, by 61.1 to 75.4 percent, before their phase's sign-up opened, the 11 of the third phase on November 7 and the 16 of the fourth on November 18. The second phase's window, for 19 of the 51, opened on October 29, and only the first phase's 5 had a window wholly inside October. The added households average $239 of issuance, against $382 a household in the same counties in September. Why FNA's addition is larger is unconfirmed too. A second DFCS file captured the same day, `d-snap-locations-phase-2pdf`, was not opened. Both months carry `disaster_period` (decided 2026-12-08), which asserts no cause; issue #58 holds the open questions.
  - Issuance: median ratio 0.980 over the 78 months compared (December 2021 and April 2024, the two copies, are null), range 0.789 to 1.315. The high of 1.315 is September 2023, where FNA's figure is low; September 2022 is at 1.28 and October 2022 at 1.25 for the same reason. Nine months are below 0.95 (*In brief*). Since January 2025 the ratio is 0.968 to 1.007.
  - There are no persons to compare with FNA.
- **Definitions are undocumented.** The report never says what "Households Receiving SNAP" counts or what "Issuance" includes. The OFI deck calls the household count "SNAP families".
- **Suppression:** none found, and none can be ruled out. Neither the page nor the report's archived definition mentions withheld counts, and no county's households are blank in any month the model holds. The smallest is 154 households (Taliaferro, June 2023), so a floor below that would not show. Checked 2026-12-24 by searching the text of every archived file for wording about withheld counts, and by the smallest figures printed.
- **Which copy is read.** `parse ga` reads the newest capture for every month, so a month DHS restates carries the restated figures.

## 7. Download check

- **Files and responses, all fetched 2026-12-01 with curl and the browser agent:**

  | file | bytes | notes |
  |---|---|---|
  | `modelsAndExploration` (key `1782dfd3-…`) | 338,055 | report definition |
  | conceptual schema | 35,610 | |
  | statewide `querydata` | 8,645 | 104 rows, `IC: true` |
  | county `querydata` (§1 body) | 655,969 | 16,536 rows, `IC: true` |
  | `Descriptive Data Report SFY 2020_12142020.PDF` | 1,466,421 | 85 pages |
  | `descriptive_data_report_syf_2019_01082020.pdf` | 1,471,178 | not examined |
  | `Office of Family Independence 2.27.24.pdf` | 657,352 | 19 pages |

- **The first archived capture, fetched 2026-12-04 by `snap-panel fetch ga` with the project's agent** (`data/raw/ga/2026-12-04/`):

  | file | bytes | notes |
  |---|---|---|
  | `division-family-children-services-office-family-independence.html` | 79,618 | the DHS page with the iframe |
  | `modelsAndExploration.json` | 338,073 | report definition; model `335716`, `LastRefreshTime` `2026-11-02T17:30:28.63` |
  | `conceptualschema.json` | 35,610 | every table and column of the model |
  | `querydata_SHAREPOINT_COMMON_QUARTER_UPD.json` | 1,656 | the card: "2026 Q4" |
  | `querydata_SRC_TRANS_OFI_SNAP_FS_CASES.json` | 1,140,672 | the table: 16,536 rows, 16 columns, `IC: true` |

  Its July 2025 rows equal the ones in §5, and its statewide sums for January 2024, 669,370 households and $259,492,630, equal the two figures the OFI deck prints (§1).
- **Statewide query.** It grouped `SRC_TRANS_OFI_SNAP_FS_CASES` by `SFY`, `Year` and `Month`, summing `CountOfCase_Ct` and `Issuance`. Every month had a `Count` and a distinct count of `COUNTY` of 159. Its sums equal the county query's sums, for example July 2025: 711,588 and $270,851,928.
- **County query, decoded rows:**
  - "Appling, SFY 2026, 2025, July, 1690, 621953, 381"
  - "Fulton, SFY 2023, 2023, January, 87491, 30617794"
  - "Dekalb, SFY 2026, 2026, June, 50157, 19551194"
- **Descriptive Data FY 2020.** Page 25 begins "FOOD STAMPS", "STATE FISCAL YEAR 2020", then the header lines quoted in §4, then "APPLING 1,638 3,554 $5,802,732" and "ATKINSON 778 1,725 $2,715,304". Page 28 ends "WORTH 2,022 4,046 $6,571,915" and "STATE TOTAL 659,211 1,396,081 $2,328,661,042".

## Parser brief

As built on 2026-12-03 (`fetch/ga.py`, `parse/ga.py`, `commands/ga.py`).

1. **Find the report.** Fetch https://dhs.georgia.gov/division-family-children-services-office-family-independence and take the `app.powerbigov.us/view?r=` iframe. Base64-decode `r` for the key `k`. A page with no such iframe, or with two different ones, is refused.
2. **Read the definition.** `GET …/public/reports/<k>/modelsAndExploration?preferReadOnlySession=true` on `wabi-us-gov-iowa-api.analysis.usgovcloudapi.net`, header `X-PowerBI-ResourceKey: <k>`. Take the one model's `id` and `LastRefreshTime`. Refuse if the schema (`conceptualschema`) lacks `SRC_TRANS_OFI_SNAP_FS_CASES`, the card's table, or any column the queries name.
3. **Pull the table.** Send the `querydata` body of `fetch/ga.py` `table_body` (§1), then the query for `SHAREPOINT_COMMON_QUARTER_UPD.CURRENT_QUARTER_UPDATE`, the "Data updated as of" value. Refuse an incomplete result (`IC` false). Archive the five responses, the table last, when the table's rows or the card's value differ from the last capture's. When the last capture's table was asked for with other columns than today's query, its rows are not compared: the capture is stored, and the run's output and the table's log line (`note`) say which columns were added or taken out. `parse ga` reads the newest logged table response and does not run the short-fetch check (`commands/_util.py` `files_in_vintage`), because the table is stored last and so a table on file means its capture is whole (decided 2026-12-08).
4. **Decode.** `parse/sd.py` `decode_dsr`. The benefit month is `Year` plus `Month` (an English name), never the `trans_ofi_sfy_dim` fields; `SFY`, `SFY Qtr` and `MonthYear` must agree with it. Measures: `households` from `CountOfCase_Ct` and `benefits_usd` from `Issuance`. There is no persons measure. `PerHousehold` is read as a check only (step 6); the applications and renewals columns and the `Households receiving SNAP1` measure are not read. Refuse a county-month built from more than one row of the table.
5. **Check the counties and months.** 159 counties a month; "Dekalb" is DeKalb (13089) and the other names are the Census names. Months are emitted from October 2019. All 159 counties get null `not_reported` rows for April 2023; any other month without rows, and an April 2023 that has them, is refused.
6. **Flag copied issuance.** Two pairs are named, November and December 2021 and April and May 2024, in each of which every county's `Issuance` is the same in both months, each with the month that holds the copy: December 2021 and April 2024. Only the copy's `benefits_usd` is null with `source_defect`. Each month's rows must carry one per-household figure, and a number; in each pair the named copy must be the one month whose dollars do not fit it (§4). Anything else is refused, as is a repeat in every county in a month not named, or a named month that no longer repeats. `parse ga` prints any other month from October 2019 whose figure does not fit, and any month in which a quarter or more of the counties repeat the month before's households or dollars; nothing is nulled for either.
7. **Flag the Helene months.** Every row of October and November 2024 carries `disaster_period` (`parse/ga.py` `MONTH_FLAGS`, decided 2026-12-08).
8. **Reconcile.** Households against FNA; dollars are a diagnostic. *In brief* has the result.
9. **Fetch on a schedule.** `fetch ga` is safe to run weekly: it stores a capture only when the table or the card has changed. The model is overwritten in place and the Wayback Machine keeps none of it, so a quarter that is missed is lost. Adding it to the weekly scheduled fetch is decided (2026-12-03) and not yet done; issue #7 tracks it.
