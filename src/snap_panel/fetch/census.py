"""Census Bureau files: county codes for the crosswalk, county population estimates for rates,
county boundaries for the site's maps, Connecticut's towns by planning region."""

from __future__ import annotations

from snap_panel.fetch.archive import archive

COUNTY_CODES_SOURCE_ID = "census_county_codes"
COUNTY_CODES_URL = "https://www2.census.gov/geo/docs/reference/codes2020/national_county2020.txt"


def fetch_county_codes(**kwargs):
    return archive(COUNTY_CODES_SOURCE_ID, COUNTY_CODES_URL, **kwargs)


# Population Estimates Program county files. Vintage 2025 (released March 2026
# for totals, June 2026 for age and sex) is the newest; it covers July 2020 to
# July 2025 on the 2020 census base. The 2010-2020 intercensal age-sex file
# covers 2019. Each data file is archived with its file-layout PDF.
POPEST_SOURCE_ID = "census_popest_county"
_POPEST = "https://www2.census.gov/programs-surveys/popest"
POPEST_URLS = (
    f"{_POPEST}/datasets/2020-2025/counties/totals/co-est2025-alldata.csv",
    f"{_POPEST}/technical-documentation/file-layouts/2020-2025/CO-EST2025-ALLDATA.pdf",
    f"{_POPEST}/datasets/2020-2025/counties/asrh/cc-est2025-agesex-all.csv",
    f"{_POPEST}/technical-documentation/file-layouts/2020-2025/CC-EST2025-AGESEX.pdf",
    f"{_POPEST}/datasets/2010-2020/intercensal/county/asrh/cc-est2020int-agesex-all.csv",
    f"{_POPEST}/technical-documentation/file-layouts/2010-2020/intercensal/county/CC-EST2020INT-AGESEX.pdf",
)


def fetch_popest(**kwargs):
    return [archive(POPEST_SOURCE_ID, url, **kwargs) for url in POPEST_URLS]


# The same program's cities, towns and townships, with each one's people by county: the file
# that says which counties a city is in (crosswalk/cities.py, for the home page's finder).
CITY_SOURCE_ID = "census_popest_city"
CITY_URLS = (
    f"{_POPEST}/datasets/2020-2025/cities/totals/sub-est2025.csv",
    f"{_POPEST}/technical-documentation/file-layouts/2020-2025/SUB-EST2025.pdf",
)


def fetch_cities(**kwargs):
    return [archive(CITY_SOURCE_ID, url, **kwargs) for url in CITY_URLS]


# Cartographic boundary file, counties, vintage 2025 at 1:500,000: the
# generalized outlines Census publishes for small-scale maps, which is what a
# within-state map needs. One zipped shapefile for the whole country.
CB_COUNTY_SOURCE_ID = "census_cb_county"
CB_COUNTY_URL = "https://www2.census.gov/geo/tiger/GENZ2025/shp/cb_2025_us_county_500k.zip"


def fetch_cb_county(**kwargs):
    return archive(CB_COUNTY_SOURCE_ID, CB_COUNTY_URL, **kwargs)


# Connecticut's county subdivisions (its 169 towns) by old county and new
# county equivalent, the planning region: the file Census published for the
# change of Connecticut's county-level geography (directory ct_change,
# last-modified 2023-09-11, 22,091 bytes). crosswalk/ct.py reads it; the town
# figures Connecticut publishes are summed to the regions with it.
CT_COUSUB_SOURCE_ID = "census_ct_cousub_crosswalk"
CT_COUSUB_URL = "https://www2.census.gov/geo/docs/reference/ct_change/ct_cou_to_cousub_crosswalk.txt"


def fetch_ct_cousub(**kwargs):
    return archive(CT_COUSUB_SOURCE_ID, CT_COUSUB_URL, **kwargs)
