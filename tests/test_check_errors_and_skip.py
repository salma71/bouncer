"""Unrunnable checks are configuration errors (no round used); [skip: ...] / N/A: criteria are out of scope. Offline."""
from pathlib import Path

import pytest

from bouncer import cli
from tests.test_advisor import (APPROACH, OTHER_APPROACH, attempt, modes,  # noqa: F401
                                start as adv_start, verify as adv_verify, workspace)
from tests.test_review_patch import env, run, seen  # noqa: F401  (env is a fixture)


def brief(*lines):
    return "x\nDONE WHEN:\n" + "\n".join(lines) + "\n"


def start(label, *lines):
    run("run", "--label", label, "--type", "edit", "--prompt", brief(*lines))


def test_command_not_found_is_config_error_not_a_round(env, capsys):
    start("c1", "1. tool runs [cmd: definitely-not-a-real-binary-xyz --x]")
    capsys.readouterr()
    assert run("verify", "c1") == 1
    out = capsys.readouterr().out
    assert "ERROR 1." in out and "config error" in out and "without a shell" in out
    t = cli.load_task("c1")
    assert t.get("rounds", 0) == 0
    assert t["status"] == "awaiting-verification"
    assert t["verification"]["blocked_by"] == "check_config_error"
    assert not Path("seen.txt").exists()  # no reviewer call
    assert run("verify", "c1") == 1  # repeatable, still no round used
    assert cli.load_task("c1").get("rounds", 0) == 0


def test_unbalanced_quote_is_config_error(env, capsys):
    start("c2", "1. quoting [cmd: python3 -c 'print(1]")
    capsys.readouterr()
    assert run("verify", "c2") == 1
    assert "ERROR 1." in capsys.readouterr().out
    t = cli.load_task("c2")
    assert t.get("rounds", 0) == 0 and t["verification"]["blocked_by"] == "check_config_error"


def test_shell_operator_command_not_found_is_config_error(env):
    start("c3", "1. chained [cmd: nosuchtool_abc && echo hi]")
    assert run("verify", "c3") == 1
    assert cli.load_task("c3").get("rounds", 0) == 0


def test_nonzero_exit_still_consumes_a_round(env, capsys):
    start("n1", "1. fails [cmd: python3 -c 'import sys; sys.exit(3)']")
    capsys.readouterr()
    assert run("verify", "n1") == 1
    assert "FAIL 1." in capsys.readouterr().out
    t = cli.load_task("n1")
    assert t["rounds"] == 1 and t["status"] == "blocked"
    assert "blocked_by" not in t["verification"]


def test_config_error_keeps_prior_status_and_rounds(env):
    start("c4", "1. fails [cmd: python3 -c 'import sys; sys.exit(1)']")
    run("verify", "c4")
    t = cli.load_task("c4")
    assert t["rounds"] == 1
    t["prompt"] = brief("1. missing [cmd: no-such-binary-qq]")
    cli.save_task(t)
    assert run("verify", "c4") == 1
    t = cli.load_task("c4")
    assert t["rounds"] == 1 and t["status"] == "blocked"


def test_skip_marker_shown_and_excluded(env, capsys):
    start("s1", "1. real [cmd: python3 -c pass]", "2. [skip: no UI in this repo] screenshots match",
          "3. n/a: covered by task 9")
    capsys.readouterr()
    assert run("verify", "s1") == 0
    out = capsys.readouterr().out
    assert "SKIP 2. screenshots match  [out of scope: no UI in this repo]" in out
    assert "SKIP 3." in out and "[out of scope: covered by task 9]" in out
    t = cli.load_task("s1")
    assert t["status"] == "done"
    crit = {c["id"]: c for c in t["verification"]["criteria"]}
    assert crit[2]["skipped"] is True and crit[2]["skip_reason"] == "no UI in this repo"
    assert crit[2]["pass"] is False  # never counted as a pass
    assert not crit[1].get("skipped")
    text = seen()
    assert "SKIPPED (out of scope, not a pass) 2." in text and "no UI in this repo" in text
    assert "PASS 2." not in text and "FAIL 2." not in text


def test_skip_does_not_rescue_a_failure(env):
    start("s2", "1. fails [cmd: python3 -c 'import sys; sys.exit(1)']", "2. [skip: nope] other")
    assert run("verify", "s2") == 1
    assert cli.load_task("s2")["status"] == "blocked"


def test_all_skipped_is_refused(env):
    start("s3", "1. [skip: not needed] a", "2. N/A: not needed")
    with pytest.raises(SystemExit) as e:
        run("verify", "s3")
    assert "nothing left to verify" in str(e.value.code)
    assert cli.load_task("s3")["status"] == "awaiting-verification"


def test_skip_never_counts_as_a_manual_pass(env):
    start("s4", "1. [skip: n/a] only item", "2. judged by a human")
    Path("ev.txt").write_text("1. PASS: trust me\n")
    assert run("verify", "s4", "--evidence", "ev.txt") == 1  # item 2 has no evidence
    crit = {c["id"]: c for c in cli.load_task("s4")["verification"]["criteria"]}
    assert crit[1]["pass"] is False and crit[1]["skipped"] is True


def test_verify_all_and_run_verify_handle_both(env, capsys):
    assert run("run", "--label", "a1", "--type", "edit", "--verify",
               "--prompt", brief("1. ok [cmd: python3 -c pass]", "2. N/A: later")) == 0
    assert "SKIP 2. later  [out of scope: later]" in capsys.readouterr().out
    t1 = cli.load_task("a1")
    assert t1["status"] == "done"
    assert [c.get("skipped", False) for c in t1["verification"]["criteria"]] == [False, True]
    start("a2", "1. broken [cmd: no-such-binary-zz]")
    assert run("verify", "--all") == 1
    assert cli.load_task("a2")["status"] == "awaiting-verification"
    assert cli.load_task("a2").get("rounds", 0) == 0


def test_parse_criteria_skip_cases():
    c = cli.parse_criteria(brief(
        "1. [skip: no network] fetch works [cmd: curl x]",
        "2. [SKIP:reason here]",
        "3. N/A: not relevant",
        "4. n/a: lower case",
        "5. NA means nothing [cmd: true]",
        "6. mentions [skip: inside] later",
        "7. normal [cmd: test -f x]"))
    assert c[0] == {"id": 1, "text": "fetch works", "cmd": None, "skipped": True, "skip_reason": "no network"}
    assert c[1]["skipped"] and c[1]["skip_reason"] == "reason here" and c[1]["text"] == "reason here"
    assert c[2]["skipped"] and c[2]["skip_reason"] == "not relevant"
    assert c[3]["skipped"] and c[3]["skip_reason"] == "lower case"
    assert not c[4].get("skipped") and c[4]["cmd"] == "true"
    assert not c[5].get("skipped") and not c[5]["cmd"]
    assert c[6] == {"id": 7, "text": "normal", "cmd": "test -f x"}


def test_run_check_flags_config_errors(tmp_path):
    ok, _, _, err = cli.run_check("python3 -c pass", str(tmp_path))
    assert ok and err is None
    ok, _, _, err = cli.run_check("no-such-binary-qq", str(tmp_path))
    assert not ok and err
    ok, _, _, err = cli.run_check("echo 'unbalanced", str(tmp_path))
    assert not ok and err
    for empty in ("", "   "):
        ok, _, _, err = cli.run_check(empty, str(tmp_path))
        assert not ok and err
    ok, _, _, err = cli.run_check("python3 -c 'import sys; sys.exit(2)'", str(tmp_path))
    assert not ok and err is None


def test_blank_cmd_in_brief_is_config_error(env, capsys):
    start("e1", "1. blank [cmd:   ]")
    capsys.readouterr()
    assert run("verify", "e1") == 1
    assert "ERROR 1." in capsys.readouterr().out
    assert cli.load_task("e1").get("rounds", 0) == 0


def test_skip_reason_ends_at_first_bracket():
    c = cli.parse_criteria(brief("1. [skip: see [docs] page] text"))[0]
    assert c["skipped"] and c["skip_reason"] == "see [docs"
    assert c["text"] == "page] text"


def test_config_error_after_advisor_feedback_uses_no_round(workspace, monkeypatch, capsys):
    real = cli.run_check
    calls = []

    def flaky(cmd, cwd, label=None):
        calls.append(1)
        if len(calls) == 4:  # the re-check after the advisor-resumed implementation
            return False, "boom", None, "boom"
        return real(cmd, cwd, label)

    monkeypatch.setattr(cli, "run_check", flaky)
    assert adv_start(workspace, candidate="return a + b\n", diagnostic=attempt(APPROACH)) == 0
    assert adv_verify() == 1 and adv_verify() == 1
    assert adv_start(workspace, force=True, candidate="total += b\n", diagnostic=attempt(OTHER_APPROACH)) == 0
    capsys.readouterr()
    assert adv_verify() == 1
    assert "ERROR 1." in capsys.readouterr().out
    t = cli.load_task("calculation")
    assert t["rounds"] == 2  # unchanged by the config error
    assert t["status"] == "awaiting-verification"
    assert t["verification"]["blocked_by"] == "check_config_error"
    assert "review" not in modes(workspace)[-1:]
