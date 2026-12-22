#!/bin/zsh
# Run one blind reader: run.sh ROOT PACK MODEL, with the packs and a `venv` under ROOT.
# The reader can open its own folder and the venv, and nothing else under ROOT, in ~/repos or in past sessions'
# transcripts, and no file in the shared /tmp. It gets no project instructions, memory or connectors, and its folder's name says nothing of the pack.
# Uses the claude.ai login; refuses if an API key is set, which claude -p would bill.
set -eu
[[ -z ${ANTHROPIC_API_KEY:-}${ANTHROPIC_AUTH_TOKEN:-} ]] || { echo "an API key is set: this would bill it" >&2; exit 2; }
root=${1:A} pack=$2 model=$3
id=$(print -n "$pack $model" | shasum | cut -c1-8)
run=$root/runs/$id
[[ ! -s $run/out.json ]] || { echo "$pack $model: done already"; exit 0; }
rm -rf $run; mkdir -p $root/runs $root/logs
cp -Rc $root/$pack $run
[[ -e $root/runs/venv ]] || ln -sn ../venv $root/runs/venv 2>/dev/null || true
echo "$id\t$pack\t$model" >> $root/logs/runs.tsv
cat > $root/logs/$id.sb <<SB
(version 1)
(allow default)
(deny file-read* file-write* (subpath "$HOME/repos") (subpath "${root:h}"))
(deny file-read* (regex #"^$HOME/\.claude/projects/.*"))
(deny file-read* file-write* (regex #"^/private/tmp/[^/]+$"))
(allow file-read* file-write* (regex #"^/private/tmp/claude-[^/]*$"))
(allow file-read* (literal "${root:h}") (literal "$root") (literal "$root/runs") (literal "$root/runs/venv") (subpath "$root/venv"))
(allow file-read* file-write* (subpath "$run"))
SB
cd $run
mkdir -p work; export TMPPREFIX=$run/work/zsh  # zsh writes here-documents to /tmp otherwise, which is denied
sandbox-exec -f $root/logs/$id.sb claude -p "$(cat PROMPT.md)" --safe-mode --strict-mcp-config --tools Bash,Read,Write \
  --allowedTools Bash,Read,Write --no-session-persistence --model $model --output-format stream-json --verbose \
  </dev/null >$root/logs/$id.jsonl 2>$root/logs/$id.err || echo "$pack $model: exit $?"
[[ -s out.json ]] && echo "$pack $model: out.json" || echo "$pack $model: NO out.json"
