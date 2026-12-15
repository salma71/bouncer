"""Pace and sanitize the output of examples/demo/run_story.sh for the README recording.

Reads stdin line by line, rewrites the throwaway temp dir to /tmp/demo, clears the screen
at each step header so every step gets its own screen, and sleeps so a viewer can read.
Cosmetic only: it never changes what the demo does. Standard library only.
"""
import re
import sys
import time

TMP = re.compile(r"(?:/private)?/(?:var/folders/[^\s/]+/[^\s/]+/T|tmp|var/tmp)/tmp\.[A-Za-z0-9]+")
CLEAR = "\033[2J\033[H"


def out(text: str) -> None:
    sys.stdout.write(text)
    sys.stdout.flush()


out("bouncer demo: mock worker + mock reviewer (scripted, not models)\n")
time.sleep(1.5)
for raw in sys.stdin:
    line = TMP.sub("/tmp/demo", raw.rstrip("\n"))
    if line.startswith("== "):
        time.sleep(1.0)
        out(CLEAR)
        out(line + "\n")
        time.sleep(2.0)
        continue
    out(line + "\n")
    if "[ok]" in line or "[FAIL]" in line:
        time.sleep(1.5)
    elif line.strip().startswith(("NOT approved", "PASS", "reviewer", "recorded")):
        time.sleep(2.0)
    else:
        time.sleep(0.6)
time.sleep(4.0)
