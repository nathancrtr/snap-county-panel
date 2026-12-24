# The meaning read

A protocol run once, on 2026-12-22: a pilot on California, Kansas, and Texas, then the other
31 states. It is not yet a standing check of the panel. *What became of each finding*, at the
end, was written on 2026-12-24.

A blind second reading of what each source's columns and dates mean. A language model
gets a state's published file and the panel's published definitions, and works out for
itself which column is each measure and which month a figure belongs to. Its answers are
then compared with the panel's.

The double read (`docs/validation/double-read.md`) asks whether the parser copied the
number that is printed. Its hints name the table and the columns, so it takes the
panel's reading of the file as given, and it covers PDFs only. The meaning read asks
whether that reading is right, for every kind of file.

## What it can find

- A measure taken from the wrong column, or from a column that counts something else.
- A figure dated to the wrong month.
- A published definition that promises more, or less, than the source prints.
- A fault in the published file that the panel neither nulls nor flags.

It cannot find a fault that the file gives no sign of, and it reads a sample of cells, so
it is no measure of transcription.

## Rules

1. **The reader is blind.** It has the published file, the definitions, and the
   questions. It has no parser code, state note, hint, flag, or panel value. A sandbox
   refuses it everything under `~/repos`, `ROOT`'s parent folder, other readers' folders,
   and past sessions, and it runs with no project instructions, memory, or connectors. The
   answer keys are refused only where `KEYS` sits in one of those places. The
   network is forbidden by instruction only, so `score.py` searches every transcript for its
   use. The result of that search was not kept with the scores of 2026-12-22.
2. **Definitions go in as published.** They come from `measure_gloss`, word for word.
   The one addition says what "cohort month" means, without the form's four-month rule.
3. **Questions must discriminate.** Each measure gets three cells in different units. A
   cell is used only if its value differs from the unit's other measures that month and
   from the same measure in the four months either side, so that a wrong column or month
   gives a wrong number. `build.py` prints how many cells could not meet this. The full
   run (`build_all.py`) asks for 3 to 24 cells a measure, by how many measures a source has,
   and may use a unit twice.
4. **Two models read each file**, separately.
5. **Sensitivity is measured on planted errors.** `plant.py` alters copies of two
   sources and adds definitions that no column meets. The reader is not told, and its
   folder's name does not say.
6. **A disagreement is a question.** It is never a defect until someone has opened the
   file. A confirmed one is fixed in the parser, the definition, the flag, or the state's
   note, with a fixture where the parser changes.
7. **It runs on a Claude plan.** `run.sh` refuses to start if an API key is set, because
   `claude -p` would bill it.

## Running it

`ROOT` is an empty folder outside the repository with a Python environment at `ROOT/venv`
(openpyxl, xlrd, pdfplumber, pypdfium2). `KEYS` is a
folder outside `ROOT`, beside it or under `~/repos`, where the sandbox refuses it.

```bash
uv run python scripts/meaning_read/build.py ROOT KEYS
ROOT/venv/bin/python scripts/meaning_read/plant.py ROOT KEYS
scripts/meaning_read/run.sh ROOT ca_cf256 opus        # one reader; run several at once
python scripts/meaning_read/score.py ROOT KEYS scores.json
```

`build_all.py ROOT KEYS SOURCE... --data CHECKOUT` makes the full run's packs in place of the first
two commands: every file the panel reads for a source, with `PROMPT_ALL.md`.

## Pilot, 2026-12-22

Three states, eight file sets, and two altered copies, each read once by Opus 5.6 and once
by Fable 5.2: 20 readers. The files are California's CF 256, both forms of its CF 296, and
its CF 18 for FY 2025-26; one Kansas report in each of its three layouts; and four Texas
files, one in each format. The answers, keys, and planted errors are in
`data/validate/meaning_read/2026-12-22/`. The transcripts are not kept in the repository.

**The panel's reading holds.** Both models matched the panel on all 585 cells in the
unaltered files, and no measure was read from another column or month. California's
renewal rows are the hard case: both readers worked out from the file that a row belongs to
a month four months before the one it prints. In 14 of the 585 cells a neighboring value is
the same number, so those cells prove less.

**The readers catch what was planted.** Each found all eight altered figures or labels
and refused all six false definitions, leaving their cells empty. One catch was partial in
both: they saw that Placer's January 2026 row repeats December's, but not that every later
row was shifted a month as well. In the altered files each model gave the number the altered
file prints, or, for Texas's exchanged age labels, Opus gave the number that belongs to the
measure and said so.

**They found the known defects unaided.** In these files the California note names seven
CF 256 county rows that are copied or nearly so, one short Statewide row, four CF 18 rows
nulled as defects, and ten that repeat the month before. Both readers reported every one.
Both also reported that part of California's counties date their CF 18 rows a month late
(issue #97).

**They found faults the panel published with no flag.** Each was reported by both models,
then checked in the workbook. On 2026-12-22 `docs/sources/ca.md` described the last row of the
table, the missing expedited approvals, and none of the others. Pull request #149 made the wrong cells of the first seven null with
`source_defect`.

| Report | County and month | What it prints | Beside it |
|---|---|---|---|
| CF 256 | Marin, October 2024 | State-funded benefits $944,500, carried into total benefits | $88,805 and $90,797 |
| CF 256 | Tulare, July 2024 | State-funded benefits $1,438,010, carried into total benefits | $141,469 and $146,393 |
| CF 296 | Siskiyou, December 2022 | 88,576 federal persons | 8,545 and 8,473 |
| CF 296 | Santa Barbara, August 2025 | 34,340 federal persons, which is its number of cases | 56,663 and 54,679 |
| CF 296 | Yolo, February 2026 | 21,668 federal persons, with cases steady | 27,274 and 27,384 |
| CF 296 | San Diego, May 2026 | 376 recertifications: the "continuing" cells repeat the "ineligible" ones | 7,685 and 7,064 |
| CF 296 | Imperial, July 2026 | 371 denied as ineligible, 104 for procedure, 267 late: values one item out of place | 82, 214, and 1 in June |
| CF 18 | 36 to 40 counties, September 2025 to June 2026 | No expedited approvals in any band, while nearly all go on approving other applications | 2 counties in July 2025, 1 in August 2026 |

The Statewide row sums the counties, so it carries each of these.

**Definitions.** Both readers marked Texas's households and persons as only partly
meeting our definition. The state's workbook says that its counts "include cases with $0
authorized benefits" and people eligible "regardless of receipt of benefit", and our
definition says "receiving SNAP". The note said month-end and eligible, and did not
mention the $0 cases. It does now, and so does the dictionary's entry for the flag every
Texas row carries (*What became of each finding*).

### What the pilot does not show

- Our definitions were written by someone who had read these files, and many follow the
  source's own headings. That makes the right column easier to find.
- Both models come from one company and may share blind spots.
- A fault that leaves no mark in the file is out of reach.
- Kansas and Texas gave no new wrong figure, so California's yield should not be expected
  of every state.
- One reader's transcript was lost to an edit of `run.sh` while it ran. That reader (Opus,
  Kansas's current layout) was run again, and the second run is the one kept.

## The other 31 states, 2026-12-22

Each of the 31 states was read once by Opus 5.6 and once by Fable 5.2: 62 readers. Each had every
file the panel reads for the state, and one false definition. No figures were altered, so
the pilot is the only measure of what the readers miss. The answers, keys, and the
classification of every concern are in `data/validate/meaning_read/2026-12-22-all/`.

**No sampled cell is read from the wrong column or month.** All 1,838 cells the readers filled
in equal the panel, and all 124 cells for the false definition were left empty. In
Louisiana, 56 of the 158 questions have a neighboring value that is the same number, so
they prove less.

**The definitions were not worked through.** The readers also said how well each of our
definitions fits its column, and marked 50 readings "partial", in 13 states. Both models did so for
Indiana's applications, Maryland's dollars, Minnesota's three measures, Missouri's adults,
Ohio's five measures, and South Carolina's two year-to-date averages. Only what a reader
also raised as a concern was classed below, so these 50 were not gone through as a list.

**The concerns.** The readers raised 817. Agents with the state notes and the files merged
them into 442 and classed each one.

| Class | Items |
|---|---:|
| Already in our notes, flags, or parser | 177 |
| Recorded in part | 30 |
| Ordinary movement | 100 |
| About something the panel does not read | 63 |
| New fact, no value wrong | 51 |
| New fault | 21 |

**The 21 new faults.** Both models raised 18 of them; Hawaii's, Crowley's, and East
Feliciana's came from one. On 2026-12-22 the figures were checked a second time, in the
state's file for Hawaii, Louisiana, Massachusetts (Foxborough only), Ohio, and Tennessee, and
in the built panel for the others, except Alabama's, which rested on one check. The table
gives each fault as it was reported that day. Every one has since been read again in the
state's archived file, by the pull request that acted on it or on 2026-12-24, and the next
section gives the corrected figures where the first report was loose.

| State | Where | What is wrong |
|---|---|---|
| Louisiana | February 2026, benefit dollars, about 28 rows from Plaquemines or Pointe Coupee to the end | Each row prints the amount of the row before it. Tensas: 959 persons, $4,617,381 |
| Louisiana | January 2026, SNAP applications, the same rows | The same slip. Tensas: 1,069 applications, against 25 and 35 |
| Louisiana | November 2024, applications | Eight parishes print 0, Jefferson among them, and the state's row leaves them out |
| Louisiana | June 2025, applications | East Feliciana prints 0 between 51 and 51 |
| Louisiana | Cameron, East Feliciana, St. Helena, every month | Dollars equal FNA's county file; persons are 40 to 60 percent below it |
| New Jersey | July 2025 | Eight counties are 3.7 to 6.0 percent below the mean of June and August; the others are within 1.2 |
| New Jersey | May 2026, adults and persons | Adults fall by 15,044 while households rise by 5,317; persons are 0.968 of FNA |
| New Jersey | April 2025, April 2026, September 2026 | Four of the eight counties dip together |
| Ohio | February 2026, No Caseworker Assigned | It holds Ottawa's figures a second time. `docs/sources/oh.md` says the state's row is short instead |
| Maryland | August and September 2023, persons | Baltimore City falls to 137,265 between 147,824 and 152,293 with households steady; most others run high |
| Massachusetts | Every month | Foxborough and Wrentham, in Norfolk County, are coded to Bristol: 2,415 persons in July 2025 |
| Minnesota | Lincoln, Redwood, Murray, Pipestone, Rock | Cases move between these rows for months at a time while their sum holds |
| Tennessee | Sumner, February 2023 | 5,374 households between 6,267 and 6,320; the state's total is 902 below FNA |
| Hawaii | Hawaii Branch, September 2021 | 362 TANF households where 632 fits; the state's total is 270 below FNA |
| Arizona | Gila, August 2024 and May 2026 | About 600 to 800 recipients appear as adults instead of children |
| Arizona | Gila, August and September 2025 | Persons run 10,311, 9,445, 10,985, 8,717 |
| Florida | St. Lucie, February 2026 | 7,564 applications between about 3,021 and 2,669 |
| Colorado | Jefferson, May 2024 | $7,875,174 in benefits between $6,757,067 and $7,414,547 with cases up 4 percent |
| Colorado | Crowley, October 2024 | $168,784 in benefits between $134,854 and $137,101 |
| Oregon | Age bands | Children under 5 rise 18 percent while persons fall 15; the ages look fixed at a late date |
| Alabama | Our definition of `persons_pa` | We say cash assistance; the report's own cash program is about an eighth of the count |

Two other items, Tennessee's recorded in part and Missouri's a new fact, needed a decision
about a break. Tennessee's persons fall 7.4
percent in March 2025 while dollars do not move. Missouri's expedited applications fall
from 14,405 to 9,114 in November 2024 and stay down.

**A check that needs no model.** Comparing the panel's counties with FNA's county file
(six months, January 2023 to July 2025) finds counties that differ by more than 10 percent
in every month after the state's own median is taken out. It found Louisiana's three
parishes. It also shows Martin and Pike in Indiana, Baltimore City and Baltimore County,
Kent and Queen Anne's, and Brule in South Dakota. Baltimore's two, Kent and Queen Anne's,
and Brule with Buffalo sum to FNA's figure within 2 percent, so FNA appears to assign those
cases differently. On 2026-12-22 nothing in the repository ran this comparison. It is now
`scripts/compare_fns_county.py` (pull request #148), FNA's county file has checks of its own
(`snap-panel validate fns-county`, pull request #165), and the county pages print FNA's county
count beside the state's (pull request #159).

## What became of each finding

Written 2026-12-24. A finding is settled when the parser, a flag, the dictionary, or the
state's note says what the file shows. Pull request numbers are from the repository's
history: #173 holds this section's state notes, the Tennessee break, and the three
`unexplained_spike` marks, #174 the two Massachusetts towns, and #172 Missouri.

### The pilot

| Finding | What was done | Where |
|---|---|---|
| CF 256: Marin, October 2024, and Tulare, July 2024, state-funded dollars with a zero too many | The state-funded dollars and `benefits_usd` of the two rows, and the Statewide row's, are null with `source_defect` and `partial_month`; the rows' other measures are kept | #149, `parse/ca.py` `CF256_DEFECT_DOLLARS` |
| CF 296: federal persons of Siskiyou (December 2022), Santa Barbara (August 2025), and Yolo (February 2026) | Null with `source_defect`, each named with the figure it prints, so a corrected file stops the parse | #149, `parse/ca_cf296.py` `DEFECT_CELLS` |
| CF 296: San Diego's May 2026 recertifications and Imperial's July 2026 denials | Null with `source_defect`, named the same way | #149, `DEFECT_CELLS` |
| CF 18: no expedited approvals in 36 to 40 counties, September 2025 to June 2026 | Already in `docs/sources/ca.md` on the day of the read; nothing changed | |
| Once those cells were null, a chart of lines dropped the whole month | A chart of lines draws a month's sound lines when one line's figure is wrong at the source, so California's July 2026 applications and approvals are drawn | #150 |
| Texas's counts include cases with $0 in authorized benefits | Read again in all 32 workbooks the panel reads, January 2023 to August 2025. `docs/sources/tx.md` records it, and the dictionary's entry for `month_end_count`, which the notes page prints for Texas, says it | #173 |

### The other 31 states

| State | Finding | What was done | Where |
|---|---|---|---|
| Louisiana | February 2026 benefit dollars, and January 2026 SNAP applications, printed one row down | Every slipped cell is null with `source_defect`, and the slipped dollars rows carry `partial_month`. The state totals are right and are kept | #148, `parse/la.py` `SLIPPED_ROWS` |
| Louisiana | Applications rows of zeros: eight parishes in November 2024, East Feliciana in June 2025 | Null with `source_defect`; November 2024's state total, which leaves them out, is null too | #148, `ZERO_ROWS` |
| Louisiana | Cameron, East Feliciana, and St. Helena: too few people for their dollars, in every month | Persons and households kept as printed with `doubtful_value`; the parser tests the three each month against the report's own dollars | #157, `SHORT_PARISHES` |
| New Jersey | July 2025, eight counties 4 to 6 percent low | `unexplained_spike` on the eight counties' rows; the page prints no change from July 2025 for them or for the state | #151 |
| New Jersey | May 2026, adults fall a month before households | `doubtful_value` on the adults and persons of 20 counties and NJ TOTAL | #151 |
| New Jersey | Four counties dip together in April 2025, April 2026, and September 2026 | Recorded in `docs/sources/nj.md` with February 2024, a fourth such month; no flag, by decision | #151 |
| Ohio | February 2026, No Caseworker Assigned holds Ottawa's figures a second time | The row is null with `source_defect`; the note no longer says the state's row is short | #148, `parse/oh.py` `DOUBLED_ROWS` |
| Maryland | August and September 2023, persons by jurisdiction | `doubtful_value` on the persons of the 24 jurisdictions; the state's total, which is right, is kept | #151 |
| Minnesota | Cases move in blocks between six southwest counties while their sum stays level | `doubtful_value` on the persons, households, and dollars of the counties and months the parser names, stretch by stretch (`parse/mn.py` `SHIFTED`, which holds the persons each prints), and a county's page says when its latest count is in doubt | #151, #154 |
| Tennessee | Sumner, February 2023 households | `doubtful_value` on Sumner's households and the state's | #151 |
| Hawaii | Hawaii Branch, September 2021 TANF households | `doubtful_value` on the branch's households and the state's | #151 |
| Massachusetts | Foxborough and Wrentham, in Norfolk County, are printed under Bristol | Confirmed in all 47 workbooks and against the Census town file and ZIP code areas; no other town is under the wrong county. The two towns hold 1,245 to 1,558 households and 1,928 to 2,684 persons a month. Decided 2026-12-24: the parser counts the towns in Norfolk in every month and stops if a workbook lists them otherwise. 188 published values were restated, the persons and households of Bristol and Norfolk in 47 months (Norfolk's persons in July 2025 from 69,190 to 71,605, Bristol's from 118,786 to 116,371), and the two counties' rows carry `derived`. Each of the two counties' pages names the towns. The state's sum and its comparison with FNA did not change | #174, `parse/ma.py` `MOVED_TOWNS` |
| Arizona | Gila, August 2024 and May 2026, adults against children | Confirmed in the bulletins (7,108 adults and 3,193 children in August 2024, 4,120 and 1,550 in May 2026). Decided 2026-12-24: kept as printed with `unexplained_spike` on the county's adults and children in the two months, each named with the figure it prints, so a corrected bulletin stops the parse. On the pages the event is Gila's alone: a jump or dip that one county carries does not mark its state's month, so Arizona's own page and its changes are unchanged | #173, `parse/az.py` `SPIKE_CELLS` |
| Arizona | Gila, August and September 2025 | Confirmed (persons 10,311, 9,445, 10,985, 8,717). Recorded in the note. Decided 2026-12-24: no flag | #173 |
| Florida | St. Lucie, February 2026, 7,564 applications | Confirmed in both archived workbooks, between 3,021 and 2,669; the largest one-month departure of any county's applications. Decided 2026-12-24: kept as printed with `unexplained_spike`, named with the figure it prints. The page draws no applications for Florida, so the flag shows in the download only | #173, `parse/fl.py` `SPIKE_CELLS` |
| Colorado | Jefferson, May 2024, and Crowley, October 2024, benefit dollars | Confirmed in the 2024 workbook. Recorded in `docs/sources/co.md`. Nothing published says whether either is a misprint or money issued. Decided 2026-12-24: kept as printed, no flag | #173 |
| Oregon | Children under 5 rise while every other age band falls | Confirmed in all four archived builds, which do not differ on any month they share: under 5 rises 18.3 percent from August 2025 to November 2026 and persons fall 15.1. That the ages are fixed at a late date is an inference and stays one. Recorded in `docs/sources/or.md` and in Oregon's notes on the page. Decided 2026-12-24: no flag | #173 |
| Alabama | The dictionary called `persons_pa` cash assistance | Confirmed: 101,160 public-assistance recipients in May 2024 beside 13,164 recipients of the state's cash program. The state's figures equal the public-assistance counts in FNA's county file in each of the five months both have, so the column is the split reported to FNA, which FNA's form defines as households in which every member receives TANF, SSI, or means-tested general assistance. The dictionary's four public-assistance entries now say that | #173 |

### The two possible breaks

| Finding | What was found | Status |
|---|---|---|
| Tennessee, March 2025 | The state's persons and households each fall 7.4 percent while dollars rise 0.1 percent, so dollars per person step from $191 to $207 and stay. Every one of the 95 counties falls, by 3.2 to 11.6 percent on persons and 4.5 to 9.5 on households. The state's persons ran 6.3 to 8.0 percent above FNA's from November 2024 to February 2025, and from March to September 2025 they are within 0.01 percent of FNA's (688,670 against 688,650 in March 2025, 696,791 against 696,762 in July 2025); they are 4.3 percent above again in October 2025 and 0.6 to 0.8 percent below in January, March, and April 2026. `scripts/check_series_continuity.py` shows a step of 0.072 in the ratio to FNA and no county far from its own history; the spread of county changes ranks 20th of 34 month pairs on persons and 33rd of 34 on households, so the fall is in every county and is not one size everywhere | Decided 2026-12-24: a `series_break` on persons and households in March 2025, and none on dollars (`parse/tn.py` `BREAK_MONTH`, `panel.MEASURE_BREAKS`). January 2023 to February 2025 carry `before_series_break`, and the page compares none of them with a later month. #173 |
| Missouri, November 2024, expedited applications | The state's count falls from 14,405 to 9,114. It is lower in 106 of 115 counties, and the expedited share of applications received, 22.3 to 29.4 percent from January 2023 to October 2024, is 15.3 to 26.8 percent since. The state gives no reason | Decided 2026-12-24: a `series_break` on that measure in November 2024 (`panel.MEASURE_BREAKS`). January 2023 to October 2024 carry `before_series_break`. #172 |

### What was not acted on

The 51 items classed "new fact, no value wrong" and the 30 "recorded in part" were not gone
through one by one after the read. Those that bore on a finding above went into the same
note. The rest are in `data/validate/meaning_read/2026-12-22-all/triage/`, each with the
note it would go in, and no issue tracks them.

**Causes given in the evidence files are guesses.** The readers' answers and the triage files
sometimes explain a figure by an event, such as a storm. Unless the entry cites a file, that
is a language model's inference, often from memory, and it was not checked. Some entries say so and
others do not: South Carolina's triage file gives Hurricane Helene as a plain fact. The
state notes, not these files, say what is known, and where a note names such an event it
says what the evidence is.
