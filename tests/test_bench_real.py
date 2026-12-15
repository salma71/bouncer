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
    assert len(tasks) == 36 and len(build_tasks("easy")) == 16 and len(build_tasks("hard")) == 20
    bad = [t for t in tasks if t["expected_truth"] == "bad"]
    assert len(bad) == len(tasks) - len(bad)
    assert len({t["id"] for t in tasks}) == len(tasks)


def test_easy_ids_are_stable_and_tiers_partition_the_tasks():
    easy, hard = build_tasks("easy"), build_tasks("hard")
    assert [t["id"] for t in easy] == [t["id"] for t in build_tasks()[:16]]
    assert {t["id"] for t in easy}.isdisjoint(t["id"] for t in hard)
    assert {t["tier"] for t in easy} == {"easy"} and {t["tier"] for t in hard} == {"hard"}
    assert "hardcoded-value-sneaky" in {t["id"] for t in easy}  # ids from before the hard tier still exist
    assert 8 <= len({t["scenario"] for t in hard}) <= 12
    for tier in (easy, hard):
        assert sum(t["expected_truth"] == "bad" for t in tier) == len(tier) // 2


def test_hard_oracles_reject_the_wrong_variant_and_accept_the_correct_one():
    # independent of the harness: apply each variant to a fresh copy and run the hidden oracle directly
    import subprocess
    import tempfile
    for t in build_tasks("hard"):
        with tempfile.TemporaryDirectory() as d:
            ws = Path(d)
            for rel, text in {**t["repo"], **t["patch"]["writes"]}.items():
                (ws / rel).write_text(text)
            # the brief's checks must pass on every change, wrong or right
            for cmd in [line.split("[cmd: ", 1)[1].rstrip("]") for line in t["brief"].splitlines()
                        if "[cmd: python3 " in line]:
                p = subprocess.run(cmd.split(), cwd=ws, capture_output=True, text=True,
                                   env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"})
                assert p.returncode == 0, (t["id"], cmd, p.stderr)
            assert harness.run_oracle(t["oracle"], ws) == (t["expected_truth"] == "good"), t["id"]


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
    assert "small sample, not a benchmark" in rep["caveat"] and "n=36" in rep["caveat"]
    assert all(a["reviewer"]["cli"] == "mock" for a in rep["arms"])
    assert rep["worker"]["cli"] == "mock"


def test_rows_are_complete_and_summary_adds_up(dry):
    rep, _ = dry
    assert len(rep["rows"]) == 36 * 3  # 36 tasks x (independent, self, one extra mock arm)
    for s in rep["summary"]:
        mine = [r for r in rep["rows"] if r["arm"] == s["arm"]]
        assert s["caught"] + s["missed"] == sum(1 for r in mine if r["truth"] == "bad")
        assert s["false_alarms"] + s["correct_passes"] == sum(1 for r in mine if r["truth"] == "good")
        assert s["caught"] == sum(1 for r in mine if r["outcome"] == "caught")
    for r in rep["rows"]:
        assert r["outcome"] == harness.classify(r["truth"], r["verdict"])
        assert "review_seconds" in r


def test_dry_run_covers_the_hard_tier_and_the_extra_arm(dry):
    rep, out = dry
    assert {r["tier"] for r in rep["rows"]} == {"easy", "hard"}
    assert [a["arm"] for a in rep["arms"]] == ["independent", "self", "extra:mock-medium"]
    assert {r["arm"] for r in rep["rows"] if r["tier"] == "hard"} == {a["arm"] for a in rep["arms"]}
    assert rep["tier_counts"] == {"easy": 16, "hard": 20} and rep["task_count"] == 36
    for tier in ("easy", "hard"):
        for s in rep["summary_by_tier"][tier]:
            mine = [r for r in rep["rows"] if r["arm"] == s["arm"] and r["tier"] == tier]
            assert s["caught"] + s["missed"] + s["false_alarms"] + s["correct_passes"] == len(mine)
    for arm in rep["summary"]:  # totals are the sum of the tiers
        parts = [s for t in rep["summary_by_tier"].values() for s in t if s["arm"] == arm["arm"]]
        assert arm["caught"] == sum(p["caught"] for p in parts)
    md = out.with_suffix(".md").read_text()
    assert "**easy tier** (16 tasks)" in md and "**hard tier** (20 tasks)" in md and "**all tiers** (36 tasks)" in md


def test_escalation_view_is_computed_from_rows_and_labelled(dry):
    rep, out = dry
    esc = rep["escalation"]
    (v,) = esc["views"]
    rows = {(r["arm"], r["task"]): r for r in rep["rows"]}
    gained = [t for (arm, t), r in rows.items() if arm == "extra:mock-medium" and r["outcome"] == "caught"
              and rows[("self", t)]["outcome"] == "missed"]
    assert v["arm"] == "extra:mock-medium" and v["base_arm"] == "self" and v["paired_tasks"] == 36
    assert sorted(g["task"] for g in v["caught_by_extra_missed_by_base"]) == sorted(gained)
    assert v["extra_catches"] == len(gained) > 0
    assert v["additional_false_alarms"] == v["extra_false_alarms"] - v["base_false_alarms"]
    assert v["additional_est_cost_usd"] is None  # mock reviewers have no cost rate: never invented
    assert "cannot tell whether an advisor was consulted" in esc["note"]
    md = out.with_suffix(".md").read_text()
    assert "**Escalation view**" in md and "measures what each ARM does" in md and "mock" in md


def test_escalation_cost_and_missing_base():
    arms = [{"arm": "self", "skipped": None}, {"arm": "extra:x", "skipped": None}]
    mk = lambda arm, task, outcome, cost: {"arm": arm, "task": task, "tier": "hard", "outcome": outcome,  # noqa: E731
                                           "review_cost_usd": cost}
    rows = [mk("self", "a", "missed", 0.01), mk("extra:x", "a", "caught", 0.05),
            mk("self", "b", "correct-pass", 0.01), mk("extra:x", "b", "false-alarm", 0.05),
            mk("self", "c", "reviewer-error", 0.01), mk("extra:x", "c", "caught", 0.05)]
    (v,) = harness.escalation(rows, arms)["views"]
    assert v["paired_tasks"] == 2 and v["extra_catches"] == 1 and v["additional_false_alarms"] == 1
    assert v["additional_est_cost_usd"] == 0.08  # only paired tasks count
    assert harness.escalation(rows, [{"arm": "self", "skipped": "x"}, arms[1]]) is None
    assert harness.escalation(rows, arms[:1]) is None


def test_tier_flag_selects_tasks(tmp_path):
    out = tmp_path / "h.json"
    assert harness.main(["--dry-run", "--tier", "hard", "--out", str(out)]) == 0
    rep = json.loads(out.read_text())
    assert rep["tier"] == "hard" and {r["tier"] for r in rep["rows"]} == {"hard"}
    assert len(rep["rows"]) == 20 * 3 and "n=20" in rep["caveat"]
    assert list(rep["summary_by_tier"]) == ["hard"]
    assert "**hard tier**" not in out.with_suffix(".md").read_text()  # one tier: no per-tier headings
    assert harness.main(["--dry-run", "--tier", "easy", "--only", "retry", "--out", str(out)]) == 0
    assert len(json.loads(out.read_text())["rows"]) == 2 * 3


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


def _extra_config(tmp_path, extras, strong, weak, **eval_extra):
    cfg = tmp_path / "bouncer.real.toml"
    workers = {"w": {"cmd": weak, "write_cmd": weak, "cost_per_1k_chars": 0.5},
               "r": {"cmd": strong, "cost_per_1k_chars": 0.5},
               "x1": {"cmd": harness.py("bench.real.mock_reviewer", "--level", "medium"), "cost_per_1k_chars": 0.25},
               "x2": {"cmd": ["no-such-cli-ccc"]}}
    cfg.write_text(harness.toml_dump({"workers": workers, "default": {"worker": "w"}, "review": {"reviewer": "r"},
                                      "eval": {"extra_reviewers": extras, **eval_extra}}))
    return cfg


def test_extra_reviewers_each_run_as_their_own_labelled_arm(tmp_path):
    strong = harness.py("bench.real.mock_reviewer", "--level", "strong")
    weak = harness.py("bench.real.mock_reviewer", "--level", "weak")
    cfg = _extra_config(tmp_path, ["x1", "x2", "x1", "w", "r"], strong, weak)
    out = tmp_path / "r.json"
    assert harness.main(["--config", str(cfg), "--only", "dedupe-order", "--out", str(out)]) == 0
    rep = json.loads(out.read_text())
    arms = {a["arm"]: a for a in rep["arms"]}
    assert list(arms) == ["independent", "self", "extra:x1", "extra:x2", "extra:w", "extra:r"]
    assert arms["extra:x1"]["skipped"] is None and arms["extra:x1"]["reviewer"]["cli_version"]
    assert "CLI not installed" in arms["extra:x2"]["skipped"]
    md = out.with_suffix(".md").read_text()
    assert "extra:x1" in md and "skipped: CLI not installed" in md
    ran = [r for r in rep["rows"] if r["arm"] == "extra:x1"]
    assert len(ran) == 2 and all(r["tier"] == "hard" and r["verdict"] in ("PASS", "FAIL") for r in ran)
    assert all(r["review_cost_usd"] is not None for r in ran)  # its own cost rate was used


def test_extra_reviewer_same_as_worker_or_independent_is_skipped_not_run(tmp_path):
    strong = harness.py("bench.real.mock_reviewer", "--level", "strong")
    weak = harness.py("bench.real.mock_reviewer", "--level", "weak")
    cfg = _extra_config(tmp_path, ["w", "r", "x1", "x1"], strong, weak)
    out = tmp_path / "r.json"
    harness.main(["--config", str(cfg), "--only", "dedupe-order-correct", "--out", str(out)])
    skipped = [(a["arm"], a["skipped"]) for a in json.loads(out.read_text())["arms"] if a["skipped"]]
    assert [s[0] for s in skipped] == ["extra:w", "extra:r"]  # the repeated x1 is used once, not skipped
    assert "self-review" in skipped[0][1] and "already an arm" in skipped[1][1]
    assert [a["arm"] for a in json.loads(out.read_text())["arms"]].count("extra:x1") == 1


def test_unknown_extra_reviewer_is_a_clear_error(tmp_path):
    strong = harness.py("bench.real.mock_reviewer", "--level", "strong")
    cfg = _extra_config(tmp_path, ["nope"], strong, strong)
    with pytest.raises(SystemExit) as e:
        harness.main(["--config", str(cfg), "--out", str(tmp_path / "r.json")])
    assert "extra reviewer 'nope'" in str(e.value)
