# The measure glosses, read: the data dictionary review (2026-10-24 to 2026-10-28)

`site/dictionary.py` glosses every panel
measure in one sentence, written on 2026-10-23 from the parsers' docstrings
and the sources' item labels, and until this review no person had read them.
This note records who read what, how each gloss was ruled on, what changed
and on what evidence. The rulings themselves are in
`dictionary-review-2026-10-28-rulings.jsonl` beside this note, one line per
measure in the dictionary's own order.

## Who, when, how

- **The read (2026-10-24, Claude Fable 5.1).** Every gloss was set beside the
  column heading, item label or parser line it was written from: the parsers'
  `ITEMS`, `CELLS` and `CLOSURE_REASONS` tables, the `docs/sources/<st>.md`
  notes, and Ohio's key-terms page in the fixture PDF.
  The read proposed a rewording for 29 glosses, left 3 open questions, and
  marked 2 of its own claims as unverified (Louisiana's "SR", LaCAP's
  definition). The 192 measures appear as 167 blocks: California's CF 18
  pairs as their stem, with the two cohort suffixes as blocks of their own.
- **The sheet (2026-10-24).** The read became a private Claude artifact, one
  block per measure with `ok`, `take proposal`, `own wording` and a note,
  rulings saved to the page's store.
- **The rulings (Nathan Carter, 2026-10-26 and 2026-10-28).** One ruling by
  hand on 2026-10-26 (`persons_age_18_59`, take). On 2026-10-28 Nathan ruled
  on the rest in bulk, in session: every gloss with no proposal and a
  conclusive read is `ok`; all 29 proposals are taken; the open questions
  and the unverified claims were checked against outside sources first (next
  section) and ruled by his choice among the wordings offered. The store
  holds the 167 rulings with the notes.

Counts: 132 `ok`, 29 `take proposal`, 6 `own wording`; 35 glosses changed.

## What the outside checks found

The two claims the read could not verify and the three open questions were
checked on 2026-10-28 against the agencies' own documents (fetched that day;
the PDFs are not kept).

- **LaCAP is not "for elderly and disabled people".** DCFS's brochure
  *LaCAP 2, Program Information and Rights and Responsibilities* (Rev. 02/17,
  public.powerdms.com/UATLA1004/documents/325620): "LaCAP is a food
  assistance program for Louisiana residents who are at least 60 years of age
  and receive Supplemental Security Income (SSI) ... a simplified version of
  the Supplemental Nutrition Assistance Program"; eligible if receiving SSI,
  age 60 or older, living alone or buying and preparing food separately, and
  not living with a spouse or own child under 22; certified for 36 months.
  DCFS policy K-1310, *Comparison of Regular SNAP and LaCAP* (effective
  2026-05-01, public.powerdms.com/LADCFS/documents/394407) agrees and adds the
  SDX living-arrangement code. Disability is not a criterion. `households_lacap`
  reworded; `docs/sources/la.md` corrected.
- **Louisiana's SR is the Simplified Report, not a semi-annual report.**
  DCFS policy C-820-SNAP, *Actions on Changes* (effective 2026-10-01,
  public.powerdms.com/ladcfs/documents/398896): "a Simplified Report (SR)
  will be due every six months until the end of the certification period";
  "Since all SNAP households are subject to Simplified Reporting ...
  Incarceration ... must be reported at application, at the Simplified
  Report, and at redetermination". DCFS form OFS 004SR is the *Notice of
  Expiration / Simplified Report*; the CAFÉ customer FAQ calls it the
  simplified report, due on the 5th of the SR month. The gloss now says so,
  and the measure is renamed `closures_failed_simplified_report` in the
  parser (`parse/la.py`), the dictionary and the two
  tests that name it; no committed data carried the old name.
- **RRR is more than recertification.** CDSS All County Letter 18-117
  (2018-09, the CF 18's form and instructions,
  cdss.ca.gov/portals/9/acl/2018/18-117.pdf), *Definitions*:
  "Redetermination/Recertification/Reapplication (RRR): RRR is the annual
  process for re-determining a household's eligibility." The `_rrr` cohort
  gloss, the CF 18 parser's docstring and `docs/sources/ca.md` now say so.
  The same letter defines the Data Cohort Month
  (five months before the submission month for the renewal items, one month
  before for the churn items), timely (SAR 7 before the 11th, RRR by the
  15th of the due month), untimely (after that, in the due month) and late
  (after the due month), which the cohort glosses already matched.
- **WFNJ is New Jersey's TANF.** New Jersey's TANF state plan calls Work
  First New Jersey "New Jersey's assistance component of the Temporary
  Assistance for Needy Families (TANF) program". `households_tanf` reworded
  (the old gloss read as two programs), and the name is spelled as the
  state spells it, Work First.
- **SIEVS** is Louisiana's Statewide Income and Eligibility Verification
  System (Louisiana Administrative Code 67:III, chapter 7); **HiRE** is the
  Louisiana Workforce Commission's job-registration account, which a
  mandatory work registrant must hold (DCFS work-registration policy). Both
  glosses now spell the system out.
- **`applications_expedited`** (the third open question): one gloss naming
  both sources, California's "of those disposed of" and Missouri's undefined
  heading.
- **Not checked, and the gloss says so:** Florida's "Food Assistance Only"
  clients. The DCF workbook's own notes define nothing but two issuance
  footnotes; the gloss keeps "a subset the state does not define".

The facts behind the 29 proposals were rechecked the same day where a
document was at hand: Ohio's key-terms page (fixture PDF, page 2: "Adult
SNAP – An individual over age 22"; "Child SNAP – An individual under age 22
who ... lives with a parent"), Colorado's Definitions sheet and the CF 296
and CF 18 item labels in the parsers.

## What changed in `dictionary.py`

The 29 proposals taken, as the sheet worded them:

- `persons_adults`, `persons_children`: name the states whose definition
  differs (Ohio's 22; Missouri's children probably without the disabled;
  Arizona, Florida, Michigan and New Jersey undefined).
- `persons_age_18_59`, `persons_age_60plus`, `persons_disabled`: Missouri's
  four exclusive categories, New Jersey's and Oregon's overlapping subsets.
- `persons_students`, `persons_homeless`: Oregon's own labels (students of
  higher education; unhoused individuals) and that they overlap.
- `households_tanf`: one program, Work First New Jersey.
- `applications`: Colorado counts applications processed, lagged a month;
  Indiana does not define its count.
- `applications_expedited_issued_{1_3d,4_7d,over_7d}`: of the applications
  found entitled to expedited service.
- `cases_added_approved_overdue_{1_30d,31_60d,61_90d,91d_plus}` and
  `recertifications_continued_overdue_{...}`: federally funded only, as the
  parent item says.
- `closures_es_incomplete_application`: "for ongoing benefits".
- `abawd_active`, `abawd_closed`: North Carolina's undefined counts, no
  longer glossed as more than the source says.
- `renewals_late_eligible` (with or without a loss of benefits),
  `renewals_late_eligible_loss` (prorated applications included),
  `renewals_not_renewed_reapplied_m{1,2,3,4}_ineligible` (withdrawals
  included).

The 6 own wordings, from the checks above: `households_lacap`,
`closures_failed_simplified_report` (renamed), `_rrr`,
`applications_expedited`, `closures_sievs_noncompliance`,
`closures_work_registration`.

Everything else (132 glosses) stands as written on 2026-10-23.

## Outside the dictionary, same cause

`parse/ca_cf18.py` (docstring), `docs/sources/ca.md` (RRR),
`docs/sources/la.md` (LaCAP). The
build's check that every panel measure has a gloss is in
`tests/test_site_mechanism.py` and `tests/test_site_data.py`; the suite
passed after the rename.
