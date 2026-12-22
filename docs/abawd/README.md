# ABAWD time-limit waivers by county and quarter

For every
county, was the SNAP three-month time limit for able-bodied adults without
dependents (ABAWDs) waived in a given fiscal quarter? Window: FY2025 Q1
(October 2024) through FY2027 Q1 (October 2026), the latest quarter FNA had
posted on 2026-10-23 (FY2026 Q3 was the latest on 2026-10-02; the two
quarters since were added 2026-10-23).

Output: `data/interim/abawd_waivers.parquet`, built by `uv run snap-panel parse
abawd` from `docs/abawd/waiver_facts.yaml` and the archived Census county
file. 29,628 rows: one per county-equivalent and quarter (3,235 × 9) plus one
state-level row per state and quarter (57 × 9, counting the territories in the
Census file).

## Sources

All archived under `data/raw/fns_abawd_waivers/2026-10-03/` (source id
`fns_abawd_waivers`, 86 files, 19 MB), and the FY26 Q4 and FY27 Q1 status
PDFs, the FY2027 letters for California and Wisconsin and refreshed listing
pages under `.../2026-10-23/`. The termination letter of 2025-10-03 and the
status update of 2026-02-26 are Wayback Machine captures, each under the
date it was captured (`.../2026-10-06/` and `.../2026-11-15/`). Both are the
files as the portal remade them on 2026-07-16, the date in their PDF metadata
and in the Last-Modified header the portal sent, not the files as first
issued. A quarter, waiver or event record in the facts file names its own
`raw_dir` when it is not the 2026-10-03 one, and `parse abawd` refuses to
build when a file the facts cite is not archived. The agency renamed itself the Food and
Nutrition Administration (FNA) in 2026; `fns.usda.gov` redirects.

| What | Where | Archived as |
| --- | --- | --- |
| Listing page: every quarterly status PDF since FY1997 and the per-year letter pages | https://www.fna.usda.gov/snap/waivers/timelimit | `timelimit-index.html` |
| Per-state FNA response letters, FY2025-2029 and FY2020-2024 | `.../timelimit/2025-2029`, `.../timelimit/2020-2024` | `timelimit-2025-2029.html`, `timelimit-2020-2024.html` |
| Quarterly "Status of State ABAWD Time Limit Waivers" PDFs, FY25 Q1 to FY27 Q1 | `fns-prod.azureedge.us/sites/default/files/resource-files/...` | `FY25-Q1-ABAWD-Waiver-Status.pdf` ... `FY27-Q1-ABAWD-Waiver-Status.pdf` |
| 73 FNA response letters (FY2023 to FY2027) whose approval period touches the window | same host | `<st>-abawd-response-fy<year>[-x].pdf` |
| OBBBA ABAWD-waiver implementation memorandum, 2025-10-03 | USDA guidance portal, via the Wayback Machine (the portal returns 403 to non-browser clients) | `obbb-abawd-waivers-implementation-memo-2025-10-03.pdf` |
| FNA landing pages for that memo, the 2025-10-03 termination letter and the 2026-02-26 status update | `fna.usda.gov/snap/...` | `*-page.html` (title only; the bodies are on the guidance portal) |
| Termination letter, 2025-10-03, and "Waiver of the Time Limit – Status Update", 2026-02-26 | USDA guidance portal (`fna.obbb-time-limit-waiver-termination.pdf`, `fna.obbb-time-limit-waivers-reinstatement.pdf`), via the Wayback Machine | `2026-10-06/waiver-termination-letter-2025-10-03.pdf`, `2026-11-15/waiver-status-update-2026-02-26.pdf` |

The quarterly status PDFs name no areas: each lists states under
"statewide", "partial" and "without", as of the first day of the quarter (the
FY26 Q3 PDF says "as of March 1, 2026"). Areas and dates come only from the
letters. The FNA pages say every available letter is posted; some are missing
(see "Not resolved").

## Method

1. Read every status PDF into `status_pdf` in the facts file: the three state
   lists per quarter, exactly as printed. The parser checks that each
   quarter's lists partition the 53 SNAP jurisdictions (50 states, DC, Guam,
   USVI).
2. Read every letter into a `waivers` record: kind (statewide or partial),
   implementation and expiration dates, the areas as written, the whole
   county-equivalents (spelled as in the Census file; the parser refuses
   unknown names and checks the count against the letter's, or against the
   town count where a county is whole because the letter names every one of
   its towns), cities, towns and reservations mapped to their county where
   the mapping is obvious, and areas left unmapped.
3. For each quarter and state, status on the quarter's first day comes from
   the status PDF; which counties are covered comes from the letters in effect
   that day. Where the two disagree, an `overrides` entry says which wins and
   why. The parser raises on any disagreement without an override, so the
   facts file cannot drift silently.
4. Expand to county rows. Statuses:
   - `statewide`: a statewide waiver was in effect.
   - `partial_covered`: the county-equivalent is wholly inside an approved
     partial waiver (a "balance of county", Pennsylvania's Cumberland and
     Butler less one township each, counts as covered at confidence medium).
   - `partial_not_covered`: the state had a partial waiver but this county is
     not wholly inside it. If a city or town inside the county was waived and was mapped to
     it, `note` names it. A county with only a city or a reservation waived
     is therefore *not covered* here; the note carries the city so an
     analysis can treat Wayne County (Detroit city, from FY26 Q3)
     differently. A reservation is named in a county's note only where it
     was mapped by hand (Tuscarora, Poospatuck, Muckleshoot, Eklutna); for
     the rest the note gives a count, and the names are in the facts file's
     `unmapped_areas`.
   - `none`: the state had no waiver.
   - `unknown`: Puerto Rico, American Samoa, the Northern Mariana Islands and
     the Minor Outlying Islands, which run NAP block grants and never appear
     in the status PDFs; and the state-level row where the PDF says partial
     but no letter resolves the areas (see below).
   - The state-level row (`county_fips` null) carries the state reading:
     `statewide`, `none`, `partial_covered` when the state had any waived
     area, with a note giving "N of M county-equivalents wholly waived",
     every waiver's areas as written, and for each waiver the areas not
     mapped to counties ("<waiver> not mapped to counties: ...").
5. `waiver_start` and `waiver_end` are the letter's implementation and
   expiration dates for the waiver(s) covering the row; null when the row has
   no waiver. `source_file` is the letter(s) the fact came from, or the status
   PDF for `none` and unresolved rows. `confidence` is high unless a judgment
   call below lowered it.

Waivers that straddle a quarter boundary are read at the quarter's first day
only. The dates on each row let an analysis move to a monthly variable, and
they are the source to use. `clock.py`'s `covered_in` answers for a month: it
reads the row of the quarter that holds the month and, for a county that row
does not cover, the next quarter's row and its dates. The starts and ends that fall inside a quarter,
through September 2026, are: Alaska 2024-10-31/11-01 and 2025-10-31/11-01;
Arizona 2026-03-01; California 2024-10-31/11-01, 2025-01-31/02-01 (statewide
replaced by statewide), 2025-11-01 (the seven-county waiver starts while the
statewide one runs) and 2026-01-31; Connecticut 2024-11-30/12-01 and
2025-11-30; DC 2024-11-30/12-01; Guam 2026-02-28; Illinois 2024-10-31/11-01,
2025-01-31/02-01 (statewide replaced by statewide) and 2026-01-31; Kentucky
2024-11-30/12-01 and 2025-11-30/12-01; Michigan 2025-02-28/03-01, 2025-11-01
and 2026-02-28; Minnesota 2025-12-01; Nevada 2025-01-31/02-01 (statewide
replaced by statewide) and 2026-01-31/02-01; New Jersey 2025-01-31/02-01 and
2026-01-31/02-01; New York 2025-02-28/03-01 and 2026-02-28/03-01; Pennsylvania
2025-08-31; Rhode Island 2025-02-28/03-01 and 2026-02-28; Washington
2025-01-31/02-01 and 2026-01-31. Inside FY27 Q1, after the last reading date:
Alaska, California and Michigan 2026-10-31 (California's FY2027 waiver starts
11-01), Kentucky and Minnesota 2026-11-30.

## The effective-date finding

FNS's implementation memorandum of 2025-10-03 ("SNAP Provisions of the One Big
Beautiful Bill Act of 2025 – ABAWD Waivers", archived) says:

- Section 10102 of OBBBA (P.L. 119-21, signed 2025-07-04) amended section
  6(o)(4) of the Food and Nutrition Act so that only areas with unemployment
  over 10 percent qualify (Alaska and Hawaii: 1.5 times the national rate)
  and removed the "lack of sufficient jobs" criterion. "The statutory changes
  to ABAWD waiver criteria ... were effective upon enactment", that is
  2025-07-04. All later requests are judged under the amended statute, and
  waivers may not exceed 12 months.
- FNA "strongly encourages" states to terminate active waivers approved under
  the old criterion and "will terminate any such ABAWD waivers 30 days after
  issuance of this memorandum", that is 2025-11-02. Waivers expiring on or
  before that date needed no action.

What happened next, from the archived letters and the court record:

- 2025-10-31: the U.S. District Court for the District of Rhode Island
  (Rhode Island State Council of Churches v. Rollins, 1:25-cv-00569)
  granted a temporary restraining order from the bench, and its written
  order of 2025-11-01 (ECF 19, paragraph 7) enjoined FNA "from terminating
  any ... ABAWD waivers before the waivers' expiration dates on the ground
  that the waivers were approved due to lack of sufficient jobs". A
  stipulation of 2025-12-22 kept it in force until each waiver expired, and
  the case was dismissed as moot on 2026-03-03.
- 2026-02-26: FNA's "Waiver of the Time Limit – Status Update" told states
  that, because of the litigation, the terminated waivers "will remain in
  effect through their original expiration date"
  (`waiver-status-update-2026-02-26.pdf`; "Not resolved" has what it adds).
  FNA's 2026-03-30 letter to
  Oregon (`or-abawd-response-fy2026-b.pdf`) recounts the 2026-02-26 notice
  and moves Oregon's replacement waiver so the two do not overlap.
- The 18 waivers this touched are exactly the old-criterion approvals that
  ran past 2025-11-02: California, Illinois and Nevada (statewide to
  2026-01-31), DC and USVI (to 2025-12-31), Guam (to 2026-02-28),
  Connecticut and Kentucky (to 2025-11-30), New Mexico and Oregon (to
  2025-12-31), New Jersey and Washington (to 2026-01-31), Michigan, New York
  and Rhode Island (to 2026-02-28), Minnesota, Montana and North Dakota (to
  2026-06-30). Appendix A of FNA's 2026-02-26 status update lists the same
  18 (its date for Guam differs, see "Not resolved").

So the new standard governed every approval from 2025-07-04. The
old-criterion waivers stayed in force throughout, because the Rhode Island
order (oral 2025-10-31, written 2025-11-01, ECF 19 paragraph 7) and the
stipulation of 2025-12-22 (ECF 48) barred FNA from ending them early. Only
FNA's notice to states waited until 2026-02-26. Statewide waivers vanished
because the four in FY26 Q2 expired by the end of February 2026 and could
not be renewed under the 10 percent test. California, Illinois and Nevada
expired on 2026-01-31: California got seven counties, Nevada one county
plus reservations, Illinois nothing. Guam's ran to 2026-02-28 by its letter
(2026-01-31 by FNA's Appendix A). FNA's own FY26 Q2 status PDF (as of
2026-01-01) lists the 12 of the 18 still running that day as in effect.
Connecticut and Kentucky had ended on 2025-11-30, and DC, New Mexico, Oregon
and USVI on 2025-12-31; the PDF lists Connecticut, DC and USVI with no
waiver and Kentucky, New Mexico and Oregon as partial under their FY2026
waivers. That agrees with the letters and is the reading used here. Rows
that rest on one of the 18 in FY26 Q2 carry confidence medium and a note,
because how each state actually applied the time limit between November
2025 and February 2026 is not knowable from these sources. So does a county
row not wholly waived whose note names a city, town or reservation one of
the 18 waived: Kent and Oakland in Michigan, Kent, Providence and
Washington in Rhode Island, and King in Washington (decided 2026-12-08).

Nevada's releases say it applied the time limit statewide from 2025-12-01
("As of Dec. 1"), while its waiver was still in force, and that about 43,000
people lost benefits on 2026-03-01, after the waiver ended on 2026-01-31. It began
restoring them on 2026-03-03 (Nevada DHS releases of 2026-02-23 and
2026-03-03).

Section 10102 also widened the ABAWD population (ages 18 to 64, parents of
children 14 and older; homeless, veteran and former-foster-youth exceptions
removed; new exceptions for American Indians). The change was effective on
enactment, 2025-07-04, but reaches each person only when screened, at
application or recertification. FNA's information memorandum of
2025-09-04 says "State agencies must apply updated exceptions to new and
ongoing participants after they are screened, in accordance with 7 CFR
273.24(k)." That changes who the waiver protects, not which areas are
waived, and is not in this table.

## Judgment calls

Each is recorded in the facts file next to the record it affects.

| Call | Source | Effect |
| --- | --- | --- |
| Delaware, FY25 Q1: the status PDF says statewide, the letters say the statewide waiver expired 2024-09-30 and a partial one (Kent, Sussex, Wilmington) began 2024-10-01. Letters win. | `de-abawd-response-fy2024.pdf`, `de-abawd-response-fy2025.pdf`, FY25 Q2 PDF (lists Delaware partial) | partial, confidence medium |
| Alaska, FY25 Q1: the FY2024 letter says "throughout the State" but approves a table of 27 of 30 boroughs; the status PDF says partial. Treated as the 27. | `ak-abawd-response-fy2024-b.pdf` | partial, confidence medium |
| Arizona, FY25: the letter's expiration reads "September 31, 2025"; taken as September 30. | `az-abawd-response-fy2025.pdf` | none |
| Maine, FY25: the letter's expiration reads "September 30, 2024" for a waiver implemented 2024-10-01; taken as 2025-09-30, which matches the status PDFs (partial FY25 Q1 to Q4, none FY26 Q1). | `me-abawd-response-fy2025.pdf` | none |
| Hawaii, Massachusetts, Virginia, FY25 Q4: the status PDF says partial as of 2025-07-01 but the only posted approvals expired 2025-06-30 and no FY2025 letters are posted. (Maryland, whose waiver expired the same day, is listed as none, so FNA probably held renewals it never posted.) | FY25 Q4 PDF, `hi-`, `ma-`, `va-abawd-response-fy2024.pdf` | every county `partial_not_covered`, confidence low |
| Arizona, FY26 Q1 and Q2: the status PDF says partial, but the FY2025 waiver expired 2025-09-30 and the FY2026 request (submitted 2025-09-26 for 2025-10-01) was approved 2026-03-12 with implementation 2026-03-01. | FY26 Q1 and Q2 PDFs, `az-abawd-response-fy2026.pdf` | every county `partial_not_covered`, confidence low |
| USVI, FY25 Q1: statewide per the PDF; the approval covering October to December 2024 (FY2023 letter) was not archived. | FY25 Q1 PDF | statewide, dates null, confidence medium |
| Sub-county areas (cities, towns, townships, reservations) do not make a county covered. Cities and towns were mapped to their county by hand where obvious (Wilmington, Trenton, Camden, Detroit, Flint, Grand Rapids, Pontiac, Racine, Baltimore-area and Rhode Island places, Pennsylvania municipalities, two New Hampshire towns, Tuscarora and Poospatuck reservations in New York, Muckleshoot in Washington, Eklutna in Anchorage). Connecticut's and Massachusetts's fiscal 2024 towns were mapped to their counties by the Census town list. Reservations elsewhere, Connecticut's fiscal 2025 towns, Maine's towns and labor market areas, and Massachusetts's two NECTAs were left as written. | all letters | not-covered rows carry the areas in `note`; confidence medium where reservations or cities are unmapped, low where towns or NECTAs left as written could add up to whole counties (Connecticut FY2025, Maine, Massachusetts) |
| A county every one of whose towns a letter waives is covered (decided 2026-12-08). Connecticut's and Massachusetts's fiscal 2024 letters were counted town by town against the Census town list: Connecticut's 137 towns are all of Fairfield, Hartford, New Haven, New London and Windham counties, 21 of Litchfield's 26 and Somers in Tolland; Massachusetts's 44-town area holds all of Bristol County, all of Barnstable County but Falmouth, which the letter waives on its own, and 10 of Plymouth County's 27 towns. With every Connecticut town mapped, no unmapped area could make Litchfield, Middlesex or Tolland whole, so the rule that lowers a not-covered row for unmapped towns no longer applies to them. | `ct-abawd-response-fy2024.pdf` (Table 1), `ma-abawd-response-fy2024.pdf` (Tables 3 and 9) | covered, confidence high, with a note giving the county's town count: Connecticut FY25 Q1, Massachusetts FY25 Q1 to Q3; Connecticut's other three counties FY25 Q1 not covered, confidence high |
| A slip in a letter's prose does not lower confidence where the letter's table and FNA's approval settle the fact (decided 2026-12-08). California FY2027: the prose says three counties and the table lists seven, all approved; taken as the seven at confidence high, where it was medium from 2026-10-23. The same holds for California's seven-county modification, Arizona, Kentucky, Michigan and Wisconsin FY2026; each record's `note` gives the slip. | `ca-abawd-response-fy2027.pdf`, `ca-abawd-response-fy2026-b.pdf`, `az-`, `ky-`, `mi-`, `wi-abawd-response-fy2026.pdf` | none (California FY2027 starts after the last reading date) |
| A row read on a quarter's first day when no approval it rests on existed yet: confidence medium, with a note giving the letter's date (decided 2026-12-08). An earlier letter that approved the same areas for that day counts (`first_approved`). Kentucky FY26 Q2 (letter of 2026-02-09, waiver from 2025-12-01) and Wisconsin FY26 Q1 (letter of 2025-11-20, waiver from 2025-10-01). Not-covered rows do not rest on the letter and are not lowered. The other letters dated after their waiver starts span no quarter's first day: Arizona FY2026, Illinois's second FY2025 letter, Kentucky FY2024, Michigan FY2026, Nevada FY2025 and FY2026, New Jersey FY2026 and Rhode Island FY2025; California's seven-county modification (2026-02-10, from 2025-11-01) spans 2026-01-01, when the statewide waiver governs every California row. Oregon's FY2026 letter (2026-03-30, from 2026-01-01) moved a waiver of the same five areas approved 2025-11-20 from 2025-12-01, which governed on 2026-01-01. DC's FY2025 reissue prints no date; the letter it reissues is dated 2025-01-13 for a waiver from 2025-01-01, and on that day the districtwide approval of 2024-04-26, to 2025-11-30, governed. | `ky-`, `wi-abawd-response-fy2026.pdf` | Kentucky's five counties and state row, Wisconsin's state row: medium |
| Pennsylvania's "balance of county" areas (Cumberland less Hampden Township, Butler less Cranberry Township) count as covered. | `pa-abawd-response-fy2024.pdf` | covered, confidence medium |
| Overlapping waivers (Michigan and Minnesota from late 2025 had an old-criterion waiver and a new one in effect at once) are unioned; California on 2026-01-01 had both a statewide waiver and the three-county partial approval of 2025-10-23 (which a letter of 2026-02-10 widened to seven counties from 2025-11-01), and statewide governs. | letters | note on the row |
| FY26 Q3 is evaluated at 2026-04-01 although the PDF is "as of March 1, 2026"; none ends in March 2026, and the two that start then, Arizona's and New York's, start on March 1. | FY26 Q3 PDF | none |
| Two-year approvals (California, DC, Illinois, Nevada, Guam, Pennsylvania 1B) were rescinded and reissued as one year in spring 2025; the reissued dates are used. | `*-c.pdf`, `*-b.pdf` letters | none |

## States by quarter

S = statewide, P n/m = partial with n of m county-equivalents wholly waived
(sub-county areas excluded), P? = partial per the status PDF with no letter to
resolve the areas, - = none. States never waived in the window are listed
once at the end.

| State | FY25 Q1 (2024-10) | FY25 Q2 (2025-01) | FY25 Q3 (2025-04) | FY25 Q4 (2025-07) | FY26 Q1 (2025-10) | FY26 Q2 (2026-01) | FY26 Q3 (2026-04) | FY26 Q4 (2026-07) | FY27 Q1 (2026-10) |
|---|---|---|---|---|---|---|---|---|---|
| AK | P 27/30 | P 29/30 | P 29/30 | P 29/30 | P 29/30 | P 20/30 | P 20/30 | P 20/30 | P 20/30 |
| AZ | P 14/15 | P 14/15 | P 14/15 | P 14/15 | P? 0/15 | P? 0/15 | P 1/15 | P 1/15 | P 1/15 |
| CA | S | S | S | S | S | S | P 7/58 | P 7/58 | P 7/58 |
| CO | P 18/64 | P 18/64 | P 18/64 | P 18/64 | - | - | - | - | - |
| CT | P 5/8 | P 0/8 | P 0/8 | P 0/8 | P 0/8 | - | - | - | - |
| DE | P 2/3 | P 2/3 | P 2/3 | P 2/3 | - | - | - | - | - |
| DC | S | S | S | S | S | - | - | - | - |
| HI | P 2/5 | P 2/5 | P 2/5 | P? 0/5 | - | - | - | - | - |
| IL | S | S | S | S | S | S | - | - | - |
| KY | P 98/120 | P 117/120 | P 117/120 | P 117/120 | P 117/120 | P 5/120 | P 5/120 | P 5/120 | P 5/120 |
| ME | P 0/16 | P 0/16 | P 0/16 | P 0/16 | - | - | - | - | - |
| MD | P 5/24 | P 5/24 | P 5/24 | - | - | - | - | - | - |
| MA | P 7/14 | P 7/14 | P 7/14 | P? 0/14 | - | - | - | - | - |
| MI | P 82/83 | P 82/83 | P 80/83 | P 80/83 | P 80/83 | P 80/83 | P 15/83 | P 15/83 | P 15/83 |
| MN | P 15/87 | P 15/87 | P 15/87 | P 17/87 | P 17/87 | P 17/87 | P 17/87 | P 1/87 | P 1/87 |
| MT | P 0/56 | P 0/56 | P 0/56 | P 0/56 | P 0/56 | P 0/56 | P 0/56 | - | - |
| NV | S | S | S | S | S | S | P 1/17 | P 1/17 | P 1/17 |
| NH | P 0/10 | P 0/10 | P 0/10 | P 0/10 | - | - | - | - | - |
| NJ | P 17/21 | P 17/21 | P 20/21 | P 20/21 | P 20/21 | P 20/21 | P 1/21 | P 1/21 | P 1/21 |
| NM | S | P 29/33 | P 29/33 | P 29/33 | P 29/33 | P 1/33 | P 1/33 | P 1/33 | P 1/33 |
| NY | S | S | P 61/62 | P 61/62 | P 61/62 | P 61/62 | P 0/62 | P 0/62 | P 0/62 |
| ND | P 3/53 | P 3/53 | P 3/53 | P 1/53 | P 1/53 | P 1/53 | P 1/53 | - | - |
| OR | P 31/36 | P 30/36 | P 30/36 | P 30/36 | P 30/36 | P 0/36 | P 0/36 | P 0/36 | P 0/36 |
| PA | P 60/67 | P 60/67 | P 60/67 | P 60/67 | - | - | - | - | - |
| RI | P 0/5 | P 0/5 | P 0/5 | P 0/5 | P 0/5 | P 0/5 | - | - | - |
| SD | P 7/66 | P 7/66 | P 7/66 | P 7/66 | - | - | - | - | - |
| VA | P 12/133 | P 12/133 | P 12/133 | P? 0/133 | - | - | - | - | - |
| WA | P 38/39 | P 38/39 | P 38/39 | P 38/39 | P 38/39 | P 38/39 | - | - | - |
| WI | P 8/72 | P 8/72 | P 8/72 | P 8/72 | P 0/72 | P 0/72 | P 0/72 | P 0/72 | P 0/72 |
| GU | S | S | S | S | S | S | - | - | - |
| VI | S | S | S | S | S | - | - | - | - |

Never waived in the window: AL, AR, FL, GA, ID, IN, IA, KS, LA, MS, MO, NE,
NC, OH, OK, SC, TN, TX, UT, VT, WV, WY.

Of the panel's 34 states, 18 had a waiver in at least one quarter: Arizona,
California, Colorado, Connecticut, Hawaii, Illinois, Maryland, Massachusetts,
Michigan, Minnesota, Montana, New Jersey, New York, Oregon, Pennsylvania,
South Dakota, Virginia and Wisconsin. The other 16 had none in any quarter.
New York was statewide to 2025-02-28, 61 of 62 counties (all but Saratoga) to
2026-02-28, then two reservations. Ohio's last waiver (18 counties) expired
2024-09-30.

Totals: 27 states or territories were partial in at least one quarter (the 25
in the table that show a P, plus California and Nevada from FY26 Q3); 163
state-quarters are partial, 158 of them resolved to a county list from a
letter, 5 unresolved (above). FY26 Q4 and FY27 Q1 (as of July 1 and October
1, 2026) have no statewide waiver anywhere, the same twelve partial states
in both, and 41 without; Montana and North Dakota, partial through FY26 Q3,
let their reservation waivers lapse. Wisconsin's FY2026 waiver (three
reservations) expired 2026-09-30 and its FY2027 waiver (six reservations,
no whole county) began 2026-10-01; California's FY2027 waiver (seven
counties) begins 2026-11-01, after the window. Where "P 0/m" appears the letter is resolved
but names only sub-county areas: reservations (Montana, Oregon and Wisconsin
from FY26, New York FY26 Q3), towns (Connecticut, Maine, New Hampshire, Rhode
Island).

## Not resolved

- The termination letter of 2025-10-03
  (`waiver-termination-letter-2025-10-03.pdf`) is its own two-page letter,
  not the implementation memo: FNA "will terminate all remaining such waivers 30 days from the
  issuance of this letter" and names 19 states and territories, Alaska
  among them; Alaska's old-criterion waiver expired 2025-10-31, before the
  termination date, which is why it is not one of the 18. The status update
  of 2026-02-26 says the waivers "will remain in effect through their
  original expiration date" "due to ongoing litigation and a order from the
  District Court of Rhode Island" (`waiver-status-update-2026-02-26.pdf`),
  and its Appendix A lists the 18 above with the dates used here, with one
  exception: **Guam, January 31, 2026**,
  where the FNA letter (`gu-abawd-response-fy2024-b.pdf`) and this table
  have 2026-02-28. Both dates fall inside FY26 Q2, so no quarterly status
  changes; the monthly reading of Guam's last month is unresolved. The
  status update as served has two pages, the second marked "Page 3 of 3";
  page 2 is missing or was blank.
- Hawaii, Massachusetts and Virginia in FY25 Q4, and Arizona in FY26 Q1 and
  Q2: listed partial by FNA with no letter to say where. FNA's FY2025-2029
  page also links zips of the states' waiver requests (as of 2026-10-23, the
  archived page links eight: four for fiscal 2025, three for 2026, one for
  2027). None is archived, and the table does not use them; a request names
  the areas asked for, not the areas approved.
- Town-level areas in Connecticut's FY2025 letter (68 towns) and Maine's
  (213 towns) were not mapped to counties. Some of those counties may be
  wholly covered; their rows are `partial_not_covered` at confidence low.
  Connecticut's FY2024 letter (137 towns) and Massachusetts's (93 towns and
  two NECTAs) were counted town by town against the Census town list
  (decided 2026-12-08; see "Judgment calls"): Connecticut's covers five of
  its eight counties wholly and Massachusetts's two more than the five it
  names. The towns they name make no other county whole; the nearest is
  Plymouth, with 10 of its 27 towns in Massachusetts's 44-town area and 7
  more in its 12-town area. Connecticut's other three counties are not
  covered at confidence high, since every town in its letter is mapped.
  Massachusetts's stay at confidence low: its towns are counted, but its
  two NECTAs (Athol and Lawrence-Methuen) are not mapped to towns.
  Connecticut and Massachusetts are panel states (Connecticut by
  planning region, which the eight 2020 counties here do not match), and
  Maine is a confirmed source with no parser yet.
- Reservations were not mapped to counties, except four mapped by hand
  (Tuscarora to Niagara and Poospatuck to Suffolk in New York, Muckleshoot
  to King in Washington, Eklutna to Anchorage in Alaska). The others, among
  them one that spans counties (Navajo Nation), are named in no county row,
  which gives only how many there are. The state-level row's note names
  them for each waiver, as `unmapped_areas` in the facts file does.
- The USVI's waiver covering October to December 2024 (FY2023 letter) was
  not archived; the territory has no county data in the panel.
- The status PDFs are FNS's snapshot; state agencies "have the authority to
  discontinue a waiver prior to its expiration date" and early terminations
  are not visible here.
- The FY26 Q4 status PDF (as of 2026-07-01) was not posted as of 2026-10-02
  (page updated 2026-07-16). Add it to `fetch/abawd.py` and the facts file
  when it appears.
