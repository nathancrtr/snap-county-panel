#!/bin/bash
# Cut a release: a dated snapshot of the built panel and the page's data,
# attached to a GitHub release, from the checkout's own build.
#
#   scripts/release.sh [--draft] [--repo <checkout>]
#
# A release is what a reader cites and comes back to: the Parquet, the
# dictionary and the page's data as they were on one day, under a tag.
# Zenodo, once the repository is public and the integration is on, archives
# each published release and mints its DOI (docs/BUILD.md, "Releases").
#
# Checked before anything is uploaded:
#   - the checkout is clean and its HEAD is on origin (and on main, unless
#     --draft, which is for trying the script from a branch);
#   - data/site/built-from.json names HEAD, so the assets are what the code
#     at the tag builds (scripts/refresh-site-data.sh writes it);
#   - data/site/manifest.json's links name the code repository at HEAD and
#     the archive (nathancrtr/snap-county-panel-sources) at the commit HEAD
#     pins, as deploy-site.sh requires, so the
#     released manifest sends the methods link to the methods of the commit
#     the release is of (scripts/check_manifest_links.py);
#   - CITATION.cff's `version` is the release's, YYYY.MM.DD of today, and its
#     `date-released` is today; the tag is v<version> and must not exist.
# Assets: panel.parquet, panel-csv.zip, dictionary.json, manifest.json,
# fetch_log.jsonl, site-data.tar.gz (data/site whole, geometry included) and SHA256SUMS. The
# notes open with the version's section of CHANGELOG.md (required: the release
# PR renames its Unreleased heading to the version), then the figures generated
# from the build: FNA's data date, the panel's hash, the commit, and each
# state's latest month, the panel states with no page (manifest.json
# `no_page`, Georgia) counted and given a row with the others.
#
# --draft creates a draft release with the same assets and notes and no tag
# (GitHub makes the tag when a draft is published); delete it or publish it
# on GitHub.

set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"  # before the cd below, which a relative $0 does not survive
# The main checkout: the parent of the git directory every worktree of this clone shares.
REPO="${REPO:-$(dirname "$(git -C "$(dirname "$0")" rev-parse --path-format=absolute --git-common-dir)")}"
DRAFT=0
while [ $# -gt 0 ]; do
  case "$1" in
    --draft) DRAFT=1 ;;
    --repo) REPO="$2"; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done
cd "$REPO"

fail() { echo "release: $*" >&2; exit 1; }

# --- the checkout -------------------------------------------------------------
[ -z "$(git status --porcelain)" ] || fail "the tree is not clean"
head="$(git rev-parse HEAD)"
branch="$(git symbolic-ref --short -q HEAD || echo detached)"
git fetch -q origin
git branch -r --contains "$head" | grep -q . || fail "HEAD ${head:0:7} is not on origin; push first"
if [ "$branch" != "main" ]; then
  [ "$DRAFT" = 1 ] || fail "on '$branch', not main (a draft may be cut from a branch)"
  echo "note: cutting a draft from '$branch'"
fi

# --- the build ----------------------------------------------------------------
built="$(sed -n 's/.*"commit": "\([0-9a-f]*\)".*/\1/p' data/site/built-from.json 2>/dev/null || true)"
[ -n "$built" ] || fail "no data/site/built-from.json; run scripts/refresh-site-data.sh"
[ "$built" = "$head" ] || fail "data/site was built from ${built:0:7}, HEAD is ${head:0:7}; run scripts/refresh-site-data.sh"
for f in panel.parquet panel-csv.zip dictionary.json manifest.json fetch_log.jsonl national.json; do
  [ -s "data/site/$f" ] || fail "data/site/$f is missing; the build predates \`site data\` publishing the downloads"
done
pinned="$(git rev-parse HEAD:data/raw)" || fail "HEAD pins no archive commit at data/raw"
python3 "$HERE/check_manifest_links.py" data/site/manifest.json "$head" "$pinned" \
  || fail "data/site/manifest.json's links do not name the code repository at HEAD ${head:0:7} and the archive, nathancrtr/snap-county-panel-sources, at the commit HEAD pins, ${pinned:0:7}; run scripts/refresh-site-data.sh"

# --- the version --------------------------------------------------------------
today="$(date +%Y.%m.%d)"
version="$(sed -n 's/^version: *"\{0,1\}\([0-9.]*\)"\{0,1\} *$/\1/p' CITATION.cff)"
released="$(sed -n 's/^date-released: *"\{0,1\}\([0-9-]*\)"\{0,1\} *$/\1/p' CITATION.cff)"
[ "$version" = "$today" ] || fail "CITATION.cff version is '${version:-unset}'; set it to $today and commit"
[ "$released" = "$(date +%Y-%m-%d)" ] || fail "CITATION.cff date-released is '${released:-unset}'; set it to $(date +%Y-%m-%d) and commit"
tag="v$version"
# The changelog's section for this version: from its heading to the next "## ".
changes="$(awk -v h="## $version" '$0 == h {p = 1; next} p && /^## / {exit} p' CHANGELOG.md 2>/dev/null | sed -e '/./,$!d')"
[ -n "$(printf '%s' "$changes" | tr -d '[:space:]')" ] || fail "CHANGELOG.md has no '## $version' section; rename its Unreleased heading to $version in the release PR"
if git rev-parse -q --verify "refs/tags/$tag" >/dev/null || git ls-remote --tags origin "$tag" | grep -q .; then
  fail "tag $tag exists"
fi

# --- the assets ---------------------------------------------------------------
stage="$(mktemp -d "${TMPDIR:-/tmp}/snap-release.XXXXXX")"
trap 'rm -rf "$stage"' EXIT
for f in panel.parquet panel-csv.zip dictionary.json manifest.json fetch_log.jsonl; do cp "data/site/$f" "$stage/"; done
tar -czf "$stage/site-data.tar.gz" -C data site
printf '%s\n' "$changes" >"$stage/changes.md"
(cd "$stage" && shasum -a 256 panel.parquet panel-csv.zip dictionary.json manifest.json fetch_log.jsonl site-data.tar.gz >SHA256SUMS)

# --- the notes, from the build ---------------------------------------------------
uv run --quiet python - "$stage" "$version" "$head" <<'EOF'
import json, sys
from pathlib import Path
stage, version, commit = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
site = Path("data/site")
manifest = json.loads((site / "manifest.json").read_text())
national = json.loads((site / "national.json").read_text())
built = manifest["built_from"]
states = sorted(p.stem for p in (site / "states").glob("*.json"))
rows = []
for st in states:
    doc = json.loads((site / "states" / f"{st}.json").read_text())
    rows.append((doc["name"], st, len(doc["units"]), doc["headline"]["latest_month"] or "-"))
units = sum(r[2] for r in rows)
# The panel states `site data` left off the page (Georgia): in panel.parquet, with no state file.
no_page = manifest.get("no_page", {})
if set(no_page) & set(states):
    sys.exit(f"release: {sorted(set(no_page) & set(states))} are both in the manifest's no_page and in data/site/states")
noun = {"persons": "persons", "households": "households", "benefits_usd": "benefit dollars"}  # in this order
held = lambda s: " and ".join(noun.get(m, f"`{m}`") for m in sorted(s["measures"], key=lambda m: (list(noun).index(m) if m in noun else len(noun), m)))
rows += [(s["name"], st, s["counties"], f"{s['latest_month']} (in `panel.parquet` only; no page)") for st, s in no_page.items()]
rows.sort(key=lambda r: r[1])
sizes = {k: v["bytes"] for k, v in manifest["downloads"].items()}
mb = lambda b: f"{b / 1e6:.1f} MB"
lines = [
    f"A dated snapshot of the SNAP County Panel: {len(states) + len(no_page)} states with county data, and FNA's state totals "
    f"for all 51 jurisdictions (data as of {built['fns_data_as_of']}). The page has {len(states)} of the states, {units:,} units "
    f"and {manifest['unit_rows']:,} unit-month rows on its measures"
    + "".join(f"; {s['name']} ({s['counties']:,} counties, {held(s)}) is in `panel.parquet` and has no page, because {s['reason']}"
              for s in no_page.values()) + ".",
    "",
    f"Built from commit `{commit[:12]}`; the panel's SHA-256 is `{built['panel_sha256']}`, printed in every page footer.",
    "",
    "**Assets**",
    "",
    f"- `panel.parquet` ({mb(sizes['panel.parquet'])}): the panel, one row per unit, month and measure, with flags, source and the hash of the archived file.",
    f"- `panel-csv.zip` ({mb(sizes['panel-csv.zip'])}): the same rows as CSV for a spreadsheet, one file per state and one for FNA's totals, with each unit's name added.",
    "- `dictionary.json`: every column, measure and flag, one sentence each.",
    f"- `fetch_log.jsonl` ({mb(sizes['fetch_log.jsonl'])}): every archived file with its URL, fetch date and SHA-256.",
    "- `site-data.tar.gz`: the page's data whole (national, states, units, geometry, search, manifest).",
    "- `SHA256SUMS`.",
    "",
    "**Latest month in each state's series**",
    "",
    "| State | Source | Units | Latest month |",
    "|---|---|---|---|",
    *[f"| {name} | `{st}` | {n} | {latest} |" for name, st, n, latest in rows],
    "",
    "Code under the MIT License; the panel, the page's data and the documentation under CC BY 4.0; "
    "the archive as the agencies published it. Cite the repository (`CITATION.cff`) with this version, "
    f"`{version}`.",
]
changes = (stage / "changes.md").read_text().rstrip()
(stage / "notes.md").write_text(f"**Changes**\n\n{changes}\n\n" + "\n".join(lines) + "\n")
print(f"notes: {len(states)} states with a page and {len(no_page)} without ({', '.join(no_page) or 'none'}), {units} units, "
      f"{manifest['unit_rows']} unit-month rows, FNA data as of {built['fns_data_as_of']}")
EOF

# --- the release ----------------------------------------------------------------
args=(--title "SNAP County Panel $version" --notes-file "$stage/notes.md" --target "$head")
[ "$DRAFT" = 1 ] && args+=(--draft)
url="$(gh release create "$tag" "${args[@]}" \
  "$stage/panel.parquet" "$stage/panel-csv.zip" "$stage/dictionary.json" "$stage/manifest.json" "$stage/fetch_log.jsonl" \
  "$stage/site-data.tar.gz" "$stage/SHA256SUMS")"
echo "$url"
[ "$DRAFT" = 1 ] && echo "draft: no tag yet; publish or delete it on GitHub"
exit 0
