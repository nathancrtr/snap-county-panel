# Why New York's SNAP benefit dollars do not match FNA

Written 2026-10-02. Data: `data/panel/reconciliation_ny.parquet`
built from the 2026-10-02 archives of the FNA fiscal-year workbooks (data as of
2026-09-11 for FY24 onward) and the data.ny.gov caseload CSV (rows updated
2026-09-29). The scripts that produced the tables were not kept in the
repo; every number here can be recomputed from the two archived raw files
plus the FNA State Activity Reports and FNS-388A county file cited below.

## Short answer

The two sides measure different things. From July 2023 the difference sits
on the FNA side. For earlier months the case for that reading rests on the
pattern of the gaps, set out below.

OTDA's "Total SNAP Benefits" is the dollar value of every non-cancelled SNAP
issuance its two issuance systems made in the month. It is the same number OTDA
prints as "Expenditures" in its monthly statistics report. New York's row in
FNA's FNS-388A county file (`fns388a`) is within 0.15 percent of it in the five FNS-388A
months after emergency allotments ended (July 2023 to July 2025). Before the
allotments the same row sits with FNA's monthly figure. It is 0.04 to 2.1
percent below OTDA's in nine of the eleven months from January 2015 to January
2020 (July 2017 matches OTDA to the dollar, and January 2019 is 703,444,905
against OTDA's 379,097,079), and in July 2019 and January 2020 it equals FNA's
monthly Cost to the dollar.

FNA's monthly "Cost" column is the National Data Bank's issuance total, which
also feeds the annual State Activity Report. The evidence points to a net federal
obligation figure. FNA says states report issuance on the FNS-46, whose last
line is net issuance (total issuance less returns), and the series behaves like
one. FNA does not say which line of the form the column carries, and no FNS-46
was seen. On that reading it includes regular benefits and emergency allotments (EA,
the pandemic supplements paid April 2020 to February 2023), but excludes
Pandemic EBT, disaster SNAP (D-SNAP) and benefit replacements, and it is
reduced by benefits returned or expunged from EBT accounts, booked in the month
the state processes them rather than the month the benefits were issued. Three
observations support this reading:

1. FNA is never materially above OTDA. In 80 of 81 months FNA is lower; the one
   exception is 0.5 percent. The gaps never reverse in a later month, and the
   fiscal-year sums of the FNA monthly series equal the State Activity Report
   totals (exactly for FY2021), which sit 4 to 7 percent below OTDA in FY2021
   to FY2024. So the gaps are permanent deductions, not timing.
2. In the worst months the FNA figure, not OTDA's, is the anomaly. February
   2024: FNA implies $146 per person against OTDA's $219 and a normal level of
   about $215 to $220; OTDA's per-person figure is flat. New York's own FNS-388A
   report for January 2024 agrees with OTDA to 0.08 percent while the FNA
   monthly figure is 6.3 percent lower.
3. The largest gap inside the EA era, September 2022 ($218 million), lands in
   the first month New York could expunge benefits under its new 274-day rule
   (OTDA notice 22-TA/DC075, 3 August 2022, notices mailed from 30 July with 30
   days' warning). Federal rules say expungements adjust the state's issuance
   reports (7 CFR 274.2(j)(2)). Nine states show a similar one-month dip in each
   of August and September 2022.

On that reading, the ordinary gap of about 1 percent is the same mechanism at its steady-state
level (returns, cancellations after month end, routine expungements, and
replacement benefits that OTDA issues and FNA excludes). South Carolina shows
the same sign with a smaller size, median 0.3 percent, and both states match
FNA exactly only in the newest month or two, before FNA replaces the state's
preliminary FNS-388 figure with the reconciled FNS-46 one.

Recommendation: stop reconciling benefit dollars month by month against FNA.
Persons and households are the reconciliation gate; they match exactly. Keep
the benefits ratio as a diagnostic and add a coarse guard against parser
errors. Details and the reasons the other two options fail are at the end.

## 1. What each side measures

### OTDA (data.ny.gov dq6j-8u8z)

The dataset's attachments on data.ny.gov (`NYSOTDA_SNAPCaseload_Overview.pdf`,
asset `f130e619-da7e-49b7-8061-f788e65dc452`) say:

> The cases and expenditures provided here and in Temporary and Disability
> Assistance Statistics are created by extracting all non-cancelled payment
> issuances made in the designated month by SSDs for SNAP from the New York
> City Benefits Issuance System and the Upstate Benefit Issuance Control
> System. Recipient data is then obtained for the selected cases from the New
> York City and Upstate Welfare Management Systems.

So the column is gross issuance by issuance month, net only of cancellations
known at extraction, with no exclusion of replacements, restorations or
supplements. The CSV has no statewide row (district 99 is described in the
metadata but absent from the file), so the panel's statewide figure is the
district sum. That sum equals the "Expenditures" line of OTDA's monthly report:
May 2025 report, SNAP expenditures $646,427,562; district sum for 2025-05,
$646,427,562 (report fetched through the Wayback Machine,
`otda.ny.gov/resources/caseload/2025/2025-05-stats.pdf`, capture of 2025-12-19;
otda.ny.gov itself refused connections on 2026-10-02).

### FNA (fiscal-year workbooks, "P-EBT/Other Excluded")

The workbook title is "SNAP Monthly State Participation and Benefit Summary
P-EBT/Other Excluded". Its only footnote is about participation: "Total
Participation (Households and Persons) excludes the counts of participation for
Disaster Supplements and Replacements." The Cost column has no footnote. FNS
publishes a companion file, "P-EBT/Other Only"
(`snap-zip-pebt-fy20current-9.zip` on the same page), with the excluded
category.

What the Cost column contains is stated in the FNA State Activity Report, whose
state totals are the same National Data Bank series. The FY2023 report
(`fns-prod.azureedge.us/sites/default/files/resource-files/snap-sar-fy23.pdf`)
says on page 2: "Total issuance includes regular ongoing SNAP and emergency
allotments. (excludes Pandemic EBT, Disaster SNAP, and benefit replacements)",
and on page 1 that all data "was compiled from the NDB, FNS's official
repository of SNAP data" and reflect "NDB totals as of December 2024". The
monthly series sums to those report totals:

| Fiscal year | Months | OTDA sum | FNA monthly sum | FNA State Activity Report total | OTDA / FNA |
|---|---:|---:|---:|---:|---:|
| FY2020 | 12 | 5,164,533,846 | 5,118,950,034 | 5,118,688,449 | 1.0089 |
| FY2021 | 12 | 7,609,943,199 | 7,311,543,597 | 7,311,543,597 | 1.0408 |
| FY2022 | 12 | 9,138,999,018 | 8,699,495,581 | 8,699,355,034 | 1.0505 |
| FY2023 | 12 | 8,693,709,689 | 8,278,153,441 | 8,277,922,695 | 1.0502 |
| FY2024 | 12 | 7,741,847,206 | 7,231,611,169 | not fetched | 1.0706 |
| FY2025 | 12 | 7,799,162,193 | 7,686,974,902 | not fetched | 1.0146 |
| FY2026 | 9 | 5,609,283,650 | 5,546,681,408 | not fetched | 1.0113 |

(FY2020 to FY2023 report totals from Table 29 of the FY2022 and FY2023 State
Activity Reports. The small differences are revision vintages: the FY20 and
FY22 workbooks are dated 2024-03-08, the FY23 report December 2024.)

Where the NDB number comes from. Two state reports feed it (7 CFR 274.4):

- FNS-388, State Issuance and Participation Estimates, due by the 19th of the
  following month. The form (OMB 0584-0081) carries an "original estimate" of
  issuance for the current month, a "revised estimate" for the previous month,
  and for the second preceding month "actual/final" participation with a
  revised issuance estimate. This is the state's own issuance number; for New
  York it is the same figure OTDA publishes.
- FNS-46, Issuance Reconciliation Report, due within 90 days of month end. The
  Federal Register notices for the form (18 May 2004 and 17 September 2013)
  describe it as reflecting "the total issuance, returns and unauthorized
  issuance amounts resulting in the net Federal obligation", with lines for
  total issuance, returns during the month, and net issuance.

The expungement rule ties the two together. 7 CFR 274.2(j)(2), added by the
2020 final rule implementing the 2018 Farm Bill (85 FR 52025, 24 August 2020):
"Issuance reports shall reflect the adjustment to the State agency issuance
totals to comply with monthly issuance reporting requirements prescribed under
§274.4." Expunged benefits therefore come off the state's reported issuance in
the month the state expunges them, not the month they were issued.

Timing of the two reports would explain the exact match in the newest month,
if the Cost column carries the FNS-388 estimate first and the FNS-46 net line
later; FNA does not say which it carries. The
FY26 workbook is dated 2026-09-11. June 2026's FNS-46 was not due until late
September, so June still carries the FNS-388 figure and matches OTDA to
$57,595 (0.01 percent). May 2026's FNS-46 was due by the end of August; May is
1.46 percent below OTDA. South Carolina matches exactly in both May and June
2026 and is 0.1 to 1.1 percent below before that. The project's FNA archive
has one vintage, so this is consistent with the mechanism rather than proof of
it; the next FNA release should show June 2026 for New York drop by about 1
percent, which would confirm it.

Rechecked 2026-12-04: the check has run. FNA's next file (data as of
2026-10-09) left New York's June 2026 at 597,885,150. The one after
(2026-11-13) lowered it to 590,699,648, which is $7,243,097 (1.2 percent)
below OTDA's unchanged 597,942,745: ratio 1.0123, $217.09 per person. New
York's May 2026 is the same in all three files. South Carolina's May 2026 fell
to 90,644,569 in the October file (ratio 1.0011) and its June 2026 to
90,368,606 in the November file (1.0072). Each figure moved the way this
paragraph predicts, New York's one release later than predicted, and South
Carolina's to its usual 0.1 to 0.7 percent, not to 1 percent. The newest
months now are July 2026, which FNA labels preliminary (`fns_preliminary`),
and August 2026, labeled initial (`fns_initial`). New York's are close to
OTDA's and not equal (1.0011 and 1.0036). South Carolina's July matched
exactly when first published and is now 1.0040, and its August matches
exactly. In the period table of section 3, June 2026 now belongs with the
ordinary months (24 months, median 1.0121). What the files show is a first
figure at or near the state's and a later, lower one. That the first is the
FNS-388 estimate and the second the FNS-46 is still inferred from the forms'
due dates.

Rechecked 2026-12-22, across the states: FNA's file of that date lowers New
York's July 2026 from 1.0011 to a ratio of 1.0136 and South Carolina's August
from an exact match to 1.0054. Comparing the first archived dollars for May to
August 2026 with the latest file's, California, Louisiana, Vermont and
Wisconsin move the same way: FNA's first archived figure is within 1 percent
of the state's own, and its latest is 0.5 to 1.8 percent below that first
figure. The files hold no such movement in persons: for each month, FNA's
first archived count of persons has changed in one or two of the 51
jurisdictions, upward each time. May 2026 was already preliminary in the first
file, so its initial figure was not compared.

What is and is not in each column. The FNA column is read from the State
Activity Report's note and the layout of the FNS-46; FNA does not say which line
of the form it publishes.

| Component | OTDA Total SNAP Benefits | FNA Cost |
|---|---|---|
| Regular monthly allotments | yes | yes |
| Emergency allotments (EA) | yes | yes (State Activity Report note; FNS-388A arithmetic below) |
| Pandemic EBT (P-EBT) | no (separate program, not a SNAP case issuance) | no, published separately |
| D-SNAP | New York ran none 2019 to 2026 (FNA disaster page) | excluded |
| Replacement benefits (food loss, stolen benefits) | yes, they are issuances | excluded |
| Retroactive and restored benefits | yes, in the month issued | yes, in the month issued |
| Cancellations after month end, returns | not removed | removed (FNS-46 returns) |
| Expunged benefits | not removed | removed in the month expunged (274.2(j)(2)) |
| Basis | issuance month | issuance month, then net of later adjustments |

The OTDA column is read off the one sentence of the overview quoted above. OTDA
publishes no breakdown of the figure, and whether replacement issuances are in
it was not confirmed.

## 2. Do the large gaps line up with events?

The 25 flagged months, with FNA's P-EBT/Other figure for New York alongside:

| Month | OTDA minus FNA | Ratio | FNA $ per person | OTDA $ per person | FNA P-EBT/Other for NY that month |
|---|---:|---:|---:|---:|---:|
| 2022-10 | 23,115,482 | 1.028 | 289.04 | 297.21 | 8,964,511 |
| 2024-06 | 76,104,858 | 1.134 | 192.10 | 217.80 | not reported |
| 2021-09 | 71,537,603 | 1.116 | 222.65 | 248.42 | 305,500,406 |
| 2022-09 | 217,614,043 | 1.402 | 190.32 | 266.75 | 49,871,625 |
| 2025-02 | 26,756,552 | 1.043 | 210.13 | 219.15 | not reported |
| 2024-01 | 39,598,822 | 1.066 | 207.05 | 220.71 | 220,323 |
| 2023-05 | 74,016,950 | 1.135 | 188.26 | 213.69 | 823,164,322 |
| 2021-06 | 24,465,265 | 1.035 | 248.36 | 257.02 | 183,861,066 |
| 2023-11 | 48,162,663 | 1.082 | 207.68 | 224.65 | 55,196,366 |
| 2021-01 | 27,560,833 | 1.047 | 213.38 | 223.37 | 1,199,293 |
| 2021-07 | 91,597,306 | 1.151 | 216.06 | 248.79 | 386,507,602 |
| 2022-07 | 32,673,974 | 1.043 | 262.46 | 273.79 | 30,763,148 |
| 2022-08 | 88,655,476 | 1.131 | 235.22 | 266.04 | 182,817,375 |
| 2023-01 | 39,842,546 | 1.048 | 284.57 | 298.19 | 12,512,410 |
| 2023-07 | 14,887,218 | 1.025 | 208.00 | 213.17 | 81,941,174 |
| 2024-02 | 213,906,201 | 1.503 | 145.89 | 219.26 | 41,377 |
| 2023-04 | 28,205,438 | 1.048 | 203.69 | 213.39 | 77,380,736 |
| 2023-12 | 51,585,209 | 1.088 | 205.38 | 223.42 | 6,096,821 |
| 2020-01 | 7,348,429 | 1.021 | 135.87 | 138.72 | not reported |
| 2024-08 | 25,740,063 | 1.041 | 210.50 | 219.14 | not reported |
| 2023-09 | 18,828,353 | 1.032 | 209.32 | 215.97 | 203,031,922 |
| 2021-08 | 52,515,741 | 1.082 | 230.63 | 249.53 | 376,158,388 |
| 2023-06 | 35,334,360 | 1.061 | 201.14 | 213.35 | 0 |
| 2023-02 | 133,148,156 | 1.182 | 250.06 | 295.67 | 75,633,556 |
| 2024-04 | 13,805,511 | 1.022 | 213.97 | 218.63 | 5,846 |

Per-person dollars are the FNA or OTDA statewide dollars divided by the (shared)
person count. OTDA's per-person figure moves only with cost-of-living
adjustments and the EA schedule; FNA's drops in the flagged months. That is the
single most useful fact in the table: the state's series is smooth and FNA's
is not.

### Emergency allotments: both sides include them

New York's regular issuance, without EA, is reported on the FNS-388A county
file (New York reports a single statewide row, `3600002 NY EBT NEW YORK STATE`;
the file is `snap-zip-fns388a-2.zip`, column "SNAP All Total Actual PA & Non-PA
Issuance"):

| Month | FNS-388A as of | FNS-388A NY issuance (regular only) | OTDA | FNA monthly | OTDA minus FNS-388A | FNA monthly minus FNS-388A |
|---|---|---:|---:|---:|---:|---:|
| 2020-01 | 11/07/2022 | 349,257,951 | 356,606,380 | 349,257,951 | 7,348,429 | 0 |
| 2021-07 | 09/06/2022 | 464,447,179 | 696,279,187 | 604,681,881 | 231,832,008 | 140,234,702 |
| 2022-01 | 12/06/2022 | 517,500,881 | 749,239,287 | 739,297,031 | 231,738,406 | 221,796,150 |
| 2022-07 | 7/17/2023 | 527,220,572 | 789,631,182 | 756,957,208 | 262,410,610 | 229,736,636 |
| 2023-01 | 03/12/2024 | 633,002,096 | 872,379,327 | 832,536,781 | 239,377,231 | 199,534,685 |
| 2023-07 | 07/10/2025 | 613,215,849 | 614,011,337 | 599,124,119 | 795,488 | -14,091,730 |
| 2024-01 | 07/10/2025 | 639,977,089 | 639,461,341 | 599,862,519 | -515,748 | -40,114,570 |
| 2024-07 | 04/10/2025 | 651,930,515 | 651,729,677 | 647,499,932 | -200,838 | -4,430,583 |
| 2025-01 | 07/10/2025 | 654,909,741 | 655,853,225 | 647,461,298 | 943,484 | -7,448,443 |
| 2025-07 | 02/12/2026 | 641,971,523 | 642,616,075 | 635,176,966 | 644,552 | -6,794,557 |

In the EA months OTDA and the FNA monthly figure both sit roughly $220 to $260
million above the regular issuance, and the State Activity Report puts New
York's FY2022 EA at $2,864,362,958, or $239 million a month. January 2022: FNA
monthly minus FNS-388A is $221.8 million, OTDA minus FNS-388A is $231.7
million. So the gap is not EA; both sides carry it. The persons and households
match exactly because the FNA participation count excludes only disaster
supplements and replacements, which do not change who is on the caseload.

After EA ended, FNS-388A and OTDA agree within $1 million (0.15 percent) in all
five months, while the FNA monthly figure runs $4 to $40 million below both.
For July 2023 to July 2025 that puts the discrepancy on the FNA monthly series,
not on OTDA. The same file does not show it for earlier years. In January 2020,
a flagged month before EA, the FNS-388A row is 349,257,951, equal to FNA's
monthly Cost and $7,348,429 (2.1 percent) below OTDA. Before 2021 the row
behaves like FNA's monthly figure, not like a second state-side one.

### Does the gap reverse the next month? No

FNA exceeds OTDA in one month only (2020-11, ratio 0.9953, $2.6 million).
The fiscal-year sums above show no catch-up: FY2021 to FY2024 close 4 to 7
percent below OTDA and equal the State Activity Report. A timing shift between
issuance month and benefit month would net to zero over a year.

### September 2022 ($218 million) and August 2022 ($89 million): expungement

OTDA GIS 22-TA/DC075 (3 August 2022, fetched through Wayback,
`otda.ny.gov/policy/gis/2022/22DC075.pdf`): the expungement window changed from
365 to 274 days of inactivity, notices went out from the weekend of 30 July
2022, "at least 30 days prior to any potential removal", and "during the
initial noticing phase, some households may receive multiple notices ... due to
more than one month's prior benefit amount being affected by the change". The
first removals under the shorter window could therefore happen from about 30
August 2022, which is the FNA September 2022 dip. The one-time catch-up
expunges every balance between 274 and 365 days stale at once, in a period when
EA had left unusually large unspent balances on closed cases. Nine states show
the same kind of dip in August 2022 and nine in September 2022 (table in the
appendix); the 2020 rule gave states twelve months from 23 September 2020 to
implement the nine-month window, and states implemented late (Missouri November
2021, Montana September 2022).

An FNS-46 for New York could not be fetched, so the $218 million cannot be matched
line by line to an expungement total. It is the best supported explanation, not
a confirmed one.

### February 2024 ($214 million, ratio 1.50): unexplained on the FNA side

OTDA shows nothing unusual ($219 per person, same as January and March). FNA's
P-EBT/Other figure for New York that month is $41,377, so FNA is not
subtracting P-EBT. New York ran no D-SNAP. The stolen-benefit replacement
program was running but at about $2 million a month statewide (see below). The
shape (a one-month deduction with no reversal, in a state whose own issuance is
flat) matches a large return or expungement booked that month, and the
preceding three months ($40 to $52 million each) match the 274-day window
after the post-EA case closures of spring 2023, but no OTDA or FNA
document for it was found. Treat it as an FNA-side adjustment of unknown cause.

### Hurricane Ida, September 2021 ($72 million) and July 2021 ($92 million)

FNA's New York disaster page (`fna.usda.gov/disaster/newyork`) records no
D-SNAP for Ida. New York instead issued replacement benefits for lost food,
including a re-issue of the August 2021 EA, under a waiver approved 14
September 2021. Replacements are excluded from the FNA total and included in
OTDA's, which fits the sign of the September gap. But the July 2021 gap is
larger and predates the storm, and OTDA's per-person figure does not rise in
September, so Ida accounts for at most part of that quarter. The July to
September 2021 FNA figures are also the months where New York's P-EBT issuance
peaked ($305 to $387 million a month) and the FNA participation footnote
mentions "Disaster Supplements and Replacements"; the "Other" in "P-EBT/Other
Excluded" is not defined anywhere that could be found.

### Winter Storm Elliott, January 2023 ($40 million)

FNA approved mass replacements for parts of Erie County on 10 January 2023 and
a food-loss waiver on 6 January. Same mechanism as Ida: replacements in OTDA,
not in FNA. The size of the replacement issuance is not published.

### The 2024 stolen-benefit replacements

OTDA paid $51.8 million in federal replacements for skimmed benefits from 23
August 2023 to 30 June 2025 (City Limits, `parra2025`, citing OTDA), about $2.3 million a
month or 0.35 percent of issuance. These are issuances in OTDA and excluded
from FNA, so they explain roughly a third of the ordinary 1 percent gap in
2023 to 2025, and none of it before August 2023.

### October cost-of-living adjustments

No pattern. October ratios: 2021 1.020, 2022 1.028, 2023 1.020, 2024 1.008,
2025 1.006. A COLA raises both sides together because both are issuance.

### P-EBT

Tested directly against FNA's own P-EBT/Other file. In the months where New
York's P-EBT issuance was large (July 2021 $387 million, May 2023 $823 million)
the gap is a fraction of it, and in February 2024 the gap is $214 million
against $41 thousand of P-EBT. FNA is not subtracting P-EBT from a total that
contains it, and OTDA is not adding it.

## 3. Is the ordinary 1 percent a fixed definitional difference? Yes, and it is not specific to New York

| Period | Months | Median ratio | Min | Max | Flagged (>2%) |
|---|---:|---:|---:|---:|---:|
| Before EA, 2019-10 to 2020-03 | 6 | 1.0114 | 1.0038 | 1.0210 | 1 |
| EA era, 2020-04 to 2023-02 | 35 | 1.0139 | 0.9953 | 1.4016 | 11 |
| After EA, 2023-03 to 2024-06 | 16 | 1.0397 | 1.0125 | 1.5029 | 11 |
| Ordinary, 2024-07 to 2026-05 | 23 | 1.0120 | 1.0056 | 1.0429 | 2 |
| Latest month, 2026-06 | 1 | 1.0001 | 1.0001 | 1.0001 | 0 |

The level is about 1.1 to 1.4 percent whenever nothing else is going on, before
EA and after it, which is what a steady flow of returns, post-month
cancellations, routine expungements and excluded replacements looks like. It is
not constant to the dollar because those flows vary month to month.

South Carolina, parsed before its pipeline was merged (county sums of the DSS Tab 13
PDFs, state-total row excluded; for benefits the county sum equals the state's own
total row in every month):

| Month | SC county sum | FNA | Ratio |
|---|---:|---:|---:|
| 2025-01 | 107,077,621 | 106,712,947 | 1.0034 |
| 2025-02 | 107,027,906 | 106,803,035 | 1.0021 |
| 2025-03 | 106,134,250 | 105,965,538 | 1.0016 |
| 2025-04 | 105,581,112 | 105,286,620 | 1.0028 |
| 2025-05 | 105,867,349 | 105,859,908 | 1.0001 |
| 2025-06 | 106,979,639 | 106,457,343 | 1.0049 |
| 2025-07 | 116,871,627 | 116,480,435 | 1.0034 |
| 2025-08 | 104,602,408 | 104,198,471 | 1.0039 |
| 2025-09 | 103,805,406 | 102,668,559 | 1.0111 |
| 2025-10 | 104,702,990 | 104,203,776 | 1.0048 |
| 2025-11 | 101,301,417 | 100,959,866 | 1.0034 |
| 2025-12 | 98,897,531 | 98,255,037 | 1.0065 |
| 2026-01 | 95,460,979 | 95,343,229 | 1.0012 |
| 2026-02 | 94,734,880 | 94,376,971 | 1.0038 |
| 2026-03 | 93,145,180 | 92,379,273 | 1.0083 |
| 2026-04 | 91,745,120 | 91,391,693 | 1.0039 |
| 2026-05 | 90,748,746 | 90,748,746 | 1.0000 |
| 2026-06 | 91,016,068 | 91,016,068 | 1.0000 |
| 2026-07 | 89,341,975 | not yet |  |
| 2026-08 | 87,866,359 | not yet |  |

Same sign in every month, smaller size (median 0.34 percent), and exact
matches only in the two newest months. New York's level is higher, which fits a
state with larger replacement volumes (New York led the country in reported
skimming) and larger expungement flows, but the mechanism is FNA's definition,
not OTDA's.

Across all states, 106 state-months in FY2020 to FY2026 have an FNA
per-person benefit below 85 percent of the surrounding seven-month median; they
cluster in August to September 2022, June to July 2023 and April 2024 (table
in the appendix). New York is the only state dipping in February 2024.

## 4. What the project should do

Options the brief listed:

- Looser tolerance for benefits. Fails: the gaps span 0.5 to 50 percent with no
  natural break. A 5 percent tolerance still flags thirteen months; a 50 percent one
  flags nothing and also would not catch a real parser error of 10 percent.
- Reconcile benefits only outside EA months. Fails: the largest gap (February
  2024) and twelve other flagged months come after EA ended, four of them
  (April, June and August 2024, February 2025) more than a year after, and the mechanism (FNS-46 netting) runs in every
  month.
- Treat benefits as not reconcilable against FNA and lean on persons and
  households. This is the right one, with two additions.

Recommendation:

1. Persons and households remain the reconciliation gate at the 2 percent
   tolerance. They test exactly what the panel is for (caseload counts) and for
   New York they match to the person.
2. For `benefits_usd`, keep computing the ratio into `reconciliation_<state>`
   but do not set `fns_gap` from it. Replace it with a coarse parser guard: flag
   `fns_benefits_diverge` when the ratio is below 0.95 or above 1.60 (a bound
   wide enough to pass every known definitional month; in New York it
   catches a missing unit only when the unit holds more than about 6 percent
   of the state's dollars, and a doubled one only above about 58 percent,
   which means New York City alone). Record in AGENTS.md that the expected
   ratio for a finalized month is about 1.00 to 1.02 and that an exact match
   means FNA has not yet reconciled the month. Rechecked 2026-12-04: AGENTS.md
   now records what the panel shows instead. Of 27 states with dollars, 21
   have a median ratio of 1.001 to 1.022 and six run below FNA (0.978 to
   0.996), and the one exact match is South Carolina's August 2026, FNA's
   initial month.
3. Say in the data documentation that the panel's benefit dollars are state
   gross issuance by issuance month, which is the quantity the research
   question needs (what reached households in a county), while FNA's figure is
   a net federal obligation after returns and expungements and after excluding
   replacements. Users who want the federal figure should take it from FNA.
4. When the next FNA release is archived, check that New York's June 2026
   falls to about 1.01 and that South Carolina's May and June do the same. That
   is the cheap confirmation of the FNS-388 versus FNS-46 vintage story.
   Rechecked 2026-12-04: done; see the recheck line at the end of section 1's
   timing paragraph.

This note changes no code.

## Sources

- data.ny.gov dataset dq6j-8u8z metadata and attachments (archived
  `data/raw/ny/2026-10-02/dq6j-8u8z.meta.json`; attachment PDFs fetched from
  `https://data.ny.gov/api/views/dq6j-8u8z/files/<assetId>`).
- OTDA monthly statistics, May 2025, via Wayback:
  `https://web.archive.org/web/2025/https://otda.ny.gov/resources/caseload/2025/2025-05-stats.pdf`.
- OTDA GIS 22-TA/DC075 (expungement window) and 23-TA/DC008 (EA ends February
  2023), via Wayback at `https://web.archive.org/web/2024/https://www.otda.ny.gov/policy/gis/2022/22DC075.pdf`
  and `.../2023/23DC008.pdf`.
- FNA SNAP data page and workbooks (archived under `data/raw/fns_*`); P-EBT file
  `https://www.fna.usda.gov/sites/default/files/resource-files/snap-zip-pebt-fy20current-9.zip`.
- FNA State Activity Reports FY2022 and FY2023:
  `https://fns-prod.azureedge.us/sites/default/files/resource-files/snap-sar-fy22.pdf`,
  `.../snap-sar-fy23.pdf` (FY2024 returned 404).
- FNA New York disaster page: `https://www.fna.usda.gov/disaster/newyork`.
- Form FNS-388 (OMB 0584-0081): `https://www.reginfo.gov/public/do/DownloadDocument?objectID=14943101`.
- FNS-46 notices: Federal Register, 18 May 2004
  (`https://www.govinfo.gov/content/pkg/FR-2004-05-18/pdf/04-11216.pdf`) and
  17 September 2013 (`https://www.federalregister.gov/documents/2013/09/17/2013-22572/`).
- 7 CFR 274.2(j)(2) and 274.4: `https://www.law.cornell.edu/cfr/text/7/274.2`,
  `https://www.law.cornell.edu/cfr/text/7/274.4`; final rule 85 FR 52025
  (`https://www.govinfo.gov/content/pkg/FR-2020-08-24/pdf/2020-16403.pdf`).
- Stolen-benefit replacement totals: City Limits (`parra2025`),
  `https://citylimits.org/more-than-14-million-in-snap-benefits-have-been-stolen-from-new-yorkers-after-reimbursement-program-ended/`.
- Hurricane Ida replacement waiver: Governor's office, 20 September 2021, and
  the FNA disaster page above.

## Appendix

<details>
<summary>Full New York benefits series, October 2019 to June 2026</summary>

Rechecked 2026-12-04: the panel now compares 83 months. July 2026 is
586,612,902 against FNA's 585,977,296 (1.0011) and August 2026 580,012,539
against 577,947,955 (1.0036). FNA has revised June 2026 to 590,699,648, so
that row is now a difference of 7,243,097, ratio 1.0123, $217.09 per person
on FNA's side. The Flag column shows the rule this note started from: no
benefits row carries `fns_gap` or `fns_benefits_diverge` in the panel now.

| Month | OTDA district sum | FNA | OTDA minus FNA | Ratio | FNA $ per person | OTDA $ per person | Flag |
|---|---:|---:|---:|---:|---:|---:|---|
| 2020-05 | 491,237,360 | 487,807,210 | 3,430,150 | 1.0070 | 178.29 | 179.55 |  |
| 2019-10 | 359,849,931 | 357,874,094 | 1,975,837 | 1.0055 | 138.92 | 139.69 |  |
| 2022-10 | 841,146,538 | 818,031,056 | 23,115,482 | 1.0283 | 289.04 | 297.21 | fns_gap |
| 2024-07 | 651,729,677 | 647,499,932 | 4,229,745 | 1.0065 | 217.69 | 219.12 |  |
| 2024-06 | 645,052,987 | 568,948,129 | 76,104,858 | 1.1338 | 192.10 | 217.80 | fns_gap |
| 2021-09 | 689,684,196 | 618,146,593 | 71,537,603 | 1.1157 | 222.65 | 248.42 | fns_gap |
| 2019-12 | 357,786,198 | 353,772,723 | 4,013,475 | 1.0113 | 137.61 | 139.17 |  |
| 2022-09 | 759,440,642 | 541,826,599 | 217,614,043 | 1.4016 | 190.32 | 266.75 | fns_gap |
| 2025-05 | 646,427,562 | 639,988,163 | 6,439,399 | 1.0101 | 216.00 | 218.17 |  |
| 2026-04 | 615,153,505 | 606,764,116 | 8,389,389 | 1.0138 | 218.23 | 221.25 |  |
| 2020-08 | 488,159,706 | 484,533,591 | 3,626,115 | 1.0075 | 175.80 | 177.11 |  |
| 2026-06 | 597,942,745 | 597,885,150 | 57,595 | 1.0001 | 219.73 | 219.75 |  |
| 2022-04 | 762,575,308 | 750,270,094 | 12,305,214 | 1.0164 | 261.24 | 265.52 |  |
| 2025-08 | 636,275,366 | 628,716,882 | 7,558,484 | 1.0120 | 215.47 | 218.06 |  |
| 2025-02 | 649,886,647 | 623,130,095 | 26,756,552 | 1.0429 | 210.13 | 219.15 | fns_gap |
| 2024-01 | 639,461,341 | 599,862,519 | 39,598,822 | 1.0660 | 207.05 | 220.71 | fns_gap |
| 2023-05 | 621,953,667 | 547,936,717 | 74,016,950 | 1.1351 | 188.26 | 213.69 | fns_gap |
| 2022-12 | 869,693,591 | 857,304,441 | 12,389,150 | 1.0145 | 296.89 | 301.18 |  |
| 2021-03 | 602,878,785 | 599,297,977 | 3,580,808 | 1.0060 | 214.74 | 216.03 |  |
| 2020-02 | 355,056,717 | 353,730,106 | 1,326,611 | 1.0038 | 138.17 | 138.69 |  |
| 2026-02 | 618,610,338 | 612,369,890 | 6,240,448 | 1.0102 | 219.46 | 221.70 |  |
| 2021-06 | 726,536,729 | 702,071,464 | 24,465,265 | 1.0348 | 248.36 | 257.02 | fns_gap |
| 2023-11 | 637,389,968 | 589,227,305 | 48,162,663 | 1.0817 | 207.68 | 224.65 | fns_gap |
| 2021-01 | 616,127,787 | 588,566,954 | 27,560,833 | 1.0468 | 213.38 | 223.37 | fns_gap |
| 2025-04 | 648,626,380 | 641,683,218 | 6,943,162 | 1.0108 | 216.18 | 218.52 |  |
| 2020-03 | 355,020,610 | 351,025,274 | 3,995,336 | 1.0114 | 137.06 | 138.62 |  |
| 2021-10 | 733,933,445 | 719,608,831 | 14,324,614 | 1.0199 | 259.97 | 265.14 |  |
| 2026-03 | 619,396,269 | 611,734,535 | 7,661,734 | 1.0125 | 219.00 | 221.74 |  |
| 2020-11 | 538,637,956 | 541,206,426 | -2,568,470 | 0.9953 | 198.95 | 198.00 |  |
| 2025-06 | 643,631,238 | 636,414,532 | 7,216,706 | 1.0113 | 215.32 | 217.76 |  |
| 2025-12 | 636,872,482 | 629,790,215 | 7,082,267 | 1.0112 | 221.77 | 224.26 |  |
| 2025-11 | 640,126,153 | 627,773,263 | 12,352,890 | 1.0197 | 219.81 | 224.14 |  |
| 2019-11 | 359,315,098 | 354,858,753 | 4,456,345 | 1.0126 | 137.89 | 139.62 |  |
| 2021-07 | 696,279,187 | 604,681,881 | 91,597,306 | 1.1515 | 216.06 | 248.79 | fns_gap |
| 2025-09 | 634,355,758 | 626,754,207 | 7,601,551 | 1.0121 | 215.24 | 217.85 |  |
| 2022-07 | 789,631,182 | 756,957,208 | 32,673,974 | 1.0432 | 262.46 | 273.79 | fns_gap |
| 2022-08 | 765,258,452 | 676,602,976 | 88,655,476 | 1.1310 | 235.22 | 266.04 | fns_gap |
| 2020-10 | 533,355,586 | 529,617,362 | 3,738,224 | 1.0071 | 190.39 | 191.73 |  |
| 2023-01 | 872,379,327 | 832,536,781 | 39,842,546 | 1.0479 | 284.57 | 298.19 | fns_gap |
| 2020-09 | 485,199,579 | 481,598,383 | 3,601,196 | 1.0075 | 172.64 | 173.94 |  |
| 2023-08 | 612,322,889 | 600,813,447 | 11,509,442 | 1.0192 | 210.07 | 214.09 |  |
| 2020-07 | 493,659,878 | 489,975,926 | 3,683,952 | 1.0075 | 178.16 | 179.50 |  |
| 2022-02 | 754,674,466 | 745,584,474 | 9,089,992 | 1.0122 | 262.85 | 266.06 |  |
| 2023-07 | 614,011,337 | 599,124,119 | 14,887,218 | 1.0248 | 208.00 | 213.17 | fns_gap |
| 2021-02 | 598,876,078 | 593,216,934 | 5,659,144 | 1.0095 | 214.87 | 216.92 |  |
| 2024-10 | 664,545,648 | 659,359,701 | 5,185,947 | 1.0079 | 221.12 | 222.86 |  |
| 2021-05 | 699,661,643 | 692,084,253 | 7,577,390 | 1.0109 | 245.78 | 248.47 |  |
| 2020-06 | 488,132,269 | 483,668,582 | 4,463,687 | 1.0092 | 174.36 | 175.97 |  |
| 2025-03 | 654,316,547 | 642,483,576 | 11,832,971 | 1.0184 | 216.31 | 220.29 |  |
| 2020-04 | 574,510,120 | 570,847,441 | 3,662,679 | 1.0064 | 212.76 | 214.13 |  |
| 2026-05 | 608,960,156 | 600,191,458 | 8,768,698 | 1.0146 | 217.50 | 220.68 |  |
| 2023-03 | 674,371,450 | 662,469,074 | 11,902,376 | 1.0180 | 224.29 | 228.32 |  |
| 2024-03 | 645,172,629 | 637,191,184 | 7,981,445 | 1.0125 | 216.53 | 219.24 |  |
| 2022-01 | 749,239,287 | 739,297,031 | 9,942,256 | 1.0134 | 263.22 | 266.76 |  |
| 2025-10 | 647,672,886 | 644,090,198 | 3,582,688 | 1.0056 | 222.89 | 224.13 |  |
| 2024-02 | 639,230,381 | 425,324,180 | 213,906,201 | 1.5029 | 145.89 | 219.26 | fns_gap |
| 2023-04 | 620,639,725 | 592,434,287 | 28,205,438 | 1.0476 | 203.69 | 213.39 | fns_gap |
| 2021-12 | 746,144,845 | 735,926,566 | 10,218,279 | 1.0139 | 264.49 | 268.16 |  |
| 2023-12 | 638,907,142 | 587,321,933 | 51,585,209 | 1.0878 | 205.38 | 223.42 | fns_gap |
| 2022-03 | 795,948,371 | 786,979,587 | 8,968,784 | 1.0114 | 273.51 | 276.62 |  |
| 2024-09 | 651,721,390 | 645,695,317 | 6,026,073 | 1.0093 | 217.14 | 219.17 |  |
| 2025-07 | 642,616,075 | 635,176,966 | 7,439,109 | 1.0117 | 216.01 | 218.54 |  |
| 2020-12 | 515,894,768 | 512,203,888 | 3,690,880 | 1.0072 | 186.76 | 188.11 |  |
| 2020-01 | 356,606,380 | 349,257,951 | 7,348,429 | 1.0210 | 135.87 | 138.72 | fns_gap |
| 2022-05 | 759,119,471 | 747,566,991 | 11,552,480 | 1.0155 | 260.14 | 264.16 |  |
| 2024-08 | 652,871,318 | 627,131,255 | 25,740,063 | 1.0410 | 210.50 | 219.14 | fns_gap |
| 2023-09 | 611,271,607 | 592,443,254 | 18,828,353 | 1.0318 | 209.32 | 215.97 | fns_gap |
| 2024-12 | 663,732,595 | 652,306,188 | 11,426,407 | 1.0175 | 218.82 | 222.65 |  |
| 2024-11 | 658,895,152 | 653,500,076 | 5,395,076 | 1.0083 | 220.15 | 221.97 |  |
| 2022-11 | 875,749,369 | 863,372,592 | 12,376,777 | 1.0143 | 304.46 | 308.83 |  |
| 2024-05 | 649,282,911 | 638,573,363 | 10,709,548 | 1.0168 | 215.31 | 218.92 |  |
| 2021-08 | 693,275,695 | 640,759,954 | 52,515,741 | 1.0820 | 230.63 | 249.53 | fns_gap |
| 2023-10 | 644,177,164 | 631,791,265 | 12,385,899 | 1.0196 | 221.76 | 226.11 |  |
| 2023-06 | 617,136,946 | 581,802,586 | 35,334,360 | 1.0607 | 201.14 | 213.35 | fns_gap |
| 2026-01 | 624,549,116 | 616,082,583 | 8,466,533 | 1.0137 | 219.01 | 222.02 |  |
| 2023-02 | 863,033,243 | 729,885,087 | 133,148,156 | 1.1824 | 250.06 | 295.67 | fns_gap |
| 2021-11 | 762,477,103 | 752,155,140 | 10,321,963 | 1.0137 | 270.71 | 274.42 |  |
| 2025-01 | 655,853,225 | 647,461,298 | 8,391,927 | 1.0130 | 217.64 | 220.46 |  |
| 2024-04 | 646,850,298 | 633,044,787 | 13,805,511 | 1.0218 | 213.97 | 218.63 | fns_gap |
| 2021-04 | 698,734,789 | 689,689,911 | 9,044,878 | 1.0131 | 244.73 | 247.94 |  |
| 2022-06 | 760,556,446 | 746,720,084 | 13,836,362 | 1.0185 | 260.43 | 265.25 |  |

</details>

<details>
<summary>FNA per-person benefit dips across all states (below 85 percent of the centered seven-month median)</summary>

| Month | States | Which |
|---|---:|---|
| 2020-06 | 2 | North Carolina, Wisconsin |
| 2020-07 | 1 | Utah |
| 2020-08 | 1 | Nebraska |
| 2020-09 | 2 | Nebraska, Oklahoma |
| 2020-10 | 2 | Nebraska, Utah |
| 2020-12 | 1 | Alaska |
| 2021-01 | 1 | Massachusetts |
| 2021-03 | 1 | District of Columbia |
| 2021-04 | 1 | North Dakota |
| 2021-06 | 1 | Connecticut |
| 2021-07 | 2 | Arkansas, Illinois |
| 2021-08 | 2 | Montana, Wyoming |
| 2021-09 | 3 | Alaska, Florida, Idaho |
| 2021-10 | 1 | District of Columbia |
| 2022-01 | 1 | North Dakota |
| 2022-03 | 2 | Indiana, Virginia |
| 2022-04 | 1 | Utah |
| 2022-05 | 1 | Iowa |
| 2022-06 | 4 | Arizona, Iowa, Nebraska, Utah |
| 2022-07 | 3 | Maryland, Mississippi, Nebraska |
| 2022-08 | 9 | Arkansas, Connecticut, Florida, Mississippi, Montana, South Carolina, Tennessee, Virginia, Wyoming |
| 2022-09 | 9 | Alabama, Colorado, Connecticut, District of Columbia, Georgia, Maine, New York, Oklahoma, Wyoming |
| 2022-10 | 3 | Alabama, Minnesota, New Jersey |
| 2022-11 | 1 | Idaho |
| 2023-01 | 1 | Nevada |
| 2023-02 | 1 | Ohio |
| 2023-04 | 4 | Indiana, Minnesota, North Dakota, Oklahoma |
| 2023-05 | 4 | Alabama, Delaware, Utah, Virginia |
| 2023-06 | 6 | Arkansas, Delaware, Louisiana, New Mexico, Tennessee, Washington |
| 2023-07 | 8 | Arkansas, Florida, Iowa, Maine, Minnesota, Mississippi, Pennsylvania, West Virginia |
| 2023-08 | 2 | Connecticut, District of Columbia |
| 2023-09 | 4 | Colorado, Georgia, Montana, Nebraska |
| 2024-02 | 1 | New York |
| 2024-03 | 2 | Indiana, Wyoming |
| 2024-04 | 7 | Florida, Kentucky, Nevada, Oregon, Utah, Vermont, Virginia |
| 2024-05 | 2 | Missouri, Wyoming |
| 2024-06 | 3 | Connecticut, Maine, Nebraska |
| 2024-09 | 2 | Alaska, Massachusetts |
| 2024-10 | 1 | Alaska |
| 2025-10 | 2 | North Dakota, Vermont |
| 2025-11 | 1 | District of Columbia |

</details>
