"""Truncated diffs fail closed, and finished work can be verified in bulk. Offline, mock workers only."""
import time
from pathlib import Path

import pytest

from bouncer import cli
from tests.test_review_patch import OK, env, run, seen  # noqa: F401  (env is a fixture)


def set_review(env, extra):
    p = Path("bouncer.toml")
    p.write_text(p.read_text().replace("[review]", "[review]\n" + extra))


def test_truncated_diff_is_refused_by_default(env, capsys):
    set_review(env, "max_patch_chars = 200")
    run("run", "--label", "t1", "--type", "edit", "--write", "--prompt", OK)
    Path("big.txt").write_text("".join(f"line {i}\n" for i in range(500)))
    assert run("verify", "t1") == 1
    t = cli.load_task("t1")
    assert t["status"] == "awaiting-verification"
    assert t.get("rounds", 0) == 0  # not a failed round
    assert t["verification"]["blocked_by"] == "diff_truncated"
    assert not Path("seen.txt").exists()  # the reviewer was never called
    assert "on_truncation" in capsys.readouterr().out


def test_truncated_diff_warn_mode_still_reviews(env):
    set_review(env, 'max_patch_chars = 200\non_truncation = "warn"')
    run("run", "--label", "t2", "--type", "edit", "--write", "--prompt", OK)
    Path("big.txt").write_text("".join(f"line {i}\n" for i in range(500)))
    assert run("verify", "t2") == 0
    assert cli.load_task("t2")["status"] == "done"


def test_untruncated_diff_passes_by_default(env):
    run("run", "--label", "t3", "--type", "edit", "--write", "--prompt", OK)
    Path("a.txt").write_text("tiny\n")
    assert run("verify", "t3") == 0


def test_bad_policy_value_fails_closed():
    assert cli.truncation_policy({"review": {"on_truncation": "ignore"}}) == "fail"
    assert cli.truncation_policy({}) == "fail"


def test_run_verify_closes_the_task(env):
    assert run("run", "--label", "r1", "--type", "edit", "--prompt", OK, "--verify") == 0
    assert cli.load_task("r1")["status"] == "done"


def test_verify_all_closes_every_waiting_task(env):
    run("run", "--label", "v1", "--type", "edit", "--prompt", OK)
    run("run", "--label", "v2", "--type", "edit", "--prompt", OK)
    assert run("verify", "--all") == 0
    assert cli.load_task("v1")["status"] == cli.load_task("v2")["status"] == "done"


def test_verify_all_with_nothing_waiting(env, capsys):
    assert run("verify", "--all") == 0
    assert "nothing awaiting verification" in capsys.readouterr().out


def test_verify_needs_label_or_all(env):
    with pytest.raises(SystemExit):
        run("verify")


def test_status_stale_lists_only_old_waiting_tasks(env, capsys):
    run("run", "--label", "s1", "--type", "edit", "--prompt", OK)
    run("run", "--label", "s2", "--type", "edit", "--prompt", OK)
    t = cli.load_task("s1")
    t["started"] = time.time() - 3600
    cli.save_task(t)
    capsys.readouterr()
    assert run("status", "--stale", "30") == 1
    out = capsys.readouterr().out
    assert "s1" in out and "s2" not in out
    cli.load_task("s1")
    run("verify", "--all")
    assert run("status", "--stale", "30") == 0
