"""The offline bench harness runs end to end and its results are honestly labelled. No network, no model."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # bare `pytest` does not put the repo root on sys.path
from bench import run as bench  # noqa: E402


@pytest.fixture(scope="module")
def report():
    return bench.run_all()


def test_every_task_matches_its_expectation(report):
    s = report["summary"]
    wrong = [f"{r['task']}/{r['variant']}: expected {r['expected']}, got {r['actual']}"
             for r in report["rows"] if r["result"] in ("FAIL", "XPASS")]
    assert not wrong, "\n".join(wrong)
    assert s["FAIL"] == 0 and s["XPASS"] == 0
    assert s["tasks"] >= 15 and s["variants"] >= 30


def test_known_issue_is_documented_not_silently_passing(report):
    row = next(r for r in report["rows"] if r["task"] == "t10-scope-deleted-file")
    assert row["result"] == "XFAIL" and "scope_result" in row["known_issue"]
    assert all(r["known_issue"] for r in report["rows"] if r["result"] == "XFAIL")


def test_results_are_labelled_mock_everywhere(report, capsys):
    assert report["reviewer"] == "mock"
    assert all(r["reviewer"] == "mock" for r in report["rows"])
    assert "not the quality of any real model" in report["disclaimer"]
    assert "REVIEWER IS A MOCK" in bench.table(report)
    assert "Mock reviewer." in bench.markdown(report)
    assert "mock:" in bench.table(report)


def test_main_writes_json_and_exits_zero(tmp_path, capsys):
    out = tmp_path / "r.json"
    assert bench.main(["--only", "t01", "--only", "t20", "--out", str(out)]) == 0
    data = json.loads(out.read_text())
    assert data["reviewer"] == "mock" and {r["task"] for r in data["rows"]} == {"t01-correct-fix", "t20-approval-gate"}
    assert "REVIEWER IS A MOCK" in capsys.readouterr().out


def test_judge_reports_mismatches_and_known_issues():
    actual = {"status": "done", "gate": []}
    assert bench.judge({"status": "done"}, actual, None) == "ok"
    assert bench.judge({"status": "blocked"}, actual, None) == "FAIL"
    assert bench.judge({"status": "blocked"}, actual, "a bug") == "XFAIL"
    assert bench.judge({"status": "done"}, actual, "a bug") == "XPASS"  # fixed: remove the marker


def test_a_wrong_expectation_makes_the_runner_fail(monkeypatch, tmp_path):
    real = bench.load_tasks

    def tampered(only=None):
        tasks = real(only)
        tasks[0]["variants"][0]["expected"] = {"status": "blocked"}
        return tasks

    monkeypatch.setattr(bench, "load_tasks", tampered)
    assert bench.main(["--only", "t01", "--out", str(tmp_path / "r.json")]) == 1


def test_every_fixture_has_the_documented_shape():
    for t in bench.load_tasks():
        assert (t["dir"] / "repo").is_dir() and t["brief"].count("DONE WHEN:") == 1
        assert t["variants"] and all("expected" in v and "name" in v for v in t["variants"])
