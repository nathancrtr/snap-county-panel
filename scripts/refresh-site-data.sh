#!/bin/bash
# Rebuild the page's data for the main checkout, so `scripts/serve.py`
# serves the page as of its HEAD. Run in the background by the
# post-merge hook after each `git pull` (scripts/git-hooks/install.sh); safe to
# run by hand.
#
# Builds in its own worktree, never the main checkout: README's chain (parse
# fns, each panel state, popest, build, site geo, site data), the state parsers
# JOBS at a time, from empty data directories. Then data/panel and data/site
# are swapped into the main checkout by rename, so a page being served never
# reads a half-written build, and the rebuilt data/interim files, abawd's
# among them, are copied over the old ones (files there from other commands
# are left alone). The panel states are docs/site/state-notes.yaml's
# keys, since `site data` refuses a state with no entry there, and the
# sources it leaves off the page by name (site/data.py NO_PAGE: Georgia, which
# has no count of persons), which are in the panel and have no entry.
#
# data/site/built-from.json records the commit and a hash of the inputs (the
# trees of src and docs, the archive commit data/raw pins, pyproject.toml,
# uv.lock, the tree of site/, so a change to the page alone is rebuilt and
# built-from.json names the commit deploy-site.sh uploads, and CITATION.cff,
# which the manifest's citation is built from, so a release PR is rebuilt and
# built-from.json names the commit release.sh tags, and .gitmodules, which
# holds the archive's address for the page's links); when HEAD's inputs hash
# the same, there is nothing to do. If HEAD moves during a build, it
# builds again. On failure the main checkout keeps its last build, a desktop
# notification names the log (on macOS), and it exits 1.
#
#   REPO=dir      the main checkout (default: the one this script is in)
#   BUILD_WT=dir  the worktree to build in (default: <REPO>/.claude/worktrees/site-build)
#   LOG_DIR=dir   default ~/Library/Logs/snap-county-panel on macOS, else
#                 ${XDG_STATE_HOME:-~/.local/state}/snap-county-panel
#   FORCE=1   rebuild even if the inputs are unchanged
#   JOBS=n    state parsers run at once (default 6)

# -E: the ERR trap reaches commands inside functions; without it a failure there exits
# without the notification.
set -Eeuo pipefail
# A git hook's environment points git at the checkout that ran it.
unset VIRTUAL_ENV GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX GIT_COMMON_DIR

if [ -z "${REPO:-}" ]; then
  # The main checkout is the parent of the git directory every worktree shares. The
  # post-merge hook runs a copy of this script from a temporary directory and passes REPO.
  common="$(git -C "$(dirname "$0")" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" \
    || { echo "set REPO to the main checkout" >&2; exit 2; }
  REPO="$(dirname "$common")"
fi
BUILD_WT="${BUILD_WT:-$REPO/.claude/worktrees/site-build}"
if [ -z "${LOG_DIR:-}" ]; then
  if [ -d "$HOME/Library/Logs" ]; then
    LOG_DIR="$HOME/Library/Logs/snap-county-panel"
  else
    LOG_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/snap-county-panel"
  fi
fi
FORCE="${FORCE:-0}"
JOBS="${JOBS:-6}"
LOCK="$BUILD_WT.lock"

mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/site-refresh-$(date +%Y-%m-%d).log"
exec >>"$LOG" 2>&1

# One refresh at a time. A refresh started while another runs exits; the
# running one checks HEAD again when it finishes. A lock whose process is gone
# (killed, or the machine slept through a reboot) is taken over.
# The lock sits beside the build worktree, whose folder a fresh clone does not have yet.
mkdir -p "$(dirname "$LOCK")"
if ! mkdir "$LOCK" 2>/dev/null; then
  holder="$(cat "$LOCK/pid" 2>/dev/null || true)"
  if [ -n "$holder" ] && kill -0 "$holder" 2>/dev/null; then
    echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) a refresh is already running (pid $holder); it rebuilds if HEAD moved"
    exit 0
  fi
  echo "taking over the lock of pid ${holder:-unknown}, which is no longer running"
  rm -rf "$LOCK"
  mkdir "$LOCK"
fi
echo $$ >"$LOCK/pid"
trap 'rm -rf "$LOCK"' EXIT

notify_failure() {
  command -v osascript >/dev/null || return 0
  osascript -e "display notification \"Site data refresh failed; the page keeps its last build. See $LOG\" with title \"snap-county-panel\"" || true
}
trap 'echo "FAILED at line $LINENO"; notify_failure' ERR

inputs_of() {
  git -C "$REPO" rev-parse "$1:src" "$1:data/raw" "$1:docs" "$1:pyproject.toml" "$1:uv.lock" "$1:site" "$1:CITATION.cff" "$1:.gitmodules" \
    | shasum | cut -c1-40
}

built_inputs() {
  sed -n 's/.*"inputs": "\([0-9a-f]*\)".*/\1/p' "$REPO/data/site/built-from.json" 2>/dev/null || true
}

while :; do
  target="$(git -C "$REPO" rev-parse HEAD)"
  inputs="$(inputs_of "$target")"
  echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) refresh $REPO at ${target:0:7} (inputs ${inputs:0:7}, force $FORCE)"
  if [ "$FORCE" != "1" ] && [ "$(built_inputs)" = "$inputs" ]; then
    echo "inputs unchanged since the build on file; nothing to do"
    break
  fi

  start=$(date +%s)
  [ -d "$BUILD_WT" ] || git -C "$REPO" worktree add --quiet --detach "$BUILD_WT" "$target"
  # The build worktree carries no work of its own.
  git -C "$BUILD_WT" checkout --quiet --force --detach "$target"
  # data/raw is the archive submodule; a worktree starts with it empty. Populate it
  # at the commit HEAD pins, borrowing objects from the main checkout's copy.
  archive_ref="$(git -C "$REPO" rev-parse --path-format=absolute --git-common-dir)/modules/data/raw"
  # A module cloned before .gitmodules moved the archive keeps its old origin; sync it first.
  git -C "$BUILD_WT" submodule sync --quiet data/raw
  if [ -d "$archive_ref" ]; then
    git -C "$BUILD_WT" submodule update --init --quiet --reference "$archive_ref" data/raw
  else
    git -C "$BUILD_WT" submodule update --init --quiet data/raw
  fi
  rm -rf "$BUILD_WT/data/interim" "$BUILD_WT/data/panel" "$BUILD_WT/data/site" "$BUILD_WT/data/.parse-logs"
  cd "$BUILD_WT"
  uv sync --quiet

  states="$(grep -o '^[a-z][a-z]:' docs/site/state-notes.yaml | tr -d :)"
  # One per line, as xargs reads them below.
  no_page="$(uv run python -c 'from snap_panel.site.data import NO_PAGE; print(*NO_PAGE, sep="\n")')"
  [ -z "$no_page" ] || states="$states
$no_page"
  uv run snap-panel parse fns
  mkdir -p data/.parse-logs
  # Each parser writes only data/interim/<st>.parquet (and <st>_mechanism.parquet).
  parse_rc=0
  printf '%s\n' "$states" | xargs -P "$JOBS" -I{} sh -c 'uv run snap-panel parse {} >data/.parse-logs/{}.log 2>&1' || parse_rc=$?
  for st in $states; do echo "--- parse $st"; cat "data/.parse-logs/$st.log"; done
  if [ "$parse_rc" != 0 ]; then
    echo "a state parser failed (xargs $parse_rc)"
    false
  fi
  uv run snap-panel parse popest
  uv run snap-panel parse fns-county   # FNA's county counts, beside each county's own (site/fna_county.py)
  uv run snap-panel parse abawd   # the waiver ends the state pages draw (clock.py)
  uv run snap-panel build
  uv run snap-panel site geo
  uv run snap-panel site data
  printf '{"commit": "%s", "inputs": "%s", "built_at": "%s"}\n' \
    "$target" "$inputs" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >data/site/built-from.json

  mkdir -p "$REPO/data/interim"
  cp -p data/interim/* "$REPO/data/interim/"
  for d in panel site; do
    rm -rf "data/old-$d"
    [ -e "$REPO/data/$d" ] && mv "$REPO/data/$d" "data/old-$d"
    mv "data/$d" "$REPO/data/$d"
    rm -rf "data/old-$d"
  done
  echo "built ${target:0:7} in $(( $(date +%s) - start ))s; data/panel and data/site swapped into $REPO"

  [ "$(git -C "$REPO" rev-parse HEAD)" = "$target" ] && break
  echo "HEAD moved during the build; building again"
done
