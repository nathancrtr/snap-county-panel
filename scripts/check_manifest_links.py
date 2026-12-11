"""Whether a build's manifest.json sends the page's links where its commits say. `links.code`
must name the commit the build was made from, so the methods a reader opens describe the
numbers beside them (decided 2026-12-11), and `links.archive` the archive commit that commit
pins (docs/site/design.md, *Links out of the page*). scripts/deploy-site.sh and scripts/release.sh
run it before anything is uploaded, with HEAD and `git rev-parse HEAD:data/raw`.

    python3 scripts/check_manifest_links.py <manifest.json> <commit> <archive commit>

Exits 0 when both links end in /blob/<their commit>/, and 1 otherwise, the caller saying why.
Standard library only, since deploy-site.sh runs it with the system's python3."""

import json
import sys


def main(argv: list[str]) -> int:
    manifest, commit, archive_commit = argv
    with open(manifest, encoding="utf-8") as f:
        links = json.load(f).get("links") or {}
    ok = ((links.get("code") or "").endswith(f"/blob/{commit}/")
          and (links.get("archive") or "").endswith(f"/blob/{archive_commit}/"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
