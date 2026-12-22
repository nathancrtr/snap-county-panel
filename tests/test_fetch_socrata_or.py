"""What the New York, Pennsylvania and Oregon fetches refuse to archive: a 200 response that is not the source."""

import datetime as dt
import json
from pathlib import Path

import httpx
import pytest

from snap_panel.fetch import ny, or_, pa
from snap_panel.fetch.socrata import csv_export_url, metadata_url
from snap_panel.fetch.wayback import RefusedBytes

FIX = Path(__file__).parent / "fixtures"
DAY = dt.date(2026, 12, 22)
ERROR_PAGE = b"<!DOCTYPE html><html><head><title>Scheduled maintenance</title></head><body>Year,Month</body></html>"
SOCRATA = [
    (ny, ny.fetch_ny, ("ny/dq6j-8u8z_2025on.csv", "ny/dq6j-8u8z_export_2026.csv")),
    (pa, pa.fetch_pa, ("pa/kd9x-cq7y_trimmed.csv", "pa/kd9x-cq7y_export_trimmed.csv")),
]


def _client(served: dict[str, bytes]) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, content=served[str(req.url)])))


def _stored(raw: Path) -> list[str]:
    return sorted(p.name for p in raw.rglob("*") if p.is_file())


@pytest.mark.parametrize("module, fetch, fixtures", SOCRATA, ids=["ny", "pa"])
def test_socrata_archives_the_export_in_both_header_styles_and_refuses_anything_else(tmp_path, module, fetch, fixtures):
    rows, meta = csv_export_url(module.DOMAIN, module.DATASET_ID), metadata_url(module.DOMAIN, module.DATASET_ID)
    good_meta = json.dumps({"id": module.DATASET_ID, "columns": []}).encode()
    for i, name in enumerate(fixtures):  # bare names, then the quoted ones the export has served since December 2026
        raw = tmp_path / str(i) / "data" / "raw"
        got = fetch(raw_dir=raw, fetch_date=DAY, client=_client({rows: (FIX / name).read_bytes(), meta: good_meta}))
        assert [r.stored for r in got] == [True, True]
    # A column added at the end is a new vintage to keep, and the parser's to refuse.
    head, _, rest = (FIX / fixtures[1]).read_bytes().partition(b"\n")
    raw = tmp_path / "wider" / "data" / "raw"
    assert fetch(raw_dir=raw, fetch_date=DAY, client=_client({rows: head.rstrip() + b',"New Column"\n' + rest, meta: good_meta}))[0].stored

    raw = tmp_path / "bom" / "data" / "raw"  # a byte-order mark before the header changes nothing
    assert fetch(raw_dir=raw, fetch_date=DAY, client=_client({rows: b"\xef\xbb\xbf" + (FIX / fixtures[1]).read_bytes(), meta: good_meta}))[0].stored

    for j, bad in enumerate((ERROR_PAGE, b"", b'{"error": true, "message": "Too many requests"}')):
        raw = tmp_path / f"bad{j}" / "data" / "raw"
        with pytest.raises(RefusedBytes, match="CSV export opening with"):
            fetch(raw_dir=raw, fetch_date=DAY, client=_client({rows: bad, meta: good_meta}))
        assert _stored(raw) == []


@pytest.mark.parametrize("bad", [ERROR_PAGE, b'{"error": true}', b"[]", b'{"id": "aaaa-bbbb"}'])
def test_socrata_refuses_metadata_that_is_not_the_datasets(tmp_path, bad):
    raw = tmp_path / "data" / "raw"
    served = {csv_export_url(ny.DOMAIN, ny.DATASET_ID): (FIX / "ny/dq6j-8u8z_export_2026.csv").read_bytes(), metadata_url(ny.DOMAIN, ny.DATASET_ID): bad}
    with pytest.raises(RefusedBytes, match="metadata of"):
        ny.fetch_ny(raw_dir=raw, fetch_date=DAY, client=_client(served))
    assert _stored(raw) == ["dq6j-8u8z.csv", "fetch_log.jsonl"]


def test_oregon_archives_the_dashboard_and_refuses_a_page_without_the_data_block(tmp_path):
    index = (FIX / "or/index.html").read_bytes()
    url = or_.discover_dashboard(index.decode("utf-8"))
    for i, name in enumerate(("snap_2071_dashboard.html", "snap_2071_dashboard_2026-12-03.html")):
        raw = tmp_path / str(i) / "data" / "raw"
        got = or_.fetch_or(raw_dir=raw, fetch_date=DAY, pause=0, client=_client({or_.INDEX_URL: index, url: (FIX / "or" / name).read_bytes()}))
        assert got[-1].stored and got[-1].url == url
    raw = tmp_path / "bad" / "data" / "raw"
    with pytest.raises(RefusedBytes, match="no snap-data block"):
        or_.fetch_or(raw_dir=raw, fetch_date=DAY, pause=0, client=_client({or_.INDEX_URL: index, url: ERROR_PAGE}))
    assert "snap_2071_dashboard.html" not in _stored(raw)
