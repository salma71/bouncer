#!/usr/bin/env bash
# Real workers, a real bug. Needs `claude` installed and logged in (adds a second vendor if `codex` is installed).
# This spends a little money: one cheap Sonnet run and one Sonnet review.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
if [ -z "${BOUNCER:-}" ]; then
  if command -v bouncer >/dev/null 2>&1; then BOUNCER=bouncer
  else export PYTHONPATH="$HERE/../../src${PYTHONPATH:+:$PYTHONPATH}"; BOUNCER="python3 -m bouncer.cli"; fi
fi
WORK=$(mktemp -d)
cp -R "$HERE/buggy/." "$WORK/" && cp "$HERE/briefs/fix-add.md" "$WORK/"
cd "$WORK" && git init -q && git add . && git commit -qm init

say() { printf '\n\033[1m$ %s\033[0m\n' "$*"; }
b() { say "bouncer $*"; $BOUNCER "$@"; }

b init
b doctor
echo; echo "--- 1. The agent picks the cheap worker at low effort and lets it edit"
b run --label fix-add --worker claude-sonnet-5-5 --effort low --write --why "one-line fix" --prompt-file fix-add.md
say "git diff"; git --no-pager diff | grep -v '^index'
echo; echo "--- 2. Checks first, then the Sonnet reviewer with an Opus advisor"
b verify fix-add
echo; echo "--- 3. Cost and the log"
b cost
b logs fix-add --tail 3
