"""The reviewer is shown the real patch for --write tasks. Offline, mock workers only."""
import subprocess
import sys
from pathlib import Path

import pytest

from bouncer import cli

PY = sys.executable
OK = "x\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n"
MARK = "ACTUAL CHANGES"


def git(*args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                   check=True, capture_output=True)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BOUNCER_HOME", str(tmp_path / ".bouncer"))
    spy = tmp_path / "spy.py"
    spy.write_text("import sys; open('seen.txt','w').write(sys.stdin.read()); print('VERDICT: PASS')")
    (tmp_path / "bouncer.toml").write_text(f'''
[workers.a]
cmd = ["{PY}", "-m", "bouncer.mock_worker"]
write_cmd = ["{PY}", "-m", "bouncer.mock_worker"]
[workers.r]
cmd = ["{PY}", "{spy}"]
[default]
worker = "a"
[review]
reviewer = "r"
''')
    monkeypatch.setenv("BOUNCER_CONFIG", str(tmp_path / "bouncer.toml"))
    monkeypatch.setenv("PYTHONPATH", str(Path(cli.__file__).parents[1]))
    git("init", "-q")
    Path("a.txt").write_text("old line\n")
    Path("pre.txt").write_text("pre\n")
    git("add", "a.txt", "pre.txt")
    git("commit", "-qm", "init")
    return tmp_path


def run(*args):
    return cli.main(list(args))


def seen():
    return Path("seen.txt").read_text()


def test_patch_for_write_task_is_in_reviewer_prompt(env):
    run("run", "--label", "p1", "--type", "edit", "--write", "--prompt", OK)
    Path("a.txt").write_text("new line\n")           # tracked edit
    Path("fresh.py").write_text("x = 1\n")           # untracked file
    Path("pre.txt").unlink()                          # deletion
    assert run("verify", "p1") == 0
    text = seen()
    assert MARK in text and "<<<BEGIN PATCH>>>" in text and "<<<END PATCH>>>" in text
    assert "-old line" in text and "+new line" in text
    assert "+x = 1" in text and "fresh.py" in text
    assert "-pre" in text and "pre.txt" in text
    assert text.index(MARK) < text.index("REPORT:")


def test_patch_excludes_bouncer_dir_and_preexisting_dirt(env):
    Path("pre.txt").write_text("dirty before the run\n")
    run("run", "--label", "p2", "--type", "edit", "--write", "--prompt", OK)
    Path("a.txt").write_text("changed\n")
    run("verify", "p2")
    text = seen()
    assert "a.txt" in text
    assert "pre.txt" not in text and ".bouncer" not in text.split("REPORT:")[0].split(MARK)[1]


def test_patch_includes_worker_commits(env):
    run("run", "--label", "p3", "--type", "edit", "--write", "--prompt", OK)
    Path("c.txt").write_text("committed\n")
    git("add", "c.txt")
    git("commit", "-qm", "worker commit")
    run("verify", "p3")
    assert "+committed" in seen()


def test_patch_is_truncated_with_marker(env):
    Path("bouncer.toml").write_text(Path("bouncer.toml").read_text().replace(
        '[review]', '[review]\nmax_patch_chars = 200\non_truncation = "warn"'))
    run("run", "--label", "p4", "--type", "edit", "--write", "--prompt", OK)
    Path("big.txt").write_text("".join(f"line {i}\n" for i in range(500)))
    run("verify", "p4")
    text = seen()
    assert "PATCH TRUNCATED: showing 200 of" in text
    assert "line 499" not in text


def test_small_patch_has_no_truncation_marker(env):
    run("run", "--label", "p5", "--type", "edit", "--write", "--prompt", OK)
    Path("a.txt").write_text("tiny\n")
    run("verify", "p5")
    assert "TRUNCATED" not in seen()


def test_no_changes_is_stated_not_omitted(env):
    run("run", "--label", "p6", "--type", "edit", "--write", "--prompt", OK)
    run("verify", "p6")
    assert "no file changes detected" in seen()


def test_read_only_task_gets_no_patch(env):
    run("run", "--label", "p7", "--type", "research", "--prompt", OK)
    Path("a.txt").write_text("changed anyway\n")
    run("verify", "p7")
    assert MARK not in seen() and "changed anyway" not in seen()


def test_bad_limit_falls_back_to_default(env):
    assert cli.patch_limit({"review": {"max_patch_chars": 0}}) == cli.PATCH_LIMIT
    assert cli.patch_limit({"review": {"max_patch_chars": "9"}}) == cli.PATCH_LIMIT
    assert cli.patch_limit({}) == cli.PATCH_LIMIT


def test_write_task_without_snapshot_says_so(env):
    run("run", "--label", "p8", "--type", "edit", "--write", "--prompt", OK)
    t = cli.load_task("p8")
    t.pop("snapshot")  # a task saved by an older bouncer
    cli.save_task(t)
    run("verify", "p8")
    assert "patch unavailable: this task has no run-start snapshot" in seen()
