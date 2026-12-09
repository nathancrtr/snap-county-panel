"""Archive the FNS (now FNA) ABAWD time-limit waiver materials.

Everything goes under source_id ``fns_abawd_waivers``:

* the Time Limit Waivers listing page (quarterly status PDFs for every fiscal
  year since FY1997) and the FY2020-2024 and FY2025-2029 pages that hold the
  per-state FNA response letters;
* the quarterly "ABAWD Waiver Status" PDFs from FY25 Q1 to the latest posted
  (FY26 Q3 as of 2026-10-02), each renamed so the quarter is obvious;
* every per-state response letter whose approval period touches the study
  window (October 2024 onward). FY2024 letters are included because several
  FY2024 approvals ran into FY2025; the California FY2023 letter is the only
  one covering California in October 2024;
* the OBBBA ABAWD-waiver implementation memorandum (2025-10-03), taken from the
  Wayback Machine because the USDA guidance portal that hosts it returns 403 to
  non-browser clients, plus the FNA landing pages for that memo, the
  2025-10-03 termination letter and the 2026-02-26 status update. Those
  landing pages carry only a title; the documents live on the guidance portal.
* the termination letter (2025-10-03) and the status update (2026-02-26)
  themselves, from the same portal and so also from the Wayback Machine.

The FY2025-2029 page also links zips of the states' waiver requests; none is
taken.

The list is explicit rather than discovered from the page so a later re-run
archives the same set; add new quarters here when FNA posts them.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Callable

import httpx

from snap_panel.fetch.archive import FetchRecord, archive, archive_with_retries, latest_archived, read_log, sha256_of
from snap_panel.fetch.wayback import PDF, RefusedBytes
from snap_panel.paths import RAW_DIR

SOURCE_ID = "fns_abawd_waivers"
LISTING_URL = "https://www.fna.usda.gov/snap/waivers/timelimit"
FILES = "https://www.fna.usda.gov/sites/default/files/resource-files/"

PAGES: list[tuple[str, str]] = [
    (LISTING_URL, "timelimit-index.html"),
    ("https://www.fna.usda.gov/snap/waivers/timelimit/2025-2029", "timelimit-2025-2029.html"),
    ("https://www.fna.usda.gov/snap/waivers/timelimit/2020-2024", "timelimit-2020-2024.html"),
    ("https://www.fna.usda.gov/obbb", "obbb-index.html"),
    ("https://www.fna.usda.gov/snap/obbb-abawd-waivers-implementation", "obbb-abawd-waivers-implementation-page.html"),
    ("https://www.fna.usda.gov/snap/work-requirements/policies/waiver-termination", "waiver-termination-page.html"),
    ("https://www.fna.usda.gov/snap/work-requirements/policies/waiver-reinstatement", "waiver-status-update-2026-02-26-page.html"),
]

# (url basename on the FNA file host, archived filename)
STATUS_PDFS: list[tuple[str, str]] = [
    ("FY25-Quarter-1-ABAWD-Waiver-Status.pdf", "FY25-Q1-ABAWD-Waiver-Status.pdf"),
    ("FY25-Quarter-2-ABAWD-Waiver-Status-Revised.pdf", "FY25-Q2-ABAWD-Waiver-Status-Revised.pdf"),
    ("snap-FY25Q33-ABAWD-WaiverStatus-040125.pdf", "FY25-Q3-ABAWD-Waiver-Status.pdf"),
    ("FY25-Quarter-4-ABAWD-Waiver-Status.pdf", "FY25-Q4-ABAWD-Waiver-Status.pdf"),
    ("FY26-Quarter-1-ABAWD-Waiver-Status.pdf", "FY26-Q1-ABAWD-Waiver-Status.pdf"),
    ("FY26-Quarter-2-ABAWD-Waiver-Status.pdf", "FY26-Q2-ABAWD-Waiver-Status.pdf"),
    ("FY26-Quarter-3-ABAWD-Waiver-Status.pdf", "FY26-Q3-ABAWD-Waiver-Status.pdf"),
    ("FY26-Quarter-4-ABAWD-Waiver-Status.pdf", "FY26-Q4-ABAWD-Waiver-Status.pdf"),
    ("FY27-Quarter-1-ABAWD-Waiver-Status.pdf", "FY27-Q1-ABAWD-Waiver-Status.pdf"),
]

# FNA response letters whose approval period touches October 2024 or later.
# Filenames on the FNA host already carry the state and fiscal year.
LETTERS: list[str] = [
    # FY2023/FY2024 approvals that were still running in FY2025
    "ca-abawd-response-fy2023.pdf",
    "ak-abawd-response-fy2024-b.pdf",
    "ct-abawd-response-fy2024.pdf",
    "dc-abawd-response-fy2024.pdf",
    "de-abawd-response-fy2024.pdf",
    "gu-abawd-response-fy2024.pdf",
    "gu-abawd-response-fy2024-b.pdf",
    "hi-abawd-response-fy2024.pdf",
    "il-abawd-response-fy2024.pdf",
    "ky-abawd-response-fy2024.pdf",
    "ma-abawd-response-fy2024.pdf",
    "md-abawd-response-fy2024.pdf",
    "mi-abawd-response-fy2024.pdf",
    "mn-abawd-response-fy2024.pdf",
    "mt-abawd-response-fy2024.pdf",
    "nd-abawd-response-fy2024.pdf",
    "nj-abawd-response-fy2024.pdf",
    "nm-abawd-response-fy2024.pdf",
    "nv-abawd-response-fy2024.pdf",
    "ny-abawd-response-fy2024.pdf",
    "or-abawd-response-fy2024.pdf",
    "pa-abawd-response-fy2024.pdf",
    "pa-abawd-response-fy2024-b.pdf",
    "ri-abawd-response-fy2024.pdf",
    "va-abawd-response-fy2024.pdf",
    "wa-abawd-response-fy2024.pdf",
    # FY2025
    "ak-abawd-response-fy2025.pdf",
    "az-abawd-response-fy2025.pdf",
    "ca-abawd-response-fy2025.pdf",
    "ca-abawd-response-fy2025-b.pdf",
    "ca-abawd-response-fy2025-c.pdf",
    "co-abawd-response-fy2025.pdf",
    "ct-abawd-response-fy2025.pdf",
    "dc-abawd-response-fy2025.pdf",
    "dc-abawd-response-fy2025-b.pdf",
    "dc-abawd-response-fy2025-c.pdf",
    "de-abawd-response-fy2025.pdf",
    "il-abawd-response-fy2025.pdf",
    "il-abawd-response-fy2025-b.pdf",
    "ky-abawd-response-fy2025.pdf",
    "me-abawd-response-fy2025.pdf",
    "mi-abawd-response-fy2025.pdf",
    "mn-abawd-response-fy2025.pdf",
    "mt-abawd-response-fy2025.pdf",
    "nd-abawd-response-fy2025.pdf",
    "nh-abawd-response-fy2025.pdf",
    "nj-abawd-response-fy2025.pdf",
    "nm-abawd-response-fy2025.pdf",
    "nv-abawd-response-fy2025.pdf",
    "ny-abawd-response-fy2025.pdf",
    "or-abawd-response-fy2025.pdf",
    "ri-abawd-response-fy2025.pdf",
    "sd-abawd-response-fy2025.pdf",
    "vi-abawd-response-fy2025.pdf",
    "wa-abawd-response-fy2025.pdf",
    "wi-abawd-response-fy2025.pdf",
    # FY2026
    "ak-abawd-response-fy2026.pdf",
    "az-abawd-response-fy2026.pdf",
    "ca-abawd-response-fy2026-a.pdf",
    "ca-abawd-response-fy2026-b.pdf",
    "ca-abawd-response-fy2027.pdf",
    "de-abawd-response-fy2026.pdf",
    "ky-abawd-response-fy2026.pdf",
    "mi-abawd-response-fy2026.pdf",
    "mn-abawd-response-fy2026.pdf",
    "nj-abawd-response-fy2026.pdf",
    "nm-abawd-response-fy2026.pdf",
    "nv-abawd-response-fy2026.pdf",
    "ny-abawd-response-fy2026.pdf",
    "or-abawd-response-fy2026-a.pdf",
    "or-abawd-response-fy2026-b.pdf",
    "wi-abawd-response-fy2026.pdf",
    "wi-abawd-response-fy2027.pdf",
]

# The 2025-10-03 implementation memo. The USDA guidance portal
# (usda.gov/guidance-documents/...) refuses non-browser clients, so this is
# the Wayback Machine's copy of the portal's PDF; `id_` returns the original
# bytes without the archive's banner.
MEMO_URL = (
    "http://web.archive.org/web/20260602002550id_/"
    "https://www.usda.gov/sites/default/files/guidance-documents/fns.snap-obbb-abawd-waivers-implementation.pdf"
)
MEMO_FILENAME = "obbb-abawd-waivers-implementation-memo-2025-10-03.pdf"

# FNA's letter terminating the old-criterion waivers (2025-10-03) and its status
# update saying they stayed in force (2026-02-26), from the same portal as the
# memo and so also from the Wayback Machine: (capture timestamp, file name on
# the portal, archived filename, sha256 of the capture). Each is the earliest
# capture; as of 2026-12-08 the later captures of each hold the same bytes (the
# Wayback index gives them one digest). Wayback answers a timestamp it holds no
# capture for with a redirect to the nearest capture, which the client follows,
# so the bytes are pinned and any others are refused before anything is written.
#
# A capture is archived under the date it was captured, so the path the facts
# file cites does not depend on the day the fetch runs. fetch/wayback.py dates
# its captures the same way but names each file for its timestamp; here the
# timestamp is in the logged URL and the file keeps a descriptive name. The
# 2025-10-03 memo above is a capture too, and sits under the date it was fetched.
PORTAL = "https://www.usda.gov/sites/default/files/guidance-documents/"
PORTAL_CAPTURES: list[tuple[str, str, str, str]] = [
    ("20261006202728", "fna.obbb-time-limit-waiver-termination.pdf", "waiver-termination-letter-2025-10-03.pdf",
     "1cfb2d0ff4e53a462c0ecf7cc63b27bc92c25f07fd55578eb855b2e93560d916"),
    ("20261115011209", "fna.obbb-time-limit-waivers-reinstatement.pdf", "waiver-status-update-2026-02-26.pdf",
     "54cbcda281de7eb19c6b9035f507940e875f42c6693c46ac289adbc0ff6614c6"),
]


def capture_url(timestamp: str, name: str) -> str:
    return f"http://web.archive.org/web/{timestamp}id_/{PORTAL}{name}"


# Each portal capture's URL -> (the date it was captured, the sha256 its bytes must have).
CAPTURES: dict[str, tuple[dt.date, str]] = {
    capture_url(ts, name): (dt.datetime.strptime(ts[:8], "%Y%m%d").date(), sha256) for ts, name, _, sha256 in PORTAL_CAPTURES
}


def targets() -> list[tuple[str, str]]:
    out = list(PAGES)
    out += [(FILES + src, dst) for src, dst in STATUS_PDFS]
    out += [(FILES + name, name) for name in LETTERS]
    out.append((MEMO_URL, MEMO_FILENAME))
    out += [(capture_url(ts, name), dst) for ts, name, dst, _ in PORTAL_CAPTURES]
    return out


def pinned(sha256: str) -> Callable[[bytes], None]:
    """A `check` for archive() that refuses anything but a PDF with the given sha256."""

    def check(data: bytes) -> None:
        PDF(data)
        if sha256_of(data) != sha256:
            raise RefusedBytes(f"expected sha256 {sha256}, got {sha256_of(data)}")

    return check


def fetch_abawd(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    only: set[str] | None = None,
) -> list[FetchRecord]:
    """Archive every target. `only` restricts to the named archived filenames.

    A portal capture is retried on a rate limit or gateway error, and is not
    asked for again once the log has it stored with its pinned bytes."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=300.0)
    try:
        log = read_log(raw_dir / "fetch_log.jsonl")
        records = []
        for url, filename in targets():
            if only is not None and filename not in only:
                continue
            if url not in CAPTURES:
                records.append(archive(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, filename=filename, client=client,
                                       check=PDF if filename.lower().endswith(".pdf") else None))
                continue
            captured, sha256 = CAPTURES[url]
            prior = latest_archived(log, SOURCE_ID, url)
            if prior is not None and prior.sha256 == sha256 and (raw_dir.parents[1] / prior.path).exists():
                continue  # already archived with the pinned bytes, so not asked for again
            records.append(archive_with_retries(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=captured, filename=filename, client=client,
                                                check=pinned(sha256)))
        return records
    finally:
        if own:
            client.close()


__all__ = ["SOURCE_ID", "LISTING_URL", "PAGES", "STATUS_PDFS", "LETTERS", "MEMO_URL", "PORTAL_CAPTURES", "CAPTURES",
           "capture_url", "pinned", "targets", "fetch_abawd"]
