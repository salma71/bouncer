# Worker setup

Moved from the README. The text is unchanged. For the full field list and the reviewer contract, see [WRITING_WORKERS.md](WRITING_WORKERS.md).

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

Full guide: [WRITING_WORKERS.md](WRITING_WORKERS.md). Tested with Claude Code 2.1.332 and codex-cli 0.166.0.

## Other models

Other models are one more entry in `bouncer.toml`, because a worker is just a command that reads a prompt on stdin. Claude and the Codex CLI (GPT-6.2 Sol) are the two we have tested. Antigravity, Gemini CLI, Cursor's agent or a local model follow the same pattern: find that tool's non-interactive command, add a `[workers.<model-name>]` block, run `bouncer doctor`. Those four are untested here, so check each tool's own docs for its flags. Your agent never needs their credentials in a skill, because each CLI keeps its own login.
