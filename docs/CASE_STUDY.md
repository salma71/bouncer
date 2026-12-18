# Case study: two real tasks through bouncer

This is a small, honest write-up of using bouncer on real work. It is not a benchmark. Read the limits (section 7) before the results.

## 1. Summary

- Two scored tasks, both non-code deliverables (reports and a scoring sheet) for a data-pipeline validation ticket, done in a small scratch git repo.
- Both ended `done`. One needed four attempts, one needed a single counted round.
- The reviewer caught one real problem that the executable checks did not (task B). That is one observation, not a rate.
- Two bugs and usability gaps were found and filed: [issue #22](https://github.com/salma71/bouncer/issues/22) and [issue #23](https://github.com/salma71/bouncer/issues/23).
- No control runs were made. The study cannot say the reviewer adds value beyond that one seen catch.
- Estimated total cost: about 0.22 USD. This is a character-based estimate, not a bill.

## 2. Setup

- **Tool version:** bouncer 0.1.2, an editable install of the repo checkout on branch `docs/shorten-readme` at commit `e823525`.
- **Version caveat:** that checkout had uncommitted changes from another agent session while the runs happened (`run --verify`, `verify --all`, `status --stale`, and a `[review] on_truncation` fail-closed setting). They may have been active during the runs. This was not recorded. They have since been committed on a separate branch (commit `83ceed0`, branch `feat/close-the-loop`), not yet merged. Results are for "0.1.2 plus possibly uncommitted changes" and were not re-run on a clean checkout.
- **Dates:** 2026-12-17 to 2026-12-18.
- **Worker:** `claude-sonnet-5-5`, in write mode.
- **Reviewer:** a fresh `claude-sonnet-5-5` session. It is independent in session and context, not in training (same vendor, same model family).
- **Task type:** non-code deliverables in a scratch git repo. The real-world reason was a data-pipeline validation ticket.
- **Pre-registration:** the pass bars were written from the wording of each claim before the results were read. They sit in a private template and were not registered anywhere external, so treat them as the author's own commitment only.

## 3. Claims and results

| # | Claim | Result | Evidence |
|---|---|---|---|
| 1 | Checks run as real commands and block `done` | Held with counter-example | Checks did block `done` in several attempts. But a `[cmd:]` check containing `&&` can give a false PASS (issue #22). Checks also run without a shell, so `A=1 cmd` and `$(...)` are rejected as invalid (issue #23). |
| 2 | The reviewer catches what checks miss | Held, n=1 | Task B: all executable checks passed, then the first review returned FAIL (see section 5). |
| 3 | Three strikes, then a human | Held, one task | Task A attempt 2 reached `needs-human` after 3 rounds. Counter-note: invalid check syntax consumed strikes (issue #23). |
| 4 | Read-only default and `--allow-path` out-of-scope blocking | Untested | Not exercised in these runs. |
| 5 | Cost is visible | Partly | Per-call estimates were recorded in the metrics file. `bouncer report` itself was not run for this study. |
| 6 | Approval is bound to the commit or working tree (`approve`, `edit`, `check-approval`) | Untested | Not exercised in these runs. |

Labels: Held / Held with counter-example / Partly / Untested. "Held" here means the claim was not contradicted in the runs we made, at a very small n.

## 4. Controls

**None were run.** There was no checks-only run of the same task, and no review of the same output by the author's own session. So this study cannot say whether the reviewer adds value beyond the one catch described in section 5. A fair test would run the same tasks with checks only and compare.

## 5. Per-task log

**n = 2 scored tasks.** Each ran in one scratch repo with one worker.

### Task A: scoring sheet (4 attempts)

Only the last attempt (label `score4`) was judged.

| Attempt | Label | What happened |
|---|---|---|
| 1 | `score` | Blocked after 1 round. Checks failed because of invalid check syntax. |
| 2 | `score2` | Used all 3 rounds and reached `needs-human`. Rounds 1 and 2 failed on a criterion that needed a human PASS-evidence line, and on invalid check syntax. |
| 3 | `score3` | Done after 1 round. A check had failed first. |
| 4 | `score4` | Done in 1 round. Reviewer PASS. Judge recorded `unsure`. |

- Why `unsure`: the sheet scored 4 of 7 items met, or 5 of 7 with half credit for partial items. How to grade a partial item is the author's call, so the outcome was left open.
- Estimated cost across all 4 attempts: about 0.13 USD (6 logged calls).

### Task B: gate evidence (1 task)

- Done in 1 counted round.
- All executable checks passed. The reviewer then returned FAIL in its first review, because the report had control/treatment labels typed by the agent that the source payloads did not support.
- The worker fixed it by attaching the source payloads. The second review returned PASS.
- Judge recorded `right` for the reviewer.
- The reviewer's prompt had no code diff for this task (non-code deliverable, diff of 0 characters), so it judged the report and the check output only.
- Estimated cost: about 0.08 USD (3 logged calls).

### Totals

- Estimated total cost: about 0.22 USD, from `cost_per_1k_chars` estimates. It is not a bill.
- Reviewer judgements: right 1, unsure 1, wrong 0. Over right/wrong only that is 1 of 1, which means nothing at this size.
- False alarms known: 0. Misses known: 0. Both are unknown in practice, because there is no ground truth beyond the author.

## 6. Issues filed

- **[Issue #22](https://github.com/salma71/bouncer/issues/22) (bug):** shell operators such as `&&` in a `[cmd:]` check can give a false PASS.
- **[Issue #23](https://github.com/salma71/bouncer/issues/23) (usability):** malformed checks use up a strike; there is no out-of-scope marker; the docs do not say that checks run without a shell; prose criteria need an evidence source.

Status: work for #23 is on a separate branch and not yet merged. #22 is not yet fixed.

## 7. Limits

- Tiny n: two tasks, one run each (task A four attempts, only one judged).
- The tasks were the author's own. There is no independent grader. Judgements were made by the author, with `unsure` recorded where the evidence was thin.
- Costs are character-based estimates.
- The reviewer is the same vendor and model family as the worker.
- Tested-version caveat from section 2: 0.1.2 plus possibly uncommitted changes, not re-run on a clean checkout.
- The tasks were non-code, so the diff-review path was barely exercised.
- Claims 4 and 6 were not tested at all, and claim 5 only partly.
- The pass bars were never registered anywhere external.

## 8. Reproduce

Use the config format from the README ("A worker is just a command"). A scrubbed example `bouncer.toml` with one worker and one reviewer entry:

```toml
[workers.claude-sonnet-5-5]
cmd       = ["claude", "-p", "--model", "claude-sonnet-5-5", "--permission-mode", "plan"]
write_cmd = ["claude", "-p", "--model", "claude-sonnet-5-5", "--permission-mode", "acceptEdits"]

[workers.claude-sonnet-5-5-reviewer]
cmd       = ["claude", "-p", "--model", "claude-sonnet-5-5", "--permission-mode", "plan"]

[review]
reviewer   = "claude-sonnet-5-5-reviewer"
max_rounds = 3
```

Then, in a scratch git repo:

```bash
bouncer run --label demo --write --type edit --prompt $'Write report.md from the source notes.\nDONE WHEN:\n1. report.md exists [cmd: test -f report.md]\n2. every claim cites a source line'
bouncer verify demo
bouncer cost
```

Notes:

- Criterion 2 is prose, so it needs an evidence source. That gap is part of issue #23.
- This case study also used an evidence file on `verify`, a judge-recording step, and `bouncer report`. Those were not available to check from the environment this document was written in, so they are not shown. Run `bouncer --help` for the exact syntax in your version before using them.
- Keep `[cmd:]` checks free of `&&`, `$(...)` and `VAR=1 cmd` prefixes until issue #22 and issue #23 are resolved.
