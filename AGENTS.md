# AGENTS.md

A county-by-month panel of SNAP participation from state-published data: the
pipeline that archives and parses each state's files, the panel reconciled
against FNA's state totals, and the page that serves it. Decisions recorded
below are settled unless Nathan reopens them. `CONTRIBUTING.md` is the same
ground for people; `docs/methods.md` and the state notes hold the facts about
each source.

## Commands

```bash
uv sync                       # creates .venv with the lockfile
uv run pytest -n 8            # full suite on eight processes, under a minute on the maintainer's machine; use fewer while other sessions are busy, and none (`uv run pytest`) for one file. Parser tests use committed fixtures
uv run snap-panel registry    # sources from docs/snap_county_data_inventory.csv
uv run snap-panel fetch fns   # archive the FNA page and files under data/raw/
uv run snap-panel parse fns   # -> data/interim/fns_state_monthly.parquet
uv run snap-panel fetch ny    # data.ny.gov caseload CSV + metadata
uv run snap-panel fetch census  # Census county codes for the crosswalk
uv run snap-panel fetch census-cities  # Census population estimates for cities and towns, by county, for the home page's finder; `site data` reads the newest copy
uv run snap-panel parse ny    # -> data/interim/ny.parquet
uv run snap-panel fetch sc && uv run snap-panel parse sc   # South Carolina monthly PDFs
uv run snap-panel fetch oh && uv run snap-panel parse oh   # Ohio PAMS caseload PDFs
uv run snap-panel fetch popest && uv run snap-panel parse popest   # Census county population, 2019-2025
uv run snap-panel parse fns-county   # FNS-388A bi-annual county file (already archived)
uv run snap-panel build       # reconcile vs FNA, write data/panel/panel.parquet
uv run snap-panel freshness [--markdown]   # each panel source's newest month beside when its next is due (inventory `lag_days`, docs/publication-lags.md); exits 3 when one is overdue; reads the built panel
uv run snap-panel fetch abawd # FNA ABAWD waiver status PDFs, letters, OBBBA memo, the 2025-10-03 termination letter and 2026-02-26 status update (Wayback captures)
uv run snap-panel parse abawd # docs/abawd/waiver_facts.yaml -> data/interim/abawd_waivers.parquet
uv run snap-panel fetch <st> && uv run snap-panel parse <st>   # fl il tn nj wi ms or pa co nc
uv run snap-panel fetch mo [--only dashboard|reports] [--all-months] && uv run snap-panel parse mo   # Missouri: the DSS dashboard (three Tableau sessions, the latest six months, stored whole and only when a figure changed) and the monthly report PDFs it replaced; parse reads the reports through May 2026 and the dashboard after, and refuses when a month both hold disagrees
uv run snap-panel fetch la [--wayback] && uv run snap-panel parse la   # Louisiana: LDH's program statistics PDFs (--wayback adds the Wayback Machine's one capture of the SFY 2026 closures report from before its July 2026 file); parse reads the newest LDH fetch, takes no row from the capture and prints the months the two date differently
uv run snap-panel fetch ia && uv run snap-panel parse ia   # Iowa: the data hub's metadata and its zip of one CSV, the zip stored only when the table inside has changed; parse reads October 2019 on
uv run snap-panel fetch al && uv run snap-panel parse al   # Alabama: the DHR Facts and Figures page, then each month's statistical report (Table 19)
uv run snap-panel fetch ma && uv run snap-panel parse ma   # Massachusetts: the DTA list page, stored only when its list of reports changed, then each month's caseload-by-ZIP-code workbook from January 2023; parse reads every archived month, the newest copy of each
uv run snap-panel fetch md && uv run snap-panel parse md   # Maryland: the DHS folder listing, then each fiscal year's report (the year in progress is reissued monthly under a new name); parse reads every archived edition, the newest copy of each month
uv run snap-panel fetch ct && uv run snap-panel parse ct   # Connecticut: the DSS town-by-month dataset on data.ct.gov, every program, stored gzipped and only when it changed; parse sums the 169 towns to the nine planning regions with the Census town file (`fetch census-ct`, once) and refuses unless that file, the boundary file and the population file name the same nine
uv run snap-panel fetch ks && uv run snap-panel parse ks   # Kansas: the DCF Reports & Policies page, stored only when its report links changed, then each state fiscal year's Caseload Detail Report from SFY2020 (overwritten in place as months are added); parse reads every archived edition, the newest copy of each month
uv run snap-panel fetch ga && uv run snap-panel parse ga   # Georgia: the DHS Power BI report's whole county table (households and dollars, no persons), stored only when it changed; no page (`site data` skips it by name)
uv run snap-panel import hi && uv run snap-panel parse hi   # Hawaii: the SNAP page, both BESSD media listings and the SNAP participation summaries they list from SFY 2020 (PDF, xls, xlsx), saved by hand into data/import/hi/; names the listed summaries not yet archived; parse reads every archived edition, the newest copy of each month
uv run snap-panel parse in    # Indiana: STATS Indiana's months, checked against every archived PDF, and applications from the PDFs; `fetch in` runs weekly
uv run snap-panel fetch in [--all-months] [--stats-only] [--wayback]  # Indiana: STATS Indiana's last 19 months and any not on file (--all-months from January 2023), each stored only when its table changed, then the county and statewide MMR PDFs (+ Wayback captures)
uv run snap-panel fetch mt && uv run snap-panel parse mt   # Montana: one whole Tableau session of the DPHHS dashboard (178 responses), replayed in order
uv run snap-panel fetch ky [--force]   # Kentucky: one Tableau session per CHFS dashboard view, gzipped, stored only when the dashboard changed (archive only, no parser)
uv run snap-panel fetch id   # Idaho: DHW's SNAP by County PDF, overwritten in place (archive only, no parser)
uv run snap-panel fetch ok   # Oklahoma: OKDHS's SFY 2026 SNAP county workbook (Table 3), re-saved in place, after checking the stats page still links it; a page it cannot read or a moved link stops the run after the workbook is archived (archive only, no parser)
uv run snap-panel fetch vt [--wayback] && uv run snap-panel parse vt   # Vermont: DCF's 3SquaresVT county PDF, overwritten in place, and the 10 past versions SharePoint keeps (+ Wayback captures); the month read from each page goes in the log's note; parse reads every archived copy, the newest copy of each month
uv run snap-panel fetch ut && uv run snap-panel parse ut   # Utah: the DWS workbook on Tableau Public (a zip holding a Hyper extract, every month since July 2012), stored only when the extract inside has changed; parse reads the newest copy with tableauhyperapi and prints the cells that differ from the copy before
uv run snap-panel fetch va [--wayback] && uv run snap-panel parse va   # Virginia: VDSS's monthly locality workbooks (three calendar years on the page; --wayback adds the old site's 2023 captures); parse reads every archived month, the newest copy of each
uv run snap-panel fetch tx [--wayback] && uv run snap-panel parse tx  # Texas dashboard CSV (+ Wayback workbooks); parse reads every archived month
uv run snap-panel import tx     # dashboard months exported by hand (the County_Table crosstab CSV, or County_SNAP CSV) into data/import/tx/
uv run snap-panel import az && uv run snap-panel parse az   # Arizona bulletins, downloaded by hand into data/import/az/ (46 archived); parse reads every import, the newest copy of each month
uv run snap-panel import mn && uv run snap-panel fetch mn && uv run snap-panel parse mn   # Minnesota: the saved landing page, then its workbooks
uv run snap-panel import mi && uv run snap-panel parse mi   # Michigan: the Green Book search listing (JSON) and the Green Books it names, saved by hand into data/import/mi/, each dated and addressed by the listing; names the listed Green Books not yet archived; parse reads every archived month, the newest copy of each
uv run snap-panel import me && uv run snap-panel parse me   # Maine: the Data & Reports page and the enrollment workbook it links, saved by hand into data/import/me/ (or a monthly report, for a month before the workbook's); parse reads the newest workbook from June 2024 and the monthly reports before it, and prints how the two differ where both hold a month
uv run snap-panel fetch sd && uv run snap-panel parse sd   # South Dakota: Wayback PDFs and one pull of the Power BI dashboard; parse compares them
uv run snap-panel fetch ca && uv run snap-panel parse ca   # California: CF 256 (participation), CF 296 (caseload movement), CF 18 (churn), the dashboard; parse prints the dashboard check
uv run python scripts/compare_pukelis.py PATH/TO/ICPSR_39331-V1.zip   # the panel against the Stata download of Pukelis's county-month file (ICPSR 39331, downloaded by hand; never committed) -> docs/validation/pukelis-comparison.md, agreement statistics only
uv run python scripts/compare_fns_county.py [st ...]   # each state's county counts against FNA's January and July county file (needs parse fns-county and build); prints the counties persistently more than 10 percent off; writes nothing
uv run snap-panel site geo [--state st ...]    # one TopoJSON of the units per panel state and a sidecar of the units off the map -> data/site/geo/, and on a full run the home page's national map (us.json, us-places.json); needs build (the Census boundary file it reads is already in the archive; `fetch census-cb` only refreshes it)
uv run snap-panel site data [--state st ...]   # (needs parse abawd for the waiver ends and parse fns-county for FNA's county counts) the page's JSON (docs/site/data.md): national, dictionary, states/<st>, units/<st>/<unit>, finder/, known-issues, notes, manifest -> data/site/, plus the downloads beside them, panel.parquet, panel-csv.zip (the same rows as one CSV per state) and fetch_log.jsonl, and html/ (the front page as HTML with no script, robots.txt and sitemap.xml, which the deploy serves at the root) (full build only); needs build, parse popest, and site geo for its map check
scripts/release.sh [--draft]   # a dated snapshot as a GitHub release: tag v<CITATION.cff version>, the downloads and data/site as assets, notes from the build; needs a clean main checkout built from HEAD (docs/BUILD.md, "Releases")
uv run snap-panel validate fns-county   # FNA's county file as printed: its sums by state against FNA's state file, and a search for rows that print one another's figures; run it when `parse fns-county` reads a new file, and look at each row it lists before naming it; needs parse fns; writes nothing
uv run snap-panel validate fns-vintages 2026-12-03 2026-12-22   # what FNA changed between two archived copies of its state file, by fetch date; writes nothing
uv run snap-panel validate double-read plan   # every parsed PDF page -> data/validate/double_read/manifest.jsonl and a cost estimate (free); docs/validation/double-read.md
```

Five sources are archived from files downloaded by hand (decided
2026-10-12, for Maine 2026-12-08, and for Michigan and Hawaii 2026-12-11).
Arizona's DES site puts a Cloudflare challenge on every PDF that headless
Chromium fails too; Minnesota's DHS site refuses most requests for its HTML
pages, though its workbooks download once a URL is known (reworded
2026-12-08); maine.gov refuses the project's agent. Michigan's and Hawaii's
sites serve the project, but their terms forbid automated access: Michigan's
policies, and Hawaii's statewide terms of use, which forbid access "through
any automated means (including … scripts …)" without a written agreement.
Michigan's fetch also reached michigan.gov only through the archiver's
browser-agent fallback. No code requests either state's pages or files. For
each, a person downloads in a browser into
`data/import/<source>/` (gitignored) and `snap-panel import <source>` moves
each file into `data/raw/` through the archiver, logged against the URL its
name implies with agent `import` and status 0; a name the source does not
recognize stops the import before anything moves. Arizona: the bulletins
themselves. Minnesota: the landing page saved as HTML, which `fetch mn` then
reads for the current workbook links (`fetch mn --url` takes the links by
hand when no page is on file). Maine: the Data & Reports page saved as HTML
and the enrollment workbook it links, which replaced the monthly reports in
December 2026; a report is still taken, by a copy of the page that links it. Michigan: the Green Book search listing
saved as JSON, required in every import, which gives each Green Book its
month and its address with the `?rev=` hash a browser's save drops, and the
index page when its search component changes. Hawaii: the SNAP page and both
media listings, required in every import and saved before the summaries,
which give each summary its address and posting date; a name several
uploads share stops the import until the file is saved under its archived
name. For Michigan and Hawaii, a save whose bytes are another address's
archived copy stops the import unless `--same-bytes` admits it, which the
log line's `note` records. `fetch/importer.py` is the mechanism.

A weekly job on the maintainer's machine (Mondays 07:00) runs `fetch` for
Indiana, Texas, Kentucky, Idaho, Oklahoma and Virginia. When one of them publishes
something new it commits the files to the archive repository's `main` directly
(append-only, nothing to review but the pointer) and opens a
`scheduled-fetch/<date>` PR here that moves `data/raw` to that commit; a
failure opens or comments on a "Scheduled fetch failing" issue.
The job is moving to GitHub Actions (issue #7). First comes a shadow run: the
`shadow-fetch` workflow, started by hand with no schedule, makes every fetch in
`scripts/shadow-fetch-sources.txt` on a GitHub-hosted runner, into a clone of
the archive that is thrown away, and measures the build there. The same fetches
run on the Mac at the same time, and `scripts/shadow_fetch.py compare` sets the
two side by side. Tennessee and South Carolina refuse a runner's address, and
are fetched by hand from 2026-12-13.
The job itself is the `scheduled-fetch` workflow and `scripts/hosted_fetch.py`
(`docs/hosted-fetch.md`): started by hand, a dry run unless told otherwise, with
no schedule until the handover. Its list, `scripts/scheduled-fetch-sources.txt`,
holds the weekly job's six and 24 more, each fetched once on a runner by a shadow
run before it joined. The machine that fetches holds no credential; a
separate job checks what it stored and pushes it.
`snap-panel freshness` says which sources have fallen behind, from the panel
built from main; the hosted job runs it on a panel built from what it fetched.

`scripts/refresh-site-data.sh` keeps the main checkout's `data/panel/` and
`data/site/` built from its HEAD, run in the background by the post-merge
hook after a pull on `main` (`scripts/git-hooks/install.sh`; the hook does
nothing in other worktrees or on other branches). It builds in a worktree
inside the checkout (`<checkout>/.claude/worktrees/site-build`) and swaps the results in by rename;
`data/site/built-from.json` names the commit. Logs:
`~/Library/Logs/snap-county-panel/site-refresh-<date>.log` on macOS, and
under `~/.local/state/snap-county-panel/` elsewhere.

The same installer adds a pre-push hook that refuses, on a push to this
repository, any branch from the private histories it was started from, one
of which held North Carolina's record-level workbook. Work made in one of
those histories is cherry-picked onto `origin/main`, never pushed here.

Rebuild from a clean clone (`git clone --recurse-submodules`, or `git
submodule update --init` to fill `data/raw/`): `parse fns`, `parse <st>`
for each panel state, `parse popest`, `parse fns-county`, `parse abawd`,
`build`, then `site geo` and `site data` (`docs/BUILD.md` has the list;
`site data` refuses without the waiver table or FNA's county file). Nothing under `data/interim`, `data/panel` or
`data/site` is committed.

The public page is designed in `docs/site/design.md`: a home page that finds a place and says which states, places and months the
panel has (rebuilt 2026-12-22); a page for each of
34 of the panel's 35 states (Georgia, households only, has none yet), for
each of their counties, regions and offices, and for Louisiana's,
California's and North Carolina's applications and closures; and a notes page, `/notes/`, with one address
per state (`/notes/<st>/`), the one full account of every caveat. Its data
is built (`site geo`, `site data`) and so is the page, a static site under
`site/` (plain HTML, CSS and ES modules, Plot and D3 pinned from jsDelivr)
that prints the JSON's sentences as given. The post-merge hook keeps
`data/site/` built from main (above); run `python3 scripts/serve.py`, which
serves a checkout as the deploy does, and open `http://127.0.0.1:8765/` to
read it. Each page has a path (`/state/oh/`, decided 2026-12-18), and
`site data` writes every page but the report form as HTML that needs no
script, from 2026-12-18 for the home, state and notes pages and from
2026-12-21 for each county's or office's page and each state's applications
and closures.

## Decisions (2026-10-02)

- Python 3.12+, uv, src layout. polars + pyarrow for frames, DuckDB for
  ad-hoc queries, pdfplumber for state PDFs, httpx for fetching, pytest.
- Parquet under `data/interim/` and `data/panel/`, both gitignored and
  rebuilt from raw. `data/raw/` is the archive, because state sites move:
  committed from 2026-10-02 in the private history this repository was
  started from (663 MB by 2026-10-13), and since
  2026-10-29 its own repository, mounted here as a git submodule so a
  clone of the code is small and the archive keeps its own append-only
  history. That repository is `nathancrtr/snap-county-panel-sources`, its
  history filtered in December 2026 from `nathancrtr/snap-county-panel-archive`,
  which stays private and holds files the panel does not read. A commit on
  `main` pins the archive commit it was built against; a pin made before
  the move names a commit of the private repository, and the archive's
  `history/commit-map-2026-12.txt` gives its commit in the public one. The archive's files and the one
  record-level North Carolina workbook are in no commit here.
- An inventory row is `verified=false` until someone opens the source.

## Conventions

- `docs/snap_county_data_inventory.csv` is the sources registry. `source_id`
  is the key every raw file, log line and panel row carries. Add a row before
  fetching a new source. `registry.py` is strict: unknown columns, statuses or
  duplicate ids raise. A source with a parser carries `lag_days`, the days
  after a month ends by which it usually publishes that month, with its
  evidence in `docs/publication-lags.md` (decided 2026-12-12). A dashboard with no file and no working export is not
  held below `confirmed` for lacking a file once code reaches its series
  through the requests the dashboard itself makes, as South Dakota's Power BI
  queries and Montana's and Kentucky's Tableau sessions do (decided
  2026-12-08). Kentucky's status is `confirmed_no_pre_period`, as Oregon's
  is, because its series holds no month as early as the July 2025 baseline.
- The dataset's name is "SNAP County Panel", in title case wherever it is written (decided
  2026-12-13, after a naming review in the store, `records/naming-2026-12-13/`). Its first
  reference in public text says what it is: "the SNAP County Panel, a monthly dataset of
  substate SNAP participation" (decided 2026-12-17, with the citation's title, "SNAP County
  Panel: A Monthly Dataset of Substate SNAP Participation"). The repositories, the package and the CLI keep their
  slugs (`snap-county-panel`, `snap_panel`, `snap-panel`).
- The federal agency is the FNA, USDA's Food and Nutrition Administration,
  the Food and Nutrition Service until June 1, 2026 (decided 2026-10-28).
  Prose, the page and the dictionary say FNA; identifiers (`fns`, the `fns_`
  flags, `fns_state_monthly`), form names (FNS-388, FNS-388A) and quotations
  keep FNS. North Carolina's own "FNS" is the state program.
- `data/raw/` holds pipeline inputs only (decided 2026-10-23). A page or
  file the pipeline never reads does not go there. A record that dates a
  pipeline input and exists nowhere else may be archived beside it: Utah's
  Tableau Public workbook record, which holds the workbook's publication
  date (decided 2026-12-04). An earlier edition of a file a parser reads,
  which the source no longer serves, may be archived from the Wayback
  Machine when the parser compares it with the file it reads: Louisiana's
  SFY 2026 closures report as LDH published it in December 2025, which
  `parse la` sets beside the current file and takes no row from (decided
  2026-12-08). A published file that
  carries record-level data is redacted at fetch time before it is stored
  (North Carolina's July 2025 weekly workbook, `fetch/nc.py` `REDACT`;
  decided 2026-10-28): the log line's `note` names the dropped sheets, and
  the redaction is deterministic so a refetch dedupes. The file as served is
  kept off git.
- Kentucky's dashboard captures, Idaho's county PDF and Oklahoma's SFY 2026
  county workbook are archived with no parser today. All three sites
  overwrite what they publish. Oklahoma's file is annual, but it keeps the
  monthly county counts behind its averages, and no other archive holds it
  (decided 2026-12-08). Kentucky's parser is issue #18.
- Raw files go through `fetch/archive.py` only. Layout is
  `data/raw/<source_id>/<fetch-date>/<file>` plus the append-only
  `data/raw/fetch_log.jsonl` (url, sha256, headers, agent). Vintages are never
  overwritten. The dedupe is per URL: a refetch whose bytes equal the newest
  stored copy of the same source and URL is logged with `stored: false` and
  `same_as`, not stored again; the same bytes served at two URLs are stored
  once per URL, each a provenance fact of its own (28 such pairs as of
  2026-11-03, most of them Virginia's workbooks at their old and new
  addresses; decided 2026-11-03). A file whose bytes change on every
  request compares its content instead and is not stored when that is
  unchanged: Kentucky's captures, Utah's workbook, Iowa's, Georgia's and STATS Indiana's
  tables, and Kansas's and Massachusetts's pages, which are stored only when
  the reports they link change. Idaho's page, which changes between most weekly
  runs, is stored only when its link to the county PDF changes. From 2026-12-22 the
  same holds, through `archive_page`, for the pages of Alabama, California,
  Colorado, Florida, Indiana, Louisiana, Maryland, Mississippi, New Jersey, Ohio,
  Virginia and Wisconsin (the links the fetcher follows, every other document
  linked and the dates printed), of Oregon (its words too) and of FNA (its "Page
  updated" date too), and South Dakota's and Missouri's dashboard pulls are stored, whole, only when a
  figure in them changed (Missouri's without the Mapbox key Tableau sends, `fetch/mo_dashboard.py` `redact`,
  and without Table 8 when it has a row whose name is not known or a bare number that may identify a case; `docs/sources/mo.md`, section 8). Connecticut, New York and Pennsylvania store their
  datasets' metadata only beside a new copy of the data. A new fetcher that reads
  a page for its links stores it with `archive_page`.
- A source's CLI commands live in `snap_panel/commands/<source>.py`, which
  registers its own `fetch` and `parse` subcommands. Do not edit `cli.py`
  to add a source.
- A package installed beside this one can add command groups through the
  `snap_panel.commands` entry point and `validate` subcommands through
  `snap_panel.validate`; `cli.py` loads whatever is installed.
- One parser module per source under `parse/`. Each has a fixture test built
  from one archived raw file (`tests/fixtures/<source>/`, with a `.json`
  sidecar naming the archive path and hashes) that asserts values read by
  eye, not values the parser produced. `tests/test_parse_commands.py` also runs
  every `parse <source>` on its fixtures; a source whose fixtures do not parse
  together as one archive says in its `PREPARE` which to use.
- A full build of the real site takes 15 seconds or more, so the tests share one
  (`tests/conftest.py`): a test of what the real build says takes `real_site` (the JSON) or
  `real_build` (the files written and what was printed) and changes neither. A test of how
  `site data` behaves builds the synthetic panel (`tests/test_site_data.py` `_link_build`),
  which CI, with no built panel, runs too. `conftest.py` also keeps the text pdfplumber reads
  from each PDF for the length of a run; the parsers themselves are never cached.
- Parsers refuse rather than guess: an unknown block name, moved header or
  non-integer count raises `ParseError` with the sheet named.
- A parse command reads the files its latest fetch date logged, and refuses
  that vintage when it logged fewer distinct URLs than the fetch before it
  (`commands/_util.py` `files_in_vintage`; `--allow-fewer` admits a source
  that dropped files on purpose), because a fetch that stops partway leaves
  a shorter list and nothing else says so (decided 2026-11-03). The rule
  holds for the sources that read one fetch's files (Alabama, Colorado,
  Illinois, Louisiana, Minnesota, Missouri, Mississippi, North
  Carolina, New Jersey, Ohio, South Carolina, Tennessee, Wisconsin, and FNA's
  latest-month workbooks), and the comparison is with the largest earlier
  fetch. A source whose files each hold different months (Arizona,
  California, Hawaii, Kansas, Maine, Maryland, Massachusetts, Michigan,
  Texas, Virginia, Vermont) is read from the whole archive, the newest copy of
  each month; Michigan's and Maine's parses refuse a month missing between the
  first and last, since their listings have none. Maine's reads its newest
  enrollment workbook from June 2024, and refuses one that lacks a month an
  earlier copy holds; before that it reads each month's report, the file the
  newest archived page that lists the reports links.
  Indiana's persons, households and dollars come from STATS Indiana, the
  newest copy of each month from January 2023, and its parse refuses a
  missing month and any figure in the state's own PDFs that differs (decided
  2026-12-24; `docs/sources/in.md`, *In brief*). Its applications are read from
  every archived PDF, and each county-month
  comes from the most direct report that prints it, the month's own report
  first, then a later report's prior-month column, then its year-ago
  column, and among equals the earliest fetch of those bytes, since
  identical files are read once (`parse/in_.py` `select_rows`). `parse in`
  prints each application count that two reports print differently. A source of one
  file or one pull (Connecticut, Florida, Georgia, Iowa, Montana, New
  York, Oregon, Pennsylvania) reads its newest copy. None of these
  twenty calls `files_in_vintage`, so none runs the short-fetch check.
  Georgia's capture is five files (the page, the report
  definition, the schema, the card and the table), and its parse reads the
  newest logged table response without the check; that is accepted because
  a capture stores its table last, so a table on file means its capture is
  whole (decided 2026-12-08).
  South Dakota reads its newest dashboard pull and every archived PDF. Missouri's
  report PDFs are under the short-fetch check, and its dashboard's months are
  read from every archived pull, the newest copy of each. Utah
  reads its newest workbook and refuses, unless `--allow-fewer`, one that
  lacks a month the workbook before it holds. Louisiana's latest fetch is
  its latest from LDH; the capture's log line is passed over. The
  `vintage` a row carries is the date naming its archived copy's directory,
  not the date of a later refetch that found the same bytes.
- `source_defect` is for a figure shown to be wrong, which is null. A figure
  that other published figures contradict, with nothing published to say what
  the right one is, is kept as printed with `doubtful_value`; the parser names
  a printed figure for each such month and stops when the source prints another. Where the figures are
  in doubt in every month, the parser names the rows and tests them each month against the source's own
  figures instead (Louisiana's three parishes, `parse/la.py` `SHORT_PARISHES`). A doubtful
  figure's changes still print, since it is not in `periods.BAD_END_FLAGS` (decided 2026-12-22).
- Missing or suppressed cells are null with a flag, never zero. Fix July 2025
  as the baseline in code; other baselines are sensitivity only.
- The panel window is each source's own; no one window covers every state
  (decided 2026-12-08). A source starts at the first-month constant its
  parser or fetcher sets, where one does, and otherwise at the first month
  its source holds. Georgia, Hawaii, Iowa and Kansas start in October 2019,
  the first month of FNA's series. Massachusetts and Utah, whose sources
  reach further back, start in January 2023, as most sources do. New York,
  Montana and South Dakota start at the first month their sources hold, and
  so do Mississippi (December 2024) and Oregon (August 2025); Vermont starts
  at the first month its archived copies hold (April 2023). Four fetchers
  set a start later than the first month their source offers: Colorado's
  (January 2024), Louisiana's (July 2024; `docs/sources/la.md`, section 9),
  Ohio's (January 2025) and South Carolina's (January 2025). California's
  constant (May 2024) is where its CF 256 counts start, persons and
  households among them, and its earliest CF 296 counts start in July 2020;
  North Carolina's persons start in January 2023 and its ABAWD counts in
  January 2021.
- No state series reaches `data/panel/` without reconciling against the FNA
  state totals in `fns_state_monthly`.
- Reconciliation tolerance is 2% (decided 2026-10-02). It flags `fns_gap`,
  never rejects. `fns_missing` marks months the state has reported and FNA's
  files do not hold: months FNA has not yet published, and months before its
  series begins in October 2019.
- Persons and households are the reconciliation gate, and benefit dollars
  are a diagnostic. The dollars ratio never sets `fns_gap`, and it sets
  `fns_benefits_diverge` outside 0.95 to 1.60 (decided 2026-10-12). Reworded
  2026-12-04: that most states publish gross issuance and that FNA's "Cost"
  is net of returns and expungements and leaves out some replacements is the
  reading the evidence best supports (`docs/notes/ny-benefits-gap.md`, from
  New York); neither FNA nor most states document it. As of 2026-12-04, 21
  of the 27 states with dollars have a median ratio of 1.001 to 1.022, and
  six run below FNA (Georgia, Michigan, Montana, Ohio, Tennessee and Texas,
  medians 0.978 to 0.996). Maine, added 2026-12-22, is the 28th and the
  highest, at 1.041. The guard reads the state's sum, so a missing
  unit trips it only when the sum falls below 0.95 of FNA's figure. The
  share of the state's dollars that takes depends on where the state runs:
  about 5 to 7 percent in the 21 states a little above FNA, about 3 percent
  in Texas, Georgia and Michigan, about 4.5 percent in Montana and
  Tennessee, and about 9 percent in Maine; Ohio's guard reads its printed statewide figure, which a
  missing county does not move. A doubled unit trips it only above about 54 to 64 percent.
  Florida's July 2023, an FNA-side spike (ratio 1.88), trips it, and that is
  the flag telling the truth. So does Indiana's April 2023 (2.153), where FNA
  prints less than half the state's figure. Ohio's October and November 2025 (0.088
  and 1.857), when the funding lapse moved a month's issuance into the next,
  trip it from Ohio's statewide row.
- A month some of whose units the source does not cover is `partial_month` on
  every one of its unit rows, set by the parser, which knows its geography.
  Reconciliation sums what is there and flags the month `fns_partial` instead
  of comparing it, as it does a month in which every unit is null; `fns_gap`
  always means a disagreement. Absent units get a
  null `not_reported` row so the county-month grid is complete. Indiana was
  the first source to use it, and does now for applications alone. In California's participation report (CF 256,
  `parse/ca.py`), a county row nulled as a copied row carries `partial_month`
  on that row and the Statewide row only, so the state's month is not summed,
  compared or drawn and the other counties keep their month (decided
  2026-12-08). A CF 256 row whose dollars alone are misprinted carries it the
  same way, on those dollars only (decided 2026-12-22). Louisiana's February
  2026 benefit dollars, misprinted for 27 parishes and Other, carry it on those
  rows only: the printed STATE TOTALS is right and is kept (decided 2026-12-22).
- `series_break` is an event: a parser puts it on the first month of a new
  series, where the count stops being comparable with the months before (a
  change of definition or form, or a shift the source does not explain).
  The panel adds the period (`panel.SERIES_BREAKS`, Alabama and Illinois; `panel.MEASURE_BREAKS`, four of California's measures, Maine's households, Tennessee's persons and households, and Missouri's expedited applications): `before_series_break` or `after_series_break` on
  every row on the far side of the break from the July 2025 baseline, which
  is what a consumer selects on. Illinois breaks in July 2025 (its earlier
  months are kept, flagged, and excluded from the headline comparison).
  Alabama breaks in May 2026, when 21,627 households left its AESAP row,
  every county's households rose and the state's total fell 4.3 percent,
  its largest one-month fall, none of it explained by the report. The break
  is by source, so the state's sum carries the period flag too, and the
  page prints no change from July 2025 for Alabama after April 2026
  (decided 2026-12-02; `docs/sources/al.md`, *In brief*). A series that
  merely starts after the baseline (Oregon, August 2025) has no break and no
  flag (decided 2026-10-12). Neither does a source that changes agency or
  format while its count stays the same (decided 2026-12-01 for Louisiana's
  October 2025 and Texas's September 2025; `docs/sources/la.md`, section 11;
  `docs/sources/tx.md`). A new form puts the break only on the measures
  whose count steps with it and stays. California's CF 296 of July 2025
  breaks four measures (applications handled under expedited service, those
  found not entitled to it, recertifications found ineligible and overdue
  recertifications) and not its caseload or its other recertification
  counts (decided 2026-12-08; `docs/sources/ca.md`, *Flags and refusals*).
  Their rows before July 2025 carry `before_series_break`, and no other
  California row does. The applications and closures page draws none of them; its CF 296 panels start in July 2025
  because Alameda did not report before then.
  Maine's households break in June 2024, where the state's workbook replaces its
  monthly report: some 780 leave Cumberland, Androscoggin, and York Counties, most
  of them for the row that names no county. Its persons differ between the two by
  0.6 percent that month, no county by 2, and do not break (decided 2026-12-23; `docs/sources/me.md`, *In brief*).
  Tennessee's persons and households break in March 2025: the state's counts of both fall 7.4
  percent, with a fall in each of the 95 counties (3.2 to 11.6 percent on persons, 4.5 to 9.5 on
  households), while benefit dollars do not move, and the report gives no reason. Its dollars
  do not break (decided 2026-12-24; `docs/sources/tn.md`, *In brief*).
  Missouri's `applications_expedited` breaks in November 2024 (`panel.MEASURE_BREAKS`), when it falls from 14,405 to 9,114 with no reason published; its other measures do not (decided 2026-12-24; `docs/sources/mo.md`, *In brief*).
  Run `scripts/check_series_continuity.py` before
  flagging a new break. It finds a shift that differs from unit to unit; a
  shift the same in every unit shows only in the ratio to FNA.
- A panel state's reconciliation against FNA, its named source defects and
  the decisions about its source open its note, `docs/sources/<st>.md`,
  under *In brief*. `docs/methods.md`, *State by state*, is the reader's
  summary, with figures from the panel. Update both when a state's
  comparison with FNA changes.
- `docs/sources/<st>.md` holds the verified source facts and a parser brief
  for each state checked. Read it before writing a parser.
- FNA's own revision status travels with its rows: `parse fns` reads the
  "Preliminary" and "Initial" column headers of the three latest-month
  workbooks archived with the zip and flags those months `fns_preliminary`
  and `fns_initial` (decided 2026-10-23). The fiscal-year workbooks carry no
  such mark. A consumer treats the flagged months as the ones FNA will
  revise; the panel's reconciliation does not exclude them. A cell FNA
  prints wrong is named with its printed value in `DEFECT_CELLS` and is null
  with `source_defect`; a named cell printing anything else stops the parse
  (decided 2026-11-04). The one so far is North Dakota's October 2025
  persons and households (persons 7,130 beside 57,171 and 54,616 on either
  side, households 3,273 beside 28,590 and 27,446, with normal benefits), so the national path, which sums all 51, has
  no October 2025 point. A state-month whose persons and households both
  equal another month's of the same state is FNA printing that month again;
  the ten in the file of 2026-12-22 (`KNOWN_REPEATS`) are kept as printed,
  with no flag (decided 2026-12-04). `parse fns` lists them and names a new
  repeat, or a known one no longer printed, without refusing. One FNA has
  corrected (Virginia's January 2026) moves to `CORRECTED_REPEATS`.
- FNA's bi-annual county file prints some rows with another county's values
  (Arizona July 2025 among them); `parse/fns_county_biannual.py`
  `RELABELED_ROWS` names the 56 and nulls them with `source_defect`. `DEFECT_CELLS`
  nulls the other cells shown to be wrong, by measure: counts cut short, a total
  missing a part, and another row's figure in some measures only (decided
  2026-12-23, issue #3). A figure is named there when the state's own count or a
  pattern of the rows shows it wrong; one that is only odd is kept, and so is a
  month FNA prints again (Hawaii's July 2025 rows are its July 2024 counts).
- A parser may emit the state's own statewide row as `<source_id>:state`
  with `county_fips` null and the flag `state_total`. It exists so the
  county sum can be checked against the state's figure, and reconciliation
  leaves it out of the sum. For a measure the state has no unit row for in
  any month, reconciliation compares the statewide row with FNA in place
  of the sum (decided 2026-12-04; Ohio's benefit dollars).
- A measure the source does not print, built by the parser from ones it
  does (Missouri's and Oregon's `persons_adults`, Oregon's
  `persons_children`), carries `derived`; the parser's docstring gives the
  formula. So do Massachusetts's Bristol and Norfolk Counties, because the parser counts
  Foxborough and Wrentham in Norfolk where every workbook lists them under Bristol
  (`parse/ma.py` `MOVED_TOWNS`, which stops the parse if the workbook lists them otherwise;
  decided 2026-12-24; `docs/sources/ma.md`, *In brief*). So does a combined unit the parser keeps whole after the source
  splits it: Ohio prints Defiance and Paulding as two rows from September
  2026, after the two counties' agencies separated on July 1, 2026, and the
  panel adds them back into `oh:def_paulding`, without emitting the two
  counties as units (decided 2026-12-03, confirmed 2026-12-08;
  `docs/sources/oh.md`, section 3).
- A district that spans counties (New York City) has `county_fips` null and
  its members listed in the crosswalk module. Do not allocate it across
  counties in the panel; that is an analysis choice.
- The double read (`docs/validation/double-read.md`) has a language model
  read the candidate pages of the PDFs the parsers use (fifteen of the sixteen states with county counts in PDFs, all but Maine,
  2026-12-22, when Indiana's counts were still read from them; issue #42 holds the pages it could not compare), without seeing
  their output, and counts county-month agreement with the parsers. It is a measurement of
  the parsers, not a second source: the parser's value is the panel's, a
  disagreement is never a parser defect until a person has opened the page,
  and fixes go into the parser with a fixture. Its output under
  `data/validate/` is committed as evidence. `submit` and `adjudicate submit`
  bill the API and refuse without `--confirm`.
- `docs/literature.md` lists the prior work the dataset's documents cite:
  one entry per work, with a key (`pukelis2025`), what the work gives the
  dataset and where the repo uses it. Documents and code cite a work by its
  key in backticks, and `tests/test_literature.py` fails on a listed key
  cited nowhere and on a key cited but not listed (a key without a year only
  when the test names it or it is written beside `docs/literature.md`). It
  cannot see a citation that gives no key. A work not yet listed gets an
  entry in the same PR that cites it, written from a fetched record, never
  from memory. A publication a state's note examines as data for that state
  (KIDS COUNT's tables) stays in the note and is not listed (decided
  2026-12-08).
- `CHANGELOG.md` gets a line under **Unreleased** in any PR that changes what a
  reader gets (a state or unit, a published number, a flag, a column or file,
  the page); the weekly fetch's new months do not. A release PR renames the
  heading to the version, and `scripts/release.sh` refuses a version without one.
- Deferred work is recorded at the moment it is deferred, by the first of
  these that fits (decided 2026-12-02). Fix it in the same PR when it is
  small and comes from that PR's own change. Otherwise add an item or a
  comment to an open issue on the same subject. Otherwise file a new issue,
  labeled `triage`. Search the open issues before filing. An agent working
  for another agent reports what it would file to that agent and files
  nothing. A PR's description lists the issues it opened and the issues it
  closes, and one that opens more than it closes says why. The tracker
  should shrink over a run of PRs; Nathan decides what stays open.
- Never add AI co-authorship trailers to commits or PRs.

## Public pages

The browsing site follows `docs/site/design.md`: who it is for, what each page does, and the rules
every page keeps. Read it before changing a page. It is kept short on purpose (cut from 19,000 words on
2026-12-22): edit a rule in place when a decision changes it, add no dated section, and leave the
history to git. `docs/site/data.md` describes the files the pages read.
