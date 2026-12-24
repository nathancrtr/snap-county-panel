# Ohio (oh) — source verification

Written 2026-11-14 from the project's code for Ohio (under
`src/snap_panel/`: the fetcher `fetch/oh.py`, the parser `parse/oh.py` and
the crosswalk `crosswalk/oh.py`), the inventory row, the archived files and
the panel. Using the data does not require reading the code.

## 1. Index and file URLs

- The Department of Job and Family Services (ODJFS) publishes the Public
  Assistance Monthly Statistics (PAMS):
  https://jfs.ohio.gov/public-assistance/public-assistance-monthly-statistics-pams
- The page shows a table of the monthly reports, but the page itself holds
  no links: the table's rows come from a separate CSV file on
  `dam.assets.ohio.gov`, one row per month from 2018 (date, month name,
  report address). The CSV's name changes whenever the state edits the table
  (`PAMS_6.18.26_7.csv` when first fetched, 2026-10-02). The project's fetch
  command for Ohio reads the CSV's current address from the page and archives
  the CSV too, because it is the only list pairing each month with its
  report.
- The report addresses follow no one pattern: the folder alternates between
  `jfs.ohio.gov/pams` and `jfs.ohio.gov/PRC`, and later addresses carry a
  version number in the path.
- The site answers a script with "not found" (HTTP 404) where it serves a
  browser. The fetcher tries again identifying itself as a browser, and the
  fetch log records which way succeeded.
- Each PDF is stored as `<YYYY-MM>_<original name>`, the month taken from
  the CSV; the parser checks it against the month printed in the PDF. The
  archive holds every report from January 2025.

## 2. Format

The Caseload Summary Report, one PDF a month, seven pages: a title page,
key terms, a statewide summary of Ohio Works First (OWF, the state's cash
assistance) and SNAP with total issuance, the OWF county table, and the
SNAP county table over two pages. Every page after the first ends with the
month as a footer. The numbers are centered under their headings, so the
parser places each value by its center.

## 3. Geography

The report has 85 places for Ohio's 88 counties: 83 single counties and two
combined units.
"South Central" is the joint agency for Hocking, Ross and Vinton counties.
"Def/Paulding" is Defiance and Paulding, which were one agency from 2013, the
Defiance/Paulding Consolidated Department of Job and Family Services, until
the two separated on July 1, 2026. Each county's office stayed at its address
through the separation, in Defiance and in Paulding (Crescent-News, July 6,
2026; `nicely2026-defiance`, `nicely2026-paulding`). The SNAP table (page 6) misprints the unit "Def/Paudling" from May 2025 to August 2026; the OWF table (page 4) prints "Def/Paulding" in every report to August 2026. The page titles the unit "Defiance and Paulding" and names it so in its sentences (`site/words.py` `DISPLAY_NAMES`, decided 2026-12-11), and the notes page says the SNAP table printed "Def/Paulding" from January to April 2025 (January 2025 being the first report the panel reads, not when the name started) and "Def/Paudling" from May 2025 to August 2026, that the OWF table printed "Def/Paulding" in those months, and that both have printed the two counties as rows of their own since September 2026 (`NAME_HISTORY`). The id `oh:def_paulding` keeps the source's name.
The combined units have no county FIPS code; `crosswalk/oh.py` lists their
counties. Two more rows are not places. "No Caseworker Assigned" holds cases with no
county caseworker, counted in the statewide total; it is unit
`oh:no_caseworker_assigned`, which makes the panel's 86 units for Ohio.
"Statewide" is kept as `oh:state` with the flag `state_total`, to check the
86 against, and is never added to them.

From the September 2026 report the SNAP table prints Defiance and Paulding
as two rows and no "Def/Paulding" row, with no note saying why (September:
Defiance 3,720 persons and Paulding 1,551, together 5,271; the combined row
had 5,340 in August). The consolidated agency's joint board announced the
separation in March 2026, and it took effect July 1, 2026 (The Crescent-News,
Defiance, 2026-03-09 and 2026-07-06; `crescentnews2026`, `nicely2026-defiance`). The July and August 2026 reports still
print one row. The panel keeps the combined unit, so that it keeps
its series and its change from July 2025 (decided 2026-12-03, confirmed
2026-12-08): from
September 2026 the parser adds the two rows together, measure by measure,
into `oh:def_paulding` and flags those rows `derived`. The two counties'
own figures are in the archived reports and are not units. The split's
first month is named in `crosswalk/oh.py` (`SPLIT_FROM`); the two rows
printed apart before it, or beside a combined row, stop the parse. (A unit's id is the
`source_unit_id` column: the state's code, a colon, and a name.)

## 4. Measures

The SNAP table is by "Issuance County", the county that issued the benefit.

| Column | Panel measure |
| --- | --- |
| Households | `households` |
| Active Members | `persons` |
| Adults (in Ohio's key terms, over age 22) | `persons_adults` |
| Children (under 22 and living with a parent) | `persons_children` |

Counties have no dollar figure. The statewide row gets the SNAP total
issuance from the summary page as its `benefits_usd`, and with no county
sum to compare, the build compares that row with FNA's dollars (Against
FNA).

July 2025, statewide: 711,828 households, 1,389,247 persons (806,903 adults
and 582,344 children), $263,361,260 issued.

The panel's `month` for Ohio is the month printed on the report, which is
the month the benefits were issued. Every Ohio row carries `issuance_month`
to say so. Benefits issued in one month may pay for the next: the October
2025 report says November's benefits are normally issued in October. If
that holds every month, each Ohio month is one month earlier than the month
its benefits pay for. A study comparing Ohio with FNA or with another state
could try shifting it by one. The FNS-388's instructions do not say which
month an early issuance is counted in. Texas's workbooks name their month a
benefit month; Colorado's, which equal FNA's figures in most months, do
not say. The comparison with FNA fits either reading
about equally well, so the panel keeps the months as printed.

## 5. Months

January 2025 to November 2026 in the build of 2026-12-21.

## 6. Hazards

- **October 2025.** The federal funding lapse (the government shutdown of
  October 1 to November 12, 2025) delayed issuance, and the report says so. Because it counts issuances made in the month, its counts
  are about a tenth of a normal month, and November 2025's are high. Every
  row of the October report carries `issuance_delayed`. Its dollars and
  November's carry `fns_benefits_diverge` (Against FNA). Any other note on
  the summary page stops the parser.
- **July 2026.** The SNAP table's Statewide row repeats May 2026's (667,154
  households, 1,281,674 persons). The county rows are July's. That Statewide
  row is empty (null) and flagged `source_defect`.
- **August 2026.** Every footer says "July 2026" under an August title. The
  values are August's and are not flagged.
- **February 2026.** The No Caseworker Assigned row holds Ottawa County's
  figures on top of its own. It prints 1,592 households and 2,864 persons, and
  Ottawa's own row prints 1,579 and 2,850. The units exceed Statewide by
  exactly Ottawa's four figures, and the row less Ottawa's is 13 households and
  14 persons, near January's 15 and 16. So the row is null with `source_defect`
  (decided 2026-12-22), and the state's sum for the month is 14 persons short.
  Statewide is right: it equals the summary page. (Until 2026-12-22 this note
  said that the Statewide row was missing most of the row's persons, and
  Statewide carried `component_mismatch`.) `DOUBLED_ROWS` in `parse/oh.py`
  names the row, and a corrected report stops the parse.
  In every other month but July 2026 the units sum to Statewide.
- Some unit names wrap onto a second line of the table. The parser joins
  the two lines, and stops with an error if the joined name is not a known
  unit. Otherwise a row printed with no figures could be read as the end of
  its neighbor's name and vanish.
- **Suppression:** none found. No report mentions withheld counts and no cell is blank.
  The No Caseworker Assigned row prints 0 and small counts (3 households in October 2025, 1
  child in December 2025), but it is no county. The smallest county figure is 33 households
  (Monroe, October 2025, the delayed month), so a floor under that would not show. Checked 2026-12-24 by searching the text of every archived
  file for wording about withheld counts, and by the smallest figures printed.
- **Which copy is read.** `parse oh` reads each month's report as the latest fetch found
  it, so a report replaced at its address would replace the earlier copy. None has
  changed between fetches so far (October 3 to December 22, 2026).

## Against FNA

Persons and households run 3 to 6 percent below FNA's figures in every
normal month (July 2025: persons 0.961, households 0.964), and every month
FNA has published carries `fns_gap`. October 2025 is about a tenth of
FNA's figure and November 2025 is 4 percent above. FNA's figure is Ohio's
own report to FNA (the FNS-388), which counts participants in the month;
this report counts "Active Members" at issuance. Why Ohio's two counts
differ is unconfirmed.

Benefit dollars are on the statewide row only, so the build compares that
row with FNA's dollars in place of a county sum (decided 2026-12-04). The
October 2025 report says November's benefits, due to be issued in October,
were issued in November. October's $22,831,540 is 0.088 of FNA's
$260,543,892 and November's $490,187,655 is 1.857 of FNA's $264,027,711,
so both months carry `fns_benefits_diverge`. Together they are 0.978 of
FNA's two months. From January 2025 to September 2026 the other months run
from 0.962 of FNA's dollars (December 2025) to 1.025 (September 2026); the
lowest apart from December is 0.978. FNA's file of 2026-12-22 lowers its Ohio
dollars for January to September 2025 by 0.5 to 0.7 percent a month. FNA has
not published October and November 2026, so those months carry `fns_missing`. The dollars are a diagnostic and
never set `fns_gap`.

County by county, FNA's own file (form FNS-388A) can be set beside the panel
for January and July 2025 (`scripts/compare_fns_county.py`). The median county
is 0.967 of FNA's persons, and none of the 83 single counties is more than 10
percent from that in both months, so the difference is spread across the state.
