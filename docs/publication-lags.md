# Publication lags

`snap-panel freshness` reports, for each source in the panel, the newest month
it holds and the date its next month is due, and names the sources past that
date. The due date is the end of the month after the newest month plus the
source's `lag_days` from the inventory (`docs/snap_county_data_inventory.csv`):
the number of days after a month ends by which the source usually publishes
it. The newest month is the latest with persons or households on a unit row: a
state's statewide row and its side series (applications, closures, ABAWD
counts) do not count, since either can run ahead of the county counts while
those stop. A source with rows in the panel and no `lag_days` stops the check, and
`tests/test_freshness.py` fails when a state with a parser has none.

The check reads the panel built from main, so a month a source has published
counts only once it is fetched, parsed, built and merged. An overdue source
therefore means one of four things: the state has not published, nobody ran
the fetch, the parser refused the new file, or a scheduled-fetch pull request
is waiting to merge. The check does not tell them apart; whoever reads it
does, starting with a fetch.

## How the values were set (2026-12-12)

`scripts/observed_lags.py` dates each month's posting from the archive: the
earlier of the `Last-Modified` header and the first fetch of the file whose
newest month it is. It reads high for months published before archiving began
for a source, for files re-saved long after posting, and for sources the
panel reads from one newest copy, so the values below come from the newest
months it prints and from the state notes. Each value covers the recent months
with a little room, so that a source a few days later than usual is not
reported, and a source months behind is. A source that publishes late now and
then (Ohio's October 2025 and January 2026, at 124 and 122 days) will be reported in those months; that
is a true report of a late month.

A quarterly source's lag is the wait for the first month of a quarter, which
is published only with the quarter's last.

In the table, "posted at N days" dates a posting by the file's `Last-Modified`
header or the source's own date; "on file by N days" dates it by the first
fetch that found it, which is an upper bound.

| Source | `lag_days` | Evidence |
|---|---|---|
| FNA (`fns_state_monthly`) | 80 | August 2026 in the zip dated 2026-11-13, 74 days after it ended, and September in the one dated 2026-12-10, 71 days. |
| Alabama | 150 | 76 to 117 days over January to July 2026; issue #7 gives 2.5 to 5 months, and the larger figure is used. |
| Arizona | 49 | The note gives three to seven weeks; September and October 2026 were on file by 25 and 33 days, November by 22. |
| California | 70 | CF 256, which carries the persons and households: September 2026 posted at 63 days; the note gives about two months. CF 18 runs later (June 2026 at 87 days, September 2026 at 69) and does not set the newest month. |
| Colorado | 45 | The note's one-month lag; October 2026 on file by 33 days, November 2026 by 22. |
| Connecticut | 45 | Monthly refresh (metadata "Update Frequency: Monthly"); October 2026 in the rows updated 2026-11-10. |
| Florida | 45 | The note gives about one month, and August 2026 was posted at 21 days. The note also records September 2026 unpublished more than two months after it ended, which this value reports as overdue. A fetch on December 3 found none of September, October and November 2026; the workbook last modified on December 10 has all three, so November took at most 10 days. |
| Georgia | 190 | Quarterly: the model refreshed 2026-11-02 added April to June 2026, 125 days after June. July waits for September, about 186 days. |
| Hawaii | 70 | Each edition is posted about 10 days after its newest month, and a new edition comes every one or two months. |
| Iowa | 45 | Monthly; October 2026 in the table updated 2026-11-21; November on file by 22 days. |
| Illinois | 45 | September, October and November 2026 on file by 24, 33 and 22 days. |
| Indiana | 35 | STATS Indiana's What's New page dates its releases of December 2025 to September 2026 at 11 to 22 days after the month (January 15 to October 13, 2026). November 2026 was on file at 24 days. The rest is room for a holiday and the weekly fetch. FSSA's county PDFs, which hold applications, run later (August 2026 at 39 to 51 days) and do not set the newest month: the check watches persons and households, so it does not report a stall in the PDFs, and applications can stop without a word from it. |
| Kansas | 35 | 1 to 22 days; months have been posted while still under way. |
| Louisiana | 35 | The SFY files are re-saved up to 22 days after their newest month, and the closures report sometimes before that month ends (−18 to 22 days). |
| Massachusetts | 70 | The note gives three to eight weeks; 12 to 65 days over October 2025 to September 2026. |
| Maine | 90 | The page that carries the enrollment workbook states "a three-month delay on data sharing (i.e. January data will be available in April)", and says September 2026 was posted on 2026-12-10, 71 days after it ended. The monthly report it replaced came at 2 to 13 days, and ended with September 2026. |
| Maryland | 45 | Each fiscal-year edition is reissued 9 to 31 days after its newest month (45 once, June 2023). |
| Michigan | 45 | The listing's posting dates for 2026 run 9 to 34 days; November 2025 took 59. |
| Minnesota | 60 | No reliable posting is on file. Two months is the usual for a monthly state workbook, and it reports the current stall: the page still links March 2026. |
| Missouri | 45 | November 2026 was on the dashboard published 2026-12-22, 22 days after it ended (an upper bound, and the one posting seen). The PDF reports it replaced took 17 to 70 days over December 2025 to May 2026. |
| Mississippi | 60 | 4 to 58 days over May to August 2026. |
| Montana | 45 | The dashboard banner dated 2026-09-11 added August 2026; October 2026 on file by 33 days. |
| North Carolina | 40 | The workbooks are replaced monthly; October 2026 posted 4 days after it ended. |
| New Jersey | 100 | 55 to 93 days over March to August 2026, rising; September 2026 at 75. |
| New York | 70 | September 2026 was in the dataset when fetched on 2026-12-03, 64 days after it ended (an upper bound on the posting). |
| Ohio | 70 | 17 to 63 days in most months; 124, 122 and 94 in October 2025, January 2026 and February 2026. |
| Oregon | 30 | The page says the file is updated around the middle of each month; October 2026 at 13 days, November at 7. |
| Pennsylvania | 45 | Monthly (data.pa.gov "Update Frequency: Monthly"); October 2026 on file by 33 days. |
| South Carolina | 30 | 1 to 9 days in most months; 21 and 97 in July and June 2026. |
| South Dakota | 45 | The dashboard refresh of 2026-11-16 added October 2026, 16 days after it ended. |
| Tennessee | 45 | October 2026 came at 23 days and November was on file by 23, a new pace; January to July 2026 took 74 to 89. |
| Texas | 35 | 7 to 33 days for August to November 2026 by weekly fetch. |
| Utah | 45 | The workbook says it is republished around the first of each month; October 2026 on file by 34 days. |
| Virginia | 75 | 4 to 71 days over June to November 2026. |
| Vermont | 45 | 20 to 44 days over September 2025 to October 2026. |
| Wisconsin | 45 | 10 to 42 days. |

Kentucky, Idaho and Oklahoma (as of 2026-12-22) are archived with no
parser and have no rows in the panel, so they have no `lag_days`. The check lists each with the
date the archive last stored a new file for it.

Revisit a value when a source is reported overdue and turns out to have
published on its usual pace, or when its note records a new pace.
