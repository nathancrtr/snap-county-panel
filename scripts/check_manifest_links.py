"""Whether a build's manifest.json sends the page's links where its commits say. `links.code`
must name the commit the build was made from, so the methods a reader opens describe the
numbers beside them (decided 2026-12-11), and `links.archive` the archive commit that commit
pins, in the archive's public repository (docs/site/design.md, *Links out of the page*). The
repository is named here, not read from .gitmodules, so a build whose source-file links go to
the private repository the public one was filtered from is refused (2026-12).
scripts/deploy-site.sh and scripts/release.sh run it before anything is uploaded, with HEAD and
`git rev-parse HEAD:data/raw`.

    python3 scripts/check_manifest_links.py <manifest.json> <commit> <archive commit>

Exits 0 when `links.code` ends in /blob/<commit>/ and `links.archive` is ARCHIVE_REPOSITORY's
/blob/<archive commit>/, and 1 otherwise, the caller saying why.
Standard library only, since deploy-site.sh runs it with the system's python3."""

import json
import sys

ARCHIVE_REPOSITORY = "https://github.com/nathancrtr/snap-county-panel-sources"


def main(argv: list[str]) -> int:
    manifest, commit, archive_commit = argv
    with open(manifest, encoding="utf-8") as f:
        links = json.load(f).get("links") or {}
    ok = ((links.get("code") or "").endswith(f"/blob/{commit}/")
          and links.get("archive") == f"{ARCHIVE_REPOSITORY}/blob/{archive_commit}/")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
