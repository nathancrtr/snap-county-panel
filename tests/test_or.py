import json
import re
from datetime import date
from pathlib import Path

import pytest

from snap_panel.fetch.or_ import discover_dashboard
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.or_ import STATE_UNIT_ID, extract_json, parse_dashboard

FIX = Path(__file__).parent / "fixtures"
OR_HTML = FIX / "or" / "snap_2071_dashboard.html"
OR_INDEX = FIX / "or" / "index.html"
COUNTIES = FIX / "census" / "national_county2020_or.txt"


def _parse(html: str):
    return parse_dashboard(html, vintage="x", raw_sha256="x", source_name="fixture", county_codes_path=COUNTIES)


@pytest.fixture(scope="module")
def parsed():
    meta = json.loads(OR_HTML.with_suffix(".json").read_text())
    return parse_dashboard(OR_HTML.read_text(encoding="utf-8"), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], source_name="fixture", county_codes_path=COUNTIES)


@pytest.fixture(scope="module")
def rows(parsed):
    return parsed[0]


def _one(rows, unit, measure, month):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def _edit(fn) -> str:
    """The fixture page with its embedded JSON passed through fn(data)."""
    html = OR_HTML.read_text(encoding="utf-8")
    m = re.search(r'(<script type="application/json" id="snap-data">)(.*?)(</script>)', html, re.S)
    data = json.loads(m.group(2))
    fn(data)
    return html[: m.start(2)] + json.dumps(data) + html[m.end(2) :]


def test_known_cells(rows):
    # Read by eye from the embedded JSON `cty` arrays in the fixture page.
    # Baker (41001), August 2025, first county entry; the same figures head docs/sources/or.md section 7:
    assert _one(rows, "or:41001", "households", "2025-08").value == 2058
    assert _one(rows, "or:41001", "persons", "2025-08").value == 3326
    assert _one(rows, "or:41001", "persons_age_0_4", "2025-08").value == 154
    assert _one(rows, "or:41001", "persons_age_60plus", "2025-08").value == 877
    assert _one(rows, "or:41001", "persons_students", "2025-08").value == 54
    assert _one(rows, "or:41001", "persons_homeless", "2025-08").value == 179
    assert _one(rows, "or:41001", "persons_disabled", "2025-08").value == 961
    assert _one(rows, "or:41001", "benefits_usd", "2025-08").value == 576469
    # Multnomah (41051), August 2026: ind 124,681, ben_sum 25,552,464.
    assert _one(rows, "or:41051", "persons", "2026-08").value == 124681
    assert _one(rows, "or:41051", "benefits_usd", "2026-08").value == 25552464
    # Yamhill (41071), the last county entry of August 2026: hh 8,020, age18_59 6,621.
    assert _one(rows, "or:41071", "households", "2026-08").value == 8020
    assert _one(rows, "or:41071", "persons_age_18_59", "2026-08").value == 6621
    # Josephine (41033), August 2025: age5_17 5,039.
    assert _one(rows, "or:41033", "persons_age_5_17", "2025-08").value == 5039


def test_adults_and_children_from_the_age_bands(rows):
    # Read by eye from the embedded JSON in the fixture page; the dashboard prints no adults or children.
    def split(unit, month):
        return [(r.value, r.flags) for r in (_one(rows, unit, m, month) for m in ("persons_children", "persons_adults"))]

    # Baker, August 2025: ind 3326, age0_4 154, age5_17 677, age18_59 1618, age60p 877; the bands add to ind.
    # Children 154 + 677 = 831, adults 3326 - 831 = 2495 = 1618 + 877.
    assert split("or:41001", "2025-08") == [(831, ("derived",)), (2495, ("derived",))]
    # Multnomah (41051), October 2025: ind 140646, age0_4 8208, age5_17 27208, age18_59 77780, age60p 27468.
    # The bands add to 140664, 18 more than ind. Children 35416, adults 140646 - 35416 = 105230, not 105248.
    mismatch = ("component_mismatch", "derived")
    assert split("or:41051", "2025-10") == [(35416, mismatch), (105230, mismatch)]
    # Statewide, May 2026: ind 658696, age0_4 48964, age5_17 144593, age18_59 333445, age60p 131694; they add up.
    assert split(STATE_UNIT_ID, "2026-05") == [(193557, ("state_total", "derived")), (465139, ("state_total", "derived"))]
    # Statewide, August 2025: ind 726627, bands 43168 + 159264 + 382734 + 141481 = 726647, 20 over.
    assert split(STATE_UNIT_ID, "2025-08") == [(202432, ("state_total",) + mismatch), (524195, ("state_total",) + mismatch)]


def test_benefits_with_cents_round_to_dollars(rows):
    # Baker, December 2025, ben_sum is 571440.27 in the JSON.
    assert _one(rows, "or:41001", "benefits_usd", "2025-12").value == 571440
    # Benton (41003), December 2025, is 2654168.99: rounds up, does not truncate.
    assert _one(rows, "or:41003", "benefits_usd", "2025-12").value == 2654169
    # Statewide December 2025 is 138138061.8.
    assert _one(rows, STATE_UNIT_ID, "benefits_usd", "2025-12").value == 138138062


def test_state_row_matches_landing_page(rows):
    # The ODHS landing page's at-a-glance block for August 2026: 639,261 people, 395,448 households, $123.2 million.
    assert _one(rows, STATE_UNIT_ID, "persons", "2026-08").value == 639261
    assert _one(rows, STATE_UNIT_ID, "households", "2026-08").value == 395448
    assert round(_one(rows, STATE_UNIT_ID, "benefits_usd", "2026-08").value / 1e6, 1) == 123.2
    assert "639,261" in OR_INDEX.read_text(encoding="utf-8") and "395,448" in OR_INDEX.read_text(encoding="utf-8")
    # statewide August 2025: ind 726,627, hh 447,382
    assert _one(rows, STATE_UNIT_ID, "persons", "2025-08").value == 726627
    assert _one(rows, STATE_UNIT_ID, "households", "2025-08").value == 447382


def test_months_units_and_flags(rows):
    months = sorted({r.month for r in rows})
    assert months[0] == "2025-08" and months[-1] == "2026-08" and len(months) == 13
    assert "2025-07" not in months
    assert len({r.source_unit_id for r in rows}) == 37
    counties = {r.county_fips for r in rows if r.source_unit_id != STATE_UNIT_ID}
    assert len(counties) == 36 and all(c.startswith("41") for c in counties)
    assert len(rows) == 37 * 13 * 12
    check_unique(rows)
    # No July 2025 baseline, which the months show; that is coverage, not a break, so no flag.
    assert not any("series_break" in r.flags for r in rows)
    published = [r for r in rows if r.measure not in ("persons_adults", "persons_children")]
    assert all(r.flags == () for r in published if r.source_unit_id != STATE_UNIT_ID)
    st = [r for r in rows if r.source_unit_id == STATE_UNIT_ID]
    assert all(r.county_fips is None and r.source_unit_name == "Oregon" for r in st)
    assert all(r.flags == ("state_total",) for r in published if r.source_unit_id == STATE_UNIT_ID)
    assert all(r.state_fips == "41" and r.source_id == "or" for r in rows)


def test_county_sums_equal_state_rows(rows):
    for measure in ("persons", "households"):
        for month in ("2025-08", "2026-08"):
            total = sum(r.value for r in rows if r.measure == measure and r.month == month and r.source_unit_id != STATE_UNIT_ID)
            assert total == _one(rows, STATE_UNIT_ID, measure, month).value


def test_average_benefit_is_a_mechanism_row_not_a_state_row(parsed):
    rows, mechanism = parsed
    assert "benefit_avg_per_household_usd" not in {r.measure for r in rows}
    assert len(mechanism) == 37 * 13
    # Baker, August 2025: ben_avg 280.11. Statewide, August 2026: 311.55957.
    baker = [m for m in mechanism if m.source_unit_id == "or:41001" and m.period_start == date(2025, 8, 1)]
    assert len(baker) == 1 and baker[0].value == 280.11 and baker[0].unit == "usd"
    assert baker[0].period_type == "month" and baker[0].period_end == date(2025, 8, 31)
    state = [m for m in mechanism if m.source_unit_id == STATE_UNIT_ID and m.period_start == date(2026, 8, 1)]
    assert len(state) == 1 and state[0].value == 311.55957 and state[0].county_fips is None


def test_dashboard_discovered_from_archived_landing_page():
    assert discover_dashboard(OR_INDEX.read_text(encoding="utf-8")) == "https://bglass-odhs.github.io/SNAP_Dashboard_Page/snap_2071_dashboard.html"


def test_landing_page_without_one_dashboard_refused():
    with pytest.raises(RuntimeError, match="expected 1"):
        discover_dashboard("<html><body>no frame</body></html>")


def test_suppression_refused():
    with pytest.raises(ParseError, match="suppress"):
        _parse(_edit(lambda d: d["meta"].update(suppress=1)))


def test_null_cell_refused():
    def blank(d):
        d["cty"]["ind"][0] = None

    with pytest.raises(ParseError, match="not a number"):
        _parse(_edit(blank))


def test_non_integer_count_refused():
    def fractional(d):
        d["cty"]["hh"][0] = 2058.5

    with pytest.raises(ParseError, match="not an integer"):
        _parse(_edit(fractional))


def test_moved_column_refused():
    def swap(d):
        c = d["cty"]
        d["cty"] = {k: c[k] for k in ["YYYYMM", "FIPS_Code", "CountyName", "ind", "hh", *list(c)[5:]]}

    with pytest.raises(ParseError, match="cty columns"):
        _parse(_edit(swap))


def test_new_top_level_key_refused():
    with pytest.raises(ParseError, match="keys"):
        _parse(_edit(lambda d: d.update(extra={})))


def test_events_key_is_read_past_and_others_still_refused():
    # The page gained `events` by 2026-10-24: dated policy notes, no counts. Its presence
    # changes nothing; a missing required key or any other new key is still refused.
    base = _parse(_edit(lambda d: None))[0]
    with_events = _parse(_edit(lambda d: d.update(events=[{"ym": 202510, "label": "New work rules begin"}])))[0]
    assert [(r.source_unit_id, r.month, r.measure, r.value) for r in base] == [(r.source_unit_id, r.month, r.measure, r.value) for r in with_events]
    with pytest.raises(ParseError, match="keys"):
        _parse(_edit(lambda d: d.update(events=[], extra={})))
    with pytest.raises(ParseError, match="keys"):
        _parse(_edit(lambda d: d.pop("map")))


def test_missing_script_block_refused():
    with pytest.raises(ParseError, match="0 snap-data script blocks"):
        extract_json("<html></html>", "fixture")


def test_county_sum_off_state_refused():
    def bump(d):
        d["cty"]["ind"][5] += 1

    with pytest.raises(ParseError, match="counties sum"):
        _parse(_edit(bump))


def test_missing_county_month_refused():
    def drop(d):
        for col in d["cty"].values():
            del col[100]

    with pytest.raises(ParseError, match="county-months"):
        _parse(_edit(drop))


def test_month_label_mismatch_refused():
    def relabel(d):
        d["meta"]["monthLbls"][0] = "July 2025"

    with pytest.raises(ParseError, match="monthLbls"):
        _parse(_edit(relabel))


def test_county_not_in_oregon_refused():
    def rename(d):
        d["counties"][0]["fips"] = "41999"

    with pytest.raises(ParseError, match="differ from Census"):
        _parse(_edit(rename))


# ---- The build of 2026-11-13, which adds `unemp` (the BLS unemployment rate)

OR_HTML_UNEMP = FIX / "or" / "snap_2071_dashboard_2026-12-03.html"


def _edit_unemp(fn) -> str:
    html = OR_HTML_UNEMP.read_text(encoding="utf-8")
    m = re.search(r'(<script type="application/json" id="snap-data">)(.*?)(</script>)', html, re.S)
    data = json.loads(m.group(2))
    fn(data)
    return html[: m.start(2)] + json.dumps(data) + html[m.end(2) :]


def test_unemployment_column_is_read_past():
    # Read from the page's JSON by eye: sw October 2026 hh 388681, ind 628982, ben_sum
    # 126232898; cty Multnomah (41051) ind 122154; Wheeler (41069) hh 114, age0_4 19,
    # age5_17 32. `unemp` is null for October 2026 in every county and statewide.
    rows, mech = parse_dashboard(OR_HTML_UNEMP.read_text(encoding="utf-8"), vintage="2026-12-03", raw_sha256="x", county_codes_path=COUNTIES)
    assert _one(rows, "or:state", "households", "2026-10").value == 388681
    assert _one(rows, "or:state", "persons", "2026-10").value == 628982
    assert _one(rows, "or:state", "benefits_usd", "2026-10").value == 126232898
    assert _one(rows, "or:41051", "persons", "2026-10").value == 122154
    assert _one(rows, "or:41069", "households", "2026-10").value == 114
    assert _one(rows, "or:41069", "persons_children", "2026-10").value == 51
    assert {r.month for r in rows} == {f"{y}-{m:02d}" for y, m in [(2025, m) for m in range(8, 13)] + [(2026, m) for m in range(1, 11)]}
    assert not [r for r in rows if "unemp" in r.measure] and not [m for m in mech if "unemp" in m.measure]


def test_unemployment_column_only_as_an_external_series():
    def as_a_sum(d):
        next(m for m in d["metrics"] if m["id"] == "unemp")["agg"] = "sum"

    with pytest.raises(ParseError, match="metric unemp aggregates by 'sum'"):
        parse_dashboard(_edit_unemp(as_a_sum), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_another_new_column_still_refused():
    def add(d):
        d["cty"]["veterans"] = [0] * len(d["cty"]["hh"])

    with pytest.raises(ParseError, match="cty columns"):
        parse_dashboard(_edit_unemp(add), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)

    def add_metric(d):
        d["metrics"].append({"id": "veterans", "agg": "sum"})

    with pytest.raises(ParseError, match="metrics ids"):
        parse_dashboard(_edit_unemp(add_metric), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_unemployment_column_without_its_metrics_entry_is_refused():
    def no_entry(d):
        d["metrics"] = [m for m in d["metrics"] if m["id"] != "unemp"]

    with pytest.raises(ParseError, match=r"unemp is in \['cty', 'sw'\] and not in \['metrics'\]"):
        parse_dashboard(_edit_unemp(no_entry), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_unemployment_column_in_one_table_only_is_refused():
    def no_sw(d):
        del d["sw"]["unemp"]

    with pytest.raises(ParseError, match=r"unemp is in \['cty', 'metrics'\] and not in \['sw'\]"):
        parse_dashboard(_edit_unemp(no_sw), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_negative_count_refused():
    def flip(d):
        d["cty"]["ind"][0] *= -1

    with pytest.raises(ParseError, match="is negative"):
        _parse(_edit(flip))


def test_counties_list_short_or_misnamed_refused():
    # The list the page prints beside the series: Baker is its first county.
    def short(d):
        assert d["counties"].pop(0)["name"] == "Baker"

    with pytest.raises(ParseError, match="counties lists 35 entries .35 distinct., expected 36"):
        _parse(_edit(short))

    def misnamed(d):
        d["counties"][0]["name"] = "Bakker"

    with pytest.raises(ParseError, match=r"OR county names differ from Census for their codes: \{'41001': \('Bakker', 'Baker'\)\}"):
        _parse(_edit(misnamed))


def test_series_row_under_another_name_refused():
    def rename(d):
        d["cty"]["CountyName"][0] = "Benton"

    with pytest.raises(ParseError, match="cty entry 0 is '41001' 'Benton', not in the counties list"):
        _parse(_edit(rename))
