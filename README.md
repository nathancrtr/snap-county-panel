# SNAP County Panel

The SNAP County Panel is a monthly dataset of substate SNAP participation
for 35 states, compiled from public agency releases. Each state series is
reported in its native county or administrative unit, often a month or two
ahead of the federal figures. Each state's monthly sum is reconciled against
the federal state total, and each value is traced by SHA-256 hash to its
archived source file. In July 2025 the 35 states held 89 percent of SNAP
participants. A website presents the data by state and county.

SNAP is the federal food benefit the states administer. The Food and
Nutrition Administration (FNA, the agency of the US Department of
Agriculture that runs it, called the Food and Nutrition Service, FNS, until
June 2026) publishes each state's monthly
total; below the state it publishes county counts only twice a year, for
January and July (form FNS-388A). Some states publish their own counts by
county, or by the office or district they report through, in PDFs,
workbooks and dashboards. This repository archives those files, reads them,
checks each state's sum against FNA's figure and stacks them into one table.

Browse the panel at [snapcountypanel.org](https://snapcountypanel.org).

## What's in it

| File | What it is |
|---|---|
| `panel.parquet` | The panel: one row per unit (county or office, below), month and measure, with its flags (labels marking a caveat on the value), its source, and the SHA-256 (a fingerprint of the exact bytes) of the archived file it was read from. About 3 MB, attached to each release and offered on the page. |
| `panel-csv.zip` | The same rows as CSV, for a spreadsheet: one file per state, one for FNA's state totals, and a `README.txt`. Each unit's name is added, and a row's flags are joined with semicolons. About 7 MB (about 140 MB unzipped), beside `panel.parquet` in both places from the first release after 2026.12.17. |
| `dictionary.json` | Every column, measure and flag defined in one sentence each. Each measure's definition is written from its source; a review on October 28, 2026 read all 192 against their sources, as 167 entries. Attached to each release. |
| [snap-county-panel-sources](https://github.com/nathancrtr/snap-county-panel-sources) | The archive: every file the project's code reads, as the agency served it (one North Carolina workbook is stored with its record-level sheets removed), and `fetch_log.jsonl`, which records each download's address, date and SHA-256. About 1.2 GB of files (about 600 MB to clone), in its own repository. `fetch_log.jsonl` is also attached to each release. |
| `docs/methods.md` | How the panel is built and checked, and a section on each state. |
| `docs/sources/<st>.md` | One note per state, `<st>` being its two-letter postal code: where the files are, what the counts mean, and how the state's monthly count compares with FNA's. |
| `docs/snap_county_data_inventory.csv` | Every state and what it publishes below the state level. |

A unit is a county where the state reports by county. Otherwise it is the
state's own unit: an office (Illinois), a district (New York City), a joint
agency serving several counties (Minnesota, Ohio), a tribal agency
(Minnesota, Wisconsin) or a branch (Hawaii's Maui Branch covers two
counties). Some states also print rows that are no place, such as cases
assigned to no county or counts withheld statewide. These rows count toward
the state's total and have no county code. One can be large. Alabama's row
for its Elderly Simplified Application Project held 27 percent of the
state's households in July 2025. Each state's note, and the crosswalk files
in `src/snap_panel/crosswalk/`, list the counties each unit covers. The
panel never splits a unit's count across counties.

The measures are persons, households and benefit dollars, plus adults,
children, applications, denials, closures and renewals where a state prints
them. Nineteen of the 35 states' series start in January 2023. Seven start
earlier. New York's starts in 2002, Montana's in 2017, four in October 2019
and South Dakota's in July 2021. Nine start later, the last of them Oregon's, in
August 2025. `docs/methods.md` has each state's months.

## Coverage

By FNA's count of participants in July 2025, the month a federal law
tightened SNAP's work requirement and the reference month for the page:

| Jurisdictions | Share of participants | |
|---|---|---|
| 35 in the panel | 89% | Alabama, Arizona, California, Colorado, Connecticut, Florida, Georgia (households, not persons, and no page yet), Hawaii, Illinois, Indiana, Iowa, Kansas, Louisiana, Maine, Maryland, Massachusetts, Michigan, Minnesota, Mississippi, Missouri, Montana, New Jersey, New York, North Carolina, Ohio, Oregon, Pennsylvania, South Carolina, South Dakota, Tennessee, Texas, Utah, Vermont, Virginia, Wisconsin |
| 10 that publish figures below the state once a year or less | 6% | Arkansas, Delaware (by ZIP code), District of Columbia (by ward), New Hampshire (by town, a policy institute's averages of the state's counts for state fiscal years 2024 and 2025), North Dakota (by state fiscal year, the latest July 2022 to June 2023), Oklahoma, Rhode Island (by town, children only), Washington, West Virginia, Wyoming |
| 3 with a partial monthly series | 3% | Idaho (one month at a time, which the state overwrites), Kentucky (the latest twelve months only, which this project checks weekly and archives when they change, since October 2026), New Mexico (by office, and cases rather than persons) |
| 3 whose state agency publishes nothing below the state | 2% | Alaska, Nebraska, Nevada |

All 51 jurisdictions (the 50 states and the District of Columbia) appear on
the page through FNA's state totals. The
inventory CSV has the evidence for each row.

## How far to trust it

- **Every state is checked against FNA.** A state-month whose persons or
  households differ from FNA's figure by more than 2 percent is flagged
  `fns_gap` and kept. (Identifiers keep the agency's former initials, FNS.) Some states carry the flag in every month or nearly: Ohio counts members
  at issuance and runs 3 to 6 percent below FNA, Michigan runs 3 to 8 percent
  below for a reason not yet confirmed, and Arizona, Maine, Virginia and Utah
  run above.
- **The counts are the states' own.** States differ in what they count.
  Texas counts people eligible at the end of the month, Minnesota includes
  state-funded food assistance, and Illinois reports by office. So a count
  in one state is not comparable with a count in another, but the change in
  a state's own count over time is, except across a break the panel flags
  (`series_break`). Each state's page sets its count beside FNA's for
  every month and says in a sentence how far apart they are.
- **A missing value is empty, with a flag.** Nothing is filled in as zero.
  A month in which some units are missing is flagged `partial_month`. A
  change in what a state counts is flagged `series_break` on the first month
  of the new count.
- **How the readings are checked.** The code that reads each state's files
  is tested against values a person read from an archived file. As a second
  check, a language model (an AI system) read the county tables of the PDFs
  the code used as of December 22, 2026, without seeing the code's output,
  in fifteen of the sixteen states whose county counts are read from PDFs (all
  but Maine, added since). The two agree in 129,540 cells and
  disagree in 62, and in all 62 the page shows the code's value. That is
  129,602 of the 139,884 values the code read there; the rest, about half of
  Alabama's and Maryland's among them, are not checked this way
  (`docs/validation/double-read.md`). Kelsey
  Pukelis's county-month file (ICPSR 39331, `pukelis2025` in `docs/literature.md`), read independently from many of the
  same state publications, shares counts of persons or households with the
  panel in 23 states, and in 17 of them every shared count is identical, so
  her figures there are the states' published figures. The data shows the
  cause of the differences in California's denials, Illinois, Massachusetts, Minnesota and
  South Dakota: the two files define or place a count differently. Not yet
  explained: Maryland's June 2024; Iowa's January 2020, and its benefit
  dollars in four later months; and California's other application counts
  in 17 of the 44 months compared (`docs/validation/pukelis-comparison.md`).
  For the months since July 2025, Alan Berube of Brookings published persons by
  county for 36 states and the District of Columbia in December 2026
  (`berube2026` in `docs/literature.md`); `docs/methods.md` says how the two
  files' coverage differs. His file is not one of the checks described here.
- **The latest months will change.** FNA revises its recent months and
  labels them initial or preliminary until it does; the panel carries those
  labels as the flags `fns_initial` and `fns_preliminary`.

## Using it

You do not need to download the code to use the panel. Download
`panel.parquet` and `dictionary.json` from the latest release (the Releases
page of this repository on GitHub), or from the page. Each release is a
dated snapshot; cite the release you used.

Parquet is a compressed table format. R (the arrow package), Python (the
polars or pandas packages) and DuckDB read it. For a spreadsheet, take
`panel-csv.zip` and open the state you want; import `state_fips`,
`county_fips` and `month` as text, or a code such as `01001` loses its leading
zero. Each row has:

- `state_fips` and `county_fips`: the Census Bureau's numeric codes for the
  state and county (Ohio is `39`, Franklin County, Ohio is `39049`).
  `county_fips` is empty for a unit that is not one county (a unit of
  several counties, a tribal agency other than Wisconsin's Menominee, which
  serves one whole county, or a row that is no place). Where a tribal agency
  or a row that is no place holds some of a county's cases, that county's
  row leaves them out (Minnesota's Mahnomen County beside White Earth
  Nation, the counties around Wisconsin's tribal agencies, and Alabama's
  counties beside the state's Elderly Simplified Application Project row).
  Two Illinois offices carry the code of a county another office also
  serves, Elgin (`il:114`, Kane County, `17089`) and Granite City (`il:065`,
  Madison County, `17119`), so each holds only part of its county's count.
- `source_unit_id`: the unit, as the state's postal code, a colon and the
  unit's code, usually its county FIPS code (`al:01001`), otherwise an office
  number (`il:053`) or a name (`oh:franklin`); FNA's rows are `fns:` and the
  state's FIPS code.
- `month` (`YYYY-MM`), `measure` and `value`.
- `source_id`: where the row comes from, a key into the inventory. Rows
  whose `source_id` starts with `fns` are FNA's state totals; the rest are
  the states' own units.
- `vintage` (the date of the archived copy), `raw_sha256` and `flags`.

A state's own statewide row, kept to check its units against, carries the
flag `state_total` and must not be added to them. To get Ohio's persons by
unit in Python with polars:

```python
import polars as pl

ohio = pl.read_parquet("panel.parquet").filter(
    (pl.col("state_fips") == "39")
    & (pl.col("measure") == "persons")
    & ~pl.col("source_id").str.starts_with("fns")
    & ~pl.col("flags").list.contains("state_total")
)
```

## License and citation

- The code is under the MIT License (`LICENSE`).
- The panel, the page's data and the documentation are under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): use them for
  anything, with attribution.
- The archive is redistributed as the agencies published it, apart from one
  North Carolina workbook stored with its record-level sheets removed. The federal
  files are in the public domain; rights in the state files stay with the
  agencies that published them.

Cite it with GitHub's "Cite this repository" button or `CITATION.cff`. Each release is
deposited at Zenodo in two records:

- The data: [10.5281/zenodo.25365777](https://doi.org/10.5281/zenodo.25365777), which
  always resolves to the latest version. Version 2026.12.17 is
  [10.5281/zenodo.25365778](https://doi.org/10.5281/zenodo.25365778).
- The code: [10.5281/zenodo.25367441](https://doi.org/10.5281/zenodo.25367441), likewise.
  Version 2026.12.17 is [10.5281/zenodo.25367442](https://doi.org/10.5281/zenodo.25367442).

## Building it

`uv sync && uv run pytest` runs the suite from committed fixtures with no
network. `docs/BUILD.md` covers rebuilding the panel and the page from the
archive and keeping each source current.

## Questions and corrections

Open an issue on GitHub (an account is needed) for a question, a value you
think is wrong, or a state you know of that publishes county counts.
`CONTRIBUTING.md` says what helps in a report.
