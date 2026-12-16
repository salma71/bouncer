# Logs: see what really happened

Moved from the README. The text is unchanged.

Whether the reviewer was right is recorded by you, after the fact:

```bash
bouncer judge fix-login --reviewer-was right|wrong|unsure [--category missed-edge-case] [--note "..."]
bouncer report [--json]      # offline, read-only: counts, reviewer-right rate, false alarms, misses, cost
```

`judge` writes a `judgement` into `.bouncer/tasks/<label>.json` and changes nothing else (not the status, not the approval gate). `report` shows N and how many tasks are unjudged first, prints "n/a" instead of a rate when nothing is judged, and never prints prompts, reports or diffs. "unsure" and tasks without a reviewer verdict stay out of the rate. With a handful of tasks a rate is a hint, not a result.

Every task keeps a log in `.bouncer/logs/<label>.log`: the exact worker command, the full output and error output (kept even when the worker exits cleanly, and on a timeout), every `[cmd:]` check with its output, the reviewer run and the verdict, all timestamped.

```bash
bouncer logs                 # which tasks have logs
bouncer logs fix-login       # the whole story
bouncer logs fix-login --errors --tail 40
bouncer -v run ...           # stream the same events live while it runs
```

The short `report` a worker returns stays clean. The log is where the warning that "succeeded anyway" lives. Logs can contain whatever the worker printed, so add `.bouncer/` to your `.gitignore`.
