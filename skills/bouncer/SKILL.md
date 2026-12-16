---
name: bouncer
description: Delegate coding tasks through bouncer. Routes to the cheapest capable worker, verifies against DONE WHEN criteria, and requires an independent review. Use for delegated edits, research or reviews.
---

# bouncer

Run `bouncer doctor` once per session. If it reports a missing worker, say so and stop.

## Budget first (always)
- Start with the cheapest worker (Sonnet) at `--effort low`. Raise the effort or the worker only when the task needs it, and say why in `--why`.
- A strong worker is for well-specified, complex work. Reviews go to the configured reviewer. Don't turn on Claude's native advisor or call an advisor to pick a worker: Bouncer owns its optional stall gate.
- No extra dispatches or `--skill` "just in case". Short briefs.
- Mention `bouncer cost` if the user cares about spend.
- Only on the human's word: `bouncer judge <label> --reviewer-was right|wrong|unsure`.

## Choose the worker and effort (you do this, not the user)
```bash
bouncer workers          # the menu: each worker, what it is good for, which efforts it takes, cost
```
- Small, well-specified change, typo, summary: cheap worker, `--effort low`.
- Ordinary feature or bug fix with tests: default worker, `--effort medium`.
- Well-specified, complex task: consider a strong worker or higher effort. Ask the user to clarify ambiguous requirements; don't escalate them.

Set `--complexity` honestly and let the routes decide, or override with `--worker` / `--effort`. Always add `--why "<one line>"`. Only use workers and efforts that `bouncer workers` lists. The user sets the menu. Attach a skill only when needed: `bouncer skills`, then `bouncer run --skill <name>`.

## When something fails
Run `bouncer logs <slug> --errors` before you guess. It has the exact command, full stdout and stderr, each check's output and the reviewer's reply. Quote the relevant lines to the user.

Fix setup, credentials and permissions at the source. If a local check exposed a reasoning problem and you have a concrete alternative, run the same brief again with `--force` and the same worker, effort and skills, then verify. Don't just repeat the failing check. If `[advisor]` is enabled, `verify` may use its single read-only consultation, resume the same worker, and check and review the result. Inspect `bouncer status <slug>` and say if it happened. The advisor does not sign off.

## Brief
Write a short brief: goal, scope, and a numbered `DONE WHEN:` block. Give each criterion an observable result. Add `[cmd: ...]` where a command can prove it.

```text
Add retry to fetch_orders().
DONE WHEN:
1. retries 3 times on HTTP 503 [cmd: pytest tests/test_fetch.py -q]
2. no new dependencies
```

## Dispatch
```bash
bouncer run --label <slug> --type <edit|research|review> --complexity <routine|moderate|complex> [--worker <name>] [--effort <level>] --why "<reason>" --prompt-file brief.md
```
Workers are read-only. Add `--write` only for an approved edit task, with `--allow-path <glob>` (repeatable) so `verify` fails if other files change.

## Verify
```bash
bouncer verify <slug>                       # runs [cmd:] checks, then an independent reviewer
bouncer verify <slug> --evidence ev.txt     # for judgment criteria: lines like "2. PASS: <evidence>"
```
`--no-review` skips the reviewer: passing checks leave the task `awaiting-verification`, not `done`.
`blocked` means fix it and verify again; bouncer allows 3 failed rounds. `needs-human` means stop and ask the user, who decides and runs `bouncer reopen <label>`. Never report a task as done unless `bouncer status <slug>` says `done`.

## Approval
Never push, merge or deploy until the user approves in chat. Commit, then `bouncer approve <slug> push` (needs `done`; binds to commit and tree) and `bouncer check-approval <slug> push` before acting. Re-approve after any change. Never `--no-verify`.

## Report
Outcome first, then evidence per criterion, then gaps. Under 120 words. Run `bouncer cost` if the user asks about spend.
