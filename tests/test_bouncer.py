import json
import sys
from pathlib import Path

import pytest

from bouncer import cli

PY = sys.executable


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BOUNCER_HOME", str(tmp_path / ".bouncer"))
    cfg = tmp_path / "bouncer.toml"
    cfg.write_text(f'''
[workers.a]
cmd = ["{PY}", "-m", "bouncer.mock_worker"]
write_cmd = ["{PY}", "-m", "bouncer.mock_worker"]
cost_per_1k_chars = 0.01
[workers.b]
cmd = ["{PY}", "-m", "bouncer.mock_worker"]
[workers.c]
cmd = ["{PY}", "-m", "bouncer.mock_worker"]
[[routes]]
match = {{ type = "edit", complexity = "complex" }}
worker = "c"
[[routes]]
match = {{ type = "edit" }}
worker = "a"
[default]
worker = "b"
[review]
reviewer = "b"
''')
    monkeypatch.setenv("BOUNCER_CONFIG", str(cfg))
    monkeypatch.setenv("PYTHONPATH", str(Path(cli.__file__).parents[1]))
    return tmp_path


def run(*args):
    return cli.main(list(args))


def task(label):
    return json.loads((Path(".bouncer/tasks") / f"{label}.json").read_text())


def test_routing_first_match_wins(env):
    cfg = cli.load_config()
    assert cli.pick_worker(cfg, "edit", "complex", None)[0] == "c"
    assert cli.pick_worker(cfg, "edit", "routine", None)[0] == "a"
    assert cli.pick_worker(cfg, "research", "routine", None)[0] == "b"
    assert cli.pick_worker(cfg, "edit", "routine", "c")[0] == "c"


def test_reviewer_never_equals_implementer(env):
    cfg = cli.load_config()
    assert cli.pick_reviewer(cfg, "a") == "b"
    assert cli.pick_reviewer(cfg, "b") != "b"


def test_run_leaves_task_awaiting_verification(env):
    assert run("run", "--label", "t1", "--prompt", "say hi") == 0
    assert task("t1")["status"] == "awaiting-verification"


def test_worker_is_read_only_by_default_and_write_needs_write_cmd(env):
    with pytest.raises(SystemExit):
        run("run", "--label", "w1", "--worker", "b", "--write", "--prompt", "x")


def test_criteria_parser_reads_cmds():
    c = cli.parse_criteria("Do it\nDONE WHEN:\n1. file exists [cmd: test -f x]\n2. looks right\n\nnotes")
    assert [x["id"] for x in c] == [1, 2]
    assert c[0]["cmd"] == "test -f x" and c[1]["cmd"] is None


def test_verify_passes_with_cmd_and_independent_review(env):
    brief = "Make it.\nDONE WHEN:\n1. python runs [cmd: python3 -c pass]\n"
    run("run", "--label", "v1", "--prompt", brief)
    assert run("verify", "v1") == 0
    t = task("v1")
    assert t["status"] == "done" and t["verification"]["reviewer"] != t["worker"]


def test_verify_blocks_without_evidence(env):
    run("run", "--label", "v2", "--prompt", "Make it.\nDONE WHEN:\n1. a judgment call\n")
    assert run("verify", "v2") == 1
    assert task("v2")["status"] == "blocked"


def test_manual_evidence_unblocks(env):
    run("run", "--label", "v3", "--prompt", "Make it.\nDONE WHEN:\n1. a judgment call\n")
    ev = Path("ev.txt")
    ev.write_text("1. PASS: I read the output and it matches.\n")
    assert run("verify", "v3", "--evidence", str(ev)) == 0


def test_reviewer_catches_a_bug(env):
    # the mock implementer echoes the task line, so a task line containing BUG reaches the reviewer
    run("run", "--label", "v4", "--prompt", "BUG left in place\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n")
    assert run("verify", "v4") == 1
    assert task("v4")["status"] == "blocked"


def test_failing_cmd_blocks(env):
    run("run", "--label", "v5", "--prompt", "x\nDONE WHEN:\n1. nope [cmd: python3 -c 'raise SystemExit(1)']\n")
    assert run("verify", "v5", "--no-review") == 1


def test_push_needs_human_approval(env):
    run("run", "--label", "g1", "--prompt", "x")
    assert run("check-approval", "g1", "push") == 1
    run("approve", "g1", "push", "--note", "ok from me")
    assert run("check-approval", "g1", "push") == 0
    with pytest.raises(SystemExit):
        run("approve", "g1", "rm-rf")


def test_cost_report_counts_runs(env, capsys):
    run("run", "--label", "c1", "--type", "edit", "--prompt", "hello")
    run("cost")
    assert "a (implement)" in capsys.readouterr().out


def test_status_open_hides_done(env, capsys):
    run("run", "--label", "s1", "--prompt", "x\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n")
    run("verify", "s1")
    capsys.readouterr()
    run("status", "--open")
    assert "s1" not in capsys.readouterr().out


def test_label_cannot_escape_bouncer_dir(env):
    for bad in ("../evil", "a/b", ".hidden", "", "x" * 70, "a..b"):
        with pytest.raises(SystemExit):
            run("run", "--label", bad, "--prompt", "x")
    assert not Path("evil.json").exists()


def test_write_mode_requires_git_repo(env):
    with pytest.raises(SystemExit) as e:
        run("run", "--label", "wg", "--worker", "a", "--write", "--prompt", "x")
    assert "git repo" in str(e.value)


def test_write_mode_ok_inside_git_repo(env):
    import subprocess
    subprocess.run(["git", "init", "-q"], check=True)
    assert run("run", "--label", "wg2", "--worker", "a", "--write", "--prompt", "x") == 0


def test_missing_worker_binary_marks_task_failed_not_stuck(env, tmp_path):
    cfg = Path("bouncer.toml")
    cfg.write_text(cfg.read_text().replace(f'cmd = ["{PY}", "-m", "bouncer.mock_worker"]\n[workers.c]',
                                           'cmd = ["no-such-binary-xyz"]\n[workers.c]', 1))
    assert run("run", "--label", "mb", "--worker", "b", "--prompt", "x") == 1
    t = task("mb")
    assert t["status"] == "failed" and "not found" in Path(t["report"]).read_text()


def test_failed_task_cannot_be_verified(env):
    cfg = Path("bouncer.toml")
    cfg.write_text(cfg.read_text().replace(f'cmd = ["{PY}", "-m", "bouncer.mock_worker"]\n[workers.c]',
                                           'cmd = ["no-such-binary-xyz"]\n[workers.c]', 1))
    run("run", "--label", "fv", "--worker", "b", "--prompt", "x\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n")
    with pytest.raises(SystemExit):
        run("verify", "fv")


def test_reviewer_must_say_pass_on_first_line(env, tmp_path, monkeypatch):
    # a rambling reviewer that buries PASS must not wave work through
    rev = tmp_path / "ramble.py"
    rev.write_text("import sys; sys.stdin.read(); print('Looks fine to me.\\nVERDICT: PASS')")
    cfg = Path("bouncer.toml")
    cfg.write_text(cfg.read_text().replace('[review]\nreviewer = "b"', '[workers.r]\ncmd = ["%s", "%s"]\n[review]\nreviewer = "r"' % (PY, rev)))
    run("run", "--label", "rv", "--worker", "a", "--prompt", "x\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n")
    assert run("verify", "rv") == 1


def test_init_pins_mock_workers_to_current_interpreter(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BOUNCER_HOME", str(tmp_path / ".bouncer"))
    run("init", "--template", "mock")
    cfg = cli.load_config()
    assert cfg["workers"]["mock-a"]["cmd"][0] == sys.executable
    monkeypatch.setenv("PYTHONPATH", str(Path(cli.__file__).parents[1]))
    assert run("run", "--label", "i1", "--type", "edit", "--prompt", "hi") == 0


def test_reviewer_is_shown_the_check_results(env, tmp_path):
    seen = tmp_path / "seen.txt"
    rev = tmp_path / "spy.py"
    rev.write_text(f"import sys; open(r'{seen}','w').write(sys.stdin.read()); print('VERDICT: PASS')")
    cfg = Path("bouncer.toml")
    cfg.write_text(cfg.read_text().replace('[review]\nreviewer = "b"', '[workers.r]\ncmd = ["%s", "%s"]\n[review]\nreviewer = "r"' % (PY, rev)))
    run("run", "--label", "sp", "--worker", "a", "--prompt", "x\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n")
    assert run("verify", "sp") == 0
    text = seen.read_text()
    assert "CHECKS ALREADY RUN BY BOUNCER" in text and "PASS 1. ok" in text


def test_blocked_task_can_be_fixed_and_verified_again(env):
    bad = "BUG left in place\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n"
    run("run", "--label", "loop", "--type", "edit", "--prompt", bad)
    assert run("verify", "loop") == 1 and task("loop")["status"] == "blocked"
    with pytest.raises(SystemExit):  # re-running the worker needs an explicit --force
        run("run", "--label", "loop", "--type", "edit", "--prompt", "fixed\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n")
    run("run", "--label", "loop", "--force", "--type", "edit", "--prompt", "fixed\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n")
    assert run("verify", "loop") == 0 and task("loop")["status"] == "done"


def test_blocked_task_stays_in_open_list(env, capsys):
    run("run", "--label", "stuck", "--type", "edit", "--prompt", "BUG\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n")
    run("verify", "stuck")
    capsys.readouterr()
    run("status", "--open")
    assert "blocked" in capsys.readouterr().out


def test_review_rounds_are_capped_then_a_human_decides(env, capsys):
    bad = "BUG\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n"
    run("run", "--label", "cap", "--type", "edit", "--prompt", bad)
    assert run("verify", "cap") == 1 and task("cap")["status"] == "blocked"
    assert run("verify", "cap") == 1 and task("cap")["status"] == "blocked"
    assert run("verify", "cap") == 1 and task("cap")["status"] == "needs-human"
    assert task("cap")["rounds"] == 3
    with pytest.raises(SystemExit):          # no more automatic rounds
        run("verify", "cap")
    with pytest.raises(SystemExit):          # --force cannot sneak past the cap either
        run("run", "--label", "cap", "--force", "--type", "edit", "--prompt", bad)
    run("status", "--open")
    assert "needs-human" in capsys.readouterr().out
    run("reopen", "cap", "--note", "looked at it")
    assert task("cap")["status"] == "blocked" and task("cap")["rounds"] == 0


def test_rounds_survive_a_forced_rerun_and_max_rounds_is_configurable(env):
    cfgp = env / "bouncer.toml"
    cfgp.write_text(cfgp.read_text().replace('reviewer = "b"', 'reviewer = "b"\nmax_rounds = 2'))
    bad = "BUG\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n"
    run("run", "--label", "r2", "--type", "edit", "--prompt", bad)
    run("verify", "r2")
    run("run", "--label", "r2", "--force", "--type", "edit", "--prompt", bad)
    assert task("r2")["rounds"] == 1          # the count is not reset by a re-run
    run("verify", "r2")
    assert task("r2")["status"] == "needs-human"


def test_reopen_only_for_needs_human(env):
    run("run", "--label", "ok", "--type", "edit", "--prompt", "fine\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n")
    with pytest.raises(SystemExit):
        run("reopen", "ok")


ECHO = f'["{PY}", "-c", "import sys; sys.stdin.read(); print(\'ARGS\', sys.argv[1:])"]'


def effort_env(env, extra_route="", default_effort="", review_effort=""):
    (env / "bouncer.toml").write_text(f'''
[workers.cheap]
cmd = {ECHO}
[workers.cheap.effort_args]
low = ["--effort", "low"]
high = ["--effort", "high"]
[workers.strong]
cmd = {ECHO}
[workers.strong.effort_args]
high = ["-c", "reasoning=high"]
[[routes]]
match = {{ type = "edit", complexity = "complex" }}
worker = "strong"
effort = "high"
{extra_route}
[default]
worker = "cheap"
{default_effort}
[review]
reviewer = "strong"
{review_effort}
''')


def report(label):
    return (env_home() / "reports" / f"{label}.md").read_text()


def env_home():
    return Path(".bouncer")


def test_route_effort_is_added_to_the_worker_command(env):
    effort_env(env)
    run("run", "--label", "e1", "--type", "edit", "--complexity", "complex", "--prompt", "x")
    assert "'-c', 'reasoning=high'" in report("e1")
    assert task("e1")["effort"] == "high" and task("e1")["worker"] == "strong"


def test_no_effort_means_the_workers_own_default(env):
    effort_env(env)
    run("run", "--label", "e2", "--prompt", "x")
    assert "ARGS []" in report("e2") and task("e2")["effort"] is None


def test_effort_flag_overrides_and_default_effort_applies(env):
    effort_env(env, default_effort='effort = "low"')
    run("run", "--label", "e3", "--prompt", "x")
    assert "'--effort', 'low'" in report("e3")
    run("run", "--label", "e4", "--effort", "high", "--prompt", "x")
    assert "'--effort', 'high'" in report("e4")


def test_forced_worker_ignores_the_routes_effort(env):
    effort_env(env)
    run("run", "--label", "e5", "--type", "edit", "--complexity", "complex", "--worker", "cheap", "--prompt", "x")
    assert task("e5")["effort"] is None and "ARGS []" in report("e5")


def test_effort_the_worker_cannot_do_fails_before_running(env):
    effort_env(env)
    with pytest.raises(SystemExit):
        run("run", "--label", "e6", "--effort", "xhigh", "--prompt", "x")
    assert not (env / ".bouncer" / "tasks" / "e6.json").exists()


def test_reviewer_effort_is_applied(env):
    brief = "ok\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n"
    effort_env(env, review_effort='effort = "low"')   # the reviewer (strong) has no 'low'
    run("run", "--label", "e7", "--prompt", brief)
    with pytest.raises(SystemExit):
        run("verify", "e7")
    effort_env(env, review_effort='effort = "high"')
    run("verify", "e7")
    assert "ARGS" in task("e7")["verification"]["review"]  # the reviewer ran, with its high effort args
    assert task("e7")["status"] in ("blocked", "done")


def test_workers_menu_lists_efforts_and_roles(env, capsys):
    effort_env(env)
    run("workers", "--json")
    rows = {r["worker"]: r for r in json.loads(capsys.readouterr().out)}
    assert rows["cheap"]["efforts"] == ["high", "low"] and rows["cheap"]["default"]
    assert rows["strong"]["reviewer"] and rows["strong"]["efforts"] == ["high"]


def test_agent_can_choose_worker_and_effort_and_say_why(env):
    effort_env(env)
    run("run", "--label", "ag", "--worker", "cheap", "--effort", "low", "--why", "typo fix", "--prompt", "x")
    t = task("ag")
    assert (t["worker"], t["effort"], t["agent_note"]) == ("cheap", "low", "typo fix")


def test_one_ai_only_still_works_and_says_it_is_self_review(env, capsys):
    (env / "bouncer.toml").write_text(f'''
[workers.solo]
cmd = ["{PY}", "-m", "bouncer.mock_worker"]
[default]
worker = "solo"
[review]
reviewer = "solo"
''')
    run("run", "--label", "one", "--prompt", "fine\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n")
    capsys.readouterr()
    assert run("verify", "one") == 0
    out = capsys.readouterr().out
    assert "self-review" in out and task("one")["status"] == "done"
    assert task("one")["verification"]["independent"] is False


def test_require_independent_refuses_self_review(env):
    (env / "bouncer.toml").write_text(f'''
[workers.solo]
cmd = ["{PY}", "-m", "bouncer.mock_worker"]
[default]
worker = "solo"
[review]
reviewer = "solo"
require_independent = true
''')
    run("run", "--label", "one", "--prompt", "fine\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n")
    with pytest.raises(SystemExit):
        run("verify", "one")


def test_two_workers_are_independent(env):
    run("run", "--label", "two", "--type", "edit", "--prompt", "fine\nDONE WHEN:\n1. ok [cmd: python3 -c pass]\n")
    run("verify", "two")
    assert task("two")["verification"]["independent"] is True


# ------------------------------------------------------------------- logging
def _worker_cfg(tmp_path, monkeypatch, code, timeout=None):
    cfg = tmp_path / "bouncer.toml"
    t = f"timeout_s = {timeout}\n" if timeout else ""
    cfg.write_text(f'''
[workers.w]
cmd = ["{PY}", "-c", {json.dumps(code)}]
{t}[default]
worker = "w"
[review]
reviewer = "w"
''')
    monkeypatch.setenv("BOUNCER_CONFIG", str(cfg))


def test_log_keeps_stderr_even_when_the_worker_succeeds(env, monkeypatch, tmp_path, capsys):
    _worker_cfg(tmp_path, monkeypatch, "import sys; sys.stderr.write('WARN deprecated flag'); print('ok')")
    assert run("run", "--label", "l1", "--prompt", "hi") == 0
    log = (Path(".bouncer/logs") / "l1.log").read_text()
    assert "WARN deprecated flag" in log and "implement: start worker=w" in log and "exit=0" in log
    assert "WARN" not in Path(task("l1")["report"]).read_text()  # report stays clean
    assert run("logs", "l1") == 0
    assert "WARN deprecated flag" in capsys.readouterr().out


def test_log_keeps_partial_output_on_timeout(env, monkeypatch, tmp_path):
    _worker_cfg(tmp_path, monkeypatch,
                "import sys,time; print('step one done', flush=True); sys.stderr.write('stuck on db\\n'); sys.stderr.flush(); time.sleep(30)",
                timeout=1)
    assert run("run", "--label", "l2", "--prompt", "hi") == 1
    log = (Path(".bouncer/logs") / "l2.log").read_text()
    assert "step one done" in log and "stuck on db" in log and "exit=124" in log


def test_log_records_checks_and_review(env):
    brief = "Do it.\nDONE WHEN:\n1. python works [cmd: python3 -c 'print(1)']\n"
    assert run("run", "--label", "l3", "--type", "edit", "--prompt", brief) == 0
    assert run("verify", "l3") == 0
    log = (Path(".bouncer/logs") / "l3.log").read_text()
    assert "check: start" in log and "review: start worker=" in log and "verify: status=done" in log


def test_verbose_streams_to_stderr_and_logs_lists_labels(env, capsys):
    assert run("-v", "run", "--label", "l4", "--prompt", "hi") == 0
    assert "implement: start" in capsys.readouterr().err
    assert run("logs") == 0
    assert "l4" in capsys.readouterr().out
    assert run("logs", "l4", "--errors") == 0


def test_log_label_cannot_escape(env):
    with pytest.raises(SystemExit):
        run("logs", "../x")


# ------------------------------------------------------------ skill injection
def _skill_cfg(tmp_path, monkeypatch, extra_worker=""):
    (tmp_path / "tasklift.md").write_text("---\nname: tasklift\ndescription: x\n---\n# Tasklift\nAlways link the ticket.\n")
    cfg = tmp_path / "bouncer.toml"
    cfg.write_text(f'''
[workers.echo]
cmd = ["{PY}", "-c", "import sys; print(sys.stdin.read())"]
{extra_worker}
[default]
worker = "echo"
[review]
reviewer = "echo"
[skills.tasklift]
path = "tasklift.md"
description = "turn a ticket link into a scoped task"
requires = "Asana connector"
''')
    monkeypatch.setenv("BOUNCER_CONFIG", str(cfg))


def test_skill_text_reaches_the_worker_without_front_matter(env, monkeypatch, tmp_path):
    _skill_cfg(tmp_path, monkeypatch)
    assert run("run", "--label", "s1", "--prompt", "do the thing", "--skill", "tasklift") == 0
    rep = Path(task("s1")["report"]).read_text()
    assert "Always link the ticket." in rep and "name: tasklift" not in rep and "do the thing" in rep
    assert task("s1")["skills"] == ["tasklift"]
    assert task("s1")["prompt"] == "do the thing"  # the brief and its DONE WHEN stay untouched


def test_worker_level_skills_are_always_on(env, monkeypatch, tmp_path):
    _skill_cfg(tmp_path, monkeypatch, 'skills = ["tasklift"]')
    assert run("run", "--label", "s2", "--prompt", "hi") == 0
    assert "Always link the ticket." in Path(task("s2")["report"]).read_text()


def test_no_skill_means_prompt_unchanged(env, monkeypatch, tmp_path):
    _skill_cfg(tmp_path, monkeypatch)
    assert run("run", "--label", "s3", "--prompt", "plain") == 0
    assert "SKILL" not in Path(task("s3")["report"]).read_text()


def test_unregistered_skill_is_refused_before_anything_runs(env, monkeypatch, tmp_path):
    _skill_cfg(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as e:
        run("run", "--label", "s4", "--prompt", "hi", "--skill", "../../etc/passwd")
    assert "unknown skill" in str(e.value)
    assert not (Path(".bouncer/tasks") / "s4.json").exists()


def test_skills_menu_and_doctor(env, monkeypatch, tmp_path, capsys):
    _skill_cfg(tmp_path, monkeypatch)
    assert run("skills") == 0
    out = capsys.readouterr().out
    assert "tasklift" in out and "needs: Asana connector" in out
    assert run("doctor") == 0
    (tmp_path / "tasklift.md").unlink()
    assert run("doctor") == 1


def test_oversized_skill_is_refused(env, monkeypatch, tmp_path):
    _skill_cfg(tmp_path, monkeypatch)
    (tmp_path / "tasklift.md").write_text("x" * 25000)
    with pytest.raises(SystemExit):
        run("run", "--label", "s5", "--prompt", "hi", "--skill", "tasklift")


# --------------------------------------------------- init: Claude as the default
def test_init_claude_template_makes_claude_the_default(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BOUNCER_HOME", str(tmp_path / ".bouncer"))
    monkeypatch.setattr(cli.shutil, "which", lambda x: "/bin/" + x if x == "claude" else None)
    run("init")  # auto: claude is on PATH, codex is not
    cfg = cli.load_config()
    assert cfg["default"]["worker"] == "claude-sonnet-5-5" and cfg["default"]["effort"] == "low"
    rv = cfg["review"]["reviewer"]
    assert rv == "claude-sonnet-5-5-reviewer" and "advisorModel" not in " ".join(cfg["workers"][rv]["cmd"])
    assert cfg["advisor"]["enabled"] is False
    assert cfg["advisor"]["cmd"][:4] == ["claude", "-p", "--model", "opus"]
    assert ["--tools", ""] == cfg["advisor"]["cmd"][4:6]
    assert "write_cmd" not in cfg["workers"][rv]  # the reviewer cannot be given edit work
    assert "gpt-6-2-sol" not in cfg["workers"]
    assert cfg["routes"][0]["worker"] == "claude-opus-5-5" and cfg["routes"][0]["effort"] == "high"
    for w in cfg["workers"].values():
        assert {"low", "medium", "high"} <= set(w["effort_args"])
    # the second eye is a different worker entry, so the reviewer is never the author's session
    assert cli.pick_reviewer(cfg, "claude-sonnet-5-5") == "claude-sonnet-5-5-reviewer"


def test_init_claude_template_adds_codex_when_installed(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BOUNCER_HOME", str(tmp_path / ".bouncer"))
    monkeypatch.setattr(cli.shutil, "which", lambda x: "/bin/" + x)
    run("init")
    cfg = cli.load_config()
    assert "gpt-6-2-sol" in cfg["workers"] and cfg["default"]["worker"] == "claude-sonnet-5-5"
    assert cfg["routes"][0]["worker"] == "gpt-6-2-sol"  # hard edits go to the second vendor
    assert cfg["review"]["reviewer"] == "claude-sonnet-5-5-reviewer"


def test_init_falls_back_to_mock_without_claude(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli.shutil, "which", lambda x: None)
    run("init")
    assert "mock-a" in cli.load_config()["workers"]
