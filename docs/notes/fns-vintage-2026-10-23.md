# FNA state monthly data: the 2026-10-23 vintage against 2026-10-02

Written 2026-10-23, the day the second vintage was archived. The site
design (`docs/site/design.md`) needs a vintage rule, and FRAC's tracker (`frac-tracker`)
had said USDA revised its figures in September 2026, so the question was
whether the panel's only FNS archive (fetched 2 October, "data as of
2026-09-11") predated that revision.
Rechecked 2026-12-04: it did not. September 22 is the day FRAC revised its
own graphs and table "to reflect those adjustments", not the date of USDA's
change. FRAC gives the national July 2025 figure as revised from 42,012,830
to 41,599,407, and the 2 October zip (served with a Last-Modified of
15 September 2026) already prints 41,599,407. `snap-panel fetch fns` on 23 October
stored a new zip (`snap-zip-fy69tocurrent-10.zip`, data as of 2026-10-09,
page updated 2026-10-20) beside the old one (`-9.zip`). Both were parsed
with `parse fns --vintage` and the state-level cells compared.

## What changed

| | cells | of |
| --- | ---: | ---: |
| state-level cells compared (51 jurisdictions, 84 months, 3 measures) | 12,852 | |
| cells that differ | 514 | |
| of which July 2026, null (`not_reported`) in the old file and a value in the new | 153 | 153 |
| of which August and September 2026, null in both (only `data_as_of` moved) | 306 | 306 |
| revisions to a month both files report | 55 | 12,393 |

The 55 revisions: 49 to benefits, 3 to households, 3 to persons.

Persons and households:

| state | month | measure | 2026-10-02 | 2026-10-23 | change |
| --- | --- | --- | ---: | ---: | ---: |
| Georgia | 2026-05 | persons | 1,320,870 | 1,362,138 | +3.1% |
| Georgia | 2026-05 | households | 651,795 | 669,749 | +2.8% |
| Georgia | 2026-06 | persons | 1,196,489 | 1,354,676 | +13.2% |
| Georgia | 2026-06 | households | 589,416 | 663,282 | +12.5% |
| Massachusetts | 2026-06 | persons | 889,327 | 900,030 | +1.2% |
| Massachusetts | 2026-06 | households | 560,772 | 566,923 | +1.1% |

Benefits, the ones over one percent:

| state | month | 2026-10-02 | 2026-10-23 | change |
| --- | --- | ---: | ---: | ---: |
| Tennessee | 2024-10 | 147,993,399 | 157,878,122 | +6.7% |
| Tennessee | 2025-05 | 140,318,213 | 142,534,676 | +1.6% |
| North Dakota | 2025-09 | 18,785,807 | 9,810,100 | −47.8% |
| North Dakota | 2025-10 | 1,018,891 | 9,994,701 | +881% |
| California | 2025-11 | 1,043,257,789 | 1,031,256,452 | −1.2% |
| California | 2025-12 | 966,866,570 | 1,022,936,784 | +5.8% |
| California | 2026-05 | 987,579,616 | 973,101,767 | −1.5% |
| California | 2026-06 | 984,630,942 | 967,221,229 | −1.8% |
| Georgia | 2026-06 | 223,379,489 | 248,953,865 | +11.5% |
| Connecticut, Maine, Rhode Island, Vermont | 2026-05 and 2026-06 | | | −0.9 to −1.4% |

The other 36 benefits revisions are under one percent, most of them
California months from October 2024 moving by hundredths of a percent.

## What it means for the panel

- **Georgia.** The June 2026 figure in the old file (Georgia −19 percent
  from July 2025) was an FNA-side defect: on the new vintage Georgia is
  −8.4 percent to June 2026, and its May figure moves too. FNA has revised Georgia this way before (its December 2025 figure was cut
  by 300,000 on revision); this time the revision runs the other way.
- **North Dakota.** The September and October 2025 benefits in the old file
  were a transposition or a partial month (18.8 million then 1.0 million);
  the new file has 9.8 and 10.0 million, in line with its neighbors. North
  Dakota's October 2025 *persons* figure, a tenth of its neighbors, is
  unchanged, so the timing track's hand exclusion of North Dakota stands.
- **The national path.** July 2025 is unchanged at 41,538,635. June 2026
  moves from 36,299,605 to 36,468,495 (−12.6 to −12.2 percent); July 2026
  is new at 36,034,904 (−13.2 percent). Arizona is −50.8 percent to July
  2026 on FNA's count.
- **Preliminary months.** The `fns_state_latest_month` workbooks label June
  2026 "Preliminary" and July 2026 "Initial". Since the same day, `parse
  fns` reads those headers and flags the months `fns_preliminary` and
  `fns_initial`, which the site design's tile grid wants.
- **The vintage rule.** The design's proposed rule stands: one named vintage
  per build, its date and hash in every footer, and the previous build's
  data kept at a dated path. The two vintages archived here are the first
  pair the rule can be tested on.

## Method

Both vintages are in `data/raw/fns_state_monthly/` and in the fetch log.
`parse fns --vintage 2026-10-02` and `--vintage 2026-10-23` each write
`data/interim/fns_state_monthly.parquet`; the comparison was a full outer
join of the state-level rows on state, month and measure. The command's
default (no `--vintage`) takes the latest archived file, so `build` now
reconciles against the 23 October figures.

From 2026-12-23 `snap-panel validate fns-vintages 2026-10-02 2026-10-23`
makes the comparison and gives these counts, and
`tests/test_fns_vintages.py` holds it to them. It compares 12,391 cells
where the table above has 12,393, because `parse fns` has since nulled
North Dakota's October 2025 persons and households as misprinted in both
files.
