"""Which rows of FNA's county file (FNS-388A, parse/fns_county_biannual.py) are a panel row that
is no single county, or whose county's code covers more or less than it does.

A row with a county of its own needs no entry: it is FNA's rows on that county. Nor does a row of
several counties that FNA lists one by one (Ohio's South Central), which is their sum. The codes
below are the file's own project areas; site/fna_county.py stops the build at one the file's
newest month does not have.

Illinois's rows are offices, each a project area of FNA's under the name the state's file prints,
so an office is never compared by its county: Kane County has two. Cook County's row is the sum
of its district offices, less FNA's *COOK - SPECIAL UNITS*, which the state counts in its
Specialty Offices row. On July 2025 every one of the 54 equals FNA's figure
(tests/test_fna_county.py).
"""

from __future__ import annotations

UNIT_ROWS: dict[str, tuple[str, ...]] = {
    "il:cook": ("1703106", "1703109", "1703110", "1703111", "1703112", "1703113", "1703115", "1703118", "1703120", "1703121",
                "1703125", "1703128", "1703130", "1703132", "1703133", "1703136"),
    "il:010": ("1700101",), "il:015": ("1701101",), "il:018": ("1701701",), "il:019": ("1701901",), "il:020": ("1702101",),
    "il:024": ("1702901",), "il:025": ("1703301",), "il:027": ("1703701",), "il:030": ("1704301",), "il:036": ("1705501",),
    "il:037": ("1705701",), "il:045": ("1707301",), "il:047": ("1707701",), "il:049": ("1708101",), "il:050": ("1708301",),
    "il:053": ("1708902",), "il:054": ("1709101",), "il:056": ("1709501",), "il:057": ("1709701",), "il:058": ("1709901",),
    "il:062": ("1710701",), "il:063": ("1711501",), "il:064": ("1711701",), "il:065": ("1711902",), "il:066": ("1712101",),
    "il:068": ("1712501",), "il:069": ("1712701",), "il:070": ("1710901",), "il:071": ("1711101",), "il:072": ("1711301",),
    "il:076": ("1713501",), "il:077": ("1713701",), "il:079": ("1714101",), "il:080": ("1714301",), "il:085": ("1715301",),
    "il:087": ("1715701",), "il:088": ("1715901",), "il:089": ("1716101",), "il:090": ("1716501",), "il:091": ("1716703",),
    "il:097": ("1717701",), "il:098": ("1717901",), "il:099": ("1718101",), "il:100": ("1718301",), "il:101": ("1718501",),
    "il:102": ("1718701",), "il:106": ("1719501",), "il:107": ("1719701",), "il:108": ("1719901",), "il:109": ("1720101",),
    "il:111": ("1716301",), "il:114": ("1708903",), "il:115": ("1711903",),
    "mn:74": ("2714701",),  # MNPrairie: Dodge, Steele and Waseca Counties
    "mn:88": ("2717501",),  # Mille Lacs Band
    "mn:92": ("2717701",),  # White Earth Nation
    "mn:93": ("2717901",),  # Red Lake Nation
    "wi:tribe-oneida-nation": ("5514301",),
    "wi:tribe-stockbridge-munsee": ("5514501",),
    "wi:tribe-red-cliff": ("5514701",),
    "wi:tribe-bad-river": ("5514901",),
    "wi:tribe-lac-du-flambeau": ("5515101",),
    "wi:tribe-sokaogon-tribe": ("5515301",),
    "wi:tribe-potawatomi": ("5515501",),
}
