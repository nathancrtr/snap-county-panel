#!/bin/bash
# Deploy the page to Cloudflare as a Worker with static assets (no script),
# from a checkout's own build.
#
#   scripts/deploy-site.sh [--production] [--repo <checkout>] [--dry-run]
#
# The page is site/ (HTML, CSS, ES modules) reading data/site/ at
# ../data/site/, so the upload is the two directories at those paths under
# public/, with a redirect from / to /site/, and deploy/wrangler.jsonc beside
# it. The uploaded copy of data/site/manifest.json gains `links.deployed`, so
# the page links GitHub without asking for a local copy (the checkout's own
# manifest is not changed). Where the Worker answers (workers.dev, a custom domain) is set in that
# config, not here.
#
# Without --production the build is uploaded as a new version under the
# preview alias, https://preview-snap-county-panel.<account>.workers.dev,
# which anyone with the address can read (since 2026-12-02; the Worker's
# other hostnames stay behind Cloudflare Access); it is not deployed, and
# every response carries `X-Robots-Tag: noindex`. --production deploys it as
# the live page, without the noindex header.
#
# Checked before anything is uploaded:
#   - site/ has no change against HEAD, and HEAD is on origin;
#   - data/site/built-from.json names HEAD, so the data is what the code at
#     HEAD builds (scripts/refresh-site-data.sh writes it);
#   - data/site/manifest.json's links name the archive on GitHub at the commit
#     HEAD pins, and the code repository at HEAD, where the page's source-file
#     and methods links go;
#   - --production only: HEAD is origin/main.
# --dry-run assembles the upload directory, prints its path and size, and
# stops. Needs `npx wrangler login` once on the Mac.
#
# An upload names its Cloudflare account explicitly: CLOUDFLARE_ACCOUNT_ID, or
# the first line of ~/.config/snap-county-panel/cloudflare-account-id (kept out
# of the repository). Without one it stops before anything else, so a wrangler
# login that sees other accounts (a work login, say) can never receive the page
# by wrangler choosing for it. A dry run needs no account.

set -euo pipefail

# The main checkout: the parent of the git directory every worktree of this clone shares.
REPO="${REPO:-$(dirname "$(git -C "$(dirname "$0")" rev-parse --path-format=absolute --git-common-dir)")}"
PRODUCTION=0
DRY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --production) PRODUCTION=1 ;;
    --repo) REPO="$2"; shift ;;
    --dry-run) DRY=1 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done

die() { echo "deploy-site: $*" >&2; exit 1; }

if [ "$DRY" = 0 ]; then
  account_file="${XDG_CONFIG_HOME:-$HOME/.config}/snap-county-panel/cloudflare-account-id"
  if [ -z "${CLOUDFLARE_ACCOUNT_ID:-}" ] && [ -f "$account_file" ]; then
    CLOUDFLARE_ACCOUNT_ID="$(head -n 1 "$account_file" | tr -d '[:space:]')"
  fi
  [ -n "${CLOUDFLARE_ACCOUNT_ID:-}" ] \
    || die "no Cloudflare account named: set CLOUDFLARE_ACCOUNT_ID or write it to $account_file"
  [[ "$CLOUDFLARE_ACCOUNT_ID" =~ ^[0-9a-f]{32}$ ]] \
    || die "CLOUDFLARE_ACCOUNT_ID is not a 32-character hex account ID: '$CLOUDFLARE_ACCOUNT_ID'"
  export CLOUDFLARE_ACCOUNT_ID
fi

head="$(git -C "$REPO" rev-parse HEAD)"
git -C "$REPO" diff --quiet HEAD -- site || die "site/ has changes against HEAD in $REPO"
git -C "$REPO" fetch -q origin
git -C "$REPO" branch -r --contains "$head" | grep -q . || die "HEAD $head is not on origin"
if [ "$PRODUCTION" = 1 ]; then
  [ "$head" = "$(git -C "$REPO" rev-parse origin/main)" ] || die "--production needs HEAD at origin/main"
fi
config="$(cd "$(dirname "$0")/.." && pwd)/deploy/wrangler.jsonc"
[ -f "$config" ] || die "no $config"
built="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["commit"])' "$REPO/data/site/built-from.json")" \
  || die "no data/site/built-from.json in $REPO"
[ "$built" = "$head" ] || die "data/site is built from $built, not HEAD $head"
# The deploy holds no data/raw and no docs, so the page's source-file links go to the archive
# on GitHub at the commit manifest.json names, and the methods link to the code repository at
# the commit the build was made from, HEAD, which is on origin (checked above), so the methods
# a reader opens are the ones that describe the numbers on the page (docs/site/design.md,
# *Links out of the page*). Without both, or at another commit, they would print with no link
# or lead elsewhere.
pinned="$(git -C "$REPO" rev-parse HEAD:data/raw)" || die "HEAD pins no archive commit at data/raw"
python3 -c '
import json, sys
links = json.load(open(sys.argv[1])).get("links") or {}
ok = ((links.get("code") or "").endswith(f"/blob/{sys.argv[3]}/")
      and (links.get("archive") or "").endswith(f"/blob/{sys.argv[2]}/"))
sys.exit(0 if ok else 1)' "$REPO/data/site/manifest.json" "$pinned" "$head" \
  || die "data/site/manifest.json's links do not name the code repository at HEAD $head and the archive at the commit HEAD pins, $pinned"

out="$(mktemp -d "${TMPDIR:-/tmp}/snap-site-deploy.XXXXXX")"
pub="$out/public"
mkdir -p "$pub/data"
cp -R "$REPO/site" "$pub/site"
cp -R "$REPO/data/site" "$pub/data/site"
# The deploy says it is the deploy, in its own copy of the manifest the page already reads, so
# the page asks for no local copy and makes no request outside site/ and data/site/.
python3 -c '
import json, sys
p = sys.argv[1]
m = json.load(open(p, encoding="utf-8"))
m["links"]["deployed"] = True
open(p, "w", encoding="utf-8").write(json.dumps(m, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n")' \
  "$pub/data/site/manifest.json" || die "could not mark the uploaded manifest as the deploy's"
printf '/ /site/ 302\n' > "$pub/_redirects"
if [ "$PRODUCTION" = 0 ]; then
  printf '/*\n  X-Robots-Tag: noindex\n' > "$pub/_headers"
fi
cp "$config" "$out/wrangler.jsonc"
files="$(find "$pub" -type f | wc -l | tr -d ' ')"
echo "deploy-site: $pub, $files files, $(du -sh "$pub" | cut -f1), built from ${head:0:7}"
[ "$files" -le 20000 ] || die "$files files, over the 20,000 a Worker's assets may hold"
big="$(find "$pub" -type f -size +25M)"
[ -z "$big" ] || die "files over 25 MiB: $big"
[ "$DRY" = 1 ] && exit 0

# Run from the upload directory, so wrangler reads only the config copied there.
cd "$out"
if [ "$PRODUCTION" = 1 ]; then
  npx --yes wrangler deploy --config "$out/wrangler.jsonc" --message "site from ${head:0:7}"
else
  npx --yes wrangler versions upload --config "$out/wrangler.jsonc" --preview-alias preview \
    --message "preview of ${head:0:7}"
fi
