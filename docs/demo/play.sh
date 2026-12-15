#!/usr/bin/env bash
# Plays examples/demo/run_story.sh at a readable pace for the README recording.
# The demo itself is unchanged: scripted mock worker and mock reviewer, offline.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
export TMPDIR=/tmp
cd "$ROOT"
bash examples/demo/run_story.sh 2>&1 | python3 -I "$HERE/pace.py"
