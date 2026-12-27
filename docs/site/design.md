# The site's design

What snapcountypanel.org is for, what each page does, and the rules every page keeps. It was cut
from about 19,000 words on 2026-12-22; the earlier text, with every superseded decision, is in this
file's git history. The files the pages read are described in `docs/site/data.md`.

Decisions are Nathan's unless listed under *Built, not yet ruled on*. When one changes, edit the rule
here and its reason; do not add a dated section beside it. A rule that code or a test already states in
full belongs there, and this file only points to it.

## Who it is for

One site serves three readers. Each finds the count first and the full account of it one link away.

- **A curious reader** wants the number for their own place.
- **A journalist** wants a number to quote and the sentence that keeps them from misquoting it.
- **A researcher** wants the data, its dictionary, and the file behind each figure.

The general reader comes first on the pages, because the repository already serves people who know they
want a dataset. What sets the site apart from the existing trackers is that it is county by month and
that each number can be followed to the file it came from. FRAC's tracker (`frac-tracker`) and KFF's
indicator (`kff-snap-indicator`) stop at the state, and FRAC's county map (`frac-county-map`) uses
five-year survey rates.

## The pages

Each page has a path (`/state/oh/`). Every page but the report form is also written as HTML that needs no
script, and the script draws over it. Where the script cannot draw a page, because its data did not load,
the HTML stays; Not found is for an address with no page, and for one whose HTML the browser was not served.
The header has the site's name, three links and a search box, and the footer has the citation, the license,
the report link and the panel's hash. The home page has neither the header's box nor the footer's citation,
since both are in the page, and a county's page has its citation in the box at its end.

The header's box finds what the home page's does, from the same index (`placeBox`, `finder.js`). A county, a
state or a city opens the one page that counts it, and a city's county says first that it is the city's
county and the count is all of it. A name with more than one such page (Albany, Oregon) or none (a county
of a state with no county counts) is answered by the finder on the home page. A tribe's caseload is found
by name though it is on no map (`counted_apart` in `finder.yaml`).

### The home page

`/`. Its main job is finding a place, and along the way it shows what the dataset is and how far it
reaches. In order: what the dataset is; the finder beside a map of coverage; the table of states with a
bar of the months held; the states with a total only; one state's report with a figure marked, and the
steps from it to the site; and *Get the data*.

- The map shows coverage in one blue and nothing else. It is not shaded by a share, a count, a change or
  a start year, because a shade is read as a level whatever the key says.
- Choosing a blue state opens its page, as choosing a county on a state's map does. A state with no page
  is answered in place. Over a state, the map says what the finder answers for it. A line under the map
  says that a state can be chosen. The counties' borders are a picture, since almost none is large enough to hit
  at that size.
- The page opens on an example answer, labeled as one. A phone leaves it out, so that the box and the
  map share the first screen.
- `scripts/share_image.py` draws the picture a shared link shows, from the same map. Run it when a state
  joins or leaves the panel. It has no count in it, so a new month leaves it right.
- `scripts/source_example.py` draws the pictured report. The build stops if the panel no longer gives
  the figures it shows.

### The finder

A place typed is answered on the home page: its count and month, at most one qualification,
the source and the day its file was archived, and a button to its page, right under
the count, that names the page it opens. `site/finder.py` writes what it
says.

- The count's sentence is the one on the place's own page, so the two cannot differ.
- Only the first qualification that applies is printed, in this order: the figure is in doubt; another row
  holds people of this county; the count covers several counties, or is one of two offices'; the state
  counts some people in no county.
- What was typed and what is answered are told apart. Detroit gets Wayne County's count, and a sentence
  says so.
- Cities are those of 25,000 people or more in the Census estimates, with the towns of the states whose
  towns govern as cities do.
- A county with no count here says why and gives the state's.

### A state

`/state/<st>/`. The way into one state's counties. *Approved 2026-12-22 as a wireframe and built the
same day (`buildState`; its sentences and its map's steps are `page.screen`, `docs/site/data.md`).*

- **First screen:** the state's count with its month and share of residents, the change in a sentence, and
  the source. Beside it is a county map whose counties open their pages. A state with charts of
  applications links to them here, and lists each in a section of its own after the monthly chart.
- **The county table** comes next, with every county, office or region, and can be sorted and filtered.
  Rows that are not places are listed apart, under what they are.
- **The map is shaded by share of residents** in five steps, the same for every state: under 5, 5 to 10,
  10 to 15, 15 to 20, and 20 percent or more. Scales fitted to each state's own range had to be learned
  again on every page. Each step in the key gives its number of counties, and choosing it lists them in the
  table and outlines them on the map. A shape two offices serve does the same for the two. A
  county with no share, or whose count is in doubt, is hatched. The measure is settled for now: one color,
  or another measure, may replace it.
- **Then** the chart, every month with its source, and how the counts were checked: against FNA's state
  total, against its county counts for January and July, and against the state's own printed total where
  that differs from the sum of its counties.
- There are no lists of the largest and smallest changes. They tell a story the page does not need, and
  sorting the table answers the same question.
- A state without county data has no page. Neither does Georgia, whose source counts households only.

### A county or office

`/unit/<st>/<id>/`. The full answer for one place. *Approved 2026-12-22 as a wireframe and built the same
day (`buildUnit`; its sentences are `page.screen`, `docs/site/data.md`).*

- **First screen:** the count with its month and share of residents, at most one qualification, the change
  beside the state's, why July 2025 is the comparison month, the source with the day it was archived, and
  a small map marking the place.
- **Then** one chart with every measure and a view compared with the state, every month with its source,
  how the count was checked, and a small box with the downloads and the citation.
- The view compared with the state always starts at the month its title calls 100.
- Choosing a measure changes the chart alone. The first screen always gives people.
- Two figures or more to compare are a table, and one is a sentence.
- The map marks where the place is and shades nothing, so it needs no key. Its other places open their pages.
- FNA's county count is shown only where both counts cover the same places. Where it cannot be compared,
  the page says why.
- Nothing about neighboring counties: the page is for going deep on one place.
- **What the count leaves out** is said in its second sentence where another row holds people of the county
  (`left_out` in `state-notes.yaml`), and so is **a figure in doubt** (`latest_doubt`). A county that
  evidence places under another row has no share of residents.
- **A standing fact of one county alone** that no flag's words say (`row_notes`) is said below the table, under
  *About these counts*, after what is true of every month. It is not on the first screen.

### Applications and closures

`/state/<st>/flows/`, for the three states whose sources print them: Louisiana, California and North
Carolina. Statewide only. `site/mechanism.py` has the rules for what is drawn, and the notes
`docs/sources/la.md`, `ca.md` and `nc.md` have the facts about each series.

- The charts show levels, as counts or shares. A change from July 2025 means little for a small category.
- Axes start at zero, and each chart runs from its own first drawn month to its last.
- A month some counties did not report is a gap, and so is a month with a copied row. A wrong figure in
  one line leaves a gap in that line alone, but drops the whole month from a stack.
- Categories are named as the source names them.
- FNA publishes none of these series, so nothing here is orange.
- California's applications and caseload start in July 2025, because Alameda did not report before then.
- Timeliness has no FNA counterpart. North Carolina's is the one series read from outside the panel.

### Notes on the numbers

`/notes/` and `/notes/<st>/`, the one full account of every caveat. A state's notes start with how its
count compares with FNA's and why, then what is counted, standing notes, dated events, and the months.
The ratio to FNA is charted only where some month is outside 98 to 102 percent; elsewhere a sentence
says it. `/notes/` has the notes that hold everywhere, an index of the states, and the glossary, which is
the one place on the site a flag's code name appears.

### Addresses

Every address the site has used still works (`site/route.js`): the hash addresses from before
2026-12-18, `?chart=<id>`, and `?measure=<key>`. Any other address shows Not found. An id that would
need escaping in an address stops the build.

### Reporting a number

`/report/` fills in an email that the reader sends from their own mail app. The site has no server, and
the people it is for do not open GitHub issues. The page makes no promise about when a reply will come.

## What the pages say

- **A sentence is data.** Python writes every sentence, label and caption, and the pages print them. The
  script and the plain HTML therefore say the same thing, and tests can read it. The build refuses a flag's
  code name and the words in `BANNED` (`site/words.py`).
- **The headline** is the latest month with a complete count and no one-month event. A state's is the sum
  of its rows, the figure compared with FNA's and the one its table adds up to. Where the state prints a
  different statewide total, its page and its notes say so.
- **A change** is from July 2025 or from twelve months earlier, and names both its months. It is not given
  when either month is missing, incomplete or a one-month event, or when the count shifted between them.
  That holds at the shutdown month's anniversary too. `site/pages.py` has the full rule. A jump or dip that
  one county alone carries is that county's event and not its state's.
- **July 2025 is fixed.** It is the month a federal law tightened SNAP's work requirement, and the redesigned
  pages say so. A reader cannot choose another.
- **The comparison with FNA** is one computed sentence about the latest month both have, and one
  hand-written sentence of 20 words or fewer (`short` in `state-notes.yaml`). The build checks its figures
  against the series exactly: a sentence that says "every month" must hold in every month.
- **Every figure leads to its file.** The monthly tables link the archived file each month was read from. A
  source's months can come from many files, so no page gives one date for a source (issue #19 is open).
- **Words, not schema.** Flags are said as phrases. "Row", "break" and "series" are avoided in sentences a
  general reader meets.
- **Names.** Lists give a county's bare name, and keep the Census's word where two places would read the
  same (`pages.list_names`).
- **First views stay short.** A new caveat goes on the notes page. It reaches a first view only where a
  reader quoting the number would otherwise say something false, in 25 words or fewer, and it should
  replace a sentence. The sentences on what a count leaves out were added without replacing one, because
  the figure misled without them.
- **A sentence that is the same on every page** goes low on it, in small text.

## Charts, maps, and tables

- **Color.** A state's own count is blue and FNA's orange, on every page and in both themes. Gray is
  context. Color carries a quantity or a state of the data and is never the only sign of it.
- **Charts** draw counts from zero, with the shutdown months as a band and July 2025 as a rule. A month
  with no usable count is a gap, and no line is joined across a shift in the count. A one-month event is
  drawn and labeled. FNA's first releases are hollow points.
- **Compared with the state,** a county and its state are each indexed to 100 at the first month both are
  drawn that is not a one-month event. Every point is a change from that month, so a distorted one would
  distort the whole line.
- **Tables** run the page's length, show their first rows and a button for the rest, sort by their
  headings, and download as CSV with every note on every row. One row of data is a sentence, unless a
  table is clearly better.
- **Every chart and map has a table** with the same figures. Where one file holds every month, the note
  above the table links it once.
- **Keyboard and motion.** Every control works by keyboard with a visible focus ring, and a map is one tab
  stop. Nothing moves unless the reader asked for it, and nothing animates under `prefers-reduced-motion`.
- **Layout.** IBM Plex Sans, tabular figures, hairline rules, and text at 4.5:1 or better in both themes.
  No cards, shadows, badges, pills, icons or gradients. The one tinted box is *Use this data* at the foot of
  the state and county pages, which is nearly the same everywhere and should weigh less than the figures.

## What the page must never do

- Split a count that covers several counties among them, or draw one of those counties as if it had its own
  count.
- Give a change without its two months, or a count without its month.
- Rank the states, or counties of different states, by a count or a share of residents, or put them on one
  shaded map. States count different things, so a level in one is not comparable with a level in another
  (`docs/methods.md`). *Exception:* the state pages' maps all use the same five steps, so two pages can be
  set side by side. Each says its shares cannot be compared with other states', which is enough for now.
- Offer another month to compare with.
- Show zero for a missing count, or draw a line across a gap.
- Compute a number or write a sentence in the browser that a reader could quote.
- Print a flag's code name outside the notes page's glossary.
- Show two editions of one series on a chart without saying so.
- Say why participation changed. A sentence that a cause is unconfirmed, or that explains an accounting
  difference between two counts, is allowed.
- Print benefit dollars, or anything estimated.

## Considered and turned down

- **A national county map of change.** Most of the variation is between states, and the smallest counties
  swing the most.
- **A state map shaded by change,** from twelve months earlier or from July 2025, drawn until 2026-12-22. It
  tells a story, and three states have no change to shade.
- **A dashboard of filters, or a choice of comparison month.** Each reader would leave with a different
  number.
- **Python as the only renderer.** It is the right end state, but it would rewrite most of `site/app.js`.
  The cost is that each page is laid out twice, there and in `site/front.py`.
- **Rendering in a headless browser at build time, or in the Worker.** The first puts a browser in the
  build, and the second is a billed script.
- **A framework, or a database in the browser.** The site needs no build step, and researchers have the
  Parquet.
- **The ratio to FNA beside the headline.** One headline number is easier to quote.
- **A "California less Alameda" series** to give its applications a year before.
- **Left out so far,** and not to be added in passing: an embed, a permalink for each chart (`?chart=<id>` leads to
  its section), an SVG download, and FNA's county file for the states outside the panel.

## Built, not yet ruled on

These are in the code and were proposed to Nathan without an answer. Treat each as a question.

- Going back returns the reader to where they were on the page (`keepSpot`).
- Only some notes about single rows appear in a state's monthly table; the CSV has all of them
  (`pages.READ_FACTS_KEPT`).
- A county's table names the measures a note is about, and says a note on the whole series once
  (`words.SERIES_SAID_ONCE`).
- The compared view covers the latest series only. Starting again from 100 after a shift in the count would
  draw the shift as no change.
- Massachusetts's withheld counts are described as counts, not people, and have no compared view.
- A glossary term is the phrase the tables print, word for word (`words.glossary_term`).
- An event in a state's notes must say more than its heading (`pages.restates`).
- Months a source itself qualifies are outlined on the applications and closures charts
  (`pages.PANEL_MARKS`).
- A row that is no place can have its own sentence on its source, where the state's would misdescribe it.
  Only Connecticut's two do (`row_source_not_places`).
- North Carolina's weekly points sit on each week's last day.
- The report form lists Georgia's counties.

## Checking a render

- The pages share one stylesheet, one script, and one set of sentences. After a change to one kind of page,
  compare every other kind with the version before it, element by element, and read what the notes, the
  documents, and the downloads say about the page that changed. The home page's three steps were broken for a
  day in December 2026 by a class name on the state page, and every check of a single page passed.
- Say which branch a render came from before showing it.
- Open the home page, the notes, every state page and the three applications and closures pages at 1280 and 390 pixels wide, in both themes. Add
  county pages that stress the layout: the largest and smallest, a row that is no place, a combined row,
  New York City, a state whose count shifted, and one with missing months.
- Read each page's text for `NaN`, `undefined`, `null` and code names, and check that nothing is wider
  than the screen.
- Test hovering with a real pointer. A scripted event missed outlines that never cleared.
- Check in a browser. Reading the code is not a check.
