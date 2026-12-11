"""Files that a site gives only to a real browser, archived like a fetch.

Three sources are archived from what a person downloads by hand. Arizona's
DES site puts a Cloudflare challenge on every PDF that headless Chromium
fails too, Minnesota's DHS site refuses most requests for its HTML pages (its
workbooks download fine once a URL is known), and maine.gov refuses the
project's agent. Texas's dashboard months, exported by hand, come in the same
way. For those, a person downloads in their browser into
`data/import/<source_id>/`, and `snap-panel import <source_id>` moves each
file into the archive through `archive_bytes`, logged against the URL the
source's `url_for` derives from the file name, with user agent "import" and
status 0. The file is deleted from the drop folder once it is archived, so the
folder is empty between imports and never holds a second copy.

A file whose name `url_for` does not recognize stops the import before
anything moves, by name, so a stray download is not archived under a guessed
URL.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Callable

from snap_panel.fetch.archive import IMPORT_AGENT, FetchRecord, archive_bytes
from snap_panel.paths import IMPORT_DIR, RAW_DIR


class ImportError_(ValueError):
    pass


def pending_files(source_id: str, import_dir: Path | None = None) -> list[Path]:
    folder = import_dir if import_dir is not None else IMPORT_DIR / source_id
    if not folder.exists():
        return []
    return sorted(p for p in folder.iterdir() if p.is_file() and not p.name.startswith("."))


def import_folder(
    source_id: str,
    *,
    url_for: Callable[[Path], str],
    check: Callable[[bytes], None] | None = None,
    filename_for: Callable[[Path, bytes], str] | None = None,
    import_dir: Path | None = None,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    log: Callable[[str], None] = lambda msg: None,
    order: Callable[[Path], object] | None = None,
) -> list[FetchRecord]:
    """Archive every file in the source's drop folder and remove it from there.

    `url_for(path)` returns the URL the file was downloaded from, or raises
    ValueError; every name is checked before any file is archived.
    `filename_for(path, data)` names the archived copy, for a source whose
    downloads all carry one name (Texas's County_SNAP.csv) and are told apart
    by content; it may raise ValueError too. Files are archived in name order,
    or sorted by `order(path)` when given (Maine archives its index page
    before the reports it names)."""
    files = pending_files(source_id, import_dir)
    if order is not None:
        files = sorted(files, key=order)
    urls: dict[Path, str] = {}
    for path in files:
        try:
            urls[path] = url_for(path)
        except ValueError as e:
            raise ImportError_(f"{path.name}: {e}") from e
    records = []
    for path in files:
        data = path.read_bytes()
        try:
            filename = filename_for(path, data) if filename_for else path.name
        except ValueError as e:
            raise ImportError_(f"{path.name}: {e}") from e
        rec = archive_bytes(
            source_id, urls[path], data, raw_dir=raw_dir, fetch_date=fetch_date,
            filename=filename, status=0, user_agent=IMPORT_AGENT, check=check,
        )
        path.unlink()
        records.append(rec)
        log(f"{source_id}: {path.name} -> {rec.path} ({'stored' if rec.stored else 'unchanged'})")
    return records
