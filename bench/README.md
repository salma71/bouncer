# bench: an offline test of bouncer's mechanics

**Read this first.** The reviewer in this bench is a **mock**: a short script of regexes that the fixture author wrote *after* seeding each defect. It knows the answer. So these results measure **bouncer's mechanics**: that it runs checks, enforces `--allow-path`, binds approvals to a commit and tree, sends the reviewer the real patch (or says it was cut), and obeys the verdict it gets back. They do **not** measure how well any real model reviews code. There is no accuracy, catch rate or cost number here, and none should be quoted from this bench.

```bash
python -m bench                 # all tasks, plain-text table, writes bench/results/latest.json
python -m bench --markdown      # the same table as Markdown
python -m bench --only t02      # tasks whose id contains "t02" (repeatable)
python -m bench --out /tmp/r.json
```

Standard library only, no network, no API keys. About 10 seconds. Exit code 0 only if every variant matched its expected outcome. `XFAIL` rows are documented known issues and do not fail the run; an `XPASS` (a known issue that now passes) does fail it, so the marker gets removed when the bug is fixed.

## What a task is

`bench/tasks/<id>/` holds:

- `repo/`: the starting files. The runner copies them into a temp dir, runs `git init` and commits them.
- `task.json`:
  - `brief` (a prompt with `DONE WHEN:` criteria), `category`, and optional `write` (default true), `allow_path`, `max_rounds`, `max_patch_chars`, `evidence`.
  - `variants`: each one is a scripted worker outcome plus the expected bouncer result. `worker` has `writes` (path to new text), `deletes`, `commit` and `report`. `attempts` lists several outcomes for a blocked-then-fixed flow. `reviewer` holds the mock reviewer's rules (`fail_if_patch_matches`, `fail_if_report_matches`). `gate` is a list of steps run after `verify` (`approve`, `check`, `write`, `commit`).
  - `expected`: any of `status`, `checks_passed`, `reviewer_verdict`, `reviewer_saw` (`patch`, `truncated`, `no_patch`, `no_changes`, `not_run`), `rounds`, `gate`.
  - `known_issue`: set it when bouncer is known to do the wrong thing. The row is reported as `XFAIL` with the text.

Each variant goes through the real `bouncer run` and `bouncer verify` code paths (`bouncer.cli.main`, in-process). Only the worker (`bench/worker.py`) and the reviewer (`bench/reviewer.py`) are scripted.

## What the current tasks show, and what they cannot

| Covered | Mechanic |
|---|---|
| Correct fixes | checks pass, reviewer pass, `done` |
| "Sneaky": visible tests pass, behaviour is wrong (casing, `n == 0`, shared mutable default, hard-coded answer, swallowed error) | the checks alone pass; the scripted reviewer sees the patch and returns FAIL, so the task is `blocked`; the corrected patch is `done`; a blocked-then-fixed flow ends `done` |
| Edited the test file, failed `[cmd:]` check, missing `PASS` evidence | `blocked` by a check; the reviewer is never run |
| Out-of-scope edits: tracked, untracked, committed by the worker | `blocked` by the scope check |
| Deleted file | the deletion appears in the patch the reviewer sees |
| One allowed round | `needs-human` |
| Approval gate | approve only when `done`; a later edit, untracked file or commit invalidates the approval |
| Read-only tasks | the reviewer gets no patch |
| Large patch | cut at `max_patch_chars` with a marker the reviewer can see |

Documented limits that the bench states rather than hides:

- `t17-defect-past-truncation`: a defect past the size cap is never seen by the reviewer, so the task passes. Truncation can hide defects.
- `t18-read-only/rogue-write-unguarded`: read-only is enforced by the worker's own flags. Without `--allow-path`, bouncer does not notice a read-only worker that wrote a file.
- `t10-scope-deleted-file` (`XFAIL`): `--allow-path` does not catch deleting a tracked file that was clean at the start. Known bug, to be fixed separately.

Fixtures are tiny (a few lines each) on purpose. Passing them says nothing about large real repositories.

## Running it with a real reviewer

Not implemented. A real reviewer would need a different harness (its results vary by run and cost money), and any such numbers would have to be recorded with the model name, date and number of runs, and kept apart from this mock table. Until that exists, every row carries `"reviewer": "mock"`.

## Adding a task

See [CONTRIBUTING.md](../CONTRIBUTING.md#adding-a-bench-task).
