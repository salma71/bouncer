"""The first five minutes: what `init` suggests must work, and failures must say why."""
import shlex
import sys
from pathlib import Path

import pytest

from bouncer import cli


def run(*args):
    return cli.main(list(args))


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BOUNCER_HOME", str(tmp_path / ".bouncer"))
    monkeypatch.setenv("PYTHONPATH", str(Path(cli.__file__).parents[1]))
    cli.subprocess.run(["git", "init", "-q"], check=True)
    run("init", "--template", "mock")
    return tmp_path


def test_mock_config_holds_no_interpreter_path(repo):
    text = Path("bouncer.toml").read_text()
    assert sys.executable not in text and '"{python}"' in text
    assert cli.load_config()["workers"]["mock-a"]["write_cmd"][0] == sys.executable


def test_suggested_commands_block_then_pass(repo, capsys):
    run("init", "--template", "mock", "--force")
    hint = next(l for l in capsys.readouterr().out.splitlines() if "bouncer run " in l)
    args = shlex.split(hint.replace("$'", "'"))[1:]
    args[-1] = args[-1].replace("\\n", "\n")  # what the shell's $'...' does
    assert run(*args) == 0
    assert run("verify", "hello") == 1
    Path("HELLO.md").write_text("hi\n")
    assert run("verify", "hello") == 0
    assert "mock reviewer, not a real review" in capsys.readouterr().out


def test_failed_run_says_why(repo, capsys):
    p = Path("bouncer.toml")
    p.write_text(p.read_text().replace('"{python}", "-m", "bouncer.mock_worker"', '"no-such-bouncer-bin"'))
    assert run("run", "--label", "f", "--prompt", "x") == 1
    assert "worker binary not found: no-such-bouncer-bin" in capsys.readouterr().out


def test_failed_run_with_empty_stderr_shows_stdout(repo, capsys):
    p = Path("bouncer.toml")
    script = "print('real reason'); raise SystemExit(3)"
    p.write_text(p.read_text().replace('"-m", "bouncer.mock_worker"', f'"-c", "{script}"'))
    assert run("run", "--label", "f", "--prompt", "x") == 1
    assert "exit 3: real reason" in capsys.readouterr().out


def test_missing_done_when_shows_an_example(repo):
    run("run", "--label", "n", "--prompt", "say hi")
    with pytest.raises(SystemExit) as e:
        run("verify", "n")
    assert "[cmd: test -f HELLO.md]" in str(e.value)
