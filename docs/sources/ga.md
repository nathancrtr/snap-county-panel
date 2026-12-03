# Georgia (ga) — source verification

Checked 2026-12-01 UTC.

**Result: `confirmed` (households and benefit dollars; no persons).** Georgia publishes monthly SNAP households and issuance (benefit dollars) for all 159 counties. The publisher is the Department of Human Services (DHS), through its Division of Family and Children Services (DFCS). The figures are not in a file. They sit in a public Power BI report, "Office of Family Independence Data" (embed title "OFI OIG Data Source"), embedded on DHS's Office of Family Independence (OFI) data page. Its public query endpoint returns the whole county-by-month table in one request. The table runs from October 2017 to June 2026, 104 months. April 2023 is missing from the model, so the panel window holds 41 months, January 2023 to June 2026, July 2025 among them. The report is refreshed about quarterly; the model was last refreshed 2026-11-02, and the page reads "Data updated as of 2026 Q4" (state fiscal year 2026, fourth quarter, April to June 2026). The report has no persons count at any level. Its statewide households run a median 2.0% below FNA's households (0.89 to 1.00 in 2023 and 2024, 0.97 to 0.99 since January 2025), so about half the months would carry `fns_gap`. Issuance is within 3% of FNA's benefits in most months. The annual *Descriptive Data by County* report that the inventory row names stops at SFY 2020 and has no later edition, live or in the Wayback Machine. The Atlanta Journal-Constitution's October 2025 statewide household figure for June 2025 fits this report's, and the article does not name its source; its one county figure is a share, which this report cannot confirm.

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
- **The Atlanta Journal-Constitution (AJC) article.** "1 in 8 Georgians get SNAP benefits. They'll lose them Saturday." (AJC, 2025-10-28, https://www.ajc.com/politics/2025/10/1-in-8-georgians-get-snap-benefits-theyll-lose-them-saturday, read through a fetch tool; curl got 202 with an empty body). It says "The latest county-level data available for June 2025 shows more than 705,000 households" and "Calhoun County, in southwest Georgia, has the highest share (45%) of households in the state receiving benefits as of June." It names no source for these. The other sources it names are "2024 data from the U.S. Department of Agriculture" and "2015-2017 U.S. Census data". The Power BI report gives 705,815 households statewide for June 2025 and 677 for Calhoun. FNA's June 2025 count is 715,300, and FNA's bi-annual county file covers January and July, not June. So the AJC very probably used this report, though that is inferred, not stated.

## 2. Format

- **Power BI report, read through the public `querydata` endpoint**; the response is JSON. No file download or export is offered on the page. The UI's export setting was not checked because the page was not rendered.
- **Values.** `CountOfCase_Ct` and `Issuance` are integers (whole dollars). `PerHousehold` is a decimal.
- **Calendar fields.** Each row carries `SFY` (state fiscal year, July to June), calendar `Year`, and `Month` as an English month name. July 2025 has `SFY` 2026 and `Year` 2025.
- **The report's own month dimension differs.** `trans_ofi_sfy_dim.YEAR` holds the SFY, not the calendar year. Querying the measure with `trans_ofi_sfy_dim.YEAR=2025, MONTH='July'` returns July **2024**. Use the fact table's own `Year` and `Month`.
- **Descriptive Data FY 2020** (for reference): an 85-page PDF made with Telerik Reporting, with a clean text layer. The SNAP county table is on pages 25 to 28.

## 3. Geography

- **Counties.** All 159 Georgia counties, every month, in title case: "Appling" … "Worth", with "Ben Hill", "Jeff Davis", "McDuffie", "McIntosh", and "Dekalb" (not "DeKalb"). These map one to one onto the 159 Census counties. No unit spans counties, and there is no statewide row: the statewide figure is the sum of the counties.
- **Units off the county grid.** No out-of-state, unknown-county or state-office units appear.

## 4. Measures

- **`CountOfCase_Ct` (households).** The report labels it "Households Receiving SNAP"; the OFI deck calls the same number "SNAP families". The schema gives no definition: whether it counts households active in the month, issued in the month, or on a given day is unconfirmed. The 2019 report's equivalent column was named "FS Household Counts (Avg active each month)".
- **`Issuance` (benefit dollars).** Benefit dollars issued per county-month. Whether this is gross or net of adjustments is not stated. The note on page "OFI" says the COVID-19 emergency allotments, from March 2020, are included; issuance per household rises from about $260 in February 2020 to about $363 in March 2020.
- **`PerHousehold` is a statewide figure repeated on every county row.** In July 2025 every county reads 381.0; the statewide issuance divided by households is $270,851,928 / 711,588 = $380.6. It is not a county measure.
- **No persons.** The table has no persons or recipients column at any level; `Column15` to `Column34` are empty. The panel would carry `households` and `benefits_usd` only.
- **Other measures, not panel measures:** `SNAP Approved`, `SNAP Denied` and `SNAP Processed` (applications), and `SNAP Renewals Approved`, `SNAP Renewals Received` and `SNAP Renewals Terminated`. July 2025 statewide: 32,635 approved, 23,972 denied, 56,607 processed.
- **The dashboard's own statewide measure is not the sum.** With no county selected, the measure `Households receiving SNAP1` returns exactly one fifth of the county sum: 142,317.6 for July 2025 against 711,588. With one county selected, it equals that county's `CountOfCase_Ct` (Fulton, July 2024: 70,565). The divisor is unexplained. A parser should sum `CountOfCase_Ct` and never read this measure.
- **Descriptive Data FY 2020, county SNAP table** (pages 25 to 28), header lines verbatim: "FOOD STAMPS" / "STATE FISCAL YEAR 2020" / "MONTHLY AVERAGE MONTHLY AVERAGE" / "COUNTY TOTAL BENEFIT DOLLARS" / "HOUSEHOLDS RECIPIENTS". The rows read like "APPLING 1,638 3,554 $5,802,732", and the total line is "STATE TOTAL 659,211 1,396,081 $2,328,661,042".
  - Measures: SFY averages of monthly households and recipients, plus SFY total dollars. This is the only public Georgia source with county persons, and it ends with SFY 2020 (July 2019 to June 2020).
  - Page 29, "Georgia's Food Stamp Households", gives statewide households by month for SFY 2015 to SFY 2020, for example "SFY2020 604,289 610,439 …". These differ slightly from the Power BI model's months: July 2019 is 604,289 there and 604,768 in the model.

## 5. Months

- **In the model.** October 2017 to June 2026, 104 months. April 2023 is absent: no row for any county, with the statewide list going "March" then "May" in calendar 2023. Every other month has 159 county rows and no nulls. The smallest county-month count is 154 households.
- **In the window.** January 2023 to June 2026 less April 2023: 41 months.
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
  - Every request used curl with a generic browser user agent (Chrome 129 on macOS). The project's own agent was not tried.
  - The dhs.georgia.gov and dfcs.georgia.gov pages are behind Cloudflare and answered 200 without a challenge.
  - The Power BI API answered on the `wabi-us-gov-iowa-api` host only.
  - The rendered report was not opened in a browser.
- **The key changes.** The embed key has changed at least three times since 2019, and dead keys return 401 (§1). Scrape the iframe `src` each run, and refuse if the model's table or column names change.
- **The data are overwritten in place.** The model is one live dataset, not a series of files, and an older model differs from the current one for the same months (§5). Archive every fetch as a vintage.
- **Missing month.** April 2023 is not in the model. Emit null `not_reported` rows for it, not zeros.
- **Copied issuance.** In two months, every county's issuance equals the previous month's to the dollar, while households change:
  - December 2021 = November 2021, statewide $379,227,750;
  - May 2024 = April 2024, statewide $250,892,968.

  May 2024 is in the window. Treat its `Issuance` as a source defect (null with `source_defect`), and check for repeats on each fetch.
- **Households against FNA.** This is a comparison of the model's statewide sums with FNA's Georgia rows in `data/interim/fns_state_monthly.parquet`, January 2023 to June 2026, the 41 months both have.

  | month | state households | FNA households | ratio | state issuance | FNA benefits | ratio |
  |---|---|---|---|---|---|---|
  | 2023-01 | 795,569 | 804,567 | 0.989 | 294,678,495 | 287,730,242 | 1.024 |
  | 2023-05 | 688,157 | 730,943 | 0.941 | 254,350,820 | 263,026,481 | 0.967 |
  | 2023-12 | 651,249 | 651,249 | 1.000 | 255,509,143 | 270,261,206 | 0.945 |
  | 2024-10 | 789,169 | 888,368 | 0.888 | 294,880,425 | 373,555,334 | 0.789 |
  | 2025-07 | 711,588 | 719,514 | 0.989 | 270,851,928 | 271,184,355 | 0.999 |
  | 2026-06 | 651,309 | 663,282 | 0.982 | 245,831,342 | 248,953,865 | 0.987 |

  - Households: median ratio 0.980, range 0.888 to 1.000. Twenty of the 41 months fall outside the 2% tolerance, all on the low side. They are concentrated in 2023 and 2024; since January 2025 the range is 0.972 to 0.993.
  - December 2023 matches FNA exactly, although FNA's own persons that month (1,339,647) dip against the months either side. FNA may have taken that month's households from the same state system.
  - October and November 2024 are far below FNA in both measures. FNA's October 2024 households jump to 888,368, probably disaster SNAP (D-SNAP) after Hurricane Helene, which this model seems to leave out. That reading is unconfirmed: Wayback holds 2024-11-10 captures of `d-snap-flyerpdf` and `d-snap-locations-phase-2pdf` on dfcs.georgia.gov, which were not opened.
  - Issuance: median ratio 0.987, range 0.789 to 1.315. The high of 1.315 is September 2023, where FNA's figure is low; September 2022, before the months compared here, is at 1.28 for the same reason. Since January 2025 the ratio is 0.968 to 1.007.
  - There are no persons to compare with FNA.
- **Definitions are undocumented.** The report never says what "Households Receiving SNAP" counts or what "Issuance" includes. The OFI deck calls the household count "SNAP families".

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

- **Statewide query.** It grouped `SRC_TRANS_OFI_SNAP_FS_CASES` by `SFY`, `Year` and `Month`, summing `CountOfCase_Ct` and `Issuance`. Every month had a `Count` and a distinct count of `COUNTY` of 159. Its sums equal the county query's sums, for example July 2025: 711,588 and $270,851,928.
- **County query, decoded rows:**
  - "Appling, SFY 2026, 2025, July, 1690, 621953, 381"
  - "Fulton, SFY 2023, 2023, January, 87491, 30617794"
  - "Dekalb, SFY 2026, 2026, June, 50157, 19551194"
- **Descriptive Data FY 2020.** Page 25 begins "FOOD STAMPS", "STATE FISCAL YEAR 2020", then the header lines quoted in §4, then "APPLING 1,638 3,554 $5,802,732" and "ATKINSON 778 1,725 $2,715,304". Page 28 ends "WORTH 2,022 4,046 $6,571,915" and "STATE TOTAL 659,211 1,396,081 $2,328,661,042".

## Parser brief

1. **Find the report.** Fetch https://dhs.georgia.gov/division-family-children-services-office-family-independence and take the `app.powerbigov.us/view?r=` iframe. Base64-decode `r` for the key `k`. Archive the page.
2. **Read the definition.** `GET …/public/reports/<k>/modelsAndExploration?preferReadOnlySession=true` on `wabi-us-gov-iowa-api.analysis.usgovcloudapi.net`, header `X-PowerBI-ResourceKey: <k>`. Take `models[0].id` and `LastRefreshTime`, and archive the response. Refuse if the schema (`conceptualschema`) lacks `SRC_TRANS_OFI_SNAP_FS_CASES` or any of `COUNTY`, `Year`, `Month`, `CountOfCase_Ct`, `Issuance`.
3. **Pull the table.** Send the §1 `querydata` body and archive the response. Also pull `SHAREPOINT_COMMON_QUARTER_UPD.CURRENT_QUARTER_UPDATE`, the "Data updated as of" value. Refuse an incomplete result (`IC` false) and any county-month with more than one row.
4. **Decode.** Use the `decode_dsr` logic from `parse/sd.py`. The benefit month is `Year` plus `Month` (an English name), never the `trans_ofi_sfy_dim` fields. Measures: `households` from `CountOfCase_Ct` and `benefits_usd` from `Issuance`. There is no persons measure. Ignore `PerHousehold` and the `Households receiving SNAP1` measure.
5. **Check the counties and months.** Expect 159 counties a month; map "Dekalb" to DeKalb (13089) and match the other names to Census names. Emit null `not_reported` rows for all 159 counties in April 2023.
6. **Flag copied issuance.** Null and flag `source_defect` for any month in which every county's `Issuance` equals the previous month's (May 2024; December 2021 is before the window). Name such months in the parser and refuse a new one that is not listed.
7. **Reconcile.** Reconcile households against FNA and treat dollars as a diagnostic. Expect `fns_gap` in about half the months of 2023 and 2024, and October and November 2024 far below FNA (probably D-SNAP excluded).
8. **Fetch on a schedule.** Fetch quarterly at least, since the model is overwritten in place and the Wayback Machine keeps none of it.
