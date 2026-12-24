"""Illinois IDHS servicing offices -> counties.

IDHS reports SNAP by servicing office (Family Community Resource Center, FCRC):
53 numbered downstate offices, one COOK COUNTY row for all of Cook, and from
July 2025 a SPECIALTY OFFICES row with no county. Units are keyed on the
three-digit office number.

Most downstate offices serve more than one county. Each office's counties were
assembled from three sources and agree in all of them:

- the office's own name ("Adams County FCRC", "Peoria Woodford County FCRC");
- the "Office Consolidated With" table on every month page (CONSOLIDATED):
  31 closed county offices and the office that took their cases;
- the IDHS office locator (www.dhs.state.il.us/page.aspx?module=12), which
  names the FCRC serving each county. `fetch il --offices` archives its page
  for every county, and `check_against_locator` compares them with OFFICES.
  Nineteen counties are in neither of the first two (Calhoun, Clark,
  Cumberland, ...) and are taken from the locator alone.

An office serving exactly one county gets that county's FIPS. An office
serving several gets county_fips None, its members listed. Two counties have
two offices each, and both offices keep their own unit: Kane (Aurora 053, which
also serves Kendall, and Elgin 114) and Madison (Granite City 065, and East
Alton 115, which also serves Bond). So Elgin and Granite City carry the FIPS of
a county they share, and a county total for Kane or Madison is not any one
unit's figure.

The locator is the map as of the fetch (October 2026) and the panel starts in
January 2023. The month pages show the same 53 offices and the same
consolidation table in every month from January 2023, so no office closed in
the window; a county moved between surviving offices would not show on them.
docs/sources/il.md records the check for one, which found none.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from html import unescape
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state

STATE_FIPS = "17"
COOK_FIPS = "17031"
N_COUNTIES = 102


@dataclass(frozen=True)
class Office:
    number: str  # three digits, as printed
    names: tuple[str, ...]  # names IDHS has printed for it on the month pages; the first is the reference
    locator_name: str  # the office as the locator titles it, after "IDHS Family Community Resource Center in "
    counties: tuple[str, ...]  # Census 2020 county names without " County"
    county_fips: str | None  # set when the office serves one county
    member_county_fips: tuple[str, ...]


def _office(number: str, names: tuple[str, ...], locator_name: str, counties: dict[str, str]) -> Office:
    """counties: Census name -> five-digit FIPS, in the order listed."""
    fips = tuple(counties.values())
    return Office(number, names, locator_name, tuple(counties), fips[0] if len(fips) == 1 else None, fips)


# fmt: off
OFFICES: dict[str, Office] = {o.number: o for o in [
    _office("010", ("Adams County FCRC", "Adams"), "Adams County", {"Adams": "17001", "Hancock": "17067", "Pike": "17149"}),
    _office("015", ("Bureau County FCRC", "Bureau"), "Bureau County", {"Bureau": "17011", "Marshall": "17123", "Putnam": "17155"}),
    _office("018", ("Cass County FCRC", "Cass"), "Cass County", {"Cass": "17017", "Brown": "17009", "Schuyler": "17169"}),
    _office("019", ("Champaign County FCRC", "Champaign"), "Champaign County", {"Champaign": "17019", "Ford": "17053"}),
    _office("020", ("Christian County FCRC", "Christian"), "Christian County", {"Christian": "17021"}),
    _office("024", ("Mid Illinois FCRC", "Mid Illinois"), "Mid-Illinois", {"Coles": "17029", "Clark": "17023", "Cumberland": "17035", "Douglas": "17041", "Edgar": "17045", "Effingham": "17049", "Moultrie": "17139", "Piatt": "17147", "Shelby": "17173"}),
    _office("025", ("Crawford County FCRC", "Crawford"), "Crawford County", {"Crawford": "17033", "Jasper": "17079"}),
    _office("027", ("DeKalb County FCRC", "DeKalb"), "DeKalb County", {"DeKalb": "17037"}),
    _office("030", ("DuPage County FCRC", "DuPage"), "DuPage County", {"DuPage": "17043"}),
    _office("036", ("Franklin County FCRC", "Franklin"), "Franklin County", {"Franklin": "17055", "Hamilton": "17065"}),
    _office("037", ("Fulton County FCRC", "Fulton"), "Fulton County", {"Fulton": "17057"}),
    _office("045", ("Henry County FCRC", "Henry"), "Henry County", {"Henry": "17073", "Stark": "17175"}),
    _office("047", ("Jackson County FCRC", "Jackson"), "Jackson County", {"Jackson": "17077", "Perry": "17145"}),
    _office("049", ("Jefferson County FCRC", "Jefferson"), "Jefferson County", {"Jefferson": "17081", "Washington": "17189", "Wayne": "17191"}),
    _office("050", ("Jersey County FCRC", "Jersey"), "Jersey County", {"Jersey": "17083", "Calhoun": "17013", "Greene": "17061"}),
    _office("053", ("Kane County Aurora FCRC", "Kane-Aurora"), "Kane County/Aurora", {"Kane": "17089", "Kendall": "17093"}),
    _office("054", ("Kankakee County FCRC", "Kankakee"), "Kankakee County", {"Kankakee": "17091", "Iroquois": "17075"}),
    _office("056", ("Knox County FCRC", "Knox"), "Knox County", {"Knox": "17095"}),
    _office("057", ("Lake County FCRC", "Lake"), "Lake County", {"Lake": "17097"}),
    _office("058", ("LaSalle County FCRC", "LaSalle"), "LaSalle County", {"LaSalle": "17099", "Grundy": "17063"}),
    _office("062", ("Logan County FCRC", "Logan"), "Logan County", {"Logan": "17107", "De Witt": "17039", "Menard": "17129"}),
    _office("063", ("Macon County FCRC", "Macon"), "Macon County", {"Macon": "17115"}),
    _office("064", ("Macoupin County FCRC", "Macoupin"), "Macoupin County", {"Macoupin": "17117"}),
    _office("065", ("Madison County Granite City FCRC", "Madison-Granite City"), "Madison County/Granite City", {"Madison": "17119"}),
    _office("066", ("Marion County FCRC", "Marion"), "Marion County", {"Marion": "17121", "Clinton": "17027", "Fayette": "17051"}),
    _office("068", ("Mason County FCRC", "Mason"), "Mason County", {"Mason": "17125"}),
    _office("069", ("Massac County FCRC", "Massac"), "Massac County", {"Massac": "17127", "Hardin": "17069", "Pope": "17151"}),
    _office("070", ("McDonough County FCRC", "McDonough"), "McDonough County", {"McDonough": "17109"}),
    _office("071", ("McHenry County FCRC", "McHenry"), "McHenry County", {"McHenry": "17111"}),
    _office("072", ("McLean County FCRC", "McLean"), "McLean County", {"McLean": "17113", "Livingston": "17105"}),
    _office("076", ("Montgomery County FCRC", "Montgomery"), "Montgomery County", {"Montgomery": "17135"}),
    _office("077", ("Morgan County FCRC", "Morgan"), "Morgan County", {"Morgan": "17137", "Scott": "17171"}),
    _office("079", ("Ogle County FCRC", "Ogle"), "Ogle County", {"Ogle": "17141", "Lee": "17103"}),
    _office("080", ("Peoria Woodford County FCRC", "Peoria"), "Peoria County", {"Peoria": "17143", "Woodford": "17203"}),
    _office("085", ("Pulaski County FCRC", "Pulaski"), "Pulaski County", {"Pulaski": "17153", "Alexander": "17003"}),
    _office("087", ("Randolph County FCRC", "Randolph"), "Randolph County", {"Randolph": "17157", "Monroe": "17133"}),
    _office("088", ("Richland County FCRC", "Richland"), "Richland County", {"Richland": "17159", "Clay": "17025", "Lawrence": "17101"}),
    _office("089", ("Rock Island County FCRC", "Rock Island"), "Rock Island County", {"Rock Island": "17161"}),
    _office("090", ("Saline County FCRC", "Saline"), "Saline County", {"Saline": "17165", "Gallatin": "17059"}),
    _office("091", ("Sangamon County FCRC", "Sangamon"), "Sangamon County", {"Sangamon": "17167"}),
    _office("097", ("Stephenson County FCRC", "Stephenson"), "Stephenson County", {"Stephenson": "17177", "Jo Daviess": "17085"}),
    _office("098", ("Tazewell County FCRC", "Tazewell"), "Tazewell County", {"Tazewell": "17179"}),
    _office("099", ("Union County FCRC", "Union"), "Union County", {"Union": "17181", "Johnson": "17087"}),
    _office("100", ("Vermilion County FCRC", "Vermilion"), "Vermilion County", {"Vermilion": "17183"}),
    _office("101", ("Wabash County FCRC", "Wabash"), "Wabash County", {"Wabash": "17185", "Edwards": "17047", "White": "17193"}),
    _office("102", ("Warren County FCRC", "Warren"), "Warren County", {"Warren": "17187", "Henderson": "17071", "Mercer": "17131"}),
    _office("106", ("Whiteside County FCRC", "Whiteside"), "Whiteside County", {"Whiteside": "17195", "Carroll": "17015"}),
    _office("107", ("Will County FCRC", "Will"), "Will County", {"Will": "17197"}),
    _office("108", ("Williamson County FCRC", "Williamson"), "Williamson County", {"Williamson": "17199"}),
    _office("109", ("Winnebago County FCRC", "Winnebago"), "Winnebago County", {"Winnebago": "17201", "Boone": "17007"}),
    _office("111", ("St. Clair County FCRC", "St. Clair - E. St. Louis"), "St Clair/East St Louis", {"St. Clair": "17163"}),
    _office("114", ("Kane County Elgin FCRC", "Kane - Elgin"), "Kane County/Elgin", {"Kane": "17089"}),
    _office("115", ("Madison County East Alton FCRC", "Madison - E. Alton"), "Madison County/East Alton", {"Madison": "17119", "Bond": "17005"}),
]}

# The month pages' "Office Consolidated With" table: closed office number ->
# (county as printed, the surviving office that took its cases). The table
# names Douglas as Moultrie's office; Douglas (029) is itself merged into Mid
# Illinois (024). Coles keeps 024, the number Mid Illinois now reports under.
CONSOLIDATED: dict[str, tuple[str, str]] = {
    "011": ("Alexander", "085"), "012": ("Bond", "115"), "013": ("Boone", "109"), "014": ("Brown", "018"),
    "017": ("Carroll", "106"), "022": ("Clay", "088"), "023": ("Clinton", "066"), "024": ("Coles", "024"),
    "029": ("Douglas", "024"), "031": ("Edgar", "024"), "033": ("Effingham", "024"), "034": ("Fayette", "066"),
    "035": ("Ford", "019"), "039": ("Greene", "050"), "041": ("Hamilton", "036"), "042": ("Hancock", "010"),
    "044": ("Henderson", "102"), "046": ("Iroquois", "054"), "051": ("JoDaviess", "097"), "055": ("Kendall", "053"),
    "059": ("Lawrence", "088"), "061": ("Livingston", "072"), "067": ("Marshall", "015"), "074": ("Mercer", "102"),
    "078": ("Moultrie", "024"), "081": ("Perry", "047"), "083": ("Pike", "010"), "084": ("Pope", "069"),
    "092": ("Schuyler", "018"), "094": ("Shelby", "024"), "105": ("White", "101"),
}

# Counties where the locator names another office than OFFICES does: county ->
# the office numbers the locator gives. The month pages' consolidation table
# sends Pope (084) to Massac; the locator lists Saline for Pope. OFFICES
# follows the table, which IDHS prints beside the counts; Pope is one of
# several counties in either office, so no unit's county_fips depends on it.
LOCATOR_DISAGREES: dict[str, tuple[str, ...]] = {"Pope": ("090",)}
# fmt: on


class CrosswalkError(ValueError):
    pass


def check_crosswalk(county_codes_path: Path | None = None) -> None:
    """Every FIPS is the Census code for its county name, every Illinois county is
    served by Cook or some office, and the consolidation table agrees with OFFICES."""
    census = {name: c.county_fips for name, c in counties_for_state(STATE_FIPS, county_codes_path).items()}
    if len(census) != N_COUNTIES:
        raise CrosswalkError(f"Census lists {len(census)} Illinois counties, expected {N_COUNTIES}")
    covered = {"Cook"}
    for o in OFFICES.values():
        for name, fips in zip(o.counties, o.member_county_fips):
            if census.get(name) != fips:
                raise CrosswalkError(f"office {o.number}: {name} is {census.get(name)} in Census 2020, not {fips}")
            covered.add(name)
    if census["Cook"] != COOK_FIPS:
        raise CrosswalkError(f"Cook is {census['Cook']} in Census 2020")
    if set(census) != covered:
        raise CrosswalkError(f"counties served by no office: {sorted(set(census) - covered)}; not counties: {sorted(covered - set(census))}")
    for number, (county, office) in CONSOLIDATED.items():
        served = [n.replace(" ", "") for n in OFFICES[office].counties]
        if county.replace(" ", "") not in served:
            raise CrosswalkError(f"consolidated office {number} {county} -> {office}, which does not list {county}")


_LOCATOR_HEADING = re.compile(r"<h2>IDHS Offices and Service Providers for (.+?) County\s*</h2>")
_LOCATOR_ITEM = re.compile(r'<li>\s*<h3>(.*?)</h3>\s*<span class="OfficeType">(.*?)</span>', re.S)
# Montgomery County's entry drops the "IDHS " prefix.
_FCRC_TITLE = re.compile(r"(?:IDHS )?Family Community Resource Center in (.+)")


def locator_offices(page_html: str) -> tuple[str, list[str]]:
    """(county as the locator spells it, FCRC names listed for it).

    Only entries titled "[IDHS ]Family Community Resource Center in <name>" count;
    the statewide Long Term Care / Medical Field Operations entries are dropped."""
    m = _LOCATOR_HEADING.search(page_html)
    if not m:
        raise CrosswalkError("not an office locator county page")
    names = []
    for title, kind in _LOCATOR_ITEM.findall(page_html):
        title = " ".join(unescape(title).split())
        if unescape(kind) == "Family Community Resource Center" and (t := _FCRC_TITLE.fullmatch(title)):
            names.append(t.group(1))
    return unescape(m.group(1)), names


def _plain(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower())


def check_against_locator(pages: list[str]) -> dict[str, list[str]]:
    """Compare locator county pages with OFFICES; returns county -> office numbers.

    A county's FCRCs must be exactly the offices that list it, except where
    LOCATOR_DISAGREES says otherwise; "- Temporarily Remote" suffixes are
    ignored. Cook's page lists its own eighteen offices plus the DuPage, Elgin,
    Lake, McHenry and Will offices, and is checked only for including Cook
    offices, because the month pages report Cook as one row."""
    by_locator = {_plain(o.locator_name): o.number for o in OFFICES.values()}
    out: dict[str, list[str]] = {}
    for page in pages:
        county, names = locator_offices(page)
        if _plain(county) == "cook":
            if not any(n.startswith("Cook County - ") for n in names):
                raise CrosswalkError("locator lists no Cook County office for Cook")
            out[county] = ["cook"]
            continue
        numbers = []
        for n in names:
            key = _plain(n.split(" - ")[0].split("- Temporarily")[0])
            if key not in by_locator:
                raise CrosswalkError(f"locator office {n!r} for {county} is not in OFFICES")
            numbers.append(by_locator[key])
        expected = sorted(o.number for o in OFFICES.values() if _plain(county) in {_plain(c) for c in o.counties})
        expected = sorted(LOCATOR_DISAGREES.get(county, expected))
        if sorted(numbers) != expected:
            raise CrosswalkError(f"locator serves {county} from {sorted(numbers)}, crosswalk says {expected}")
        out[county] = sorted(numbers)
    return out
