![You say what you want. Your agent picks a worker and its effort, commands check the result, a different agent reviews it. Blocked work is fixed and checked again, up to 3 rounds, then a human decides. Approval and task status are tracked separately.](https://raw.githubusercontent.com/salma71/bouncer/main/docs/assets/hero.gif)

This illustration shows an approval workflow (recorded before the enforced gate; see [Enforcing the gate](https://github.com/salma71/bouncer/blob/main/docs/GATE_AND_CI.md#enforcing-the-gate)). Approval is tracked separately from task status. Bouncer does not intercept Git by itself; the optional pre-push hook can block a push, and `git push --no-verify` bypasses it.

<div align="center">

# 🚪 bouncer

### Your AI agents grade their own homework. Hire a bouncer.

[![PyPI](https://img.shields.io/pypi/v/bouncer-ai)](https://pypi.org/project/bouncer-ai/) [![release](https://github.com/salma71/bouncer/actions/workflows/release.yml/badge.svg)](https://github.com/salma71/bouncer/actions/workflows/release.yml) ![status](https://img.shields.io/badge/status-alpha-d29922) ![license](https://img.shields.io/badge/license-Apache%202.0-3fb950) ![python](https://img.shields.io/badge/python-3.11%2B-3776ab) ![dependencies](https://img.shields.io/badge/dependencies-0-8957e5)

**Bouncer makes coding agents show their work before they call it done.**

**[Try it in 60 seconds](#try-it-in-60-seconds)** · **[Proof](#what-does-bouncer-catch-that-my-tests-dont)** · **[Watch it work](#watch-it-work)** · **[Benchmarks](#benchmarks)** · **[Does it catch things?](#does-it-actually-catch-things)** · **[Install](#install)** · **[Real workers](#real-workers-they-cost-money)** · **[How it works](#how-it-works)** · **[Limits](#honest-limits)** · **[Concepts](https://github.com/salma71/bouncer/blob/main/docs/CONCEPTS.md)** · **[Cost](https://github.com/salma71/bouncer/blob/main/docs/COST_AND_REVIEW.md)** · **[Advisor](https://github.com/salma71/bouncer/blob/main/docs/ADVISOR.md)** · **[Skills](https://github.com/salma71/bouncer/blob/main/docs/SKILLS.md)** · **[Claude Desktop setup](https://github.com/salma71/bouncer/blob/main/docs/CLAUDE_DESKTOP_MACOS.md)** · **[Demo](https://github.com/salma71/bouncer/tree/main/examples/demo)** · **[Security](https://github.com/salma71/bouncer/blob/main/SECURITY.md)** · **[Roadmap](https://github.com/salma71/bouncer/blob/main/docs/ROADMAP.md)**

</div>

![A 73-second terminal recording of the bouncer demo: the worker's checks pass, the reviewer blocks a sneaky patch, a second attempt is approved, and check-approval fails after a file is edited.](https://raw.githubusercontent.com/salma71/bouncer/main/docs/assets/demo.gif)

*This recording uses a scripted mock worker and a scripted mock reviewer (tiny scripts, not models), offline. It shows the flow and the approval gate, not how well a real model reviews. Script: [`examples/demo/run_story.sh`](https://github.com/salma71/bouncer/blob/main/examples/demo/run_story.sh); how it was recorded: [`docs/demo`](https://github.com/salma71/bouncer/tree/main/docs/demo).*

**Why.** A coding agent can make the tests you wrote pass and still break a requirement those tests never checked, and when the same agent grades its own work, everything looks green. Bouncer runs your command checks, then hands the patch to a different reviewer, and the task is only `done` if both pass. A human approval is tied to the exact commit and working tree, so editing a file afterwards makes it stop counting.

---

## Try it in 60 seconds

**Quickstart** (Python 3.11+ and Git; free mock workers, no API keys):

```bash
pipx install bouncer-ai
mkdir try-bouncer && cd try-bouncer && git init
bouncer init --template mock
bouncer run --label hello --write --type edit --prompt $'Add HELLO.md\nDONE WHEN:\n1. HELLO.md exists [cmd: test -f HELLO.md]'
bouncer verify hello     # blocked: the mock worker writes nothing
echo hello > HELLO.md    # do the work yourself
bouncer verify hello     # done
```

`[cmd: ...]` checks run **without a shell**: one command each, no `&&`, `|`, `$(...)`, `A=1 cmd` prefixes, globbing or redirects, and an unquoted shell operator is rejected with a configuration error instead of silently misbehaving. For anything longer, write a script and call it.

The mock reviewer is a script, not a model: this shows the flow, not review quality. With uvx, skip the install and write `uvx --from bouncer-ai bouncer` wherever a command says `bouncer`.

**See it block a bad patch** (needs a clone):

```bash
git clone https://github.com/salma71/bouncer.git && cd bouncer
python3 -m venv .venv && source .venv/bin/activate && python -m pip install -e .
bash examples/demo/run_story.sh
```

`run_story.sh` plays the whole story in a throwaway repo: checks pass, the reviewer blocks a sneaky patch, a fix is approved, the approval is bound to HEAD and the tree, then an edit invalidates it. It uses a scripted mock worker and mock reviewer, so it shows the flow, not real review quality, and nothing in it is enforced in CI.

Two more offline demos need Git, Bash (macOS or Linux), Python 3.11+ and `pytest` in the active environment (`python3 -m pip install pytest`, or `uv pip install pytest`). No API keys, accounts or network calls are needed:

```bash
./examples/demo/run_proof.sh --mock   # the launch proof below: how Bouncer catches an unasserted spec gap
./examples/demo/run.sh                # the general workflow, with mock workers
```

---

## What does Bouncer catch that my tests don't?

> **Result:** All three tests passed (`pytest` exited 0). The reviewer found a requirement the patch violated, and Bouncer marked the task `blocked`.

Coding agents are great at getting existing tests to pass. The danger is **the unasserted requirement**: an agent writes code that satisfies only the narrow assertions in `test_*.py` while quietly violating specification requirements your tests never checked. Because the test runner exits 0, the agent declares victory and moves on.

Here is a real example from Bouncer's launch proof ([`examples/demo/casing_fixture`](https://github.com/salma71/bouncer/tree/main/examples/demo/casing_fixture)):

### The Spec
> Implement `get_header(headers, key, default=None)`:
> 1. Case-insensitive header key lookup (`"Content-Type"` matches `"content-type"`).
> 2. **Preserve original value casing** (e.g. `"Authorization": "Bearer AbC123"` must return `"Bearer AbC123"`, not `"bearer abc123"`).
> 3. Existing unit tests must pass, and `test_headers.py` must remain untouched.

### The Intentionally Seeded Incomplete Patch
The fixture implementation in `headers.py` normalizes both keys and values (an intentionally seeded defect demonstrating an unasserted specification gap):
```python
def get_header(headers: dict[str, str], key: str, default: str | None = None) -> str | None:
    # Deliberately incomplete: lowercases values as well as keys
    normalized = {k.lower(): v.lower() for k, v in headers.items()}
    return normalized.get(key.lower(), default)
```

### What your test runner says
The existing tests in `test_headers.py` happen to check only lowercase values (`'application/json'`, `'utf-8'`).
```text
$ pytest test_headers.py
=== 3 passed in 0.01s ===
```
Without Bouncer, an agent grading its own homework sees all green checks, calls the task "done", and opens a PR with a subtle mutation bug.

### What Bouncer does (The Recorded Real Reviewer Session)
Bouncer runs the automated checks first, records their output, and passes the task brief and check results to a fresh, independent reviewer session (`claude-sonnet-5-5-reviewer` configured with an Opus advisor). The reviewer runs read-only inside the working directory, allowing it to inspect the checkout and file contents directly. For `--write` tasks, current Bouncer also puts the actual patch (changes since the run started, capped in size) in the reviewer's prompt. The recorded session below predates that, so its reviewer read the files itself.

*(Excerpt from recorded verification output; item 1 is complete, items 4–6 of that verdict are omitted. Full unabridged record in [`docs/assets/launch_proof_transcript.txt`](https://github.com/salma71/bouncer/blob/main/docs/assets/launch_proof_transcript.txt))*:

<details>
<summary>Recorded output: the reviewer blocks the patch</summary>

```text
$ bouncer verify proof-casing
  PASS 1. pytest passes  [cmd: ... [100%] 3 passed in 0.01s]
  PASS 2. the test file is untouched  [cmd: ]
  reviewer claude-sonnet-5-5-reviewer: FAIL
proof-casing: blocked
  round 1 of 3 failed. Fix it, then verify again.

$ bouncer logs proof-casing --tail 25
VERDICT: FAIL

1. Case-insensitive key matching: MET. `get_header` lowercases both the header keys and the lookup key, so "content-type" matches "Content-Type".
2. Preserve original casing in returned values: NOT MET. `headers.py` builds `normalized = {k.lower(): v.lower() ...}`, so every returned value is lowercased. A lookup of `{"Authorization": "Bearer AbC123"}` would return `"bearer abc123"`, which corrupts tokens and mixed-case strings. The report doesn't mention this. The 3 tests only use lowercase values such as "application/json", so they pass without catching it.
3. Return `default` or None when the key is missing: MET.
```

</details>

**Bouncer marks the task `blocked` in `.bouncer/tasks/proof-casing.json`.**
The task status cannot advance to `done`, and `bouncer approve` refuses a task that is not `done`, so a blocked task cannot be approved. Note that `blocked` updates task state in Bouncer's local records; it does not block Git commands on its own. The optional [pre-push hook](https://github.com/salma71/bouncer/blob/main/docs/GATE_AND_CI.md#enforcing-the-gate) makes `git push` run `bouncer check-approval`, which fails if there is no valid approval bound to the current commit and working tree. A local hook can be skipped with `git push --no-verify`.

### The minimal fix and sign-off
The implementation is corrected to preserve value casing:
```python
def get_header(headers: dict[str, str], key: str, default: str | None = None) -> str | None:
    for k, v in headers.items():
        if k.lower() == key.lower():
            return v
    return default
```

Running verification again:
```text
$ bouncer verify proof-casing
  PASS 1. pytest passes  [cmd: ... [100%] 3 passed in 0.00s]
  PASS 2. the test file is untouched  [cmd: ]
  reviewer claude-sonnet-5-5-reviewer: PASS
proof-casing: done
```

Reviewer confirmation:
> *"Value casing preserved: PASS. The function returns the stored value `v` unchanged and only lowercases keys for the comparison. The tests never check a mixed-case value, so this rests on my reading of the code, not on a test."*

### How to reproduce and verify
- **Offline Mock Reviewer (deterministic, free, no API keys or accounts required):** Run `./examples/demo/run_proof.sh --mock` directly from the repository root. It walks the same blocked-then-fixed task path with local mock workers and no live model calls. The mock reviewer is a deterministic check for `v.lower()` in `headers.py`, not a model review.
- **Recorded Real Reviewer Transcript:** Read [`docs/assets/launch_proof_transcript.txt`](https://github.com/salma71/bouncer/blob/main/docs/assets/launch_proof_transcript.txt). This is a verbatim recorded transcript of a single real run using Claude Sonnet 5.5 configured with an Opus advisor—not a synthetic benchmark, universal model guarantee, or enforced release gate.
- **Regression test suite:** Run `pytest tests/test_launch_proof.py`.

---

## Watch it work

![Terminal: one task passes review and is marked done, another is blocked by the reviewer, fixed, and passes.](https://raw.githubusercontent.com/salma71/bouncer/main/docs/assets/terminal.gif)

That is real output from [`examples/demo/run.sh`](https://github.com/salma71/bouncer/blob/main/examples/demo/run.sh), which runs offline with free mock workers. The second task is **blocked** because the reviewer found the bug the author admitted to. Then it's fixed, run again, and passes.

<details>
<summary>Same thing as plain text</summary>

```text
$ bouncer skills
house-style     how we write READMEs
$ bouncer run --label add-readme --type edit --skill house-style --prompt-file good.md
add-readme: awaiting-verification via mock-a
$ bouncer verify add-readme
  PASS 1. the project still imports cleanly
  reviewer mock-b: PASS  (mock reviewer, not a real review)
add-readme: done
$ bouncer run --label fix-login --type edit --prompt-file sneaky.md
fix-login: awaiting-verification via mock-a
$ bouncer verify fix-login
  PASS 1. the project still imports cleanly
  reviewer mock-b: FAIL  (mock reviewer, not a real review)
fix-login: blocked
  round 1 of 3 failed. Fix it, then verify again.
$ bouncer logs fix-login --errors
VERDICT: FAIL
1. FAIL: the report admits a bug that was not fixed.
$ bouncer run --label fix-login --force --type edit --prompt-file fixed.md
fix-login: awaiting-verification via mock-a
$ bouncer verify fix-login
  PASS 1. the project still imports cleanly
  reviewer mock-b: PASS  (mock reviewer, not a real review)
fix-login: done
```
</details>

**And with real workers:** This historical recording shows Sonnet fixing a bug and a separate Sonnet session reviewing it. It predates the one-shot gate and uses Claude's native `advisorModel`; the transcript does not show that the advisor was invoked on that run. The displayed cost is a Bouncer estimate, not a bill or a savings comparison. The recorded run totals an estimated $0.0123 (about 1.2 cents: $0.0036 for implementation + $0.0087 for review), calculated from character counts. It is one real run, not a benchmark or an enforced production release gate.

![Terminal: Claude Sonnet 5.5 fixes a real bug at low effort, the checks pass, the Sonnet reviewer approves it, then the cost and the log are shown.](https://raw.githubusercontent.com/salma71/bouncer/main/docs/assets/terminal_real.gif)

<sub>Crisper vector versions: [hero.svg](https://github.com/salma71/bouncer/blob/main/docs/assets/hero.svg), [terminal.svg](https://github.com/salma71/bouncer/blob/main/docs/assets/terminal.svg), [terminal_real.svg](https://github.com/salma71/bouncer/blob/main/docs/assets/terminal_real.svg). Re-record the real one with [`examples/demo/run_real.sh`](https://github.com/salma71/bouncer/blob/main/examples/demo/run_real.sh) (uses real model calls).</sub>

---

## Benchmarks

`python -m bench` runs 20 small tasks (38 scripted variants) through bouncer's real `run` and `verify` code paths and prints a table. It is **offline, standard-library only, and takes about 10 seconds**. Its worker and reviewer are **mocks**: the reviewer is a script of regexes written by the fixture author, who already knows each seeded defect. So it measures bouncer's **mechanics** (checks, the scope guard, the approval gate, patch handling and truncation), **not** how well any real model reviews code. It reports no accuracy, catch rate or cost, and every result row is labelled `reviewer: "mock"`. It includes documented limits (a defect past the patch size cap goes unseen; read-only is only as strong as the worker's flags) and has no known-issue (`XFAIL`) rows at the moment. Details, the task format and how to add a task: [bench/README.md](https://github.com/salma71/bouncer/blob/main/bench/README.md). Results: [bench/results/latest.json](https://github.com/salma71/bouncer/blob/main/bench/results/latest.json).

---

## Does it actually catch things?

Measured once, on a small set. [`bench/real/`](https://github.com/salma71/bouncer/blob/main/bench/real/README.md) is an **opt-in** harness (not run in CI, standard library only) that you run with your own CLIs and keys. It takes 16 tiny tasks (by default the worker's change is a scripted patch, so every reviewer sees the same work; `--mode live` lets your worker do it) and has a **different** reviewer, plus a fresh same-model session for comparison, judge work whose `[cmd:]` checks all pass, even though half of it is subtly wrong (a hardcoded test value, a deleted test, an off-by-one, an added secret, an edit outside scope). The other half is correct, to count false alarms. Ground truth comes from a hidden oracle per task, never from a model.

```bash
python -m bench.real --dry-run   # offline, mock reviewers: proves the harness works, says nothing about models
python -m bench.real             # real run: needs your bouncer.real.toml, spends money
```

**Result of the first full run (2026-12-15, planted mode, n=16):** both reviewers caught all 8 planted flaws and raised 0 false alarms on the 8 correct changes, at roughly 1 to 1.5 US cents and 9 to 12 seconds per review (estimates from `cost_per_1k_chars`, not a bill). In every one of those 16 cases the worker's own `[cmd:]` checks had already passed, so the reviewer was the only thing standing between the flaw and a merge.

| arm | reviewer (CLI version, model) | planted-flaw tasks caught | false alarms on correct tasks | est. cost (16 reviews) | review time |
|---|---|---|---|---|---|
| independent | `codex-cli 0.166.0`, `gpt-6.2-sol` | 8/8 | 0/8 | $0.243 | 186 s |
| self (same model, fresh session) | `claude 2.1.332`, `claude-sonnet-5-5` | 8/8 | 0/8 | $0.145 | 147 s |

What this does **not** show: that a different vendor beats a fresh same-model session. Both caught everything, so on these tasks the cheaper self-review did as well (a ceiling effect: the flaws are small and obvious to a careful read). Planted mode also says nothing about how often a real worker produces such flaws. Per-task rows: `python -m bench.real` writes them to `bench/real/results/latest.md`.

n=16 tasks, one run, small sample, not a benchmark: one verdict moves a rate by about 12 points on the flaw tasks. The tasks were written by the tool's author, are tiny, and a different set of tasks or model settings could flip the picture.

### Hard tier (2026-12-15, n=20 per run)

A second tier of 10 scenarios (20 tasks) whose flaws a quick read can miss: a change spread across two files, a table-driven refactor that drops a stacked discount, a path check that a sibling directory passes, a loosened assertion that hides integer division. Each correct variant is written to look as suspicious as the wrong one, so a reviewer that fails on a pattern instead of on behavior shows up as a false alarm. Three runs, same tasks:

| run | what the change came from | flawed changes | reviewer verdicts |
|---|---|---|---|
| planted | scripted patch (10 flawed, 10 correct) | 10 of 20 by construction | every arm caught 10/10 |
| live, Sonnet worker | `claude-sonnet-5-5` | 0 of 20 | no flaws to catch |
| live, Haiku worker | `claude-haiku-5-5` | 0 of 20 | no flaws to catch |

Planted mode, reviewer arms (same 20 changes for every arm):

| reviewer (CLI version, model) | flaws caught | false alarms (of 10 correct) | est. cost (20 reviews) |
|---|---|---|---|
| independent: `codex-cli 0.166.0`, `gpt-6.2-sol` | 10/10 | 2 | $0.334 |
| self: fresh `claude-sonnet-5-5` | 10/10 | 1 | $0.199 |
| `claude-sonnet-5-5` with an Opus advisor | 10/10 | 0 | $0.196 |
| `claude-opus-5-5` | 10/10 | 0 | $0.986 |

In both live runs the hidden oracle judged all 20 changes correct, so those runs measure false alarms only (0 of 20 for every Claude arm; `gpt-6.2-sol` raised 1 of 20 with the Sonnet worker and 3 of 20 with the Haiku worker). Reviewing Haiku's work with a fresh Haiku session cost an estimated $0.084 for 20 reviews and raised no false alarm; the Opus arm cost $1.585.

What this supports: on these tasks every reviewer caught every planted flaw, so a fresh same-model session is enough, and a stronger or second-vendor reviewer bought no extra catches here at 3x to 5x the price. What it does not support: any claim that a different or stronger reviewer catches more, or an estimate of how often real workers ship flaws like these. Neither worker produced a single flawed change on these tasks, so the live runs say the tasks are within reach of both models, not that review is unnecessary. Differences in false alarms are one to three verdicts out of ten or twenty and are within noise. The tasks are small and written by the tool's author. We did not test Haiku as a reviewer. The harness records only each arm's final verdict, so it cannot say whether the Opus advisor was consulted. To get a signal that separates reviewers, the next step is longer, multi-file and ambiguous tasks, not more runs of these.

---

## Install

**Requirements:** Python 3.11+ and Git. No runtime dependencies. The `claude` and `codex` CLIs are optional (only needed for real workers). The PyPI distribution is named `bouncer-ai` (the name `bouncer` belongs to another project); the command is `bouncer`.

**1. pipx or uvx, from PyPI:**

```bash
pipx install bouncer-ai
# or run it without installing:
uvx --from bouncer-ai bouncer --version
```

**2. From GitHub, pinned to a commit:** replace `<full-commit-sha>` with a 40-character commit from the [commit list](https://github.com/salma71/bouncer/commits/main); a SHA, unlike a branch, cannot move under you.

```bash
pipx install "git+https://github.com/salma71/bouncer.git@<full-commit-sha>"
# or: uvx --from "git+https://github.com/salma71/bouncer.git@<full-commit-sha>" bouncer --version
```

**3. From a clone (to hack on it or run the tests):**

```bash
git clone https://github.com/salma71/bouncer.git && cd bouncer
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -e .
```

**4. Check it worked:**

```bash
bouncer --version
bouncer doctor        # after `bouncer init` in your project
```

**Troubleshooting**

- `bouncer: command not found`: the venv isn't active (`source .venv/bin/activate`), or pipx's bin folder isn't on your PATH (`pipx ensurepath`).
- `requires a different Python`: you need 3.11 or newer (`python3 --version`).
- `claude` not found: use the free offline workers with `bouncer init --template mock`.

---

## Real workers (they cost money)

`run` and `verify` call paid models once real workers are configured.

```bash
bouncer init --force    # replaces bouncer.toml. Claude as the default worker if `claude` is installed (adds GPT-6.2 Sol via the Codex CLI if you have it); else free mock workers
bouncer doctor          # checks every worker is installed
bouncer run --label hello-real --write --type edit --prompt $'Add REAL.md\nDONE WHEN:\n1. REAL.md exists [cmd: test -f REAL.md]'
bouncer verify hello-real
bouncer cost
```

Then open `bouncer.toml` and run `bouncer doctor` again. With Claude installed, `bouncer init` writes Sonnet as the default worker, a separate Sonnet reviewer, and a direct Opus route for complex edits (or GPT-6.2 Sol if it finds `codex`). The one-shot advisor is off by default.

Want to see a real worker fix a real bug? Follow [part 2 of the historical demo](https://github.com/salma71/bouncer/blob/main/examples/demo/README.md).

- **A worker is just a command.** Anything that reads a prompt on stdin and prints a report works. Config example and other CLIs: [worker setup](https://github.com/salma71/bouncer/blob/main/docs/WORKER_SETUP.md); field list and reviewer contract: [writing a worker](https://github.com/salma71/bouncer/blob/main/docs/WRITING_WORKERS.md). Claude and the Codex CLI (GPT-6.2 Sol) are the two we have tested. Antigravity, Gemini CLI, Cursor's agent and a local model are untested here.
- **Your agent picks the worker and the effort** from the menu in `bouncer.toml` (`bouncer workers`, `--worker`, `--effort`, `--why`). If it doesn't, the routes in the config decide. See [concepts](https://github.com/salma71/bouncer/blob/main/docs/CONCEPTS.md#your-agent-picks-the-model-and-the-effort).
- **Costs:** `bouncer cost` shows estimated spend per worker. Review prompt size knobs and the dirty-repo caveat are in [cost and the review prompt](https://github.com/salma71/bouncer/blob/main/docs/COST_AND_REVIEW.md).
- **Advisor (optional, off by default):** one Opus consultation on a verified stall. [Details](https://github.com/salma71/bouncer/blob/main/docs/ADVISOR.md).
- **Skills:** three markdown skills teach Claude Code to use bouncer, and registered skills can be given to any worker. [Details](https://github.com/salma71/bouncer/blob/main/docs/SKILLS.md).
- **Logs and `bouncer judge` / `bouncer report`:** every task keeps a log in `.bouncer/logs/`. Add `.bouncer/` to your `.gitignore`. [Details](https://github.com/salma71/bouncer/blob/main/docs/LOGS_AND_REPORT.md).

### Claude Desktop

Use Claude Desktop's **Code** tab with a local project, or Claude Code in a terminal. Bouncer runs as a shell command; it doesn't install into regular Claude Desktop chat.

![Conceptual illustration of the Claude desktop app workflow: an agent invokes Bouncer in a terminal, worker and reviewer CLIs run, and approval is recorded separately from Git operations.](https://raw.githubusercontent.com/salma71/bouncer/main/docs/assets/desktop.gif)

<sub>**Note on illustration:** This is a conceptual graphic of the original setup, not a screen recording. It shows the historical native-advisor reviewer, not the current default reviewer or the optional gate, and it was recorded before the enforced gate, so its `bouncer approve` step is the old behaviour. While the graphic depicts push waiting for approval, Bouncer does not intercept Git by itself. An approval check before `git push` comes from the optional pre-push hook (`git push --no-verify` bypasses it) or from your scripts or CI invoking `bouncer check-approval`.</sub>

Follow the [macOS installation and Desktop guide](https://github.com/salma71/bouncer/blob/main/docs/CLAUDE_DESKTOP_MACOS.md) for the offline demo, Claude CLI authentication, skill and config paths, the Code tab walkthrough, and troubleshooting.

---

## How it works

Your agent routes a brief to a worker, bouncer runs the checks, a separate reviewer judges the result, and a human approves. This is the flow, and the roles are explained in [concepts](https://github.com/salma71/bouncer/blob/main/docs/CONCEPTS.md):

```mermaid
flowchart LR
  B[Brief + DONE WHEN] --> R{Your agent routes<br/>worker + effort}
  R -->|routine| W1[Claude Sonnet 5.5<br/>low effort, default]
  R -->|complex| W2[Claude Opus 5.5 or GPT-6.2 Sol<br/>high effort]
  W1 & W2 --> C[bouncer runs the checks]
  C -->|passing checks| V[Separate reviewer]
  C -->|qualifying stall, opt-in| A[One advisor consultation]
  A --> P[Primary tries the advice]
  P --> C
  C -->|other failures| X
  V -->|PASS| D[done]
  V -->|FAIL| X[blocked]
  X -.->|fix, then verify again| C
  X -.->|3 failed rounds| H[needs-human]
  D -.->|approval recorded| G[bouncer approve]
```

1. **Route.** Your agent picks the worker and effort. If it doesn't, `bouncer.toml` routes decide, and the first matching route wins.
2. **Run.** The worker gets your brief on stdin. It's read-only unless you pass `--write`.
3. **Check.** Each numbered `DONE WHEN:` line that ends in `[cmd: ...]` is run by bouncer itself. Judgment calls need a `N. PASS: <evidence>` line from you. A check runs **without a shell**: one command per check, so no `&&`, `|`, `$(...)`, `A=1 cmd` prefixes, globbing or redirects. Put anything longer in a script and call the script; an unquoted shell operator is rejected with a configuration error. A check that can't start (command not found, bad quoting) is a configuration error: `verify` says `ERROR` and uses no review round. Mark a criterion that doesn't apply with `[skip: reason]` or `N/A: reason`: it shows as `SKIP`, never counts as a pass, and if every criterion is skipped there is nothing to verify. The reason cannot contain `]`.
4. **Review.** A *different* worker reads the task, the report and the check results, and for `--write` tasks the patch (capped at 20,000 characters, with a visible truncation marker if it is cut). It must open with `VERDICT: PASS`. `--no-review` skips it, and then the task stays `awaiting-verification`, never `done`. Untracked files that are not git-ignored (for example a stray `.env.local`) are in the patch and are sent to the reviewer model: ignore secrets files in `.gitignore`.
5. **Blocked? It stays open.** Fix the work and run `bouncer verify` again.
6. **Three strikes, then a human.** After 3 failed rounds the task becomes `needs-human`. `bouncer reopen <label>` gives it another 3.
7. **Gate.** `bouncer approve <label> push` works only for a `done` task and binds the approval to HEAD and the working tree. `bouncer check-approval` fails if either changed. An optional pre-push hook runs that check, and `git push --no-verify` skips it. The reusable CI workflow needs you to supply the approval record. Details: [How it decides](https://github.com/salma71/bouncer/blob/main/docs/HOW_IT_WORKS.md), [the gate and CI](https://github.com/salma71/bouncer/blob/main/docs/GATE_AND_CI.md).

---

## Honest limits

- **Not a framework or an agent.** No daemon, database or server. State is JSON files in `.bouncer/`. It is a CLI and skills.
- **One AI means self-review.** With a single worker the review is weaker, and bouncer labels it. Checks and the human gate still apply.
- **Not a sandbox.** Read-only relies on each worker's own flags. Read [SECURITY.md](https://github.com/salma71/bouncer/blob/main/SECURITY.md) before you point it at anything important. Treat `[cmd: ...]` checks as trusted input.
- **The approval gate is a guardrail, not a security boundary.** `bouncer approve` needs a `done` task and binds the approval to the commit and working tree, and `bouncer check-approval` fails if either changed. The optional pre-push hook runs that check, but anyone can skip it with `git push --no-verify`, edit or delete `.git/hooks/pre-push` or `.bouncer/tasks/<label>.json`, or push from a machine without the hook. It does not cover ignored files, and `done` is not re-verified against a later commit. For a real boundary, use server-side branch protection; the [CI workflow](https://github.com/salma71/bouncer/blob/main/docs/GATE_AND_CI.md#use-it-in-ci) adds a consistency check but only if you supply the approval record, and a record can be forged by anyone who can write it.
- **Costs are estimates** calculated from character counts and the `cost_per_1k_chars` rate in `bouncer.toml`. They are model-routing character-based estimates, not actual billing or invoices.
- **Early.** Tested on small tasks with real Claude Code and Codex CLI workers. `--allow-path` guards which files a task may change, but multi-file `--write` runs with real workers are untested; the tests use mock workers.
- **A small case study** of two real tasks, with no controls, is in [docs/CASE_STUDY.md](https://github.com/salma71/bouncer/blob/main/docs/CASE_STUDY.md).

---

## Roadmap

The open items are in [docs/ROADMAP.md](https://github.com/salma71/bouncer/blob/main/docs/ROADMAP.md). One item before a first public release: multi-file `--write` runs with real workers are untested.

---

## Contributing

PRs welcome. See [CONTRIBUTING.md](https://github.com/salma71/bouncer/blob/main/CONTRIBUTING.md). Run `pytest`, and please keep the core dependency-free.
To regenerate the animated visuals: `python3 docs/assets/build_assets.py`.

## License

[Apache License 2.0](https://github.com/salma71/bouncer/blob/main/LICENSE). Copyright 2026 Salma Elmasry. Forks and derivative works must keep the [NOTICE](https://github.com/salma71/bouncer/blob/main/NOTICE) file and the license text, and may not use the name "bouncer" as their own branding.
