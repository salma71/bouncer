"""Scripted mock worker: applies the outcome in the spec named by $BENCH_SPEC. Not a model.

It reads stdin (the brief) and ignores it. The outcome is whatever the fixture author wrote.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

sys.stdin.read()
outcome = json.loads(Path(os.environ["BENCH_SPEC"]).read_text())["outcome"]
for rel, text in outcome.get("writes", {}).items():
    p = Path(rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
for rel in outcome.get("deletes", []):
    Path(rel).unlink()
if outcome.get("commit"):
    subprocess.run(["git", "add", "-A"], check=True)
    subprocess.run(["git", "commit", "-qm", "worker commit"], check=True)
print(outcome.get("report", "Outcome: done\nEvidence: n/a (scripted mock worker)\nGaps: none"))
