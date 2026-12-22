# The meaning read

DRAFT protocol, with a pilot on California, Kansas, and Texas (2026-12-22). Not yet a
standing check of the panel.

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
   refuses it the repository, the answer keys, other readers' folders, and past
   sessions, and it runs with no project instructions, memory, or connectors. The
   network is forbidden by instruction only, so every transcript is searched for its use.
2. **Definitions go in as published.** They come from `measure_gloss`, word for word.
   The one addition says what "cohort month" means, without the form's four-month rule.
3. **Questions must discriminate.** Each measure gets three cells in different units. A
   cell is used only if its value differs from the unit's other measures that month and
   from the same measure in the four months either side, so that a wrong column or month
   gives a wrong number. `build.py` prints how many cells could not meet this.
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
(openpyxl, xlrd, pdfplumber, pypdfium2). `KEYS` is a folder outside `ROOT`.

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

**They found faults the panel publishes with no flag.** Each was reported by both models,
then checked in the workbook. On 2026-12-22 `docs/sources/ca.md` described the last row of the
table, the missing expedited approvals, and none of the others.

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
definition says "receiving SNAP". The note says month-end and eligible, and does not
mention the $0 cases.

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

**No measure is read from the wrong column or month.** All 1,838 cells the readers filled
in equal the panel, and all 124 cells for the false definition were left empty. In
Louisiana, 56 of the 158 questions have a neighboring value that is the same number, so
they prove less.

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
Feliciana's came from one. The figures were checked a second time, in the state's file for
Hawaii, Louisiana, Massachusetts (Foxborough only), Ohio, and Tennessee, and in the built
panel for the others, except Alabama's, which rests on one check.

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

Two items recorded in part need a decision about a break. Tennessee's persons fall 7.4
percent in March 2025 while dollars do not move. Missouri's expedited applications fall
from 14,405 to 9,114 in November 2024 and stay down.

**A check that needs no model.** Comparing the panel's counties with FNA's county file
(six months, January 2023 to July 2025) finds counties that differ by more than 10 percent
in every month after the state's own median is taken out. It found Louisiana's three
parishes. It also shows Martin and Pike in Indiana, Baltimore City and Baltimore County,
Kent and Queen Anne's, and Brule in South Dakota. Baltimore's two, Kent and Queen Anne's,
and Brule with Buffalo sum to FNA's figure within 2 percent, so FNA appears to assign those
cases differently. Nothing in the repository runs this comparison yet.
