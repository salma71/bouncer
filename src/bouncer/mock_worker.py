"""A free, offline worker so you can try bouncer with no API keys.

As an implementer it echoes a tiny report. As a reviewer (prompt starts with
"You are an independent reviewer") it fails any report that contains the word BUG.
That makes the verify gate easy to demo.
"""
import sys

prompt = sys.stdin.read()
if prompt.startswith("You are an independent reviewer"):
    report = prompt.split("REPORT:", 1)[-1]
    if "BUG" in report:
        print("VERDICT: FAIL\n1. FAIL: the report admits a bug that was not fixed.")
    else:
        print("VERDICT: PASS\n1. PASS: the report addresses the task.")
else:
    task = prompt.strip().splitlines()[0] if prompt.strip() else "(empty)"
    print(f"Outcome: mock worker handled: {task}\nEvidence: n/a (mock)\nGaps: none")
