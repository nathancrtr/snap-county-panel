# How the panel is built

SNAP is the federal food benefit that the states run. The federal agency, the
Food and Nutrition Administration (FNA, formerly the Food and Nutrition
Service), publishes each state's monthly total. Below the state it
publishes county counts only twice a year, for January and July (the
FNS-388A county file). Some states publish their own counts by county, or by the office
or district they report through, in PDFs, workbooks and dashboards. This
panel collects those counts for 35 states, month by month, most of them
from January 2023.

## Sources

Every number comes from a file a state published. The code fetches most
files. Where a site refuses code, as Arizona's and Minnesota's do, a person
downloads the file in a browser. A person also exports most of Texas's
dashboard months from September 2025. Each file goes into the project's
archive, with its URL, the date it was fetched and
its SHA-256, a fingerprint of the file's exact bytes. Files are kept as
served, except one North Carolina workbook whose record-level sheets are
removed before it is stored. A file is never overwritten; a later copy is
stored beside it. Every value in the panel names the file it came from, so
it can be traced to the page it was read from.

## Reading the files

Each source has its own parser. A parser refuses rather than guesses: a
table whose layout has moved, a label it does not know or a count that is
not a whole number stops it with an error. Each parser is tested against
values a person read from an archived file (the fixture tests). As a second
check, the double read, a language model (an AI system that reads text)
read the county tables of the PDFs the parsers used as of 2026-12-22,
without seeing their output. That covers fifteen of the sixteen states whose county counts were read from PDFs
(Alabama, Arizona, Hawaii, Indiana, Kansas, Louisiana, Maryland, Michigan,
Mississippi, Missouri, New Jersey, Ohio, South Carolina, South Dakota and
Vermont). Maine, the sixteenth, joined the panel afterward and has not been
read this way; its months from June 2024 come from a workbook. The parsers and the model agree in 129,540 cells and disagree in
62, and in all 62 the page shows the parser's value: the model took a
child-support table for SNAP on two Alabama pages, and misread two Kansas
figures. The parsers hold 139,884 values in the cells of those tables, and
129,602 were compared. Most of the rest are where a table runs onto a page
without its month or headings, or where the model read more than one value for
a cell. About half of Alabama's and Maryland's values are compared, and nearly
nine tenths of Kansas's. `docs/validation/double-read.md` gives the causes.

## Units

A unit is a county where the state reports by county. Otherwise it is the
state's own unit: an office in Illinois, New York City as one district, a
joint agency serving several counties in Minnesota and Ohio, a tribal
agency in Minnesota and Wisconsin, a branch in Hawaii. Some
units have no county at all, such as Michigan's cases not assigned to a
county, Louisiana's virtual office or Texas's call centers. The crosswalk lists the counties each unit
covers. The panel does not split a unit's count across its counties; that is
a choice for an analysis to make.

A state's own statewide row, where it prints one, is kept as a unit of its
own, flagged `state_total`, so the sum of the other units can be checked
against it. It is never added into a sum. Where no unit carries a
measure, as with Ohio's benefit dollars, the statewide row is compared with
FNA in place of the sum.

## What a row holds

The panel is long: one row per unit, month and measure. A row carries the
state and county FIPS codes (the Census Bureau's numeric codes for states
and counties), the state's own unit id, the month, the measure and its
value, the source, the date of the archived copy it was read from (its
vintage), that copy's SHA-256, and a list of flags.

The county code is empty for a unit that is not one county (a unit of
several counties, a tribal agency or a row that is no place). Wisconsin's
Menominee, a tribal agency that serves all of Menominee County, carries
that county's code. Where a tribal
agency or a row that is no place holds some of a county's cases, that
county's row leaves them out. Mahnomen County, Minnesota, lies within the
White Earth reservation; in July 2025 its row holds 255 persons and White
Earth Nation's 2,265 (`docs/validation/pukelis-comparison.md`). Wisconsin
counts a tribe's members with the tribal agency that serves them, wherever
they live, so the county rows leave out the members its eight tribal
agencies serve. Alabama's Elderly Simplified Application Project, a row
that is no place, held 99,137 of the state's 366,546 households in July
2025 (27 percent), none of them in a county's row.

Two Illinois offices carry the code of a county they share with another
office. Elgin carries Kane County's (17089), which Aurora also serves, and
Granite City carries Madison County's (17119), which East Alton also
serves. Aurora and East Alton each serve a second county as well, so their
codes are empty. A sum of the rows by county code therefore holds only
Elgin's part of Kane and Granite City's part of Madison.

Every state but Georgia has persons, every state but Connecticut and
Pennsylvania has households, and every state but Connecticut, Illinois,
Kansas, Massachusetts, New Jersey, North Carolina and Utah has benefit dollars
(Ohio's only statewide). Some states also print adults and children,
applications, denials, closures and renewals.

A flag is a label on a row that says something a reader needs to know about
its value. Most say why a value is missing or unusual: `suppressed` (the
source withheld it, usually because it is small), `not_reported` (no figure
for that unit and month: the file the row cites prints none, or no archived
file holds the month, which the source may or may not have published) and `source_defect` (the
source printed a figure that is wrong). `doubtful_value` marks a figure kept as
printed that other published figures contradict, where nothing published says
what the right one is. Some say how the state counts:
`month_end_count` (people eligible at the end of the month) and
`includes_state_funded` (people on a food program the state pays for
itself). Four come from the comparison with FNA, below, and two from FNA's
own labels. The dictionary (`dictionary.json`, attached to each release)
defines every column, measure and flag in a sentence each.

### One vintage

A vintage is the date a file was archived, not the date the state published it. A later
fetch that finds the same bytes stores nothing, and the row keeps the earlier date. How
much of a state's series one date covers depends on how the state publishes.

- **One file or one pull holds every month.** Connecticut, Florida, Georgia, Iowa, Montana,
  New York, North Carolina, Oregon, Pennsylvania, and Utah publish the whole series at
  once, and FNA's state totals come the same way. Every row has the newest copy's date, and
  a month the state has revised has its revised figure.
- **Each year is a file.** Colorado, Hawaii, Kansas, Louisiana, Maryland, Minnesota, and
  Wisconsin add new months to a file for the year in progress. A closed year
  keeps the date of its last changed copy, so a state's rows can carry two or three dates.
- **Each month, or few months, is a report.** Alabama, Arizona, Illinois, Indiana,
  Massachusetts, Michigan, Mississippi, New Jersey, Ohio, South Carolina,
  Tennessee, Texas, Vermont, and Virginia do this, and a month has the date its report was
  archived. Where a state replaces a report, the panel reads the newer copy, except for
  Indiana's applications, whose order its note gives.
- **Two kinds together.** California's persons, households, and benefits come from one
  workbook that is reissued whole. Its application and renewal counts come from fiscal-year
  files and, for applications since July 2025, one running file. Maine's months from June 2024 come from its newest workbook and
  the earlier ones from monthly reports. Missouri's come from monthly reports through May 2026
  and from pulls of its dashboard since, the newest copy of each month. South Dakota's counts come from one pull of its
  dashboard, and its adults and children from monthly reports.

A copy recovered from the Internet Archive has the date the Internet Archive captured it,
which is why some of Indiana's, South Dakota's, Texas's, Vermont's, and Virginia's dates
are earlier than this project.

Except for Indiana's applications, a state's row is therefore the newest figure on file for that month,
and not always the figure first published. Each state's note, under *Hazards* or its pipeline section, says
which copy a reissued month is read from. `built_from` in the site's `manifest.json`
gives each source's date, or the number of its dates with the first and the last.

A dated release keeps its build. The panel, the log of every fetch, and the page's data
are attached to the release and stay there when the page moves on. Its tag names the
commit of the archive the build read, so each file a row cites can be opened as it was.

## Checking each state against FNA

Each state's monthly sum of persons and of households is compared with
FNA's figure for the state. A month that differs by more than 2 percent is
flagged `fns_gap` and kept. The panel does not correct it. Some states
differ in every month because they count differently: one counts the people
a payment was issued to, another those eligible at the end of the month,
another includes food benefits the state pays for itself. The project's
website prints the two side by side for every month, with the difference
between them in percent.

A month whose sum would be meaningless is not compared. That is a month
in which a row carries `partial_month`, which a parser sets when the file
it read leaves units out, or, in California's CF 256, where a county row is
left out as a copy (April, June and November 2025, the flag on that row and the
state's own row only) or its dollars as misprinted (July, August and October 2024, on
the dollars only), or, in Louisiana's February 2026 benefit dollars, where the
parishes' amounts are misprinted (the flag on those rows only), or in which every unit is empty, as in a month no
archived file holds. Such a month carries `fns_partial`. A month in which
only some units are empty for another reason is compared: Illinois's
specialty offices before July 2025, Texas's state office from September
2025 and Connecticut's Unknown row, which has no figure in any month. If FNA has no figure for the month,
because FNA's series starts in October 2019 or because it publishes two or
three months after the states, the month's rows carry `fns_missing`.

Benefit dollars are compared too, but only to catch a state total that is
far off, such as a missing large county or a file counted twice. They never
set `fns_gap`. A month whose dollars fall outside 0.95 to 1.60 of FNA's
figure is flagged `fns_benefits_diverge`. The range is wide above because
FNA's own figure sometimes dips for a month, which raises the ratio with
nothing wrong in the state's file. Ohio prints its dollars only on its
statewide row, and that row is compared.

In 21 of the 28 states with dollars, the state's figure runs up to about 2
percent above FNA's, and Maine's runs about 4 percent above. The likeliest reason is that states publish what they
issued, while FNA's figure leaves out benefits returned, benefits removed
from cards after long disuse, and some replaced benefits. FNA does not say
which figure it publishes; `docs/notes/ny-benefits-gap.md` traces the
difference in New York. Texas, Georgia and Michigan run about 2 percent
below FNA, Montana and Tennessee about half a percent below, and Ohio about
0.2 percent below. Why is not known.

Benefit dollars through February 2023 can include emergency allotments,
the pandemic supplements paid from March or April 2020. The Consolidated
Appropriations Act, 2023 ended them after February 2023 benefits
(`docs/sources/nc.md`), and some states stopped paying them earlier. Where
a state's dollars include them, its series falls by 22 to 43 percent in the
month they stopped. FNA's figure falls with it, by 24 to 54 percent, except
in New York, where it falls over two months (12 and 9 percent). The fall is
the end of a federal supplement: in the same months the count of persons
moves by about 1 percent or less, except Minnesota's April 2023 (down 5.7
percent) and Montana's August 2021 (down 2.2 percent, as in the months on
either side). Georgia, which prints no count of persons, moves 0.1 percent
in households. In the panel the fall comes between February and March 2023
in Maryland, Michigan, New York, Pennsylvania, Virginia and Wisconsin, and
between March and April 2023 in Hawaii and Minnesota, where FNA's figure
falls a month later as well, so those two states' March 2023 dollars still
hold allotments. Alabama's dollars fall in March 2023 and FNA's in April,
so Alabama's March 2023 carries `fns_benefits_diverge`. Georgia's dollars
fall in June 2022, Iowa's in April 2022 and Montana's in August 2021.
Arizona's, Florida's, Indiana's, Missouri's and Tennessee's series
start in January 2023, after FNA's figure for each had
already fallen, so they hold no allotments. Two states leave them out.
Texas's total excludes supplemental issuance, by a footnote its workbooks
print from May 2025, so its January and February 2023 run at 0.63 of FNA's and carry `fns_benefits_diverge`; its March 2023,
at 0.946, carries the flag for Texas's ordinary shortfall, as several months
of 2024 do. South Dakota's dashboard counts regular benefits only, so its
July 2021 runs at 0.70 of FNA's. The notes on Alabama, Iowa, Maryland,
Minnesota, Pennsylvania, South Dakota, Texas, Virginia and Wisconsin, and
`docs/notes/ny-benefits-gap.md` for New York, say more.

The guard reads the state's sum, so a missing county trips it only when the
sum falls below 0.95 of FNA's figure. In the states that run a little above
FNA, that takes a county holding about 5 to 7 percent of the state's
dollars. In Texas it takes about 3 percent. Ohio's guard reads its printed
statewide figure, which a missing county does not move.

The check is not independent everywhere. FNA's monthly figure is the
state's own report to it (the FNS-388), and in some states the published
county table is the same extract: the county sum equals FNA's figure to
the person. New York and Alabama match in every month since January 2023, Missouri
in 43 of 45, Colorado in 28 of 33, Maryland in 23 of 45 (36 within four
persons), South Carolina in 18 of 21 (all 21
within 0.1 percent), Mississippi within 0.1 percent in every month,
and Indiana within 0.1 percent in 32 of 45. Illinois
matches in 11 of the 15 months since July 2025; before then it ran 2 to 4
percent above in most months. Montana's own statewide row equals FNA's
figure in 44 of the 45 months since January 2023, while its counties sum
0.06 to 0.23 percent below it. In those states the
comparison confirms that the two files hold one count; it cannot catch a
county the state misread, and the double read and the fixture tests are
the checks that can.

FNA revises its latest months. It labels a month's first figure initial
and a later one preliminary until it publishes the revised figure, and the
panel carries those labels (`fns_initial`, `fns_preliminary`). In the four
files archived from October 2 to December 22, 2026, the revisions fall mostly
on benefit dollars. For each month from May to August 2026, the latest file
changes the first archived count of persons in one or two of the 51
jurisdictions and raises it each time, by as much as 13 percent (Georgia's
June), while it changes the dollars in 13 to 27 of them, mostly downward. May
was already preliminary in the first of the four files, so its initial figure
is not among them. California, New York, South Carolina and Vermont are among
those whose first archived dollar figure is within 1 percent of the state's
own and whose later figure is lower. A newest month's ratio of
dollars to FNA can therefore rise by 1 or 2 percent with no change in the
state's count (`docs/notes/ny-benefits-gap.md`).

## Gaps and changes

A cell the source does not give is empty, with a flag saying why. It is
never filled in as zero. A month in which some units are missing is marked
as partial, and the missing units get empty rows flagged `not_reported`, so
every unit has a row in every month.

Where a state's count stops being comparable with its months before (a
change in what it counts or in its form, or a shift its source does not
explain), the first month of the new series is flagged `series_break`. The months on either side are kept. Four states'
participation counts have a break: Illinois in July 2025, Alabama in May
2026, Maine, in households alone, in June 2024, and Tennessee, in persons and
households and not in benefit dollars, in March 2025. Four of California's CF 296 counts (applications handled under
expedited service, those found not entitled to it, recertifications found
ineligible and overdue recertifications) step with the state's new
reporting form in July 2025 and stay at the new level, so they break that
month (decided 2026-12-08). Its caseload movement, its other
application counts and its other recertification counts run through the new
form.
Missouri's count of expedited applications breaks in November 2024, when it falls by more than a third with no reason published; its other counts do not (decided 2026-12-24).
A change of agency or of
file format that leaves the count alone is not a break: Louisiana's program
changed departments in October 2025 and Texas's series moves from workbooks to a dashboard in September
2025, and in neither does any county's count jump or the ratio to FNA change
level (their notes in `docs/sources/` have the comparison and what it cannot
show).

The panel also marks which side of a break each month is on, measured from
July 2025. `before_series_break` marks the months before a break that falls
at or before July 2025 (Illinois before July 2025, four of California's
measures before that month, Maine's households before June 2024, Tennessee's
persons and households before March 2025, and Missouri's expedited applications
before November 2024). `after_series_break`
marks the months from a break that falls after it (Alabama from May 2026).
These two flags serve a comparison with July 2025, the month the One Big
Beautiful Bill Act (Public Law 119-21) was signed. It tightened SNAP's work
requirement for adults without dependent children and narrowed the rules
that let states waive it, and the website gives each count's change from
July 2025, and from a year earlier, where the months can be compared. A study with another baseline
month should select on `series_break` and ignore them.

## State by state

The table and notes below are from the panel as built on December 22,
2026, when FNA's latest month was September 2026. Each release has later months than the last. Each state's
note in `docs/sources/`
has the full record: where the files are, what the counts mean, and every
quirk the parser handles.

| State | Units | Months | Persons against FNA, July 2025 | Compared months off by over 2% |
| --- | --- | --- | --- | --- |
| Alabama | 68 units | 2023-01 to 2026-07 | 1.000 | 0 of 43 |
| Arizona | 15 counties | 2023-01 to 2026-11 | 1.030 | 43 of 45 |
| California | 58 counties | 2024-05 to 2026-09 | 1.011 | 1 of 26 |
| Colorado | 64 counties | 2024-01 to 2026-11 | 1.000 | 1 of 33 |
| Connecticut | 11 units | 2023-01 to 2026-11 | 1.009 | 0 of 45 |
| Florida | 68 units | 2023-01 to 2026-11 | 1.013 | 3 of 45 |
| Georgia | 159 counties | 2019-10 to 2026-06 | none (households 0.989) | 33 of 80, on households |
| Hawaii | 4 branches | 2019-10 to 2026-09 | 1.000 | 2 of 81 |
| Illinois | 55 units | 2023-01 to 2026-11 | 1.000 | 21 of 45 |
| Indiana | 92 counties | 2023-01 to 2026-11 | 0.999 | 0 of 45 |
| Iowa | 100 units | 2019-10 to 2026-11 | 1.022 | 64 of 84 |
| Kansas | 105 counties | 2019-10 to 2026-11 | 0.964 | 20 of 76 |
| Louisiana | 65 units | 2024-07 to 2026-11 | 1.007 | 2 of 27 |
| Maine | 17 units | 2023-01 to 2026-09 | 1.070 | 45 of 45 |
| Maryland | 23 counties and Baltimore City | 2023-01 to 2026-10 | 1.000 | 3 of 45 |
| Massachusetts | 15 units | 2023-01 to 2026-11 | 0.997 | 0 of 45 |
| Michigan | 84 units | 2023-01 to 2026-11 | 0.919 | 45 of 45 |
| Minnesota | 88 units | 2023-01 to 2026-03 | 0.968 | 36 of 39 |
| Mississippi | 82 counties | 2024-12 to 2026-08 | 1.000 | 0 of 21 |
| Missouri | 116 units | 2023-01 to 2026-11 | 1.000 | 0 of 45 |
| Montana | 56 counties | 2017-07 to 2026-10 | 0.998 | 3 of 84 |
| New Jersey | 21 counties | 2023-01 to 2026-09 | 0.971 | 11 of 45 |
| New York | 58 districts | 2002-01 to 2026-09 | 1.000 | 0 of 84 |
| North Carolina | 100 counties | 2023-01 to 2026-11 | 1.003 | 1 of 45 |
| Ohio | 86 units | 2025-01 to 2026-11 | 0.961 | 21 of 21 |
| Oregon | 36 counties | 2025-08 to 2026-11 | none | 14 of 14 |
| Pennsylvania | 67 counties | 2023-01 to 2026-11 | 1.009 | 9 of 45 |
| South Carolina | 46 counties | 2025-01 to 2026-10 | 1.000 | 0 of 21 |
| South Dakota | 66 counties | 2021-07 to 2026-10 | 1.001 | 0 of 63 |
| Tennessee | 95 counties | 2023-01 to 2026-10 | 1.000 | 10 of 45 |
| Texas | 256 units | 2023-01 to 2026-11 | 1.022 | 37 of 45 |
| Utah | 29 counties | 2023-01 to 2026-10 | 1.032 | 44 of 45 |
| Vermont | 15 units | 2023-04 to 2026-10 | 1.000 | 0 of 17 |
| Virginia | 132 counties and cities | 2023-01 to 2026-11 | 1.057 | 41 of 45 |
| Wisconsin | 80 units | 2023-01 to 2026-11 | 0.997 | 0 of 45 |

"Units" counts every unit with a row, including units with no county:
Florida's 68 are its 67 counties and an undocumented code that appears only
in its applications table, Ohio's 86 are 83 counties, two joint units
and a row of cases with no caseworker, Connecticut's 11 are its nine
planning regions and two rows with no region, and Massachusetts's 15 are its
14 counties and a row of the counts its report withholds statewide. "Persons against FNA" is the sum of
the state's units divided by FNA's figure for the state, so 1.030 means the
state's count is 3 percent above FNA's. The last column counts the months
compared on persons, which leaves out partial months and months FNA has not
published. Oregon's series starts in
August 2025, after the baseline, so it has no July 2025 ratio. Georgia
publishes no count of persons, so both of its figures are of households.

Several notes mention the federal funding lapse, the government shutdown of
October 1 to November 12, 2025, which delayed November's benefits in many
states. Every November 2025 row carries `shutdown_nov2025`.

**Alabama** matches FNA to the person in all 43 months, and on households
in 42. Its 68 units are the 67 counties and AESAP, the Alabama Elderly
Simplified Application Project, a row of cases the state's table assigns to
no county. That row held 27 percent of the state's households and 14
percent of its people in July 2025, so the counties alone are short of the
state in every month. In May 2026 the AESAP row fell by 21,627 households,
the 67 counties rose by 7,169, every one of them up, and the state's total
fell by 14,458, or 4.3 percent, the largest one-month fall in the series.
Some cases appear to have moved from AESAP into county rows, and twice as
many left the count altogether. The state's report explains neither and
the cause is unconfirmed. May 2026 carries `series_break` on the counties
and AESAP, and no change from July 2025 is printed for Alabama or its units
after April 2026. The total equals FNA's in May 2026 as in every month,
which shows that the two hold one count and nothing about why it fell. Its
dollars run 0.3 to 2 percent above FNA in 36 months. March 2023 is at 0.687
and carries `fns_benefits_diverge`, because the state's figure falls from
$217.8 million to $148.5 million in March and FNA's falls a month later.

**Arizona** publishes a monthly statistical bulletin that its site will not
serve to code, so each one is downloaded by hand. Its persons run above FNA
in every month, and its households in every month but March 2026, when
FNA's household figure jumps. The state is a steady 2 to 3 percent above on
persons and households to August 2025, then, after narrowing to under 2
percent in September and October 2025, above by more: 12 percent on persons by June 2026, 16 percent in July,
10 percent in August and 8 percent in September. Both series bottom in April
2026 and rise from there. The state's count is up 19.0 percent by November
2026 (435,196 to 518,035 persons) and FNA's 15.7 percent by September, its
latest month. From July 2025 to September 2026 the state's count falls 44.9
percent and FNA's 47.5 percent, so which series a study uses matters most here. The cause is
unconfirmed. In Gila County the bulletins of August 2024 and May 2026 print about 600 more
adults and 450 to 850 fewer children than the months either side, with the county's persons
level; the adults and children of those two months carry `unexplained_spike` (decided
2026-12-24).

**California** publishes participation in its CF 256 report, and
applications, denials, closures and renewals in its CF 296 and CF 18
reports. Its persons include people on the
state-only food program (CFAP), about 60,000 in July 2025, so they run about
1 percent above FNA, which counts federal participants only. Its households
and dollars include CFAP too, and every row of the three carries
`includes_state_funded`. The parser also gives the federal persons and
dollars separately, without the flag, but the federal persons are withheld
for some small counties. The CF 296's caseload counts (cases open, added and closed)
and its recertifications include CFAP cases and carry the flag as well; its
application counts do not say whether they do, and carry none. Ten of the
state's county rows are copies of other rows and are empty, flagged
`source_defect`, as is the state's own row of each month, which is built from
them. Tehama's June 2025 participation row is its July row with its benefit
dollars multiplied by 100, which put the state's June dollars about $205 million
high, Solano's April 2025 row is its April 2026 row, and Tulare's November 2025
row is its October row. April, June and November 2025 are therefore partial
months, not drawn and not compared with FNA; the other 57 counties keep their
counts for all three. Plumas's December 2020 row in the CF 296 is its December
2021 row. Twenty-two more county rows have a few items wrong, and
only those items are empty, in the county's row and the state's. Two print their
state-funded dollars with a zero too many (Tulare's July 2024 and Marin's October
2024) and one its dollars at about a tenth of their usual (Plumas's August 2024),
so the state's dollars for those months are not compared with FNA. Nineteen are
in the CF 296: the federal persons of Siskiyou (December 2022), Santa Barbara
(August 2025) and Yolo (February 2026), San Diego's cases brought forward (July
2023) and recertifications (May 2026), Madera's applications (January 2023), the denials of Tehama (October 2021),
Del Norte (September 2023), Siskiyou (May 2025) and Imperial (July 2026), which
are printed one line down, and those of nine rows between April 2022 and June
2025 that count some denials twice; `docs/sources/ca.md` lists them. The renewals report, the CF 18,
prints each month, by its instructions, the households whose semi-annual
report or recertification fell due four months earlier, with their outcomes
through the month printed. The panel dates those rows by the month the
reports fell due (decided 2026-12-04), so they run from March 2024 to May
2026 with all four months of outcomes counted; add four months to reach the
form's own month. In about half the counties, Los Angeles among them, the
form's rows run one month later than its rule, so their renewals rows are one
month after the due month and the state's row mixes two neighboring cohorts;
the panel keeps four months for every county (decided 2026-12-09), and the
state's note lists the counties. Its rows on applications and days to approve
keep the month printed, which in the same counties is a month after the month
they count. In the renewals
report Alpine's October 2025 row prints Amador's, and Sacramento's rows in the
March 2025 and March 2026 reports print Ventura's (the June 2025, November
2024 and November 2025 cohorts), and Merced's and Contra Costa's rows in five
reports print tens of times their usual counts, and Glenn's in September 2026
prints zeros. Madera's and Mariposa's rows in January 2026 and Fresno's in
January 2025 (the September 2025 and September 2024 cohorts) print rows of their
own from six months to three years earlier. Those counts are empty, flagged `source_defect`, as are the same
counts of the state's own row; the days to approve in four of the five
inflated rows are at their usual size and are kept. Other rows that repeat the same county's
row of another month are kept as printed, and the state's note lists them.

**Colorado** matches FNA to within 0.1 percent apart from November 2025, the
month of the federal funding lapse, when the county sum is 7 percent below on
persons and 12 percent below on households, and December 2025, 3 percent below
on households, where the two figures differ by exactly 10,000 and persons are equal.
Colorado revises a month after it first posts it: October 2026 rose from
551,941 persons to 569,614 between its files of early and late December 2026.
Two of Denver's counts of those not on cash assistance, persons in October
2026 and households in November, disagree with the sheet's own totals and are
empty, flagged `source_defect`; Denver's totals and the state's stand.

**Connecticut** publishes persons by town on the state's open-data portal,
with no county, no households and no dollars. The Census Bureau's county
equivalents for Connecticut are nine planning regions, so the panel sums the
169 towns to those nine, using the Census Bureau's own list of the towns in
each, and flags every region's row `derived`. The town figures are in the
archived file. SNAP is two codes there: the main one and the Transitional
Benefits Alternative (TBA), a federal option under which a household leaving
cash assistance keeps a frozen SNAP benefit for up to five months, 88 to 577
people a month. The panel adds them. The ruling is that TBA is added only if
it is beside the main count and not inside it (decided 2026-12-04), and the
state's documentation defines neither code. The evidence has two parts. The
Department's own statewide SNAP figure, from a second dataset archived beside
the town file, equals the two codes' printed counts plus what the withheld
counts hold, in every month, and `parse ct` checks that every time it runs.
And the Department's annual by-town datasets of people by program and by
code, read once and not archived, show that its program count counts each
person once rather than adding its codes. So if the monthly figure is counted
the same way, which nothing published confirms, no one is under both codes in
a month. The statewide figure is the state's own row. Recipients the state lists as out of state (355 in July 2025) are a unit
with no county, and so is its Unknown row, which has no figure in any month:
it prints 0 (a count under five) in 30 months and is absent in the other 17.
The sum runs 0.02 to 1.8 percent above FNA in every month; no month is
flagged. Adding TBA raised it by 0.02 to 0.15 percent; before, three months
of 2024 fell just below FNA. The state counts recipients "who received
benefits" in the month, and the cause of the difference is unconfirmed. The
state refreshes its newest three months each time it publishes, so the
latest months will change. Three months' first figures have been compared
with later ones, and all three rose, by 1.4 to 1.7 percent. The series starts in
January 2023 because the dataset does. The source prints a count under five
as 0. No town's main count has been, but 12 to 31 of its TBA counts are each
month; a region with such a count keeps the sum of the others and carries
`omits_withheld`, as Massachusetts's counties do. A 0 is read as one to four
people, not none: the file has a row only where someone received the code,
and where the statewide file has a program of one code, its figure exceeds
the printed counts by more than one for each 0 in every month.

**Florida** runs 0.1 to 1.5 percent above FNA on persons and households in
41 of its 45 months. The other four are below FNA. January 2023 is up to
1.2 percent below. November and December 2024, after Hurricanes Helene and
Milton, are 4.5 to 10 percent below and carry `disaster_period`. June 2026
is 3 to 5 percent below, on a figure FNA has not revised since it first
published it. FNA's benefit dollars dip for a month four times while
Florida's do not, and three months carry `fns_benefits_diverge`. Nine
counties' counts step up or down in October or November 2023 and stay at
the new level. Nothing from the state explains the change, and the rows carry
no flag. St. Lucie County's applications for February 2026 (7,564, between
3,021 and 2,669) carry `unexplained_spike` (decided 2026-12-24).

**Georgia** publishes households and benefit dollars and no count of
persons, the one state in the panel without one. They come from a Power BI
report that the Department of Human Services overwrites about once a
quarter, so each change is archived as a new copy of the whole series. The
panel has it from October 2019, where FNA's series starts. The state has no
page yet, because the page's figures are of persons; its rows are in the
downloads. Its households are below FNA's in 78 of 80 months, by a median
1.8 percent, and 33 months are off by over 2 percent, 16 of them in 2023 and
2024. Since January 2025 the state is 0.7 to 2.8 percent below. The report
does not say what its count includes and the cause is unconfirmed. Read side
by side from July 2025 to June 2026, the state's dollars are 0.988 to 1.007
of FNA's and its households 0.972 to 0.993; the households are the report's
column `CountOfCase_Ct`, which it does not describe. From July
2025 to June 2026 the state's households fall 8.5 percent and FNA's 7.8
percent. In October 2024, 51 counties report 61 to 75 percent more
households than the month before and fall back in November. All 51 are
among the 55 counties that the state's flyer for disaster SNAP after
Hurricane Helene names. FNA's total rises further that month, to 12.6
percent above the state's, the widest gap in the series, and the cause is
unconfirmed. October and November 2024 carry `disaster_period`, as
Florida's November and December 2024 do, and the flag asserts no cause.
April 2023 is missing from the
report and is null in every county. In November and December 2021, and
again in April and May 2024, every county prints the same dollars in both
months. The report's statewide dollars-per-household figure, which in 77
of the 80 months is the month's dollars over its households to the
rounding, fits November 2021 and May 2024 and misses December 2021 by $8.36
and April 2024 by $7.27, so the copies are taken to be December 2021 and
April 2024, on the reading that the
figure was computed from the dollars the agency meant to print. Their
dollars are null with `source_defect`; November 2021 and May 2024 keep
theirs.
Dollars are within 5 percent of FNA in 65 of the 78 months compared.

**Hawaii** reports by branch: the Oahu, Hawaii and Kauai branches are one
county each, and the Maui Branch covers Maui County and Kalawao County, which
has no row of its own, so the page draws the two as one area. Each state
fiscal year's summary is reposted as months are added, and every copy is
archived. Persons equal FNA's in 70 of the 81 months compared and households
in 69, and they are within 0.1 percent in all but four months for persons
and five for households. September 2023 is 5.0 percent below FNA on persons
and 3.4 percent on households. Hawaii's count rose that month in every
branch, and FNA's September figures are close to Hawaii's for October; no
cause is claimed. The Hawaii Branch's households for September 2021 look 270
low, probably two digits exchanged, and carry `doubtful_value`, as the
state's do. September 2026 is 3.8 percent below FNA's initial figures
on both, and 29 percent below on dollars (`fns_benefits_diverge`): FNA's
figures rise from August by 3 percent on persons and 40 percent on dollars,
while the state's fall by about 1 percent. Neither file says why.
From May 2020 to March 2023 two of the summaries' household categories are
nearly empty and the average household is about 4 percent smaller, which looks
like a change in how households were counted; no file says so. The count of
persons shows no such step, and FNA prints the same households. May and June
2021 and June 2026 are in none of the archived summaries and are null. Dollars run 0 to 2 percent above FNA's
in 62 of the 81 months compared; August 2021, 26 percent below, carries
`fns_benefits_diverge` too.

**Illinois** reports by office. Twenty-one offices serve one county, 32
serve several, and Cook County is one row. Its series breaks in July 2025,
when a row for the state's specialty offices first appears. From then on it matches FNA; before
it, it differs by up to 4 percent and the months carry
`before_series_break`.

**Indiana**'s persons, households and dollars are read from STATS Indiana, a
service of Indiana University that republishes the state agency's monthly
counts for all 92 counties. The agency's own reports, one PDF for each
county, print the same figure in every county-month this project has on file
(1,889), and the parser refuses if one ever differs. All 45 months compared
with FNA match within 0.5 percent. Benefit dollars run about 0.5 percent
above FNA's; April 2023, where FNA prints less than half the state's figure,
carries `fns_benefits_diverge`. Applications come from the county PDFs,
which the state overwrites each month, so they start in November 2023 and
18 of their 34 months are `partial_month`. Many are read from a later
report's prior-month or year-ago column, flagged `from_prior_month_column`
or `from_year_ago_column`.

**Iowa** publishes one table on the state's data hub and replaces the whole
of it each month, so each fetch that finds a change archives the whole series
again. Its count runs above FNA's in every month but one: persons 0.8 to 3.6
percent above and households 0.4 to 3.1, with persons more than 2 percent
above in 64 of 84 months. The table's description says the state has run its
report on the 17th of the month, not the 1st, since January 2017; the cause
of the difference is unconfirmed. The one month below is September 2020,
when FNA's figure is 25 percent above its own August and back down in
October while the state's rises 2 percent; that cause is unconfirmed too.
Dollars are within about 3 percent of FNA's apart from six months in which
FNA's figure moves for a month. In five the state's changes by less than 1
percent; in September 2020 it falls 4 percent while FNA's rises 23.
September 2020, May 2022 and June 2022 carry `fns_benefits_diverge`. Its
100 units are 99 counties and a row named DHS that has no county. The panel reads the table
from October 2019, where FNA's series begins; the archived file starts in
January 2011.

**Kansas** publishes one report per state fiscal year (July to June) and
adds each month to it, so the archive keeps each edition. It equals FNA
within 0.2 percent to December 2020. From January 2021 it runs up to 3.1
percent above FNA on persons and 2.3 percent on households, except in eight
months when it is 2 to 7 percent below. June 2023, May 2025 and July 2025
are single months, each back near FNA the next month; December 2024 to March
2025 are four months in a row; and August 2026 stands on FNA's first
figure, with September back within 2 percent.
In each of the three single months nearly every county of 1,000 or more
people fell into the month and rose again the next, while FNA's count of
people rose into June 2023 and July 2025 and fell 0.08 percent into May
2025, where the state's fell 3.0 percent; in July 2025 the state's count is 3.6 percent below FNA's. The
rows of all three months carry `unexplained_spike` (decided 2026-12-04), so
no change from July 2025 is printed for Kansas or its counties; the run of
four months and August 2026 carry no such flag. Persons are more than 2 percent from FNA in 20 of 76 months and
households in 14; the causes are unconfirmed. The report gives households,
adults, children and persons for the 105 counties and no dollars. Its files
for state fiscal years 2021 and 2024 stop early, so April to June 2021 and
February to June 2024 have no county counts. The panel reads the reports
from October 2019, where FNA's series begins.

**Louisiana** reports by parish (Louisiana's counties), with one
virtual office that has no parish. The program moved to the state's
Department of Health in October 2025, and the published series runs through
the move unchanged. It matches FNA to within 2 percent except November 2025
(the funding lapse) and March 2026. Its closures report is the one file
the Department of Health has published two ways for three months. Its file
of December 2025, like the old department's copies, and its file of July
2026, which the panel reads, head two of the same pages a month apart; the
July file's September 2025 figures are in no earlier copy, and the December
file's November 2025 figures are in no month of the July file. Closures
effective September to November 2025 keep the July file's values and carry
`effective_month_disputed` until the Department says which dating is right.
Two of its parish tables print figures on the wrong rows. February 2026's benefit
dollars and January 2026's SNAP applications are each one row down the alphabet,
from Plaquemines and from Ouachita. Nine parishes' applications are printed as zero, eight
of them in November 2024. Those cells are empty and flagged `source_defect`, as are November
2024's statewide applications, which leave the eight parishes out. The counts of people and
households in Cameron, East Feliciana and St. Helena Parishes look too low in every month, and carry
`doubtful_value`: the state reports more than $300 in benefits for each person counted there and less
than $220 in every other parish, and FNA's county file has the same dollars for far more people.

**Maine** changed what it publishes in December 2026. Until then a monthly
report gave counts by county and town. One workbook replaced it, which holds
every month from June 2024, is published about three months after the newest
of them, and restates the earlier ones. The panel reads the workbook for the
months it holds and the reports for January 2023 to May 2024. The two overlap
for 28 months. Statewide, the workbook's persons are 0.5 to 2.5 percent
higher, its households 0.1 percent lower to 1.9 percent higher, and its
dollars the same to within 0.2 percent. Some 780 households leave Cumberland,
Androscoggin, and York Counties in the workbook's first month, and most turn
up in the row that names no county, so households carry `series_break` in June
2024. For that month the workbook's persons are 0.6 percent above the
report's statewide and within 2 percent of them in every county, and they carry
no break (decided 2026-12-23). From May to June 2024 they rise 0.7 percent
statewide and at most 1.5 percent in any county but Sagadahoc, which rises 3.1. The count runs above FNA's in every month:
persons by 3.6 to 8.4 percent and households by 2.5 to 6.3 percent, so every
month carries `fns_gap`. The workbook says it counts everyone open on federal,
state, or transitional SNAP benefits, so its months carry
`includes_state_funded`. FNA does not count state-funded benefits, and how much
of the difference they explain is not published. The two agree on the direction
since the baseline: from July 2025 to September 2026 persons fall 13.0 percent
in the state's count and 13.7 percent in FNA's. Its 17 units are the 16
counties and a row that names no county: County Unknown in the reports, with
34 to 100 persons, and Other in the workbook, with 677 to 1,310, which also
holds people who live out of state. Dollars run about 4 percent
above FNA's in the median month and far above in a few. July 2023
(1.61 of FNA's figure) and June 2024 (1.67) carry `fns_benefits_diverge`,
and FNA's own figure dips in both. January 2024's dollars include
replacement benefits issued automatically that month, in all of 14
counties and in parts of Cumberland and York, so that month's rise differs from
county to county. maine.gov refuses the project's requests, so the files are
saved by hand.

**Maryland** publishes one report per state fiscal year (July to June) and
reissues the report for the year in progress each month, so the panel reads
every edition it has archived and keeps the newest copy of each month. Its
count equals FNA's to within four persons in 36 of 45 months. Three months
are off by more than 2 percent: July 2023 (3.4 percent above on persons),
August 2023 (3.3 percent below on persons and 2.3 above on households) and November 2025, the funding lapse (4.9
percent above on persons, 8.4 on households). The state's report says July
2023 was revised after it was first published; the cause of all three is
unconfirmed. The report calls its dollars net expenditures and does not
define the term for SNAP; they run within 1 percent of FNA in 32 of 45
months. In August and September 2023 Baltimore City's count of people
falls and most counties' rise while the city's cases hold steady, so persons
in every jurisdiction carry `doubtful_value` in those months. November 2025's dollars include $2.7 million of state funds, by the
report's footnote, and carry `state_funds_in_benefits`. One printed total,
participants in September 2023, is five under the sum of its rows and
carries `component_mismatch`.

**Massachusetts** publishes a workbook each month with SNAP cases and
clients by ZIP code, and the panel sums the ZIP-code rows to the county.
The report counts cases active at any point in the month, and its total is
its active and closed rows together. It leaves blank any count under 11 (under 12 from January to May
2023), which happens in every county in every month, so every county's sum leaves some rows out and carries
`omits_withheld`. The report prints the withheld counts for the state only,
in a text box headed Suppressed Counts, 0.17 to 0.27 percent of the
households summed and 0.08 to 0.14 percent of the persons. The panel carries
them as a unit with no county, `ma:suppressed`, which has no flag, so the
state's sum is the counties' and the withheld counts together, the total the
workbook's own Metadata sheet describes. Persons run 0.989 to 1.015 of FNA's
figure and households 0.987 to 1.012, apart from May 2025, when FNA's
households are about 3 percent above its own April and June and the month
carries `fns_gap`. The cause is unconfirmed. The report has no benefit
dollars. In every month the workbook lists Foxborough and Wrentham, two
Norfolk County towns, under Bristol County. The panel counts them in Norfolk
(decided 2026-12-24), so Norfolk's persons are 3.4 to 3.7 percent above the
workbook's own SNAP count for the county and Bristol's 1.9 to 2.2 percent below it, by
2,415 persons in July 2025. Both counties' rows carry `derived`, and the
state's sum is the same either way. No other town is listed under the wrong
county.

The panel takes the report's active and closed cases together, as the
report's own total does. The withheld counts are not split by status, so
the figures for active cases alone in this paragraph are sums of the
printed cells without them, while the ratios for the sum are of the state's
sum with them. Read against FNA, active cases alone are within 2
percent of FNA's figure in none of the 44 months to August 2026 (0.950 to 0.973 of its
households, May 2025 apart, and 0.946 to 0.975 of its persons), and active
plus closed in all of them but May 2025's households. Closed cases are 1.7
to 5.9 percent of the month's households, and the ratio of the sum to FNA
rises with that share. December 2025 has the most closed cases and the
highest ratio, 1.012 on households and 1.015 on persons. The report does
not say what a closed case is. FNA's count is above active cases alone in
every month and above active plus closed, with the withheld counts, in most
(41 of 45 months on households, 39 on persons), and why is unconfirmed.

**Michigan** publishes a monthly statistical book, the Green Book, and runs
below FNA in every month: persons 0.919 to 0.974 and households 0.925 to
0.989 of FNA's figure. Its table counts people "eligible to receive benefits
for the report month". The widest months are on FNA's side: FNA's Michigan
persons rose 4.0 percent in July 2024 and 3.4 percent in July 2025 and fell
back about 3 percent the month after, while the state's series is smooth, so
July 2025 is the widest month of all. Its 84 units are
83 counties and a row of cases not assigned to a county.

**Minnesota** counts state-funded food assistance, which FNA does not, so
every row carries `includes_state_funded`. Even so the series sits below
FNA: persons 0.964 to 0.984 and households 0.970 to 0.988 of FNA's figure
from January 2023 to March 2026, while dollars agree within 0.8 percent
from September 2023 on, apart from April and May 2024. The cause is unconfirmed. Two joint county agencies and three
tribal units have no single county. In 18 months between July 2023 and March
2026, cases move between Lincoln, Murray, Pipestone, Redwood and Rock
Counties while the area's total holds steady; the counties that move carry
`doubtful_value` through each of the four stretches.

**Mississippi** matches FNA to within 0.1 percent in every month.

**Missouri** matches FNA's persons exactly in 43 of 45 months. In the other
two, May and June 2024, FNA has the state's two figures in each other's
places. Its households are also one below FNA's in June, July, and August 2026.
The figures come from the state's monthly report through May 2026 and from the
dashboard that replaced it since; the two agree in the months both hold, but
for corrections of one and a few applications decided that the dashboard
counts in other counties. The state's count of expedited applications falls by
more than a third in November 2024 with no reason published, and breaks there. The
116 units are 114 counties, the city of St. Louis and a row of cases with no
county. Jefferson County's count rises from 16,472 persons in May 2025 to
42,863 in September, is 25,697 in November and 22,310 a year later, and no
other county falls to match. The state gives no reason, and the rows carry no
flag.

**Montana** publishes an interactive dashboard and no files, so each fetch
archives the whole exchange of data between the dashboard and a browser. Its statewide row equals FNA's figure in
78 of the 84 months FNA publishes, on persons. The exceptions are
one-month drops on FNA's side in August, September and December 2020 (the
state 26 percent above in August) and March 2021, and two months within
0.15 percent, September 2022 and March 2026. Its 56 counties sum 0.06 to 0.44 percent below
its own statewide row in every month, so each statewide row carries
`component_mismatch`. The dashboard shows any count below 5 as 5, so a
printed 5 is read as withheld and flagged `suppressed`; none so far.

**New Jersey** runs 2 to 8 percent above FNA from January to April 2023 and
in July 2023 and June 2024, and within 2 percent in most other months; from
mid-2024 it is mostly below FNA, by up to 3.2 percent (May 2026). The cause is unconfirmed.
Eight counties fall by about 4 to 6 percent in July 2025, are back in August
(four of them dip in a few other months too), and carry `unexplained_spike`, so no change from July 2025 is printed for them or for
the state. In May 2026 adults fall while households and children rise, and
adults and persons carry `doubtful_value` everywhere but Cape May County.

**New York** publishes its caseload on the state's open-data portal by
social services district: the 57 counties outside New York City, and the
city as one district. Persons and households equal FNA's figures in every
month FNA publishes. Dollars run about 1 percent above FNA's and by more
than 2 percent in 25 months, almost all from 2021 to early 2024.
`docs/notes/ny-benefits-gap.md` traces the difference month by month; from
July 2023 New York's own report to FNA agrees with OTDA and FNA's monthly
figure is lower.

**North Carolina** matches FNA to within about 1 percent apart from October
2024 and, on persons, August 2026. FNA's first figure for August 2026 is
1.5 percent above the state's: it rises by about 20,000 persons from July
while the state's count and both household counts fall.

**Ohio** counts "Active Members" in the month benefits were issued. Its
persons run 2.8 to 5.9 percent below FNA's in every month but October and
November 2025, and every month FNA has published carries `fns_gap`. The
funding lapse held back the benefits Ohio would have issued in October 2025
until November. October's report counts 0.095 of FNA's persons, and its rows
carry `issuance_delayed`; November's counts 1.042. Ohio prints benefit
dollars only on its statewide row, which the build compares with FNA's.
October 2025's dollars are 0.088 of FNA's and November's are 1.857, and
both months carry `fns_benefits_diverge`; together they are 0.978 of FNA's
two months. From January 2025 to September 2026 the other months run from
0.962 (December 2025) to 1.025. Three of its reports are wrong in print.
February 2026's No Caseworker Assigned row includes Ottawa County's figures, which
Ottawa's own row prints too, so it is empty and flagged `source_defect`.
July 2026's SNAP table repeats May 2026's statewide row, so that row is
empty and flagged `source_defect`. August 2026's footers say "July 2026"
under an August title, and its values are August's. From September 2026
the report prints Defiance and Paulding as two rows where it printed one
combined unit. The panel keeps the combined unit,
adding the two rows together, and flags those months `derived`.

**Oregon** publishes a dashboard from August 2025. Its persons run 5 to 7
percent below FNA while its households are within 1.5 percent and its dollars
within about 1 percent. The cause is
unconfirmed; Oregon counts "everyone included on a SNAP case during the
month, counted once".

**Pennsylvania** publishes persons and dollars on the state's open-data
portal, and no households. Persons run 0.3 to 2.2 percent above FNA; the
nine months to January 2024 carry `fns_gap`, and every month since is
within 1.9 percent. The dataset calls its count persons enrolled and its column persons
"deemed eligible"; why it runs above FNA is not known. January
2024's dollars in the open data are less than half the state's own workbook
and FNA's figure, so they are empty and flagged `source_defect`.

**South Carolina** matches FNA to the person from April 2025 and within
0.03 percent before. Its county sum equals its own statewide row in every
month. Each report also prints fiscal-year-to-date averages, which are
wrong in some months; they are carried as printed and never compared.

**South Dakota** publishes a dashboard that serves its whole series as one
live version, and the panel reads it. It runs 0.1 to 0.4 percent above FNA
in every month but one. The state's earlier PDF reports equal FNA's figure
in nearly every month; the dashboard's count is slightly higher
statewide and differs by county in both directions, for a reason the state
does not document. The PDFs' adults and
children are carried for their months, flagged `pdf_series`.

**Tennessee** diverges from FNA in episodes, by up to 10 percent in
persons: June and July 2023, November 2024 to February 2025, and October
2025, all above FNA; from March to October 2024 it runs 1.5 to 2.8 percent
below. June 2023's excess is in the state's own report, where twenty
counties' counts or dollars jump by 40 to 61 percent for that month alone.
Their rows carry `unexplained_spike` (decided 2026-12-22). Sumner County's
households for February 2023 are about 900 low by the state's own total
against FNA's, and carry `doubtful_value`, as the state's do. In March 2025
the state's persons and households each fall 7.4 percent while benefit
dollars do not move, so dollars a person step from $191 to $207 and stay
there. Every one of the 95 counties falls, by 3.2 to 11.6 percent on persons
and 4.5 to 9.5 on households. The report gives no reason. March 2025 carries `series_break` on the
two counts, and their months before it carry `before_series_break` (decided
2026-12-24). From March to September 2025 the state's persons are within 0.01 percent
of FNA's (688,670 against 688,650 in March), after running 6.3 to 8.0 percent
above it from November 2024, the month FNA's own count of the state fell 9.1
percent. They are 4.3 percent above FNA's again in October 2025, and 0.6 to
0.8 percent below in January, March, and April 2026.

**Texas** counts cases (the panel's households) and people eligible at the
end of the month, flagged
`month_end_count`, and runs 0.5 to 4.8 percent above FNA on persons and
households in every month but July 2023, and 2 to 4 percent above in most months.
In July 2023 it is 12 percent above, because 35 of FNA's county figures are cut
short and its state total with them.
Its dollars run 1 to 4 percent below FNA's in most months, and ten months of
2023 and 2024 are flagged `fns_benefits_diverge`; the cause is unconfirmed. The months to August 2025 come
from the state's workbooks, in the Wayback Machine, and the months from
September 2025 from its dashboard, most of them exported by hand. Nothing
shows the count changing with the source: no county's count jumps between August and September, and the ratio to FNA
runs straight through (1.023 in August 2025, 1.028 in September). The two
sources share no published month, so this rests on that continuity. The call centers
and the state office have no county.

**Utah** publishes one Tableau workbook that holds every month since July
2012 and replaces it each month, so the panel archives each copy it fetches.
Its persons run 1.96 to 4.10 percent above FNA in every month, and its
households are below FNA in 41 of 45 months, within 2 percent in 38. The
state does not say what its cases and individuals count, and the cause is
unconfirmed. Seven months are off by more than 2 percent on households; in
five of them (March, April and October 2023, February and October 2024)
FNA's figure sits 3 to 5 percent from the month before or the month after
while the state's moves 1.31 percent or less. The workbook prints children and no adults,
so adults are persons less children, flagged `derived`, and it gives no age
for a child. It prints no benefit dollars. The counties sum to the state's
own row in every month except persons in April 2025, where the row is 20
short.

**Vermont** publishes one page a month at one address and replaces it,
keeping only its last ten versions, so the panel holds the 18 months in
the copies fetched on December 4, 2026: the versions from December 2025, the live
file for October 2026, and seven Wayback Machine captures from April 2023
to September 2025, July 2025 among them. The other 25 of the 43 months from
April 2023 to October 2026 are in no archived copy and are empty, flagged
`not_reported`. Persons equal FNA's in all 17 months compared, and
households are 3 to 11 above FNA's in each. Dollars run from 0.4 percent
below FNA's to 1.8 percent above, but for September 2026, 2.5 percent below
its initial figure. A row the report calls UNKNOWN COUNTY,
65 to 113 households, has no county. The report counts people under 18 as
children.

**Virginia** runs 5 to 10 percent above FNA on persons and households in
every month to May 2026 but November 2025 and January 2026. FNA has printed
that January three ways: 715,674 persons and 373,508 households in the two
files archived in October 2026, December 2025's 721,486 and 376,387 in the file
archived on December 3, and 780,193 and 419,608 in the one archived on
December 22, which the panel reads. Against the last the state is 0.4
percent below on persons and 4.2 percent below on households. FNA's figures for June and July
2026 equal the state's to within 0.2 percent. Both are still FNA's first
figures: June's has not changed since FNA published it as preliminary,
though it no longer carries that mark. Whether FNA will revise them down is not
known. May 2026 was already 6 percent below the state's when it was FNA's
preliminary month, and FNA's first figures for August and September 2026
are 2 percent below the state's. The
cause is unconfirmed. Virginia's August 2026 workbook prints issuance at
about three times the months beside it in every locality ($356.3 million
statewide, against $122.7 million in July and $119.6 million in September)
while its persons and households are ordinary, and FNA has $120.5 million.
That month's dollars are empty and flagged `source_defect`. Its units are its counties and independent cities,
which are county-level areas of their own; Salem city is inside Roanoke
County's row.

**Wisconsin** matches FNA to within 2 percent in every month. August 2026
is a one-month jump in every measure that the state does not explain, and
its rows carry `unexplained_spike`. FNA's first figures for August 2026
jump too, and stay within 1 percent of the state's. Its eight tribal units other than
Menominee, whose reservation is a county of its own, have no county.

## Against earlier work

The closest earlier work found so far is Kelsey Pukelis's county-month file
(`pukelis2025` in `docs/literature.md`), which covers 31 states, mostly to
mid-2024. Its overlap with this panel is an independent reading of many of
the same state publications. The two share 24 states; 23 of them share
counts of persons or households, and in 17 every one of those counts is
identical, so her figures there are the states' published figures. All 24 of
Maryland's jurisdictions differ in June 2024, her file's last month for the
state; 37 of Iowa's 99 counties differ by less than 2 percent in January
2020, and its benefit dollars in four later months as well; and California's
application counts other than denials differ in 17 of the 44 months
compared. None of these is explained yet. In five states the data shows the
cause: the panel reads South Dakota's dashboard, whose counts differ slightly
from the state's PDFs, and her file the PDFs; her California denials
include withdrawn applications. In Illinois and Minnesota the cause
is a difference in how a few offices or a tribal agency map to counties.
In Massachusetts her file follows the workbook's county column, which lists
two Norfolk County towns under Bristol County, and the panel counts them in
Norfolk; the two counties taken together are equal in every month
(`docs/validation/pukelis-comparison.md`). This panel differs from hers in
three ways: it checks every state against FNA, it ties every value to an
archived file, and it covers the months since July 2025.

For those months the nearest published file found so far is Alan Berube's at
Brookings (`berube2026` in `docs/literature.md`), which has persons by county for
36 states and the District of Columbia from July 2025 to September 2026, less a
month to three in six of the states and in the District. Four of its states and
the District are not in this panel: Idaho, Kentucky, North Dakota and Wyoming.
Three of this panel's are not in it: Georgia, Illinois and Vermont. This panel
also carries households and benefit dollars where a state publishes them, and
the months before July 2025.

## Limits

The counts are each state's own, and their definitions differ, so a level
in one state is not comparable with a level in another. Changes within a
state are. The 35 states held 89 percent of the nation's participants
in July 2025, by FNA's count for the 50 states and the District of
Columbia. They are the states whose county counts the
panel reads, and they are neither a random nor a representative sample.
Other states publish figures below the state that the panel does not yet
read. Kentucky publishes monthly county counts, Idaho its latest
month's county counts, which it overwrites, and Oklahoma a yearly workbook
that keeps each month's county counts; the project archives all three with
no parser yet. New Mexico publishes monthly counts by office. Nine states
and the District of Columbia publish figures below the state once a year or
less, six of them by county (`docs/snap_county_data_inventory.csv`).
The months nearest the present will change as FNA revises them.
