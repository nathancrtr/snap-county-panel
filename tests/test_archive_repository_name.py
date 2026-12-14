"""No tracked file names the private archive repository but AGENTS.md.

The archive moved to nathancrtr/snap-county-panel-sources in December 2026. The old
repository, snap-county-panel-archive, stays private for good, so a link to it in a page,
a doc or the release notes leads nowhere for a reader. AGENTS.md names it once, on purpose,
as the history the new repository was filtered from.
"""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD_NAME = "snap-county-panel-" + "archive"  # split so this file does not name it
ALLOWED = {"AGENTS.md"}


def test_no_tracked_file_names_the_private_archive():
    files = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z"], check=True, capture_output=True
    ).stdout.decode().split("\0")
    hits = []
    for name in filter(None, files):
        path = ROOT / name
        if name in ALLOWED or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        hits += [f"{name}:{n}" for n, line in enumerate(text.splitlines(), 1) if OLD_NAME in line]
    assert not hits, f"tracked files name {OLD_NAME}: {hits}"
