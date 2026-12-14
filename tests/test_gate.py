"""The enforced approval gate: approve needs `done`, binds to HEAD + working tree; the pre-push hook. Offline."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from bouncer import cli

PY = sys.executable
OK = "x\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n"
BAD = "BUG left in place\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n"


def git(*args, **kw):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          check=True, capture_output=True, text=True, **kw)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BOUNCER_HOME", str(tmp_path / ".bouncer"))
    (tmp_path / "bouncer.toml").write_text(f'''
[workers.a]
cmd = ["{PY}", "-m", "bouncer.mock_worker"]
[workers.b]
cmd = ["{PY}", "-m", "bouncer.mock_worker"]
[default]
worker = "a"
[review]
reviewer = "b"
''')
    monkeypatch.setenv("BOUNCER_CONFIG", str(tmp_path / "bouncer.toml"))
    monkeypatch.setenv("PYTHONPATH", str(Path(cli.__file__).parents[1]))
    git("init", "-q")
    Path(".gitignore").write_text(".bouncer/\n__pycache__/\n")
    Path("a.txt").write_text("a\n")
    git("add", ".gitignore", "a.txt", "bouncer.toml")
    git("commit", "-qm", "init")
    return tmp_path


def run(*args):
    return cli.main(list(args))


def done_task(label="t"):
    run("run", "--label", label, "--prompt", OK)
    assert run("verify", label) == 0


def record(label="t"):
    return json.loads((Path(".bouncer/tasks") / f"{label}.json").read_text())


def test_approve_refused_unless_done(env):
    run("run", "--label", "t", "--prompt", BAD)
    for status_setup in ("awaiting-verification", "blocked"):
        if status_setup == "blocked":
            run("verify", "t")
        with pytest.raises(SystemExit, match="not done"):
            run("approve", "t", "push")
    assert record()["approvals"] == []
    assert run("check-approval", "t", "push") == 1


def test_approve_binds_head_and_tree_and_check_passes(env):
    done_task()
    assert run("approve", "t", "push", "--note", "ok") == 0
    ap = record()["approvals"][-1]
    assert ap["head"] == git("rev-parse", "HEAD").stdout.strip() and ap["tree"]
    assert run("check-approval", "t", "push") == 0


def test_bouncer_state_changes_do_not_invalidate(env):
    done_task()
    run("approve", "t", "push")
    run("run", "--label", "other", "--prompt", OK)  # writes under .bouncer/
    assert run("check-approval", "t", "push") == 0


def test_moved_head_fails(env, capsys):
    done_task()
    run("approve", "t", "push")
    Path("b.txt").write_text("b\n")
    git("add", "b.txt")
    git("commit", "-qm", "more")
    capsys.readouterr()
    assert run("check-approval", "t", "push") == 1
    assert "HEAD moved" in capsys.readouterr().out


def test_changed_tracked_file_fails(env, capsys):
    done_task()
    run("approve", "t", "push")
    Path("a.txt").write_text("changed\n")
    capsys.readouterr()
    assert run("check-approval", "t", "push") == 1
    assert "working tree changed" in capsys.readouterr().out


def test_untracked_file_added_fails(env):
    done_task()
    run("approve", "t", "push")
    Path("new.py").write_text("x = 1\n")
    assert run("check-approval", "t", "push") == 1


def test_untracked_file_edited_after_approval_fails(env):
    Path("wip.py").write_text("v1\n")
    done_task()
    run("approve", "t", "push")
    assert run("check-approval", "t", "push") == 0  # dirt that existed at approval is part of the bound state
    Path("wip.py").write_text("v2\n")
    assert run("check-approval", "t", "push") == 1


def test_reapprove_after_change_works_and_latest_wins(env):
    done_task()
    run("approve", "t", "push")
    Path("a.txt").write_text("changed\n")
    assert run("check-approval", "t", "push") == 1
    run("approve", "t", "push")
    assert run("check-approval", "t", "push") == 0


def test_task_no_longer_done_invalidates(env):
    done_task()
    run("approve", "t", "push")
    t = record()
    t["status"] = "blocked"
    cli.save_task(t)
    assert run("check-approval", "t", "push") == 1


def test_old_format_approval_fails_with_reapprove_message(env, capsys):
    done_task()
    t = record()
    t["approvals"].append({"action": "push", "at": 1.0, "note": "old"})
    cli.save_task(t)
    capsys.readouterr()
    assert run("check-approval", "t", "push") == 1
    out = capsys.readouterr().out
    assert "before approvals were bound" in out and "Re-approve" in out


def test_approval_for_other_action_does_not_count(env):
    done_task()
    run("approve", "t", "merge")
    assert run("check-approval", "t", "push") == 1


def test_approve_refused_outside_a_git_repo(env, tmp_path):
    plain = tmp_path.parent / f"{tmp_path.name}-plain"  # outside the repo
    plain.mkdir()
    run("run", "--label", "n", "--prompt", OK, "--cwd", str(plain))
    assert run("verify", "n") == 0
    with pytest.raises(SystemExit, match="not a git repo"):
        run("approve", "n", "push")


# ------------------------------------------------------------------ hook
def hook_path():
    return Path(git("rev-parse", "--git-path", "hooks").stdout.strip()) / "pre-push"


def test_hook_install_writes_executable_hook(env):
    assert run("hook", "install", "--label", "t") == 0
    h = hook_path()
    assert os.access(h, os.X_OK)
    text = h.read_text()
    assert cli.HOOK_MARK in text and "check-approval" in text and "BOUNCER_APPROVAL_LABEL" in text
    assert "--no-verify" in text and os.path.expanduser("~") not in text  # no machine-specific paths baked in


def test_hook_install_is_idempotent(env, capsys):
    run("hook", "install", "--label", "t")
    before = hook_path().read_text()
    capsys.readouterr()
    assert run("hook", "install", "--label", "t") == 0
    assert "already installed" in capsys.readouterr().out
    assert hook_path().read_text() == before


def test_hook_install_refuses_foreign_hook_without_force(env):
    hook_path().parent.mkdir(exist_ok=True)
    hook_path().write_text("#!/bin/sh\necho mine\n")
    with pytest.raises(SystemExit, match="already exists"):
        run("hook", "install", "--label", "t")
    assert "echo mine" in hook_path().read_text()
    assert run("hook", "install", "--label", "t", "--force") == 0
    assert cli.HOOK_MARK in hook_path().read_text()
    assert "echo mine" in hook_path().with_name("pre-push.bouncer-backup").read_text()


def test_hook_install_replaces_older_bouncer_hook_without_force(env):
    run("hook", "install", "--label", "one")
    assert run("hook", "install", "--label", "two") == 0
    assert ":-two}" in hook_path().read_text()


def test_hook_label_from_config(env):
    Path("bouncer.toml").write_text(Path("bouncer.toml").read_text() + '\n[gate]\nlabel = "cfg-task"\n')
    run("hook", "install")
    assert ":-cfg-task}" in hook_path().read_text()


def test_hook_rejects_bad_label_and_non_repo(env, tmp_path):
    plain = tmp_path.parent / f"{tmp_path.name}-norepo"
    plain.mkdir()
    with pytest.raises(SystemExit):
        run("hook", "install", "--label", "x; rm -rf /")
    with pytest.raises(SystemExit, match="git repo"):
        run("hook", "install", "--label", "t", "--cwd", str(plain))


def run_hook(env_extra, tmp_path):
    shim = tmp_path.parent / f"{tmp_path.name}-shim"  # outside the repo, or it would dirty the tree
    shim.mkdir(exist_ok=True)
    (shim / "bouncer").write_text(f'#!/bin/sh\nexec "{PY}" -c "import sys; from bouncer.cli import main; sys.exit(main(sys.argv[1:]))" "$@"\n')
    (shim / "bouncer").chmod(0o755)
    e = {k: v for k, v in os.environ.items() if k != "BOUNCER_APPROVAL_LABEL"}
    e["PATH"] = f"{shim}{os.pathsep}{e['PATH']}"
    e.update(env_extra)
    return subprocess.run([str(hook_path())], capture_output=True, text=True, env=e)


def test_installed_hook_blocks_then_allows_a_push(env, tmp_path):
    done_task()
    run("hook", "install", "--label", "t")
    blocked = run_hook({}, tmp_path)
    assert blocked.returncode == 1 and "NOT approved" in blocked.stdout
    run("approve", "t", "push")
    assert run_hook({}, tmp_path).returncode == 0
    Path("a.txt").write_text("edited after approval\n")
    assert run_hook({}, tmp_path).returncode == 1


def test_hook_env_label_overrides_and_missing_label_fails_closed(env, tmp_path):
    done_task("t")
    run("approve", "t", "push")
    run("hook", "install")  # no label anywhere at install time
    r = run_hook({}, tmp_path)
    assert r.returncode == 1 and "no task label" in r.stderr
    assert run_hook({"BOUNCER_APPROVAL_LABEL": "t"}, tmp_path).returncode == 0
    assert run_hook({"BOUNCER_APPROVAL_LABEL": "nope"}, tmp_path).returncode != 0
