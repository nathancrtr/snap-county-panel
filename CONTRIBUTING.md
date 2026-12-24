# Contributing

The panel is maintained by one person. Corrections and new states are
welcome, and the most useful contribution is often a report rather than
code.

## Reporting a wrong value

Open an issue with the state, the unit (county or office), the month and
the measure, the value the panel has, and the value you think is right
with where you read it. Every value in the panel names the archived file it
came from (`raw_sha256`, and `fetch_log.jsonl` in the archive), so say
which file you compared against if you can.

A difference from FNA's state total is not by itself a wrong value. Many
states count differently from FNA, and `docs/methods.md` and each state's
note in `docs/sources/` say how. The panel flags such months `fns_gap` and
keeps them.

## An answer to an open question

Where a state's count differs from FNA's and nobody has said why, the
state's note says the cause is unconfirmed. If you know the answer, or the
office that does, open an issue and say where it can be read.

## The page

A number the page shows wrongly is a wrong value, and a report is welcome:
the form linked from every page's footer opens an email, or open an issue
with the page's address. Requests about the page's design are not tracked
here; the design is `docs/site/design.md`.

## A state the inventory misses

If a state publishes monthly counts below the state level that the
inventory (`docs/snap_county_data_inventory.csv`) does not list, or lists
wrongly, open an issue with the page's address. A source that has moved is
just as useful to know about.

## Setting up

Python 3.12 or later and [uv](https://docs.astral.sh/uv/). The tests of the
page's report form run `site/report.js` under [Node](https://nodejs.org/)
and are skipped without it.

```bash
uv sync
uv run pytest -n 4   # on four processes; from committed fixtures, with no network
```

`docs/BUILD.md` covers rebuilding the panel and the page from the archive.

## Adding a state

A state goes from the inventory to the panel in this order. Each step is
its own check, and the existing states are the examples to copy; Missouri
(`mo`) is a plain one, Indiana (`in`, whose modules are named `in_.py`
because `in` is a Python keyword) one read from two publications.

1. **The inventory row.** Add or correct the state's row in
   `docs/snap_county_data_inventory.csv`. Its `source_id` (the state's
   postal code, lower case) is the key every raw file, log line and panel row
   carries. `snap-panel registry` reads the file and refuses unknown
   columns, unknown statuses and duplicate ids.
2. **The source note.** Write `docs/sources/<st>.md` before any code: where
   the files are and how to find each month's, their format, the geography
   (counties, or the state's own units), the measures and what each counts,
   the months available, the hazards (a site that refuses scripts, files
   overwritten in place, misprints), a download check of one real file, and
   a parser brief. The existing notes show the shape. A note that cites a
   paper, an article or another outside work cites it by its key in
   `docs/literature.md`, with an entry there written from a fetched record,
   and `tests/test_literature.py` checks that every key cited is listed and
   every key listed is cited.
3. **The fetcher.** `src/snap_panel/fetch/<st>.py` stores every file through
   `fetch/archive.py` and nothing else. The archive keeps every copy it is
   given, under `data/raw/<source_id>/<fetch-date>/`, and logs each fetch's
   URL, hash and headers in `fetch_log.jsonl`. A copy whose bytes match the
   newest stored copy of the same URL is logged and not stored again. An index
   page read for its links goes through `archive_page`, which stores it only
   when a document it links or a date it prints changes. Where a site
   refuses scripts, a person downloads the files in a browser and
   `snap-panel import <st>` moves them into the archive (Arizona,
   Minnesota, Maine, Michigan and Hawaii do this; Michigan's and Hawaii's
   terms of use forbid scripts).
4. **The parser.** `src/snap_panel/parse/<st>.py` reads the archived files
   into long rows. It refuses rather than guesses: a moved header, a label
   it does not know or a count that is not a whole number raises
   `ParseError`, naming the sheet or page. A missing or withheld cell is
   null with a flag, never zero. A month in which some units are absent is
   `partial_month` on every row, with null `not_reported` rows for the
   absent units. The state's own statewide row, if it prints one, is unit
   `<st>:state` with the flag `state_total`. A figure the parser computes
   from others carries `derived`. The first month of a changed count
   carries `series_break`.
5. **The crosswalk.** If the state reports by anything other than county,
   `src/snap_panel/crosswalk/<st>.py` maps its units to counties. A unit
   that covers several counties has a null `county_fips` and lists its
   member counties. The panel never splits a unit's count across counties.
6. **The commands.** `src/snap_panel/commands/<st>.py` registers the
   state's `fetch` and `parse` subcommands. Do not edit `cli.py` to add a
   source.
7. **The fixture test.** Copy one archived file into
   `tests/fixtures/<st>/` with a `.json` sidecar naming its archive path,
   URL, hash, fetch date and why this file was chosen. `tests/test_<st>.py`
   asserts values a person read from the file by eye, not values the parser
   produced. Pick the file with the most hazards. Some older sidecars
   predate the URL and the reason; a new one gives all five.
   `tests/test_parse_commands.py` finds the folder and runs your `parse`
   command on it; if the fixtures do not parse together as one archive, say
   there, in `PREPARE`, which it should use.
8. **The build.** Add the state to the loop in `docs/BUILD.md` (a test
   checks the list), run `snap-panel build`, and read the reconciliation
   against FNA. Record how the state compares in its note, under *In
   brief*, and in the table in `docs/methods.md`. A gap over 2 percent is a
   finding to explain, not a bug to fix: say what you know of its cause, and
   say when it is unconfirmed.
9. **The page.** Give the state an entry in `docs/site/state-notes.yaml`.
   `snap-panel site data` refuses the entry without `checked`, the date its
   sentences were checked. If any of the state's rows is no place (a row of
   cases with no county, say), it also needs `not_places`, words for each
   such row. A state whose series has a break also
   needs `break`, the sentence the page prints for it. Give every new
   measure, flag or column a one-sentence definition in
   `src/snap_panel/site/dictionary.py`, which `site data` also requires. Run
   `snap-panel site geo` first so the state has a map; `site data` checks
   the map against the state's rows. A state left off the page is listed,
   with its reason, in `NO_PAGE` in `src/snap_panel/site/data.py`.

A new flag gets a one-sentence definition in `src/snap_panel/site/dictionary.py`
in the same pull request.

## Pull requests

- The suite passes: `uv run pytest`.
- A change a reader would notice (a state or unit, a published number, a
  flag, a column or file, the page) gets a line under **Unreleased** in
  `CHANGELOG.md`.
- Prose uses American English. The federal agency is the FNA (Food and
  Nutrition Administration); identifiers and form names keep FNS
  (`fns_gap`, FNS-388).

By contributing you agree that your code is released under the MIT
License and your data and documentation under CC BY 4.0, as the rest of
the repository is.
