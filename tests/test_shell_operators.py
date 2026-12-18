"""Unquoted shell operators in a [cmd: ...] check are a configuration error, never executed (issue #22). Offline."""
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


def test_issue_repro_is_config_error(env, capsys):
    Path("a.txt").write_text("hello\n")
    start("s1", "1. chained [cmd: grep -q hello a.txt && grep -q nomatch a.txt]")
    capsys.readouterr()
    assert run("verify", "s1") == 1
    out = capsys.readouterr().out
    assert "ERROR 1." in out and "'&&'" in out and "without a shell" in out
    assert "PASS 1." not in out and "FAIL 1." not in out
    t = cli.load_task("s1")
    assert t.get("rounds", 0) == 0 and t["status"] == "awaiting-verification"
    assert t["verification"]["blocked_by"] == "check_config_error"
    assert not Path("seen.txt").exists()  # reviewer never called


def test_rejected_check_is_not_executed_in_verify(env):
    Path("a.txt").write_text("hello\n")
    start("s2", "1. touches [cmd: touch ran.txt && grep -q hello a.txt]")
    assert run("verify", "s2") == 1
    assert not Path("ran.txt").exists() and not Path("&&").exists()  # touch never ran


@pytest.mark.parametrize("op", ["&&", "||", "|", ";", "&", ">", ">>", "<"])
def test_each_operator_rejected_and_not_executed(tmp_path, op):
    marker = tmp_path / "ran.txt"
    cmd = f"python3 -c 'open(\"{marker}\", \"w\").write(\"x\")' {op} echo hi"
    ok, note, failure, config_error = cli.run_check(cmd, str(tmp_path))
    assert not ok and config_error and repr(op) in config_error
    assert not marker.exists()


@pytest.mark.parametrize("cmd", ["echo $(echo hi)", "echo `echo hi`", "echo a|b", "echo hi>out.txt", "echo 2>&1"])
def test_substitution_and_unspaced_operators_rejected(tmp_path, cmd):
    ok, _, _, config_error = cli.run_check(cmd, str(tmp_path))
    assert not ok and config_error
    assert not (tmp_path / "out.txt").exists()


def test_dollar_paren_named(tmp_path):
    assert "'$('" in cli.run_check("echo $(echo hi)", str(tmp_path))[3]
    assert "'`'" in cli.run_check("echo `echo hi`", str(tmp_path))[3]


def test_quoted_operators_run_normally(tmp_path):
    (tmp_path / "f.txt").write_text("a && b\n")
    cwd = str(tmp_path)
    assert cli.run_check("grep -q 'a && b' f.txt", cwd)[0] is True
    assert cli.run_check("grep -q 'a && c' f.txt", cwd)[0] is False  # real exit code 1: ordinary FAIL
    assert cli.run_check("grep -q 'a && c' f.txt", cwd)[3] is None
    assert cli.run_check('python3 -c "print(1 | 2)"', cwd)[0] is True
    assert cli.run_check('python3 -c "import sys; sys.exit(1 | 2)"', cwd)[0] is False
    (tmp_path / "a;b").write_text("")
    assert cli.run_check("test -f 'a;b'", cwd)[0] is True
    assert cli.run_check("test -f 'x;b'", cwd)[0] is False
    assert cli.run_check('echo "$(not run) `nor this`"', cwd)[0] is True


def test_quoted_example_passes_through_verify(env, capsys):
    Path("f.txt").write_text("a && b\n")
    start("q1", "1. quoted [cmd: grep -q 'a && b' f.txt]")
    capsys.readouterr()
    run("verify", "q1")
    out = capsys.readouterr().out
    assert "PASS 1." in out and "config error" not in out


def test_env_prefix_still_not_found_config_error(tmp_path):
    ok, _, _, config_error = cli.run_check("A=1 echo hi", str(tmp_path))
    assert not ok and config_error


@pytest.mark.parametrize("cmd", [
    "echo --opt='x>y'", 'echo --msg="a>b"', 'echo foo="a|b"', "echo a'b;c'",
    "find . -name x -exec echo {} \\;", "echo a\\;b", 'echo "a \\" ; b"',
    'echo "$(x)" "`y`"', "echo '$(x)' '`y`'", "echo '&&' \"||\"", "echo $HOME ${HOME}",
])
def test_quoted_or_escaped_operators_are_literal(tmp_path, cmd):
    assert cli.shell_operator(cmd) is None
    ok, _, _, config_error = cli.run_check(cmd, str(tmp_path))
    assert ok and config_error is None


@pytest.mark.parametrize("cmd,op", [
    ("echo a\necho b", "newline"), ("echo hi 2>&1", ">&"), ("echo (x)", "("), ("echo x)", ")"),
    ("echo a && b", "&&"), ("echo a || b", "||"), ("echo a >> f", ">>"), ("echo $(x)", "$("), ("echo `x`", "`"),
    ("echo 'ok' ; echo", ";"), ('echo "ok" | cat', "|"), ("echo a\\;b ; c", ";"),
])
def test_unquoted_operator_reported_in_full(tmp_path, cmd, op):
    assert cli.shell_operator(cmd) == op
    ok, _, _, config_error = cli.run_check(cmd, str(tmp_path))
    assert not ok and config_error and repr(op) in config_error


def test_unterminated_quote_left_to_shlex(tmp_path):
    assert cli.shell_operator("echo 'a && b") is None
    ok, _, _, config_error = cli.run_check("echo 'a && b", str(tmp_path))
    assert not ok and config_error and "quotation" in config_error
