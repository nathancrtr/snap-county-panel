# The files the site reads

`snap-panel site data` and `snap-panel site geo` write static JSON to `data/site/`, and the pages read
nothing else. Python owns every number and sentence, and the pages compute only where things are drawn.
This file says what each output is for and the rules that hold across them. The code has the detail:
`src/snap_panel/site/data.py` for the series, `pages.py` for what the pages say, `mechanism.py` for
applications and closures, `finder.py` for the finder, `front.py` for the HTML, and `us_map.py` and
`geo.py` for the maps. `dictionary.json` defines the panel's columns, flags and measures, and the series
fields that are not panel columns.

The inputs are the built panel and its reconciliation tables, the interim tables' names, the waiver
table, the Census population, the fetch log, and the hand-written files beside this one:
`state-notes.yaml`, `known-issues.yaml` and `finder.yaml`, which explain their own fields, and
`source-example.json`, which `scripts/source_example.py` writes.

## Rules that hold in every file

- **Where numbers come from.** Every number is a value from the panel, a difference or ratio of two, or a
  share or rate whose formula `dictionary.json` gives. The one exception is North Carolina's timeliness,
  read from `nc_mechanism`.
- **Changes.** Every change in every file comes from `pages.change_or_reason`. Where one cannot be given it is
  null, and a reason in words is beside it. `dictionary.json` says where the reason is for a copy that
  carries none. The rows of a state's table carry none either: `screen.table.note` says what
  a dash in it means.
- **Segments.** A count that shifts starts a new segment, and a change is from the base of its own segment.
  The headline is about the segment that holds the latest month. `baseline_is_2025_07` is false for a state
  whose latest segment does not start at July 2025.
- **A state's flags stay with the state.** The panel stamps `fns_gap` and `fns_partial` on every row of a
  state's month. They are dropped from the counties' files and kept in the state's series.
- **A state's month carries its rows' flags, with one exception.** `unexplained_spike` on one row alone, in a
  state of several rows, stays with that row (`pages.ONE_ROWS_OWN`): the state's month is no one-month event,
  its changes are given, and its month table keeps the row's note in `notes_csv` only. The row's own file
  and the state's notes say it. Two rows or more make the state's month an event.
- **Names.** Every `county_fips` has a `county_name` beside it, and every list of codes has a list of names.
  A row's name is the source's, put in title case where the source prints capitals (`words.page_name`,
  `words.DISPLAY_NAMES`). The Parquet has ids and no names.
- **Same inputs, same bytes.** Keys are sorted, floats have six places, and nothing carries a timestamp.
  `tests/test_site_data.py` rebuilds one state and compares it byte for byte, then changes one cell and checks
  that only the numbers it feeds move.
- **A build of some states** (`--state`) replaces those states' files, and rewrites `national.json` and
  `dictionary.json`. Files marked *full build* below
  are written only when every state is.

## The files

- **`national.json`**: FNA's national count by month and the 51 states' FNA series. Its `home` block is the
  home page: the opening, the map's key, the table of states with the runs of months each holds
  (`coverage`), the states with a total only, the pictured report, and *Get the data*. `home.states` lists
  all 51, each with its latest count and its difference from FNA's, which the notes index prints.
- **`states/<st>.json`**: per measure, the state's sum by month beside FNA's, with flags, segments and
  whether each month is usable; a record for each county, office or region; `combined`, the shapes that two
  rows share; `mechanism`, the rows of the applications and closures panels, each with the `archive_paths` it was read from; and the `page` and `flows`
  blocks below.
- **`units/<st>/<code>.json`**: one row's months for the page's measures, each with its flags, the archived
  file it was read from and that file's hash; `paths`, its change beside the state's and the country's; and
  its own `page` block. The code is the id after the colon, so `il:053` is `units/il/053.json`.
- **`notes.json`** (*full build*): the notes pages. The general notes, the glossary, the index, and a section
  for each state whose `parts` give the order they are printed in. A section's `disclaimer`, where the state
  asks for one (Missouri only), is the sentence that introduces it (`says`) and the state's words (`text`).
- **`finder/`** (*full build*): `index.json` has every name the finder knows and what the
  home page's map says over each state, with the page a click opens (`map`), and `<state FIPS>.json` the
  answers for that state, so a reader loads one state's. An answer has its sentence, the figures to set in
  bold, one qualification at most, its source, the day and path of the file, its page's address (`href`)
  and the words of the button to it (`link`), and its outline on the map, which a row counted apart from any place has none of.
- **`dictionary.json`**: a definition of every column, flag and measure. The build stops at a flag or measure
  with none.
- **`manifest.json`** (*full build*): the name of every JSON file the build wrote; the downloads, each with
  its size and hash; what the build read (the panel's hash,
  the date of each source's archived copy, or how many dates and the first and last where its rows
  carry several, FNA's as-of date); the citation and license; the states left out and
  why; and `links`, below.
- **`known-issues.json`** (*full build*): read by no page since 2026-12-03.
- **`html/`** (*full build*): every page but the report form as HTML, with `robots.txt` and `sitemap.xml`. The
  sitemap dates a page by the newest archived file behind it, or by `PAGES_CHANGED` in `site/front.py`
  where that is later. Change that day by hand when the pages' layout or wording changes.
- **`panel.parquet`, `panel-csv.zip`, `fetch_log.jsonl`** (*full build*): the downloads. The Parquet is the one
  the JSON was built from.
- **`geo/<st>.topojson`** (`site geo`): the state's counties, offices and regions from the Census's
  1:500,000 boundary file, with several counties merged where one row covers them. A file beside it names the
  rows left off the map. `site data` stops if a place is on neither.
- **`geo/us.json` and `geo/us-places.json`** (a full `site geo`): the home page's map as ready-made paths.

## The page blocks

A state's `page` and a county's have the same shape. `opens_on` names the measure the page opens on, and
`by_measure` holds one block for each. Nothing in them assumes people: the share of residents exists for
people alone and is null elsewhere.

At the top level, a state's `page` also has:

- `measures`, with the clause printed where a source leaves open who is an adult or a child;
- `row_words`, the state's words for its rows (`one`, `many`), and `places_text`, such as "100 counties";
- `rows`, each with its full `name`, its `list_name`, whether it is a place, its label if it is not one
  county, and the other rows that share its county;
- `files`, the archived files the page links, each with the day it was fetched, or the day the Wayback
  Machine captured it; `fna_files` is the same for FNA's;
- `source_sentence`, `subtitle` and `row_source`, the ways the source is named;
- `tab_title`, the title in a browser's tab and in a search result, before the site's name. Every page's
  block has one, the home page's, the notes' and the applications' too.

Each measure's block in a state's file has:

- `headline`: the month, the count, `changes` (each with both months, or a `reason` and its `reason_kind`),
  the share, and the state's own statewide figure where it prints one, with how far the sum is from it;
- `comparison`: the sentence about FNA's count, the hand-written one (`short`), and the figures in both;
- `agreement`: whether the counts match in every month the chart draws, or how closely;
- `break_month` and `break_sentence`, where the count shifted;
- `chart`: its title, months, rules and labels, a `note` on the months it does not
  draw, and `fna_note`, said where FNA's points are drawn and some are a first release;
- `months`: newest first, both counts, the difference, the notes in words, and the files as indexes into
  `files`. `notes_csv` keeps the notes the page leaves out. `months_note` says once what is true of every
  month. `files_once` names the files where every month was read from the same ones;
- `rows`: each row's count, changes and share at the headline month.

A county's file has `count_sentence`, `answer`, that sentence and the qualifications the finder chooses
from, and `index`, the row and its state from 100, in place of `comparison` and `rows`. Its month table covers every
measure at once, so it reads the notes at `page.month_notes`. Its `months_note` ends with the row's own standing
sentence where `state-notes.yaml` gives it one under `row_notes` (Massachusetts's Bristol and Norfolk Counties, which
say that the two towns the state's report lists under Bristol are counted in Norfolk); the build refuses an entry for
a row the state does not have, one over 30 words, and one that prints a figure.

### `screen`: what the pages say around their figures

`page.screen`, in a state's file and a county's, holds what the pages approved on 2026-12-22 print above and
below their chart and table of months (`site/screens.py`). A sentence that has figures to set in bold is `{text,
strong}`, where `strong` lists them as they stand in the text.

A county's has:

- `text` and `strong`, the count's sentence, and `qualification`, at most one: a figure in doubt, or else
  whom the count leaves out;
- one of `changes` (a sentence, where a place has one change), `changes_table` (where it has two, July 2025
  first, with a `note` where the state's own change cannot be given) and `no_change` (why there is none); and
  `why_july`, where a change from July 2025 is given;
- `source`, and `archived`, the day the headline's file was archived, its path, `name` and `sha256`;
- `map`, the words of the small map: its `label` for a screen reader, `off`, said where the row is no place
  and so is not on it, and `all`, the link to the state's places;
- `facts`, the page's facts less the ones the line under its name gives;
- `check`, how the count was checked: `columns` and `rows` where there are two figures to compare, and
  otherwise a `sentence`; `note`, what is known of a difference, or why FNA's county count is not there;
  `short`, the state's sentence on how closely it matches FNA; and `about_fna`, the small print;
- `includes`, what the first view leaves out: whom the count omits where a doubt took that place, and what
  is true of every month (the county's `months_note`, its `row_notes` sentence included).

A state's has the same `text`, `changes`, `no_change`, `why_july`, `source` and `archived`, with all of the
month's `files`, and:

- `map`: `steps`, each with its key `label`, how many places it holds (`count`, and `text` in the state's
  word for them) and the sentence the table shows when it is chosen (`showing`); `step_of`, each place's
  step by id; `unshaded`, why some have none; and `shared`, the places behind each shape several share, with
  the sentence for choosing it. `map` is null where no place has a share. The steps are `SHARE_EDGES`, the same on
  every state;
- `table`: its heading and caption, the one `change` its column shows, the ids `doubted`, `apart`, the
  heading and words for what the state counts apart from any county, and `note`, what its dashes mean;
- `months_later`, where FNA has published months the archive has no counts by county for;
- `check`: the state's total against FNA's, its own printed total where that differs from the sum
  (`statewide`), and how its counties compare with FNA's (`counties`, with the ids it links).

A place's figure from FNA is matched by `site/fna_county.py`: by county, or by the project areas
`crosswalk/fna_rows.py` names for an office, a tribe or a joint agency. What a person found by comparing
them is `fna_county` in `docs/site/state-notes.yaml`. What is about one month is printed only beside that month, and
`site data` prints a line when FNA has published a later one.

`flows` is null but for three states. It has the words of the state page's section on them (`heading`,
`about`, and `link`, which is also near the top of that page), the page's introduction, the sentence on the state's waiver,
and for each panel its title, labels, notes, and the periods it does not draw and why.

## Links out of the site

Two kinds of link leave `site/` and `data/site/`: to an archived source file, and to `docs/methods.md`. The
deploy holds neither, so both go to GitHub.

- **Pinned addresses.** A source file's address names the archive commit the build read, so it opens the same
  bytes. The methods' address names the code commit the build was made from, so it describes the numbers on
  the page. Rewriting the archive's history would end every address published before it.
- **`manifest.json` `links`** carries both. `code` is null where a tracked file differs from HEAD, and `archive`
  is null where the archive commit does not hold every file the JSON links. The build says why.
- **The deploy** (`scripts/deploy-site.sh`) refuses a build whose `links` do not match HEAD and the archive
  commit it pins, and refuses a HEAD that is not on origin. It adds `"deployed": true` to the manifest it
  uploads, so that copy differs from a release's.
- **Served from a checkout,** the page asks once whether a local copy answers beside it, and links that if so
  (`site/links.js`). It never reads the hostname.
- **`ARCHIVE_NOTE`** (`site/words.py`) is a line the pages print beside archive links while the archive is
  private, and is None once it is public (`docs/BUILD.md`, *Releases*).

## Size

On 2026-12-22, with 2,273 rows: 5.4 MB of state files, 167 MB of county files, and 545 KB for
`national.json`. New York's files are the largest, since its months start in 2002.
