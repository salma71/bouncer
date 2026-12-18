"""judge/report, review-prompt breakdown and caps, dirty-tree behavior. Offline, mock workers only."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from bouncer import cli

PY = sys.executable
OK = "x\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n"


def git(*args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                   check=True, capture_output=True)


def write_cfg(tmp, review_extra=""):
    spy = tmp / "spy.py"
    spy.write_text("import sys; open('seen.txt','w').write(sys.stdin.read()); print('VERDICT: PASS')")
    (tmp / "bouncer.toml").write_text(f'''
[workers.a]
cmd = ["{PY}", "-m", "bouncer.mock_worker"]
write_cmd = ["{PY}", "-m", "bouncer.mock_worker"]
cost_per_1k_chars = 0.01
[workers.r]
cmd = ["{PY}", "{spy}"]
cost_per_1k_chars = 0.05
[default]
worker = "a"
[review]
reviewer = "r"
{review_extra}
''')


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BOUNCER_HOME", str(tmp_path / ".bouncer"))
    monkeypatch.setenv("BOUNCER_CONFIG", str(tmp_path / "bouncer.toml"))
    monkeypatch.setenv("PYTHONPATH", str(Path(cli.__file__).parents[1]))
    write_cfg(tmp_path)
    git("init", "-q")
    Path(".gitignore").write_text(".bouncer/\nseen.txt\nspy.py\nbouncer.toml\n")
    Path("a.txt").write_text("old\n")
    Path("unrelated.txt").write_text("keep\n")
    git("add", ".")
    git("commit", "-qm", "init")
    return tmp_path


def run(*args):
    return cli.main(list(args))


def task(label):
    return json.loads((Path(".bouncer/tasks") / f"{label}.json").read_text())


def seen():
    return Path("seen.txt").read_text()


def done(label, write=False):
    args = ["run", "--label", label, "--type", "edit", "--prompt", OK] + (["--write"] if write else [])
    run(*args)
    return run("verify", label)


# ------------------------------------------------------------------ A: judge
def test_judge_records_without_touching_status_or_gate(env):
    assert done("t1") == 0
    before = task("t1")
    assert run("judge", "t1", "--reviewer-was", "right", "--category", "edge-case", "--note", "ok") == 0
    after = task("t1")
    j = after.pop("judgement")
    assert (j["value"], j["category"], j["note"]) == ("right", "edge-case", "ok") and j["at"]
    assert after == before  # nothing else changed: status, rounds, approvals


@pytest.mark.parametrize("args", [["--reviewer-was", "maybe"], ["--reviewer-was", "right", "--category", "Bad Cat"],
                                  ["--reviewer-was", "right", "--note", "x" * 501]])
def test_judge_rejects_bad_input(env, args):
    done("t1")
    with pytest.raises(SystemExit):
        run("judge", "t1", *args)
    assert "judgement" not in task("t1")


def test_judge_unknown_label(env):
    with pytest.raises(SystemExit):
        run("judge", "nope", "--reviewer-was", "right")


def test_report_zero_judged_is_na(env, capsys):
    done("t1")
    capsys.readouterr()
    assert run("report") == 0
    out = capsys.readouterr().out
    assert "N = 1 tasks. Unjudged: 1." in out
    assert "reviewer-right rate  n/a" in out
    assert "false alarms         n/a" in out
    run("report", "--json")
    r = json.loads(capsys.readouterr().out)
    assert r["tasks"] == 1 and r["judged"] == 0 and r["reviewer_right_rate"] is None
    assert r["checks_passed"] == 1 and r["reviewer_pass"] == 1


def seed_task(label, verdict, judgement=None, category=None, checks=True):
    t = {"label": label, "worker": "a", "status": "done", "prompt": "SECRET-PROMPT", "approvals": [],
         "verification": {"criteria": [{"id": 1, "pass": checks}], "reviewer": "r",
                          "review": "SECRET-REPORT", "verdict": verdict}}
    if judgement:
        t["judgement"] = {"value": judgement, "category": category, "note": "SECRET-NOTE", "at": 1}
    cli.save_task(t)


def test_report_mix(env, capsys):
    seed_task("a1", "PASS", "right", "x")
    seed_task("a2", "FAIL", "wrong", "x")   # false alarm
    seed_task("a3", "PASS", "wrong", "y")   # miss
    seed_task("a4", "FAIL", "right", "y")
    seed_task("a5", "PASS", "unsure")
    seed_task("a6", "PASS")                  # unjudged
    cli.log_metric({"label": "a1", "worker": "a", "role": "implement", "seconds": 1, "est_cost_usd": 0.01, "ok": True})
    cli.log_metric({"label": "a1", "worker": "r", "role": "review", "seconds": 1, "est_cost_usd": 0.03, "ok": True})
    cli.log_metric({"label": "other", "worker": "r", "role": "review", "seconds": 1, "est_cost_usd": 9, "ok": True})
    run("report", "--json")
    out = capsys.readouterr().out
    r = json.loads(out)
    assert (r["tasks"], r["judged"], r["unjudged"], r["judged_unsure"]) == (6, 5, 1, 1)
    assert r["reviewer_right_rate"] == 0.5 and r["scored"] == 4
    assert (r["false_alarms"], r["misses"]) == (1, 1)
    assert r["categories"]["x"] == {"right": 1, "wrong": 1, "unsure": 0}
    assert r["est_cost_usd"]["review_share"] == 0.75
    run("report")
    text = capsys.readouterr().out
    assert "N = 6 tasks. Unjudged: 1." in text and "50%" in text
    for secret in ("SECRET-PROMPT", "SECRET-REPORT", "SECRET-NOTE"):
        assert secret not in out and secret not in text


def test_report_with_no_tasks(env, capsys):
    run("report")
    assert "N = 0 tasks" in capsys.readouterr().out


def test_verdict_derived_for_old_records(env):
    t = {"verification": {"reviewer": "r", "review": "VERDICT: FAIL\n1. no"}}
    assert cli.reviewer_verdict(t) == "FAIL"
    assert cli.reviewer_verdict({"verification": {"reviewer": None}}) is None


# ------------------------------------------------------------------- B: cost
def test_breakdown_sums_to_prompt_and_is_logged(env, capsys):
    run("run", "--label", "b1", "--type", "edit", "--write", "--prompt", OK)
    Path("a.txt").write_text("new\n")
    assert run("verify", "b1") == 0
    bd = task("b1")["review_prompt_chars"]
    assert bd["total"] == len(seen())
    assert sum(v for k, v in bd.items() if k not in ("total", "diff_truncated")) == bd["total"]
    assert "review: prompt breakdown" in Path(".bouncer/logs/b1.log").read_text()
    capsys.readouterr()
    run("cost")
    assert "review prompt breakdown over 1 review(s)" in capsys.readouterr().out


def test_unchanged_under_caps(env):
    run("run", "--label", "b1", "--type", "edit", "--write", "--prompt", OK)
    Path("a.txt").write_text("new\n")
    run("verify", "b1")
    text = seen()
    assert "TRUNCATED" not in text and "cut ..." not in text and "exclude_paths" not in text


def test_diff_truncation_marker_and_warning(env, capsys):
    write_cfg(env, 'max_diff_chars = 100\non_truncation = "warn"')
    run("run", "--label", "b2", "--type", "edit", "--write", "--prompt", OK)
    Path("a.txt").write_text("line\n" * 200)
    capsys.readouterr()
    run("verify", "b2")
    assert "warning: the review diff was truncated" in capsys.readouterr().out
    text = seen()
    assert "PATCH TRUNCATED" in text and "this patch is TRUNCATED" in text
    assert task("b2")["review_prompt_chars"]["diff_truncated"] is True


def test_exclude_paths(env):
    write_cfg(env, 'exclude_paths = ["*.lock"]')
    run("run", "--label", "b3", "--type", "edit", "--write", "--prompt", OK)
    Path("a.txt").write_text("real change\n")
    Path("deps.lock").write_text("LOCKFILE-NOISE\n")
    run("verify", "b3")
    text = seen()
    assert "real change" in text and "LOCKFILE-NOISE" not in text
    assert "left out of this diff by [review] exclude_paths: deps.lock" in text


def test_check_output_cap_keeps_tail():
    out = cli.cap_tail("head-" + "x" * 50 + "-tail", 10)
    assert out.endswith("x-tail") and "chars cut" in out
    assert cli.cap_tail("short", 10) == "short"


def test_check_cap_applies_in_prompt(env):
    write_cfg(env, "max_check_output_chars = 10")
    run("run", "--label", "b4", "--type", "edit", "--prompt", OK)
    run("verify", "b4")
    assert "chars cut" in seen()


def test_patch_limit_alias(env):
    assert cli.patch_limit({"review": {"max_patch_chars": 5}}) == 5
    assert cli.patch_limit({"review": {"max_diff_chars": 7, "max_patch_chars": 5}}) == 7
    assert cli.patch_limit({}) == cli.PATCH_LIMIT


# ----------------------------------------------------------------- C: dirty
def test_dirty_tree_scope_and_diff_only_task(env):
    Path("unrelated.txt").write_text("my uncommitted edit\n")   # tracked, modified
    Path("scratch.txt").write_text("untracked scratch\n")       # untracked
    run("run", "--label", "d1", "--type", "edit", "--write", "--allow-path", "a.txt", "--prompt", OK)
    Path("a.txt").write_text("task change\n")
    assert run("verify", "d1") == 0
    t = task("d1")
    scope = [c for c in t["verification"]["criteria"] if c["id"] == "scope"][0]
    assert scope["pass"] and "1 changed file(s)" in scope["evidence"]
    text = seen()
    assert "task change" in text
    assert "my uncommitted edit" not in text and "untracked scratch" not in text


def test_dirty_tree_scope_still_catches_real_violation(env):
    Path("unrelated.txt").write_text("my uncommitted edit\n")
    run("run", "--label", "d2", "--type", "edit", "--write", "--allow-path", "a.txt", "--prompt", OK)
    Path("a.txt").write_text("task change\n")
    Path("unrelated.txt").write_text("the worker touched this\n")
    assert run("verify", "d2") == 1
    assert task("d2")["status"] == "blocked"
