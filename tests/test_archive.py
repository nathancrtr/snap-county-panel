import datetime as dt
from pathlib import Path
import json

import httpx
import pytest

from snap_panel.fetch.archive import BROWSER_AGENT, IMPORT_AGENT, USER_AGENT, archive, archive_bytes, archive_with_retries, read_log
from snap_panel.fetch.importer import ImportError_, import_folder, pending_files


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def test_archive_stores_file_and_logs(tmp_path):
    raw = tmp_path / "data" / "raw"

    def handler(req):
        return httpx.Response(200, content=b"hello", headers={"content-type": "text/plain", "etag": '"e1"'})

    rec = archive("src", "https://example.gov/files/a.txt", raw_dir=raw, fetch_date=dt.date(2026, 10, 2), client=_client(handler))
    assert rec.stored and rec.same_as is None
    assert rec.path == "data/raw/src/2026-10-02/a.txt"
    assert (tmp_path / rec.path).read_bytes() == b"hello"
    assert rec.etag == '"e1"' and rec.user_agent == USER_AGENT
    log = read_log(raw / "fetch_log.jsonl")
    assert [r.sha256 for r in log] == [rec.sha256]


def test_gzip_bytes_is_the_same_for_the_same_input_whenever_it_runs(monkeypatch):
    import gzip
    import time

    from snap_panel.fetch.archive import gzip_bytes

    data = b"year,month,count\n2025,7,37825\n" * 50
    first = gzip_bytes(data)
    later = time.time() + 7 * 86400
    monkeypatch.setattr(time, "time", lambda: later)
    assert gzip_bytes(data) == first
    assert gzip.decompress(first) == data
    # RFC 1952 header: magic, method 8 (deflate), no flags, a zero time, extra flags 2 (level 9),
    # OS 255 (unknown), whatever platform wrote it.
    assert first[:10] == b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x02\xff"


def test_unchanged_content_logged_not_duplicated(tmp_path):
    raw = tmp_path / "data" / "raw"
    client = _client(lambda req: httpx.Response(200, content=b"same"))
    first = archive("src", "https://example.gov/a.bin", raw_dir=raw, fetch_date=dt.date(2026, 10, 2), client=client)
    second = archive("src", "https://example.gov/a.bin", raw_dir=raw, fetch_date=dt.date(2026, 11, 2), client=client)
    assert not second.stored and second.same_as == first.path
    assert not (raw / "src" / "2026-11-02").exists()
    assert len(read_log(raw / "fetch_log.jsonl")) == 2


def test_unchanged_content_is_stored_again_when_the_logged_copy_is_gone(tmp_path):
    # The log is committed; LAUS raw files are not. A clean clone has the
    # log line and no file, and must get the file.
    raw = tmp_path / "data" / "raw"
    client = _client(lambda req: httpx.Response(200, content=b"same"))
    first = archive("src", "https://example.gov/a.bin", raw_dir=raw, fetch_date=dt.date(2026, 10, 2), client=client)
    (tmp_path / first.path).unlink()
    second = archive("src", "https://example.gov/a.bin", raw_dir=raw, fetch_date=dt.date(2026, 11, 2), client=client)
    assert second.stored and second.same_as is None
    assert (tmp_path / second.path).read_bytes() == b"same"


def test_changed_content_gets_new_vintage(tmp_path):
    raw = tmp_path / "data" / "raw"
    payload = {"n": 0}

    def handler(req):
        payload["n"] += 1
        return httpx.Response(200, content=f"v{payload['n']}".encode())

    client = _client(handler)
    a = archive("src", "https://example.gov/a.bin", raw_dir=raw, fetch_date=dt.date(2026, 10, 2), client=client)
    b = archive("src", "https://example.gov/a.bin", raw_dir=raw, fetch_date=dt.date(2026, 11, 2), client=client)
    assert a.stored and b.stored and a.sha256 != b.sha256
    assert (tmp_path / a.path).read_bytes() == b"v1" and (tmp_path / b.path).read_bytes() == b"v2"


def test_never_overwrites_existing_vintage(tmp_path):
    raw = tmp_path / "data" / "raw"
    dest = raw / "src" / "2026-10-02" / "a.bin"
    dest.parent.mkdir(parents=True)
    dest.write_bytes(b"old")
    with pytest.raises(FileExistsError):
        archive("src", "https://example.gov/a.bin", raw_dir=raw, fetch_date=dt.date(2026, 10, 2), client=_client(lambda r: httpx.Response(200, content=b"new")))
    assert dest.read_bytes() == b"old"
    assert not (raw / "fetch_log.jsonl").exists()


def test_403_falls_back_to_browser_agent(tmp_path):
    raw = tmp_path / "data" / "raw"

    def handler(req):
        if req.headers["user-agent"] == USER_AGENT:
            return httpx.Response(403)
        return httpx.Response(200, content=b"ok")

    rec = archive("src", "https://example.gov/a.bin", raw_dir=raw, client=_client(handler))
    assert rec.user_agent == BROWSER_AGENT and rec.stored


def test_404_for_project_agent_falls_back_to_browser_agent(tmp_path):
    # jfs.ohio.gov serves its PAMS page to browsers and a 404 page to everyone else.
    raw = tmp_path / "data" / "raw"

    def handler(req):
        if req.headers["user-agent"] == USER_AGENT:
            return httpx.Response(404)
        return httpx.Response(200, content=b"ok")

    rec = archive("src", "https://example.gov/a.bin", raw_dir=raw, client=_client(handler))
    assert rec.user_agent == BROWSER_AGENT and rec.stored
def test_caller_user_agent_is_sent_and_logged(tmp_path):
    raw = tmp_path / "data" / "raw"
    agent = "snap-county-panel/0.1 (someone@example.org)"
    seen = []

    def handler(req):
        seen.append(req.headers["user-agent"])
        return httpx.Response(200 if "@" in req.headers["user-agent"] else 403, content=b"ok")

    rec = archive("src", "https://example.gov/a.bin", raw_dir=raw, client=_client(handler), headers={"user-agent": agent, "From": "x"})
    assert seen == [agent] and rec.user_agent == agent and rec.stored


def test_caller_user_agent_refused_is_not_retried(tmp_path):
    raw = tmp_path / "data" / "raw"
    seen = []

    def handler(req):
        seen.append(req.headers["user-agent"])
        return httpx.Response(403)

    with pytest.raises(httpx.HTTPStatusError):
        archive("src", "https://example.gov/a.bin", raw_dir=raw, client=_client(handler), headers={"User-Agent": "me (a@b.c)"})
    assert seen == ["me (a@b.c)"]


def test_http_error_writes_nothing(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(httpx.HTTPStatusError):
        archive("src", "https://example.gov/a.bin", raw_dir=raw, client=_client(lambda r: httpx.Response(500)))
    assert not raw.exists()


def test_retries_a_dropped_connection_and_a_gateway_error(tmp_path):
    raw = tmp_path / "data" / "raw"
    answers = iter(["drop", 503, 200])

    def handler(req):
        a = next(answers)
        if a == "drop":
            raise httpx.RemoteProtocolError("Server disconnected", request=req)
        return httpx.Response(a, content=b"ok")

    rec = archive_with_retries("x", "https://example.gov/a.csv", wait=0, raw_dir=raw,
                               fetch_date=dt.date(2026, 10, 6), client=_client(handler))
    assert rec.stored and len(read_log(raw / "fetch_log.jsonl")) == 1


def test_a_500_is_an_answer_not_retried(tmp_path):
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(500)

    with pytest.raises(httpx.HTTPStatusError):
        archive_with_retries("x", "https://example.gov/a.csv", wait=0, raw_dir=tmp_path / "data" / "raw",
                             fetch_date=dt.date(2026, 10, 6), client=_client(handler))
    assert len(calls) == 1


def test_archive_bytes_logs_how_the_bytes_came(tmp_path):
    raw = tmp_path / "data" / "raw"
    rec = archive_bytes("src", "https://example.gov/files/a.pdf", b"%PDF-1", raw_dir=raw, fetch_date=dt.date(2026, 10, 13))
    assert rec.stored and rec.path == "data/raw/src/2026-10-13/a.pdf" and (tmp_path / rec.path).read_bytes() == b"%PDF-1"
    assert (rec.status, rec.user_agent, rec.content_type, rec.etag) == (0, IMPORT_AGENT, None, None)
    # The same bytes again, under a later date, are logged and not stored twice.
    again = archive_bytes("src", "https://example.gov/files/a.pdf", b"%PDF-1", raw_dir=raw, fetch_date=dt.date(2026, 11, 13))
    assert not again.stored and again.same_as == rec.path
    with pytest.raises(ValueError):
        archive_bytes("src", "https://example.gov/files/b.pdf", b"<html>", raw_dir=raw, check=lambda d: (_ for _ in ()).throw(ValueError("not a PDF")))
    assert len(read_log(raw / "fetch_log.jsonl")) == 2


def test_import_folder_archives_and_empties_the_drop_folder(tmp_path):
    raw = tmp_path / "data" / "raw"
    drop = tmp_path / "data" / "import" / "src"
    drop.mkdir(parents=True)
    (drop / "b.pdf").write_bytes(b"%PDF-b")
    (drop / "a.pdf").write_bytes(b"%PDF-a")
    (drop / ".DS_Store").write_bytes(b"")
    assert [p.name for p in pending_files("src", drop)] == ["a.pdf", "b.pdf"]
    recs = import_folder("src", url_for=lambda p: f"https://example.gov/dl/{p.name}", import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 10, 13))
    assert [r.url for r in recs] == ["https://example.gov/dl/a.pdf", "https://example.gov/dl/b.pdf"]
    assert all(r.user_agent == IMPORT_AGENT and r.status == 0 and r.stored for r in recs)
    assert (tmp_path / recs[1].path).read_bytes() == b"%PDF-b"
    assert [p.name for p in drop.iterdir()] == [".DS_Store"]


def test_import_folder_stops_before_moving_anything_on_an_unknown_name(tmp_path):
    raw = tmp_path / "data" / "raw"
    drop = tmp_path / "import"
    drop.mkdir()
    (drop / "good.pdf").write_bytes(b"%PDF")
    (drop / "stray.pdf").write_bytes(b"%PDF")

    def url_for(p):
        if p.name == "stray.pdf":
            raise ValueError("not a bulletin name")
        return "https://example.gov/good.pdf"

    with pytest.raises(ImportError_, match="stray.pdf: not a bulletin name"):
        import_folder("src", url_for=url_for, import_dir=drop, raw_dir=raw)
    assert sorted(p.name for p in drop.iterdir()) == ["good.pdf", "stray.pdf"]
    assert not (raw / "fetch_log.jsonl").exists()


def test_import_folder_can_name_the_copy_from_its_content(tmp_path):
    raw = tmp_path / "data" / "raw"
    drop = tmp_path / "import"
    drop.mkdir()
    (drop / "County_SNAP.csv").write_bytes(b"month=2026-09")
    (drop / "County_SNAP (1).csv").write_bytes(b"month=2026-08")
    recs = import_folder("src", url_for=lambda p: "https://example.gov/view.csv", filename_for=lambda p, d: f"view_{d.decode()[6:]}.csv", import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 10, 13))
    assert sorted(Path(r.path).name for r in recs) == ["view_2026-08.csv", "view_2026-09.csv"]
    with pytest.raises(ImportError_):
        (drop / "bad.csv").write_bytes(b"month=??")
        import_folder("src", url_for=lambda p: "u", filename_for=lambda p, d: (_ for _ in ()).throw(ValueError("no month")), import_dir=drop, raw_dir=raw)
