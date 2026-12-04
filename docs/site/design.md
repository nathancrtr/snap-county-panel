# The public page (design)

Drafted 2026-10-23, from a design discussion that fixed the four decisions
below. The page is how the panel is read without code: a static site a
journalist, a researcher or a curious reader can open to see what the
panel holds, by place and by month. Its data is built (*Data contract*),
and so is the page (`site/`, built 2026-10-23 and 2026-10-24). Decisions
are Nathan's unless marked *proposed*; a proposed item is a question until
he answers it. This note is the place to change a rule.

## Decisions (2026-10-23)

| Decision | Choice | Ruled out |
| --- | --- | --- |
| Shape | A time-first hierarchy: the national path, a tile grid of the 51 jurisdictions with a sparkline in each, a page per state, a page per unit. Each level's chart is drawn against the level above | A national county choropleth as the entry (29 states have no county series; 82 percent of the county variance is between states; the smallest counties swing most); a dashboard of filters |
| The headline number | Both series, always: the state's own and FNA's drawn together, the ratio printed beside them | The state's series alone (Arizona reads −48 and FNA −52); FNA alone (then the county views disagree with their state's headline in Michigan and Arizona) |
| Scope of v1 | A descriptive explorer: counts, paths, flags, provenance, download | A narrative layer; anything estimated rather than counted; benefit dollars |
| Hosting | A static site with its data public: the per-state JSON the page reads and the Parquet it is built from | A server; a private preview tier (the repo goes public, or the data is mirrored, when the page does) |

## Decisions (2026-12-03)

Nathan reviewed mockups of a restructured page on 2026-12-03 and ruled on
them. Each of the six decisions replaces part of what stands in this note.
The sections that describe the three levels (*The object is a path*, *The
three levels*, *Mechanism panels (v1.1)*, *Encodings*) still describe the
page as built, and are rewritten with the pages. The data the new pages
read is built (*Data contract*: `page`, `flows`, `home` and `notes.json`),
beside everything the page as built reads, which is unchanged.

| Decision | Choice | Replaces |
| --- | --- | --- |
| 1. Counts first | State and county pages lead with the latest count and its month. Two changes are always printed with their months: from twelve months earlier, and from July 2025. No control chooses a baseline. July 2025 is a named comparison | The path as the object and July 2025 as the frame of every chart (*The object is a path*); "Move the baseline" in *What the page must never do*, of which "not a control on the page" stands |
| 2. A state page is a reference and an index | A reference for the state's own series and an index to its counties, in this order: headline, comparison sentence, chart, county table, map, the state's month-by-month table with a source file per month. The application and closure charts (Louisiana, California, North Carolina) move to a page of their own. Flag months, fetch dates and long notes move to the state's section of a notes page | The reading order of *Level 1: a state*; the panels on the state page (*Mechanism panels (v1.1)*, *Where and what*), whose rules for what a panel draws stand |
| 3. FNA's count is on every state chart and out of the headline | One headline number, the state's count. The comparison with FNA is a sentence | "The headline number" of 2026-10-23, for the headline: the ratio is no longer printed beside it. Both series are still drawn together |
| 4. The notes page is the one full account of each state's caveats | It replaces the known-issues page. A state page keeps only what changes a number a reader would quote. A new caveat goes on the notes page; it reaches a first view only when a reader quoting the number would otherwise say something false, in 25 words or fewer | The known-issues page (2026-11-03) and the standing notes under a state's path |
| 5. Words, not schema | A flag's code name (`fns_gap`, `month_end_count`) appears on the page only in the notes page's glossary, in parentheses, and in the downloads. Everywhere else a flag is a phrase in words | Flags printed by code name with a legend (*Encodings*, *Flags*) |
| 6. The home page | Says what the dataset is, gives a line of coverage facts, a search box, the national chart as a count, and a table of all 51 that doubles as the coverage table. The tile map stays, below the table | The order of *Level 0: the country*: the national path as a percent change and the tile grid as the entry |

Rules that follow from them, which `site/pages.py` and `site/words.py`
hold and `tests/test_site_pages.py` tests:

- **The headline month** of a series is its latest month that has a count,
  is complete and carries none of the four one-month event flags
  (`periods.BAD_END_FLAGS`). A county's is its own.
- **A change** is from twelve months before the headline month, the same
  calendar month a year earlier, and from July 2025; in July 2026 the two
  are one. It is not printed, and a dash stands in its place, when either
  month has no count or an incomplete one, when either is a one-month
  event, or when a series break falls between them, and the reason is said
  in words once.
- **The comparison with FNA** is one sentence about the latest month both
  have a count for that is no event in the state's series: FNA's count,
  whether that month is FNA's latest, whether it is a first release, and
  how far the state's count is from it. A second, hand-written sentence of
  20 words or fewer follows where the state has one
  (`docs/site/state-notes.yaml`, `short`), its figures checked against the
  series at build time.
- **Agreement** between the two counts is computed per measure and said as
  it is: the same in every month both have published, or within the
  largest difference rounded up to a tenth of a percent. It is stated over
  three windows, each named where it prints. A state page's
  `page.by_measure.<m>.agreement` covers the months its chart draws (the
  series the headline belongs to); the notes page's
  `notes.json states[].comparison.by_measure.<m>.agreement` covers every
  month both have published; the home table's `against_fna` covers the last
  twelve of them. Where two of them differ for one state (Illinois, whose
  chart draws from July 2025 and whose notes cover its earlier series too),
  each sentence names its months.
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
  (`short`, `ratio_check`) is compared with the series exactly: "up to 2
  percent" fails at 2.04, and a sentence that says "every month" must hold
  in every month the two counts share, but the months it names.
- **A sentence is data.** Every label, caption and paragraph the new
  pages print is built in Python and carried in the JSON. The build
  refuses one that carries a flag's code name, "unit", "jurisdiction",
  "funding lapse" or "flagged", and a flag with no phrase in
  `site/words.py` `FLAG_PHRASES`.

## Who it is for, and what each gets

Three readers, one page. The hierarchy serves them in order of how far
they scroll.

- **A curious reader** wants the national path and then their own place.
  Level 0 is the path and the tile grid; a search box or a click on a tile
  takes them to their state and from there to their county.
- **A journalist** wants their state, one number with its caveat, and a
  chart to embed. The state page carries the number both ways with the
  ratio, the lapse band and the state's waiver-end month, and every chart
  has a permalink and an SVG download so it can be embedded or redrawn.
- **A researcher** wants the data, its dictionary, the flags and the file
  behind each cell. The download block at the foot of every page gives the
  panel Parquet, a CSV of the page's own table, the data dictionary and
  the fetch log; a unit page links the archived raw file (and page, where
  the parser records one) each month's value was read from.

Provenance is what distinguishes this page from the existing trackers
(FRAC's is national and state, January 2025 on, graphs and a table; KFF's
is FNA fiscal-year averages with table, map and trend views; FRAC's county
map is household participation rates with a metro, small-town and rural
grouping). None is county by month, and none shows a reconciliation flag or
the source file. A number that can be followed to the PDF page it came from
is the page's claim to be trusted.

## The object is a path

The page draws a series from the fixed July 2025 baseline
(`panel.BASELINE_MONTH`), with the level above it in gray for comparison,
and a county's change beside its state's, so a reader sees the county
*relative to its state* and not on its own.

A single end-month snapshot bakes in a baseline and an end, and that
choice moves Arizona's headline between 48, 52 and 55 percent. The page therefore shows the path and lets the
reader read the change off it; the one number it prints is the change from
July 2025 to the latest complete month, with both months named beside it.

**Months.** The x axis runs from January 2025 to the latest month any series holds. A
series is drawn only over its complete months: not `partial_month`, not
`not_reported` in every unit. A series break cuts a series into segments
(decided 2026-10-23). Months before a break that precedes the baseline
(`before_series_break`, Illinois before July 2025) are never drawn. Months
after a break that follows the baseline (`after_series_break`, Alabama from
May 2026) are a segment of their own,
drawn from its first complete month; the months before such a break are
drawn from July 2025 as usual. A segment's base is July 2025, or, where
July 2025 is not complete, its first complete month after it (Oregon from
August 2025), never a month before July 2025. A series whose current
segment has no July 2025 base is drawn in the same style, with the note
the analysis design gives it, and carries no headline change; the ratio
to FNA is still printed. The headline change for a state uses the latest
month *both* series hold, so the two numbers describe the same window,
and never a month either series flags `unexplained_spike`,
`issuance_delayed`, `disaster_period` or `shutdown_nov2025` (decided
2026-10-23): the
headline steps back to the latest clean month, and the flagged month stays
on the path with its flags. A month's `usable` governs drawing; a partial
month has no state value, since its sum is of the units present.

**Measure.** `persons` is the page's series. `households` is a toggle on
the state and unit pages, absent for Pennsylvania. Adults and children are
drawn where the state publishes them (Arizona, Florida, Louisiana,
Michigan, New Jersey, Ohio, South Dakota in the panel today; Missouri and
Oregon once their parsers carry them). Benefit dollars are not on the page.

## The three levels

### Level 0: the country

1. **The national path.** The sum of FNA's 51 jurisdictions, persons, as
   a cumulative percent change from July 2025 by month, with the funding
   lapse (2025-10-01 to 2025-11-12) as a light band over October to December
   2025. One line, one annotation: the
   latest month's change and its date.
2. **The tile grid.** The 51 jurisdictions as a fixed tile cartogram (the
   familiar state-grid arrangement, which keeps neighbors near and gives
   every jurisdiction the same area), one sparkline per tile on the same
   axes, FNA's series in each, the national path in gray behind it. Tile
   fill is the change from July 2025 to the latest FNA month on a
   sequential scale from near-zero to the deepest decline, with a legend
   that names the months. A jurisdiction whose latest FNA figure is
   preliminary (FNA marks them) carries a small mark the legend explains.
   A tile with a panel state series shows a second mark meaning "county
   data inside". Hover shows the state's name, the two numbers and the
   months; click opens the state page.
3. **Coverage, said plainly.** A one-line note under the grid: how many
   states have county series on the page and that the rest have FNA state
   totals only. The FNA bi-annual county file (January and July counts for
   every state) is not drawn in v1; it is the natural later layer for the
   states with no county series and is listed under *Not in v1*.

The grid's sort (by the change to the latest month) is also offered as an
alternative layout, a ranked list of sparklines, for a reader who wants an order
rather than a map.

### Level 1: a state

The page's center. In reading order:

1. **The state's path, both ways.** The state's own series and FNA's
   series, cumulative percent change from July 2025, the national path in
   gray, the lapse band, and a vertical rule at the state's waiver-end
   month and another at its clock month where the waiver file has them
   (`clock.py`, from the waiver table; November 2025 not counted). The headline block beside it: the two changes,
   the window's months, and the ratio of the state's count to FNA's at the
   latest shared month with one sentence from `docs/sources/<st>.md` on
   why they differ where they do (Michigan's Green Book counts those
   eligible for the month; Arizona's DES count drifts above FNA inside the
   window; Minnesota's includes state-funded food). The sentence is
   editorial content kept in the data contract, not generated.
2. **The units' distribution.** A horizontal strip of the state's units,
   each a mark at its own change from July 2025 to the state's latest
   month, sized by baseline persons, with the state's change as a rule
   through the strip. Color is the deviation from the state's change on
   a diverging scale centered at zero. Units under 500 persons at the
   baseline are drawn hollow and are off by default (the analysis design's
   dispersion threshold); a toggle shows them. Hover names the unit and
   its numbers; click opens the unit page. This is the chart that answers
   the reader's question "is my county different from my state", and it
   does so without a map.
3. **The within-state map.** The state's units as polygons, shaded by the
   same deviation scale as the strip, so the two agree by eye. A unit that
   spans counties (an Illinois office, New York City, a Minnesota joint
   agency, Ohio's two combined units) is drawn as the dissolved union of
   its member counties from the crosswalk module, never allocated. Two
   Illinois counties are served by two offices each (Kane by Aurora and
   Elgin, Madison by Granite City and East Alton); each office pair is one
   map feature over both its counties (Kane and Kendall; Madison and Bond),
   colored by the pair's combined change and labeled with both offices,
   while the strip and the tables keep the four offices apart (decided
   2026-10-23, `site/geo.py`; no other state has a shared county). A unit that is not
   a place (`il:specialty`, `mi:unassigned`, `mo:not_available`,
   `mn:other`, `oh:no_caseworker_assigned`, `la:other_virtual`, `al:aesap`,
   `tx:call-centers`, `tx:state-office`, the Wisconsin tribal units, every
   `<st>:state` row) is not on the map and is listed under it with its
   baseline persons, so the reader sees what the map leaves out. A unit
   with no row of a page measure has no record, page or search entry at all
   (Florida's code 99, which holds a few applications and no participation
   count; decided 2026-12-01): it is in the Parquet only. A unit
   whose latest month is `not_reported`, `partial_month` or out of series
   is hatched, not colored. The map is the state's alone; there is no
   national county map.
4. **Adults and children**, where published: two lines, cumulative
   percent change from July 2025, the same axes as the state's path.
5. **The units table.** Every unit, baseline persons, latest persons, the
   change, its flags as words, sortable, with the CSV download.
6. **Mechanism panels** (v1.1, not v1): Louisiana's closures and
   applications, California's applications, caseload movement and
   renewals, and California's and North Carolina's timeliness, under the
   rules in *Mechanism panels (v1.1)* below.

### Level 2: a unit

1. **The unit's path** against its state and the nation, cumulative
   percent change from July 2025, with `households` and adults and
   children as toggles where present.
2. **The monthly table.** Every month the panel holds for the unit, the
   page's measures, the value, the flags as words, and a link per row to
   the archived raw file (and the page number where the parser records
   one). The link is `archive_path`, the stored file the row's
   `raw_sha256` resolves to in the fetch log: the vintage in which those
   bytes were first archived, since the archiver stores identical bytes
   once, so it may predate the row's own `vintage`. The row's
   `raw_sha256` is shown on hover for a reader who wants to verify the
   archive.
3. **The unit's facts.** Its `source_unit_id`, its county FIPS code or
   its member counties, its 2025 population, its participation rate at
   the segment base (`rate_base`, persons over total population, at `base_month`), and the source note's one sentence about the unit if the
   source has one (Cook is one row; New York City is five counties).

## Reporting a number

A reader who thinks a number is wrong reports it by email (decided
2026-11-07): the page has no server, and the journalists and advocates
it is for do not open GitHub issues. The form is its own view,
`#/report` (`site/app.js`, `buildReport`), and asks for the state, the
county or office, the month, the measure and, in free text, what looks
wrong. Its button opens the reader's own mail app on a `mailto:` link
to the contact address, `hi@nthncrtr.com`, with the subject and body
filled from the fields and the address of the view the number is on
and the build's hash added (`site/report.js`, which
`tests/test_site_report.py` runs under Node). Nothing is sent from the
page. Beside the button the address is printed as plain text for a
reader whose browser has no mail app. The page promises no reply time
(decided by Nathan, 2026-11-08): it is one person's project, not an
organization's.

- **Reached from** every page's footer, the state page's headline block
  and units table, and the unit page's chart and monthly table. Each
  link fills the form from the view it is on: a state page gives the
  state and its headline month, a unit page the state, the unit and the
  newest month of its table, the national page its latest month; the
  measure is the one the view's chart shows when the link is followed,
  except beside the headline and the units table, which are persons.
- **The fields are the page's own.** The states are the 51
  jurisdictions; the units are the chosen state's, and a state with
  FNA's totals only has the state as a whole and says so; the months
  are those the state's file (or the national path) holds, newest
  first; the measures are the dictionary's `page_measures`, labeled as
  the charts label them and glossed under the field from its
  `measures`, with "Something else, or not sure" last.
- **The email** names each choice as the page prints it with the
  panel's id beside it (`Adams County FCRC (il:010)`), so the reader
  reads one and the reply can look up the other. The URL follows RFC
  6068: every field percent-encoded, line breaks as CRLF.

## Mechanism panels (v1.1)

Written 2026-10-23, before any panel is drawn. The panels show
how cases opened and closed in the three states whose sources print it:
Louisiana's closures and applications, California's applications, caseload
movement and renewals, and California's and North Carolina's timeliness.
The data-contract fields come next and the panels after them; this section
is the place to change a rule.

### Decisions (2026-10-23)

| Decision | Choice | Ruled out |
| --- | --- | --- |
| The panels | A lean set, statewide: Louisiana's closures by category and its certifications against rejections; California's applications, approved and denied, its entries and exits, and its renewal cohorts; timeliness for California and North Carolina. The rates, shares and reasons go in each panel's table | A fuller set as separate charts (about twelve); Louisiana alone first |
| The form | Levels: counts, and shares where the panel is about a share. Not change from July 2025 | Cumulative percent change, which means little for a share or a small category |
| California's year before | The existing rules hold. Every statewide CF 296 month from May 2024 to June 2025 lacks Alameda (`partial_month`), and the entries and exits break at July 2025, so the applications and caseload panels start in July 2025. The CF 18 renewal cohorts, complete from July 2024 except January 2026, keep their year before | A "California less Alameda" series built for both years; drawing the partial months marked |
| Timeliness | Read from the interim mechanism tables (`ca_mechanism`, `nc_mechanism`), statewide. This is an exception to the data contract's rule that every number is a panel value or a difference or ratio of two, made because timeliness has no panel series and no FNA counterpart to reconcile against | Leaving timeliness out until it can enter the panel; building monthly timeliness into the panel first |

### Where and what

- On the state page of Louisiana, California and North Carolina, after
  adults and children and before the units table, under one heading,
  "Applications, closures and renewals". Each panel has the page's chart
  frame: a title stating the measure and the months in words, permalink,
  SVG download, key, and a table of its months below it with a CSV
  download.
- Statewide only. California's county mechanism counts stay in the Parquet;
  a unit page carries no mechanism panel.
- No FNA line and no orange: FNA publishes none of these series. The
  state's series take the blue family; the color rules in *Encodings*
  otherwise hold.

### Rules every panel follows

- **Axis.** Each panel's chart starts at its first drawn month and runs to
  the page's latest month, with the July 2025 rule, the waiver-end and
  clock rules and the lapse band as on the state's path wherever they fall
  inside it (decided 2026-10-23, after the first render: on the page's
  shared axis from January 2025, Louisiana's and California's CF 296
  panels were 40 percent empty and their bars about 6 px wide on a phone).
  The months before a panel's first drawn month stay in its table. The
  renewal-cohort panel starts in July 2024, so its year before is on the
  chart.
- **Values.** Counts from zero. Shares on an axis from zero to a round
  number above the series' highest value, never cut off at the bottom, so
  a share near 100 percent (timeliness) and one near 8 percent (renewals
  found ineligible) each read at their true size.
- **Numbers computed for a panel.** A share, a rate or a net flow is
  computed in Python, as every other number is, from the panel's counts.
  Each one is glossed in the dictionary with its formula. The page
  computes nothing.
- **Gaps.** A null or flagged-out month is a gap, never zero and never
  bridged. Its flag shows as a word in the panel's table.
- **Partial months.** A month some units did not report is not drawn
  statewide, since the Statewide figure is the sum of the units that did;
  the note under the panel names the months and the missing units.
- **Breaks.** A series break cuts the panel's series into segments: a rule
  at the break month labeled "New series", nothing joined across it, each
  segment drawn from its first complete month.
- **Event months** (`redets_extended_storm`, `source_defect` where a value
  survives, `shutdown_nov2025`) are drawn as on the path: dotted or in the
  band, with the flag glossed in the page's legend. A stacked bar's event
  month is drawn lighter. A `series_break` month is not marked as an event
  on a panel, since the "New series" rule already marks it (found at the
  first render, where Louisiana's October 2025 bar read as a defect).
- **Words.** Categories and reasons are named as the source names them
  ("Procedural Reasons", "Failure to complete redet"). No panel says why
  participation changed. A note may state an
  administrative fact the source prints, such as the storm extension of
  redeterminations.

### Louisiana

1. **Closures by category.** One stacked bar per month, the six
   categories the source totals: earned income, unearned income, other
   eligibility, procedural, sanction, other. Procedural sits at the base
   in the series blue and the other five in neutral steps, in a fixed
   order. The month is the month the closures took effect, one after the
   report month (`closure_effective_month`), and the axis label says so.
   - December 2025 and February 2026 are gaps (`source_defect`): the PDF
     prints one page for both, two reasons apart. The note says so.
   - September to November 2025 are drawn and marked
     (`effective_month_disputed`): the old department's copies of the
     report date those pages a month earlier than the Department of
     Health's file, which the chart follows. The note says so.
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
   2025 is in the lapse band. The October 2025 rule is as above.

### California

1. **Applications, approved and denied** (CF 296). Three lines from July
   2025. The months before are partial (Alameda did not report from May
   2024 to June 2025) and are not drawn; the note says so. The table adds the approval
   rate (approved over approved plus denied) and the procedural share of
   denials.
2. **Entries and exits** (CF 296). Cases added and cases discontinued, two
   lines from July 2025, the first month of the July 2025 form
   (`series_break`): the earlier form counted the caseload on another
   basis and those months are also partial. The table adds the net,
   entries less exits.
3. **Renewal cohorts** (CF 18). From July 2024, by the month the
   households' reports fell due (`cohort_month`): the share of households
   due that did not submit, and the share of those that submitted that
   were found ineligible, SAR 7 and RRR together. Two lines on one share
   axis. The table gives households due and both kinds separately.
   - The latest four cohorts are drawn hollow: outcomes are counted up to
     four months on, so those shares will move when the file is released
     again.
   - January 2026 is a gap: San Joaquin did not report.

### Timeliness

- **California.** The share of applications decided within 30 days and
  the share of expedited applications decided within seven days, monthly,
  as the state publishes them. They come from the dashboard figures in
  `ca_mechanism`, not the panel.
- **North Carolina.** The share of applications processed on time, weekly,
  computed from the state's timely and untimely counts on its statewide
  row in `nc_mechanism`. Each week is plotted at its last day on the
  monthly axis. The table splits expedited from other applications.
- Both carry the note "Published by the state; FNA publishes no timeliness
  figure to compare it with."

### The data contract

Built 2026-10-23 (`site/mechanism.py`): the state file's `mechanism` list,
described under *Data contract* below. Louisiana's panels read the
`la:state` rows, California's `ca:state`, and the timeliness panels the two
mechanism tables. None of this is a unit file, which is why the follow-up's
"`<st>:state` has no unit file" is answered here rather than by giving
those rows one.

## Encodings

- **Series.** The project's chart palette: the state's own series blue
  (`#2a78d6`), FNA orange (`#eb6834`), the level above gray (`#8a8984`),
  the lapse band `#ececea`. The same meaning for the same color on every
  page: blue is always the state source, orange always FNA.
- **Change.** A sequential scale for the tile fill (deeper decline,
  deeper ink); a diverging scale centered at zero for deviation from the
  state in the strip and the map. Color carries a true quantity and
  nothing decorative; the two scales are never used for each other's
  quantity. Terracotta-and-cream and teal-and-white are not the palette.
- **Flags.** A channel of their own, so a flag is never confused with a
  value: hatching on a map polygon and a hollow mark on a strip for a
  month that is `not_reported`, `partial_month`, `before_series_break`,
  `after_series_break` or `suppressed`; a dotted segment on a path for a
  month flagged `issuance_delayed`, `unexplained_spike`, `disaster_period`
  or `source_defect`; `fns_gap` and `fns_benefits_diverge` as text in the
  headline block, since they describe the pair of series, not a point;
  `includes_state_funded`, `month_end_count`, `issuance_month` and
  `pdf_series` as a standing note on the state page, since they describe
  the whole series. `shutdown_nov2025` is the band. Every flag that appears
  on a page is glossed in the page's own legend, in the words the
  reconciliation rules in `AGENTS.md` use.
- **Null is empty.** A missing or suppressed cell is a gap in the line and
  an empty table cell marked with its flag, never zero and never
  interpolated.
- **Keyboard.** The strip and the map are one tab stop each: the arrow
  keys step through the units (the strip in order of change, the map from
  west to east), Enter opens one, and a live region reads it; a skip link
  under the strip goes to the units table.
- **Type and layout.** One typeface, tabular figures in tables, the chart
  title stating the measure and the baseline in words ("Persons, change
  from July 2025"). Phone width: the tile grid becomes the ranked list,
  the strip and the map stack, the table scrolls horizontally. The page
  works in light and dark themes with the same hues.

## What the page must never do

- Allocate a multi-county unit across its counties, or draw a county
  that is only part of such a unit as if it had its own count.
- Show one series where a state has two, or print a change without its
  two months.
- Move the baseline. July 2025 is fixed; other baselines are not a
  control on the page.
- Show zero for a null, or draw a line across a flagged gap.
- Mix vintages inside one chart without saying so (see *Vintages*).
- Carry a causal claim about why participation changed. "Decline",
  "change", "closed", "procedural" where the source codes it; never
  "because" or "caused" about the fall in participation, and never "work
  rules". A
  sentence that says a cause is unconfirmed, or explains an accounting
  difference between two counts (net against gross issuance, an issuance
  month against a benefit month), is not a causal claim and is allowed
  (decided 2026-10-23, after the first render).

## Vintages

The panel keeps every vintage and FNA revises its figures. FRAC's tracker
notes a USDA revision on 22 September 2026 and says figures taken before
it should be revised; the panel's one FNA fetch is dated 2 October 2026
and so should hold the revised numbers, but no comparison has been run.
Rule, *proposed*: the page is built from one named vintage of each source,
the latest complete one, and every page's footer prints the panel hash
and each source's vintage date. A rebuild on a new vintage is a new deploy; the previous
build's data stays reachable at a dated path so a journalist's embedded
number can be found again. Showing two vintages of one series on one chart
is a v2 feature (the hazard table's reason for keeping vintages is that
Georgia's December 2025 figure was cut by 300,000 on revision, and that
is worth showing one day), not v1.

## Data contract

The page reads static JSON the pipeline writes. Python owns every number;
the page computes nothing but pixel positions. Built 2026-10-23:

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
    jurisdictions' FNA series, each with its latest month, change, latest
    status and whether a panel state series exists.
  - `states/<st>.json`: per measure (`persons`, `households`, and adults
    and children where published), the state's own sum of its units by
    month beside FNA's, both changes, the national change, the ratio, the
    reconciliation flag, the month's flags, its segment and whether it is
    usable; the headline block (baseline and latest months, the two
    changes, the ratio, the three sentences from `state-notes.yaml`: the
    `source` line printed under the state's name, then the
    ratio and series sentences); the
    waiver-end date and month and the clock month
    (`clock.py`: `waiver_ends` over `data/interim/abawd_waivers.parquet`,
    so `site data` needs `parse abawd`, and `clock_month`); one record per unit
    (ids, name, FIPS or members, `is_place`; `base_month`, the state's
    segment base, July 2025 wherever the current segment has it;
    `persons_base` and latest persons, change, deviation from the state,
    2025 population, `rate_base` at the base, `small` under 500 persons at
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
    `small`, and `flags_latest` as the union of the units' own. The map
    shades by these; the strip and the tables keep the units apart. A figure
    any unit lacks is null for the whole, and the change needs every unit's
    base and latest rows usable as a single unit's does. `[]` for a state
    with no combined feature or no geo file. `mechanism` (the
    rules in *Mechanism panels (v1.1)*): the state's panels in drawing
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
    from a later break `after_series_break`), and `incomplete` on a
    drawn cohort in the panel's latest four months. A row that is not drawn has every value
    null and keeps its flags, so the page's note can name it. Every value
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
    (FNA's national persons; null for the other measures). So a unit page
    opens one file. (`path`, an alias of `paths.persons` kept for one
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
    jurisdiction (`name`, and `source_id` where the panel has a series,
    else null) and one per unit (`name`, `source_unit_id`, the state's
    name and `counties`, the Census names of the county the unit is or
    the counties it serves). The page filters it by word prefix as the
    reader types, so "Kendall" finds the Illinois office that serves
    Kendall County; a jurisdiction with no page is listed and cannot be
    opened. Written by a full build only, like the manifest.
  - `known-issues.json` (2026-11-03): the page `#/known-issues`, every
    standing caveat in one place. `general` is the hand-written entries of
    `docs/site/known-issues.yaml`, each an `id`, `title` and `text` (a
    backticked word in a text is a flag, glossed in the dictionary or the
    build refuses it; so is an entry missing a field). `states` is one
    record per panel state in order of name, read from its state file and
    computing no flag of its own: `source_id`, `name`, the three sentences,
    `checked` (the notes' date), `pair_flags` (per measure, each `pair`
    flag with the months inside the axis that carry it, as the headline
    block lists them), `series_flags` (as the standing note collects them)
    and `segment` (the headline's `segment`, `baseline_month` and
    `baseline_is_2025_07`, `change_printed`, and `breaks`, each month
    carrying `series_break` with the segment it opens). Each state page
    links to its section (`#/known-issues?state=<st>`) and every footer to
    the page. Written by a full build only, like the manifest.
  - For the restructured pages (*Decisions (2026-12-03)*; rules in
    `site/pages.py`, words in `site/words.py`), beside all of the above,
    which is unchanged:
    - `states/<st>.json` gains `page`: `opens_on`, the measure the page
      opens on (the first of the page's measures the state publishes;
      persons for all 30); `measures`, each with its `key`, `label`, `noun`
      and `clause`, the 15 words or fewer printed beside the measure
      control where the source sets or leaves open who is an adult or a
      child (`site/dictionary.py` `DEFINITIONS`, from which the
      dictionary's two entries are assembled, so the two cannot disagree),
      else null; `row_words`, the state's word for its rows (`one`,
      `many`; `rows` in `state-notes.yaml`, county and counties without
      it), `rows_heading`, `places`, `places_single` and `places_text`
      ("83 counties and 2 combined rows"); `source_sentence`; `rows`, one
      per row in the state file's order with its `name`, `is_place` and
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
      the same shape; `band`, the shutdown's dates; `notes_link` and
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
        `month`, `fns_value`, `state_value`, `difference_pct` and
        `first_release`. A measure FNA does not publish has a sentence
        saying so and no month.
      - `break_month` and `break_sentence` where the series has a break
        (`break` in `state-notes.yaml`, 25 words or fewer, its slots filled
        from the series and refused when the series contradicts it).
      - `agreement`: `kind` (`same` or `within`), `pct`, and the `months`,
        `first` and `last` it covers, the months the chart draws.
      - `chart`: `title`, `note`, `start`, `end`, `since_2023` (whether a
        control for "since 2023" is worth offering), `lines` and `rules`
        (July 2025, and each break). The chart's values are the `series`
        the state file already carries.
      - `months`, newest first: `month`, `state_value`, `fns_value`,
        `difference_pct` (the state's count against FNA's, where the month
        is complete), `notes` (the month's flags in words; a flag on some
        rows only says how many, and an incomplete month how many rows
        have a count, or for Indiana how many of its 92 county reports for
        the month are on file), `rows` and `rows_counted`, `files`, indexes
        into the page's `files` of every archived file the month's rows
        were read from (56 a month in Montana, up to 92 in Indiana), and
        `fns_files`, indexes into `fna_files`. A month with no count on
        either side has no row. `months_note` says
        once what holds for a long run of months (Texas's State Office row
        has no count from September 2025); `months_caption`.
      - `rows`, in the state file's order of units: `source_unit_id`,
        `value` at the headline month, `change_12_pct`, `change_july_pct`,
        `share_pct` (persons only, and null for a row that shares a
        county with another) and `deviation_pts`, the row's change
        less the state's, for the change the map shades by.
        `rows_caption` names the months; `change_columns` labels the
        change columns. No sparkline series.
      - `map`: `drawn`, and when drawn `change_key` (the first change the
        state's headline prints: `change_12_pct`, else `change_july_pct`),
        `from_month`, `to_month`, `title`, `center_pct` (the state's own
        change), `extent_pts` (the 90th percentile of the rows' distance
        from it, rounded up, at least 1), `ticks` and `hatch_label`; when
        not, the `sentence` saying why. `extremes`: the three places
        at each end of that change, each group with the `label` that is
        true of every change in it as printed ("Largest falls", "Smallest
        falls" where every place fell, "Largest rises and no change"). `combined`: for each combined
        map feature, the rows' counts summed and the change from the sums.
    - `states/<st>.json` gains `flows`, null for a state with no panel:
      `title`, `link`, `intro`, `waiver_sentence` (the waiver's end and
      clock month, stated and never drawn), and `panels`, each with its
      `id`, `title`, `labels` (every value it draws or tabulates, named as
      the source names it), `note` (25 words or fewer, `panel_short` in
      `state-notes.yaml`) with `note_anchor`, the id of the paragraph of
      the state's notes section it shortens, `row_notes` (each period's
      flags in words) and `not_drawn` (which periods are not drawn and
      why). The rows stay in `mechanism`.
    - `units/<st>/<code>.json` gains `page`: `title` (the row's own name
      where it shares its county with another row, never the county's),
      `label`, `state`,
      `opens_on`, `measures`, `facts`, `source_sentence`, `band`,
      `notes_link`, `notes_anchor`, and `by_measure`: `headline` (as a
      state's, with `state_changes`, the state's changes over the same
      months), `sentence` (the opening sentences: the count and its month,
      the share of residents, the changes, the state's), `chart`, `index`
      (the row and its state, each 100 at the first month both are drawn:
      `base_month`, `title`, and `months`, `unit` and `state` as parallel
      lists) and `month_notes` (month to the row's own flags in words).
      The table's rows are the `months` the unit file already carries.
    - `national.json` gains `home`, built for every panel state whichever
      states a build names: `heading`, `opening`, `facts` and
      `coverage_line` (the facts count every state with county data in
      the download, say how many of them have a page, and give the share
      of participants for all of them: "31 states with county data, 30 of
      them with a page here"); `country` (FNA's national count: `headline` with
      the two changes, on a month no state's FNA row marks as a one-month
      event, and `files`, `chart`); `fna_files`, FNA's archived files; `states`, all 51 in order of name, each
      with `whose` (`state`, the state's own count, or `fna`), `measure`
      and `noun`, `county_data` ("67 counties", "state total only", or
      for a panel state with no page "159 counties' households in the
      download; no page yet"),
      the months `held`, `month`, `value`, the two changes, `against_fna`
      (over the last twelve months both have published: "the same",
      "within 0.1 percent", "within 2 percent" or "differs, see notes")
      and `fna`, FNA's own latest count and changes, which the tile map
      shades by, with `files`, indexes into `fna_files`; `tile_key` (with
      `title`, the tile map's heading, and `spark_from`, the month each
      tile's sparkline starts);
      `data`, the Parquet's rows, columns and measures, and how many of its
      rows are FNA's (`fna_rows`), states' own statewide figures
      (`statewide_rows`) and the rest (`unit_rows`, `unit_rows_empty` of
      them without a value); and the notes under the table.
    - `notes.json` (a full build only): `title`, `intro`, `general` (the
      entries under `notes` in `docs/site/known-issues.yaml`, the general
      notes in the new pages' words), `glossary` (one entry per term a
      table can print, with `text` and the `codes` it stands for, the one
      place a code name is printed) and `states`, one section per panel
      state in order of name: `counted`; `comparison` (per measure a
      `lead` sentence, the `agreement`, and the `series` of the state's
      count as a percent of FNA's with its chart's title and band; and
      `outside`, every month in which either count is more than 2 percent
      from FNA's, each a sentence); `standing` (the hand-written ratio and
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
      captured); and `checked`. `known-issues.json` is unchanged beside it.
  - `manifest.json`: the provenance block and every file a full `site data`
    build wrote (the TopoJSON under `geo/` is `site geo`'s and is not listed). Every file carries the same `built_from` block: the panel's
    hash, each source's vintages in the panel, FNA's data-as-of date and
    the date each state's sentences were checked.
    The manifest also carries `citation`, the how-to-cite line every
    footer prints, read from `CITATION.cff` at build time, so the DOI
    reaches every page once it is added there (2026-11-03). Its `no_page`
    names the panel states the page leaves out (Georgia), each with its
    name, the reason, its counties, its measures and its first and latest
    months, which the release notes count and list (2026-12-04). The footer
    also gives the contact address, `hi@nthncrtr.com`, the reply promise
    and the link to the report form (*Reporting a number*).
- **Segments.** A state's `after_series_break` months are a new series,
  drawn from their own first usable month (Alabama from May 2026), and its
  `before_series_break` months are not
  drawn. Each month's change is from the base of its own segment, so the
  page draws each segment as it comes. The headline is about the segment
  holding the latest month; a state whose latest segment does not start at
  July 2025 (Alabama, after its break, and Oregon, whose series starts in
  August 2025) carries `baseline_is_2025_07: false`, no headline change
  and no unit changes, though the ratio at the latest shared month is
  printed. The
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
  is the timeliness panels, read from the interim mechanism tables
  (decided 2026-10-23, *Mechanism panels (v1.1)*). `tests/test_site_data.py`
  rebuilds one state and compares it byte for byte with a full build, and
  changes one panel cell and checks that exactly the numbers it feeds
  move, so the contract test cannot pass by reading its own output. The
  output is deterministic (sorted keys, floats to six places, no
  timestamps): a rebuild on unchanged inputs writes identical bytes.
- `data/site/` is gitignored like the other outputs and built in the
  deploy; the published Parquet is the same `panel.parquet` the JSON was
  built from, with its hash in every footer. A full `site data` copies it
  and `fetch_log.jsonl` into `data/site/` and lists both in the manifest
  under `downloads` with bytes and hash, and the page links those copies
  (the footer's hash is the link), so a deploy is `site/` and `data/site/`
  and nothing else (decided 2026-10-29). A release (`scripts/release.sh`,
  `docs/BUILD.md`) is a dated snapshot of the same files under a tag.

Size, as built: 1,698 units. The state files are 1.4 MB together (New
York's, from January 2002, is the largest at 171 KB) and `national.json`
376 KB. The unit files, the page's four measures only, are 81 MB (62 MB
before each measure had its own path, 93 MB with the `path` alias, removed
2026-10-23): New York's run from
2002 and are the largest, about 230 KB a county at most, and a
California county is about 28 KB. Indiana's 2,350 `not_reported` persons and
households rows for counties the archive has no report for have no raw
file and no archive path. Nothing needs a database in the browser.

## Tooling

- **Rendering.** A static build. Observable Plot or D3 for the charts and
  the small multiples, D3's Albers projections for the state maps, plain
  HTML for the tables.
- **Harness.** Observable Framework (v1.13.4, March 2026; the repository
  was active in May 2026) fits the shape, Python data loaders writing
  files a static site reads, and deploys to any static host; it is the
  default harness, *proposed*. A hand-rolled Vite build is the fallback
  if Framework's cadence gives pause.
- **Not in v1.** DuckDB-WASM or Mosaic in the browser: the reader does not
  run queries, and the researcher has the Parquet. A county-level choropleth
  of the country. A CMS.
- **Checking a render.** Before a screenshot is shown or a page shipped,
  which branch it came from is stated and every state page is opened at
  desktop and phone widths in both themes, with one state from each kind
  (a plain county state, Illinois for offices, New York for the city,
  Indiana for partial months, Texas for the break and the gap, Pennsylvania
  for no households). A page is checked in the browser, not by reading its
  code.

## Open dependencies, in the order to take them

1. **The FNA vintage.** Done 2026-10-23: a second vintage was archived
   and compared (`docs/notes/fns-vintage-2026-10-23.md`). July 2026 is new,
   Georgia's June 2026 persons were revised up 13 percent, and the
   preliminary/initial labels are a follow-up.
2. **Multi-county polygons.** Done 2026-10-23 (`site geo`, above): every
   county in a panel state is drawn exactly once. Alaska's 2020 split is
   a LAUS hazard, not a panel one. Connecticut's planning regions were one
   too until Connecticut joined the panel (2026-12-03); `site geo` draws
   them from the 2025 boundary file, and `site data` names them from the
   Census town file.
3. **Texas.** Done 2026-10-23: the dashboard months September 2025 to
   September 2026 are in the panel. The series from September
   2025 is drawn as its own segment, from that month, with no July 2025
   base and so no headline change; the Wayback series to August 2025 is
   drawn from July 2025 beside it.
4. **The waiver file.** Done 2026-10-23: FY2026 Q4 and FY2027 Q1 (July
   and October 2026) are read in, so clock markers run to September 2026;
   FY2027 Q2 is the next PDF.
5. **Missouri's and Oregon's adults and children.** Done 2026-10-23, as
   derived measures flagged `derived` (adults are persons less children).
   Oregon has no July 2025 baseline, so its panel draws from August 2025
   like its persons series. Missouri's DISABLED column sits beside
   CHILDREN in the report's header, so whether disabled children are in
   it is an open definitional question.
6. **Going public.** A public page serves the data, so the page's first
   public deploy is the dataset's release, with its README, dictionary and
   license. Decided 2026-10-28: the repository itself goes public (README
   split, MIT and CC BY 4.0). Built 2026-10-29: the downloads beside the
   JSON and the release script (above).

## Not in v1, recorded so it is not folded in

- A narrative layer.
- Any model or estimate.
- Benefit dollars in any form.
- The FNA bi-annual county file as a layer for the non-panel states.
- Two vintages of a series on one chart.
- The mechanism panels (v1.1, *Mechanism panels (v1.1)* above).
- An embed endpoint beyond the SVG download and the permalink.
