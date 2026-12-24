# The panel against Pukelis's county-month file

Kelsey Pukelis's *Supplemental Nutrition Assistance Program COVID-19 Policy and Enrollment Data, United States, 1987-2024* (ICPSR 39331, `pukelis2025` in `docs/literature.md`) holds a county-month file built from many of the same state publications the panel reads, parsed independently. This compares the two on eleven measures (persons, households, benefit dollars, adults, children, and six counts of applications and their outcomes), wherever both hold a value for the same unit and month under the measure name the comparison maps (`MEASURES` in `src/snap_panel/validate/pukelis.py`). Counts both files hold under other names are not compared; *Not compared* lists them. ICPSR's terms bar redistributing her data, so this file prints agreement statistics and no figure of hers. Where every pair is equal, or where a difference is shown to be a sum or a definition applied to published figures, her figures follow from what the states published. `scripts/compare_pukelis.py` reproduces the file from a copy downloaded from ICPSR.

**How the rows are matched.** Her rows are counties. A panel unit is a county or a set of counties named in the crosswalk; units that share a county are merged into one comparison group, and a group-month is compared only when the panel has every unit and her file every county. A pair is one group in one month, a county-month where the unit is one county. A pair's percent difference is the panel's value less hers, over hers.

**No median or percentile rests on differences in fewer than 10 months.** With the panel's values public, a percent difference in one month gives her count, and a median over two or three months nearly does. So a share is printed only over at least 10 pairs, and a median or percentile that is not zero only when at least 10 pairs differ and they fall in at least 10 different months; otherwise the cell reads "fewer than 10 months". A unit is named only where at least 10 of its months differ, with its median to a whole percent. Every other difference is counted by state, measure and month, never by unit, and a month's counts are printed only where at least 10 units are compared.

Computed 2026-12-24 (UTC) from her DS0002 (sha256 `d004b8c1368c8ba7`) and `data/panel/panel.parquet` (sha256 `ba9eceb1dd528a08`).

**In brief.** 24 states share pairs with her file. Persons or households are compared in 23 of them, and in 17 every pair of persons and households is equal (al, az, co, fl, ks, me, mi, mo, mt, nc, nj, ny, pa, tn, tx, va, wi).

## Agreement by state and measure

Shares are of pairs, in percent, each over every pair, so a pair that is exactly equal is within every tolerance (both zero included) and a pair where her value is zero and ours is not is within none; the median and 95th percentile are of the absolute percent difference, over the pairs that have one. The overlap ends where her file ends, mostly April to June 2024. `covered` is the share of her county-months in that state, over the months the panel holds the measure, that fall inside a compared pair, each county of a multi-county group counted (an Illinois office group of five counties covers five of her county-months a month); the rest are counties no unit of ours names, or months a unit of ours lacks. `units` is the panel's side: of its units with a value for the measure in the months compared, how many reach a comparison (*Not compared* names the rest).

| state | measure | groups | months | pairs | exact | within 0.5% | within 2% | median abs % | 95th pct abs % | her county-months | covered | units |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| al | benefits_usd | 67 | 2023-01 to 2024-01 | 871 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 871 | 100.0 | 67 of 68 |
| al | households | 67 | 2023-01 to 2024-01 | 871 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 871 | 100.0 | 67 of 68 |
| al | persons | 67 | 2023-01 to 2024-01 | 871 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 871 | 100.0 | 67 of 68 |
| az | benefits_usd | 14 | 2023-01 to 2024-05 | 238 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 238 | 100.0 | 14 of 15 |
| az | households | 14 | 2023-01 to 2024-05 | 238 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 238 | 100.0 | 14 of 15 |
| az | persons | 14 | 2023-01 to 2024-05 | 238 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 238 | 100.0 | 14 of 15 |
| az | persons_adults | 14 | 2023-01 to 2024-05 | 238 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 238 | 100.0 | 14 of 15 |
| az | persons_children | 14 | 2023-01 to 2024-05 | 238 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 238 | 100.0 | 14 of 15 |
| ca | applications | 58 | 2020-07 to 2024-02 | 2423 | 99.2 | 99.6 | 100.0 | 0.0 | 0.0 | 2425 | 99.9 | 58 of 58 |
| ca | applications_approved | 57 | 2020-07 to 2024-02 | 2366 | 99.5 | 99.6 | 99.7 | 0.0 | 0.0 | 2383 | 99.3 | 57 of 58 |
| ca | applications_disposed | 58 | 2020-07 to 2024-02 | 2410 | 99.5 | 99.8 | 99.8 | 0.0 | 0.0 | 2421 | 99.5 | 58 of 58 |
| ca | denials | 58 | 2020-07 to 2024-02 | 2096 | 2.7 | 2.7 | 3.2 | 11.5 | 30.1 | 2447 | 85.7 | 58 of 58 |
| ca | denials_ineligible | 58 | 2020-07 to 2024-02 | 2167 | 99.8 | 99.9 | 99.9 | 0.0 | 0.0 | 2177 | 99.5 | 58 of 58 |
| ca | denials_procedural | 58 | 2020-07 to 2024-02 | 2143 | 99.8 | 99.9 | 99.9 | 0.0 | 0.0 | 2148 | 99.8 | 58 of 58 |
| co | applications | 49 | 2024-01 to 2024-05 | 217 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 217 | 100.0 | 49 of 49 |
| co | benefits_usd | 64 | 2024-01 to 2024-05 | 320 | 88.8 | 100.0 | 100.0 | 0.0 | fewer than 10 months | 320 | 100.0 | 64 of 64 |
| co | households | 64 | 2024-01 to 2024-05 | 320 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 320 | 100.0 | 64 of 64 |
| co | persons | 64 | 2024-01 to 2024-05 | 320 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 320 | 100.0 | 64 of 64 |
| fl | benefits_usd | 67 | 2023-01 to 2024-05 | 1139 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1139 | 100.0 | 67 of 67 |
| fl | households | 67 | 2023-01 to 2024-05 | 1139 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1139 | 100.0 | 67 of 67 |
| fl | persons | 67 | 2023-01 to 2024-05 | 1139 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1139 | 100.0 | 67 of 67 |
| ia | benefits_usd | 99 | 2019-10 to 2024-04 | 5445 | 99.2 | 100.0 | 100.0 | 0.0 | 0.0 | 5445 | 100.0 | 99 of 100 |
| ia | households | 99 | 2019-10 to 2024-04 | 5445 | 99.4 | 100.0 | 100.0 | 0.0 | 0.0 | 5445 | 100.0 | 99 of 100 |
| ia | persons | 99 | 2019-10 to 2024-04 | 5445 | 99.3 | 99.9 | 100.0 | 0.0 | 0.0 | 5445 | 100.0 | 99 of 100 |
| il | households | 52 | 2023-01 to 2024-03 | 780 | 90.1 | 96.2 | 96.2 | 0.0 | 0.0 | 1530 | 100.0 | 54 of 54 |
| il | persons | 52 | 2023-01 to 2024-03 | 780 | 60.5 | 96.2 | 96.2 | 0.0 | 0.0 | 1530 | 100.0 | 54 of 54 |
| ks | households | 105 | 2019-10 to 2023-09 | 4725 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 4725 | 100.0 | 105 of 105 |
| ks | persons | 105 | 2019-10 to 2023-09 | 4725 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 4725 | 100.0 | 105 of 105 |
| ks | persons_adults | 105 | 2019-10 to 2023-09 | 4725 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 4725 | 100.0 | 105 of 105 |
| ks | persons_children | 105 | 2019-10 to 2023-09 | 4725 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 4725 | 100.0 | 105 of 105 |
| ma | households | 14 | 2023-01 to 2024-05 | 238 | 85.7 | 85.7 | 89.5 | 0.0 | 3.2 | 238 | 100.0 | 14 of 15 |
| ma | persons | 14 | 2023-01 to 2024-05 | 238 | 85.7 | 85.7 | 89.1 | 0.0 | 3.4 | 238 | 100.0 | 14 of 15 |
| md | households | 24 | 2023-07 to 2024-06 | 288 | 91.7 | 92.4 | 95.1 | 0.0 | fewer than 10 months | 288 | 100.0 | 24 of 24 |
| md | persons | 24 | 2023-07 to 2024-06 | 288 | 91.7 | 92.0 | 94.8 | 0.0 | fewer than 10 months | 288 | 100.0 | 24 of 24 |
| me | benefits_usd | 16 | 2023-01 to 2024-05 | 272 | 78.7 | 100.0 | 100.0 | 0.0 | fewer than 10 months | 272 | 100.0 | 16 of 17 |
| me | households | 16 | 2023-01 to 2024-05 | 272 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 272 | 100.0 | 16 of 17 |
| me | persons | 16 | 2023-01 to 2024-05 | 272 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 272 | 100.0 | 16 of 17 |
| mi | benefits_usd | 82 | 2023-01 to 2024-05 | 1394 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1394 | 100.0 | 82 of 84 |
| mi | households | 82 | 2023-01 to 2024-05 | 1394 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1394 | 100.0 | 82 of 84 |
| mi | persons | 82 | 2023-01 to 2024-05 | 1394 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1394 | 100.0 | 82 of 84 |
| mi | persons_adults | 82 | 2023-01 to 2024-05 | 1394 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1394 | 100.0 | 82 of 84 |
| mi | persons_children | 82 | 2023-01 to 2024-05 | 1394 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1394 | 100.0 | 82 of 84 |
| mn | benefits_usd | 82 | 2023-01 to 2024-05 | 1394 | 92.4 | 98.8 | 98.8 | 0.0 | 0.0 | 1394 | 100.0 | 82 of 88 |
| mn | households | 82 | 2023-01 to 2024-05 | 1394 | 98.8 | 98.8 | 98.8 | 0.0 | 0.0 | 1394 | 100.0 | 82 of 88 |
| mn | persons | 82 | 2023-01 to 2024-05 | 1394 | 98.8 | 98.8 | 98.8 | 0.0 | 0.0 | 1394 | 100.0 | 82 of 88 |
| mo | applications_approved | 115 | 2023-01 to 2024-05 | 1955 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1955 | 100.0 | 115 of 116 |
| mo | benefits_usd | 115 | 2023-01 to 2024-05 | 1955 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1955 | 100.0 | 115 of 116 |
| mo | households | 115 | 2023-01 to 2024-05 | 1955 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1955 | 100.0 | 115 of 116 |
| mo | persons | 115 | 2023-01 to 2024-05 | 1955 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1955 | 100.0 | 115 of 116 |
| mt | benefits_usd | 56 | 2017-07 to 2024-06 | 4704 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 4704 | 100.0 | 56 of 56 |
| mt | households | 56 | 2017-07 to 2024-06 | 4704 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 4704 | 100.0 | 56 of 56 |
| mt | persons | 56 | 2017-07 to 2024-06 | 4704 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 4704 | 100.0 | 56 of 56 |
| nc | households | 100 | 2023-01 to 2024-05 | 1700 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1700 | 100.0 | 100 of 100 |
| nc | persons | 100 | 2023-01 to 2024-05 | 1700 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1700 | 100.0 | 100 of 100 |
| nj | households | 21 | 2023-01 to 2024-05 | 357 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 357 | 100.0 | 21 of 21 |
| nj | persons | 21 | 2023-01 to 2024-05 | 357 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 357 | 100.0 | 21 of 21 |
| nj | persons_adults | 21 | 2023-01 to 2024-05 | 357 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 357 | 100.0 | 21 of 21 |
| nj | persons_children | 21 | 2023-01 to 2024-05 | 357 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 357 | 100.0 | 21 of 21 |
| ny | benefits_usd | 57 | 2002-01 to 2024-04 | 15276 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 15276 | 100.0 | 57 of 58 |
| ny | households | 57 | 2002-01 to 2024-04 | 15276 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 15276 | 100.0 | 57 of 58 |
| ny | persons | 57 | 2002-01 to 2024-04 | 15276 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 15276 | 100.0 | 57 of 58 |
| pa | benefits_usd | 67 | 2023-01 to 2024-05 | 1072 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1139 | 94.1 | 67 of 67 |
| pa | persons | 67 | 2023-01 to 2024-05 | 1139 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1139 | 100.0 | 67 of 67 |
| sd | benefits_usd | 66 | 2021-07 to 2024-05 | 2310 | 21.5 | 55.2 | 86.2 | 0.4 | 4.5 | 2310 | 100.0 | 66 of 66 |
| sd | households | 66 | 2021-07 to 2024-05 | 2310 | 32.9 | 57.1 | 87.7 | 0.4 | 3.3 | 2310 | 100.0 | 66 of 66 |
| sd | persons | 66 | 2021-07 to 2024-05 | 2310 | 25.2 | 53.8 | 85.8 | 0.4 | 4.4 | 2310 | 100.0 | 66 of 66 |
| sd | persons_adults | 66 | 2023-01 to 2024-05 | 1122 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1122 | 100.0 | 66 of 66 |
| sd | persons_children | 66 | 2023-01 to 2024-05 | 1122 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1122 | 100.0 | 66 of 66 |
| tn | benefits_usd | 95 | 2023-01 to 2024-05 | 1615 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1615 | 100.0 | 95 of 95 |
| tn | households | 95 | 2023-01 to 2024-05 | 1615 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1615 | 100.0 | 95 of 95 |
| tn | persons | 95 | 2023-01 to 2024-05 | 1615 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1615 | 100.0 | 95 of 95 |
| tx | benefits_usd | 254 | 2023-01 to 2024-06 | 4572 | 99.4 | 100.0 | 100.0 | 0.0 | 0.0 | 4572 | 100.0 | 254 of 256 |
| tx | households | 254 | 2023-01 to 2024-06 | 4572 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 4572 | 100.0 | 254 of 256 |
| tx | persons | 254 | 2023-01 to 2024-06 | 4572 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 4572 | 100.0 | 254 of 256 |
| va | benefits_usd | 131 | 2023-01 to 2024-05 | 2227 | 99.5 | 100.0 | 100.0 | 0.0 | 0.0 | 2244 | 99.2 | 131 of 132 |
| va | households | 131 | 2023-01 to 2024-05 | 2227 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 2244 | 99.2 | 131 of 132 |
| va | persons | 131 | 2023-01 to 2024-05 | 2227 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 2244 | 99.2 | 131 of 132 |
| wi | benefits_usd | 72 | 2023-01 to 2024-04 | 1152 | 64.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1152 | 100.0 | 72 of 80 |
| wi | households | 72 | 2023-01 to 2024-04 | 1152 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1152 | 100.0 | 72 of 80 |
| wi | persons | 72 | 2023-01 to 2024-04 | 1152 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 1152 | 100.0 | 72 of 80 |

## Where they differ

Benefit dollars in co, me, mn, tx, va, wi differ in some pairs by a fraction of a dollar, less than a dollar a county: her file keeps cents there and the panel's dollars are whole.

**ca.** Her `APPS_DENIED` is everything processed and not approved (in her file processed equals approved plus denied in every row that holds all three), so it includes withdrawn applications; the CF 296 counts denials and withdrawals separately, and the panel's `denials` is the denials alone. The data shows it: her denials equal the panel's denials plus `applications_withdrawn` in 99.1 percent of pairs. Her need-based and procedural denials match the panel's `denials_ineligible` and `denials_procedural` in 99.8 and 99.8 percent of pairs, and her processed the panel's `applications_disposed` in 99.5 percent. Not explained: on the other CF 296 counts, 52 pairs differ beyond rounding, in 17 of the 44 months compared, 21 of them by more than 2 percent; the tables below count them by month. A revision of the CF 296 files between the times the two read them is one possible cause, not checked.

**sd.** The panel takes South Dakota's dashboard (decided 2026-10-15); her file reads the DSS statistics PDFs (`snap_data_availability.csv`: "convert pdf"). The dashboard's count runs 0.1 to 0.3 percent above the PDFs statewide and differs by county in both directions (`docs/sources/sd.md`), which is what this shows. The data shows which series her file holds: the panel's adults and children for South Dakota come from the PDFs (flag `pdf_series`), and those equal hers in every pair.

**il.** Illinois's units are DHS offices; her counties are her split of each office's count by county population (`build/illinois/illinois_county_pop.do`). Offices that share a county (Kane in 053 and 114, Madison in 065 and 115) are compared as one group. Summing her counties recovers an office only where her office map matches the panel's crosswalk. The two offices named below are where it does not, and the data shows it: their counties taken together match the two offices' sum within rounding in 100.0 percent of pairs.

**ma.** Two units differ: Bristol (`ma:25005`) and Norfolk (`ma:25021`), in every month. The state's workbooks list Foxborough and Wrentham, which are in Norfolk County, under Bristol County, and the panel counts the two towns in Norfolk (decided 2026-12-24; `docs/sources/ma.md`, *In brief*). The data shows her file follows the workbook's county column: the panel's Bristol and Norfolk taken together match her two counties' sum within rounding in 100.0 percent of pairs. Every pair of the other twelve counties is equal.

**mn.** One unit differs beyond rounding: Mahnomen County (`mn:44`), about 90 percent below hers in every month. Mahnomen lies within the White Earth reservation, and the panel keeps WHITE EARTH NATION (`mn:92`) as a unit of its own with no county (`crosswalk/mn.py`). The data shows her file counts its cases in Mahnomen: the panel's Mahnomen plus WHITE EARTH NATION matches her Mahnomen within rounding in 100.0 percent of pairs.

**ia.** Not explained. The pairs that differ beyond rounding, by measure: `benefits_usd`, 42 of 5445 pairs, 0 of them by more than 2 percent, in 5 months from January 2020 to February 2024; `households`, 35 of 5445 pairs, 0 of them by more than 2 percent, in January 2020; `persons`, 37 of 5445 pairs, 0 of them by more than 2 percent, in January 2020. Why her file differs is not known.

**md.** Not explained. The pairs that differ beyond rounding, by measure: `households`, 24 of 288 pairs, 14 of them by more than 2 percent, in June 2024; `persons`, 24 of 288 pairs, 15 of them by more than 2 percent, in June 2024. The panel's Maryland sums for June 2024 equal FNA's state figures for persons and households exactly. Why her file differs is not known.

The tables below leave out California's denials and South Dakota, explained above and summarized in their rows of the first table, and pairs that differ by rounding alone. Units with at least 10 months that differ: `months` counts the unit's compared months, `differ` those that differ, `beyond 2%` those more than 2 percent apart, and `median %` is the median difference over all its compared months, to a whole percent.

| state | unit | measure | months | differ | beyond 2% | median % |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| il | `il:010` Adams County FCRC | households | 15 | 15 | 15 | 5 |
| il | `il:010` Adams County FCRC | persons | 15 | 15 | 15 | 5 |
| il | `il:077` Morgan County FCRC | households | 15 | 15 | 15 | -9 |
| il | `il:077` Morgan County FCRC | persons | 15 | 15 | 15 | -9 |
| ma | `ma:25005` Bristol | households | 17 | 17 | 8 | -2 |
| ma | `ma:25005` Bristol | persons | 17 | 17 | 9 | -2 |
| ma | `ma:25021` Norfolk | households | 17 | 17 | 17 | 3 |
| ma | `ma:25021` Norfolk | persons | 17 | 17 | 17 | 3 |
| mn | `mn:44` MAHNOMEN | benefits_usd | 17 | 17 | 17 | -90 |
| mn | `mn:44` MAHNOMEN | households | 17 | 17 | 17 | -89 |
| mn | `mn:44` MAHNOMEN | persons | 17 | 17 | 17 | -90 |

Every other difference, by state, measure and month, in months with at least 10 units compared: `compared` counts the units compared that month, `differ` those that differ, and `beyond 2%` those more than 2 percent apart. No unit is named; a row where every unit compared differs says only that each of them differs.

| state | measure | month | compared | differ | beyond 2% |
| --- | --- | --- | ---: | ---: | ---: |
| ca | applications | 2021-01 | 57 | 1 | 1 |
| ca | applications | 2022-01 | 53 | 1 | 0 |
| ca | applications | 2022-02 | 53 | 1 | 0 |
| ca | applications | 2022-03 | 51 | 1 | 0 |
| ca | applications | 2022-04 | 54 | 1 | 0 |
| ca | applications | 2022-06 | 54 | 1 | 0 |
| ca | applications | 2022-07 | 57 | 1 | 0 |
| ca | applications | 2022-08 | 56 | 1 | 0 |
| ca | applications | 2023-05 | 52 | 2 | 0 |
| ca | applications | 2023-12 | 56 | 2 | 0 |
| ca | applications | 2024-01 | 56 | 3 | 0 |
| ca | applications | 2024-02 | 54 | 4 | 0 |
| ca | applications_approved | 2020-10 | 55 | 1 | 1 |
| ca | applications_approved | 2021-01 | 56 | 1 | 1 |
| ca | applications_approved | 2021-02 | 54 | 1 | 0 |
| ca | applications_approved | 2021-03 | 55 | 2 | 2 |
| ca | applications_approved | 2021-04 | 55 | 2 | 2 |
| ca | applications_approved | 2023-03 | 52 | 1 | 1 |
| ca | applications_approved | 2023-05 | 52 | 1 | 1 |
| ca | applications_approved | 2023-12 | 54 | 1 | 0 |
| ca | applications_approved | 2024-01 | 54 | 1 | 0 |
| ca | applications_approved | 2024-02 | 52 | 1 | 0 |
| ca | applications_disposed | 2020-10 | 57 | 1 | 1 |
| ca | applications_disposed | 2021-01 | 57 | 1 | 1 |
| ca | applications_disposed | 2021-02 | 56 | 1 | 0 |
| ca | applications_disposed | 2021-03 | 57 | 2 | 2 |
| ca | applications_disposed | 2021-04 | 56 | 2 | 2 |
| ca | applications_disposed | 2023-12 | 55 | 2 | 0 |
| ca | applications_disposed | 2024-01 | 56 | 1 | 0 |
| ca | applications_disposed | 2024-02 | 54 | 2 | 0 |
| ca | denials_ineligible | 2021-01 | 49 | 1 | 1 |
| ca | denials_ineligible | 2021-03 | 50 | 1 | 1 |
| ca | denials_ineligible | 2021-04 | 45 | 1 | 1 |
| ca | denials_ineligible | 2023-12 | 50 | 1 | 0 |
| ca | denials_procedural | 2021-01 | 48 | 1 | 1 |
| ca | denials_procedural | 2021-03 | 47 | 1 | 1 |
| ca | denials_procedural | 2021-04 | 44 | 1 | 1 |
| ca | denials_procedural | 2023-12 | 52 | 1 | 0 |
| ca | denials_procedural | 2024-02 | 48 | 1 | 0 |
| ia | benefits_usd | 2020-01 | 99 | 36 | 0 |
| ia | benefits_usd | 2023-08 | 99 | 2 | 0 |
| ia | benefits_usd | 2023-09 | 99 | 1 | 0 |
| ia | benefits_usd | 2023-10 | 99 | 1 | 0 |
| ia | benefits_usd | 2024-02 | 99 | 2 | 0 |
| ia | households | 2020-01 | 99 | 35 | 0 |
| ia | persons | 2020-01 | 99 | 37 | 0 |
| md | households | 2024-06 | 24 | 24 | 14 |
| md | persons | 2024-06 | 24 | 24 | 15 |

## Not compared

States compared: al, az, ca, co, fl, ia, il, ks, ma, md, me, mi, mn, mo, mt, nc, nj, ny, pa, sd, tn, tx, va, wi. Her county file has no rows for ct, ga, hi, in, ms, ut, vt. The panel's series start after hers end for ca (its `benefits_usd`, `households` and `persons`: the panel's from May 2024, hers ending February 2024), la (its series: the panel's from July 2024, hers ending May 2024), oh (its series: the panel's from January 2025, hers ending December 2023), or (its series: the panel's from August 2025, hers ending November 2020) and sc (its series: the panel's from January 2025, hers ending May 2024). Her file holds these for the panel's states and the panel holds nothing by county under the same name: la `applications_approved` and `denials`; md `applications`, `applications_approved` and `denials`; mo `applications`, `applications_disposed` and `denials` (the panel names Missouri's counts of applications `applications_received`, `applications_processed` and `applications_rejected`); mt `applications`; nc `applications`, `applications_approved` and `denials`; oh `benefits_usd`; tx `persons_adults` and `persons_children`. Her file also has columns the map does not read with values for the panel's states in months the panel holds: ca `APPS_EXPEDITED`, `APPS_EXPEDITED_ELIG`, `APPS_EXPEDITED_NOTELIG`, `APPS_EXPEDITED_TIMELY`, `APPS_EXPEDITED_UNTIMELY`, `APPS_TIMELY`, `APPS_UNTIMELY`, `RECERTS`, `RECERTS_DENIED_NEED`, `RECERTS_DISPOSED`, `RECERTS_ELIG`, `RECERTS_OVERDUE`; mo `APPS_EXPEDITED`; nc `APPS_EXPEDITED`, `APPS_EXPEDITED_TIMELY`, `APPS_EXPEDITED_UNTIMELY`, `APPS_TIMELY`, `APPS_UNTIMELY`, `RECERTS`; nj `DISABLED`, `ELDERLY`; tx `ELDERLY`, `INFANTS`. Her columns for other programs (TANF, Medicaid) are left out. The panel's units with a value in the months compared that reach no comparison, and why: al `al:aesap` AESAP (no county); az `az:04013` Maricopa (not in her file); ca `ca:02` Alpine (applications_approved only: no month both files hold); ia `ia:dhs` DHS (no county); ma `ma:suppressed` Suppressed Counts (no county); me `me:unknown` Other (no county); mi `mi:26141` Presque Isle (not in her file), `mi:unassigned` x-Unassigned (no county); mn `mn:61` WPHS (not in her file), `mn:74` MNPRAIRIE (not in her file), `mn:88` MILLE-LACS-BAND TRIBE (no county), `mn:92` WHITE EARTH NATION (no county), `mn:93` RED LAKE INDIAN RESV (no county), `mn:other` OTHER (no county); mo `mo:not_available` NOT AVAILABLE (no county); ny `ny:66` New York City (not in her file); tx `tx:call-centers` CALL CENTER (no county), `tx:state-office` State Office (no county); va `va:161` Roanoke County (no month both files hold); wi `wi:tribe-bad-river` Bad River (no county), `wi:tribe-lac-courte-oreilles` Lac Courte Oreilles (no county), `wi:tribe-lac-du-flambeau` Lac du Flambeau (no county), `wi:tribe-oneida-nation` Oneida Nation (no county), `wi:tribe-potawatomi` Potawatomi (no county), `wi:tribe-red-cliff` Red Cliff (no county), `wi:tribe-sokaogon-tribe` Sokaogon Tribe (no county), `wi:tribe-stockbridge-munsee` Stockbridge-Munsee (no county).
