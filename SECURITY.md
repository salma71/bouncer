# Security notes

bouncer runs commands you configure. Treat `bouncer.toml` and briefs like code.

- **`[cmd: ...]` checks run on your machine.** They execute whatever the brief says, without a shell (`shlex` split). Only run briefs from sources you trust. Never paste in a brief from an issue or email you haven't read.
- **Read-only is only as strong as the worker's flags.** bouncer picks `cmd` or `write_cmd`; the worker's own sandbox does the enforcing. Check each worker's read-only mode yourself.
- **Claude plan mode writes a plan file** to `~/.claude/plans`, outside your project, even though it won't edit project files. Tested on Claude Code 2.1.332. Codex `--sandbox read-only` wrote nothing (codex-cli 0.166.0).
- **The optional advisor gets a subset of your task data.** Only opt in if its provider may receive the task brief, qualifying check and attempt evidence, and tracked diff excerpt. The default advisor command disables Claude's tools and runs in a temporary directory, which on its own is not a sandbox. Custom commands remain trusted configuration. Bouncer treats the reply as untrusted advice and doesn't run commands from it or use it as approval. Keep the final checks and independent reviewer.
- **Write mode tested with real workers** (Claude Code 2.1.332 `acceptEdits`, codex-cli 0.166.0 `workspace-write`) on a scratch git repo: each fixed a one-line bug, changed only the intended file, and `git diff` showed exactly the change. `acceptEdits` does not let Claude run commands, so `[cmd: ...]` checks are run by bouncer, not by the worker.
- **Approvals are a record, not a lock.** `bouncer approve` writes a human OK to the task file and `bouncer check-approval` reads it. Your scripts and agents must call it before pushing. bouncer can't stop a process that skips it.
- **`--write` needs a git repo**, so changes can be reviewed and undone. Task labels are restricted to `[A-Za-z0-9._-]` so they can't escape `.bouncer/`.
- **Reports may contain secrets** the agent saw. `.bouncer/` is gitignored by default. Keep it that way.
- **Cost figures are estimates** from your own `cost_per_1k_chars`.

Report a vulnerability by opening a private security advisory on the repository.
