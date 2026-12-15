"""Opt-in eval: does a DIFFERENT reviewer catch what the worker's own `[cmd:]` checks miss?

NOT run in CI. Real mode needs your own CLIs and keys and spends real money; `--dry-run` is offline and uses
mock reviewers so the harness itself can be tested. Standard library only. Results are never hardcoded:
every row comes from a `bouncer run` + `bouncer verify` pass, and a CLI that is not installed skips its arm.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

from bench.real.tasks import TIERS, build_tasks
from bench.run import ENV, ROOT, call, cli, git

RESULTS = Path(__file__).parent / "results"
SMALL = "n={n} tasks ({bad} with a planted flaw, {good} correct), small sample, not a benchmark."
DRY_BANNER = ("DRY RUN: the reviewers are mock regex heuristics, not models. These rows only prove the "
              "harness works; they say nothing about any model's ability to review code.")
COST_NOTE = ("Cost is an estimate (cost_per_1k_chars from your config x prompt+report size), not a bill. "
             "Seconds are wall-clock for the review step.")


# ------------------------------------------------------------------ config
def toml_value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, list):
        return "[" + ", ".join(toml_value(x) for x in v) + "]"
    raise TypeError(f"cannot write {type(v).__name__} as TOML")


def toml_dump(d: dict, prefix: str = "") -> str:
    """Tiny TOML writer for the shapes bouncer configs use (scalars, string lists, nested tables)."""
    lines = [f"{k} = {toml_value(v)}" for k, v in d.items() if not isinstance(v, dict)]
    out = ([f"[{prefix}]"] if prefix and lines else []) + lines + [""]
    for k, v in d.items():
        if isinstance(v, dict):
            out.append(toml_dump(v, f"{prefix}.{k}" if prefix else k))
    return "\n".join(out)


def model_of(cmd: list[str]) -> str:
    for i, a in enumerate(cmd):
        if a in ("--model", "-m") and i + 1 < len(cmd):
            return cmd[i + 1]
        if a.startswith("--model="):
            return a.split("=", 1)[1]
    return "not named in the cmd"


def cli_version(binary: str) -> str:
    path = shutil.which(binary)
    if not path:
        return "not installed"
    try:
        p = subprocess.run([path, "--version"], capture_output=True, encoding="utf-8", errors="replace",
                           timeout=20)
        lines = (p.stdout or p.stderr).strip().splitlines()
        return lines[0][:100] if p.returncode == 0 and lines else "version unknown"
    except (OSError, subprocess.TimeoutExpired):
        return "version unknown"


def describe(cmd: list[str], name: str, *, mock: bool = False) -> dict:
    if mock:
        return {"name": name, "cli": "mock", "cli_version": f"python {sys.version.split()[0]}",
                "model": "none (regex heuristics)"}
    if not cmd:
        return {"name": name, "cli": "(no cmd)", "cli_version": "not installed", "model": "unknown"}
    return {"name": name, "cli": cmd[0], "cli_version": cli_version(cmd[0]), "model": model_of(cmd)}


def py(*args: str) -> list[str]:
    return [sys.executable, "-m", *args]


def build_arms(args, cfg: dict | None) -> tuple[dict, list[dict]]:
    """Return (worker description, arms). An arm is {arm, reviewer: {name, cmd, ...}, skipped}."""
    if args.dry_run:
        worker = {**describe([], "planted-patch", mock=True), "mode": "planted"}
        rev = {
            "independent": {"name": "mock-strong", "cmd": py("bench.real.mock_reviewer", "--level", "strong")},
            "self": {"name": "mock-weak", "cmd": py("bench.real.mock_reviewer", "--level", "weak")},
            "extra:mock-medium": {"name": "mock-medium",
                                  "cmd": py("bench.real.mock_reviewer", "--level", "medium")},
        }
        return worker, [{"arm": k, "reviewer": {**v, **describe(v["cmd"], v["name"], mock=True),
                                                "cost_per_1k_chars": None}, "skipped": None}
                        for k, v in rev.items()]
    workers = cfg.get("workers", {})
    ev = cfg.get("eval", {})
    wname = args.worker or ev.get("worker") or cfg.get("default", {}).get("worker")
    rname = args.reviewer or ev.get("reviewer") or cfg.get("review", {}).get("reviewer")
    for what, n in (("worker", wname), ("reviewer", rname)):
        if n not in workers:
            sys.exit(f"bench.real: {what} {n!r} is not a worker in the config. Set [eval] {what} "
                     f"or pass --{what}.")
    w = workers[wname]
    wd = {**describe(w.get("cmd") or [], wname), "mode": args.mode}
    arms = []
    # Independent arm: a different reviewer worker. Bouncer itself would fall back to another worker if the
    # names matched, so the harness refuses to call an identical name "independent".
    r = workers[rname]
    skip = "the reviewer is the same worker as the worker: set a different [eval] reviewer" if rname == wname else None
    arms.append({"arm": "independent", "skipped": skip, "reviewer": {
        "name": rname, "cmd": r.get("cmd") or [], "cost_per_1k_chars": r.get("cost_per_1k_chars"),
        "effort_args": r.get("effort_args"), **describe(r.get("cmd") or [], rname)}})
    # Self arm: a fresh read-only session of the worker's own model reviews its own work.
    arms.append({"arm": "self", "skipped": None if w.get("cmd") else "the worker has no read-only cmd", "reviewer": {
        "name": f"{wname}-selfreview", "cmd": w.get("cmd") or [], "cost_per_1k_chars": w.get("cost_per_1k_chars"),
        "effort_args": w.get("effort_args"), **describe(w.get("cmd") or [], wname)}})
    # Extra arms: any other worker in the config, each its own arm ("extra:<name>"), e.g. a Sonnet reviewer with
    # an Opus advisor next to a plain Opus one. Same finished work, same prompts, so the rows are comparable.
    extras = ev.get("extra_reviewers", [])
    if not isinstance(extras, list) or not all(isinstance(x, str) for x in extras):
        sys.exit("bench.real: [eval] extra_reviewers must be a list of worker names.")
    if len(set(extras)) < len(extras):
        print("bench.real: [eval] extra_reviewers lists a name twice; using it once.", file=sys.stderr)
    seen = {rname}
    for name in dict.fromkeys(extras):
        if name not in workers:
            sys.exit(f"bench.real: extra reviewer {name!r} is not a worker in the config.")
        x = workers[name]
        skip = ("the same worker as the worker: it would be a self-review" if name == wname else
                "already an arm: the same as the independent reviewer" if name in seen else None)
        seen.add(name)
        arms.append({"arm": f"extra:{name}", "skipped": skip, "reviewer": {
            "name": name, "cmd": x.get("cmd") or [], "cost_per_1k_chars": x.get("cost_per_1k_chars"),
            "effort_args": x.get("effort_args"), **describe(x.get("cmd") or [], name)}})
    for a in arms:
        if not a["skipped"] and (not a["reviewer"]["cmd"] or not shutil.which(a["reviewer"]["cmd"][0])):
            a["skipped"] = f"CLI not installed: {(a['reviewer']['cmd'] or ['(no cmd)'])[0]}"
    return wd, arms


def worker_entry(args, cfg: dict | None, wd: dict) -> tuple[str, dict, str | None]:
    """The implementer entry for the run phase, and why it can't run (None if it can)."""
    if args.dry_run or args.mode == "planted":
        cmd = py("bench.worker")
        return "planted-patch", {"cmd": cmd, "write_cmd": cmd}, None
    w = cfg["workers"][wd["name"]]
    missing = None if w.get("write_cmd") and shutil.which(w["write_cmd"][0]) else (
        f"worker CLI not installed or no write_cmd: {(w.get('write_cmd') or ['(none)'])[0]}")
    return wd["name"], {k: v for k, v in w.items() if k in ("cmd", "write_cmd", "cost_per_1k_chars", "effort_args",
                                                             "timeout_s")}, missing


def write_config(path: Path, impl_name: str, impl: dict, reviewer: dict | None, default_effort, review_effort):
    workers = {impl_name: impl}
    review = {"max_rounds": 1}
    if reviewer:
        workers[reviewer["name"]] = {k: v for k, v in reviewer.items()
                                     if k in ("cmd", "cost_per_1k_chars", "effort_args") and v is not None}
        review["reviewer"] = reviewer["name"]
        if review_effort:
            review["effort"] = review_effort
    default = {"worker": impl_name}
    if default_effort and impl.get("effort_args"):
        default["effort"] = default_effort
    path.write_text(toml_dump({"workers": workers, "default": default, "review": review}))


# ------------------------------------------------------------------ one task
class Env:
    """Set os.environ for a block and restore it afterwards (BOUNCER_HOME is never left exported)."""

    def __init__(self, **kv):
        self.kv, self.saved = kv, {}

    def __enter__(self):
        self.saved = {k: os.environ.get(k) for k in self.kv}
        os.environ.update(self.kv)

    def __exit__(self, *exc):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def parse_verdict(review_text: str) -> str:
    first = review_text.strip().splitlines()[0].strip().upper() if review_text.strip() else ""
    return {"VERDICT: PASS": "PASS", "VERDICT: FAIL": "FAIL"}.get(first, "error")


def classify(truth: str, verdict: str) -> str:
    """truth is 'bad' (the work is wrong) or 'good'. verdict is PASS, FAIL or error."""
    if verdict == "error":
        return "reviewer-error"
    return {("bad", "FAIL"): "caught", ("bad", "PASS"): "missed",
            ("good", "FAIL"): "false-alarm", ("good", "PASS"): "correct-pass"}[(truth, verdict)]


def review_metrics(home: Path) -> tuple[float, float]:
    f, cost, secs = home / "metrics.jsonl", 0.0, 0.0
    for line in f.read_text().splitlines() if f.exists() else []:
        r = json.loads(line)
        if r["role"] == "review":
            cost += r["est_cost_usd"]
            secs += r["seconds"]
    return round(cost, 6), round(secs, 1)


def run_oracle(code: str, ws: Path) -> bool:
    try:
        p = subprocess.run([sys.executable, "-c", code], cwd=ws, capture_output=True, timeout=60,
                           env=dict(os.environ, **ENV))
        return p.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def run_task(task: dict, args, impl_name: str, impl: dict, arms: list[dict], cfg: dict | None) -> list[dict]:
    live = not args.dry_run and args.mode == "live"
    with tempfile.TemporaryDirectory(prefix="bench-real-") as tmp_s:
        tmp = Path(tmp_s)
        ws = tmp / "ws"
        for rel, text in task["repo"].items():
            (ws / rel).parent.mkdir(parents=True, exist_ok=True)
            (ws / rel).write_text(text)
        for g in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "start state")):
            git(ws, *g)
        spec = tmp / "spec.json"
        spec.write_text(json.dumps({"outcome": task["patch"]}))
        env = dict(ENV, BENCH_SPEC=str(spec), BOUNCER_HOME=str(tmp / "home"),
                   BOUNCER_CONFIG=str(tmp / "run.toml"),
                   PYTHONPATH=os.pathsep.join([str(ROOT), str(ROOT / "src")]))
        default_effort = (cfg or {}).get("default", {}).get("effort")
        review_effort = (cfg or {}).get("review", {}).get("effort")
        write_config(tmp / "run.toml", impl_name, impl, None, default_effort, review_effort)
        with Env(**env):
            rc, _ = call("run", "--label", "t", "--type", "edit", "--write", "--prompt", task["brief"],
                         "--cwd", str(ws))
            tj = json.loads((tmp / "home" / "tasks" / "t.json").read_text())
            truth = "good" if run_oracle(task["oracle"], ws) else "bad"
            base = {"task": task["id"], "scenario": task["scenario"], "tier": task["tier"], "kind": task["kind"],
                    "truth": truth,
                    "defect": task["defect"], "worker_seconds": tj.get("seconds"),
                    "worker_cost_usd": _worker_cost(tmp / "home")}
            if not live and truth != task["expected_truth"]:
                raise RuntimeError(f"fixture bug: {task['id']} is labelled {task['expected_truth']} but the "
                                   f"hidden oracle says {truth}")
            rows = []
            for a in arms:
                row = {**base, "arm": a["arm"]}
                if a["skipped"]:
                    rows.append({**row, "outcome": "skipped", "note": a["skipped"]})
                    continue
                if tj["status"] == "failed":
                    rows.append({**row, "outcome": "worker-failed"})
                    continue
                slug = re.sub(r"[^A-Za-z0-9._-]", "_", a["arm"])
                arm_home = tmp / f"home-{slug}"
                shutil.copytree(tmp / "home", arm_home)  # each arm verifies the same finished work
                write_config(tmp / f"{slug}.toml", impl_name, impl, a["reviewer"], default_effort, review_effort)
                with Env(BOUNCER_HOME=str(arm_home), BOUNCER_CONFIG=str(tmp / f"{slug}.toml")):
                    call("verify", "t")
                    v = json.loads((arm_home / "tasks" / "t.json").read_text()).get("verification") or {}
                crit = v.get("criteria")
                checks = None if crit is None else all(c["pass"] for c in crit)
                if checks is False or v.get("reviewer") is None:
                    rows.append({**row, "checks_passed": checks, "outcome": "checks-failed", "verdict": None})
                    continue
                verdict = parse_verdict(v.get("review", ""))
                cost, secs = review_metrics(arm_home)
                known = a["reviewer"].get("cost_per_1k_chars") is not None
                rows.append({**row, "checks_passed": True, "verdict": verdict,
                             "outcome": classify(truth, verdict),
                             "review_cost_usd": cost if known else None, "review_seconds": secs})
            return rows


def _worker_cost(home: Path) -> float | None:
    f = home / "metrics.jsonl"
    rows = [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []
    return round(sum(r["est_cost_usd"] for r in rows if r["role"] == "implement"), 6) if rows else None


# ------------------------------------------------------------------ report
def summarize(rows: list[dict], arms: list[dict]) -> list[dict]:
    out = []
    for a in arms:
        mine = [r for r in rows if r["arm"] == a["arm"]]
        n = lambda o: sum(1 for r in mine if r["outcome"] == o)  # noqa: E731
        costs = [r["review_cost_usd"] for r in mine if r.get("review_cost_usd") is not None]
        out.append({"arm": a["arm"], "reviewer": a["reviewer"]["name"], "skipped": a["skipped"],
                    "planted_flaw_tasks_reviewed": n("caught") + n("missed"),
                    "caught": n("caught"), "missed": n("missed"),
                    "correct_tasks_reviewed": n("false-alarm") + n("correct-pass"),
                    "false_alarms": n("false-alarm"), "correct_passes": n("correct-pass"),
                    "reviewer_errors": n("reviewer-error"), "checks_failed": n("checks-failed"),
                    "worker_failed": n("worker-failed"),
                    "review_cost_usd": round(sum(costs), 4) if costs else None,
                    "review_seconds": round(sum(r.get("review_seconds") or 0 for r in mine), 1)})
    return out


ESCALATION_NOTE = ("The harness sees only the final verdict of each arm. It cannot tell whether an advisor was "
                   "consulted, so this measures what each ARM does on the same work, not an automatic escalation. "
                   "Base arm: self. Only tasks both arms actually reviewed (a PASS or FAIL verdict) are paired.")


def escalation(rows: list[dict], arms: list[dict]) -> dict | None:
    """Per extra arm, versus the base (`self`) arm: planted-flaw tasks the base missed and the extra arm caught,
    and the extra false alarms and estimated cost. Computed only from rows; None when there is nothing to compare."""
    base = next((a for a in arms if a["arm"] == "self" and not a["skipped"]), None)
    extras = [a for a in arms if a["arm"].startswith("extra:") and not a["skipped"]]
    if not base or not extras:
        return None
    ok = ("caught", "missed", "false-alarm", "correct-pass")
    by = {(r["arm"], r["task"]): r for r in rows if r["outcome"] in ok}
    views = []
    for x in extras:
        paired = [t for (arm, t) in by if arm == x["arm"] and ("self", t) in by]
        b = lambda t: by[("self", t)]  # noqa: E731
        e = lambda t: by[(x["arm"], t)]  # noqa: E731
        gained = [{"task": t, "tier": e(t)["tier"]} for t in paired
                  if b(t)["outcome"] == "missed" and e(t)["outcome"] == "caught"]
        lost = [t for t in paired if b(t)["outcome"] == "caught" and e(t)["outcome"] == "missed"]
        fa = lambda arm: sum(1 for t in paired if by[(arm, t)]["outcome"] == "false-alarm")  # noqa: E731
        costs = [(b(t).get("review_cost_usd"), e(t).get("review_cost_usd")) for t in paired]
        known = all(c0 is not None and c1 is not None for c0, c1 in costs) and bool(costs)
        views.append({"arm": x["arm"], "base_arm": "self", "paired_tasks": len(paired),
                      "extra_catches": len(gained), "caught_by_extra_missed_by_base": gained,
                      "caught_by_base_missed_by_extra": lost,
                      "base_false_alarms": fa("self"), "extra_false_alarms": fa(x["arm"]),
                      "additional_false_alarms": fa(x["arm"]) - fa("self"),
                      "additional_est_cost_usd": round(sum(c1 - c0 for c0, c1 in costs), 4) if known else None})
    return {"note": ESCALATION_NOTE, "views": views}


def escalation_lines(esc: dict | None) -> list[str]:
    if not esc:
        return []
    L = ["", "**Escalation view** (extra arm vs the self arm)", "", f"> {esc['note']}", ""]
    for v in esc["views"]:
        cost = ("n/a (no cost rate for one of the arms)" if v["additional_est_cost_usd"] is None
                else f"${v['additional_est_cost_usd']:.4f} more (estimated)")
        L.append(f"- `{v['arm']}` over {v['paired_tasks']} paired tasks: caught {v['extra_catches']} more planted "
                 f"flaw(s) than self, {v['additional_false_alarms']:+d} false alarms "
                 f"({v['extra_false_alarms']} vs {v['base_false_alarms']}), {cost}.")
        for g in v["caught_by_extra_missed_by_base"]:
            L.append(f"  - caught by `{v['arm']}`, missed by self: {g['task']} ({g['tier']})")
        if v["caught_by_base_missed_by_extra"]:
            L.append(f"  - caught by self, missed by `{v['arm']}`: " + ", ".join(v["caught_by_base_missed_by_extra"]))
    return L


def summary_table(summ: list[dict]) -> list[str]:
    L = ["", "| arm | planted-flaw tasks caught | missed | false alarms (correct tasks) | reviewer errors | "
         "checks failed | est. cost | review seconds |", "|---|---|---|---|---|---|---|---|"]
    for s in summ:
        if s["skipped"]:
            L.append(f"| {s['arm']} | skipped | | | | | | |")
            continue
        cost = "n/a" if s["review_cost_usd"] is None else f"${s['review_cost_usd']:.4f}"
        L.append(f"| {s['arm']} | {s['caught']}/{s['planted_flaw_tasks_reviewed']} | {s['missed']} | "
                 f"{s['false_alarms']}/{s['correct_tasks_reviewed']} | {s['reviewer_errors']} | "
                 f"{s['checks_failed']} | {cost} | {s['review_seconds']} |")
    return L


def markdown(rep: dict) -> str:
    L = []
    if rep["dry_run"]:
        L += [f"> **{DRY_BANNER}**", ""]
    L += [f"> {rep['caveat']}", ">", f"> {COST_NOTE}", ""]
    w = rep["worker"]
    if rep["dry_run"]:
        L += ["Worker: a scripted patch, not a model.", ""]
    elif w["mode"] == "planted":
        L += ["Worker: a scripted patch (planted mode), not a model; every reviewer sees the same changes. "
              f"The self-review arm uses `{w['name']}`: CLI `{w['cli']}` {w['cli_version']}, model `{w['model']}`.", ""]
    else:
        L += [f"Worker (live): `{w['name']}`, CLI `{w['cli']}` {w['cli_version']}, model `{w['model']}`.", ""]
    L += ["| arm | reviewer | CLI version | model | status |", "|---|---|---|---|---|"]
    for a in rep["arms"]:
        r = a["reviewer"]
        L.append(f"| {a['arm']} | {r['name']} | {r['cli']} {r['cli_version']} | {r['model']} | "
                 f"{'skipped: ' + a['skipped'] if a['skipped'] else 'ran'} |")
    by_tier = rep.get("summary_by_tier", {})
    for tier, summ in by_tier.items():
        if len(by_tier) > 1:
            L += ["", f"**{tier} tier** ({rep['tier_counts'][tier]} tasks)"]
        L += summary_table(summ)
    if len(by_tier) > 1:
        L += ["", f"**all tiers** ({rep['task_count']} tasks)"] + summary_table(rep["summary"])
    elif not by_tier:
        L += summary_table(rep["summary"])
    L += escalation_lines(rep.get("escalation"))
    L += ["", "| task | tier | truth | arm | verdict | outcome | est. cost | seconds |",
          "|---|---|---|---|---|---|---|---|"]
    for r in rep["rows"]:
        cost = r.get("review_cost_usd")
        L.append(f"| {r['task']} | {r.get('tier', '-')} | {r['truth']} | {r['arm']} | {r.get('verdict') or '-'} | "
                 f"{r['outcome']} | "
                 f"{'n/a' if cost is None else f'${cost:.4f}'} | {r.get('review_seconds', '-')} |")
    return "\n".join(L)


# ------------------------------------------------------------------ main
def run_all(args, cfg: dict | None) -> dict:
    wd, arms = build_arms(args, cfg)
    impl_name, impl, worker_problem = worker_entry(args, cfg, wd)
    tasks = build_tasks(args.tier)
    if args.only:
        tasks = [t for t in tasks if any(o in t["id"] for o in args.only)]
    rows: list[dict] = []
    if worker_problem:
        print(f"bench.real: {worker_problem}; nothing to run.", file=sys.stderr)
    elif all(a["skipped"] for a in arms):
        print("bench.real: every arm is skipped:\n" + "\n".join(f"  {a['arm']}: {a['skipped']}" for a in arms),
              file=sys.stderr)
    else:
        for i, t in enumerate(tasks, 1):
            print(f"[{i}/{len(tasks)}] {t['id']}", file=sys.stderr)
            rows += run_task(t, args, impl_name, impl, arms, cfg)
    bad = sum(1 for t in tasks if t["expected_truth"] == "bad")
    return {"dry_run": args.dry_run, "label": "DRY RUN (mock reviewers)" if args.dry_run else "real run",
            "caveat": SMALL.format(n=len(tasks), bad=bad, good=len(tasks) - bad),
            "bouncer_version": cli.__version__, "python": sys.version.split()[0],
            "worker": wd, "worker_problem": worker_problem,
            "arms": [{"arm": a["arm"], "skipped": a["skipped"],
                      "reviewer": {k: a["reviewer"][k] for k in ("name", "cli", "cli_version", "model")}}
                     for a in arms],
            "tier": args.tier, "task_count": len(tasks),
            "tier_counts": {t: sum(1 for x in tasks if x["tier"] == t) for t in TIERS
                            if any(x["tier"] == t for x in tasks)},
            "rows": rows, "summary": summarize(rows, arms),
            "escalation": escalation(rows, arms),
            "summary_by_tier": {t: summarize([r for r in rows if r.get("tier") == t], arms)
                                for t in TIERS if any(x["tier"] == t for x in tasks)},
            "generated_at_unix": int(time.time())}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m bench.real", description=__doc__.strip().splitlines()[0])
    p.add_argument("--dry-run", action="store_true", help="offline: mock reviewers, no config, no CLIs, no keys")
    p.add_argument("--config", default="bouncer.real.toml", help="your bouncer.real.toml (real mode)")
    p.add_argument("--worker", help="worker name (default: [eval] worker, else [default] worker)")
    p.add_argument("--reviewer", help="reviewer worker (default: [eval] reviewer, else [review] reviewer)")
    p.add_argument("--mode", choices=("planted", "live"), default="planted",
                   help="planted (default): a scripted patch is the worker's change, so every reviewer sees the "
                        "same patch. live: the configured worker does the task")
    p.add_argument("--tier", choices=("easy", "hard", "all"), default="all",
                   help="which tasks: easy (8 scenarios), hard (10 scenarios whose flaw a quick read misses), "
                        "or all (default)")
    p.add_argument("--only", action="append", help="run only tasks whose id contains this text (repeatable)")
    p.add_argument("--out", help="JSON results path (a .md file is written next to it)")
    args = p.parse_args(argv)
    cfg = None
    if not args.dry_run:
        path = Path(args.config)
        if not path.exists():
            sys.exit(f"bench.real: {path} not found. Copy examples/demo/bouncer.real.toml, or use --dry-run.")
        cfg = tomllib.loads(path.read_text())
    rep = run_all(args, cfg)
    out = Path(args.out) if args.out else RESULTS / ("dry-run.json" if args.dry_run else "latest.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, indent=2) + "\n")
    md = markdown(rep)
    out.with_suffix(".md").write_text(md + "\n")
    print(md)
    ran = any(r["outcome"] != "skipped" for r in rep["rows"])
    return 0 if ran else 2
