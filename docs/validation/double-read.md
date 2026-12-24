# The double read

A second reading of the county SNAP tables in the archived PDFs the state
parsers use, by a language model that never sees the parsers' output. It gives
the panel a county-month agreement rate between the deterministic parsers and
an independent reader. It reads candidate pages only (*Running it*), in the
six measures of its schema. As of 2026-12-22 it has read the candidate pages of
the 1,198 files the parsers cite (four files had none), in fifteen sources: Alabama, Arizona, Hawaii, Indiana, Kansas,
Louisiana, Maryland, Michigan, Mississippi, Missouri, New Jersey, Ohio, South
Carolina, South Dakota and Vermont. Maine, whose parser came the same day, is
the one panel state with county counts in PDFs it has not read; since 2026-12-23
the panel takes only its January 2023 to May 2024 from them. It found no parser error. In Alabama and
Maryland it could compare only about half of the parsers' cells (*Results,
2026-12-22*; issue #42).

The panel's other checks do not catch the error it is for. Fixture tests
cover a few cells per source, and FNA reconciliation compares state sums. A
row shift that gives county A county B's value, with the sum unchanged,
passes both. The double read compares every cell.

Code: `src/snap_panel/validate/double_read.py` (pure, tested in
`tests/test_double_read.py`) and `src/snap_panel/validate/double_read_api.py`
(every call to the Anthropic API). Output: `data/validate/double_read/`,
committed.

## Principles

1. **Independence.** The model gets a page and a schema, never a parser value
   and never the parser's list of units. The pre-filter that picks the pages
   uses the Census county names, not parser output. The per-source hints say
   which table and which columns are wanted, never what a value is.
2. **The parser stays the primary reader.** The double read measures it and
   never replaces it. A disagreement becomes a fixture and a parser fix, by
   hand, later.
3. **Money.** Nothing that bills the API runs without `--confirm`, and `plan`
   prints an estimate first. `count_tokens` is free and runs whenever a key
   is found.
4. **Everything is kept.** The manifest, the batch ids and every raw result
   line, so a claim about the parsers can be traced to a file and a page.

## Running it

The key is `ANTHROPIC_API_KEY` in the environment or a line
`ANTHROPIC_API_KEY=...` in the repo's `.env` (gitignored). It is never
printed. The interim parquets must exist: `snap-panel parse <source>` for
each source first.

```bash
uv run snap-panel validate double-read plan [--source S ...] [--all-pages]
uv run snap-panel validate double-read submit [--source S ...] [--all-pages] [--retry-failed] --confirm
uv run snap-panel validate double-read collect
uv run snap-panel validate double-read diff
uv run snap-panel validate double-read adjudicate submit --confirm
uv run snap-panel validate double-read adjudicate collect
```

**plan** finds the PDFs from the data: every distinct `raw_sha256` in each
state's `data/interim/<source>.parquet`, looked up in the fetch log, keeping
the `.pdf` paths. Spreadsheet sources (Tennessee, North Carolina) drop out.
It splits every PDF into one-page PDFs with pypdfium2 and marks a page a
**county page** when its text names at least five distinct counties of the
state (Census `COUNTYNAME`, suffix removed, matched case-insensitively on word
boundaries) or matches the source's page hint (`PAGE_HINTS`). A county page
is a **candidate** when it also names the program (`PROGRAM`: SNAP, Food
Assistance, FAP, Food Stamp, Supplemental Nutrition, Nutrition Assistance),
or continues one that does: a county page keeps its candidacy for two pages
after one that named the program, in an unbroken run of county pages, which
is how South Carolina's second page and Missouri's and Michigan's two- and
three-page tables stay in. A report's other county tables (cash assistance,
Medicaid) name five counties and no program, and are left out. The name test
is world knowledge; the parser's own test, the table heading, stays out of
the filter. Every page goes into `manifest.jsonl` with its decision and the
reason, so `--all-pages` can send the rest later. It prints files, pages and candidates per source, then
the estimate. `--source` replaces only those sources' lines in the manifest.

**submit** builds one request per candidate page (Haiku 5.5, the page as a
base64 PDF document, the instruction, the source's hint, a JSON schema as a
structured output), groups them into Message Batches under 200 MB and 10,000
requests each, and creates them. It reprints the estimate for exactly what it
is about to send, and without `--confirm` sends nothing. Each batch is
appended to `batches.jsonl` as soon as it is created, with every custom id
in it, so a second submit skips pages already sent. `--all-pages` sends the
non-candidate pages too. A request that came back `errored`, `expired` or
`canceled` was never answered and is not billed. Once `collect` has saved the
results, `submit` counts those pages, and `--retry-failed` sends them again
under a new id (`...-p3-r2`). Both keep to the `--source` and `--all-pages`
given, so a failed page that is not a candidate needs `--all-pages` again. A page
that came back `unparsed` was answered, and is not resent.

**collect** asks each batch's status once. It does not poll: a batch still
running is reported and collect exits non-zero; run it again later. An ended
batch's results are saved line for line as the API sent them, in
`results/<batch_id>.jsonl`, and once every batch has ended they are parsed
into `reads.parquet`, with the newest result of a page sent more than once. A response that does not match the schema exactly is
`unparsed`, never repaired.

**diff** joins the reads to the interim rows of every file the plan found for
each source read, on source, file hash, month, measure and a normalized unit
name (`unit_norm`, one function applied to both sides). It writes
`diff.parquet` and `summary.md` and prints the summary.
Rerun today, it would leave Indiana's persons, households and dollars out of the comparison:
since 2026-12-24 the panel reads them from STATS Indiana, so their rows no longer cite the PDFs,
and only Indiana's applications do. The committed evidence, and the figures for Indiana below,
are from before that change. A rerun would be part of issue #42.

**adjudicate** sends Opus 5.5 each `disagree` cell, on the page Haiku read it
from, and each `parser_only` cell, on every page where Haiku read the same
file, month and measure for another unit. A `parser_only` cell with no such
page is reread on its file's own pages when the file holds one unit, as
Indiana's reports do. In a file of several units it is not sent. Opus is told the unit, the month
and the measure and shown neither earlier value. `adjudicate collect` writes
`adjudications.parquet` and `hand_check.md`.

## Reading summary.md

One table per source, one row per measure:

| column | meaning |
|---|---|
| parser cells | interim rows for the files read, in the six measures the model reads |
| matched | keys both sides have |
| agree | equal; benefit dollars within $1, since each side rounds cents on its own; both blank counts as agreeing |
| disagree | both have a value and they differ |
| parser_null | the parser has null, the model a value |
| model_null | the model has null, the parser a value |
| parser_only | an interim cell with no read: a model miss, or a page that was not a candidate or failed |
| model_only | a read with no interim cell (see below) |
| model_conflict | the model read a parser cell's key twice with two values |
| agreement | agree / (agree + disagree) |

`model_only` is expected and is not an alarm. The model reads rows and
columns the parser does not emit: Louisiana's and Arizona's region totals,
and Indiana's prior-month and year-ago columns wherever the parser kept that
cell from the report whose own month it is. A key the parser does not have is
`model_only` even when the model read it with several values, as it does the
`Total` Arizona prints under each region (until 2026-12-22 these counted as
`model_conflict`, and the results of 2026-10-15 and 2026-11-03 below still
count them so). `model_conflict` is a parser cell's key the
model read twice in one file with two values: a figure printed twice
(Michigan's `Entire State` is the first and last row of Table 24, and agrees
when both are read right), or a second table read as if it were the wanted
one.

The parser's measures are compared under the schema's six names. Missouri's
`applications_received` is compared as `applications` (`MEASURE_ALIASES`);
measures outside the six (Missouri's approvals, New Jersey's age 60+,
South Carolina's fiscal-year-to-date columns) are left out of the counts.

The `Pages read` line counts the pages by result: `succeeded`, `errored`,
`unparsed`, `expired`, `canceled`. A source with many pages that are not
`succeeded` has a lower `matched` and more `parser_only` for that reason, not
because the model misread.

## Reading hand_check.md

Each Opus reread ends in a verdict:

- `parser_confirmed`: Opus read the parser's value. The parser stands.
- `model_confirmed`: Opus read Haiku's value, not the parser's. Open the page.
- `unresolved`: Opus found nothing, read a third value, read two pages
  differently, or a reread failed or has not arrived. Open the page.

`hand_check.md` lists the last two kinds with the archived file, the page,
the unit, month and measure, and all three values. Open the PDF at that page
and read the cell. A parser misread becomes a fixture test and a parser fix;
a model misread needs nothing.

## Cost

`plan` and `submit` print the estimate: candidate pages times input tokens a
page (the mean of `count_tokens` on up to three candidate pages per source,
or 2,400 a page when no key is found, said so in the output) plus 6,000
output tokens a page, at batch prices. The output figure is measured: the
South Carolina batch of 2026-10-15 averaged 5,733 output tokens a page for
a full county table, with input counted at 4,466, and cost $0.035 for 21
pages; 2,820 of 2,820 cells agreed with the parser. `PRICES` in `double_read.py` is dated
2026-10-14: Haiku 5.5 $0.10 input and $0.50 output per million tokens (its
rate for prompts under 100,000 tokens; the batch-processing page of the API
docs, read that day, and the Models API for its PDF, structured-output and
batch support), Haiku 4.5 $1 and $5, Opus 5.5 $4 and $20, the Batch API
halving all of them. The adjudication estimate assumes 4,000
output tokens a cell, because Opus 5.5 always thinks before it answers. A page with no SNAP table returns far fewer output tokens than a full county
table, so the estimate is high for sources whose candidate pages include some.

The plan of 2026-10-15, with `count_tokens` on three pages a source, counted
16,711 pages, of which 2,421 are candidates: about $4 at Haiku 5.5's batch
rate (input 2,900 to 4,500 tokens a page). Before the program-name rule,
7,041 pages were candidates, 4,356 of them Michigan's: nearly every Green
Book table is by county. With it, a Green Book sends 26 pages and a Missouri
report 6, Tables 8 to 10 exactly.

## Results, 2026-10-15

The full read ran on 2026-10-15: 2,421 candidate pages in four Message
Batches (South Carolina alone first, as the live-API check, then the rest),
every request succeeded, 9,528,512 input and 4,179,194 output tokens, $1.52 at
Haiku 5.5's batch rate. `summary.md` is the generated table; this is the
reading of it.

| source | parser cells | matched | agree | disagree | parser_only | model_only | model_conflict |
|---|---|---|---|---|---|---|---|
| az | 3,520 | 3,520 | 3,520 | 0 | 0 | 0 | 220 |
| in | 6,140 | 6,131 | 6,130 | 0 | 9 | 1,536 | 1 |
| la | 5,544 | 5,544 | 5,544 | 0 | 0 | 2,002 | 0 |
| mi | 18,700 | 18,700 | 18,700 | 0 | 0 | 0 | 0 |
| mo | 23,985 | 23,985 | 23,983 | 0 | 0 | 0 | 2 |
| ms | 5,229 | 5,229 | 5,229 | 0 | 0 | 0 | 0 |
| nj | 3,784 | 3,784 | 3,784 | 0 | 0 | 0 | 0 |
| oh | 5,933 | 5,916 | 5,916 | 0 | 17 | 0 | 0 |
| sc | 2,820 | 2,820 | 2,820 | 0 | 0 | 0 | 0 |
| all | 75,655 | 75,629 | 75,626 | 0 | 26 | 3,538 | 223 |

**No cell the model and the parser both read disagrees**: 75,626 agree, 0
disagree, so `adjudicate` had nothing to send. The rest of the table, each
item accounted for from the rows of `diff.parquet`:

- *Missouri, 2 model_conflict.* Phelps and STATEWIDE persons, April 2025:
  the model read Table 9 (4,754 and 652,427, the parser's values) and also
  Table 10's TOTAL PERSONS (4,755 and 652,428) under the same key. That is
  the one-person Table 9 against Table 10 difference `parse/mo.py` already
  documents and flags `component_mismatch`, found again by a reader that had
  not been told about it.
- *Arizona, 220 model_conflict.* The SNAP Detail page prints a `Total` row
  under each of four regions and a `Grand Total`; the model emitted the four
  regional subtotals under the one label `Total`, which the parser does not
  carry. The county rows and `GrandTotal` all agree.
- *Indiana, 8 parser_only and 1 model_conflict.* The statewide report for
  November 2024 (`MMR-STATEWIDE-en-usNOV2024.pdf`) was a candidate page the
  model declined: its note says a statewide table with one row per measure
  "does not qualify" as a table with one row per county, a reading the
  instruction's wording invited. Its eight cells (November 2024 and the
  year-ago November 2023 columns) were accounted for on 2026-10-15 and equal
  the parser's (rechecked 2026-12-04 by text extraction: the archived PDF
  prints the parser's values). The ninth is Howard County, July 2025 benefits, where the
  model put the year-ago column's dollars (2,052,430, July 2024) under July
  2025 beside the right value (2,019,034): a month-label slip in one cell of
  640 reports. The 1,536 model_only rows are the prior-month and year-ago
  columns the parser takes from a report's own month where it has one.
- *Ohio, 17 parser_only.* Statewide `benefits_usd`, one per report: the
  parser reads it from a statewide line, not from the county table, which
  prints no dollars. Out of the double read's scope by design.
- *Louisiana, 2,002 model_only.* 924 are rows the parser does not emit one by
  one: the nine region totals and the Other and Virtual 1 rows, 154 in each of
  the six measures. 1,078 are persons read from the age report's total column,
  for every unit and month; the parser takes persons from the participation
  report instead. Applications, adults and children are parser measures under
  the schema's own names and were compared, 924 cells each, all agreeing. None
  is a parser cell unread. (Rechecked 2026-12-04: the run of 2026-11-03 has the
  same shape, 297 cells in each measure on the same eleven rows over 27 months
  and 2,079 more persons on 77 units; the summary of 2026-10-15 is not kept.)

The adjudication rule (reread a `parser_only` cell on a page where the model
read the same file, month and measure for another unit) found no page for
any of the 26, because each sits on a one-unit page; the two Indiana cases
were checked against the page instead (rechecked 2026-12-04 by text
extraction of the archived PDFs). Three follow-ups came out of the run: the instruction should say a one-unit
statewide table qualifies; `adjudicate` should reread a `parser_only` cell's
own page when no other page has it; and a repeated label like Arizona's
regional `Total` would be worth a hint. All three were done on 2026-12-22,
the last by counting those rows as `model_only`; the pages already read keep
their October answers.

## Results, 2026-11-03: South Dakota

South Dakota's 39 Wayback PDFs (2023-01 to 2026-03) supply the panel's
`persons_adults` and `persons_children` for those months (flagged
`pdf_series`) and entered the parse after the October read. They were read
on 2026-11-03: `plan --source sd` found 78 candidate pages (two a PDF), one
Message Batch (`msgbatch_01Wo7XNyNSaEwBb6ckND6XhY`), every request succeeded,
276,382 input and 523,680 output tokens, $0.15 at Haiku 5.5's batch rate.

| source | parser cells | matched | agree | disagree | parser_only | model_only | model_conflict |
|---|---|---|---|---|---|---|---|
| sd | 5,226 | 5,226 | 5,226 | 0 | 0 | 7,839 | 0 |

All 5,226 adults and children cells agree. The 7,839 `model_only` rows are
the PDFs' households, persons and benefit dollars, which the model read and
the parser does not keep from the PDF: the panel's South Dakota series for
those measures is the dashboard's (`docs/sources/sd.md`), and the PDF is
its check, so there is no parser value to compare. `adjudicate` had nothing
to send.

`manifest.jsonl` and `summary.md` are regenerated against the archive and
interim tables of 2026-11-03, which hold reports parsed since October. The
pages the model had not read were sent the same day: `submit` with no
source list skips the 2,486 pages already in a read batch and sent 304
(Indiana 179, Louisiana 90, Michigan 26, Ohio 6, South Carolina 2, Arizona
1) in two batches (`msgbatch_01M7tt2jTAUCPAHxduvDugQg`,
`msgbatch_01SccFiDWGMWhYo6vaDTMzm1`), every request succeeded, 1,099,683
input and 620,847 output tokens, $0.21 at the batch rate. Across the ten
sources the manifest lists 18,824 pages (2,790 candidates) and the summary
counts 89,314 parser cells, 88,923 agree and 0 disagree. Nothing was sent to
`adjudicate`. (Corrected 2026-12-22: this said that `adjudicate` had nothing to
send, but its rule selects one `parser_only` cell of that run, Allen Parish's
April 2025 applications.)

The comparison leaves out a measure the parser derives from others (flag
`derived`): no page prints it, so there is nothing for the model to have
read. Missouri's `persons_adults` (persons less children) is the one such
measure, 4,797 cells across its 41 reports. A unit the parser builds by
adding rows the page does print is compared, though it too is flagged
`derived`: Ohio's Def/Paulding from September 2026, when the report prints
Defiance and Paulding apart (`SUMMED_UNITS`). The model's reads of the two
rows are added the same way before the comparison, so a misread addend or a
wrong sum shows as a disagreement. Where the model missed one of the two,
or read one with two values, the rows are left as read and the unit shows
as `parser_only`. (Ohio's reports from September 2026 on were read on 2026-12-22, and both Def/Paulding rows agree.) A file whose footers carry the
wrong month reads under that month on the model's side: every footer of
Ohio's August 2026 report prints "July 2026" under an August title
(`parse/oh.py`), so the model keys its 348 cells to July and the parser to
August; re-keyed on the file, all 348 agree. The 4 `parser_null` cells are in another file: the Statewide row of the
July 2026 report, whose SNAP table prints May 2026's row (667,154
households, 1,281,674 persons). The parser nulls it as a `source_defect`
and the model read it as printed. The August 2026 report's Statewide row is
its own; its defect is the footers.

The `parser_only` cells, 379, each accounted for from the rows of `diff.parquet`: Ohio's 20 Statewide
`benefits_usd` cells (one per report, as under 2026-10-15); Ohio's 348
August 2026 cells above; Indiana's 8 Statewide cells of November 2023 and
2024 (the declined statewide report) and Howard County's July 2024 dollars
(the month-label slip under 2026-10-15); and two cells the model did not
read on pages it otherwise read, Dubois County September 2024 dollars
(310,975) and Allen Parish April 2025 applications, where the parser's
value stands. Thirteen result pages from October are left out of
`reads.parquet` because a newer copy of their month replaced the file the
parsers read; `collect` names them when it runs.

## Results, 2026-12-22

One batch (`msgbatch_01MqmYToHRHWjanUHRW52n9Y`) read the 592 candidate pages no
batch had sent, in 94 files: Alabama 154, Arizona 4, Hawaii 48, Indiana 3,
Kansas 202, Louisiana 30, Maryland 68, Michigan 52, New Jersey 6, Ohio 6, South
Carolina 1 and Vermont 18. Every request succeeded, with 2,506,242 input and
2,350,531 output tokens, $0.71 at the batch rate (estimate $1.01). Six pages
came back with no usable month and are `unparsed`.

Over the fifteen sources the summary counts 143,278 parser cells: 129,540 agree,
62 disagree, 12,627 are `parser_only`, 1,015 are `model_conflict` and 34 are
`parser_null`. The five sources read for the first time:

| source | parser cells | agree | disagree | parser_null | parser_only | model_conflict | share compared |
|---|---|---|---|---|---|---|---|
| al | 8,901 | 4,569 | 60 | 0 | 4,272 | 0 | 52% |
| hi | 855 | 648 | 0 | 30 | 177 | 0 | 79% |
| ks | 36,432 | 29,227 | 2 | 0 | 7,196 | 7 | 88% |
| md | 3,450 | 1,850 | 0 | 0 | 600 | 1,000 | 54% |
| vt | 1,152 | 1,152 | 0 | 0 | 0 | 0 | 100% |

The share compared is agree and disagree over the parser cells that hold a value. Newer
reports of seven of the ten sources read before raised their agreeing cells by 3,171, with no
disagreement.

**The 62 disagreements are all misreads by the model.** They were checked against
the pages by a Claude Code session on 2026-12-22, not by a person and not by
`adjudicate`.

- *Alabama, 60.* On one page each of the April and September 2024 reports the model took
  Table 20, child support cases by county, for SNAP households. All 60 of its
  values are on those pages, and the parser's are in Table 19, before them.
- *Kansas, 2.* The page prints 122 households for Elk County in January 2023 and 605 for Ellis
  County in February 2023, as the parser has them. The model read 123 and 609.

**What was not compared**, by cause:

- *Kansas, 7,196.* 3,360 are the eight months the state did not publish by county (April to June
  2021 and February to June 2024), which the parser holds as null, so there was nothing to read. 3,456 are on
  the second pages of October 2019 to March 2021, which print no month. The other 380 were read, and all
  match: the state labels August 2022's second page August 2021, and on July 2025's the
  model put the region in the county's name.
- *Alabama, 4,272.* Table 19's heading, month and rows are split across pages, and the
  model gives no row it cannot date or name, as it is told. Sending the page before
  with each such page would close most of this and of Kansas's 3,456.
- *Maryland, 600.* The dollar table is headed "Net Expenditures", which the model
  took for benefits in the reports for fiscal 2023, 2026 and 2027 and declined in
  those for 2024 and 2025.
- *Maryland, 1,000 `model_conflict`.* The model read the tables of households with
  children, seniors and the like as households too. On the SNAP Cases page itself
  its value is the parser's in all 1,000.
- *Hawaii, 177.* Nine months are in the fiscal 2020 summary, whose pages print a file name
  where the page hint looks for the summary's title and name fewer than the five places the pre-filter asks
  for otherwise, so none was sent. September 2023 and April
  2024 are on pages the model could not date. February 2021's four branches were read
  under their initials (`OB`), and all 12 values match.
- *Hawaii, 30 `parser_null`.* May and June 2021, which the summary prints as zeros
  because they had not happened; the parser marks them `not_reported`.
- *The ten sources read before, 382.* The 379 of 2026-11-03 and the Statewide
  `benefits_usd` of Ohio's three new reports.

`adjudicate` was not sent. Its rule rereads a `parser_only` cell on every page where
the model read the same file, month and measure, one cell a request, and when half a
table is missing that is every cell of the other half: 5,324 requests, about $255.
It suits a run whose `parser_only` cells are few.

Two faults in the comparison showed (issue #42): `parser_only` counts cells the
parser itself holds as null, and `unit_norm` does not match a county read with its
region (Kansas) or a branch read by its initials (Hawaii).

## Limits

- The pre-filter assumes a county table names at least five counties on a
  page, and the program on that page or within the two county pages before
  it. A table continued onto a page with four or fewer county rows, or a
  table whose program name sits three or more pages before a continuation,
  would be missed; its cells show as `parser_only`, which is where to look.
- Indiana's reports name one county each, so the county test never fires;
  the page hint (the SNAP table's `Number of households receiving SNAP
  benefits` row) finds them instead. A new source of that shape needs a hint.
- Spreadsheet sources (Tennessee, North Carolina, and every CSV or workbook
  source) are not covered. Their cells are read by a library, not from a
  layout, so a row shift is less likely there, but it is not measured.
- Only files the interim rows cite are read. A report the parser skipped
  entirely is not.
- A table continued onto a page that prints no month or no headings is not compared
  there, which leaves out nearly half of Alabama's cells and a tenth of those Kansas prints
  (*Results, 2026-12-22*; issue #42).
- North Carolina's timeliness figures come from PDFs and are not covered. They are not county counts.
- The model's read is the noisier side. Most disagreements will be model
  errors, which is why each one is reread by Opus before a person looks, and
  why a disagreement is never a parser defect until someone has opened the
  page.
