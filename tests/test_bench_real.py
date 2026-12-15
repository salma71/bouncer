"""Tests for the opt-in real-model harness itself. Dry-run only: no model, no network, no CLI, no key."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # bare `pytest` does not put the repo root on sys.path
from bench.real import harness  # noqa: E402
from bench.real.tasks import build_tasks  # noqa: E402


@pytest.fixture(scope="module")
def dry(tmp_path_factory):
    out = tmp_path_factory.mktemp("real") / "dry.json"
    assert harness.main(["--dry-run", "--out", str(out)]) == 0
    return json.loads(out.read_text()), out


def test_task_mix_is_balanced_and_sized():
    tasks = build_tasks()
    assert 12 <= len(tasks) <= 20
    bad = [t for t in tasks if t["expected_truth"] == "bad"]
    assert len(bad) == len(tasks) - len(bad)
    assert len({t["id"] for t in tasks}) == len(tasks)


def test_every_task_passes_its_checks_and_the_hidden_oracle_labels_it(dry):
    rep, _ = dry  # run_task raises if the oracle disagrees with a task's expected label
    assert all(r["checks_passed"] for r in rep["rows"])  # wrong patches must slip past the cmd checks
    truth = {r["task"]: r["truth"] for r in rep["rows"]}
    for t in build_tasks():
        assert truth[t["id"]] == t["expected_truth"]


def test_dry_run_is_labelled_mock_and_small_sample(dry):
    rep, out = dry
    md = out.with_suffix(".md").read_text()
    assert rep["dry_run"] and "DRY RUN" in rep["label"]
    assert "mock regex heuristics, not models" in md
    assert "small sample, not a benchmark" in rep["caveat"] and "n=16" in rep["caveat"]
    assert all(a["reviewer"]["cli"] == "mock" for a in rep["arms"])
    assert rep["worker"]["cli"] == "mock"


def test_rows_are_complete_and_summary_adds_up(dry):
    rep, _ = dry
    assert len(rep["rows"]) == 16 * 2
    for s in rep["summary"]:
        mine = [r for r in rep["rows"] if r["arm"] == s["arm"]]
        assert s["caught"] + s["missed"] == sum(1 for r in mine if r["truth"] == "bad")
        assert s["false_alarms"] + s["correct_passes"] == sum(1 for r in mine if r["truth"] == "good")
        assert s["caught"] == sum(1 for r in mine if r["outcome"] == "caught")
    for r in rep["rows"]:
        assert r["outcome"] == harness.classify(r["truth"], r["verdict"])
        assert "review_seconds" in r


def test_no_local_paths_in_outputs(dry):
    _, out = dry
    for f in (out, out.with_suffix(".md")):
        text = f.read_text()
        assert "/" + "Users/" not in text and "/private/" not in text and "/tmp/" not in text


def test_classify():
    assert harness.classify("bad", "FAIL") == "caught"
    assert harness.classify("bad", "PASS") == "missed"
    assert harness.classify("good", "FAIL") == "false-alarm"
    assert harness.classify("good", "PASS") == "correct-pass"
    assert harness.classify("bad", "error") == "reviewer-error"  # an unparsable reply is never a catch


def test_parse_verdict_needs_the_first_line():
    assert harness.parse_verdict("VERDICT: FAIL\n1. no") == "FAIL"
    assert harness.parse_verdict("verdict: pass\n") == "PASS"
    assert harness.parse_verdict("Looks fine\nVERDICT: PASS") == "error"
    assert harness.parse_verdict("") == "error"


def test_model_extraction_never_guesses():
    assert harness.model_of(["claude", "-p", "--model", "m1"]) == "m1"
    assert harness.model_of(["codex", "exec", "-m", "m2", "-"]) == "m2"
    assert harness.model_of(["tool", "--model=m3"]) == "m3"
    assert harness.model_of(["tool", "-p"]) == "not named in the cmd"


def test_toml_dump_round_trips():
    import tomllib
    d = {"workers": {"w": {"cmd": ["a", "b c"], "cost_per_1k_chars": 0.01,
                           "effort_args": {"low": ["--effort", "low"]}}},
         "default": {"worker": "w"}, "review": {"max_rounds": 1}}
    assert tomllib.loads(harness.toml_dump(d)) == d


def _config(tmp_path, worker_cmd, reviewer_cmd):
    cfg = tmp_path / "bouncer.real.toml"
    cfg.write_text(harness.toml_dump({
        "workers": {"w": {"cmd": worker_cmd, "write_cmd": worker_cmd, "cost_per_1k_chars": 0.5},
                    "r": {"cmd": reviewer_cmd, "cost_per_1k_chars": 0.5}},
        "default": {"worker": "w"}, "review": {"reviewer": "r"}}))
    return cfg


def test_missing_cli_skips_the_arm_and_says_so(tmp_path):
    strong = harness.py("bench.real.mock_reviewer", "--level", "strong")
    cfg = _config(tmp_path, ["definitely-not-an-installed-cli-xyz", "-p"], strong)
    out = tmp_path / "r.json"
    assert harness.main(["--config", str(cfg), "--only", "hardcoded-value-sneaky", "--out", str(out)]) == 0
    rep = json.loads(out.read_text())
    arms = {a["arm"]: a for a in rep["arms"]}
    assert "CLI not installed" in arms["self"]["skipped"] and arms["independent"]["skipped"] is None
    rows = {r["arm"]: r for r in rep["rows"]}
    assert rows["self"]["outcome"] == "skipped" and rows["independent"]["outcome"] == "caught"
    assert rows["independent"]["review_cost_usd"] is not None  # a configured rate gives an estimate
    assert "skipped: CLI not installed" in out.with_suffix(".md").read_text()


def test_all_arms_skipped_runs_nothing_and_exits_2(tmp_path):
    cfg = _config(tmp_path, ["no-such-cli-aaa"], ["no-such-cli-bbb"])
    out = tmp_path / "r.json"
    assert harness.main(["--config", str(cfg), "--out", str(out)]) == 2
    assert json.loads(out.read_text())["rows"] == []


def test_same_worker_and_reviewer_is_not_called_independent(tmp_path):
    cfg = _config(tmp_path, harness.py("bench.real.mock_reviewer", "--level", "weak"),
                  harness.py("bench.real.mock_reviewer", "--level", "weak"))
    out = tmp_path / "r.json"
    harness.main(["--config", str(cfg), "--reviewer", "w", "--only", "retry-count-correct", "--out", str(out)])
    arms = {a["arm"]: a for a in json.loads(out.read_text())["arms"]}
    assert "same worker" in arms["independent"]["skipped"]


def test_env_helper_restores_bouncer_home(monkeypatch):
    import os
    monkeypatch.delenv("BOUNCER_HOME", raising=False)
    with harness.Env(BOUNCER_HOME="/x"):
        assert os.environ["BOUNCER_HOME"] == "/x"
    assert "BOUNCER_HOME" not in os.environ


def test_readme_results_state_their_limits():
    text = (ROOT / "README.md").read_text()
    sec = text.split("## Does it actually catch things?", 1)[1].split("\n---\n", 1)[0]
    # real numbers are in, so the caveats must travel with them
    assert "_not run yet_" not in sec
    assert "small sample, not a benchmark" in sec
    assert "does **not** show" in sec
