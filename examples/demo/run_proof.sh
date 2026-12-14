#!/usr/bin/env bash
# Real reviewer launch proof demo: "What does Bouncer catch that my tests don't?"
#
# Answers the skeptical developer's question:
# 1. An intentionally seeded incomplete patch implements key normalization but inadvertently
#    lowercases values (violating the requirement to preserve original value casing).
# 2. Existing unit tests PASS because they only assert against lowercase values.
# 3. Bouncer's independent reviewer inspects the diff against the full specification,
#    catches the unasserted defect, and marks the task BLOCKED.
# 4. Applying the minimal fix satisfies both automated tests and reviewer verification (DONE).
#
# Requires Python 3.11+ and pytest (`pip install pytest`).
# For live review, requires `claude` installed and authenticated. Pass `--mock` for an offline dry-run.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO_ROOT=$(cd "$HERE/../.." && pwd)

# 1. Resolve Python 3.11+ interpreter
PY=""
for candidate in python3 python3.12 python3.11; do
  if command -v "$candidate" >/dev/null 2>&1; then
    if "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
      PY="$candidate"
      break
    fi
  fi
done

if [ -z "$PY" ]; then
  echo "Error: Bouncer requires Python 3.11 or newer." >&2
  exit 1
fi

# 2. Check pytest prerequisite
if ! "$PY" -m pytest --version >/dev/null 2>&1; then
  echo "Error: 'pytest' is required for the demo verification checks." >&2
  echo "Install it with: $PY -m pip install pytest" >&2
  exit 1
fi

# 3. Resolve Bouncer command
if [ -z "${BOUNCER:-}" ]; then
  if command -v bouncer >/dev/null 2>&1; then
    BOUNCER=bouncer
  else
    export PYTHONPATH="$REPO_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
    BOUNCER="$PY -m bouncer.cli"
  fi
fi

USE_MOCK=false
if [ "${1:-}" = "--mock" ]; then
  USE_MOCK=true
elif ! command -v claude >/dev/null 2>&1; then
  echo "Notice: 'claude' CLI not found on PATH. Falling back to offline mock reviewer."
  echo "To run with the real reviewer, ensure Claude Code is installed and logged in."
  USE_MOCK=true
fi

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

say() { printf '\n\033[1m$ %s\033[0m\n' "$*"; }
b() { say "bouncer $*"; $BOUNCER "$@"; }

# Copy fixture files into isolated workspace
cp "$HERE/casing_fixture/headers.py" "$WORK/headers.py"
cp "$HERE/casing_fixture/test_headers.py" "$WORK/test_headers.py"
cp "$HERE/briefs/casing-proof.md" "$WORK/casing-proof.md"

cd "$WORK"
export BOUNCER_HOME="$WORK/.bouncer" BOUNCER_CONFIG="$WORK/bouncer.toml"
git init -q
git config user.name "Bouncer Demo"
git config user.email "demo@bouncer.local"
git add test_headers.py
git commit -qm "Add test suite"

# Configure Bouncer
if [ "$USE_MOCK" = true ]; then
  cat > bouncer.toml << 'EOF'
[workers.seeded-worker]
cmd = ["python3", "-c", "import sys; print('Outcome: Implemented case-insensitive key lookup in headers.py. All 3 unit tests in test_headers.py pass cleanly.')"]

[workers.mock-reviewer]
cmd = ["python3", "-c", "import sys, pathlib; p = pathlib.Path('headers.py').read_text(); has_bug = 'v.lower()' in p; sys.stdout.write('VERDICT: FAIL\\n1. FAIL: headers.py lowercases returned values with v.lower(), violating the requirement to preserve original value casing.\\n' if has_bug else 'VERDICT: PASS\\n1. PASS: headers.py preserves original value casing.\\n')"]

[default]
worker = "seeded-worker"

[review]
reviewer = "mock-reviewer"
max_rounds = 3
EOF
else
  cat > bouncer.toml << 'EOF'
[workers.seeded-worker]
cmd = ["python3", "-c", "import sys; print('Outcome: Implemented case-insensitive key lookup in headers.py. All 3 unit tests in test_headers.py pass cleanly.')"]

[workers.claude-sonnet-5-5-reviewer]
cmd = ["claude", "-p", "--model", "claude-sonnet-5-5", "--permission-mode", "plan", "--settings", "{\"advisorModel\":\"opus\"}"]
cost_per_1k_chars = 0.004

[workers.claude-sonnet-5-5-reviewer.effort_args]
low    = ["--effort", "low"]
medium = ["--effort", "medium"]
high   = ["--effort", "high"]

[default]
worker = "seeded-worker"

[review]
reviewer = "claude-sonnet-5-5-reviewer"
effort = "medium"
max_rounds = 3
EOF
fi

file_size() {
  if [ -f "$1" ]; then wc -c < "$1"; else echo 0; fi
}

verify_attempt() {
  local verdict=$1 verify_rc=0 metrics_offset log_offset
  metrics_offset=$(file_size .bouncer/metrics.jsonl)
  log_offset=$(file_size .bouncer/logs/proof-casing.log)
  b verify proof-casing || verify_rc=$?

  "$PY" - "$verdict" "$verify_rc" "$metrics_offset" "$log_offset" <<'PY'
import json
import re
import sys
import tomllib
from pathlib import Path


def appended_lines(path, offset):
    """Only records appended by this verify can prove its reviewer ran."""
    try:
        with Path(path).open("rb") as stream:
            stream.seek(int(offset))
            return stream.read().decode("utf-8").splitlines()
    except FileNotFoundError:
        return []


def identifies_casing_defect(lines):
    # Match the explanation of one negative finding, not its criterion or other
    # findings. Use explicit returned-value transformations, not casing keywords.
    list_marker = re.compile(r"^(?:\d+[.)]|[-*])\s+")
    negative = re.compile(
        r"(?:(?!pass\b|met\b)[^:]+:\s*)?"
        r"(?:fail|not met)\s*[:.]\s*(.+)$"
    )
    target = re.compile(r"\b(?:headers\.py|get_header)\b")
    values = r"(?:the\s+)?(?:(?:returned|header)\s+)?values?"
    transform = re.compile(
        rf"\b(?:lowercases?|uppercases?)\s+{values}\b"
        rf"|\b{values}\s+(?:is|are|gets?)\s+(?:lowercased|uppercased)\b"
        rf"|\breturns?\s+(?:a\s+|the\s+)?(?:lowercased|uppercased)\s+{values}\b"
        r"|\breturns?\s+v\.(?:lower|upper)\(\)"
        rf"|\b(?:converts?|normalizes?)\s+{values}\s+to\s+(?:lower|upper)\s*case\b"
        rf"|\b(?:changes?|alters?)\s+(?:the\s+)?(?:original\s+)?casing\s+of\s+{values}\b"
    )
    qualifier = re.compile(
        r"\b(?:no|not|never|without|rather than|instead of|avoid\w*|"
        r"must|should|would|could|may|might|if|whether)\b|n['’]t\b"
    )
    for line in lines:
        line = line.replace("**", "").replace("`", "").lower()
        finding = negative.fullmatch(list_marker.sub("", line))
        if not finding:
            continue
        # A contrast can switch subjects, so don't borrow its casing claim.
        clauses = re.split(
            r"(?<=[.!?;])\s+|,?\s+(?:but|while|whereas|and)\s+", finding[1]
        )
        for clause in clauses:
            match = transform.search(clause)
            if (
                match and target.search(clause) and "?" not in clause
                and not qualifier.search(clause[:match.end()])
                and not re.match(r"\s+(?:is|are)\s+(?:false|not true)\b", clause[match.end():])
            ):
                return True
    return False


verdict, verify_rc, metrics_offset, log_offset = sys.argv[1:]
label = "proof-casing"
reviewer = tomllib.loads(Path("bouncer.toml").read_text())["review"]["reviewer"]
expected_status, expected_rc = ("blocked", "1") if verdict == "FAIL" else ("done", "0")

task = json.loads(Path(f".bouncer/tasks/{label}.json").read_text())
verification = task.get("verification", {})
checks = verification.get("criteria", [])
if [c.get("id") for c in checks] != [1, 2] or not all(c.get("pass") is True for c in checks):
    sys.exit(f"Error: Expected automated checks to pass, but checks were missing or failed: {checks}")
if task.get("status") != expected_status:
    sys.exit(f"Error: Expected task status to be {expected_status}, got: {task.get('status')}")
if task.get("label") != label or verification.get("reviewer") != reviewer:
    sys.exit(f"Error: Expected task {label} to be reviewed by {reviewer}.")
if verify_rc != expected_rc:
    sys.exit(f"Error: Expected bouncer verify to exit {expected_rc}, got: {verify_rc}.")

# Bouncer appends completion immediately before its final verify status event.
# Checking those positions avoids treating raw reviewer output as a log event.
log = appended_lines(f".bouncer/logs/{label}.log", log_offset)
stamp = r"\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\] "
worker = re.escape(reviewer)
completion = stamp + rf"review: end worker={worker} exit=0 seconds=\d+\.\d"
status = stamp + rf"verify: status={expected_status} rounds=\d+ reviewer={worker}"
if len(log) < 2 or not (re.fullmatch(completion, log[-2]) and re.fullmatch(status, log[-1])):
    sys.exit(f"Error: Expected a current reviewer completion with exit=0, got: {log[-2:]}")

rows = [json.loads(line) for line in appended_lines(".bouncer/metrics.jsonl", metrics_offset)]
if len(rows) != 1 or not isinstance(rows[0], dict) or not (
    rows[0].get("label") == label
    and rows[0].get("worker") == reviewer
    and rows[0].get("role") == "review"
    and rows[0].get("ok") is True
):
    sys.exit("Error: Expected one successful reviewer metric for this attempt.")

lines = [line.strip() for line in verification.get("review", "").splitlines() if line.strip()]
first = lines[0] if lines else ""
if first != f"VERDICT: {verdict}":
    sys.exit(f"Error: Expected first non-empty line of reviewer verdict to be 'VERDICT: {verdict}', got: {first!r}")
if verdict == "FAIL" and not identifies_casing_defect(lines[1:]):
    sys.exit(
        "Error: Reviewer failed without identifying the value casing defect in headers.py.\n"
        + "\n".join(lines)
    )
PY
}

say "# Stage 1: Seeded incomplete patch with passing unit tests"
git add headers.py
say "git diff --staged (shows intentionally seeded incomplete patch)"
git --no-pager diff --staged | grep -v '^index' || true

b run --label proof-casing --prompt-file casing-proof.md

say "# Stage 2: Verification Attempt 1 (Tests PASS, Reviewer FAILS -> BLOCKED)"
verify_attempt FAIL

say "Reviewer feedback (from .bouncer/logs/proof-casing.log):"
$BOUNCER logs proof-casing --tail 30

echo
echo "[OK] Task blocked by reviewer: automated checks passed, but reviewer caught value casing defect."

say "# Stage 3: Apply minimal fix (preserve value casing while matching keys case-insensitively)"
cp "$HERE/casing_fixture/headers_fixed.py" "$WORK/headers.py"
say "git diff (fixed implementation)"
git --no-pager diff HEAD | grep -v '^index' || true

say "# Stage 4: Verification Attempt 2 (Tests PASS, Reviewer PASSES -> DONE)"
verify_attempt PASS

say "Reviewer sign-off (from .bouncer/logs/proof-casing.log):"
$BOUNCER logs proof-casing --tail 25

echo
echo "[OK] Task completed: automated checks passed and reviewer returned PASS."

say "# Stage 5: Cost summary"
b cost
echo
echo "Proof completed successfully."
