# The public page (design)

Drafted 2026-10-23, from a design discussion that fixed the four decisions
below, restructured on 2026-12-03 by the six decisions after them, and
changed in six places on 2026-12-04 (*Decisions (2026-12-04)*) and in a
seventh that day, California's timeliness (*Applications and closures*). The
page is how the panel is read without code: a static site a journalist, a
researcher or a curious reader can open to see what the panel holds, by
place and by month. Its data is built (*Data contract*), and so is the
page (`site/`, built 2026-10-23 and 2026-10-24, rebuilt to the 2026-12-03
decisions the same day). Decisions are Nathan's unless marked *proposed*;
a proposed item is a question until he answers it. This note is the place
to change a rule.

## Decisions (2026-10-23)

Kept as history. The shape and the headline number are replaced by the
decisions of 2026-12-03 below; the scope and the hosting stand.

| Decision | Choice | Ruled out |
| --- | --- | --- |
| Shape (*replaced*) | A time-first hierarchy: the national path, a tile grid of the 51 jurisdictions with a sparkline in each, a page per state, a page per unit. Each level's chart is drawn against the level above | A national county choropleth as the entry (29 states have no county series; 82 percent of the county variance is between states; the smallest counties swing most); a dashboard of filters |
| The headline number (*replaced*) | Both series, always: the state's own and FNA's drawn together, the ratio printed beside them | The state's series alone (Arizona reads −48 and FNA −52); FNA alone (then the county views disagree with their state's headline in Michigan and Arizona) |
| Scope of v1 | A descriptive explorer: counts, paths, flags, provenance, download | A narrative layer; anything estimated rather than counted; benefit dollars |
| Hosting | A static site with its data public: the per-state JSON the page reads and the Parquet it is built from | A server; a private preview tier (the repo goes public, or the data is mirrored, when the page does) |

## Decisions (2026-12-03)

Nathan reviewed mockups of a restructured page on 2026-12-03 and ruled on
them. Each of the six decisions replaces part of what stood in this note,
and the sections that describe the page (*The object is a count*, *The
pages*, *Applications and closures*, *Encodings*, *What the page must
never do*) are rewritten to them. The data the pages read is in *Data
contract* (`page`, `flows`, `home` and `notes.json`); the keys the earlier
page read are still built.

| Decision | Choice | Replaces |
| --- | --- | --- |
| 1. Counts first | State and county pages lead with the latest count and its month. Two changes are always printed with their months: from twelve months earlier, and from July 2025. No control chooses a baseline. July 2025 is a named comparison | The path as the object and July 2025 as the frame of every chart (*The object is a path*); "Move the baseline" in *What the page must never do*, of which "not a control on the page" stands |
| 2. A state page is a reference and an index | A reference for the state's own series and an index to its counties, in this order: headline, comparison sentence, chart, county table, map, the state's month-by-month table with a source file per month. The application and closure charts (Louisiana, California, North Carolina) move to a page of their own. Flag months, fetch dates and long notes move to the state's section of a notes page | The reading order of *Level 1: a state*; the panels on the state page (*Mechanism panels (v1.1)*, *Where and what*), whose rules for what a panel draws stand |
| 3. FNA's count is on every state chart and out of the headline | One headline number, the state's count. The comparison with FNA is a sentence | "The headline number" of 2026-10-23, for the headline: the ratio is no longer printed beside it. Both series are still drawn together |
| 4. The notes page is the one full account of each state's caveats | It replaces the known-issues page. A state page keeps only what changes a number a reader would quote. A new caveat goes on the notes page; it reaches a first view only when a reader quoting the number would otherwise say something false, in 25 words or fewer | The known-issues page (2026-11-03) and the standing notes under a state's path |
| 5. Words, not schema | A flag's code name (`fns_gap`, `month_end_count`) appears on the page only in the notes page's glossary, in parentheses, and in the downloads. Everywhere else a flag is a phrase in words | Flags printed by code name with a legend (*Encodings*, *Flags*) |
| 6. The home page | Says what the dataset is, gives a line of coverage facts, a search box, the national chart as a count, and a table of all 51 that doubles as the coverage table. The tile map stays, below the table | The order of *Level 0: the country*: the national path as a percent change and the tile grid as the entry |

## Decisions (2026-12-04)

Nathan ruled on four findings of a design read of the rebuilt page on
2026-12-04, the fourth, on the notes page, in three parts (4 to 6). Each
replaces part of what the decisions of 2026-12-03 built, and the sections
below are rewritten to them.

| Decision | Choice | Replaces |
| --- | --- | --- |
| 1. The home table prints a number | The column "Against FNA" becomes the signed difference between the state's count and FNA's in the month the state page's comparison sentence is about, the state against FNA ("+9.8%"; "the same" where the counts are equal), the number that sentence prints. Its heading names the month most states are compared in, and a cell for another month names its own. A cell that has no number says why in words. At phone width it is said under the state's name | A category over the last twelve months ("the same", "within 0.1 percent", "within 2 percent", "differs, see notes"), and its note defining them; no comparison at phone width |
| 2. County rows are named one way | Where a list of a state's rows prints a whole county, it prints the bare name under a heading that says what the rows are ("Marion" under "County"), keeping the Census's word only where another row of the state would otherwise read the same. Cities, offices, combined rows and rows that are no place keep their names; a row's own page, the search and a table's CSV download keep the full name, and the Parquet keeps the unit's id and no name (corrected 2026-12-11) | Each source's spelling: "Cuyahoga" in 21 states, "Marion County" in eight |
| 3. The state map shades the change itself | A fall in the home tile map's purple, a rise in one other hue, each stronger the larger the change; the key's ends are the state's own range, and it marks the state's own change. The lists beside the map print the count with each change, under plain headings | Each row's change less the state's, on a magenta-to-green scale centered on the state's change, so green meant "fell less than the state" |
| 4. A state's notes answer first | In a state's notes the written notes come before the chart: how the state's count compares with FNA's and why, then everything else the notes say, then the months, charted and tabled | The builder's order: what is counted, the computed comparison with its charts, then the written notes |
| 5. A ratio chart only where a sentence cannot say it | A state's count as a percent of FNA's is charted, per measure, only where some month both have published is outside the 98 to 102 percent band; where every month is the same as FNA's or inside the band, the sentence is complete and the months are a table alone | Two charts for every state, whatever they showed (22 of the 64 were a line inside the band) |
| 6. One state per address | `#/notes/<st>` shows that state's notes alone. `#/notes` holds the opening, the notes for every state, an index of the states (each name linking to its notes, beside the state page's short sentence and the home table's difference from FNA) and the glossary | One page of about 60 screens holding every state's section, scrolled to the state's |

Rules that follow from the decisions of 2026-12-03 and 2026-12-04, which
`site/pages.py` and `site/words.py` hold and `tests/test_site_pages.py`
tests:

- **The headline month** of a series is its latest month that has a count,
  is complete and carries none of the four one-month event flags
  (`periods.BAD_END_FLAGS`). A county's is its own.
- **A change** is from twelve months before the headline month, the same
  calendar month a year earlier, and from July 2025; in July 2026 the two
  are one. It is not printed, and a dash stands in its place, when either
  month has no count or an incomplete one, when either is a one-month
  event, or when a series break falls between them, and the reason is said
  in words once. The rule is about a change that is printed, as a number
  or in a sentence. It holds at the shutdown month's anniversary too: in
  the month a state's latest is November 2026, its change from twelve
  months earlier starts on the shutdown month and is a dash, the county
  table leaves the column out, the map and the home table's one change at
  phone width move to the change from July 2025 where that can be printed,
  and the reason says what the shutdown did ("November 2025 is the month of
  the government shutdown, when November's benefits were delayed in many
  states", as `docs/methods.md` states it, and no claim that it moved a
  count). The anniversary was considered and the rule kept (decided
  2026-12-09). A chart draws what was counted, so an event month
  stays a point on its line, on a count chart and in a county's compared
  view alike, and the chart marks it: the shutdown band, the chart's note,
  and a label at the point where the count is far from the month before.
- **The comparison with FNA** is one sentence, to one pattern, about the
  latest month both have a count for that is no event in the state's
  series: the month and what it is (the latest FNA has published, the
  latest both have, or the month before a named event), the state's count
  first, then FNA's, "in a first release" where it is one, and the
  difference: "In August 2026, the latest month USDA's Food and Nutrition
  Administration (FNA) has published, Arizona counted 492,065 people and
  FNA 447,945 in a first release, a difference of 9.8 percent." A
  difference that rounds to 0.0 percent is given as a count ("a difference
  of 4 people"), and equal counts are said once ("and FNA the same"). The
  sentence is the page's first mention of the agency and names it in full
  (2026-12-04; so do the home page's opening, the notes page's and
  the applications page's). A second, hand-written sentence of
  20 words or fewer follows where the state has one
  (`docs/site/state-notes.yaml`, `short`), its figures checked against the
  series at build time.
- **The difference from FNA on the home table** is the comparison
  sentence's, computed by the same function over the same series
  (`pages.fna_difference`): the same month, and the same size, signed, the
  state against FNA ("+9.8%", "−4 people", "the same"; decided 2026-12-04).
  The column's heading names the month most of its cells are for, and a
  cell for another month names its own under the number (Minnesota's March
  2026, Missouri's May, Alabama's and Wisconsin's July), so no column
  repeats a date. A state with no page says "FNA's count", which its row
  is; a state whose count shares no month with FNA's would give the page's
  reason. The column sorts by the number, and the table's CSV carries the
  percent and the month in columns of their own. At phone width, where the
  column is dropped, the words under the state's name say it ("9.8% above
  FNA's in Aug 2026").
- **Agreement** between the two counts is computed per measure and said as
  it is: the same in every month both have published, or within the
  largest difference rounded up to a tenth of a percent. It is stated over
  two windows, each named where it prints. A state page's
  `page.by_measure.<m>.agreement` covers the months its chart draws (the
  series the headline belongs to); the notes page's
  `notes.json states[].comparison.by_measure.<m>.agreement` covers every
  month both have published. Where the two differ for one state (Illinois,
  whose chart draws from July 2025 and whose notes cover its earlier series
  too), each sentence names its months. The home table's category over the
  last twelve months (`against_fna`) was replaced on 2026-12-04 by the
  difference in one month (above).
- **Nothing is persons by assumption** in the page blocks: every block is
  keyed by measure and `opens_on` names the measure a page opens on. The
  state file underneath is not there yet. `build_state` stops on a state
  with no persons rows (`site/data.py`, "no persons rows"), because the
  state file's `headline`, its segment bases and the unit files' changes
  are computed from persons; a state that publishes households alone needs
  those computed from its opening measure, and `home_state` and the tile
  map would need the same. The share of residents exists for persons alone
  and is null elsewhere.
- **Claims are checked as written.** A figure in a hand-written sentence
  (`short`, `ratio_check`, `series_check`) is compared with the series exactly: "up to 2
  percent" fails at 2.04, and a sentence that says "every month" must hold
  in every month the two counts share, but the months it names. A point
  figure ("7 percent below") is compared at the places the sentence prints
  it. A range's bounds are rounded figures too, so a range must end where
  the series does, rounded to the places it prints, and a largest
  difference of 3.14 percent is "to 3.1", not "to 3.2" (decided
  2026-12-04). The side of FNA a range names is exact: "0 to 3 percent
  above" fails at a month 0.4 below. Figures are rounded as a reader
  rounds them, half away from zero.
- **A sentence is data.** Every label, caption and paragraph the new
  pages print is built in Python and carried in the JSON. The build
  refuses one that carries a flag's code name, "unit", "jurisdiction",
  "funding lapse" or "flagged", and a flag with no phrase in
  `site/words.py` `FLAG_PHRASES`.

## Decisions (2026-12-18)

A plain fetch of the page returned its title, its menu and "Loading…": every
page was drawn by the script under a hash address, which no search engine,
agent or reader without JavaScript could read, and which a server never
sees. Nathan decided on 2026-12-18, from a plan reviewed that day:

| Decision | Choice | Replaces |
| --- | --- | --- |
| 1. The page at the root | The page is served at `snapcountypanel.org/`; `/site/` and everything under it redirect there (301) | The page at `/site/`, with `/` redirecting to it |
| 2. A path for every page | Each page's address is a path with a trailing slash: `/`, `/state/<st>/`, `/state/<st>/flows/`, `/unit/<st>/<id>/`, `/notes/`, `/notes/<st>/`, `/report/`. A section's address keeps its query (`/state/oh/?chart=map`). The script moves between pages without loading the document again; an address from before (`#/state/oh`, on any path) moves to its path, in the same history entry. Where this note writes an address as `#/...`, the page's address is that path | Hash addresses (`#/state/<st>`) |
| 3. A page as HTML | `site data` writes, for the home page, each state's page and the notes, the page with its first view as HTML (`data/site/html/`, `src/snap_panel/site/front.py`): every sentence and figure the drawn page prints there, from the same JSON, less the charts, the map, search and the controls; the script draws over it. The home page also carries a schema.org `Dataset` record from `CITATION.cff`. From 2026-12-21 the same holds for each county's or office's page and each state's applications and closures (below) | Nothing but "Loading…" before the script ran |
| 4. Read locally as deployed | `scripts/serve.py` serves a checkout as the deploy does | `python3 -m http.server` from the checkout's root, the page at `/site/` |

### Decision (2026-12-21): every page as HTML

County and office pages answered 404 with the page's shell, and the script drew them, so a
search engine or an agent that runs no script found nothing at any of the 2,256 addresses, and
a search for a county's count could not land on its page. Nathan decided on 2026-12-21, after
weighing four other designs, to extend the 2026-12-18 pattern to them:

- `site data` writes each county's or office's page (`/unit/<st>/<id>/`) as `buildUnit` draws it
  on the measure it opens on: the heading, the answer, where the number comes from, the facts,
  and the month-by-month table with every month, each month's notes and the source file it was
  read from. Less the chart, the comparison with the state and the controls, which the script
  draws over it. The three states' applications and closures (`/state/<st>/flows/`) are written
  the same way, each panel's table open under its title.
- A source file links the archive on GitHub at the commit the build pins (`manifest.json`
  `links.archive`), as the deploy links it; served from a checkout, the script redraws the links
  to the local copy.
- The sitemap names every page, about 2,330 addresses. A county page's title gives its state
  (`Hamilton County, Ohio`), as many counties share a name; the drawn page's title does too.
- An id that would need escaping in an address stops the build. Every id today is lower-case
  letters, digits, `-` and `_`.

Rejected: Python as the only renderer, with the script left to draw the charts and controls (the
right end state, but most of `site/app.js` rewritten); pre-rendering the script in a headless
browser at build time (a browser in the post-merge build); answering 200 and leaving crawlers to
run the script (most agents run none); rendering in the Worker on each request (a billed
script). The cost of the choice is that each kind of page is laid out twice, in `front.py` and
in `app.js`, from the same JSON sentences.

## Decisions (2026-12-22)

The home page led with FNA's national count, which FNA publishes itself, and gave the county
counts, which are what the dataset adds, a table far down. Nathan decided on 2026-12-22, from
three rounds of a mockup, that finding a place is the page's main function and that the page
also shows what the dataset is and how far it reaches, for a general reader first and without
losing a researcher. The decisions:

| Decision | Choice | Replaces |
| --- | --- | --- |
| 1. The home page | In order: what the dataset is; the finder beside a map of coverage; the table of states, with each state's months drawn as a bar; one source document with its figure marked, and how a figure gets from it to the page; *Get the data* | The order of 2026-12-03 (decision 6), the national chart and the tile map. The table's difference from FNA goes from the home page; the state pages and the notes keep it |
| 2. The finder | A place typed or chosen is answered on the home page: its count, its month, at most one qualification, the source and the day its file was archived, and a link to its page. A city gives its county's count and says whose count it is | Search that only opens a page |
| 3. The map | A national map of coverage: one color where there are county counts, with the borders of the places counted. The states are what can be chosen; the borders are a picture | "A national county choropleth" ruled out on 2026-10-23, whose reasons were about mapping change |
| 4. No level or change on the map | The map is not shaded by a share, a count, a change or the year a series starts. A level in one state is not comparable with a level in another (`docs/methods.md`), and a shade is read as one | A map of shares, considered and withdrawn |
| 5. The day a file was archived | Printed with the source of a county's, region's or office's answer | Fetch dates only on the notes page (2026-12-03, decision 2), for the finder |

The data for these is built (*The finder*, below, and `national.json` in *Data contract*); until
the page is drawn from it, *The home page* describes the page as it stands.

### The finder

`site data` writes what a reader is told, in `site/finder.py`; the page composes nothing.

- **The count's sentence is the place's own page's**, so the two cannot differ. An answer opens on
  the measure the page opens on.
- **One qualification.** Where several are true, the first of these is printed, and the place's
  page has the rest: the figure is in doubt; people of this county are in another row (Mahnomen
  County and White Earth Nation); the count covers several counties, or is one of two offices'
  serving a county; the state counts some people in no county (Alabama's AESAP).
- **What was typed and what is answered are told apart.** Before the answer, a sentence says that
  Detroit is in Wayne County and that the count is for the whole county, that Kendall County is
  served by an office that also serves Kane, or that Brooklyn is counted with the rest of New
  York City. A city in several counties gets each one's count, less any county with under 5
  percent of its people, and is then "mostly in" the others.
- **Cities** are those of 25,000 people or more in the Census's 2025 estimates, about 1,900, with
  the towns of the twelve states whose towns govern as cities do (`crosswalk/cities.py`). The
  file has one place without a government of its own, Honolulu, so Bethesda and Paradise are not
  found. New York's boroughs are written by hand in `docs/site/finder.yaml`, with the names
  readers use for cities the Census names otherwise (Nashville, Honolulu).
- **A county with no count here** says so, why, and gives the state's count. The reasons are
  `finder.yaml`'s, one per state; a state that gains county rows, or loses them, stops the build
  until its entry is changed.
- **A state** gives its count and how many counties, regions or offices the site has for it.

## Who it is for, and what each gets

Three readers, one site. Each finds the count first and the account of it
one link away.

- **A curious reader** wants a number for their own place. The home page
  says what the dataset is and puts a search box under that, above the
  counts; a
  state page and a county page each open on the latest count and its
  month.
- **A journalist** wants one number they can quote and the sentence that
  keeps them from misquoting it. A state page gives the count, its two
  changes with their months, and one sentence comparing it with FNA's; the
  notes page holds everything a careful reporter would check before
  printing.
- **A researcher** wants the data, its dictionary and the file behind each
  cell. Every month table links the archived file each month was read
  from (in its note, once, where one file holds every month), every table
  downloads as CSV, and the home page's *Get the data*
  gives the Parquet, the same rows as CSV, the dictionary, the methods note
  and the fetch log.

Provenance is what distinguishes this site from the existing trackers
(FRAC's, `frac-tracker`, is national and state, January 2025 on, graphs and a table; KFF's,
`kff-snap-indicator`, is FNA fiscal-year averages with table, map and trend views; FRAC's county
map, `frac-county-map`, is household participation rates with a metro, small-town and rural
grouping). None is county by month, and none links the source file. A
number that can be followed to the file it came from is the site's claim
to be trusted.

## The object is a count

*Replaced 2026-12-03.* Until then the page drew every series as a
cumulative percent change from July 2025, the path, and printed that one
change as its headline. Decision 1 of 2026-12-03 replaces it: the object
is the latest count, with its month.

- **The headline** is the latest month's count, its label opening with the
  month ("March 2026, people receiving SNAP"; the page's title says whose
  count). Beside it are two changes, each labeled with both its months:
  from twelve months earlier and from July 2025. July 2025 stays fixed in
  the code (`panel.BASELINE_MONTH`) and is named, not chosen; there is no
  baseline control. When a change cannot be printed a dash stands in its
  place and one sentence under the headline says why (`headline.note`, or
  `break_sentence` when a series break is the reason).
- **The chart** draws counts from zero: FNA's line in orange, wide and
  light, and the state's in blue, thin, over it, so both show where the
  two counts are the same (2026-12-04; the key draws each at its
  weight, and no note says the lines overlap). Months with no usable count
  are gaps, FNA's first-release months hollow points. It carries one band,
  the government shutdown, and a rule at July 2025, each labeled, and a
  labeled rule at a series break. A one-month event far from the months
  beside it (Ohio's October 2025) is labeled at its point as well as in
  the chart's note, the label from the data (`chart.point_labels`).
  Where a series starts before 2023, a control switches between "Since
  2023" and "All months". The key lists the lines only.
- **Months.** A series is drawn over its usable months: not
  `partial_month`, not `not_reported` in every unit. A one-month event is
  drawn and marked (decided 2026-12-04). A series break ends one segment and starts the next;
  nothing is joined across it. Illinois's months before July 2025 are in
  its month table as an earlier series and not on its chart.
- **Measure.** `opens_on` names the measure a page opens on; the others
  are a control above the headline, and the measure the reader picks is in
  the address (`?measure=households`). Where the source leaves a measure's
  definition open, the data's clause for it is printed beside the control.
  Benefit dollars are not on the page.

## The pages

*Replaced 2026-12-03.* The three levels of 2026-10-23 (the national path,
the tile grid, the state's path and strip, the unit's path against its
state and the nation) are replaced by the pages below. Every sentence,
label and caption they print is a field of the JSON (*Data contract*);
the page formats numbers and indexes a county to 100, and composes
nothing a reader could quote.

The header on every page carries the site's name, three links (States,
Notes on the numbers, Get the data) and the search box, which is left off
the home page, where the large one is in view (2026-12-04). The
footer carries the citation, the license, the report link, the panel's
hash and FNA's as-of date, and the theme control; *Get the data* does not
repeat the first two.

Going back or forward returns to where the reader was on that view: the
scroll position and the link they followed from it, which takes the
keyboard, or the view's heading where the link is gone (proposed,
2026-12-11; `site/app.js`, `keepSpot`). A new address opens at its top, or
at the section its anchor names, with the keyboard at its heading, as
before. The page keeps the positions for the open tab only, so a reload
opens at the top.

### The home page (`/`)

In order: the heading and the opening paragraph (`home.opening`, written
in `site/pages.py` `build_home`; a comment in `site/app.js` marks it as
the maintainer's to edit); a line of coverage facts; a large search box; the country's count,
FNA's sum of the 51, with its two changes and a chart; a table of every
state and D.C., which is also the coverage table; the tile map; and *Get
the data*. A state with a page links to it; a state with FNA's total only
says "state total only", and Georgia, whose counties are in the download
with no page yet (households only), says so; neither links anywhere. The
table's last column is each state's difference from FNA (*The difference
from FNA on the home table*, above). Its note, at every width, says what
it is ("Difference from FNA is the state's count against FNA's in the
latest month both have published that is not a one-month event."), that a
difference which rounds to 0.0 percent is given in people, or as "the
same" where the counts are equal, and which cells compare with a first
release of FNA's count, which FNA will revise: "Every difference but
Minnesota's and Missouri's ..." where most do, naming the ones that do
where fewer do (`pages.difference_note`). The table's CSV carries the
difference, its month and, for a row with no difference, the cell's
reason ("FNA's count"). At phone width the table keeps one change
column, from twelve months earlier, and prints in it each state's first
change that can be printed (`narrow_change`): where the change from twelve
months earlier is a dash and the change from July 2025 is not, the July
change, with "from Jul 2025" under it in the cell; a dash only where
neither can be printed (decided 2026-12-09). The column still sorts by the
change from twelve months earlier, and its CSV keeps that change. One line under the
country's chart and one under the table link the archived FNA file their
counts were read from (`home.fna_files`). The tile
map is filled by the change in FNA's count over twelve months and carries
a sparkline of FNA's count since January 2023; it is below the table at
desktop width and left out at phone width, where the table carries the
same numbers.

### A state (`/state/<st>/`)

In order: the breadcrumb and the state's name; the line under it, which is
the source sentence and nothing else (30 words at most; `subtitle` in
`docs/site/state-notes.yaml` where the source sentence says more, and the
rest stays in the state's notes); the measure control; the headline, with
the sentence saying why a change is a dash where there is one; the
comparison sentence, ending in a link to the state's notes, and the break
sentence where there is one; the chart; the page's jump line (the county
table, the month table, and the applications and closures page where there
is one); the county table with a filter; the map, with its key and the
largest and smallest changes beside it; the month-by-month table, each
month's state and FNA counts, the difference, the month's notes in words
and the archived file or files it was read from, with the table's CSV and
the state's JSON beside its heading; the footer. A month read from many
files (Indiana's up to 92) shows "N files", which opens to the list in
place.

A whole county is listed by its bare name under a heading that says what
the rows are ("County", "Parish", "Planning region", "Locality"), in the
county table, the map's lists and its labels (`page.rows[].list_name`,
`pages.list_names`; decided 2026-12-04). It keeps the Census's word where
another row of the state, less its own such word, would read the same:
Virginia's Fairfax, Franklin and Richmond counties beside the cities of
those names, Maryland's Baltimore County (the source's "Baltimore Co")
beside Baltimore City, and Missouri's St. Louis County beside St. Louis
city. It keeps the word too where the bare name would be confused with
another kind of place, ending in a word for a municipality
(`pages.KIND_WORDS`: city, town, township, village): Virginia's James
City County and Charles City County, which bare would read as two of its
38 independent cities. A city, a combined row and a row that is no place
keep their names. The row's own page, the search ("Marion County" finds
Indiana's Marion), the table's CSV and the report form keep the full
name; the Parquet carries the row's id and no name. The build stops where two rows of a state would be listed
under one name.

Every row of a state whose rows are offices or branches keeps its name
(`pages.OFFICE_WORDS`): Illinois, whose table is headed "Office" and
whose Cook County row, a whole county, sits among its offices, and
Hawaii. Under "Office" a county's bare name would read as an office's, so
the table prints "Cook County" there, where Minnesota's table of counties
prints "Cook". The words for offices are not among the kind-of-place
words: Michigan's Branch County is printed "Branch", as its source prints
it, in a table of counties.

The county table shows the first 20 rows, with "Show all N" for the rest;
its columns are the latest count, the two changes and the share of
residents. Its heading counts the table's rows and says what they are
("Counties and one other row (68)"), and "Show all" counts the same rows.
A row that is not a place (Alabama's AESAP row, Texas's Call Center and
State Office rows, Wisconsin's tribal caseloads) carries its label under its name. A change
no row can print is no column: the table's note says why
in one sentence ("No change from July 2025 is printed because the two
months are on either side of the May 2026 break." for Alabama; Oregon's
July 2025; Ohio's October 2025; Texas's November 2025). The reason is the
one given by the rows with a count in the latest month, since a row with
none (Texas's State Office row) has no change to print whatever the
reason; where those rows give two reasons or more, the one sentence says
that each row has one of them ("because in each row there is no count for
October 2024 or October 2024 is marked as a disaster period"). The map is shaded by each county's own
change over the months of the first change the headline prints (twelve
months for 29 maps on 2026-12-04; from July 2025 for Ohio and Vermont, where the
twelve-month change cannot be printed), as its title says (decided
2026-12-04; *Encodings*, *Change*). A state's map moves to the change from
July 2025, where that change can be printed, when its headline month is
November 2026, twelve months after the shutdown month, as Texas's and
Virginia's had by 2026-12-08; Kansas, whose change from July 2025 cannot
be printed either, has no map. The key's ends are the 5th and 95th
percentiles of the places' changes, rounded out to a whole percent; an end
whose side (falls or rises) has fewer than 20 places, and an end the
percentile would put across zero, is instead that side's true extreme,
capped at the size of the other end where that end is clamped (Missouri's
ten rises, one of them +49.3 percent, end at "+15% or higher" beside
"−15% or lower", so its falls are not drawn at a third of the purple); a
place beyond an end takes its color while the key's label there reads
"−33% or lower" or "+9% or higher". The builder gives each place its
shade (a side and a depth from 0 to 1) and the key its three gradient
stops, and the page only maps them to colors. A triangle on the key marks
the state's own change. The map's description, which is its
label for a screen reader and is printed under the key, says what is
shaded, what the colors mean ("Every county fell, and the stronger the
purple, the larger the fall." where none rose), the range, the state's own
change and the table column that lists every change, linked. A county
with no change to show is hatched, and the key and the description say
so in words. The two lists beside it are the three places at each end,
each with its count and its change ("McCone, 14 people, −65.0%"), under a
heading true of every change in it: "Fell most" and "Fell least" where
all fell, "Rose most" where all rose, and, where an end mixes kinds, the
rises or falls it holds unqualified, since it then holds every one the
state has ("Fell least or rose"); a state with no rise never says "or
rose". The lists have no floor on a county's size: the count beside each
change says how small it is. Where no
change can shade the map (Alabama, Kansas) there is no map and nothing in its
place (2026-12-04; the table's note has said why). A state with no
county data has no page, and neither does Georgia, whose source counts
households only (`site/data.py` `NO_PAGE`).

A month's Notes cell says what changes how that month's statewide count
reads. A note about one of the state's rows, or about how some rows are
computed, is on that row's page and in the table's CSV, not in the cell; a
row with no count from some month on is said once in the state's notes. A
series break and a one-month event are printed however few rows carry
them, and so is how a row in the month's sum was read (proposed,
2026-12-11; `pages.READ_FACTS_KEPT`): a count read from a later report's column
(Indiana, whose cell would otherwise say no report for the month is on
file beside the file it was read from) and a sheet whose own month column
names the month before (North Carolina's nine such months). Where every month of a table was read from the same file or files
(New York's one CSV on 297 rows; Montana's 56), the table's note names
them once, each a link, and the table has no Source file column
(`files_once`; the CSV keeps the path on every row). Elsewhere the column
stays: a file's name on one line, cut with an ellipsis at desktop width
and "file" under the month at phone width, the whole name in the link's
title.

### A county or office (`/unit/<st>/<id>/`)

In order: the breadcrumb and the name, the row's label where it has one,
the measure control, the opening sentences (the count, its changes and the
state's beside them), one sentence saying where the count comes from
("From the Department of Economic Security's monthly statistical
bulletin.", the data's `source_sentence`; for a row that is no place,
`row_source_not_places` in `state-notes.yaml` where the state's sentence
would misdescribe it, as for Connecticut's Unknown and Out of State rows,
which are the dataset's own and no sum of towns; proposed, 2026-12-11) and the link to the state's
notes, the chart, which shows the count and, under "Compared with
<state>", the row and the state each indexed to 100 at the data's base
month (where the data carries the index), the
month table with every measure, the notes in words and the archived files,
under the same name as a state's ("Month by month"), and the row's facts.
The table's notes are every measure's (proposed, 2026-12-11): a note every
measure with a row that month carries is printed as it is, and one only
some carry names them ("The printed total differs from the sum of its parts
(adults and children)"); what the table's note says once of some measures
names them too ("Each count of adults here is computed from figures the
source prints."). A flag of the whole series that no cell prints, carried by
every month the row has a count (`words.SERIES_SAID_ONCE`: Minnesota's and
California's state-funded food assistance, Texas's month-end count, Ohio's
issuance month), is said once in that note, as a Massachusetts county says
what it leaves out (proposed, 2026-12-11).
The page reads the state's file for the fetch dates of the files it links.
A link from a state page showing a measure other than its first carries
the measure (`?measure=households`), and the page opens on it where the
row has it; the breadcrumb carries it back.

A county's count that leaves out people another row holds says so in its
second sentence, 25 words at most (2026-12-22; `left_out` in
`state-notes.yaml`): Alabama's 67 counties (the AESAP row), Minnesota's 84
county rows (three tribes' rows) and Wisconsin's 71 counties besides
Menominee (eight tribes'). Without it the page's first sentence said
something false: Mahnomen County's 242 people were given as the county's,
4.7 percent of its residents, beside 2,192 in White Earth Nation's row. The
build sums those rows for the county's own month, and stops where one has no
count. No source names the counties a tribe's row draws on, so the sentence
is about the state's rows and guesses no county. A county that evidence
does place under another row (Mahnomen, by the comparison with
`pukelis2025`) is counted as its row's ("242 people were in Minnesota's
Mahnomen County row"), names that row, and has no share of residents on its
page or in the state's table, as an office that shares its county has none.

A page whose latest count carries `doubtful_value` says so in its second
sentence, before whom the count leaves out, 25 words at most (2026-12-22):
the state's own words (`latest_doubt` in `state-notes.yaml`) or the flag's.
Until then the page led with the figure and said nothing of the doubt, which
only the month table and the notes page gave. The sentence goes when a later
month without the flag is the latest; Minnesota's parser stops at a month no
one has ruled on, so it does not go by default. The changes still print, as
they do for every doubted figure, and where the month one is from is in
doubt, the sentence after them says so. As of March 2026 it is on five pages, those of
Lincoln, Murray, Pipestone, Redwood and Rock Counties, Minnesota.

The row that holds the counts the source withheld (`withheld_row` in
`state-notes.yaml`, Massachusetts's Suppressed Counts) adds up withheld
cells, not people, so its page says withheld counts in its sentences and
its chart's title ("Massachusetts's withheld counts of people summed to
1,024 in September 2026."), gives no state's changes beside its own, and
has no compared view (proposed, 2026-12-11).

The compared view covers one series only, the latest (proposed,
2026-12-04): the index starts at the first month, after any break, in
which the row and the state are both drawn, so "May 2026 = 100" is true of
every point and no line crosses a break. The chart runs over the index's
own months and opens on the break's rule, labeled as the count chart
labels it. Restarting the index in each series was the alternative; it
would draw the break's step as no change at all. A one-month event inside
those months is drawn and marked as the count chart marks it: the same
label at the point (Ohio's October 2025, at 5 to 19 of 100 across its
counties), the chart's
note over the index's own months, and the shutdown band. The view's
months are a table behind a disclosure under the chart, with its CSV, and
the row of an event month says which event it is.

### Applications and closures (`/state/<st>/flows/`)

Louisiana, California and North Carolina, from the state page's line of
links. Each panel has its title, chart, key, a note linking the state's
notes, and its months as a table behind a disclosure, with the months the
chart does not draw said there. The rules are in *Applications and
closures* below.

### Notes on the numbers (`/notes/`, `/notes/<st>/`)

The one full account of each state's caveats (decision 4 of 2026-12-03),
replacing the known-issues page, with one address per state (decided
2026-12-04).

`#/notes`, in order: the opening; the notes that hold for every state; the
index of the states, a table of each panel state's name linking to its
notes, its difference from FNA as the home table prints it (the same
object, under the same heading, with the home table's note less its
first-release sentence, and a sentence saying which count the short
sentences are about) and
the short sentence its page prints after the comparison
(`notes.json` `index`, `pages.notes_index`); and the glossary of the
terms the month tables use, the one place on the site a flag's code name
appears. Each term is the phrase a month table prints for the flag, word
for word ("FNA has not yet published this month", "Marked as a disaster
period"), with the table's other wordings of it listed beside it, and a
flag no table prints keeps its heading as its term (proposed, 2026-12-11;
`words.glossary_term`, `GLOSSARY_ALSO`); a test holds every phrase the
built tables print to an entry. Georgia, with county data and no page, and the states with FNA's
total only are not in the index, which lists the states with notes, and
their addresses (`#/notes/ga`, `#/notes/ak`) show Not found, as their state
pages' do.

`#/notes/<st>` shows that state's notes alone, under the breadcrumb and a
title that name the state ("Notes on Arizona's numbers"), then the link to
the state's page and its applications and closures page. The parts are in
the reader's order (decided 2026-12-04; `pages.SECTION_PARTS`): how the
count compares with FNA's, what is counted, standing notes, dated events,
the applications and closures notes, the latest months, when the files
were fetched, and last the months: per measure, the state's count as a
percent of FNA's, charted against the 98 to 102 percent band where some
month the line draws (a one-month event is left out of it) is outside
it, and otherwise a table alone under a disclosure named by what the
chart's title would say (decided 2026-12-04; `pages.ratio_chart_drawn`).
The table under a chart, and the table alone, carry every month both
have published.

As built, the comparison opens on the hand-written note on why the two
counts differ where `state-notes.yaml` sets the note's `ratio_leads`,
which a person sets by reading it: true where the note is about how the
counts compare, false where it is about something else (New York's and
Wisconsin's benefit dollars, Louisiana's change of agency), and then it
comes last in the part. Then the computed leads, per measure: the side
of the band most months are on, with how many, and, for a measure with
no chart, the side of FNA's count it is on ("and below it in each").
Then the months more than 2 percent from FNA's: up to three as
sentences, more as a table under a sentence giving how many, from when
to when, and how far each count ran, leaving out a measure whose range
the leading note already gives (`pages.ranges_in_note`). One
line at the end links `#/notes` and its glossary. Of the 64 measures
compared in December 2026, 42 keep a chart; the 22 drawn no more are
Alabama's, Indiana's, Mississippi's, Missouri's, New York's, South
Carolina's, South Dakota's, Vermont's and Wisconsin's people and
households, Connecticut's and Massachusetts's people, and California's
and Oregon's households.

A dated event's entry says more than its heading: where the glossary's
words are another state's facts, the state gives its own sentence
(`event_words` in `state-notes.yaml`, Wisconsin's August 2026 and Kansas's
three dips), which prints no figure but a month or year, and the build
refuses an entry whose text says no more than its heading (proposed,
2026-12-11; `pages.restates`).

An address of the page that once held every state still lands: a state's
anchor or a paragraph's in it (`#/notes?chart=az`,
`#/notes?chart=ca-ca_flows-1`) opens that state's notes, an anchor on
`#/notes` (`#/notes/az?chart=terms`) opens `#/notes` there, and
`#/known-issues?state=<st>` opens the state's notes, or `#/notes` for a
state with none (`site/route.js` `notesState`). Each opens at its own top
with the path of its own address, so moving from one to `#/notes` is a
new view (`notesView`).

### Older addresses

Every address the earlier page accepted still resolves, the hash addresses
by moving to their paths (2026-12-18). `?chart=<id>` on
a state or unit page scrolls to the section that now holds that chart; a
mechanism panel's id leads to the applications and closures page. A
state's address with anything after its code, and a row's with anything
after its id (`#/state/oh/extra`), open the page as they did. Any other
address shows Not found (2026-12-04): an unknown state or county,
a state with no page (asked of `national.json`, so no file is requested
that is not there), and an address that names no view (`#/garbage`,
`#/state/OH`, `#/report/x`), which the earlier router answered with the
home page.

### The rule against regrowth

A first view holds the count, its months, its changes and one comparison.
A new caveat goes on the notes page. It reaches a first view only when a
reader quoting the number would otherwise say something false; there it is
25 words or fewer, and it replaces a sentence in the same change, so the
first view does not grow.

## Reporting a number

A reader who thinks a number is wrong reports it by email (decided
2026-11-07): the site has no server, and the journalists and advocates
it is for do not open GitHub issues. The form is its own view,
`#/report` (`site/app.js`, `buildReport`), and asks for the state, the
county or office, the month, the measure and, in free text, what looks
wrong. Its button opens the reader's own mail app on a `mailto:` link
to the contact address, `nathan@snapcountypanel.org`, with the subject and body
filled from the fields and the address of the view the number is on
and the build's hash added (`site/report.js`, which
`tests/test_site_report.py` runs under Node). Nothing is sent from the
page. Beside the button the address is printed as plain text for a
reader whose browser has no mail app. The page says nothing about when a
reply will come (decided by Nathan, 2026-11-08): it is one person's
project, not an organization's.

- **Reached from** the footer of every page. The link fills the form
  from the view as it stands when followed: a state page gives the state,
  its headline month and the measure shown; a county page adds the
  county; the home page gives the country's latest month.
- **The fields are the site's own.** The states are the 51; the counties
  and offices are the chosen state's, a state whose counties are in the
  download with no page (Georgia) lists them and says it has no page yet
  (`home.states[].report`; proposed, 2026-12-11), and a state with FNA's
  totals only has the state as a whole and says so; the months are those the state's
  file (or the country's count) holds, newest first; the measures are the
  dictionary's `page_measures`, labeled as the measure control labels them
  (a constant in `site/app.js`, `MEASURE_LABEL`, that must match
  `page.measures`) and glossed under the field from its `measures`, with "Something else,
  or not sure" last.
- **The email** names each choice as the page prints it with the
  panel's id beside it (`Adams County FCRC (il:010)`), so the reader
  reads one and the reply can look up the other. The URL follows RFC
  6068: every field percent-encoded, line breaks as CRLF.

## Applications and closures

Written 2026-10-23 as *Mechanism panels (v1.1)*, built on the state page
the next day, and moved to a page of their own on 2026-12-03 (decision 2).
The panels show how cases opened and closed in the three states whose
sources print it: Louisiana's closures and applications, California's
applications, caseload movement and renewals, and California's and North
Carolina's timeliness.

### Decisions (2026-10-23)

| Decision | Choice | Ruled out |
| --- | --- | --- |
| The panels | A lean set, statewide: Louisiana's closures by category and its certifications against rejections; California's applications, approved and denied, its entries and exits, and its renewal cohorts; timeliness for California and North Carolina. The rates, shares and reasons go in each panel's table | A fuller set as separate charts (about twelve); Louisiana alone first |
| The form | Levels: counts, and shares where the panel is about a share. Not change from July 2025 | Cumulative percent change, which means little for a share or a small category |
| California's year before | The existing rules hold. Every statewide CF 296 month from May 2024 to June 2025 lacks Alameda (`partial_month`), so the applications and caseload panels start in July 2025. The CF 18 renewal cohorts, from March 2024 (dated by the month the reports fell due since 2026-12-04), keep their year before | A "California less Alameda" series built for both years; drawing the partial months marked |
| Timeliness (*replaced for California*) | Read from the interim mechanism tables (`ca_mechanism`, `nc_mechanism`), statewide. This is an exception to the data contract's rule that every number is a panel value or a difference or ratio of two, made because timeliness has no panel series and no FNA counterpart to reconcile against | Leaving timeliness out until it can enter the panel; building monthly timeliness into the panel first |
| California's timeliness (decided 2026-12-04) | Both rates computed in Python from the CF 296 rows in the panel, statewide, with the panel's flags. The 30-day rate is applications approved less those the county caused to take over 30 days, over applications approved (Items 2.a and 2.a.1); the expedited rate is benefits issued in 1 to 3 days over applications found entitled to expedited service (Items 3.a and 3.a.1). These are the ratios the dashboard prints, so California's panel is no longer an exception to the data contract | Keeping the dashboard's rates with June 2025 and June 2026 nulled as source defects and January to June 2025 marked partial; keeping its rates as printed, with notes |

### Where and what

- On their own page, `#/state/<st>/flows`, linked from the state page's
  line of links and from the state's notes. The page opens with the
  data's introduction (`flows.intro`) and, where there is one, the
  sentence about the state's waiver. Each panel has a title stating the
  measure, the chart, a key, a note ending in a link to the state's notes,
  and its months as a table behind a disclosure, with a CSV download.
- Statewide only. California's county counts stay in the Parquet; a
  county page carries no panel.
- No FNA line and no orange: FNA publishes none of these series monthly
  by state. The state's series take the blue family and gray; the color
  rules in *Encodings* otherwise hold.

### Rules every panel follows

- **Axis.** Each panel's chart starts at its first drawn month and runs to
  its latest, with the July 2025 rule and the shutdown band wherever they
  fall inside it (decided 2026-10-23, after the first render: on a shared
  axis from January 2025, Louisiana's and California's CF 296 panels were
  40 percent empty and their bars about 6 px wide on a phone). The months
  before a panel's first drawn month stay in its table. The renewal-cohort
  panel starts with the March 2024 cohort, so its year before is on the chart.
- **Values.** Counts from zero. Shares on an axis from zero to a round
  number above the series' highest value, never cut off at the bottom, so
  a share near 100 percent (timeliness) and one near 8 percent (renewals
  found ineligible) each read at their true size.
- **Numbers computed for a panel.** A share, a rate or a net flow is
  computed in Python, as every other number is, from the panel's counts.
  Each one is glossed in the dictionary with its formula. The page
  computes nothing.
- **Gaps.** A null or flagged-out month is a gap, never zero and never
  bridged. Its note shows in words in the panel's table.
- **A wrong figure in one line.** Where the source's own figure is wrong
  (`source_defect`) for some of a chart's lines and the month is otherwise
  whole, only those lines have the gap and the others are drawn. The month's
  note in the table names the line, and the chart's own note says why there is a
  gap (`panel_short`), or else the sentence above the table does (decided 2026-12-22, for California's
  denials of July 2026, twelve months after the baseline, whose applications and
  approvals are sound). A stacked chart still drops the month, since its
  height is the sum, and so does a partial month, since every line is short.
- **Partial months.** A month some counties did not report is not drawn
  statewide, since the statewide figure is the sum of those that did; the
  table names the months and the missing counties. A month whose one
  missing county row was printed by the source as a copy of another row
  and left out (California's April, June and November 2025; `copied_rows` in
  `state-notes.yaml`) is not drawn statewide either, and the pages say the
  row is a copy and never that a county did not report. The month table
  names the row and the row it repeats, the chart's gap note counts the
  month as one "in which a county's row is a copy", and the
  row's own page says the same in its month note and its chart note. The
  reason for a change in that row's count to or from that month, on a page
  or in a file, is the copy; the state's own change says its count is
  incomplete (`pages.reason_words`, through `changes` and `change_or_reason`
  alike). The notes page gives the copies in one entry, which stands in
  for the incomplete-month and source-defect entries of those months. The
  other counties keep the month, since a county's month is drawn wherever
  its own row has a count.
- **Breaks.** A series break cuts the panel's series into segments;
  nothing is joined across it, and each segment is drawn from its first
  complete month.
- **Event months** (`redets_extended_storm`, `source_defect` where a value
  survives, `shutdown_nov2025`) are drawn and said in words in the
  panel's table.
- **Marks.** A month drawn as printed that the source itself qualifies
  (`effective_month_disputed`, `redets_extended_storm`) is marked on the
  chart: a dashed outline over its months, labeled above the plot as the
  shutdown band is ("Published two ways", "Renewals extended";
  `pages.PANEL_MARKS`, the panel's `marks`; proposed, 2026-12-11). A
  mark whose label goes up a row is outlined up to just under it, as a
  lifted rule is drawn up to its label.
- **Words.** Categories and reasons are named as the source names them
  ("Procedural Reasons", "Failure to complete redet"). No panel says why
  participation changed. A note may state an administrative fact the
  source prints, such as the storm extension of redeterminations.

### Louisiana

1. **Closures by category.** One stacked bar per month, the six
   categories the source totals: earned income, unearned income, other
   eligibility, procedural, sanction, other. Procedural sits at the base
   in the series blue and the other five in neutral steps, in a fixed
   order. The month is the month the closures took effect, one after the
   report month (`closure_effective_month`), and the title says so.
   - December 2025 and February 2026 are gaps (`source_defect`): the PDF
     prints one page for both, two reasons apart. The note says so.
   - September to November 2025 are drawn and marked
     (`effective_month_disputed`): the Department of Health has published
     those months two ways, in its file of December 2025 (as in the old
     department's copies) and its file of July 2026, which the chart
     follows. The note says so.
   - September 2026 is drawn and marked, with the source's footnote that
     redeterminations were extended a month for Tropical Storm Arthur.
   - March 2026's other-eligibility closures (13,013 against about 3,500)
     are drawn as printed. The note says the source gives no reason.
   - The table: each category, the procedural share of closures, the
     category's four reasons, and the ABAWD work-requirement reason, each
     as the source names it.
2. **Certifications and rejections.** Two lines, applications certified
   and rejected, by report month, as the state totals them (SNAP and
   LaCAP together). The table adds applications received and the
   certification rate, certified over certified plus rejected. November
   2025 is in the shutdown band.

### California

1. **Applications, approved and denied** (CF 296). Three lines from July
   2025: applications received in gray, approved and denied in two blues.
   The months before are partial (Alameda did not report from May 2024 to
   June 2025) and are not drawn; the note says so. Denied has a gap in July
   2026, when Imperial County's denials are on the wrong lines. The table adds the
   approval rate (approved over approved plus denied) and the procedural
   share of denials.
2. **Entries and exits** (CF 296). Cases added and cases discontinued, two
   lines from July 2025. The caseload runs through the state's new form of
   July 2025 and carries no break (decided 2026-12-08); the months before
   are partial, as in the applications panel, and are not drawn. The table
   adds the net, entries less exits.
3. **Renewal cohorts** (CF 18). From March 2024 to May 2026, by the
   month the households' reports fell due (`cohort_month`), four months
   before the form's Report Month (decided 2026-12-04): the share of
   households due that did not submit, and the share of those that
   submitted that were found ineligible, SAR 7 and RRR together. Two lines
   on one share axis. The table gives households due and both kinds
   separately.
   - The form counts a cohort's outcomes through its Report Month, so every
     cohort published has all four months of outcomes counted and none is
     drawn hollow.
   - Four months is the form's rule and the panel applies it to every county
     (decided 2026-12-09). In about half the counties the form's rows run a
     month later, so their rows are a month after the due month and each
     statewide point mixes two neighboring cohorts. The note under the chart
     says so (`docs/sources/ca.md`, *The CF 18's month by county*).
   - September 2025 is a gap, because San Joaquin did not report the CF 18 of
     January 2026. The cohorts with a faulty county row are gaps too,
     and March to May 2026 are partial (Santa Barbara reported none of them),
     so the last cohort drawn is January 2026's.

### Timeliness

- **California.** The share of approved applications that the county
  did not take over 30 days to approve (a delay the household caused
  counts as on time), and the share of applications entitled to
  expedited service whose benefits were issued in 1 to 3 days, monthly.
  Both are computed from the CF 296 counts in the panel (decided
  2026-12-04), the same ratios the state's dashboard prints, so January to
  June 2025, without Alameda, are partial and not drawn, as in the other
  CF 296 panels.
- **North Carolina.** The share of applications processed on time, weekly,
  computed from the state's timely and untimely counts on its statewide
  row in `nc_mechanism`. Each week is plotted at its last day, and the
  axis reaches the newest week's (`place.js` `timeDomain`; proposed,
  2026-12-11). The table
  splits expedited from other applications.

### The data contract

Built 2026-10-23 (`site/mechanism.py`): the state file's `mechanism` list,
with the page's titles, labels and notes in its `flows` block, described
under *Data contract* below. Louisiana's panels read the `la:state` rows,
California's `ca:state`, and North Carolina's timeliness panel its
mechanism table, `nc_mechanism`. None of this is a unit file: a state's own statewide rows
(`<st>:state`) have no unit file, and their panels live in the state
file.

## Encodings

*Rewritten 2026-12-03*, for the pages above.

- **Series.** The state's own count is blue (`#2a78d6`) and FNA's orange
  (`#eb6834`) on every page and in both themes; context is gray
  (`#8a8984`), and the shutdown band a light neutral. A county's chart
  compared with its state draws the county blue and the state gray.
- **Change.** A change in a count has one encoding across the site
  (decided 2026-12-04). A fall is purple, from the pale end at no change
  (`--seq-lo`) to `--seq-hi` at the scale's largest fall: the home page's
  tiles (the change in FNA's count over twelve months) and a state's map
  (each county's own change). On the map a rise is gold, from the same
  pale end to `--rise-hi`, and the depth is one scale for both hues: a
  change as large as the larger of the state's two ends is the deepest of
  either, so a rise of 5.6 percent in Montana, whose key's fall end is
  "−33% or lower", is pale. The map interpolates as the tile map does (d3's
  default, in RGB). Gold was chosen against the purple: it is not green and
  does not read as good news, it stays apart from the purple for readers
  with red-green color blindness (simulated, their color difference is
  within 1 to 7 units, or 93 to 102 percent, of what full color vision
  sees at depths of a quarter to the full; for the rare tritan reader it is
  33 to 40 percent of it, from 8 units at a quarter's depth to 39 at the
  full, in the light theme, and 11 to 36 in the dark; CIE76 difference,
  Machado's full-severity simulations in linear RGB), and the deep ends match in
  lightness in the dark theme. Contrast against the page's ground: light,
  `--rise-hi` `#7a5300` 6.85:1 and `--seq-hi` `#3f1d7a` 12.6:1, with
  `--seq-lo` `#f1eff7` at 1.14:1; dark, `--rise-hi` `#e8b64c` 9.85:1 and
  `--seq-hi` `#cdb6ff` 10.3:1, with `--seq-lo` raised on 2026-12-04 from
  `#2a2733` to the neutral `#393840`, 1.59:1, so a county that barely
  changed is not drawn in the ground (the tile map takes the same pale
  end). The light theme's pale end is the tile map's as it was, and every
  county keeps its hairline border. Color carries a true quantity and
  nothing decorative. Terracotta-and-cream, teal-and-white and green are
  not the palette.
- **Color is never alone.** The map's key labels its ends and marks the
  state's own change, its description says what the colors mean in
  words, and its hatching is labeled ("No change printed"); the tile map's bold
  abbreviation marks a state with a page of its own and the key says so; every
  chart's months are also a table (the month tables on state and county
  pages, a disclosure under every other chart).
- **Flags are words.** A month's flags are a phrase in its table's notes
  column, in words (`site/words.py` `FLAG_PHRASES`); the code names
  appear only in the notes page's glossary and in the downloads. Hollow
  points mark FNA's first releases; the chart's note says what they mean.
- **Null is empty.** A missing cell is a gap in the line and a dash in the
  table, never zero and never interpolated.
- **Tables.** No inner scroll box: a table runs the page's length, shows
  its first rows and "Show all N" for the rest. Sortable headers are
  buttons with `aria-sort`, 44 pixels tall at phone width; the first
  column heads each row; every table is named, by its heading and note or,
  behind a chart's disclosure, by the chart's title; and every table
  downloads as CSV built in the browser, the tables behind a disclosure
  included. A CSV carries on each row what the page says once in a note,
  and several files in one cell are separated by "; ". At phone width a
  table keeps its count and first change and moves its notes and source
  file under the month. In the home table the first change is the row's
  first that can be printed, as a state's map takes it, and where it is not
  the column's own the cell says which it is ("from Jul 2025").
- **Keyboard and motion.** Every control and link is reachable by
  keyboard with a visible focus ring. The map is one tab stop: the arrow
  keys step through the counties west to east, Enter opens one, and a
  live region reads it. The page sets no animation, and
  `prefers-reduced-motion` turns off any the browser would add.
- **Type and layout.** IBM Plex Sans, tabular figures in tables and
  headlines, hairline rules. No cards, shadows, badges, pills, icons,
  gradients or tinted panels. Chart labels are placed so they do not
  collide at desktop or phone width. Text is at least 4.5:1 against its
  ground in both themes.

## What the page must never do

- Allocate a multi-county row across its counties, or draw a county that
  is only part of such a row as if it had its own count.
- Print a change without its two months, or a count without its month.
- Rank or shade the states or counties of different states by a level: a
  count, or a share of residents. States measure different things in their
  reports, so a level in one state is not comparable with a level in
  another (`docs/methods.md`). A share is printed on a place's own page and
  in the finder's answer, beside no other state's.
- Offer a baseline control. July 2025 is fixed in code and named on the
  page.
- Show zero for a null, or draw a line across a gap or a series break.
- Compute a number or compose a sentence a reader could quote. Both come
  from the JSON; the page formats them.
- Print a flag's code name outside the notes page's glossary.
- Mix vintages inside one chart without saying so (see *Vintages*).
- Carry a causal claim about why participation changed. "Decline",
  "change", "closed", "procedural" where the source codes it; never
  "because" or "caused" about the fall in participation, and never "work
  rules". A sentence that says a cause is unconfirmed, or explains an
  accounting difference between two counts (net against gross issuance, an
  issuance month against a benefit month), is not a causal claim and is
  allowed (decided 2026-10-23, after the first render).
- Grow its first views. See *The rule against regrowth*.

## Vintages

The panel keeps every vintage and FNA revises its figures. FRAC's tracker
was revised on 22 September 2026 "to reflect USDA's adjustments"
(`docs/literature.md`, `frac-tracker`). The panel archives each FNA file
it fetches, three by December 2026 (October 2, October 23 and December
3), and the first two were compared on 23 October 2026
(`docs/notes/fns-vintage-2026-10-23.md`).
Rule, *as built* (decided 2026-12-08): the page is built from the panel
as it stands, and each source's rows come from the newest archived copies
its parse reads (`AGENTS.md`, on which files a parse command reads). A
source whose months come from many copies carries many vintages, and each
row carries its own. The month-by-month table links the file or files each
month was read from, and the manifest's `built_from.sources` lists each
source's vintages. Every page's footer prints the panel's hash and FNA's
as-of date, and no per-source date. A rebuild on new files is a new
deploy, and the page always serves the current build; a release
(`docs/BUILD.md`, "Releases") is the dated snapshot, attached to a GitHub
release under a tag, in which a quoted number can be found again. Naming
one date per source, where a source has one, is open as issue #19.
Showing two vintages of one series on one chart is a v2 feature, not v1.

## Data contract

The page reads static JSON the pipeline writes. Python owns every number;
the page computes nothing but pixel positions. Built 2026-10-23:

The files refuse a change wherever the page does, to or from the shutdown
month among them (decided 2026-12-04). Every `change_pct`,
`state_change_pct`, `fns_change_pct` and `national_change_pct` below comes
from the function the pages' own changes come from (`site/pages.py`
`change_or_reason`), and the page's rule is the one stated in this note's
decisions (*A change*, above): a dash where either month has no complete
count or is a one-month event (the shutdown month, a late issuance, an
unexplained jump or dip, a disaster period), or where a series break falls
between the two. There the change is null, and a field beside it gives the
reason in the words the page prints beside a dash, null where the change
is a number: `change_reason` (in national.json, a state's unit and
combined records and a unit file's paths), `state_change_reason` (a
state's series and headline) and `fns_change_reason` (the same two places,
for FNA's change). Two copies carry no reason of their own, and
`dictionary.json` says where each one's is: a unit file's
`state_change_pct` (the same measure and month of its state's series) and
`national_change_pct` wherever it appears (that month of national.json's
`path`). A row's index against its state
(`page.by_measure.<measure>.index`) takes no one-month event as its base,
since every point of an index is a change from its base. Its other points
are drawn, event months among them, and marked (`index.note`,
`index.point_labels`, `index.month_notes`). Where the state's line has no
point in a month the row's own line has one, `index.note` opens with the gap
note's sentence about the state's line, counting every month of the view the
state's line leaves out (`pages.index_gap_note`), as "California's line is
not drawn in the two months in which a county's row is a copy."

- `snap-panel site data [--state st ...]` (`site/commands.py`, rules in
  `site/data.py`) reads `data/panel/panel.parquet`, the reconciliation
  tables beside it, the interim tables' unit names, the Census population
  (`census_popest_county`, 2025, summed over a unit's member counties), the crosswalk members,
  `docs/site/state-notes.yaml`, `docs/site/known-issues.yaml` and the fetch
  log, and writes `data/site/`:
  - `national.json`: the shared axis (January 2025 to the latest month any
    persons series holds, the baseline, the October to December 2025
    band); the national path by month (the 51 jurisdictions' FNA persons
    summed, null when any is null, its change, and whether any
    jurisdiction's month is `fns_preliminary` or `fns_initial`); the 51
    jurisdictions' FNA series, each with its `months`, latest month,
    change, latest status, and whether the state has a page here
    (`has_panel_series`, `panel_source_id`; false and null for Georgia,
    whose counties are in the panel with no page).
  - `states/<st>.json`: per measure (`persons`, `households`, and adults
    and children where published), the state's own sum of its units by
    month beside FNA's, both changes, the national change, the ratio, the
    reconciliation flag, the month's flags, its segment and whether it is
    usable; the headline block (baseline and latest months, the two
    changes, the ratio, and `after_latest`, the months after the headline
    month with why each is not it; the three `state-notes.yaml` sentences
    the earlier page printed from it, `source_sentence`, `ratio_sentence`
    and `series_sentence`, are no longer written, since the page prints
    the notes' own words from `page` and `notes.json`); the
    waiver-end date and month and the clock month
    (`clock.py`: `waiver_ends` over `data/interim/abawd_waivers.parquet`,
    so `site data` needs `parse abawd`, and `clock_month`); one record per unit
    (ids, name, FIPS or members, `is_place`; the name is the source's unless
    the source prints it in capitals, when a row that alone covers one county
    takes the county's Census name and any other row is put in title case,
    small words lower and Roman numerals and acronyms as printed, `words.page_name`,
    decided 2026-12-03, and the four rows `words.DISPLAY_NAMES` names take the
    name it gives, correcting the source's misspellings and its "Def/Paulding",
    decided 2026-12-11, which the state's notes say; the Parquet keeps no name and the parsers are unchanged; `base_month`, the state's
    segment base, July 2025 wherever the current segment has it;
    `persons_base` and latest persons, change, deviation from the state,
    2025 population, `rate_base` at the base (null, as the page's share is, where
    another row serves the county or `left_out` names one that holds its people), `small` under 500 persons at
    the base, flags at the latest month); the units off the map with their
    `persons_base`. A unit carries its own flags only (decided 2026-10-23):
    the panel stamps the reconciliation flags (`fns_gap`, `fns_partial`, the
    dictionary's `pair` channel) on every unit row of a state month, and
    they are dropped from `flags_latest` here and from every unit file's
    rows, staying in the state's series and the headline. Every `county_fips`
    has a `county_name` beside it (Census's name, "Kane County") and every
    `member_county_fips` a `member_counties` list of `{fips, name}` in the
    same order, wherever either appears; the plain codes stay. `combined` is
    one record per geo feature with `combined: true` (Illinois's Aurora with
    Elgin and Granite City with East Alton): `units`, the feature's `name`,
    the member counties, `base_month`, `persons_base` and `persons_latest`
    summed over the units, `change_pct` and `deviation_pts` from the sums,
    `small`, and `flags_latest` as the union of the units' own. The page's
    map shades such a feature by `page.by_measure.<m>.combined` (below);
    the tables keep the units apart. A figure
    any unit lacks is null for the whole, and the change needs every unit's
    base and latest rows usable as a single unit's does. `[]` for a state
    with no combined feature or no geo file. `mechanism` (the
    rules in *Applications and closures*): the state's panels in drawing
    order, `[]` for every state but Louisiana, California and North
    Carolina (`site/mechanism.py` `PANELS`). A panel carries its `id`,
    `kind` (`stacked` or `lines`), `unit` (`count` or `percent`), `period`
    (`month` or `week`), `month_meaning` (`effective`, `report` or
    `cohort`), `source`, `axis_start`, the keys it draws (`series`, a
    stack's base first) and tabulates (`table`), its `breaks`, the `flags`
    every row carries, and `rows`. A row is one `period` (and `period_end`
    for a week) with its `values` (the source's counts and the computed
    shares in percent, rates and nets, each null where an input is null or
    a denominator zero), its own `flags`, `drawn`, `missing_units` for a
    partial month, `segment` (the page's labels: months before a break at
    or before July 2025 are `before_series_break` and not drawn, months
    from a later break `after_series_break`). A row that is not drawn has every value
    null and keeps its flags, so the page's note can name it. A row of a `lines`
    panel can be drawn with a null value for a line whose figure is wrong at the source. Every value
    key and flag has a gloss in `dictionary.json` or the build refuses it.
  - `units/<st>/<code>.json`, the code being the id after the colon
    (`il:053` is `units/il/053.json`): the unit's panel rows for the
    page's measures (`site/data.py`'s `PAGE_MEASURES`: persons,
    households, adults and children where the source has them; every
    month, value, flags, `vintage`, `raw_sha256` and `archive_path`, the
    stored file that hash resolves to in the fetch log, which may predate
    the row's `vintage` because the archiver stores identical bytes once;
    decided 2026-10-23, the other measures being in the
    Parquet download), and `paths`, keyed by measure, one for each page
    measure the unit has: per month the `value`, `change_pct` from the unit's
    segment base for that measure, `usable`, `segment`, the unit's own
    `flags`, and beside them `state_change_pct`, the state's series for the
    same measure, and `national_change_pct`, which exists for persons only
    (FNA's national persons; null for the other measures). (`path`, an alias of `paths.persons` kept for one
    release, was removed 2026-10-23.)
  - `dictionary.json`: every column, measure and flag the panel uses, with
    a one-sentence gloss and, for a flag, its channel (*Encodings*), the
    list of page measures, and `fields`, a gloss for the fields of the state
    and unit files that are not panel columns. The
    glosses are data in `site/dictionary.py`, from `AGENTS.md`'s
    conventions and the parsers' docstrings; the build refuses a flag or
    measure with no entry, so a new parser flag cannot reach the page
    unglossed.
  - `search.json`: the header search's index, one entry per
    jurisdiction (`kind` "state", `name`, and `source_id` where the state
    has a page, else null) and one per unit (`kind` "unit", `name`,
    `source_unit_id`, the state's name and `counties`, the Census names of the county the unit is or
    the counties it serves). The page filters it by word prefix as the
    reader types, so "Kendall" finds the Illinois office that serves
    Kendall County; a jurisdiction with no page is listed and cannot be
    opened. Written by a full build only, like the manifest.
  - `finder/` (2026-12-22), the home page's finder (*The finder*, above), written by a full build
    only. `index.json` has `states`, FIPS code to name, and `entries`, each `[name, state FIPS,
    [answer ids], lead]`, with `lead` the number of a sentence in the state's file or null.
    `<state FIPS>.json` has the state's `name`, its `leads` and its `answers` by id (`state`, a
    unit's id, or a county's FIPS code where the state has no county rows). An answer has `name`,
    `text`, `strong` (the figures in it to set in bold), `note` (the one qualification, or null),
    `source`, `archived` and `path` (the day and the file, null for a state's own answer and for an FNA count), `href` (null
    where there is no page), and, but for a state's own, `outline` and `at`, its shape on the map
    and a point in it.
  - `geo/us.json` and `geo/us-places.json` (2026-12-22), written by a full `site geo`
    (`site/us_map.py`): the home page's map, as SVG path data in the coordinates of `view_box`.
    `us.json` has each state's `outline`, the `lines` between its places, and `at`; the page reads
    it. `us-places.json` has every place's outline, which `site data` copies into the answers.
  - `known-issues.json` (2026-11-03), built for the earlier page's
    `#/known-issues` and read by no page since 2026-12-03 (that address
    opens the notes): every standing caveat in one place. `general` is the hand-written entries of
    `docs/site/known-issues.yaml`, each an `id`, `title` and `text` (a
    backticked word in a text is a flag, glossed in the dictionary or the
    build refuses it; so is an entry missing a field). `states` is one
    record per panel state in order of name, read from its state file and
    computing no flag of its own: `source_id`, `name` (the three sentences
    it carried are no longer written, as the headline's are not), `checked` (the notes' date), `pair_flags` (per measure, each `pair`
    flag with the months inside the axis that carry it, as the headline
    block lists them), `series_flags` (as the standing note collects them)
    and `segment` (the headline's `segment`, `baseline_month` and
    `baseline_is_2025_07`, `change_printed`, and `breaks`, each month
    carrying `series_break` with the segment it opens). Written by a full
    build only, like the manifest.
  - For the restructured pages (*Decisions (2026-12-03)*; rules in
    `site/pages.py`, words in `site/words.py`), beside all of the above,
    which is still built:
    - `states/<st>.json` gains `page`: `opens_on`, the measure the page
      opens on (the first of the page's measures the state publishes;
      persons for all 34); `measures`, each with its `key`, `label`, `noun`
      and `clause`, the 15 words or fewer printed beside the measure
      control where the source sets or leaves open who is an adult or a
      child (`site/dictionary.py` `DEFINITIONS`, from which the
      dictionary's two entries are assembled, so the two cannot disagree),
      else null; `row_words`, the state's word for its rows (`one`,
      `many`; `rows` in `state-notes.yaml`, county and counties without
      it), `places`, `places_single` and `places_text`
      ("83 counties and 2 combined rows"); `source_sentence`, the whole
      of it, which the notes page prints; `subtitle`, the line under the
      state's name (the source sentence, or the shorter `subtitle` of
      `state-notes.yaml`); `row_source`, the sentence a row's page says of
      its source; `rows`, one
      per row in the state file's order with its `name`, `list_name` (the
      name a list of the state's rows prints, *A state* above), `is_place` and
      `label`, what the row is in words where it is not one county
      (hand-written in `not_places` for a row that is no place, which the
      build requires, and "covers ..." with the Census names for a row of
      several counties, and "one of two offices serving Kane County" where
      rows share a county) and `shares`, the other rows that serve one of
      its counties; `files`, the state's distinct archived files (`path`,
      `name`, `fetched_on`, the day this project fetched the file, from the
      fetch log's `fetched_at`; `captured_on`, the day the Wayback Machine
      captured it, for a capture, else null; `fetched_text`); `fna_files`,
      FNA's archived files the month tables' FNA counts were read from, in
      the same shape, and `fna_source`, the sentence under the month table
      that names them, the one place the page links them; `band`, the shutdown's dates; `notes_link` and
      `notes_anchor`; and `by_measure`, keyed by measure:
      - `headline`: `month`, `value`, `text`, `label`, `changes` (each with
        `key`, `from_month`, `to_month`, `pct`, `text`, `label`, and
        `reason` and `reason_kind` where it is not printed), `share` (the
        count over the 2025 population of the counties the state's places
        cover, each county once, with its label; persons only, null
        otherwise) and `note`, the sentence that says why a dash is
        printed. The `value` is the sum of the state's rows, the count
        compared with FNA's; where the state prints its own statewide
        figure, `statewide_value` and `statewide_text` give it for the
        month and `sum_less_statewide` and `sum_vs_statewide_pct` how far
        the sum is from it (null where it prints none).
      - `comparison`: `sentence`, `short` (the state's hand-written second
        sentence for the measure, or null) and `text`, the two together;
        `month`, `fns_value`, `state_value`, `difference_pct`,
        `difference` (the state's count less FNA's) and
        `first_release`. A measure FNA does not publish monthly by state
        has a sentence saying so and no month.
      - `break_month` and `break_sentence` where the series has a break
        (`break` in `state-notes.yaml`, 25 words or fewer, its slots filled
        from the series and refused when the series contradicts it).
      - `agreement`: `kind` (`same` or `within`), `pct`, and the `months`,
        `first` and `last` it covers, the months the chart draws.
      - `chart`: `title`, `note` (first, where the state's line leaves out
        months between the first and the last it draws, the gap note
        (`pages.gap_note`): how many months are not drawn, and of which
        kinds, the months no archived file holds (rows citing no file),
        the months the source printed no count for, the months in which a
        row was printed as a copy and left out (`copied_rows`), and the
        months in which not every row has a count, in one sentence for one kind and
        two for several, each 25 words or fewer (the build refuses a longer
        one, which all four kinds together would be); then, for the one-month events
        the chart draws, one sentence for each kind, naming every month of
        that kind in the plural where there are several ("June 2023, May
        2025 and July 2025 are one-month dips the source does not explain."),
        as "Benefits for October 2025 were issued late, so that month's count
        is a fraction of a normal month.", all of them 25 words or fewer
        together; the shutdown month is the band and is not named),
        `point_labels` (for an event month whose count is half or double
        the months beside it, the `month` and the `label` drawn at its
        point: "Benefits issued late, October 2025"), `start`, `end`,
        `since_2023` (whether a control for "since 2023" is worth
        offering), `note_since_2023` where it is (the note under that view,
        whose gap note counts only the months from January 2023, and null
        where it has nothing to say), `lines` and `rules` (July 2025, and each break). The
        chart's values are the `series` the state file already carries.
      - `months`, newest first: `month`, `state_value`, `fns_value`,
        `difference_pct` (the state's count against FNA's, where the month
        is complete), `notes` (the month's flags in words; a flag on some
        rows only says how many, and an incomplete month how many rows
        have a count, or for Indiana how many of its 92 county reports for
        the month are on file; a flag on one row of several, or `derived`
        on some, is not printed here unless it is a break, a one-month
        event or how a row's count was read, `pages.READ_FACTS_KEPT`), `notes_csv` (every note of the month, for the table's
        download, where the page prints fewer), `rows` and `rows_counted`, `files`, indexes
        into the page's `files` of every archived file the month's rows
        were read from (56 a month in Montana, up to 92 in Indiana), and
        `fns_files`, indexes into `fna_files`. A month with no count on
        either side has no row. `months_note` says
        once what a flag listed in
        `words.SAID_ONCE` says of every month, taken out of the rows
        (a Massachusetts county's: "Each of Suffolk County's counts here
        leaves out counts the source withheld."), with the rows that carry it
        as the subject where only some do, how many changing by month
        ("In every month here, 5 to 9 of Connecticut's 10 rows with a
        count leave out counts the source withheld."), and any other note every one of
        four or more months carries, as a sentence ("Each count here is
        computed from figures the source prints.", Missouri's adults). A
        row with no count from some month on (Texas's State Office row
        from September 2025) is a standing note of the state's section of
        the notes page, not a note here. `months_caption`. `files_once`,
        where every month with a count was read from the same file or
        files: the sentence that says so (`text`, naming up to three
        files, each with its fetch date, or counting more) and their
        `paths`; else null.
      - `rows`, in the state file's order of units: `source_unit_id`,
        `value` at the headline month, `change_12_pct`, `change_july_pct`
        and `share_pct` (persons only, and null for a row that shares a
        county with another), and `shade`, how the map draws the row:
        its `side` ("fall", "rise", or "none" at no change) and `depth`,
        0 at no change to 1 at the deeper end of the key, on one scale for
        both hues and at the end for a change beyond it; null for a row
        that is no place, a row a combined feature draws, a row with no
        change and every row of a map not drawn. The map shades by the
        first of the two changes the table prints. The rows here do not
        carry `deviation_pts`, the change less the state's, which no part
        of the page uses since the map stopped shading by it; the state
        file's `units` and `combined` still carry it, as the dictionary
        glosses it, for a reader of the file.
        `rows_heading` counts the table's rows and says what they are, and
        `rows_noun` is what "Show all" counts by (the state's word where
        every row is one, else "rows"). `rows_caption` names the months,
        and gives the reason, once, for a change no row can print;
        `change_columns` labels the change columns the table has, which
        leave that change out. No sparkline series.
      - `map`: `drawn`, and when drawn `change_key` (the first change the
        state's headline prints: `change_12_pct`, else `change_july_pct`),
        `from_month`, `to_month`, `title`, `low_pct` and `high_pct` (the
        key's ends, from the changes of the places the map shades and
        each combined feature's own: the 5th and 95th percentiles rounded
        out to a whole percent, or the true extreme on a side with fewer
        than 20 places, widened to hold the state's own, 0 where none falls
        or rises; a row that is no place, such as Vermont's Unknown County,
        sets neither end; a side with fewer than 20 places is capped at
        the other end's size where that end is clamped), `low_clamped`
        and `high_clamped` (a place lies beyond that end and takes its
        color), `key_stops` (the key's bar: `offset` from 0 to 1 along it,
        with `side` and `depth` as a row's `shade`, at the low end, no
        change and the high end),
        `state_pct` and `mark` (the state's own change and its label on
        the key), `ticks`, `hatch_label`, `description` (what the colors
        say, in words) and `table_note` with `table_link`, the words of it
        that link the table of rows; when not, nothing more. `extremes`:
        the three places at each end of that change, each group with the
        `label` that is true of every change in it as printed ("Fell
        most", "Fell least or rose") and `entries`, each place's
        `source_unit_id`, `value`, `pct` and `text` ("14 people,
        −65.0%"). `combined`: for each combined map feature, the rows'
        counts summed and the change from the sums, which shades it, with
        its `shade`.
    - `states/<st>.json` gains `flows`, null for a state with no panel:
      `title`, `link`, `intro`, `waiver_sentence` (the waiver's end and
      clock month, stated and never drawn), and `panels`, each with its
      `id`, `title`, `labels` (every value it draws or tabulates, named as
      the source names it), `note` (25 words or fewer, `panel_short` in
      `state-notes.yaml`) with `note_anchor`, the id of the paragraph of
      the state's notes section it shortens, `row_notes` (each period's
      flags in words, with the lines left out in parentheses where the others
      are drawn), `not_drawn` (which periods are not drawn and
      why) and `marks` (each run of months the chart marks: `from`, `to`
      and `label`). The rows stay in `mechanism`.
    - `units/<st>/<code>.json` gains `page`: `title` (the row's own name
      where it shares its county with another row, never the county's),
      `label`, `state`,
      `opens_on`, `measures`, `facts`, `source_sentence` (where the row's
      count comes from, in one sentence: the state's `row_source`),
      `files_once` (as a state's, for the row's own table, read over every
      month where the row has no count in any), `band`,
      `notes_link`, `notes_anchor`, and `by_measure`: `headline` (as a
      state's, with `state_changes`, the state's changes over the same
      months), `sentence` (the opening sentences: the count and its month,
      the share of residents, the changes, the state's), `chart` (with
      `note`, the gap note and the event sentences for the row's own line, or null,
      `note_since_2023` as a state's, and `point_labels`), `index`
      (the row and its state over the latest series only, each 100 at the
      first month of it both are drawn:
      `base_month`, `title`, `months`, `unit` and `state` as parallel
      lists, and for the one-month events it draws `note`, the chart's
      sentence over the index's own months, opened where the state's line
      has no point in a month the row's has by the gap note's sentence
      about the state's line, `point_labels`, the count
      chart's labels that fall in them, and `month_notes`, month to each
      event in words for the view's table), `month_notes` (month to the
      row's own flags in words),
      `months_note` (a phrase that holds in every month, said once instead:
      "Each of Suffolk County's counts here leaves out counts the source
      withheld", or null) and `months_once`, those phrases, which the
      table's CSV puts back on every month with a count. The month
      table, which prints every measure, reads the page's own
      `month_notes` (month to every measure's notes, a note only some
      measures carry naming them), `month_notes_csv` (the same with what
      is said once put back, for the download) and `months_note` (each
      measure's said once, naming the measures where they differ, and the
      `words.SERIES_SAID_ONCE` flags every counted month carries).
      The table's rows are the `months` the unit file already carries.
    - `national.json` gains `home`, built for every panel state whichever
      states a build names: `heading`, `opening`, `facts` and
      `coverage_line` (the facts count every state with county data in
      the download, say how many of them have a page, and give the share
      of participants for all of them: "35 states with county data, 34 of
      them with a page here"); `country` (FNA's national count: `title`, `measure`, `headline` with
      the two changes and its `files`, on a month no state's FNA row marks
      as a one-month event, and `chart`); `fna_files`, FNA's archived files; `states`, all 51 in order of name, each
      with `whose` (`state`, the state's own count, or `fna`), `measure`
      and `noun`, `county_data` ("67 counties", "state total only", or
      for a panel state with no page "159 counties' households in the
      download; no page yet", with `report`, its counties' ids and
      names, the months they have a count and the report form's note, for
      the form's county field),
      the months `held` (with `held_count`, "18 of 43 months", where
      some months of the span have no state count, or "every county in
      16 of 34" where some of those months have a count for some
      rows only, else null), `month`, `value`, the two changes,
      `narrow_change` (decided 2026-12-09; the one change the change
      column prints at phone width, the first of the two that can be
      printed: `pct`, `from_month`, and `label`, "from July 2025" where it
      is the change from July 2025 standing in for a dash, null where it is
      the column's own change from twelve months earlier; all three null
      where neither can be printed),
      `fna_difference` (decided 2026-12-04; `pct`, `difference`, `month`
      and `month_label`, the month in words where it is not the column's,
      as the state page's `comparison` gives them; `text`, the cell;
      `phrase`, the words under the state's name at phone width; and
      `reason`, the cell's words where there is no number, "FNA's count"
      for a state with no page; `first_release`, whether FNA's count for
      that month is a first release) and `fna`, FNA's own latest count and changes, which the tile map
      shades by, with `change_12_label`, the months that change runs
      between, for a tile's label, and `files`, indexes into `fna_files`; `tile_key` (with
      `title`, the tile map's heading, and `spark_from`, the month each
      tile's sparkline starts); `difference_heading`, `difference_month`
      (the month most states' differences are for) and `difference_note`;
      each state's `coverage` (2026-12-22), the runs of consecutive months
      with county counts as `from`, `to` and `whole`, false where only some
      counties have one, empty for a state with none; `agreement`, how many of the
      states' monthly totals of people are `within` 2 percent of FNA's, of
      how many `months` both have, and the sentence that says so (`text`);
      `data`, the Parquet's rows, columns and measures, and how many of its
      rows are FNA's (`fna_rows`), states' own statewide figures
      (`statewide_rows`) and the rest (`unit_rows`, `unit_rows_empty` of
      them without a value), with `sentence`, `download` (the link's
      words), `csv` (the `sentence` and `download` of `panel-csv.zip`) and `guide`, the three sentences that link the dictionary,
      the methods note and the fetch log (`file`, `link`, `rest`); `states_caption`, the note above the
      table, and `dash_note`, printed under it with `difference_note`;
      `band`, the shutdown's dates for the country's chart; and `fna_source`,
      the sentence under the table naming FNA's file, as `country.chart.source`
      names it under the country's chart: the two places the home page
      links it.
    - `notes.json` (a full build only): `title`, `intro`, `general` (the
      entries under `notes` in `docs/site/known-issues.yaml`, the general
      notes in the new pages' words; a commented place after `changes`
      waits for the maintainer's note on why July 2025), `glossary` (FNA
      first, with its former name and no code, then one entry per term a
      table can print, the term being the table's phrase, with `also`, the
      table's other wordings of it, `text` and the `codes` it stands for,
      the one place a code name is printed) and `states`, one section per panel
      state in order of name: `counted`; `comparison` (per measure, in
      `by_measure`, a `lead` sentence, the `agreement`, and the `series` of the state's
      count as a percent of FNA's with its chart's title and band, each
      month with `drawn`, false for a one-month event other than the
      shutdown month, which the line leaves out and the chart's note
      names, so the chart shows the standing gap and not the event; across
      the measures, `measures`, those compared, and `outside`, every month in which either count is more than 2 percent
      from FNA's, each a sentence with `pct`, each measure's difference
      from FNA's; `outside_lead`, the sentence above them, which for more
      than three months gives how many and how far apart; and
      `outside_table`, the columns of the table those months are printed
      as when there are more than three, else null, with `outside_summary`,
      the words on its disclosure, and `outside_caption`, the table's
      name); `standing` (the hand-written ratio and
      series sentences, whose figures are checked against the series
      (`ratio_check`), the state's own statewide figure beside the sum of
      its rows where they differ, the series' flags in words, each saying
      which rows and months it is on, and the measure clauses, each with an
      `id` and `title`; `notes_omit` leaves out one another part says);
      `events` (dated: the event, coverage and break flags with their
      months; the shutdown month is a general note); `flows` (each panel's
      notes as paragraphs with ids, which the chart notes link to);
      `latest` (the months FNA has not yet published, and those before
      its counts begin); `fetched` (the days this project fetched the
      state's files, first, last and how many, and in a sentence of its
      own how many are Wayback Machine captures and when they were
      captured); and `checked`. Beside those, each state's `title` (its page's
      `notes_link`), `why` (the hand-written ratio note, taken out of
      `standing` and printed with the comparison, and `first`, its
      `ratio_leads`: whether it opens the comparison) and `parts` (each part's
      `key` and `heading`, in the order the page prints them, leaving out
      a part with nothing to say); `comparison.leads`, the sentences that
      open the comparison: per measure, the side of the band most months
      are on with how many ("more than 2 percent from FNA's in 42 of the 44
      months ..." where most are outside, "within 2 percent ... in 55 of the
      75" where most or half are inside), or the same or within the largest
      difference in every month, with the side of FNA's count where no
      chart is drawn, said once of both measures where the two read the
      same (`pages.lead_claim`, `pages.side_clause`, `pages.leads`);
      `outside_lead` over more than three months then says how many,
      from when to when and how far they ran; each measure's `chart`
      carries `drawn`,
      and a chart not drawn has no `note`. `index` (decided 2026-12-04):
      its `heading`, the home block's `difference_heading` and
      `difference_note` (without its first-release sentence, which the
      general note above the table makes, and with one saying which count
      the sentences are about), `short_heading`, and `rows`, one per state
      with notes in order of name, each its `source_id`, `name`, `anchor`,
      `difference` (the home row's `fna_difference`, the same object),
      `opens_on`, `short` (the state page's `comparison.short` for the
      measure it opens on) and `short_measure` (that measure's noun where
      it is not the one the note names, else null). `elsewhere`: the line at the end of a state's notes, as parts
      with an `anchor` where they link (`""` for the top of `#/notes`).
      `known-issues.json` is still built beside it, and no page reads it.
  - `manifest.json`: the provenance block and every file a full `site data`
    build wrote (the TopoJSON under `geo/` is `site geo`'s and is not listed). Every file carries the same `built_from` block: the panel's
    hash, each source's vintages in the panel, FNA's data-as-of date and
    the date each state's sentences were checked.
    The manifest also carries `citation`, the how-to-cite line every
    footer prints, read from `CITATION.cff` at build time, so the DOI
    reaches every page once it is added there (2026-11-03). Its `no_page`
    names the panel states the page leaves out (Georgia), each with its
    name, the reason, its counties, its measures and its first and latest
    months, which the release notes count and list (2026-12-04). Its
    `license` is the footer's license sentence (`text`, with the `link`
    text in it and its `url`), refused when `CITATION.cff` lists a license
    the sentence does not name. Its `links` give where the page's links to
    source files and the methods go on GitHub, and on the deploy that it
    is the deploy (*Links out of the page*, below). The footer also gives the contact address,
    `nathan@snapcountypanel.org`, and the link to the report form (*Reporting a
    number*). The citation and the license are printed there only, on the
    home page too.
- **Segments.** A state's `after_series_break` months are a new series,
  drawn from their own first usable month (Alabama from May 2026), and its
  `before_series_break` months are not
  drawn. Each month's change is from the base of its own segment, so the
  page draws each segment as it comes. The headline is about the segment
  holding the latest month; a state whose latest segment does not start at
  July 2025 (Alabama, after its break, and Oregon, whose series starts in
  August 2025) carries `baseline_is_2025_07: false` and no change in the
  state file's `headline` and `units`, though the ratio at the latest
  shared month is given; the page's own blocks (`page.by_measure`) print
  the twelve-month change where it can be printed, as Oregon's does. The
  headline's latest month skips event-flagged months (*Months*).
- **Geometry.** `snap-panel site geo` (built 2026-10-23) writes the
  state's units as polygons, `data/site/geo/<st>.topojson`, from the Census
  2025 cartographic boundary file (1:500,000, source `census_cb_county`,
  NAD83, not reprojected: the offset from WGS84 is a meter or two),
  dissolving member counties for multi-county units
  (`crosswalk/members.py`), with a sidecar naming the units left off the
  map and the boundary file's hash. The TopoJSON stores each
  shared border once and is quantized to a million steps across the
  state (about 1.4 m in Texas), with every ring rewound to d3's winding;
  the 22 states of October 2026 were 3.5 MB against 12.8 MB as GeoJSON, and each feature
  keeps its properties (`units`, `name`, `county_fips`,
  `member_county_fips`, `combined`). The page reads it with
  `topojson-client` 3.1.0 from jsDelivr. `site data` checks that every
  place unit is in a feature and every off-map unit in the sidecar.
- Every number in a JSON file is a value from the panel or a difference of
  two such values (a change, a deviation, a ratio), or a share or rate
  built from them whose formula the dictionary gives. The one exception
  is North Carolina's timeliness panel, read from the interim mechanism
  table `nc_mechanism` (decided 2026-10-23, *Applications and closures*;
  California's left the exception on 2026-12-04). `tests/test_site_data.py`
  rebuilds one state and compares it byte for byte with a full build, and
  changes one panel cell and checks that exactly the numbers it feeds
  move, so the contract test cannot pass by reading its own output. The
  output is deterministic (sorted keys, floats to six places, no
  timestamps): a rebuild on unchanged inputs writes identical bytes.
- `data/site/` is gitignored like the other outputs and built before the
  deploy (`scripts/refresh-site-data.sh`, run by the post-merge hook;
  `scripts/deploy-site.sh` uploads a build only when
  `data/site/built-from.json` names HEAD); the published Parquet is the same `panel.parquet` the JSON was
  built from, with its hash in every footer. A full `site data` copies it
  and `fetch_log.jsonl` into `data/site/`, writes the panel as CSV beside
  them (`panel-csv.zip`, one file per state, decided 2026-12-22;
  `site/csv_zip.py`) and lists all three in the manifest
  under `downloads` with bytes and hash, and the page links those copies
  (the footer's hash is the link), so a deploy is `site/` and `data/site/`
  and nothing else (decided 2026-10-29). A release (`scripts/release.sh`,
  `docs/BUILD.md`) is a dated snapshot of the same files under a tag.
- **Links out of the page.** Two kinds of link lead out of `site/` and
  `data/site/`, to an archived source file (the month tables' Source file
  column, a table's note naming its one file, and the sentences naming
  FNA's file under the home page's chart and table and a state's month
  table) and to `docs/methods.md` (the home page's *Get the data*). The
  deploy holds neither. On the deploy a source file links to the archive
  repository on GitHub at the archive commit the build read, and the
  methods link to the code repository on GitHub at the commit the build
  was made from; served from a checkout,
  the links open the local copy; and while the archive repository is
  private, a page with source links says in one line that the archive
  opens with the dataset's release (decided 2026-12-04). Built so:
  - *The addresses.* A source file is
    `https://github.com/nathancrtr/snap-county-panel-sources/blob/<archive commit>/<path less data/raw/>`,
    each part of the path escaped (file names in California, Indiana,
    Kansas and Massachusetts carry spaces, and one in Texas an "="). The
    archive commit pins the address to the bytes the build read; a
    rewrite of the archive's history would end every address published
    before it. The methods is
    `https://github.com/nathancrtr/snap-county-panel/blob/<commit>/docs/methods.md`,
    at the commit the build was made from, the one
    `data/site/built-from.json` names and the deploy and a release are
    of, so a reader opens the
    methods that describe the numbers on the page; the methods on `main`
    may describe a later panel (decided 2026-12-11). The deploy and a
    release refuse a HEAD that is not on origin, so GitHub holds the
    commit. A row with no archive path has no link, as before, and a name
    with no address to link prints as text.
  - *Where the addresses come from.* A full `site data` writes them to
    `manifest.json` as `links`: `archive`, the address a path under
    `data/raw/` is added to (the commit checked out at `data/raw`, which is
    what the build read, and the repository `.gitmodules` names), `code`,
    the one a path of this repository is added to (`CITATION.cff`'s
    `repository-code`, at the checkout's HEAD), and `archive_note`. Where
    a tracked file differs from HEAD, or HEAD cannot be read, the build is
    of no commit, `code` is null and the build says why. Where the archive
    commit does not hold, as committed, every file the JSON links (a fetch
    not yet committed to the archive), or `data/raw` is not a git checkout
    of its own, `archive` is null and the build says why; the page then
    links those files only where it is served from a checkout.
  - *How the page knows where it is.* `scripts/deploy-site.sh` refuses a
    build whose `links` do not name the code repository at HEAD, or name
    another archive commit than the one HEAD pins, and adds `"deployed": true` to `links`
    in the copy of `manifest.json` it uploads; the checkout's own manifest
    is not changed. A release's `SHA256SUMS` is of the checkout's copy, so
    the copy a deployed page serves differs from the released file by
    `links.deployed`. A page whose manifest says so
    (`site/links.js`, `linkPlan`) links GitHub and makes no request
    outside `site/` and `data/site/`. Anywhere else it asks once per page
    load, after the manifest has loaded, whether a local copy answers
    beside it: a HEAD request for `../data/raw/fetch_log.jsonl` and one for
    `../docs/methods.md`, each counted only when it answers 200 with
    something other than HTML (a server that answers every address with
    the page has no copy) within 1.5 seconds. A copy that answers is
    linked, otherwise the manifest's address, and with neither the name
    is printed without a link. So a checkout served without its archive
    links the archive on GitHub, and the page reads no hostname.
  - *The archive's line.* Where a page's archive links go to GitHub it
    prints `archive_note` once: under the country chart's source on the
    home page, and above a state's or a county's month table, where a
    reader meets the first source link. The sentence is `ARCHIVE_NOTE` in
    `src/snap_panel/site/words.py`, read by the build's check for banned
    words; at the dataset's first public release it is set to None
    (`docs/BUILD.md`, *Releases*), and the page prints nothing in its
    place.

Size, as built on 4 December 2026: 2,256 units. The state files are
5.2 MB together (New York's, from January 2002, is the largest at 364 KB)
and `national.json` 523 KB. The unit files are 158 MB (81 MB for 1,698
units, 62 MB before each measure had its own
path, 93 MB with the `path` alias, removed 2026-10-23): New York's run
from 2002 and are the largest, 268 KB a county at most, and a California
county is about 36 KB. Indiana's 2,478 `not_reported` persons and
households rows for counties the archive has no report for have no raw
file and no archive path. Nothing needs a database in the browser.

## Tooling

*Rewritten 2026-12-03.*

- **Rendering.** A static site under `site/`: plain HTML, CSS and ES
  modules, no build step. Observable Plot 0.6.17 for the charts, D3 7.9.0
  for scales, the Albers projections of the state maps and CSV, and
  topojson-client 3.1.0, all pinned from jsDelivr. `route.js` reads an
  address (which view, and on the notes page which state's notes), and
  `tests/test_site_route.py` runs it under Node; `app.js` builds the
  pages, `charts.js` draws the charts, keys and maps,
  `table.js` the tables, `tiles.js` the home page's tile map, `format.js`
  formats numbers and months, `report.js` writes the report email, and
  `links.js` decides where a link to a source file or the methods goes
  (`tests/test_site_links.py` runs it under Node).
- **Not used.** Observable Framework, proposed on 2026-10-23, was not
  adopted: the site needs no build. Nor DuckDB-WASM or Mosaic in the
  browser: the reader does not run queries, and the researcher has the
  Parquet. No county choropleth of the country. No CMS.
- **Checking a render.** Before a screenshot is shown or a page shipped,
  which branch it came from is stated, and the home page, the notes page
  and every state page are opened at 1280 and 390 pixels wide, with
  county pages chosen to stress the template (the largest and smallest, a
  row that is not a place, a combined row, New York City, a county in a
  state with a break, one with missing months), the three applications and
  closures pages and both themes. The check reads each page's text for
  `NaN`, `undefined`, `null`, a flag's code name and the words the site
  does not use, and measures that nothing is wider than a phone's screen.
  A page is checked in the browser, not by reading its code.

## Open dependencies, in the order to take them

Items 1 to 6 were closed by 2026-10-29 and are kept as history.

1. **The FNA vintage.** Done 2026-10-23: a second vintage was archived
   and compared (`docs/notes/fns-vintage-2026-10-23.md`). The preliminary
   and initial labels followed (`fns_preliminary`, `fns_initial`).
2. **Multi-county polygons.** Done 2026-10-23 (`site geo`, above): every
   county in a panel state is drawn exactly once.
3. **Texas.** Done 2026-10-23: the dashboard months from September 2025
   are in the panel, one series with the Wayback months before them
   (decided 2026-12-01).
4. **The waiver file.** Done 2026-10-23. The page no longer draws waiver
   rules on the state charts; the applications and closures page prints
   the data's waiver sentence.
5. **Missouri's and Oregon's adults and children.** Done 2026-10-23, as
   derived measures flagged `derived`.
6. **Going public.** Decided 2026-10-28 and built 2026-10-29: the
   repository goes public with its README, dictionary and licenses, and
   the downloads sit beside the JSON.

## Not in v1, recorded so it is not folded in

- A narrative layer.
- Any model or estimate.
- Benefit dollars in any form.
- The FNA bi-annual county file as a layer for the non-panel states.
- Two vintages of a series on one chart.
- An embed endpoint, a per-chart permalink or an SVG download. Every
  table downloads as CSV, a chart's months among them; a section's
  address is `?chart=<id>`.
- A sparkline column in the county table, and a page for a state with no
  county data (decided 2026-12-03).
