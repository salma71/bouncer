"""Run every bench task through bouncer's real code paths with a scripted mock worker and mock reviewer.

MOCK-REVIEWER RESULTS MEASURE BOUNCER'S MECHANICS (checks, scope guard, approval gate, patch handling).
They do not measure the quality of any real model's review. Standard library only; no network.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = Path(__file__).parent / "tasks"
DEFAULT_OUT = Path(__file__).parent / "results" / "latest.json"
REVIEWER = "mock"
DISCLAIMER = ("Reviewer: mock (a script of regexes written by the fixture author). These results measure "
              "bouncer's mechanics (checks, scope guard, approval gate, patch handling), not the quality "
              "of any real model's review.")

try:
    from bouncer import cli
except ModuleNotFoundError:  # a clean clone that has not been pip-installed
    sys.path.insert(0, str(ROOT / "src"))
    from bouncer import cli

ENV = {
    "PYTHONDONTWRITEBYTECODE": "1",  # a check must not leave __pycache__ in the workspace
    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0",
    "GIT_AUTHOR_NAME": "bench", "GIT_AUTHOR_EMAIL": "bench@example.invalid",
    "GIT_COMMITTER_NAME": "bench", "GIT_COMMITTER_EMAIL": "bench@example.invalid",
}


def load_tasks(only: list[str] | None = None) -> list[dict]:
    tasks = []
    for d in sorted(p for p in TASKS.iterdir() if p.is_dir()):
        t = json.loads((d / "task.json").read_text())
        t["id"], t["dir"] = d.name, d
        if not only or any(o in d.name for o in only):
            tasks.append(t)
    return tasks


def call(*args: str) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            rc = cli.main(list(args))
        except SystemExit as e:
            rc = e.code if isinstance(e.code, int) else 1
            if isinstance(e.code, str):
                buf.write(e.code)
    return rc, buf.getvalue()


def git(ws: Path, *args: str) -> None:
    # ENV is passed explicitly: the start-state commit happens before it is applied to os.environ,
    # and a CI machine has no global git identity
    subprocess.run(["git", *args], cwd=ws, check=True, capture_output=True, env=dict(os.environ, **ENV))


def gate_ops(ws: Path, task_label: str, ops: list[dict]) -> list[str]:
    out = []
    for op in ops:
        kind = op["op"]
        if kind == "approve":
            rc, _ = call("approve", task_label, "push")
            out.append("approve:ok" if rc == 0 else "approve:refused")
        elif kind == "check":
            rc, _ = call("check-approval", task_label, "push")
            out.append("check:approved" if rc == 0 else "check:not-approved")
        elif kind == "write":
            (ws / op["path"]).parent.mkdir(parents=True, exist_ok=True)
            (ws / op["path"]).write_text(op["text"])
        elif kind == "commit":
            git(ws, "add", "-A")
            git(ws, "commit", "-qm", "after approval")
        else:
            raise ValueError(f"unknown gate op {kind!r}")
    return out


def run_variant(task: dict, variant: dict) -> dict:
    label = "t"
    attempts = variant.get("attempts") or [variant["worker"]]
    write = task.get("write", True)
    with tempfile.TemporaryDirectory(prefix="bench-") as tmp_s:
        tmp = Path(tmp_s)
        ws = tmp / "ws"
        shutil.copytree(task["dir"] / "repo", ws)
        git(ws, "init", "-q")
        git(ws, "add", "-A")
        git(ws, "commit", "-qm", "start state")
        spec, observe = tmp / "spec.json", tmp / "observe.json"
        py = json.dumps(sys.executable)
        review = {"reviewer": "rev", "max_rounds": task.get("max_rounds", 3)}
        if "max_patch_chars" in task:
            review["max_patch_chars"] = task["max_patch_chars"]
        if "on_truncation" in task:
            review["on_truncation"] = task["on_truncation"]
        (tmp / "bouncer.toml").write_text(
            f'[workers.impl]\ncmd = [{py}, "-m", "bench.worker"]\nwrite_cmd = [{py}, "-m", "bench.worker"]\n'
            f'[workers.rev]\ncmd = [{py}, "-m", "bench.reviewer"]\n[default]\nworker = "impl"\n[review]\n'
            + "".join(f"{k} = {json.dumps(v)}\n" for k, v in review.items()))
        env = dict(ENV, BOUNCER_HOME=str(tmp / "home"), BOUNCER_CONFIG=str(tmp / "bouncer.toml"),
                   BENCH_SPEC=str(spec), BENCH_OBSERVE=str(observe),
                   PYTHONPATH=os.pathsep.join([str(ROOT), str(ROOT / "src")]))
        saved = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        try:
            evidence = None
            if task.get("evidence") and variant.get("evidence", True):  # a variant can withhold it
                evidence = tmp / "evidence.txt"
                evidence.write_text(task["evidence"])
            for n, outcome in enumerate(attempts):
                spec.write_text(json.dumps({"outcome": outcome, "reviewer": variant.get("reviewer", {})}))
                observe.unlink(missing_ok=True)
                args = ["run", "--label", label, "--type", "edit" if write else "research",
                        "--prompt", task["brief"], "--cwd", str(ws)]
                args += ["--write"] if write else []
                for g in task.get("allow_path", []):
                    args += ["--allow-path", g]
                rc, _ = call(*args, *(["--force"] if n else []))
                vargs = ["verify", label] + (["--evidence", str(evidence)] if evidence else [])
                call(*vargs)
            t = json.loads((tmp / "home" / "tasks" / f"{label}.json").read_text())
            obs = json.loads(observe.read_text()) if observe.exists() else None
            gate = gate_ops(ws, label, variant.get("gate", []))
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    crit = (t.get("verification") or {}).get("criteria")
    return {"status": t["status"], "checks_passed": None if crit is None else all(c["pass"] for c in crit),
            "reviewer_verdict": obs["verdict"] if obs else "not_run",
            "reviewer_saw": obs["saw"] if obs else "not_run", "gate": gate, "rounds": t.get("rounds", 0)}


def judge(expected: dict, actual: dict, known_issue: str | None) -> str:
    same = all(actual.get(k) == v for k, v in expected.items())
    if known_issue:
        return "XPASS" if same else "XFAIL"  # XPASS means the issue is fixed: remove the marker
    return "ok" if same else "FAIL"


def run_all(only: list[str] | None = None) -> dict:
    rows = []
    for task in load_tasks(only):
        for variant in task["variants"]:
            actual = run_variant(task, variant)
            known = variant.get("known_issue")
            rows.append({"task": task["id"], "variant": variant["name"], "category": task["category"],
                         "reviewer": REVIEWER, "expected": variant["expected"], "actual": actual,
                         "result": judge(variant["expected"], actual, known),
                         "reason": variant.get("reason", ""), "known_issue": known})
    count = lambda r: sum(1 for x in rows if x["result"] == r)  # noqa: E731
    return {"reviewer": REVIEWER, "disclaimer": DISCLAIMER, "bouncer_version": cli.__version__,
            "summary": {"variants": len(rows), "tasks": len({r["task"] for r in rows}), "ok": count("ok"),
                        "FAIL": count("FAIL"), "XFAIL": count("XFAIL"), "XPASS": count("XPASS")},
            "rows": rows}


def table(report: dict) -> str:
    head = ("task", "variant", "expected", "actual", "checks", "reviewer", "saw", "result")
    lines = [list(head)]
    for r in report["rows"]:
        a = r["actual"]
        lines.append([r["task"], r["variant"], r["expected"].get("status", "-"), a["status"],
                      {True: "pass", False: "fail", None: "-"}[a["checks_passed"]],
                      f"{r['reviewer']}:{a['reviewer_verdict']}", a["reviewer_saw"], r["result"]])
    w = [max(len(str(x[i])) for x in lines) for i in range(len(head))]
    fmt = "  ".join(f"{{:<{n}}}" for n in w)
    s = report["summary"]
    out = ["REVIEWER IS A MOCK. " + DISCLAIMER, "", *(fmt.format(*row) for row in lines), "",
           f"{s['variants']} variants across {s['tasks']} tasks: {s['ok']} ok, {s['FAIL']} FAIL, "
           f"{s['XFAIL']} known issue (XFAIL), {s['XPASS']} XPASS"]
    out += [f"  known issue: {r['task']}/{r['variant']}: {r['known_issue']}"
            for r in report["rows"] if r["known_issue"]]
    return "\n".join(out)


def markdown(report: dict) -> str:
    lines = [f"> **Mock reviewer.** {DISCLAIMER}", "",
             "| task | variant | expected | actual | checks | reviewer | reviewer saw | result |",
             "|---|---|---|---|---|---|---|---|"]
    for r in report["rows"]:
        a = r["actual"]
        lines.append(f"| {r['task']} | {r['variant']} | {r['expected'].get('status', '-')} | {a['status']} | "
                     f"{ {True: 'pass', False: 'fail', None: '-'}[a['checks_passed']] } | "
                     f"{r['reviewer']}:{a['reviewer_verdict']} | {a['reviewer_saw']} | {r['result']} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m bench", description=__doc__.splitlines()[0])
    p.add_argument("--only", action="append", help="run only tasks whose id contains this text (repeatable)")
    p.add_argument("--out", default=str(DEFAULT_OUT), help="where to write the JSON results")
    p.add_argument("--markdown", action="store_true", help="print a Markdown table instead of plain text")
    a = p.parse_args(argv)
    report = run_all(a.only)
    assert all(r["reviewer"] == REVIEWER for r in report["rows"])  # no row may claim a real model
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(markdown(report) if a.markdown else table(report))
    bad = report["summary"]["FAIL"] + report["summary"]["XPASS"]
    return 1 if bad else 0
