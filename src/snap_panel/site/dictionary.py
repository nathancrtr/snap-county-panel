"""The page's data dictionary: a one-sentence gloss for every panel column,
measure and flag, and the channel each flag is drawn on
(docs/site/design.md, *What the pages say*). `site data` writes the entries the panel
uses to `dictionary.json` and refuses a flag or measure with no entry here,
so a new parser flag cannot reach the page unglossed.

Glosses follow AGENTS.md's conventions and the parsers' docstrings, in their
words where they have them. Every measure gloss was read against its source
and ruled on in October 2026 (docs/site/dictionary-review-2026-10-28.md).
Channels:

    coverage  the cell or month is incomplete or outside the comparable
              series: hatched on a map, hollow on a strip, a gap in a line
    event     something happened that month: a dotted segment on a path
    pair      describes the state's series against FNA's, not a point:
              text beside the comparison with FNA
    series    describes every row of a series: a standing note on the page
    band      the November 2025 lapse, drawn as a band
    revision  FNA will revise the figure
    note      a fact about one row's value that changes no mark: words in
              the table only
"""

from __future__ import annotations

CHANNELS = ("coverage", "event", "pair", "series", "band", "revision", "note")

COLUMNS: dict[str, str] = {
    "state_fips": "Two-digit FIPS code of the state.",
    "county_fips": "Five-digit FIPS code of the unit's county; null for a unit that is not one county (a unit of several counties, a tribal agency other than Wisconsin's Menominee, which serves one whole county, or a row that is no place). Where a tribal agency or a row that is no place holds some of a county's cases, that county's row leaves them out (Minnesota's Mahnomen County beside White Earth Nation, the counties around Wisconsin's tribal agencies, Alabama's counties beside its Elderly Simplified Application Project). Two Illinois offices carry the code of a county another office also serves, Elgin (il:114, Kane County, 17089) and Granite City (il:065, Madison County, 17119), so each holds only part of its county's count.",
    "source_unit_id": "The unit's id, `<source_id>:<code>`, as the source reports it; FNA's state rows are `fns:<state_fips>`.",
    "month": "The month the count is for, YYYY-MM, as the source labels it, except on rows flagged cohort_month or closure_effective_month, whose flag says which month it is.",
    "measure": "What the value counts; see the measures below.",
    "value": "The count, in whole persons, households, applications or dollars; null where the source has none, never zero.",
    "source_id": "The source the row was read from, a key of the sources registry.",
    "vintage": "The date the raw file was fetched, which names its directory under data/raw/<source_id>/.",
    "raw_sha256": "SHA-256 of the archived raw file the value was read from.",
    "flags": "Words about the row; see the flags below.",
}

# The fields of the state and unit files that are not panel columns, the ones a reader of the
# JSON would otherwise have to guess; `site data` writes them to dictionary.json as `fields`.
FIELDS: dict[str, str] = {
    "paths": "A unit file's paths, one per page measure the unit has, keyed by measure: each month's value and its cumulative percent change from the unit's segment base.",
    "change_pct": "Cumulative percent change, 100 * (value / base - 1), from the base month of the month's own segment; null wherever the page would give no change between those two months (either has no complete count or is a one-month event, or the two are in different series).",
    "change_reason": "Why `change_pct` is null, in the words the pages use where they give no change; null where the change is a number.",
    "state_change_pct": "The state's own cumulative percent change in the same measure and month, from the same kind of base and null by the same rule.",
    "state_change_reason": "Why `state_change_pct` is null, in the words the pages use where they give no change; null where the change is a number. In a state file only. A unit file's rows carry the state's change without it: the reason is on the same measure and month of the state's file, in `series.<measure>.months`.",
    "fns_change_pct": "FNA's cumulative percent change in the same measure from July 2025, null by the same rule as `change_pct`.",
    "fns_change_reason": "Why `fns_change_pct` is null, in the words the pages use where they give no change; null where the change is a number. A headline gives FNA's change only beside the state's own, so where the state's is null this is the state's reason.",
    "national_change_pct": "The nation's cumulative percent change in FNA's persons from July 2025, whatever the row's own measure. In a unit file it is null for any measure but persons. It is also null for a month national.json's `path` does not hold; otherwise it is null by the same rule as `change_pct`, and `change_reason` on that month of national.json's `path` says why.",
    "usable": "Whether the month is drawn: the state's month is complete and in the current series, and the unit's own row is present and not partial, out of series, not reported or suppressed.",
    "flags": "In a unit file, the flags on the unit's own row; the state-against-FNS (`pair`) flags are not here, being the state's. In a mechanism panel, the flags every row carries; in its row, that row's other flags.",
    "flags_latest": "The flags on this unit's own persons row at the headline's latest month, without the `pair` flags; for a combined record, the union over its units.",
    "county_name": "The name of the unit's county as Census prints it (\"Kane County\"), wherever `county_fips` is set; null where it is null.",
    "member_counties": "The counties of a unit that spans several, each as its FIPS code and Census name, in code order; empty for a unit with a `county_fips`, a tribal agency and a row that is no place.",
    "combined": "A state file's list of map features that draw several units as one polygon (Illinois's offices that share a county); the page's map does not shade such a feature, and choosing it lists its units (`page.screen.map.shared`); the tables keep the units apart.",
    "persons_base": "Persons at the base month, summed over the units for a combined record; null if any unit has none.",
    "persons_latest": "Persons at the headline's latest month, summed over the units for a combined record; null if any unit has none.",
    "deviation_pts": "The change less the state's change, in percentage points; null where either is null.",
    "small": "True when persons at the base are under 500, the analysis design's dispersion threshold.",
    # The mechanism panels (docs/site/design.md, *Applications and closures*; site/mechanism.py).
    "mechanism": "A state file's mechanism panels, in the order the page draws them; empty for a state with none (only Louisiana, California and North Carolina have them).",
    "rows": "A mechanism panel's periods, oldest first, from its axis start to the page's axis end wherever the source has the period.",
    "period": "A mechanism row's month (YYYY-MM) or, for a weekly panel, the first day of its week (YYYY-MM-DD).",
    "period_end": "The last day of a weekly row's week, where the page plots it; null for a monthly row.",
    "month_meaning": "What a mechanism panel's month is: `effective`, the month closures took effect (one after the report month); `report`, the month the source reports; `cohort`, the month the households' reports fell due by the form's rule.",
    "drawn": "Whether a mechanism row is drawn: false for a partial month, a source defect in every line of a chart or in any part of a stacked one, a month outside the comparable series, or one with no value to draw, whose values are then all null.",
    "missing_units": "The units that did not report in a partial month of a mechanism panel, so the Statewide figure lacks them.",
    "segment": "Which part of a series a month is in: `series`, `before_series_break` (never drawn) or `after_series_break` (drawn as a series of its own); the page joins nothing across a break.",
    "breaks": "The periods at which a mechanism panel's drawn series start a new series (`series_break`).",
    "axis_start": "The month a mechanism panel's chart starts: that of its first drawn row; earlier rows are in the table, not on the chart.",
    "notes": "A mechanism panel's notes, written by a person in docs/site/state-notes.yaml, printed under the panel.",
    "procedural_share_pct": "Procedural closures as a percent of all closures, 100 * closures_procedural_total / closures_total.",
    "certification_rate_pct": "Applications certified as a percent of those certified or rejected, 100 * certified / (certified + rejected).",
    "approval_rate_pct": "Applications approved as a percent of those approved or denied, 100 * applications_approved / (applications_approved + denials).",
    "procedural_denial_share_pct": "Denials for procedural reasons as a percent of all denials, 100 * denials_procedural / denials.",
    "net_flow": "Cases added less cases discontinued in the month, cases_added - closures.",
    "renewals_due": "Households whose SAR 7 or RRR fell due in the cohort month, the two summed.",
    "renewals_not_submitted": "Households due that submitted neither timely, untimely nor late: due less the six submitted outcomes, SAR 7 and RRR together.",
    "renewals_ineligible": "Households that submitted and were found ineligible, timely, untimely or late, SAR 7 and RRR together.",
    "not_submitted_share_pct": "Households due that did not submit, as a percent of households due, SAR 7 and RRR together.",
    "ineligible_share_pct": "Households found ineligible as a percent of those that submitted, SAR 7 and RRR together.",
    "sar7_not_submitted_share_pct": "Households whose SAR 7 (semi-annual report) fell due and did not submit it, as a percent of those due.",
    "rrr_not_submitted_share_pct": "Households whose RRR (recertification) fell due and did not submit it, as a percent of those due.",
    "approved_timely_30d_pct": "California's applications approved in the month, less those approved after more than 30 days for a reason the county caused, as a percent of applications approved, 100 * (applications_approved - applications_approved_over_30d) / applications_approved, from the CF 296. A delay the household caused does not count against it, and denials are not in it.",
    "expedited_issued_1_3d_pct": "California's applications found entitled to expedited service whose benefits were issued in 1 to 3 days, as a percent of those found entitled, 100 * applications_expedited_issued_1_3d / applications_expedited_entitled, from the CF 296.",
    "apps_timely_all": "North Carolina's applications processed on time in the week, statewide (from its weekly timeliness report, not a panel value).",
    "apps_untimely_all": "North Carolina's applications not processed on time in the week, statewide (from its weekly timeliness report, not a panel value).",
    "timely_share_pct": "North Carolina's applications processed on time as a percent of all processed in the week, 100 * timely / (timely + untimely); equal to the share the state publishes.",
    "timely_expedited_share_pct": "North Carolina's expedited applications processed on time as a percent of expedited applications processed in the week.",
    "timely_not_expedited_share_pct": "North Carolina's other (not expedited) applications processed on time as a percent of those processed in the week.",
}

FLAGS: dict[str, tuple[str, str]] = {
    # coverage
    "partial_month": ("coverage", "Some of the source's units are absent this month, so the state's sum is of the units present and is not compared with FNA. In California's CF 256 it also marks a county row left out as a copy of another row, on that row and the state's own row only, and in the same way the dollars of a county row that misprints them (July, August and October 2024); in Louisiana's February 2026 benefit dollars it marks only the parish rows left out as misprinted."),
    "not_reported": ("coverage", "The cell has no figure, so the value is null, not zero: the file the row cites does not print one, or, where the row cites no file (raw_sha256 is null), no archived file holds the month, which the source may or may not have published."),
    "suppressed": ("coverage", "The source withheld the cell or left it blank; the value is null."),
    "before_series_break": ("coverage", "The month falls before a series break that precedes the July 2025 baseline, so it is not comparable with the baseline."),
    "after_series_break": ("coverage", "The month falls after a series break that follows the July 2025 baseline, so it belongs to a new series not comparable with the baseline."),
    # event
    "issuance_delayed": ("event", "The report counts benefits issued in the month, normally the next month's, and the federal shutdown delayed them (Ohio, October 2025), so the count is a fraction of a normal month."),
    "unexplained_spike": ("event", "A one-month jump or dip that the source does not explain (jumps in Wisconsin, August 2026, in 20 Tennessee counties, June 2023, and in St. Lucie County, Florida's applications, February 2026; dips in Kansas, June 2023, May 2025 and July 2025, and in eight New Jersey counties, July 2025; more adults and fewer children in Gila County, Arizona, August 2024 and May 2026)."),
    "disaster_period": ("event", "A month the panel marks as affected by a disaster (Florida, November and December 2024, after Hurricanes Helene and Milton; Georgia, October and November 2024, after Hurricane Helene); the state's count sits below FNA's in it; no cause is asserted."),
    "source_defect": ("event", "The source's own figure is wrong (a repeated page, a row holding another row's figures, a figure on the wrong line, a count printed as zero that is missing, a negative or fractional count, a dollar total far above or below the months beside it), so the value is null."),
    "doubtful_value": ("event", "The figure is kept as the source prints it and is in doubt, because other figures in the source or FNA's contradict it and the right figure is not known. The state's note says why. So far: Sumner County's households in Tennessee's February 2023; Hawaii's September 2021 households, in the Hawaii Branch; the division of Maryland's persons among its 24 jurisdictions in August and September 2023; five counties of southwest Minnesota in 18 months from July 2023 to March 2026, when cases moved between them; New Jersey's persons and adults in May 2026, in every county but Cape May; and the people and households of Cameron, East Feliciana and St. Helena Parishes, Louisiana, in every month, which are too few for the benefit dollars printed beside them. The statewide row carries it too in Hawaii, New Jersey and Tennessee. In Maryland and Minnesota the figures only move between rows, and Louisiana's total is close to FNA's, so those states' totals do not."),
    "series_break": ("event", "The first month of a new series. What the count covers changed this month, or the count stepped in a way the source does not explain; the state's note says which."),
    "component_mismatch": ("event", "A total the source prints differs from the sum of its parts; the total is kept as printed."),
    "state_funds_in_benefits": ("event", "The state's report says this month's benefit dollars include state money: $2,685,524 statewide in Maryland's November 2025, issued during the federal funding lapse. The report does not say how much of it is in each county."),
    "redets_extended_storm": ("event", "Louisiana's footnote for the month: \"August REDETS & SRs were extended one month due to Tropical Storm Arthur\"."),
    "effective_month_disputed": ("event", "Louisiana's Department of Health has published this month's closures two ways. Its file of December 2025, like the Department of Children and Family Services' copies, prints for September and October 2025 the figures its file of July 2026 prints for October and November; its November 2025 figures are in no month of the July file, and the July file's September 2025 figures are in no earlier copy. The panel reads the July file. Which dating is right is not known."),
    # pair
    "fns_gap": ("pair", "Persons or households differ from FNA's state figure by more than 2 percent this month. The `fns_` flags keep the agency's former initials (the Food and Nutrition Service, now the Food and Nutrition Administration)."),
    "fns_partial": ("pair", "The state's month is incomplete, or no row has a value for the measure that month, so its sum is not compared with FNA."),
    "fns_missing": ("pair", "The state has reported the month and FNA's files do not hold it, because FNA has not yet published it or the month is before October 2019, where FNA's series begins."),
    "fns_benefits_diverge": ("pair", "The state's benefit dollars, summed over its rows (Ohio's read from its statewide row, the only one with dollars), are below 0.95 or above 1.60 times FNA's figure for the month. The test is on the sum, so where the sum runs 1.00 to 1.02 times FNA's it catches a missing county only if that county holds more than 5 to 7 percent of the state's dollars, and a doubled one only if it holds more than 57 to 60 percent."),
    # series
    "includes_state_funded": ("series", "The count includes people on state-funded food assistance, which FNA does not count."),
    "month_end_count": ("series", "The source counts cases and people eligible at the end of the month, where FNA counts participation during it. Texas's workbooks say the counts include cases with $0 in authorized benefits and every eligible individual, whether or not a benefit was received."),
    "issuance_month": ("series", "The month is the month benefits were issued, which may be one month before the month they are for."),
    "pdf_series": ("series", "The value is from the state's earlier PDF reports, not the dashboard the rest of the series comes from."),
    "derived": ("series", "The source does not print this figure; it is computed from figures the source does print (adults as persons less children, a combined unit as the sum of its counties' rows, a Connecticut planning region as the sum of its towns' rows, or Bristol and Norfolk Counties, Massachusetts, after two towns the source lists under Bristol are counted in Norfolk)."),
    "omits_withheld": ("series", "The value is a sum of the source's rows below the unit, and the source withheld some of them (Massachusetts blanks a ZIP-code row's count under 11, or under 12 before June 2023, and Connecticut prints a town's count under five as 0), so the value is kept and is short of the unit's count by what those rows hold. Massachusetts prints the withheld counts only as a statewide total, the unit ma:suppressed, which carries no flag, so the state's sum leaves out none of them."),
    "state_total": ("series", "The state's own statewide row, kept to check the sum of its units; it is not a unit and is not added in. Where no unit has a measure (Ohio's benefit dollars), it is compared with FNA's figure instead."),
    "from_prior_month_column": ("series", "Read from a later report's prior-month column; the archive holds no report for the month itself."),
    "from_year_ago_column": ("series", "Read from a later report's year-ago column; the archive holds neither the month's own report nor one whose prior month it is."),
    "cohort_month": ("series", "A California renewals row from the CF 18, dated by the month the households' reports or renewals fell due. By the form's rule that is four months before the month it reports, through which it counts the outcomes. In about half the counties the form's rows run one month later, so their renewals rows are one month after the due month and the state's row mixes two neighboring months."),
    "closure_effective_month": ("series", "The month is the first month the closed cases received nothing, one month after the report that counts them."),
    # band
    "shutdown_nov2025": ("band", "November 2025, the month of the federal funding lapse."),
    # revision
    "fns_preliminary": ("revision", "FNA calls this month's figure preliminary and will revise it."),
    "fns_initial": ("revision", "FNA calls this month's figure initial, its first release, and will revise it."),
    # note
    "cents_rounded": ("note", "The source printed dollars and cents; the value is rounded half up to whole dollars."),
    "reportmonth_mismatch": ("note", "The row's report-month column names the month before its sheet; the sheet's month is kept, and the state's summary totals agree with it."),
}

# Who each source counts as an adult or a child, one group per answer (decided 2026-12-03).
# A group is (its words in the measure's dictionary entry, source_id -> the clause the page
# prints under the chart when that measure is chosen). The entry in MEASURES is
# assembled from the groups' words, so the dictionary and the clauses cannot disagree
# silently: tests/test_site_pages.py checks that each group's words name exactly its states
# and that the assembled entries are the wording ruled on in October 2026. A clause is 15
# words or fewer and is written from docs/sources/<st>.md.
_UNDEFINED = "{state}'s report does not say who it counts as {who}."
DEFINITIONS: dict[str, tuple[tuple[str, dict[str, str]], ...]] = {
    "persons_adults": (
        ("18 and over where it says so (Louisiana, South Dakota, and Oregon's persons less those under 18)", {
            "la": "Louisiana counts people 18 and over as adults.",
            "sd": "South Dakota counts people 18 and over as adults.",
            "or": "Oregon prints no count of adults; this is its people less those under 18.",
        }),
        ("over 22 in Ohio", {"oh": "Ohio counts people over 22 as adults."}),
        ("undefined in Arizona, Florida, Kansas, Michigan and New Jersey",
         {st: _UNDEFINED.format(state=name, who="an adult")
          for st, name in (("az", "Arizona"), ("fl", "Florida"), ("ks", "Kansas"), ("mi", "Michigan"), ("nj", "New Jersey"))}),
        ("Missouri's and Utah's are persons less children", {
            "mo": "Missouri prints no count of adults; this is its people less its children.",
            "ut": "Utah prints no count of adults; this is its people less its children.",
        }),
    ),
    "persons_children": (
        ("under 18 where it says so (Louisiana, Oregon, South Dakota, Vermont)", {
            "la": "Louisiana counts people under 18 as children.",
            "or": "Oregon counts people under 18 as children.",
            "sd": "South Dakota counts people under 18 as children.",
            "vt": "Vermont counts people under 18 as children.",
        }),
        ("under 22 and living with a parent in Ohio", {"oh": "Ohio counts people under 22 who live with a parent as children."}),
        ("undefined in Arizona, Florida, Kansas, Michigan, New Jersey and Utah",
         {st: _UNDEFINED.format(state=name, who="a child")
          for st, name in (("az", "Arizona"), ("fl", "Florida"), ("ks", "Kansas"), ("mi", "Michigan"), ("nj", "New Jersey"), ("ut", "Utah"))}),
        ("Missouri's probably excludes disabled children (docs/sources/mo.md)", {"mo": "Missouri's children column probably leaves out disabled children."}),
    ),
}


def _defined(frame: str, measure: str) -> str:
    return frame.format(*(words for words, _ in DEFINITIONS[measure]))


def measure_clause(measure: str, source_id: str) -> str | None:
    """The clause the page prints under the chart for a measure whose definition
    the source leaves open or sets itself; None for a measure with no DEFINITIONS entry."""
    if measure not in DEFINITIONS:
        return None
    for _, clauses in DEFINITIONS[measure]:
        if source_id in clauses:
            return clauses[source_id]
    raise KeyError(f"{measure}: no clause for {source_id} in site/dictionary.py DEFINITIONS")


MEASURES: dict[str, str] = {
    # the page's series
    "persons": "People receiving SNAP in the month (the source's recipients, participants, clients or eligible individuals).",
    "households": "Households, or cases, receiving SNAP in the month.",
    "persons_adults": _defined("Recipients the source counts as adults: {}, {}, {}; {}.", "persons_adults"),
    "persons_children": _defined("Recipients the source counts as children: {}, {}, {}; {}.", "persons_children"),
    "benefits_usd": "Benefits issued for the month, in whole dollars. Most states' figures run a little above FNA's cost figure, which appears to be net of benefits returned or expunged; FNA's file does not define it. Through February 2023 (March 2023 in Hawaii and Minnesota) a state's figure can include emergency allotments, the pandemic supplements paid from March or April 2020, and it falls by a fifth or more in the month they stopped; Texas's and South Dakota's leave them out. The methods note gives each state's month.",
    # components and subsets
    "persons_age_0_4": "Recipients aged 0 to 4.",
    "persons_age_lt5": "Recipients under 5.",
    "persons_age_5_17": "Recipients aged 5 to 17.",
    "persons_age_18_59": "Recipients aged 18 to 59 (Missouri: those not counted as disabled).",
    "persons_age_60_64": "Recipients aged 60 to 64.",
    "persons_age_60plus": "Recipients aged 60 and over (Missouri: those not counted as disabled; New Jersey: a subset that can overlap the disabled).",
    "persons_age_65p": "Recipients aged 65 and over.",
    "persons_disabled": "Recipients the source counts as disabled: in Missouri one of four exclusive categories beside children, 18 to 59 and 60 and over; in New Jersey and Oregon a subset that can overlap the age groups.",
    "persons_students": "Recipients the source counts as students (Oregon: students of higher education), a subset that can overlap the others.",
    "persons_homeless": "Recipients the source counts as homeless (Oregon: unhoused individuals), a subset that can overlap the others.",
    "persons_fa_only": "Florida's \"Food Assistance Only\" clients, a subset the state does not define.",
    # The split the states report to FNA. The rule is Form FNS-388's (edition 11-13, OMB control
    # number 0584-0081, special instructions for items 3(g), 3(h), 4(g) and 4(h); read at reginfo.gov on
    # 2026-12-24 and not archived; quoted in docs/sources/al.md, section 4). Alabama's and
    # Colorado's statewide figures equal the ones FNA's county file holds for them. Alabama's
    # report does not define its column. Colorado's workbook does, in its own words, which are
    # given here as printed and not replaced by the form's. California's CF 256 prints the same
    # four counts (Items 1 to 4, parse/ca.py) and was not set beside FNA's file for this.
    "persons_pa": "Recipients in public assistance households. FNA's reporting form defines those as households in which every member receives TANF, SSI or means-tested general assistance, and Alabama's count, which its report does not define, equals the one FNA holds for it in each month both have. It is wider than cash assistance for families: in May 2024 Alabama's report counts 101,160 such recipients beside 13,164 in its Family Assistance program. Colorado's workbook defines its public assistance clients as those \"receiving cash assistance\".",
    "persons_non_pa": "Recipients in all other households, which the sources call non-public-assistance households.",
    "households_pa": "Public assistance households. FNA's reporting form defines those as households in which every member receives TANF, SSI or means-tested general assistance. Colorado's workbook defines its public assistance cases as those \"receiving cash assistance\".",
    "households_non_pa": "All other households, which the sources call non-public-assistance households.",
    # New York's Temporary Assistance (TA, its cash assistance) columns, as OTDA's overview of the
    # dataset defines them (NYSOTDA_SNAPCaseload_Overview.pdf, page 2, attached to the dataset).
    "persons_ta": "Recipients in the New York cases the state labels Temporary Assistance (its cash assistance), which by the state's definition include cases in which every recipient receives Temporary Assistance or Supplemental Security Income.",
    "persons_non_ta": "New York recipients in the cases the state does not label Temporary Assistance.",
    "households_ta": "New York households the state labels Temporary Assistance (its cash assistance), which by the state's definition include cases in which every recipient receives Temporary Assistance or Supplemental Security Income.",
    "households_non_ta": "New York households the state does not label Temporary Assistance.",
    "benefits_usd_ta": "Benefits issued, in whole dollars, to the New York households the state labels Temporary Assistance (its cash assistance), which by the state's definition include cases in which every recipient receives Temporary Assistance or Supplemental Security Income.",
    "benefits_usd_non_ta": "Benefits issued to the New York households the state does not label Temporary Assistance, in whole dollars.",
    "households_tanf": "Households also on Work First New Jersey (WFNJ), the state's TANF cash assistance.",
    "households_snap": "Louisiana households on regular SNAP, outside the Combined Application Project.",
    "households_lacap": "Louisiana households in the Louisiana Combined Application Project (LaCAP), a simplified SNAP for one-person households aged 60 or over who receive SSI.",
    "persons_federal": "California recipients in federally funded CalFresh, the part comparable with FNA.",
    "persons_state_only": "California recipients in the state-funded California Food Assistance Program (CFAP), which FNA does not count.",
    "benefits_usd_federal": "California's federally funded issuance, in whole dollars.",
    "benefits_usd_state": "California's state-funded (CFAP) issuance, in whole dollars.",
    "persons_fytd_avg": "South Carolina's fiscal-year-to-date average monthly persons, as the state prints it (wrong in some issues).",
    "households_fytd_avg": "South Carolina's fiscal-year-to-date average monthly households, as the state prints it (wrong in some issues).",
    "benefits_usd_fytd": "South Carolina's fiscal-year-to-date benefits total, as the state prints it.",
    # applications
    "applications": "Applications received in the month (California, Louisiana; Florida counts requests for assistance, which may cover cash assistance and Medicaid as well as food assistance); Colorado counts applications processed, by the month entered and lagged a month; Indiana does not define its count.",
    "applications_received": "Applications received in the month.",
    "applications_processed": "Applications decided in the month.",
    "applications_approved": "Applications approved in the month.",
    "applications_rejected": "Applications rejected (denied) in the month.",
    "applications_expedited": "Applications handled under expedited service in the month (California: of those disposed of; Missouri: a heading the report does not define).",
    "applications_online": "Applications received online in the month.",
    "applications_disposed": "Applications decided in the month: approved, denied or withdrawn.",
    "applications_approved_over_30d": "Applications approved after more than 30 days for a reason the county caused.",
    "applications_withdrawn": "Applications withdrawn in the month.",
    "applications_expedited_entitled": "Expedited applications found entitled to expedited service.",
    "applications_expedited_not_entitled": "Expedited applications found not entitled to expedited service.",
    "applications_expedited_issued_1_3d": "Applications found entitled to expedited service whose benefits were issued in 1 to 3 days.",
    "applications_expedited_issued_4_7d": "Applications found entitled to expedited service whose benefits were issued in 4 to 7 days.",
    "applications_expedited_issued_over_7d": "Applications found entitled to expedited service whose benefits were issued after more than 7 days.",
    "applications_snap": "Louisiana regular SNAP applications received in the month.",
    "applications_lacap": "Louisiana LaCAP applications received in the month.",
    "applications_certified": "Louisiana applications certified in the month, decisions made in the month rather than outcomes of its applications.",
    "applications_certified_snap": "Louisiana regular SNAP applications certified in the month.",
    "applications_certified_lacap": "Louisiana LaCAP applications certified in the month.",
    "applications_rejected_snap": "Louisiana regular SNAP applications rejected in the month.",
    "applications_rejected_lacap": "Louisiana LaCAP applications rejected in the month.",
    "denials": "Applications denied in the month.",
    "denials_ineligible": "Applications denied with the household determined ineligible (the source's category).",
    "denials_procedural": "Applications denied for procedural reasons.",
    "denials_over_30d": "Applications denied after more than 30 days for a reason the county caused.",
    # California's caseload movement (CF 296)
    "cases_brought_forward": "Cases open at the start of the month.",
    "cases_added": "Cases added during the month, the caseload's entries.",
    "cases_added_approved": "Cases added by an application approved in the month.",
    "cases_added_approved_overdue_federal": "Overdue applications approved in the month, federally funded.",
    "cases_added_approved_overdue_1_30d": "Federally funded overdue applications approved 1 to 30 days late.",
    "cases_added_approved_overdue_31_60d": "Federally funded overdue applications approved 31 to 60 days late.",
    "cases_added_approved_overdue_61_90d": "Federally funded overdue applications approved 61 to 90 days late.",
    "cases_added_approved_overdue_91d_plus": "Federally funded overdue applications approved 91 or more days late.",
    "cases_added_reinstated": "Cases whose eligibility was reinstated with benefits pro-rated.",
    "cases_added_other": "Cases added by other approvals.",
    "cases_open": "Cases open during the month, those brought forward plus those added.",
    "cases_open_federal": "Open cases funded wholly by the federal program.",
    "cases_open_federal_state": "Open cases with both federal and state-funded members.",
    "cases_open_state": "Open cases funded wholly by the state (CFAP).",
    "persons_federal_cases": "Federally funded persons in the federal and combined open cases.",
    "closures": "Cases discontinued during the month, the caseload's exits.",
    "closures_es_incomplete_application": "Expedited cases discontinued for failure to complete the application process for ongoing benefits (the source's category).",
    "cases_end_of_month": "Cases open at the end of the month, carried into the next.",
    "recertifications": "Recertifications decided in the month.",
    "recertifications_continued": "Recertifications that found the household still eligible.",
    "recertifications_continued_overdue_federal": "Overdue recertifications approved in the month, federally funded.",
    "recertifications_continued_overdue_1_30d": "Federally funded overdue recertifications approved 1 to 30 days late.",
    "recertifications_continued_overdue_31_60d": "Federally funded overdue recertifications approved 31 to 60 days late.",
    "recertifications_continued_overdue_61_90d": "Federally funded overdue recertifications approved 61 to 90 days late.",
    "recertifications_continued_overdue_91d_plus": "Federally funded overdue recertifications approved 91 or more days late.",
    "recertifications_ineligible": "Recertifications that found the household ineligible.",
    "recertifications_overdue": "Recertifications overdue for a reason the county caused.",
    # California's days to approve (CF 18)
    "adp_expedited_approved_1_3d": "Initial expedited applications approved within 1 to 3 days.",
    "adp_expedited_approved_4_7d": "Initial expedited applications approved within 4 to 7 days.",
    "adp_expedited_approved_over_7d": "Initial expedited applications approved after more than 7 days.",
    "adp_nonexpedited_approved_1_7d": "Initial non-expedited applications approved within 1 to 7 days.",
    "adp_nonexpedited_approved_8_15d": "Initial non-expedited applications approved within 8 to 15 days.",
    "adp_nonexpedited_approved_16_22d": "Initial non-expedited applications approved within 16 to 22 days.",
    "adp_nonexpedited_approved_23_30d": "Initial non-expedited applications approved within 23 to 30 days.",
    "adp_nonexpedited_approved_over_30d": "Initial non-expedited applications approved after more than 30 days.",
    "churn_applications_disposed": "Applications decided in the report month.",
    "churn_applications_recent_participant": "Applications decided in the report month from households that took part in the prior four full months.",
    # North Carolina's ABAWD counts
    "abawd_active": "North Carolina's ACTIVE COUNT of able-bodied adults without dependents by county, which the source does not define.",
    "abawd_closed": "North Carolina's CLOSED COUNT of able-bodied adults without dependents by county, which the source does not define.",
    # Louisiana's closures by reason, on the state row only
    "closures_total": "Louisiana cases closed, every reason.",
    "closures_earned_income_total": "Louisiana cases closed for earned income.",
    "closures_unearned_income_total": "Louisiana cases closed for unearned income.",
    "closures_other_eligibility_total": "Louisiana cases closed for other eligibility reasons.",
    "closures_procedural_total": "Louisiana cases closed for procedural reasons.",
    "closures_sanction_total": "Louisiana cases closed for sanctions.",
    "closures_other_reasons_total": "Louisiana cases closed for other reasons.",
    "closures_failed_net_income_test": "Louisiana cases closed: failed the net income test.",
    "closures_failed_gross_income_test": "Louisiana cases closed: failed the gross income test.",
    "closures_not_receiving_ssi": "Louisiana cases closed: the individual is not receiving SSI.",
    "closures_failed_resource_test": "Louisiana cases closed: failed the resource test.",
    "closures_failed_resource_transfer": "Louisiana cases closed under the reason \"Failed due to Resource Transfer\".",
    "closures_voluntary_withdrawal": "Louisiana cases closed: voluntary withdrawal.",
    "closures_failed_residency": "Louisiana cases closed: failed the residency requirement.",
    "closures_out_of_home": "Louisiana cases closed: the individual is out of the home.",
    "closures_incarcerated": "Louisiana cases closed: the applicant is incarcerated.",
    "closures_no_eligible_children": "Louisiana cases closed: no eligible children.",
    "closures_case_name_deceased": "Louisiana cases closed: the case name is deceased.",
    "closures_failed_citizenship": "Louisiana cases closed: failed the citizenship requirement.",
    "closures_not_purchase_prepare_together": "Louisiana cases closed: the individual does not purchase and prepare meals with the household.",
    "closures_ipv_disqualified": "Louisiana cases closed: disqualified for an intentional program violation.",
    "closures_program_requirement": "Louisiana cases closed: the individual does not meet a program requirement.",
    "closures_other_eligibility_other": "Louisiana cases closed: other eligibility reasons not listed.",
    "closures_age_requirement": "Louisiana cases closed: the individual does not meet the age requirement.",
    "closures_benefits_in_another_case": "Louisiana cases closed: the individual receives benefits in another case.",
    "closures_abawd_work_requirement": "Louisiana cases closed: an able-bodied adult without dependents did not meet the 20-hours-a-week work requirement.",
    "closures_lacap_not_one_person": "Louisiana cases closed: not a one-person household, so ineligible for LaCAP.",
    "closures_failed_to_provide_information": "Louisiana cases closed: required information not provided in time.",
    "closures_failed_redetermination": "Louisiana cases closed: the redetermination was not completed.",
    "closures_failed_interview": "Louisiana cases closed: the interview was not completed.",
    "closures_failed_simplified_report": "Louisiana cases closed: the simplified report (SR), due at the midpoint of the certification period, was not completed.",
    "closures_et_sanction": "Louisiana cases closed: Employment and Training sanction.",
    "closures_qc_noncooperation": "Louisiana cases closed: did not cooperate with Quality Control.",
    "closures_work_registration": "Louisiana cases closed: did not register for work with the Louisiana Workforce Commission (HiRE).",
    "closures_sievs_noncompliance": "Louisiana cases closed: did not comply with the Statewide Income and Eligibility Verification System (SIEVS).",
    "closures_application_withdrawal": "Louisiana cases closed: application withdrawn.",
    "closures_client_request": "Louisiana cases closed at the client's request.",
}

# California's CF 18 counts come in two cohorts, one measure each: the stem's
# gloss followed by the cohort's.
PAIRED_MEASURES: dict[str, str] = {
    "renewals_due": "Households whose report or renewal was due in the cohort month",
    "renewals_timely_eligible": "Timely submissions in the cohort month, found eligible",
    "renewals_timely_ineligible": "Timely submissions in the cohort month, found ineligible",
    "renewals_untimely_eligible": "Untimely submissions in the cohort month, found eligible with no loss of benefits",
    "renewals_untimely_ineligible": "Untimely submissions in the cohort month, found ineligible",
    "renewals_late_eligible": "Late submissions in the month after the cohort month, found eligible with or without a loss of benefits",
    "renewals_late_eligible_no_loss": "Late submissions in the month after the cohort month, found eligible with no loss of benefits",
    "renewals_late_eligible_loss": "Late submissions in the month after the cohort month, found eligible with a loss of benefits (prorated applications included)",
    "renewals_late_ineligible": "Late submissions in the month after the cohort month, found ineligible",
    **{f"renewals_not_renewed_reapplied_m{n}_{o}": f"Households that did not renew and applied again {w} month after the cohort month, found {f}"
       for n, w in ((1, "the first"), (2, "the second"), (3, "the third"), (4, "the fourth"))
       for o, f in (("eligible", "eligible"), ("ineligible", "ineligible (withdrawals included)"))},
    "churn_applications_recent_renewal": "Applications decided in the report month from households with a report or renewal due in the prior four full months",
    "churn_denials_after_restoration": "Applications denied in the report month from households whose case was restored the month before",
    **{f"churn_{d}_closed_m{n}": f"Applications {w} in the report month from households whose case closed {a} month{'s' if n > 1 else ''} before"
       for d, w in (("denials", "denied"), ("approvals", "approved")) for n, a in ((1, "one"), (2, "two"), (3, "three"), (4, "four"))},
}
PAIR_SUFFIXES: dict[str, str] = {
    "_sar7": "SAR 7 (semi-annual report) households",
    "_rrr": "RRR (redetermination, recertification or reapplication: the annual renewal) households",
}


def measure_gloss(measure: str) -> str | None:
    """The measure's gloss, or None when it has none."""
    if measure in MEASURES:
        return MEASURES[measure]
    for suffix, cohort in PAIR_SUFFIXES.items():
        stem = measure.removesuffix(suffix)
        if stem != measure and stem in PAIRED_MEASURES:
            return f"{PAIRED_MEASURES[stem]}; {cohort}."
    return None
