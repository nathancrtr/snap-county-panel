# The panel against Pukelis's county-month file

Kelsey Pukelis's *Supplemental Nutrition Assistance Program COVID-19 Policy and Enrollment Data, United States, 1987-2024* (ICPSR 39331, `pukelis2025` in `docs/literature.md`) holds a county-month file built from many of the same state publications the panel reads, parsed independently. This compares the two wherever both hold a value for the same unit, month and measure. ICPSR's terms bar redistributing her data, so this file gives agreement statistics only, never her values; `scripts/compare_pukelis.py` reproduces it from a copy downloaded from ICPSR.

**How the rows are matched.** Her rows are counties. A panel unit is a county or a set of counties named in the crosswalk; units that share a county are merged into one comparison group, and a group-month is compared only when the panel has every unit and her file every county. `pct` is the panel's value less hers, over hers, in percent.

Computed 2026-11-04 from her DS0002 (sha256 `d004b8c1368c8ba7`) and `data/panel/panel.parquet` (sha256 `5a9b74ad845f1fa1`).

## Agreement by state and measure

Shares are of group-months, in percent, each over every pair, so a pair that is exactly equal is within every tolerance (both zero included) and a pair where her value is zero and ours is not is within none; the median and 95th percentile are over the pairs that have a percent difference. The overlap ends where her file ends, mostly April to June 2024. `covered` is the share of her county-months in that state, over the months the panel holds the measure, that fall inside a compared group-month, each county of a multi-county group counted (an Illinois office group of five counties covers five of her county-months a month); the rest are counties no unit of ours names, or months a unit of ours lacks.

| state | measure | groups | months | pairs | exact | within 0.5% | within 2% | median abs % | 95th pct abs % | her county-months | covered |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| az | benefits_usd | 14 | 2023-01 to 2024-05 | 238 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 238 | 100.0 |
| az | households | 14 | 2023-01 to 2024-05 | 238 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 238 | 100.0 |
| az | persons | 14 | 2023-01 to 2024-05 | 238 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 238 | 100.0 |
| az | persons_adults | 14 | 2023-01 to 2024-05 | 238 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 238 | 100.0 |
| az | persons_children | 14 | 2023-01 to 2024-05 | 238 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 238 | 100.0 |
| ca | applications | 58 | 2020-07 to 2024-02 | 2425 | 99.2 | 99.6 | 99.9 | 0.00 | 0.00 | 2425 | 100.0 |
| ca | applications_approved | 57 | 2020-07 to 2024-02 | 2367 | 99.5 | 99.6 | 99.6 | 0.00 | 0.00 | 2383 | 99.3 |
| ca | applications_disposed | 58 | 2020-07 to 2024-02 | 2420 | 99.5 | 99.7 | 99.7 | 0.00 | 0.00 | 2421 | 100.0 |
| ca | denials | 58 | 2020-07 to 2024-02 | 2103 | 2.7 | 2.7 | 3.2 | 11.54 | 30.14 | 2447 | 85.9 |
| ca | denials_ineligible | 58 | 2020-07 to 2024-02 | 2176 | 99.8 | 99.9 | 99.9 | 0.00 | 0.00 | 2177 | 100.0 |
| ca | denials_procedural | 58 | 2020-07 to 2024-02 | 2147 | 99.8 | 99.9 | 99.9 | 0.00 | 0.00 | 2148 | 100.0 |
| co | applications | 49 | 2024-01 to 2024-05 | 217 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 217 | 100.0 |
| co | benefits_usd | 64 | 2024-01 to 2024-05 | 320 | 88.8 | 100.0 | 100.0 | 0.00 | 0.00 | 320 | 100.0 |
| co | households | 64 | 2024-01 to 2024-05 | 320 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 320 | 100.0 |
| co | persons | 64 | 2024-01 to 2024-05 | 320 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 320 | 100.0 |
| fl | benefits_usd | 67 | 2023-01 to 2024-05 | 1139 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1139 | 100.0 |
| fl | households | 67 | 2023-01 to 2024-05 | 1139 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1139 | 100.0 |
| fl | persons | 67 | 2023-01 to 2024-05 | 1139 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1139 | 100.0 |
| il | households | 52 | 2023-01 to 2024-03 | 780 | 90.1 | 96.2 | 96.2 | 0.00 | 0.00 | 1530 | 100.0 |
| il | persons | 52 | 2023-01 to 2024-03 | 780 | 60.5 | 96.2 | 96.2 | 0.00 | 0.00 | 1530 | 100.0 |
| mi | benefits_usd | 82 | 2023-01 to 2024-05 | 1394 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1394 | 100.0 |
| mi | households | 82 | 2023-01 to 2024-05 | 1394 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1394 | 100.0 |
| mi | persons | 82 | 2023-01 to 2024-05 | 1394 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1394 | 100.0 |
| mi | persons_adults | 82 | 2023-01 to 2024-05 | 1394 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1394 | 100.0 |
| mi | persons_children | 82 | 2023-01 to 2024-05 | 1394 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1394 | 100.0 |
| mn | benefits_usd | 82 | 2023-01 to 2024-05 | 1394 | 92.4 | 98.8 | 98.8 | 0.00 | 0.00 | 1394 | 100.0 |
| mn | households | 82 | 2023-01 to 2024-05 | 1394 | 98.8 | 98.8 | 98.8 | 0.00 | 0.00 | 1394 | 100.0 |
| mn | persons | 82 | 2023-01 to 2024-05 | 1394 | 98.8 | 98.8 | 98.8 | 0.00 | 0.00 | 1394 | 100.0 |
| mo | applications_approved | 115 | 2023-01 to 2024-05 | 1955 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1955 | 100.0 |
| mo | benefits_usd | 115 | 2023-01 to 2024-05 | 1955 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1955 | 100.0 |
| mo | households | 115 | 2023-01 to 2024-05 | 1955 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1955 | 100.0 |
| mo | persons | 115 | 2023-01 to 2024-05 | 1955 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1955 | 100.0 |
| mt | benefits_usd | 56 | 2017-07 to 2024-06 | 4704 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 4704 | 100.0 |
| mt | households | 56 | 2017-07 to 2024-06 | 4704 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 4704 | 100.0 |
| mt | persons | 56 | 2017-07 to 2024-06 | 4704 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 4704 | 100.0 |
| nc | households | 100 | 2023-01 to 2024-05 | 1700 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1700 | 100.0 |
| nc | persons | 100 | 2023-01 to 2024-05 | 1700 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1700 | 100.0 |
| nj | households | 21 | 2023-01 to 2024-05 | 357 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 357 | 100.0 |
| nj | persons | 21 | 2023-01 to 2024-05 | 357 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 357 | 100.0 |
| nj | persons_adults | 21 | 2023-01 to 2024-05 | 357 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 357 | 100.0 |
| nj | persons_children | 21 | 2023-01 to 2024-05 | 357 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 357 | 100.0 |
| ny | benefits_usd | 57 | 2002-01 to 2024-04 | 15276 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 15276 | 100.0 |
| ny | households | 57 | 2002-01 to 2024-04 | 15276 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 15276 | 100.0 |
| ny | persons | 57 | 2002-01 to 2024-04 | 15276 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 15276 | 100.0 |
| pa | benefits_usd | 67 | 2023-01 to 2024-05 | 1072 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1139 | 94.1 |
| pa | persons | 67 | 2023-01 to 2024-05 | 1139 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1139 | 100.0 |
| sd | benefits_usd | 66 | 2021-07 to 2024-05 | 2310 | 21.5 | 55.2 | 86.2 | 0.41 | 4.46 | 2310 | 100.0 |
| sd | households | 66 | 2021-07 to 2024-05 | 2310 | 32.9 | 57.1 | 87.7 | 0.38 | 3.33 | 2310 | 100.0 |
| sd | persons | 66 | 2021-07 to 2024-05 | 2310 | 25.2 | 53.8 | 85.8 | 0.43 | 4.42 | 2310 | 100.0 |
| sd | persons_adults | 66 | 2023-01 to 2024-05 | 1122 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1122 | 100.0 |
| sd | persons_children | 66 | 2023-01 to 2024-05 | 1122 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1122 | 100.0 |
| tn | benefits_usd | 95 | 2023-01 to 2024-05 | 1615 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1615 | 100.0 |
| tn | households | 95 | 2023-01 to 2024-05 | 1615 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1615 | 100.0 |
| tn | persons | 95 | 2023-01 to 2024-05 | 1615 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1615 | 100.0 |
| tx | benefits_usd | 254 | 2023-01 to 2024-06 | 4572 | 99.4 | 100.0 | 100.0 | 0.00 | 0.00 | 4572 | 100.0 |
| tx | households | 254 | 2023-01 to 2024-06 | 4572 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 4572 | 100.0 |
| tx | persons | 254 | 2023-01 to 2024-06 | 4572 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 4572 | 100.0 |
| va | benefits_usd | 131 | 2023-01 to 2024-05 | 2227 | 99.5 | 100.0 | 100.0 | 0.00 | 0.00 | 2244 | 99.2 |
| va | households | 131 | 2023-01 to 2024-05 | 2227 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 2244 | 99.2 |
| va | persons | 131 | 2023-01 to 2024-05 | 2227 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 2244 | 99.2 |
| wi | benefits_usd | 72 | 2023-01 to 2024-04 | 1152 | 64.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1152 | 100.0 |
| wi | households | 72 | 2023-01 to 2024-04 | 1152 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1152 | 100.0 |
| wi | persons | 72 | 2023-01 to 2024-04 | 1152 | 100.0 | 100.0 | 100.0 | 0.00 | 0.00 | 1152 | 100.0 |

## Where they differ

Benefit dollars that are not exactly equal but all within 0.5 percent (Colorado, Texas, Virginia, Wisconsin) differ by rounding: one file keeps cents or rounds differently.

**ca.** Her `APPS_DENIED` is everything processed and not approved (in her file processed equals approved plus denied in every row), so it includes withdrawn applications; the CF 296 counts denials and withdrawals separately, and the panel's `denials` is the denials alone. Her denials equal the panel's denials plus `applications_withdrawn` in 99.1 percent of county-months; her need-based and procedural denials match the panel's `denials_ineligible` and `denials_procedural` in 99.8 percent, and her processed the panel's `applications_disposed` in 99.5 percent. The few single months apart on applications and approvals (2020 and 2021) are probably later revisions of the CF 296 files the two read at different times; not checked.

**sd.** The panel takes South Dakota's dashboard, recomputed on every refresh (decided 2026-10-15); her file reads the DSS statistics PDFs (`snap_data_availability.csv`: "convert pdf"). The dashboard's recount runs 0.1 to 0.3 percent above the PDFs statewide and differs by county in both directions (`docs/sources/sd.md`), which is what this shows. The panel's adults and children for South Dakota come from the PDFs (flag `pdf_series`), and those match hers exactly.

**il.** Illinois's units are DHS offices; her counties are her split of each office's count by county population (`build/illinois/illinois_county_pop.do`). Offices that share a county (Kane in 053 and 114, Madison in 065 and 115) are compared as one group. Summing her counties recovers an office only where her office map matches the panel's crosswalk; the groups listed below are where it does not.

**mn.** One unit disagrees: Mahnomen County, about 90 percent below hers in every month. Mahnomen lies within the White Earth reservation, and the panel keeps WHITE EARTH NATION as a unit of its own with no county (`crosswalk/mn.py`); her file probably counts its cases in Mahnomen. Not confirmed from her code.

Groups whose typical month (the median) is more than 2 percent apart, apart from California's denials, explained above. South Dakota's counties scatter around zero in both directions and are summarized in its row of the table above.

| state | group | measure | months | median % | from | to |
| --- | --- | --- | ---: | ---: | --- | --- |
| ca | `ca:28` | applications | 1 | 12.9 | 2021-01 | 2021-01 |
| ca | `ca:28` | applications_approved | 1 | -27.1 | 2021-01 | 2021-01 |
| ca | `ca:28` | applications_disposed | 1 | -21.1 | 2021-01 | 2021-01 |
| ca | `ca:28` | denials_ineligible | 1 | -6.1 | 2021-01 | 2021-01 |
| ca | `ca:28` | denials_procedural | 1 | -19.1 | 2021-01 | 2021-01 |
| ca | `ca:32` | applications | 1 | -31.0 | 2020-12 | 2020-12 |
| ca | `ca:32` | applications_approved | 3 | -6.8 | 2020-12 | 2023-05 |
| ca | `ca:32` | applications_disposed | 1 | 26.3 | 2020-12 | 2020-12 |
| ca | `ca:54` | applications_approved | 2 | -29.9 | 2021-03 | 2021-04 |
| ca | `ca:54` | applications_disposed | 2 | -43.0 | 2021-03 | 2021-04 |
| ca | `ca:54` | denials_ineligible | 2 | -57.2 | 2021-03 | 2021-04 |
| ca | `ca:54` | denials_procedural | 2 | -98.1 | 2021-03 | 2021-04 |
| ca | `ca:56` | applications_approved | 2 | -5.4 | 2021-03 | 2021-04 |
| ca | `ca:56` | applications_disposed | 2 | -4.3 | 2021-03 | 2021-04 |
| ca | `ca:57` | applications_approved | 1 | -2.8 | 2020-10 | 2020-10 |
| ca | `ca:57` | applications_disposed | 1 | -2.2 | 2020-10 | 2020-10 |
| il | `il:010` | households | 15 | 5.0 | 2023-01 | 2024-03 |
| il | `il:010` | persons | 15 | 5.0 | 2023-01 | 2024-03 |
| il | `il:077` | households | 15 | -8.8 | 2023-01 | 2024-03 |
| il | `il:077` | persons | 15 | -9.0 | 2023-01 | 2024-03 |
| mn | `mn:44` | benefits_usd | 17 | -90.3 | 2023-01 | 2024-05 |
| mn | `mn:44` | households | 17 | -89.3 | 2023-01 | 2024-05 |
| mn | `mn:44` | persons | 17 | -89.6 | 2023-01 | 2024-05 |

## Not compared

States compared: az, ca, co, fl, il, mi, mn, mo, mt, nc, nj, ny, pa, sd, tn, tx, va, wi. The panel's other states have no unit-month in common with her file: their series start after hers ends (California's participation from May 2024, Louisiana's from July 2024, Ohio's and South Carolina's from January 2025), or her file has them at state level only (Indiana, Mississippi). New York City is not in her file. California's applications, approvals and denials (CF 296) do overlap and are above.
