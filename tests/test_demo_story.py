"""Runs examples/demo/run_story.sh. Mock worker and mock reviewer: this tests the demo's flow, not any model."""
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "examples" / "demo" / "run_story.sh"


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash is not available")
def test_run_story_passes_and_tells_each_step(tmp_path):
    before = sorted(p.name for p in tmp_path.iterdir())
    r = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, timeout=120, cwd=tmp_path)
    out = r.stdout
    assert r.returncode == 0, out + r.stderr
    for line in (
        "== Step 1:", "== Step 2:", "== Step 3:", "== Step 4:", "== Step 5:",
        "verify is blocked by the reviewer (exit 1)",
        "task status is blocked",
        "task status is done",
        "check-approval passes (exit 0)",
        "check-approval fails after a file changed (exit 1)",
        "check-approval still fails after HEAD moved (exit 1)",
        "PASS: the bouncer story played out as expected",
    ):
        assert line in out, line
    assert "[FAIL]" not in out
    assert sorted(p.name for p in tmp_path.iterdir()) == before  # nothing written to the caller's cwd


def test_run_story_has_no_personal_paths():
    text = SCRIPT.read_text()
    assert "/Users/" not in text and "gmail" not in text
