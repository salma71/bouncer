"""Scope guard (--allow-path), --no-review and multi-file write behaviour. Offline, mock workers only."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from bouncer import cli

PY = sys.executable
OK = "x\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n"


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BOUNCER_HOME", str(tmp_path / ".bouncer"))
    cfg = tmp_path / "bouncer.toml"
    cfg.write_text(f'''
[workers.a]
cmd = ["{PY}", "-m", "bouncer.mock_worker"]
write_cmd = ["{PY}", "-m", "bouncer.mock_worker"]
[workers.b]
cmd = ["{PY}", "-m", "bouncer.mock_worker"]
[default]
worker = "a"
[review]
reviewer = "b"
''')
    monkeypatch.setenv("BOUNCER_CONFIG", str(cfg))
    monkeypatch.setenv("PYTHONPATH", str(Path(cli.__file__).parents[1]))
    git("init", "-q")
    Path("a.txt").write_text("a\n")
    Path("pre.txt").write_text("pre\n")
    git("add", "a.txt", "pre.txt")
    git("commit", "-qm", "init")
    return tmp_path


def git(*args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                   check=True, capture_output=True)


def run(*args):
    return cli.main(list(args))


def task(label):
    return json.loads((Path(".bouncer/tasks") / f"{label}.json").read_text())


def test_no_review_checks_pass_stays_awaiting(env):
    run("run", "--label", "nr1", "--prompt", OK)
    assert run("verify", "nr1", "--no-review") == 1
    t = task("nr1")
    assert t["status"] == "awaiting-verification"
    assert t["rounds"] == 0


def test_no_review_failing_check_still_blocks(env):
    run("run", "--label", "nr2", "--prompt", "x\nDONE WHEN:\n1. no [cmd: python3 -c 'raise SystemExit(1)']\n")
    assert run("verify", "nr2", "--no-review") == 1
    assert task("nr2")["status"] == "blocked"


def test_scope_guard_in_scope_passes_and_preexisting_dirt_ignored(env):
    Path("pre.txt").write_text("dirty before the run\n")
    run("run", "--label", "s1", "--prompt", OK, "--allow-path", "src/*", "--allow-path", "a.txt")
    Path("a.txt").write_text("changed\n")
    Path("src").mkdir()
    Path("src/new.py").write_text("x = 1\n")
    assert run("verify", "s1") == 0
    assert task("s1")["status"] == "done"


def test_scope_guard_blocks_out_of_scope_and_skips_reviewer(env):
    run("run", "--label", "s2", "--prompt", OK, "--allow-path", "src/*")
    Path("stray.txt").write_text("oops\n")
    assert run("verify", "s2") == 1
    t = task("s2")
    assert t["status"] == "blocked"
    assert t["verification"]["reviewer"] is None
    assert any(c["id"] == "scope" and "stray.txt" in c["evidence"] for c in t["verification"]["criteria"])


def test_scope_guard_relative_to_cwd_and_ignores_bouncer_dir(env):
    Path("sub").mkdir()
    run("run", "--label", "s3", "--prompt", OK, "--allow-path", "ok.txt", "--cwd", "sub")
    Path("sub/ok.txt").write_text("fine\n")
    assert run("verify", "s3") == 0


def test_scope_forced_rerun_keeps_first_snapshot(env):
    run("run", "--label", "s4", "--prompt", OK, "--allow-path", "src/*")
    Path("stray.txt").write_text("oops\n")
    run("run", "--label", "s4", "--prompt", OK, "--allow-path", "src/*", "--force")
    assert run("verify", "s4") == 1  # stray.txt is not baseline, even though it existed at the rerun


def test_multifile_write_in_scope_then_out_of_scope(env):
    run("run", "--label", "m1", "--type", "edit", "--write", "--prompt", OK,
        "--allow-path", "pkg/*", "--allow-path", "docs/*")
    for f in ("pkg/a.py", "pkg/b.py", "docs/c.md"):
        Path(f).parent.mkdir(exist_ok=True)
        Path(f).write_text("x\n")
    assert run("verify", "m1") == 0
    assert task("m1")["status"] == "done"
    run("run", "--label", "m2", "--type", "edit", "--write", "--prompt", OK, "--allow-path", "pkg/*")
    Path("pkg/d.py").write_text("x\n")
    Path("README.md").write_text("out of scope\n")
    assert run("verify", "m2") == 1
    assert task("m2")["status"] == "blocked"


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as e:
        run("--version")
    assert e.value.code == 0
    assert capsys.readouterr().out.startswith("bouncer ")


def test_scope_guard_catches_committed_out_of_scope_change(env):
    run("run", "--label", "c1", "--prompt", OK, "--allow-path", "src/*")
    Path("stray.txt").write_text("oops\n")
    git("add", "stray.txt")
    git("commit", "-qm", "worker commit")
    assert run("verify", "c1") == 1
    assert any(c["id"] == "scope" and "stray.txt" in c["evidence"] for c in task("c1")["verification"]["criteria"])


def test_star_glob_does_not_allow_paths_outside_cwd():
    assert not cli.in_scope("../x", ["*"])
    assert not cli.in_scope("../../x/y", ["*", "x/*"])
    assert cli.in_scope("x", ["*"])


def test_label_with_trailing_newline_is_rejected():
    with pytest.raises(SystemExit):
        cli.check_label("foo\n")
    assert cli.check_label("foo") == "foo"


def test_scope_guard_blocks_deleting_clean_tracked_file_outside_allow(env):
    run("run", "--label", "d1", "--prompt", OK, "--allow-path", "src/*")
    Path("a.txt").unlink()  # tracked and clean at run start
    assert run("verify", "d1") == 1
    t = task("d1")
    assert t["status"] == "blocked"
    assert any(c["id"] == "scope" and not c["pass"] and "a.txt" in c["evidence"]
               for c in t["verification"]["criteria"])


def test_scope_guard_allows_deleting_clean_tracked_file_inside_allow(env):
    run("run", "--label", "d2", "--prompt", OK, "--allow-path", "a.txt")
    Path("a.txt").unlink()
    assert run("verify", "d2") == 0
    t = task("d2")
    assert t["status"] == "done"
    assert any(c["id"] == "scope" and c["pass"] for c in t["verification"]["criteria"])
