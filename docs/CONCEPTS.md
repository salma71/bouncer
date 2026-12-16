# Concepts

Moved from the README. The text is unchanged. Start at the [README](https://github.com/salma71/bouncer#readme).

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

**Who is who?** Your agent picks the worker and the effort from the menu in `bouncer.toml`. The routes there are plain rules, not an AI, and are only the fallback. The workers and the reviewer are whatever commands you configure, for example Claude Sonnet as the cheap worker, GPT-6 Luna (run through Codex) as the reviewer. The reviewer is a different worker when you configure one; with only one worker it reviews its own change. **Where do the skills fit?** `bouncer-brief` helps your agent turn what you said into a checkable brief, `bouncer` lets Claude run the whole flow, `bouncer-review` asks a different worker to review a diff. **Where are you?** Saying what you want, approving the ship, and deciding when a task keeps failing.

---

## Your agent picks the model and the effort

You don't choose models. You say what you want. Your agent (Claude Code with the `bouncer` skill) runs `bouncer workers`, reads the menu, judges how hard the task is, and picks the cheapest worker and the lowest effort that can do it, with a one-line reason (`--why`). You only decide which workers are on the menu, in `bouncer.toml`. If the agent doesn't choose, the routes in the config decide.

```bash
bouncer workers                     # the menu an agent chooses from
bouncer run --label typo --worker claude-sonnet-5-5 --effort low \
  --why "one-line typo fix" --prompt-file brief.md
```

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
