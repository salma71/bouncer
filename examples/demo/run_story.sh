#!/usr/bin/env bash
# The bouncer story, end to end, offline, in a throwaway git repo.
#
#   1. a worker "completes" a task and the command checks pass
#   2. the reviewer catches what the checks missed, so the task is not done
#   3. a second attempt fixes it: checks pass, the reviewer approves
#   4. `bouncer approve` (needs done, binds HEAD and the tree), `check-approval` passes
#   5. change a file or move HEAD: `check-approval` fails
#
# HONEST LIMITS: the worker and the reviewer here are tiny scripts, not models. The "reviewer"
# is a regex that knows the seeded defect, so this shows that bouncer hands the patch to a
# reviewer and obeys its verdict, and how the approval gate behaves. It says nothing about
# whether a real model would catch the defect, and it does not enforce anything in CI.
#
# Needs: bash, git, Python 3.11+. No network, no API keys, no real AI CLIs.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO_ROOT=$(cd "$HERE/../.." && pwd)

PY=""
for candidate in python3 python3.12 python3.11; do
  if command -v "$candidate" >/dev/null 2>&1 &&
     "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    PY=$candidate
    break
  fi
done
if [ -z "$PY" ]; then echo "Error: Python 3.11 or newer is required." >&2; exit 2; fi
if ! command -v git >/dev/null 2>&1; then echo "Error: git is required." >&2; exit 2; fi

# Use the installed `bouncer` if there is one, else the source tree next to this script.
bn() {
  if command -v bouncer >/dev/null 2>&1; then
    bouncer "$@"
  else
    PYTHONPATH="$REPO_ROOT/src${PYTHONPATH:+:$PYTHONPATH}" "$PY" -m bouncer.cli "$@"
  fi
}

WORK=$(mktemp -d)
cleanup() { unset BOUNCER_HOME BOUNCER_CONFIG; cd / && rm -rf "$WORK"; }
trap cleanup EXIT

FAILURES=0
say() { printf '\n== %s\n' "$*"; }
note() { printf '   %s\n' "$*"; }
expect() { # expect <description> <expected rc> <actual rc>
  if [ "$2" = "$3" ]; then
    printf '   [ok]   %s (exit %s)\n' "$1" "$3"
  else
    printf '   [FAIL] %s: expected exit %s, got %s\n' "$1" "$2" "$3"
    FAILURES=$((FAILURES + 1))
  fi
}
expect_status() { # expect_status <expected status>
  local got
  got=$("$PY" -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$WORK/home/tasks/story.json")
  if [ "$got" = "$1" ]; then
    printf '   [ok]   task status is %s\n' "$got"
  else
    printf '   [FAIL] task status: expected %s, got %s\n' "$1" "$got"
    FAILURES=$((FAILURES + 1))
  fi
}

# Scripted stand-ins live outside the repo, so they never show up in the reviewed patch.
mkdir -p "$WORK/tools" "$WORK/repo"

cat > "$WORK/tools/worker.py" <<'PYEOF'
"""Scripted mock worker, not a model. Attempt 1 is subtly wrong; attempt 2 is right."""
import pathlib
import sys

sys.stdin.read()
attempt = pathlib.Path(__file__).with_name("attempt").read_text().strip()
sneaky = (
    "def get_header(h, key, default=None):\n"
    "    n = {k.lower(): v.lower() for k, v in h.items()}\n"
    "    return n.get(key.lower(), default)\n"
)
right = (
    "def get_header(h, key, default=None):\n"
    "    for k, v in h.items():\n"
    "        if k.lower() == key.lower():\n"
    "            return v\n"
    "    return default\n"
)
pathlib.Path("m.py").write_text(sneaky if attempt == "1" else right)
print("Outcome: done\nEvidence: the visible tests pass (scripted mock worker)\nGaps: none")
PYEOF

cat > "$WORK/tools/reviewer.py" <<'PYEOF'
"""Scripted mock reviewer, NOT a model: a regex that knows the seeded defect."""
import re
import sys

prompt = sys.stdin.read()
patch = ""
if "<<<BEGIN PATCH>>>\n" in prompt:
    patch = prompt.split("<<<BEGIN PATCH>>>\n", 1)[1].split("\n<<<END PATCH>>>", 1)[0]
if re.search(r"^\+.*v\.lower\(\)", patch, re.M):
    print("VERDICT: FAIL\n1. FAIL: the patch lowercases header values with v.lower(); "
          "the brief says to preserve the original value casing.")
else:
    print("VERDICT: PASS\n1. PASS: the patch matches the brief (scripted mock reviewer).")
PYEOF

cat > "$WORK/repo/m.py" <<'PYEOF'
def get_header(h, key, default=None):
    raise NotImplementedError
PYEOF
cat > "$WORK/repo/test_m.py" <<'PYEOF'
from m import get_header
h = {'Content-Type': 'application/json'}
assert get_header(h, 'content-type') == 'application/json'
assert get_header(h, 'x', 'd') == 'd'
print('ok')
PYEOF

# A throwaway git repo with its own identity; nothing global or from the caller is read or written.
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0
export PYTHONDONTWRITEBYTECODE=1  # a check must not leave __pycache__ in the workspace
cd "$WORK/repo"
git init -q
git config user.name "Bouncer Demo"
git config user.email "demo@example.invalid"
git add -A
git commit -qm "start state: stub and tests"

export BOUNCER_HOME="$WORK/home" BOUNCER_CONFIG="$WORK/repo/bouncer.toml"

say "Setup: bouncer init --template mock, then point the worker and reviewer at two tiny scripts"
bn init --template mock
sed -e 's/^worker = "mock-a"/worker = "story-worker"/' \
    -e 's/^reviewer = "mock-b"/reviewer = "story-reviewer"/' bouncer.toml > "$WORK/bouncer.toml.new"
if ! grep -q 'story-worker' "$WORK/bouncer.toml.new" || ! grep -q 'story-reviewer' "$WORK/bouncer.toml.new"; then
  echo "FAIL: could not adapt the mock template; bouncer.example.toml changed shape" >&2
  exit 1
fi
{
  cat "$WORK/bouncer.toml.new"
  printf '\n[workers.story-worker]\ncmd = ["%s", "%s/tools/worker.py"]\nwrite_cmd = ["%s", "%s/tools/worker.py"]\n' \
    "$PY" "$WORK" "$PY" "$WORK"
  printf '\n[workers.story-reviewer]\ncmd = ["%s", "%s/tools/reviewer.py"]\n' "$PY" "$WORK"
} > bouncer.toml
# bouncer.toml is untracked config; keep it out of the reviewed patch and the tree hash
printf 'bouncer.toml\n' >> .git/info/exclude
note "The worker and the reviewer are scripts, not models. This shows the flow, not review quality."

BRIEF=$'Implement get_header(h, key, default=None): case-insensitive key lookup that preserves the original value casing.\nDONE WHEN:\n1. visible tests pass [cmd: python3 test_m.py]'

say "Step 1: a worker completes the task; the command checks pass"
echo 1 > "$WORK/tools/attempt"
rc=0; bn run --label story --type edit --write --prompt "$BRIEF" --cwd . || rc=$?
expect "worker ran" 0 "$rc"
rc=0; "$PY" test_m.py >/dev/null || rc=$?
expect "the visible tests pass on the first attempt" 0 "$rc"

say "Step 2: the reviewer catches what the checks missed, so the task is NOT done"
rc=0; bn verify story || rc=$?
expect "verify is blocked by the reviewer" 1 "$rc"
expect_status blocked

say "Step 3: a second attempt fixes it; checks pass and the reviewer approves"
echo 2 > "$WORK/tools/attempt"
rc=0; bn run --label story --type edit --write --prompt "$BRIEF" --cwd . --force || rc=$?
expect "second attempt ran" 0 "$rc"
rc=0; bn verify story || rc=$?
expect "verify passes" 0 "$rc"
expect_status done

say "Step 4: a human approves the push; the approval is bound to HEAD and the tree"
rc=0; bn approve story push || rc=$?
expect "approve (the task is done)" 0 "$rc"
rc=0; bn check-approval story push || rc=$?
expect "check-approval passes" 0 "$rc"

say "Step 5: change a file, then move HEAD; the approval stops counting"
printf '# an edit made after approval\n' >> m.py
rc=0; bn check-approval story push || rc=$?
expect "check-approval fails after a file changed" 1 "$rc"
git add -A
git commit -qm "commit made after approval"
rc=0; bn check-approval story push || rc=$?
expect "check-approval still fails after HEAD moved" 1 "$rc"

echo
note "Reminder: mock worker + mock reviewer. This demonstrates the flow, not real review"
note "quality, and nothing here is enforced in CI."
if [ "$FAILURES" -eq 0 ]; then
  echo "PASS: the bouncer story played out as expected"
else
  echo "FAIL: $FAILURES expected outcome(s) did not happen"
  exit 1
fi
