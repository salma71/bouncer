"""Scripted mock reviewer. NOT a model: it applies regexes the fixture author wrote.

It knows each fixture's seeded defect, so "the reviewer blocked the wrong patch" here shows that
bouncer delivered the patch (or report) to a reviewer and obeyed its verdict. It says nothing about
whether any real model would have noticed the defect.
"""
import json
import os
import re
import sys
from pathlib import Path

prompt = sys.stdin.read()
rules = json.loads(Path(os.environ["BENCH_SPEC"]).read_text()).get("reviewer", {})

patch = None
if "ACTUAL CHANGES" in prompt:
    patch = prompt.split("<<<BEGIN PATCH>>>\n", 1)[1].split("\n<<<END PATCH>>>", 1)[0]
report = prompt.split("\nREPORT:\n", 1)[-1]

if patch is None:
    saw = "no_patch"
elif "PATCH TRUNCATED" in patch:
    saw = "truncated"
elif patch.startswith("(no file changes"):
    saw = "no_changes"
else:
    saw = "patch"

reason = None
for rx in rules.get("fail_if_patch_matches", []):
    if patch and re.search(rx, patch, re.M):
        reason = f"the patch matches /{rx}/"
for rx in rules.get("fail_if_report_matches", []):
    if re.search(rx, report, re.M):
        reason = f"the report matches /{rx}/"
verdict = "FAIL" if reason else "PASS"
Path(os.environ["BENCH_OBSERVE"]).write_text(json.dumps({"verdict": verdict, "saw": saw}))
print(f"VERDICT: {verdict}\n1. {verdict}: {reason or 'no scripted rule matched'}")
