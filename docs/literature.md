# Literature

The prior work the dataset's documents cite: one entry per work, with a key,
what the work gives the dataset and where the repository uses it. Pipeline
inputs (the states' files, FNA's tables, the Census files) are registered in
`docs/snap_county_data_inventory.csv`, not here.

- Cite a work by its key, in backticks, for example `pukelis2025`. Search for
  the key to find every place the repository uses the work.
- A work not yet here gets an entry in the same pull request that cites it,
  written from a fetched record (Crossref, DataCite, the publisher's page or
  the document itself), never from memory.
- *Used* names the files that cite the work today.

Citations were checked against a fetched record on 2026-10-29. Access terms
and coverage are as read that day.

## Datasets built from the same sources

**`pukelis2025`** Pukelis, Kelsey. 2025. *Supplemental Nutrition Assistance
Program COVID-19 Policy and Enrollment Data, United States, 1987-2024.*
Version 1. Ann Arbor: ICPSR. doi:10.3886/ICPSR39331.v1. Code:
https://github.com/kpukelis/snap_data (CC BY-NC-SA 4.0).

- *Gives:* The closest prior work to this panel found so far. Three files: a monthly
  file of every state's COVID-era policy waivers (March 2020 to June 2023);
  a county-month file with households, individuals, adults, children,
  benefits, applications and their outcomes, recertifications and more; and
  a state-month file. Her source list covers 31 states, mostly to April to
  June 2024. Twenty-three panel states share county-months with her file
  (New York 268 months from 2002, Montana 84, Iowa 55, Kansas 45, California
  44, South Dakota 35, Texas 18, 15 to 17 months for most of the rest,
  Alabama 13, Maryland 12 and Colorado 5).
  Louisiana, South Carolina, Ohio and Colorado have history in her file from
  before the panel's series start, and Virginia runs by county from
  September 2001. Her Illinois "counties" are offices split by population
  share, and her New York has no New York City. ICPSR's terms bar
  redistribution, so the panel publishes agreement statistics against her
  rows and never the rows. It is an independent reading of many of the same
  state publications, and a list of leads for states the panel does not yet
  hold by county and month.
- *Used:* `docs/validation/pukelis-comparison.md` (the panel against her
  county-month file), `docs/methods.md`, `docs/sources/va.md`, `README.md`.

**`gray2023-package`** Gray, Colin, Adam Leive, Elena Prager, Kelsey
Pukelis and Mary Zaki. 2023. *Code and Data for "Employed in a SNAP?"*
openICPSR E148041V1, distributed 2023-01-26. doi:10.3886/E148041V1.

- *Gives:* The replication package for `gray2023`. Among its files is
  Virginia's Department of Social Services participation by locality and
  month, July 2005 to July 2020
  (`SNAP_Particpation_2005_07_to_2020_07.xls`), an earlier run of the series
  the panel reads for Virginia from 2023. Its `Salem` row is part of the
  evidence for treating Salem city and Roanoke County as one unit.
- *Used:* `docs/sources/va.md`.

## Studies and reporting

**`gray2023`** Gray, Colin, Adam Leive, Elena Prager, Kelsey Pukelis and
Mary Zaki. 2023. "Employed in a SNAP? The Impact of Work Requirements on
Program Participation and Labor Supply." *American Economic Journal:
Economic Policy* 15(1): 306-341. doi:10.1257/pol.20200561 (NBER WP 28877,
doi:10.3386/w28877).

- *Gives:* A study of Virginia's return to the ABAWD time limit in October
  2013, from the state's case records. It is the source of the Virginia
  locality series in `gray2023-package`.
- *Used:* `docs/sources/va.md`.

**`overstreet2026`** Overstreet, Dallin. 2026. PoliMetrics (Substack). Two
posts on Arizona: the county analysis
(https://polimetrics.substack.com/p/arizonas-snap-caseload-fell-by-roughly)
and a second on the state's incentives
(https://polimetrics.substack.com/p/arizona-cut-its-snap-caseload-in).

- *Gives:* An analysis of Arizona's county counts from the same Department
  of Economic Security bulletins the panel reads, finding declines of 38 to
  50 percent in all fifteen counties. The panel's statewide count for July
  2025 equals the one he reports (908,989 persons).
- *Used:* `docs/sources/az.md`.

## Published series to check against

**`fns388a`** USDA FNA. FNS-388A bi-annual county file ("FY 89 through July
2025", `snap-zip-fns388a-2.zip`; January 2026 not posted as of 2026-10-20).

- *Gives:* FNA's own county-level participation for every January and July
  since 1989, archived and parsed here (`snap-panel parse fns-county`). It
  is the county-level check for the jurisdictions the panel does not hold.
  Some of its rows print another county's values; the parser names and
  nulls them.
- *Used:* the inventory and `snap-panel parse fns-county`.

**`saipe-snap`** U.S. Census Bureau, SAIPE Program. *County SNAP Benefits
Data* (`cntysnap.xls`, July 1989 to July 2023; file dated 2026-01-27).
Methodology:
https://www.census.gov/programs-surveys/saipe/guidance/model-input-data/snap.html.
Also on FRED by county.

- *Gives:* County recipients in July of each year, from FNA where available
  and state offices otherwise, controlled to the state's 12-month average,
  with outliers smoothed and disaster issuance removed. It is one statewide
  scale applied to FNA's July county shares, so it can check which county a
  count belongs to and cannot check the counts.
- *Used:* `docs/sources/ar.md`, `docs/sources/ak.md`.

**`frac-tracker`** Food Research & Action Center. *SNAP participation data,
January 2025 to present*,
https://frac.org/snap-participation-data-january-2025-present (revised
2026-09-22 "to reflect USDA's adjustments").

- *Gives:* FNA's state series, republished with FRAC's notes on each FNA
  release, a public record of the revising that the panel keeps every
  vintage for. Its note of FNA's revisions gives June 2026 up 168,890, May
  2026 up 41,268 and July 2025 up 3,641. Rechecked 2026-12-04 against the
  archive: the first two are the difference between the panel's 2026-10-02
  and 2026-10-23 vintages, FNA's October 2026 release. July 2025 has not
  moved in the fiscal-year workbook the panel reads (41,599,407 in every
  archived vintage); 3,641 is how far the same release's latest-month
  workbook prints July 2025 above it (41,603,048; Georgia 1,483,061 against
  1,479,437, six other states by 1 to 6). So FRAC's July 2025 figures need
  not equal the panel's `fns_state_monthly` rows.
- *Used:* `docs/notes/fns-vintage-2026-10-23.md`, `docs/site/design.md`.
