# One-shot Opus advisor (optional)

Moved from the README. The text is unchanged. It is off by default.

**Keep your primary. Borrow a second opinion only when the checks show it's stuck.** Bouncer can ask Opus even when the primary is Codex or another vendor's worker. A normal pass never invokes the Bouncer advisor.

Set `enabled = true` in `[advisor]` in the Claude template, or add this to your existing `bouncer.toml`:

```toml
[advisor]
enabled = true
cmd = ["claude", "-p", "--model", "opus", "--tools", "", "--disallowedTools", "mcp__*", "--no-session-persistence"]
timeout_s = 120
```

`run` starts the primary without advice. During `verify`, Bouncer needs either two materially different implementations that reproduce the same check failure, or a specific reasoning blocker corroborated by the output of a check. It looks for positive assertion evidence. Another failed check alone, a failed reviewer verdict, missing access or configuration, and unclear requirements don't qualify. For a second implementation, `run --force` with the same label, brief, worker, effort and scope after checking the first attempt.

The advisor is a separate, read-only command: it sees bounded task, check, attempt and eligible diff excerpts. Bouncer records the reason and result before passing the reply as untrusted advice to the same primary, rechecking and requiring independent review. An interrupted or failed consultation still uses the slot. `bouncer status <label>` and `bouncer logs <label>` show what happened. See the [worker contract](WRITING_WORKERS.md) for what evidence counts.

Try that path without model calls using the [offline advisor tests](../tests/test_advisor.py), which exercise both a normal pass and a stall that consults once, fixes the work, and still needs the review.

Claude Code's [native `advisorModel` or `/advisor`](https://code.claude.com/docs/en/advisor) lets Claude choose when to consult; it isn't this gate. With the gate enabled, Bouncer turns off native advice in the CLI subprocesses it launches for implementation, advice and review. It does not change your outer agent session or prevent direct routing to an Opus worker. No particular cost or savings is guaranteed.
