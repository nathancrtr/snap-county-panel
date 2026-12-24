# Literature

The prior work the dataset's documents cite: one entry per work, with a key,
what the work gives the dataset and where the repository uses it. Four kinds
of source are not listed here.

- Pipeline inputs (the states' files, FNA's tables, the Census files), which
  are registered in `docs/snap_county_data_inventory.csv`. The one exception
  is FNA's county file, `fns388a`, listed because the notes check other
  figures against it.
- Publications a state's note examines as possible data for that state,
  whether or not the pipeline reads them. They stay in the note. KIDS
  COUNT's tables are the example (decided 2026-12-08).
- Laws, rules and agencies' own publications about their programs.
- Directory and tool pages.

A listed work is cited and recorded this way.

- Cite a work by its key, in backticks, for example `pukelis2025`. Search for
  the key to find every place the repository uses the work.
- A key is a lowercase name and a year, as `pukelis2025` or
  `nicely2026-defiance`. A continuing page or file that gives no year of
  publication has a key without one. There are five, `fns388a`,
  `saipe-snap`, `frac-tracker`, `kff-snap-indicator` and `frac-county-map`,
  and the test names them.
- A work not yet here gets an entry in the same pull request that cites it,
  written from a fetched record (Crossref, DataCite, the publisher's page or
  the document itself), never from memory.
- *Used* names the files that cite the work today.
- `tests/test_literature.py` reads `README.md`, `AGENTS.md`,
  `CONTRIBUTING.md`, `CHANGELOG.md`, the Markdown, YAML and inventory CSV
  under `docs/`, and the Python and shell scripts under `src/` and
  `scripts/`. It leaves out the page's scripts under `site/`, the tests and
  `CITATION.cff`. It fails when a key listed here is cited in none of those
  files, and when one of them cites a key not listed. It counts as a citation
  a listed key in backticks, a backticked token shaped as a lowercase name
  and a year, and a backticked token written beside `docs/literature.md`. It
  cannot see a citation that gives no key, or an unlisted key of another
  shape cited away from this file's name. A token shaped as a name and a
  year that cites nothing (`fy2025`, say) goes in the test's
  `NOT_CITATIONS`.

Citations were checked against a fetched record on 2026-10-29, or on
2026-12-08 for the entries added that day. Access terms and coverage are as
read on the day checked.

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
  county-month file, written by `src/snap_panel/validate/pukelis.py` and
  `scripts/compare_pukelis.py`), `docs/methods.md`, `docs/sources/va.md`,
  the Virginia row of `docs/snap_county_data_inventory.csv`, `README.md`.

**`berube2026`** Berube, Alan. 2026. "A county-level look at the impacts of
SNAP cuts." Brookings Metro, December 18, with a downloadable workbook,
"County-level SNAP data" (`SNAP-appendix.xlsx`).
https://www.brookings.edu/articles/snap-cuts-county-level-impacts/

- *Gives:* The nearest published file to this panel found so far for the months
  since July 2025: persons by county and month, July 2025 to September 2026, for
  36 states and the District of Columbia, with a sheet naming each state's
  source. Alabama, Hawaii, Mississippi, New Jersey, North Dakota, Oregon and the
  District lack one to three of the months. The article analyzes 35 of the states and the District of Columbia
  through July 2026. Most of the counts come from the states' public reports,
  many of them extracted with a language model, and a few from records
  requests. The workbook holds Idaho, Kentucky, North Dakota, Wyoming and
  the District, which this panel does not, and has no Georgia, Illinois or Vermont. It has
  persons only, with no households or dollars. Read December 24, 2026.
- *Used:* `docs/methods.md`, `README.md`.

**`gray2023-package`** Gray, Colin, Adam Leive, Elena Prager, Kelsey
Pukelis and Mary Zaki. 2023. *Code and Data for "Employed in a SNAP?"*
openICPSR E148041V1, distributed 2023-01-26. doi:10.3886/E148041V1. The
replication package for Gray, Colin, Adam Leive, Elena Prager, Kelsey
Pukelis and Mary Zaki. 2023. "Employed in a SNAP? The Impact of Work
Requirements on Program Participation and Labor Supply." *American Economic
Journal: Economic Policy* 15(1): 306-341. doi:10.1257/pol.20200561 (NBER WP
28877, doi:10.3386/w28877).

- *Gives:* The article studies Virginia's return to the ABAWD time limit in
  October 2013, from the state's case records. Among the package's files is
  Virginia's Department of Social Services participation by locality and
  month, July 2005 to July 2020
  (`SNAP_Particpation_2005_07_to_2020_07.xls`), an earlier run of the series
  the panel reads for Virginia from 2023. Its `Salem` row is part of the
  evidence for treating Salem city and Roanoke County as one unit.
- *Used:* `docs/sources/va.md`, the Virginia row of
  `docs/snap_county_data_inventory.csv`.

## Studies and reporting

**`crescentnews2026`** *The Crescent-News* (Defiance, Ohio). 2026. "JFS
board issues statement on separation of Defiance, Paulding offices." March
9 (no byline).
https://www.crescent-news.com/news/local_news/jfs-board-issues-statement-on-separation-of-defiance-paulding-offices/article_9928d2e0-c980-4466-8ef4-52b2ba5eb139.html

- *Gives:* The statement of the joint board of the Defiance/Paulding
  Consolidated Department of Job and Family Services that the two counties,
  combined since 2013, would separate, with a target date of June 30, 2026.
- *Used:* `docs/sources/oh.md`.

**`davidson2019`** Davidson, Lee. 2019. "Food stamp changes will affect just
82 Utahns, mostly in poorest county." *The Salt Lake Tribune*, December 6.
https://www.sltrib.com/news/politics/2019/12/06/just-utahns-may-be-among/

- *Gives:* The Department of Workforce Services' count for October 2019,
  170,190 people statewide and 2,951 in San Juan County. The Utah workbook
  the panel reads holds the same two figures for that month, so DWS has not
  revised them since.
- *Used:* `docs/sources/ut.md`.

**`lamm2025`** Lamm, Stephanie, and Charles Minshew. 2025. "1 in 8 Georgians
get SNAP benefits. They'll lose them Saturday." *The Atlanta
Journal-Constitution*, October 28, updated October 29.
https://www.ajc.com/politics/2025/10/1-in-8-georgians-get-snap-benefits-theyll-lose-them-saturday/
(subscription; the page's HTML title is "SNAP benefits end Nov. 1,
affecting 1 in 8 Georgians").

- *Gives:* Georgia's households in June 2025 by county, more than 705,000
  statewide, with Calhoun County's share (45 percent) the highest, from a
  source the article does not name. The Department of Human Services' Power
  BI report the panel reads gives 705,815 for that month, and FNA's county
  file holds no June, so the article very probably read the same report.
- *Used:* `docs/sources/ga.md`.

**`nicely2026-defiance`** Nicely, Lisa. 2026. "Defiance County JFS ready to
be solo agency." *The Crescent-News* (Defiance, Ohio), July 6, updated July
8.
https://www.crescent-news.com/news/local_news/defiance-county-jfs-ready-to-be-solo-agency/article_c71e737d-a5a0-4f3a-b2d8-483d3834a70d.html

- *Gives:* That Defiance and Paulding counties' agencies separated
  "effective last Wednesday", in an article dated Monday, July 6, 2026, so
  on July 1, 2026; and that Defiance County's office stayed at its address
  in Defiance.
- *Used:* `docs/sources/oh.md`.

**`nicely2026-paulding`** Nicely, Lisa. 2026. "Paulding County Job and
Family Services ready to serve." *The Crescent-News* (Defiance, Ohio), July
6.
https://www.crescent-news.com/news/local_news/paulding-county-job-and-family-services-ready-to-serve/article_f74e9964-c316-4dff-a0f5-93594f775e7f.html

- *Gives:* That Paulding County's agency began on its own at the
  separation, its office unmoved on Dooley Drive in Paulding.
- *Used:* `docs/sources/oh.md`.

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

**`parra2025`** Parra, Daniel. 2025. "More Than $14 Million in SNAP Benefits
Have Been Stolen From New Yorkers After Reimbursement Program's End." *City
Limits*, October 16, 2025, updated February 16, 2026.
https://citylimits.org/more-than-14-million-in-snap-benefits-have-been-stolen-from-new-yorkers-after-reimbursement-program-ended/

- *Gives:* New York's Office of Temporary and Disability Assistance's total
  of replacements for stolen benefits, as the article reports it: $51.8
  million paid from August 23, 2023, to June 30, 2025. They are issuance in
  the state's figure and left out of FNA's, so they explain about a third of
  the ordinary 1 percent gap between the two from 2023 to 2025.
- *Used:* `docs/notes/ny-benefits-gap.md`.

## Published series to check against

**`fns388a`** USDA FNA. FNS-388A bi-annual county file ("FY 89 through July
2025", `snap-zip-fns388a-2.zip`; January 2026 not posted as of 2026-10-20).

- *Gives:* FNA's own county-level participation for every January and July
  since 1989, archived and parsed here (`snap-panel parse fns-county`). It
  is the county-level check for the jurisdictions the panel does not hold.
  Some of its rows print another county's values; the parser names and
  nulls them.
- *Used:* `docs/notes/ny-benefits-gap.md`, which checks New York's issuance
  against it. The pipeline reads it as source `fns_county_biannual`.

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

## Trackers the page is compared with

**`frac-county-map`** Food Research & Action Center. *SNAP Matters in Every
Community—Metros, Small Towns, and Rural Communities*, interactive data tool,
https://frac.org/maps/snap-county-map/snap-counties.html. The page gives no
publication date. Read from the Wayback Machine's capture of 2026-10-30
(http://web.archive.org/web/20261030024913/https://frac.org/maps/snap-county-map/snap-counties.html),
because frac.org refused the request on 2026-12-08.

- *Gives:* The share of households receiving SNAP in each county, from the
  American Community Survey's 2017-2021 five-year estimates, with counties
  grouped as metro, small town or rural. A five-year survey rate cannot check
  a county's monthly count. `docs/site/design.md` names it among the
  existing trackers, none of which is county by month.
- *Used:* `docs/site/design.md`.

**`kff-snap-indicator`** KFF. "Monthly Average Number of Persons
Participating in Supplemental Nutrition Assistance Program (SNAP)." State
Health Facts.
https://www.kff.org/state-health-policy-data/state-indicator/avg-monthly-participation/
The page is reissued about once a year (Wayback captures carry publication
dates of 2024-04-08 and 2025-07-22). The edition read was published
2026-07-01, with FNA's data as of June 18, 2026.

- *Gives:* FNA's count of persons by state as fiscal-year averages, shown as
  a table, a map or a trend chart; the edition read shows FY2025. Its
  persons leave out disaster supplements and replacements.
  `docs/site/design.md` names it among the existing trackers, none of which
  is county by month. The design names no KFF page; this is the State Health
  Facts indicator that fits its description.
- *Used:* `docs/site/design.md`.
