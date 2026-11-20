#!/bin/bash
# Install or update the repo's local git hooks. Hooks live in the repo's shared
# hooks directory, which git does not version; run again after changing one.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
hooks="$(git -C "$here" rev-parse --path-format=absolute --git-common-dir)/hooks"
mkdir -p "$hooks"
for hook in post-merge pre-push; do
  install -m 755 "$here/$hook" "$hooks/$hook"
  echo "installed $hooks/$hook"
done
