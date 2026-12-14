"""Offline regression test proving the launch proof demo fixture reproduces the testing gap.

Proves:
1. The demo's configured checks pass on the deliberately seeded incomplete patch
   because existing unit tests miss the casing preservation requirement.
2. A separate reference assertion (not part of reviewer input or demo checks) fails
   on the incomplete patch and passes after the fix.
3. The reference assertion and test strings are not leaked into the brief's checks or evidence,
   and fixture files contain no defect explanations or spoilers.
4. Check 2 (`git diff --quiet HEAD -- test_headers.py`) reliably catches both staged
   and unstaged modifications to the test file.
5. The rerunnable demo script runs offline under `--mock` and exhibits the full
   checks PASS -> reviewer FAIL -> blocked -> fix -> checks PASS -> reviewer PASS -> done flow.
6. Negative paths: `run_proof.sh` rejects false successes from failed checks, invalid
   findings, or missing and unsuccessful review evidence.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from bouncer import cli

ROOT = Path(__file__).resolve().parents[1]
DEMO_DIR = ROOT / "examples" / "demo"
FIXTURE_DIR = DEMO_DIR / "casing_fixture"


def _load_module_from_file(module_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_fixture_files_exist_and_are_valid():
    assert (FIXTURE_DIR / "headers.py").exists()
    assert (FIXTURE_DIR / "headers_fixed.py").exists()
    assert (FIXTURE_DIR / "test_headers.py").exists()
    assert (FIXTURE_DIR / "README.md").exists()
    assert (DEMO_DIR / "briefs" / "casing-proof.md").exists()
    assert (DEMO_DIR / "run_proof.sh").exists()


def test_fixture_docstrings_contain_no_defect_spoilers():
    """Ensure the reviewed fixture files do not reveal the bug or give away the answer to the reviewer."""
    for filename in ("headers.py", "test_headers.py", "headers_fixed.py"):
        content = (FIXTURE_DIR / filename).read_text().lower()
        for spoiler in ("deliberately incomplete", "seeded", "defect", "blind spot", "notice what is missing", "corrupt"):
            assert spoiler not in content, f"Spoiler '{spoiler}' found in {filename}"


def test_incomplete_patch_passes_demo_checks_but_fails_reference_assertion(tmp_path):
    """Proves the core gap: demo checks pass on incomplete patch, but reference assertion fails."""
    # 1. Test incomplete patch
    mod_incomplete = _load_module_from_file("headers_incomplete", FIXTURE_DIR / "headers.py")

    # Demo check 1: pytest on test_headers.py passes
    test_run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", str(FIXTURE_DIR / "test_headers.py")],
        capture_output=True,
        text=True,
        cwd=str(FIXTURE_DIR),
    )
    assert test_run.returncode == 0, f"Demo tests should pass on incomplete patch: {test_run.stderr}"
    assert "3 passed" in test_run.stdout

    # Separate reference assertion: verifies preserving original casing in returned values
    headers_sample = {
        "Authorization": "Bearer SecretTokenKey-12345",
        "X-Request-ID": "Req_AbCd_99",
    }

    # On incomplete patch, value casing is corrupted to lowercase
    corrupted_auth = mod_incomplete.get_header(headers_sample, "authorization")
    assert corrupted_auth == "bearer secrettokenkey-12345"

    with pytest.raises(AssertionError):
        # This is the separate reference assertion that catches the gap
        assert corrupted_auth == "Bearer SecretTokenKey-12345"

    # 2. Test fixed patch directly under subprocess pytest
    fixed_test_dir = tmp_path / "fixed_test"
    fixed_test_dir.mkdir()
    shutil.copy(FIXTURE_DIR / "headers_fixed.py", fixed_test_dir / "headers.py")
    shutil.copy(FIXTURE_DIR / "test_headers.py", fixed_test_dir / "test_headers.py")

    test_run_fixed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "test_headers.py"],
        capture_output=True,
        text=True,
        cwd=str(fixed_test_dir),
    )
    assert test_run_fixed.returncode == 0, f"Demo tests must pass on fixed implementation: {test_run_fixed.stderr}"
    assert "3 passed" in test_run_fixed.stdout

    # Separate reference assertion now passes
    mod_fixed = _load_module_from_file("headers_fixed_isolated", fixed_test_dir / "headers.py")
    fixed_auth = mod_fixed.get_header(headers_sample, "authorization")
    assert fixed_auth == "Bearer SecretTokenKey-12345"
    assert mod_fixed.get_header(headers_sample, "x-request-id") == "Req_AbCd_99"


def test_reference_assertion_is_not_part_of_reviewer_input_or_demo_checks():
    """Verify clean separation: reviewer brief must not contain reference test or automated check for it."""
    brief_text = (DEMO_DIR / "briefs" / "casing-proof.md").read_text()
    criteria = cli.parse_criteria(brief_text)

    assert len(criteria) == 2
    # Ensure automated checks only cover pytest and untouched test file (including staged changes)
    assert criteria[0]["cmd"] == "python3 -m pytest -q"
    assert criteria[1]["cmd"] == "git diff --quiet HEAD -- test_headers.py"

    # Ensure reference test values and secrets are not leaked into the brief
    for needle in ("Bearer", "SecretTokenKey", "Req_AbCd", "headers_sample"):
        assert needle not in brief_text


def test_check_catches_staged_edits_to_test_file(tmp_path):
    """Verify that comparing against HEAD catches staged modifications that plain 'git diff' misses."""
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@bouncer.local"], cwd=repo, check=True)

    tf = repo / "test_headers.py"
    tf.write_text("def test_one(): pass\n")
    subprocess.run(["git", "add", "test_headers.py"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)

    # Modify test file and stage it
    tf.write_text("def test_one(): pass\ndef test_two(): pass\n")
    subprocess.run(["git", "add", "test_headers.py"], cwd=repo, check=True)

    # Without HEAD: returns 0 (misses staged changes!)
    r_no_head = subprocess.run(["git", "diff", "--quiet", "--", "test_headers.py"], cwd=repo).returncode
    assert r_no_head == 0

    # With HEAD: returns 1 (correctly catches staged modifications)
    r_with_head = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "test_headers.py"], cwd=repo).returncode
    assert r_with_head == 1


def _run_mock(tmp_path, *, reviewer=None, break_checks=False, after_verify="", attempt=1):
    script = DEMO_DIR / "run_proof.sh"
    if reviewer is not None or break_checks:
        content = script.read_text().replace(
            'HERE=$(cd "$(dirname "$0")" && pwd)', f'HERE="{DEMO_DIR}"'
        )
        if reviewer is not None:
            cmd = json.dumps([sys.executable, "-c", reviewer])
            content, count = re.subn(
                r"(?<=\[workers\.mock-reviewer\]\n)cmd = .*",
                lambda _: f"cmd = {cmd}",
                content,
            )
            assert count == 1
        if break_checks:
            content = content.replace(
                'cp "$HERE/casing_fixture/test_headers.py" "$WORK/test_headers.py"',
                'echo "invalid python syntax (" > "$WORK/test_headers.py"',
            )
        script = tmp_path / "run_proof.sh"
        script.write_text(content)

    bouncer = f"{sys.executable} -m bouncer.cli"
    if after_verify:
        # Run the actual CLI, then simulate losing or corrupting a piece of
        # evidence before the demo reads it.
        wrapper = tmp_path / "bouncer_wrapper.py"
        before_status = ("awaiting-verification", "blocked")[attempt - 1]
        wrapper.write_text(
            textwrap.dedent(f"""\
                import json
                import sys
                from bouncer import cli

                is_target = (sys.argv[1] == "verify"
                             and cli.load_task("proof-casing")["status"] == {before_status!r})
                rc = cli.main()
                if is_target:
                    metrics = cli.home() / "metrics.jsonl"
                    log = cli.home() / "logs" / "proof-casing.log"
                """)
            + textwrap.indent(after_verify, "    ")
            + "\nsys.exit(rc)\n"
        )
        bouncer = f"{sys.executable} {wrapper}"

    env = {
        "PATH": f"{Path(sys.executable).parent}:{os.environ.get('PATH', '')}:/usr/bin:/bin",
        "HOME": str(tmp_path),
        "BOUNCER": bouncer,
        "PYTHONPATH": str(ROOT / "src"),
    }
    return subprocess.run(
        ["bash", str(script), "--mock"],
        capture_output=True,
        text=True,
        cwd=tmp_path,
        env=env,
        timeout=60,
    )


def _assert_rejected(result, error, *, attempt=1):
    assert result.returncode != 0, result.stdout
    assert error in result.stderr, result.stderr
    assert ("[OK] Task blocked by reviewer" in result.stdout) == (attempt == 2)
    assert "[OK] Task completed" not in result.stdout
    assert "Proof completed successfully" not in result.stdout


def test_run_proof_offline_mock_execution(tmp_path):
    result = _run_mock(tmp_path)
    assert result.returncode == 0, f"{result.stderr}\n{result.stdout}"
    assert "proof-casing: blocked" in result.stdout
    assert "proof-casing: done" in result.stdout
    assert "[OK] Task blocked by reviewer" in result.stdout
    assert "[OK] Task completed" in result.stdout
    assert re.search(r"^seeded-worker \(implement\)\s+1\s", result.stdout, re.M)
    assert re.search(r"^mock-reviewer \(review\)\s+2\s", result.stdout, re.M)


def test_run_proof_accepts_recorded_finding(tmp_path):
    transcript = (ROOT / "docs/assets/launch_proof_transcript.txt").read_text()
    report = re.search(r"review: stdout \(\d+ chars\)\n(VERDICT: FAIL.*?)\n---\n", transcript, re.S)
    assert report is not None
    reviewer = (
        "from pathlib import Path\n"
        f"print({report[1]!r} if 'v.lower()' in Path('headers.py').read_text() "
        "else 'VERDICT: PASS')"
    )
    result = _run_mock(tmp_path, reviewer=reviewer)
    assert result.returncode == 0, f"{result.stderr}\n{result.stdout}"


def test_run_proof_negative_path_checks_failure(tmp_path):
    result = _run_mock(tmp_path, break_checks=True)
    _assert_rejected(result, "Expected automated checks to pass")


def test_run_proof_negative_path_reviewer_unexpected_pass(tmp_path):
    result = _run_mock(tmp_path, reviewer="print('VERDICT: PASS')")
    _assert_rejected(result, "Expected task status to be blocked")


@pytest.mark.parametrize("findings", [
    "1. PASS: headers.py preserves original value casing.\n"
    "2. FAIL: Missing default value handling.",
    "1. FAIL: headers.py preserves original value casing but does not handle defaults.",
    "1. FAIL: headers.py does not lowercase returned values; default handling is missing.",
    "1. FAIL: headers.py lowercases keys but returns the wrong default value.",
    "1. FAIL: headers.py preserves values, but utils.py lowercases returned values.",
    "1. FAIL: headers.py preserves values but utils.py lowercases returned values.",
    "1. PASS: FAIL: headers.py lowercases returned values.",
])
def test_run_proof_rejects_unrelated_or_negated_casing_finding(tmp_path, findings):
    report = "VERDICT: FAIL\n" + findings
    result = _run_mock(tmp_path, reviewer=f"print({report!r})")
    _assert_rejected(result, "without identifying the value casing defect in headers.py")


def test_run_proof_rejects_malformed_verdict(tmp_path):
    result = _run_mock(tmp_path, reviewer="print('FAIL: missing configuration value')")
    _assert_rejected(result, "Expected first non-empty line of reviewer verdict")


def test_run_proof_rejects_nonzero_reviewer_with_valid_verdict(tmp_path):
    report = "VERDICT: FAIL\n1. FAIL: headers.py lowercases returned values."
    result = _run_mock(tmp_path, reviewer=f"print({report!r}); raise SystemExit(7)")
    _assert_rejected(result, "Expected a current reviewer completion with exit=0")
    # Bouncer's completion event proves the subprocess actually exited nonzero.
    assert "review: end worker=mock-reviewer exit=7" in result.stderr
    assert "(VERDICT: FAIL)" in result.stderr


@pytest.mark.parametrize(("attempt", "fault", "error"), [
    (1, "metrics.unlink()", "Expected one successful reviewer metric"),
    (1, "log.unlink()", "Expected a current reviewer completion"),
    (1, "drop_completion", "Expected a current reviewer completion"),
    (1, "bad_exit", "Expected a current reviewer completion"),
    (2, "drop_metric", "Expected one successful reviewer metric"),
    (2, "drop_completion", "Expected a current reviewer completion"),
    (2, "rc = 1", "Expected bouncer verify to exit 0"),
])
def test_run_proof_requires_current_attempt_evidence(tmp_path, attempt, fault, error):
    # On Attempt 2, removing just its record leaves the first attempt's intact.
    edits = {
        "drop_metric": """
            rows = metrics.read_text().splitlines(keepends=True)
            assert json.loads(rows[-1])["role"] == "review"
            metrics.write_text("".join(rows[:-1]))
        """,
        "drop_completion": """
            lines = log.read_text().splitlines(keepends=True)
            assert "review: end" in lines[-2]
            del lines[-2]
            log.write_text("".join(lines))
        """,
        "bad_exit": """
            content = log.read_text()
            event = "review: end worker=mock-reviewer exit=0 "
            assert event in content
            log.write_text(content.replace(event, event.replace("exit=0", "exit=01")))
        """,
    }
    edit = textwrap.dedent(edits.get(fault, fault)).strip()
    result = _run_mock(tmp_path, after_verify=edit, attempt=attempt)
    _assert_rejected(result, error, attempt=attempt)


@pytest.mark.parametrize(("field", "value"), [
    ("label", "other-task"),
    ("worker", "other-reviewer"),
    ("role", "implement"),
    ("ok", 1),
])
def test_run_proof_requires_exact_reviewer_metric(tmp_path, field, value):
    edit = textwrap.dedent(f"""\
        rows = metrics.read_text().splitlines(keepends=True)
        row = json.loads(rows[-1])
        row[{field!r}] = {value!r}
        metrics.write_text("".join(rows[:-1]) + json.dumps(row) + "\\n")
        """)
    _assert_rejected(
        _run_mock(tmp_path, after_verify=edit), "Expected one successful reviewer metric"
    )

