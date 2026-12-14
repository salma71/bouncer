"""Static and local-execution checks for .github/workflows/bouncer-gate.yml. Offline; stdlib only (no YAML parser)."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from bouncer import cli

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
GATE = WORKFLOWS / "bouncer-gate.yml"
PY = sys.executable


def steps(path: Path) -> dict[str, str]:
    """{step name: run script} for the steps of a workflow file, without a YAML parser."""
    lines, out, name, i = path.read_text().splitlines(), {}, None, 0
    while i < len(lines):
        m = re.match(r"^\s*- name: (.+)$", lines[i])
        if m:
            name = m.group(1).strip()
        m = re.match(r"^(\s*)run: (.*)$", lines[i])
        if m and name:
            if m.group(2).strip() == "|":
                body, i = [], i + 1
                while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > len(m.group(1))):
                    body.append(lines[i])
                    i += 1
                pad = min(len(b) - len(b.lstrip()) for b in body if b.strip())
                out[name] = "\n".join(b[pad:] for b in body) + "\n"
                continue
            out[name] = m.group(2)
        i += 1
    return out


def code(path: Path) -> str:
    return "\n".join(l for l in path.read_text().splitlines() if not l.lstrip().startswith("#"))


def test_reusable_and_least_privilege():
    text = code(GATE)
    assert re.search(r"^on:\n  workflow_call:", text, re.M)
    assert re.search(r"^permissions:\n  contents: read$", text, re.M)
    assert "pull_request_target" not in text and "secrets" not in text.lower()
    for f in WORKFLOWS.glob("*.yml"):
        assert "pull_request_target" not in code(f), f
        for ref in re.findall(r"^\s*(?:- )?uses: (\S+)", f.read_text(), re.M):
            assert ref.startswith("./") or re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", ref), f"{f.name}: {ref} is not pinned to a SHA"


def test_no_expression_is_interpolated_into_shell():
    for f in WORKFLOWS.glob("*.yml"):
        for name, script in steps(f).items():
            assert "${{" not in script, f"{f.name}: step '{name}' interpolates an expression into a shell script"


def test_check_step_runs_the_tools_own_check():
    assert 'bouncer check-approval "$LABEL" "$ACTION"' in steps(GATE)["Check approval"]


def run_validate(**env):
    base = {"LABEL": "task-1", "ACTION": "push", "BOUNCER_REF": "a" * 40, "EXTRA_INSTALL": ""}
    r = subprocess.run(["bash", "-c", steps(GATE)["Validate inputs"]], capture_output=True, text=True,
                       env={"PATH": os.environ["PATH"], **base, **env})
    return r.returncode, r.stdout


@pytest.mark.parametrize("env", [
    {}, {"ACTION": "merge"}, {"ACTION": "deploy"}, {"BOUNCER_REF": "", "EXTRA_INSTALL": "pip install -e ."},
    {"LABEL": "a.b_c-9"}])
def test_validate_accepts(env):
    assert run_validate(**env)[0] == 0


@pytest.mark.parametrize("env", [
    {"LABEL": "../x"}, {"LABEL": "x y"}, {"LABEL": ""}, {"LABEL": "a" * 65}, {"LABEL": "ok\nbad"},
    {"LABEL": "$(id)"}, {"ACTION": "rm"}, {"ACTION": ""}, {"BOUNCER_REF": "main"}, {"BOUNCER_REF": "v1.0.0"},
    {"BOUNCER_REF": "a" * 39}, {"BOUNCER_REF": "A" * 40}, {"BOUNCER_REF": "a" * 40 + "\n--evil"},
    {"BOUNCER_REF": "", "EXTRA_INSTALL": ""}])
def test_validate_rejects(env):
    code, out = run_validate(**env)
    assert code == 1 and "::error::" in out


# ---- the record step and the check, run against real git checkouts
def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=cwd,
                   check=True, capture_output=True)


@pytest.fixture
def approved(tmp_path, monkeypatch):
    """An approver's checkout (A) with an approved task, and a CI-like clone (B) of the same commit."""
    a = tmp_path / "approver"
    a.mkdir()
    (a / "bouncer.toml").write_text(f'[workers.a]\ncmd = ["{PY}", "-m", "bouncer.mock_worker"]\n'
                                    f'[workers.b]\ncmd = ["{PY}", "-m", "bouncer.mock_worker"]\n'
                                    '[default]\nworker = "a"\n[review]\nreviewer = "b"\n')
    (a / ".gitignore").write_text(".bouncer/\nbouncer.toml\n")
    (a / "f.txt").write_text("x\n")
    git(a, "init", "-q")
    git(a, "add", ".gitignore", "f.txt")
    git(a, "commit", "-qm", "init")
    home = a / ".bouncer"
    monkeypatch.setenv("BOUNCER_HOME", str(home))
    monkeypatch.setenv("BOUNCER_CONFIG", str(a / "bouncer.toml"))
    monkeypatch.setenv("PYTHONPATH", str(Path(cli.__file__).parents[1]))
    brief = "x\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n"
    assert cli.main(["run", "--label", "t", "--prompt", brief, "--cwd", str(a)]) == 0
    assert cli.main(["verify", "t"]) == 0
    assert cli.main(["approve", "t", "push"]) == 0
    b = tmp_path / "ci-workspace"
    subprocess.run(["git", "clone", "-q", str(a), str(b)], check=True, capture_output=True)
    ci_home = b / ".bouncer"
    (ci_home / "tasks").mkdir(parents=True)
    (ci_home / "tasks" / "t.json").write_text((home / "tasks" / "t.json").read_text())
    monkeypatch.setenv("BOUNCER_HOME", str(ci_home))
    shutil.rmtree(a)  # the approver's machine is not there in CI
    return b


def point_record(workspace: Path, label="t"):
    env = {**os.environ, "BOUNCER_HOME": str(workspace / ".bouncer"), "LABEL": label, "GITHUB_WORKSPACE": str(workspace)}
    return subprocess.run(["bash", "-c", steps(GATE)["Point the record at this checkout"]], capture_output=True,
                          text=True, env=env)


def test_record_from_another_machine_passes_only_after_pointing_at_the_checkout(approved, capsys):
    assert cli.main(["check-approval", "t", "push"]) == 1  # the approver's cwd does not exist in CI terms
    assert point_record(approved).returncode == 0
    assert cli.main(["check-approval", "t", "push"]) == 0
    assert json.loads((approved / ".bouncer/tasks/t.json").read_text())["cwd"] == str(approved)


def test_pointed_record_still_fails_when_the_tree_or_head_differs(approved, capsys):
    point_record(approved)
    (approved / "f.txt").write_text("changed in CI\n")
    capsys.readouterr()
    assert cli.main(["check-approval", "t", "push"]) == 1
    assert "working tree changed" in capsys.readouterr().out
    git(approved, "checkout", "-q", "--", "f.txt")
    (approved / "g.txt").write_text("g\n")
    git(approved, "add", "g.txt")
    git(approved, "commit", "-qm", "new commit")
    assert cli.main(["check-approval", "t", "push"]) == 1
    assert "HEAD moved" in capsys.readouterr().out


def test_missing_record_is_reported_by_the_tool_not_hidden(approved, capsys):
    (approved / ".bouncer/tasks/t.json").unlink()
    r = point_record(approved)
    assert r.returncode == 0 and "no approval record" in r.stdout
    with pytest.raises(SystemExit, match="no task"):
        cli.main(["check-approval", "t", "push"])
