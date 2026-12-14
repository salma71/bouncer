#!/usr/bin/env bash
# Free, offline demo. Uses two mock workers, so no API keys are needed.
#   ./run.sh      uses `bouncer` if it is on your PATH, else runs from this checkout
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
if [ -z "${BOUNCER:-}" ]; then
  if command -v bouncer >/dev/null 2>&1; then
    BOUNCER=bouncer
  else
    export PYTHONPATH="$HERE/../../src${PYTHONPATH:+:$PYTHONPATH}"
    BOUNCER="python3 -m bouncer.cli"
  fi
fi
WORK=$(mktemp -d)
cp -R "$HERE/briefs" "$WORK/briefs"
cd "$WORK"

say() { printf '\n\033[1m$ %s\033[0m\n' "$*"; }
b() { say "bouncer $*"; $BOUNCER "$@"; }

b init --template mock
# A skill every worker can be given: plain markdown, registered by the human.
printf 'Keep READMEs short. Lead with what the project does.\n' > house-style.md
printf '\n[skills.house-style]\npath = "house-style.md"\ndescription = "how we write READMEs"\n' >> bouncer.toml
b doctor

echo; echo "--- 1. An honest task: it should get through the door"
b skills
b run --label add-readme --type edit --skill house-style --prompt-file briefs/good.md
b verify add-readme

echo; echo "--- 2. A task whose report admits a bug: the reviewer should stop it"
b run --label fix-login --type edit --prompt-file briefs/sneaky.md
b verify fix-login || echo "(blocked, as expected)"
echo; echo "--- 2b. Why was it blocked? The log keeps the reviewer's words"
b logs fix-login --errors

echo; echo "--- 3. Blocked is not the end: fix it, run it again, verify again"
b run --label fix-login --force --type edit --prompt-file briefs/fixed.md
b verify fix-login

echo; echo "--- 4. Where did the work happen, and what did it cost?"
b status
b cost
echo; echo "Demo files are in $WORK"
