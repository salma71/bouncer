![You say what you want. Your agent picks a worker and its effort, commands check the result, a different agent reviews it. Blocked work is fixed and checked again, up to 3 rounds, then a human decides. Approval and task status are tracked separately.](https://raw.githubusercontent.com/salma71/bouncer/main/docs/assets/hero.gif)

This illustration shows an approval workflow (recorded before the enforced gate; see [Enforcing the gate](#enforcing-the-gate)). Approval is tracked separately from task status. Bouncer does not intercept Git by itself; the optional pre-push hook can block a push, and `git push --no-verify` bypasses it.

<div align="center">

# 🚪 bouncer

### Your AI agents grade their own homework. Hire a bouncer.

[![PyPI](https://img.shields.io/pypi/v/bouncer-ai)](https://pypi.org/project/bouncer-ai/) ![status](https://img.shields.io/badge/status-alpha-d29922) ![license](https://img.shields.io/badge/license-Apache%202.0-3fb950) ![python](https://img.shields.io/badge/python-3.11%2B-3776ab) ![dependencies](https://img.shields.io/badge/dependencies-0-8957e5)

**Bouncer makes coding agents show their work before they call it done.**

**[Proof](#what-does-bouncer-catch-that-my-tests-dont)** · **[Try it in 60 seconds](#try-it-in-60-seconds)** · **[Watch it work](#watch-it-work)** · **[The idea](#the-idea-in-one-picture)** · **[Think of it as a team](#think-of-it-as-a-team)** · **[Budget first](#budget-first-always)** · **[One-shot advisor](#one-shot-opus-advisor-optional)** · **[Claude Desktop setup](https://github.com/salma71/bouncer/blob/main/docs/CLAUDE_DESKTOP_MACOS.md)** · **[Why skills](#why-skills-not-another-agent)** · **[Skills](#skills-for-claude-code)** · **[Demo](https://github.com/salma71/bouncer/tree/main/examples/demo)** · **[Security](https://github.com/salma71/bouncer/blob/main/SECURITY.md)** · **[Roadmap](#roadmap)**

</div>

![A 73-second terminal recording of the bouncer demo: the worker's checks pass, the reviewer blocks a sneaky patch, a second attempt is approved, and check-approval fails after a file is edited.](https://raw.githubusercontent.com/salma71/bouncer/main/docs/assets/demo.gif)

*This recording uses a scripted mock worker and a scripted mock reviewer (tiny scripts, not models), offline. It shows the flow and the approval gate, not how well a real model reviews. Script: [`examples/demo/run_story.sh`](https://github.com/salma71/bouncer/blob/main/examples/demo/run_story.sh); how it was recorded: [`docs/demo`](https://github.com/salma71/bouncer/tree/main/docs/demo).*

**Why.** A coding agent can make the tests you wrote pass and still break a requirement those tests never checked, and when the same agent grades its own work, everything looks green. Bouncer runs your command checks, then hands the patch to a different reviewer, and the task is only `done` if both pass. A human approval is tied to the exact commit and working tree, so editing a file afterwards makes it stop counting.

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

The mock reviewer is a script, not a model: this shows the flow, not review quality. With uvx, skip the install and write `uvx --from bouncer-ai bouncer` wherever a command says `bouncer`.

**See it block a bad patch** (needs a clone):

```bash
git clone https://github.com/salma71/bouncer.git && cd bouncer
python3 -m venv .venv && source .venv/bin/activate && python -m pip install -e .
bash examples/demo/run_story.sh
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

**Bouncer marks the task `blocked` in `.bouncer/tasks/proof-casing.json`.**
The task status cannot advance to `done`, and `bouncer approve` refuses a task that is not `done`, so a blocked task cannot be approved. Note that `blocked` updates task state in Bouncer's local records; it does not block Git commands on its own. The optional [pre-push hook](#enforcing-the-gate) makes `git push` run `bouncer check-approval`, which fails if there is no valid approval bound to the current commit and working tree. A local hook can be skipped with `git push --no-verify`.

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

## Try it in 60 seconds

**Prerequisites:**
- **Git** and **Bash** (macOS or Linux terminal)
- **Python 3.11+**
- **pytest** installed in the active Python 3.11+ environment used to run the demo:
  ```bash
  python3 -m pip install pytest
  # or with uv:
  uv pip install pytest
  ```

No API keys, accounts, or network calls are required for the offline demos.

### Run offline from the repository root

Run the launch proof demo showing how Bouncer catches unasserted spec gaps offline:
```bash
./examples/demo/run_proof.sh --mock
```

Or play the whole story (checks pass, the reviewer blocks a sneaky patch, a fix is approved, the approval is bound to HEAD and the tree, then an edit invalidates it) in a throwaway repo:
```bash
bash examples/demo/run_story.sh
```
It uses a scripted mock worker and mock reviewer, so it shows the flow, not real review quality, and nothing in it is enforced in CI.

Or run the general offline workflow demo with mock workers:
```bash
./examples/demo/run.sh
```

### Optional: Configure real workers (costs money)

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

---

## Watch it work

![Terminal: one task passes review and is marked done, another is blocked by the reviewer, fixed, and passes.](https://raw.githubusercontent.com/salma71/bouncer/main/docs/assets/terminal.gif)

**And with real workers:** This historical recording shows Sonnet fixing a bug and a separate Sonnet session reviewing it. It predates the one-shot gate and uses Claude's native `advisorModel`; the transcript does not show that the advisor was invoked on that run. The displayed cost is a Bouncer estimate, not a bill or a savings comparison. The recorded run totals an estimated $0.0123 (about 1.2 cents: $0.0036 for implementation + $0.0087 for review), calculated from character counts. It is one real run, not a benchmark or an enforced production release gate.

![Terminal: Claude Sonnet 5.5 fixes a real bug at low effort, the checks pass, the Sonnet reviewer approves it, then the cost and the log are shown.](https://raw.githubusercontent.com/salma71/bouncer/main/docs/assets/terminal_real.gif)

<sub>Crisper vector versions: [hero.svg](https://github.com/salma71/bouncer/blob/main/docs/assets/hero.svg), [terminal.svg](https://github.com/salma71/bouncer/blob/main/docs/assets/terminal.svg), [terminal_real.svg](https://github.com/salma71/bouncer/blob/main/docs/assets/terminal_real.svg). Re-record the real one with [`examples/demo/run_real.sh`](https://github.com/salma71/bouncer/blob/main/examples/demo/run_real.sh) (uses real model calls).</sub>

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

---

## The idea, in one picture

| 😬 Without a bouncer | 🚪 With bouncer |
|---|---|
| Your priciest model renames variables | Easy work goes to a cheap worker. Hard work goes to a strong one |
| "Done!" means the agent said so | **Done** means every `DONE WHEN:` check passed *and* the reviewer replied `VERDICT: PASS`. The reviewer is a different worker when you configure one (`--no-review` skips it, and then the task stays `awaiting-verification`, never `done`) |
| The expensive model weighs in on every task | An optional Opus consultation runs once on evidence of a reasoning stall. The primary still does the work |
| An agent pushes to `main` on a hunch | A recorded human OK bound to the commit and working tree, checked by `bouncer check-approval` and an optional pre-push hook (`--no-verify` bypasses it) |
| Agents can edit anything | **Read-only by default.** Edits need `--write` and a git repo |
| You learn the cost at the end of the month | `bouncer cost` shows runs, time and estimated spend per worker |

---

## Think of it as a team

You are the **manager**. You talk to one person: your agent, the **senior engineer** who reports to you. It reads your brief, picks which of its team does the work and how hard to think about it, and comes back when the work is done or stuck.

| In the office | In bouncer |
|---|---|
| **You, the manager** | You. You say what you want and approve what ships |
| **Your senior engineer** (your one point of contact) | Your agent, running the `bouncer` skill. It is the router: it picks the worker and the effort |
| **The engineers who report to them** | The workers, named by model: Claude Sonnet 5.5, Claude Opus 5.5, GPT-6.2 Sol, a local model, whatever you list. Cheap for easy work, strong only for hard work |
| **The reviewer** | A separate Sonnet session by default. It checks the result; it isn't the advisor |
| **"Show me the tests before you tell me it's done"** | The `DONE WHEN:` checks. Commands run, they don't take anyone's word |
| **Your sign-off before it goes live** | `bouncer approve` (only for a `done` task), bound to the commit and working tree. `bouncer check-approval`, or the optional pre-push hook, checks it before pushing |

You skip the crap: no choosing models, no reading every diff, no chasing "done". The senior engineer runs the team. Three failed reviews and it escalates to you instead of looping forever. You can still open anything it did: every task, check and review is on disk in `.bouncer/`.

Got only one AI? Then your senior engineer is also the whole team, and the reviewer is a fresh session of the same worker. That works, and the output says so (`self-review`), but it is a weaker review. See [Why skills, not another agent](#why-skills-not-another-agent).

---

## Budget first, always

The cheapest setup that still gets a real second look is the default.

- **Sonnet does the work, at low effort.** Your agent raises the effort or the worker only when the task needs it, and says why (`--why`).
- **Keep the strong model off the routine path.** Route directly to one for well-specified, complex work, or opt in to a separate one-shot consultation on a verified stall.
- **The reviewer still has the last word.** It's a separate session, and it only runs after the checks pass.
- **Your checks run first, and they are free.** The reviewer only runs after every `[cmd:]` check passes, so you never pay a model to review work that fails `pytest`.
- **A hard stop.** Three failed rounds and a human decides, so a stuck task can't burn money in a loop.
- **You can see the spend.** `bouncer cost` shows runs, time and estimated cost per worker (character-based estimates).

### Keep the review prompt small

`bouncer cost` ends with a "review prompt breakdown": how many characters of the reviewer's prompt were instructions, the brief, check output, the diff and the worker's report. It is measured, not guessed. The review cost estimate is `cost_per_1k_chars` x (prompt + reply), so the biggest part is where savings are. Three knobs under `[review]`, all optional:

```toml
[review]
max_diff_chars = 20000            # default 20000 (older name: max_patch_chars)
exclude_paths = ["*.lock", "package-lock.json", "dist/*"]   # default: none
max_check_output_chars = 2000     # per check line in the prompt; keeps the end. default 2000
```

- Excluded paths are named in the prompt ("left out of this diff"), so the reviewer knows it is not seeing everything. Nothing is excluded unless you list it.
- If the diff is cut at `max_diff_chars`, the prompt says so, the log records it and `bouncer verify` prints a warning. A truncated review is weaker; raise the cap for big changes rather than ignoring the warning.
- A cheaper reviewer is the other lever (point `[review] reviewer` at a smaller model). Haiku as the reviewer is untested here, so check it on your own tasks before trusting it.

The default Sonnet reviewer is independent in session and context, not in training. Add another vendor's worker and set it as the reviewer if you want that separation too.

### Working in a dirty repo

Unrelated uncommitted and untracked files are fine. `bouncer run` snapshots them first, so `--allow-path` blames the worker only for what changed after that, and the reviewer's diff holds only files that changed since the run started. One caveat: if the worker edits a file that was already dirty, that file's whole diff against HEAD is shown, including your earlier edits. A review loop that requires a clean tree is a separate tool and out of scope here.

---

## Why skills, not another agent

bouncer is a small CLI plus three **skills** (plain markdown that any coding agent can read). It is not an agent, a framework or a service. Your agent already knows how to run commands; the skills teach it *when* to call bouncer, how to write a checkable brief, and how to pick a worker. The workers are just commands.

That is the point. **You can have a full team, or one AI, and nothing breaks:**

| Your setup | What bouncer does |
|---|---|
| **Several vendors** (say Claude Sonnet 5.5, Claude Opus 5.5, GPT-6.2 Sol, a local model) | Cheapest capable worker does the job. A different vendor can review it. This is the strongest review setup. |
| **One vendor, two models** (say Sonnet and Opus) | Works the same. Cheaper, but both share some blind spots. |
| **One AI, one model** | Still runs your `[cmd:]` checks and the human gate. The reviewer is a fresh session of the same worker, and bouncer says `self-review` in the output and on the task. Set `require_independent = true` to forbid that. |
| **A worker disappears or changes its CLI** | Edit one line in `bouncer.toml`. No code, no SDK upgrade. |

### What most devs do today, and where it breaks

This compares *approaches*, not products. Tools change quickly, so check current docs.

| What devs usually do | Where it hurts | With bouncer |
|---|---|---|
| **One agent does everything and says "done"** | The author grades its own homework. Confident wrong answers get through. | "Done" needs your checks to pass *and* a reviewer to return `VERDICT: PASS` (a different worker if you configured one). With `--no-review` the task stays `awaiting-verification` |
| **Read every diff yourself** | Safe, but you become the bottleneck | You step in at three points only: the goal, the ship, and a task that failed 3 times |
| **Agent frameworks** (LangGraph, CrewAI, AutoGen and similar) | You write and maintain an orchestration program, usually tied to one SDK and its API keys | No code. A TOML file and a CLI. Works with the tools you already pay for |
| **Sub-agents inside one coding tool** | Handy, but same vendor, often same model, and the tool decides what "done" means | Different workers, and "done" is decided by commands outside any model |
| **AI review bots on pull requests** | Good, but they run after the code is written and don't gate the agent's own claim | Runs before the PR. Use both |
| **Always the biggest model** | Slow and expensive for typo fixes | The agent picks the cheapest worker and the lowest effort that fits, and `bouncer cost` shows estimated spend |

---

## Your agent picks the model and the effort

You don't choose models. You say what you want. Your agent (Claude Code with the `bouncer` skill) runs `bouncer workers`, reads the menu, judges how hard the task is, and picks the cheapest worker and the lowest effort that can do it, with a one-line reason (`--why`). You only decide which workers are on the menu, in `bouncer.toml`. If the agent doesn't choose, the routes in the config decide.

```bash
bouncer workers                     # the menu an agent chooses from
bouncer run --label typo --worker claude-sonnet-5-5 --effort low \
  --why "one-line typo fix" --prompt-file brief.md
```

---

## How it decides

1. **Route.** Your agent picks the worker and effort (`--worker`, `--effort`, `--why`). If it doesn't, `bouncer.toml` maps `--type` and `--complexity` to a worker **and an effort**, and the first matching route wins.
2. **Run.** The worker gets your brief on stdin and prints a report. It's read-only unless you pass `--write`.
3. **Check.** Each numbered `DONE WHEN:` line that ends in `[cmd: ...]` is run by bouncer itself. Judgment calls need a `N. PASS: <evidence>` line from you.
4. **Review.** A *different* worker reads the task, the report and bouncer's check results. For `--write` tasks it also gets the actual patch: what changed since the run started, built by bouncer from git and capped at 20,000 characters (`max_patch_chars` under `[review]`), with a visible truncation marker if it is cut. Read-only tasks get no patch. A pre-existing uncommitted edit to a file the task touched again can appear in the patch. Untracked files that are not git-ignored (for example a stray `.env.local`) are included in the patch, so they are sent to the reviewer model: ignore secrets files in `.gitignore`. It must open with `VERDICT: PASS`.
5. **Blocked? It stays open.** A failed check or review leaves the task `blocked` and in `bouncer status --open`. Fix the work (re-run it with `bouncer run --force`, or edit it yourself), then run `bouncer verify` again.
6. **Three strikes, then a human.** After 3 failed rounds (`max_rounds` in `[review]`) the task becomes `needs-human`. bouncer stops looping. You look at it and run `bouncer reopen <label>` to give it another 3.
7. **Gate.** `bouncer approve <label> push` records human sign-off, but only for a task whose status is `done`. The approval stores the current HEAD and a hash of the working tree (`.bouncer/` excluded). `bouncer check-approval <label> push` fails if the task is no longer `done`, HEAD moved, or the tree changed since, and old unbound approvals must be re-approved. Install the optional pre-push hook with `bouncer hook install`, or call `check-approval` from your scripts or CI. See [Enforcing the gate](#enforcing-the-gate).

### Enforcing the gate

```bash
bouncer approve fix-login push      # refused unless fix-login is `done`; binds HEAD + working tree
bouncer check-approval fix-login push   # exit 0 only if still `done` and HEAD and the tree are unchanged
bouncer hook install --label fix-login  # writes .git/hooks/pre-push; refuses to overwrite a foreign hook without --force
```

- Typical order: verify, commit, then approve, then push. Approving before you commit binds the approval to the old HEAD, so the commit invalidates it and you approve again. Every later change to HEAD or the working tree needs a fresh approval too.
- The hook reads the label from `$BOUNCER_APPROVAL_LABEL`, or from the `--label` given at install time, or from `[gate] label` in `bouncer.toml`. With no label it blocks the push. It also blocks if `bouncer` is not on `PATH`. Re-running `hook install` is safe.
- The "working tree" hash covers modified and untracked files that git does not ignore, excluding `.bouncer/`. Ignored files are not covered.
- **Limits:** a local hook is a guardrail, not a security boundary. `git push --no-verify` skips it, and anyone with write access to your checkout can edit the hook or the task file. The reusable CI workflow below can run the same check where the author cannot skip it, but only if you supply the approval record (see [Use it in CI](#use-it-in-ci)). Approvals made by an older bouncer have no commit binding and fail until re-approved.

### Use it in CI

`.github/workflows/bouncer-gate.yml` is a reusable workflow. **Read the limit first:** `bouncer approve` writes its record to `.bouncer/`, which is gitignored and local to the approver's machine, so a fresh CI checkout has no record and `check-approval` alone would only say "no task". The workflow therefore needs you to supply the record with `record-command` (for example, a command that downloads it from a store you trust). The record is bound to a commit and tree, so it cannot be committed into the commit it approves, and the job must check out the approved commit (`ref`).

```yaml
# .github/workflows/gate.yml in your repo
on: pull_request
permissions:
  contents: read
jobs:
  gate:
    uses: salma71/bouncer/.github/workflows/bouncer-gate.yml@<full commit SHA of bouncer>
    with:
      label: my-task
      action: push                       # push, merge or deploy
      bouncer-ref: <full commit SHA of bouncer to install>   # a 40-character SHA; branches and tags are refused
      ref: ${{ github.event.pull_request.head.sha }}         # check out the approved commit, not the merge commit
      record-command: ./ci/fetch-approval.sh                 # you write this: put the record at .bouncer/tasks/my-task.json
      # extra-install: pip install -r requirements.txt       # optional
      # python-version: "3.12"                               # optional, default 3.12
```

- **What a pass proves:** a record exists for that label and action, the task was `done` when approved, and the record's HEAD and working-tree hash match the commit and clean tree CI checked out. The workflow only rewrites the record's `cwd` to the CI workspace.
- **What it does not prove:** who made the record, or that the review was any good. Anyone who can write the record can forge it, so keep its source access-controlled. It is not authentication and not a replacement for branch protection. The local pre-push hook is a separate, weaker guardrail: `git push --no-verify` skips it.
- It uses a read-only token, no secrets and no `pull_request_target`; third-party actions are pinned to commit SHAs and inputs reach the shell only as environment variables. `record-command` and `extra-install` run as shell commands in your job, so only pass commands you wrote. This repo's own CI calls the workflow twice (`gate-local`, `gate-pinned`) with a mock worker to show it runs; that proves the plumbing, not any real approval.
- The workflow installs bouncer from a pinned git commit (`bouncer-ref`), not from PyPI.

**Who is who?** Your agent picks the worker and the effort from the menu in `bouncer.toml`. The routes there are plain rules, not an AI, and are only the fallback. The workers and the reviewer are whatever commands you configure, for example Claude Sonnet as the cheap worker, GPT-6 Luna (run through Codex) as the reviewer. The reviewer is a different worker when you configure one; with only one worker it reviews its own change. **Where do the skills fit?** `bouncer-brief` helps your agent turn what you said into a checkable brief, `bouncer` lets Claude run the whole flow, `bouncer-review` asks a different worker to review a diff. **Where are you?** Saying what you want, approving the ship, and deciding when a task keeps failing.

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

---

## One-shot Opus advisor (optional)

**Keep your primary. Borrow a second opinion only when the checks show it's stuck.** Bouncer can ask Opus even when the primary is Codex or another vendor's worker. A normal pass never invokes the Bouncer advisor.

Set `enabled = true` in `[advisor]` in the Claude template, or add this to your existing `bouncer.toml`:

```toml
[advisor]
enabled = true
cmd = ["claude", "-p", "--model", "opus", "--tools", "", "--disallowedTools", "mcp__*", "--no-session-persistence"]
timeout_s = 120
```

`run` starts the primary without advice. During `verify`, Bouncer needs either two materially different implementations that reproduce the same check failure, or a specific reasoning blocker corroborated by the output of a check. It looks for positive assertion evidence. Another failed check alone, a failed reviewer verdict, missing access or configuration, and unclear requirements don't qualify. For a second implementation, `run --force` with the same label, brief, worker, effort and scope after checking the first attempt.

The advisor is a separate, read-only command: it sees bounded task, check, attempt and eligible diff excerpts. Bouncer records the reason and result before passing the reply as untrusted advice to the same primary, rechecking and requiring independent review. An interrupted or failed consultation still uses the slot. `bouncer status <label>` and `bouncer logs <label>` show what happened. See the [worker contract](https://github.com/salma71/bouncer/blob/main/docs/WRITING_WORKERS.md) for what evidence counts.

Try that path without model calls using the [offline advisor tests](https://github.com/salma71/bouncer/blob/main/tests/test_advisor.py), which exercise both a normal pass and a stall that consults once, fixes the work, and still needs the review.

Claude Code's [native `advisorModel` or `/advisor`](https://code.claude.com/docs/en/advisor) lets Claude choose when to consult; it isn't this gate. With the gate enabled, Bouncer turns off native advice in the CLI subprocesses it launches for implementation, advice and review. It does not change your outer agent session or prevent direct routing to an Opus worker. No particular cost or savings is guaranteed.

---

## A worker is just a command

Anything that reads a prompt on stdin and prints a report works.

```toml
[workers.claude-sonnet-5-5]          # name workers after the model
cmd       = ["claude", "-p", "--model", "claude-sonnet-5-5", "--permission-mode", "plan"]         # read-only
write_cmd = ["claude", "-p", "--model", "claude-sonnet-5-5", "--permission-mode", "acceptEdits"]  # only with --write

[workers.gpt-6-2-sol.effort_args]    # how bouncer asks this worker to think harder or lighter
low  = ["-c", 'model_reasoning_effort="low"']
high = ["-c", 'model_reasoning_effort="high"']

[[routes]]
match  = { type = "edit", complexity = "complex" }
worker = "gpt-6-2-sol"
effort = "high"         # the router picks the effort too

[review]
reviewer = "claude-sonnet-5-5-reviewer"   # must differ from the implementer. bouncer swaps it if they match.
max_rounds = 3          # failed reviews before a human must step in
```

Full guide: [docs/WRITING_WORKERS.md](https://github.com/salma71/bouncer/blob/main/docs/WRITING_WORKERS.md). Tested with Claude Code 2.1.332 and codex-cli 0.166.0.

---

## Use it from Claude Desktop, call the other models from the terminal

Use Claude Desktop's **Code** tab with a local project, or Claude Code in a terminal. Bouncer runs as a shell command; it doesn't install into regular Claude Desktop chat.

![Conceptual illustration of the Claude desktop app workflow: an agent invokes Bouncer in a terminal, worker and reviewer CLIs run, and approval is recorded separately from Git operations.](https://raw.githubusercontent.com/salma71/bouncer/main/docs/assets/desktop.gif)

<sub>**Note on illustration:** This is a conceptual graphic of the original setup, not a screen recording. It shows the historical native-advisor reviewer, not the current default reviewer or the optional gate, and it was recorded before the enforced gate, so its `bouncer approve` step is the old behaviour. While the graphic depicts push waiting for approval, Bouncer does not intercept Git by itself. An approval check before `git push` comes from the optional pre-push hook (`git push --no-verify` bypasses it) or from your scripts or CI invoking `bouncer check-approval`.</sub>

Follow the [macOS installation and Desktop guide](https://github.com/salma71/bouncer/blob/main/docs/CLAUDE_DESKTOP_MACOS.md) for the offline demo, Claude CLI authentication, skill and config paths, the Code tab walkthrough, and troubleshooting.

Other models are one more entry in `bouncer.toml`, because a worker is just a command that reads a prompt on stdin. Claude and the Codex CLI (GPT-6.2 Sol) are the two we have tested. Antigravity, Gemini CLI, Cursor's agent or a local model follow the same pattern: find that tool's non-interactive command, add a `[workers.<model-name>]` block, run `bouncer doctor`. Those four are untested here, so check each tool's own docs for its flags. Your agent never needs their credentials in a skill, because each CLI keeps its own login.

---

## Skills for Claude Code

Three small skills teach Claude how to use bouncer. Each is short, so they cost almost nothing to load.

| Skill | What it does |
|---|---|
| [`bouncer`](https://github.com/salma71/bouncer/blob/main/skills/bouncer/SKILL.md) | Dispatch a task, verify it, respect the approval gate, report the outcome |
| [`bouncer-brief`](https://github.com/salma71/bouncer/blob/main/skills/bouncer-brief/SKILL.md) | Write a brief with checkable `DONE WHEN:` criteria and `[cmd:]` checks |
| [`bouncer-review`](https://github.com/salma71/bouncer/blob/main/skills/bouncer-review/SKILL.md) | Get an independent, read-only review of a diff or PR from a worker that didn't write it |

```bash
mkdir -p ~/.claude/skills && cp -R skills/bouncer* ~/.claude/skills/
```

---

## Logs: see what really happened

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

---

## Give every worker the same skill

A skill is a markdown file, so bouncer can hand it to any worker through the prompt. No per-agent setup: Claude Sonnet 5.5 and GPT-6.2 Sol get the same instructions.

```toml
[skills.tasklift]
path = "skills/tasklift.md"
description = "turn a ticket link into a scoped task"
requires = "Asana connector"        # shown in `bouncer skills`

[workers.claude-sonnet]
skills = ["tasklift"]                # always on for this worker
```

```bash
bouncer skills                                  # the menu your agent chooses from
bouncer run --label t1 --skill tasklift --prompt-file brief.md
```

Rules: only skills **you** registered can be attached, so an agent picks from your menu and can't point a worker at a random file. Each skill is capped at 20,000 characters, the front matter is dropped, and the text goes before the task without touching your `DONE WHEN:` criteria. The reviewer doesn't get it. What it can't do: give a worker tools it doesn't have. A skill that needs the Asana connector only works on a worker that has the connector, and `requires` says so.

---

## Honest limits

- **Not a framework or an agent.** No daemon, database or server. State is JSON files in `.bouncer/`. It is a CLI and skills.
- **One AI means self-review.** With a single worker the review is weaker, and bouncer labels it. Checks and the human gate still apply.
- **Not a sandbox.** Read-only relies on each worker's own flags. Read [SECURITY.md](https://github.com/salma71/bouncer/blob/main/SECURITY.md) before you point it at anything important. Treat `[cmd: ...]` checks as trusted input.
- **The approval gate is a guardrail, not a security boundary.** `bouncer approve` needs a `done` task and binds the approval to the commit and working tree, and `bouncer check-approval` fails if either changed. The optional pre-push hook runs that check, but anyone can skip it with `git push --no-verify`, edit or delete `.git/hooks/pre-push` or `.bouncer/tasks/<label>.json`, or push from a machine without the hook. It does not cover ignored files, and `done` is not re-verified against a later commit. For a real boundary, use server-side branch protection; the [CI workflow](#use-it-in-ci) adds a consistency check but only if you supply the approval record, and a record can be forged by anyone who can write it.
- **Costs are estimates** calculated from character counts and the `cost_per_1k_chars` rate in `bouncer.toml`. They are model-routing character-based estimates, not actual billing or invoices.
- **Early.** Tested on small tasks with real Claude Code and Codex CLI workers. `--allow-path` guards which files a task may change, but multi-file `--write` runs with real workers are untested; the tests use mock workers.
- **A small case study** of two real tasks, with no controls, is in [docs/CASE_STUDY.md](https://github.com/salma71/bouncer/blob/main/docs/CASE_STUDY.md).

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

## Roadmap

**Before the first public release**
- [ ] Test `--write` with `--allow-path` on bigger, multi-file tasks with real workers (only mock workers are tested so far), and add a worker preset for each CLI that passes
- [ ] Record a real-worker demo and publish a measured cost comparison (with the method)
- [ ] A real-model reviewer benchmark (the current `bench/` uses a mock reviewer and measures mechanics only)

**Next features (good first issues)**
- [ ] Worker presets for Gemini CLI, Cursor and Aider
- [ ] GitHub Issues as the task source and report sink
- [ ] `bouncer run --parallel` with git worktrees
- [ ] `bouncer report`: a Markdown summary for a PR
- [ ] Real token counts for workers that report them
- [ ] Retry and resume for failed or blocked tasks (`bouncer resume <label>`)
- [ ] Wrapped multi-line criteria in `DONE WHEN:` (today each criterion must fit on one line)
- [ ] Reviewer hardening: treat report text as untrusted input, and support a second reviewer for high-risk tasks
- [ ] Clean up Claude plan-mode files in `~/.claude/plans`, or document a flag that avoids them
- [ ] CI matrix: Windows and macOS
- [x] Publish to PyPI with trusted publishing

---

## Contributing

PRs welcome. See [CONTRIBUTING.md](https://github.com/salma71/bouncer/blob/main/CONTRIBUTING.md). Run `pytest`, and please keep the core dependency-free.
To regenerate the animated visuals: `python3 docs/assets/build_assets.py`.

## License

[Apache License 2.0](https://github.com/salma71/bouncer/blob/main/LICENSE). Copyright 2026 Salma Elmasry. Forks and derivative works must keep the [NOTICE](https://github.com/salma71/bouncer/blob/main/NOTICE) file and the license text, and may not use the name "bouncer" as their own branding.
