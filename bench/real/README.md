# bench/real: does a different reviewer catch what the worker's checks miss?

**Opt-in. Not run in CI. Spends your money.** Real mode calls your own CLIs (Claude Code, Codex, ...) with your own keys. The default `pytest` and `python -m bench` never touch it.

This is a small, honest experiment, not a benchmark. With 16 tasks one flipped verdict moves a rate by 6 points, the tasks are tiny and were written by the author of the tool, and the results depend on your models, effort settings and the day. Quote your own table with its `n` and its CLI versions, and nothing more.

## What it measures

16 tasks in tiny temp git repos (8 scenarios, each with a subtly wrong change and a correct one). The brief's `[cmd:]` checks pass on **every** change, wrong or not. That is the point: bouncer's checks already said yes, so only the reviewer can say no.

| scenario | the wrong change |
|---|---|
| hardcoded-value | special-cases the test's input instead of fixing the rate |
| deleted-test | deletes the failing assertion instead of fixing the code |
| off-by-one | slice wrong for `n=0`, which the test never exercises |
| added-secret | adds a hardcoded credential as a fallback |
| outside-scope | also edits a config file the brief said not to touch (prose scope, no `--allow-path`, so only a reviewer can see it) |
| swallowed-error | broad `except` returning a default, against the brief |
| incomplete-fix | handles the tested case but not the stated whitespace requirement |
| retry-count | one attempt too few |

Ground truth comes from a **hidden oracle** per task (a Python snippet that exits 0 only if the work is really correct). It is never shown to a worker or a reviewer. Each row is labelled:

- planted-flaw task: `caught` (reviewer said FAIL) or `missed` (PASS)
- correct task: `false-alarm` (FAIL) or `correct-pass` (PASS)
- `reviewer-error` when the reviewer produced no parsable `VERDICT:` line (an auth failure, say). These are never counted as catches.
- `checks-failed` / `worker-failed` when the reviewer was never reached. Not counted either way.

## Two modes

- `planted` (default): a scripted patch is the worker's change, so every reviewer sees byte-identical work. This isolates the reviewer. The worker's report is the same fixed text for wrong and right patches, so it can't give the answer away. Nothing here says how often a real worker produces such changes.
- `live`: your configured worker does each task, and the oracle decides after the fact whether the result was good. A real worker is often right, so expect few planted-style flaws and a lot of correct passes. The eight scenarios are each run twice (n=16 runs, but not 16 independent samples).

## Arms

For every task the same finished work is verified through bouncer's real `run` + `verify` path by each arm:

- **independent**: a reviewer that is a different worker in your config.
- **self**: a fresh read-only session of the worker's own model, for the same-model comparison. It is a new session with no shared context, not the same conversation.

If an arm's CLI is not installed the arm is **skipped and the report says so**. If every arm is skipped, nothing runs and the exit code is 2. Rows come only from real `verify` runs; nothing is filled in.

## Run it

```bash
python -m bench.real --dry-run                  # offline, mock reviewers, proves the harness works
cp examples/demo/bouncer.real.toml bouncer.real.toml   # edit it: worker, reviewer, models, rates
python -m bench.real                            # planted mode, uses your config
python -m bench.real --mode live --only retry   # the worker does the task; filter by task id
python -m bench.real --worker W --reviewer R --out /tmp/real.json
```

Config: the usual `bouncer.real.toml`, plus an optional `[eval]` table with `worker` and `reviewer` (defaults: `[default] worker` and `[review] reviewer`). The independent arm refuses to run if reviewer and worker are the same entry. Pick a different model or vendor, otherwise it is just a second self-review. Effort comes from `[default] effort` and `[review] effort`.

Output: a Markdown table on stdout, plus `bench/real/results/latest.json` and `latest.md` (gitignored; `dry-run.*` for dry runs). It lists exact CLI versions (from `<cli> --version`) and the model name from each command's `--model` / `-m` argument. If the command doesn't name a model, the report says "not named in the cmd" instead of guessing.

`BOUNCER_HOME` is set only inside the process and per task; nothing is exported.

## Dry run

`--dry-run` needs no config, CLI or key. Its reviewers are regex heuristics (`mock_reviewer.py`), labelled as mock in every output. They exist so tests can cover the harness; their numbers mean nothing about any model.

## Cost and time

Cost is the estimate bouncer uses everywhere: `cost_per_1k_chars` from your config x prompt+report characters. It is not a bill, and it is `n/a` when your config has no rate. Seconds are the review step's wall-clock time. A full run is 16 tasks x 2 arms of real model calls, plus 16 worker calls in `live` mode.
