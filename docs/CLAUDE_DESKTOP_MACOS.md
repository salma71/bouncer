# Use Bouncer from Claude Desktop on macOS

Bouncer is a local CLI with Claude Code skills. Use the **Code** tab in the Claude Desktop app with a **local** project, or use Claude Code in macOS Terminal. The Code tab has an integrated terminal and can run local shell commands subject to its permission settings. These instructions don't install Bouncer into regular Claude chat or Cowork, and don't apply to cloud Code sessions.

## 1. Install Bouncer and try it offline

You need Git and Python 3.11 or newer. The example uses Python 3.12 (`brew install python@3.12` if you use Homebrew). You don't need Claude, Codex, an account, or an API key to run the offline demo. Installing from source may need network access for the Python build tooling; the demo itself makes no model calls.

In macOS Terminal:

```bash
mkdir -p "$HOME/src"
cd "$HOME/src"
git clone https://github.com/salma71/bouncer.git
cd bouncer
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
env -u BOUNCER_CONFIG -u BOUNCER_HOME -u BOUNCER ./examples/demo/run.sh
```

Use your existing checkout instead of cloning if it's already on disk; these commands assume the checkout includes the advisor feature. The demo shows a passing task and a second task blocked by its reviewer. The advisor option is off in this demo. You can also exercise the advisor path with the credential-free mocks in `tests/test_advisor.py`.

```bash
python -m pip install pytest
python -m pytest -q tests/test_advisor.py
```

## 2. Install and sign in to the Claude surfaces you use

1. Install [Claude Desktop](https://code.claude.com/docs/en/desktop-quickstart) for macOS, launch Claude from Applications, sign in, and make sure you can open **Code**. The app includes Claude Code for its own UI.
2. If a Bouncer worker, reviewer or advisor command starts with `claude`, install the separate [Claude Code CLI](https://code.claude.com/docs/en/setup). Bouncer launches a shell executable; it doesn't drive the Desktop app or automatically borrow its session.

   ```bash
   brew install --cask claude-code
   command -v claude
   claude --version
   claude auth login
   claude auth status --text
   ```

   Use `claude auth login --console` if you intend to use Anthropic Console API billing. Check your account's access to Claude Code and the configured models before running a real task. For another primary such as Codex, install and sign in to that CLI separately using its vendor's instructions. `bouncer doctor` checks executables, not accounts, model access, or billing.

## 3. Install the skills and configure the project

Copy the included skills to Claude Code's user scope:

```bash
cd "$HOME/src/bouncer"
mkdir -p "$HOME/.claude/skills"
cp -R skills/bouncer skills/bouncer-brief skills/bouncer-review "$HOME/.claude/skills/"
```

The entry points are `~/.claude/skills/bouncer/SKILL.md`, `~/.claude/skills/bouncer-brief/SKILL.md`, and `~/.claude/skills/bouncer-review/SKILL.md`. If you want them for only one project, use `<project>/.claude/skills/` instead. See [Claude Code skill discovery](https://code.claude.com/docs/en/skills). These are the dispatcher skills; the separately configured `[skills.*]` entries in `bouncer.toml` control what task instructions Bouncer forwards to workers.

Go to the Git repo you want the worker to edit. `bouncer.toml` belongs there, not in Claude's settings:

```bash
cd /absolute/path/to/your/project
"$HOME/src/bouncer/.venv/bin/bouncer" init --template claude
"$HOME/src/bouncer/.venv/bin/bouncer" workers
"$HOME/src/bouncer/.venv/bin/bouncer" doctor
```

If `bouncer.toml` already exists, edit it in place. Don't use `init --force` just to add the advisor. `init --template mock` is an alternative for offline CLI use. Review the model names and commands in the generated config against your own account. Set `[default] worker` (and `effort`, if supported) and adjust or remove `[[routes]]` that would override it. Keep `[review] reviewer` on a different worker. For example, when `codex` is installed and detected, you can set `worker = "gpt-6-2-sol"` in `[default]`, retain the separate Sonnet reviewer, and let Claude provide the occasional Opus consultation. Set `require_independent = true` under `[review]` if self-review is never acceptable.

To opt in, set `enabled = true` in the generated `[advisor]` block, or add this block once to an existing file:

```toml
[advisor]
enabled = true
cmd = ["claude", "-p", "--model", "opus", "--tools", "", "--disallowedTools", "mcp__*", "--no-session-persistence"]
timeout_s = 120
```

This uses the Claude Code CLI's [documented model alias and tool flags](https://code.claude.com/docs/en/cli-reference). An existing Claude reviewer may have `--settings` with `{"advisorModel":"opus"}`; remove that setting if you don't want native advice outside this workflow. With `[advisor]` enabled, Bouncer sets `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1` on its subprocesses it uses for implementation, advice and review. This doesn't affect the outer Desktop/Claude Code session or a wrapper that overrides the setting. Claude's own [`/advisor` and `advisorModel`](https://code.claude.com/docs/en/advisor) are model-driven, not Bouncer's gate. Don't enable them on the outer session if you want to avoid native advisor calls there. Also avoid routing normal work or review directly to Opus if you want no Opus usage on success.

## 4. Use it inside Desktop

1. Open Claude Desktop → **Code** → start a new session. Select **Local** and open the project folder containing `bouncer.toml`. If you select Desktop's **Worktree** option, make sure that checkout also has your config and any project-local skills.
2. Open the **Terminal** pane (or press **Ctrl+`**). Check `pwd`, `command -v claude` if configured, and `"$HOME/src/bouncer/.venv/bin/bouncer" doctor`. The venv you activated in macOS Terminal need not be active here. If `bouncer` isn't on PATH, give Claude that full path to use for all Bouncer calls.
3. Type `/bouncer` in the Code session and give it a small, well-defined task. Include the intended file scope and a trusted, repeatable check. For example: “Use `/Users/<you>/src/bouncer/.venv/bin/bouncer`. Delegate this fix to the configured default worker, run the focused unit test, and report Bouncer's verdict. Don't push.” Allow local commands only as appropriate for your permissions. `--write` is needed for edits and requires a Git repo.

You can run `bouncer run` and `bouncer verify` yourself in the Terminal pane with the same project and config. Desktop and real worker sessions can use paid usage even when Bouncer never calls Opus.

## What you'll see on a stall

- `bouncer run` starts the routed primary without Bouncer advice. `bouncer verify` runs the trusted checks. Passing checks go straight to the configured reviewer.
- If all failing criteria show recognizable local assertion failures, Bouncer looks for a worker-reported reasoning blocker whose exact evidence matches a failed check, or two verified implementations with different reported approaches and distinct, non-whitespace tracked changes that reproduce the same check failure. For that second path, run `verify` on attempt one, then `run --force` with the same label, brief, checkout, worker, effort and skills and a concrete alternative, then `verify` again. Rerunning `verify` alone isn't a second implementation. Missing access/configuration, unclear requirements, unknown failures, reviewer rejection and missing manual evidence aren't reasons to call Opus.
- On a qualifying stall, `verify` prints the consultation and records it. The advisor receives a bounded brief/failure/attempt excerpt and, if the pre-attempt tracked tree was clean, the current tracked diff excerpt. Always check that the task and its diff can be sent to the configured provider. The advisor is not given the project as its working directory. Bouncer doesn't execute the reply: it passes it to the original worker as untrusted advice, then runs the checks again and requires independent review. An advisor suggestion is not a verdict or a ship approval.
- There is at most one advisor subprocess per label in the same `BOUNCER_HOME`, even after `--force` or `reopen`. A timeout, provider failure or interruption after reservation consumes the slot. This does not control retries inside the provider CLI. Inspect `bouncer status <label>` and `bouncer logs <label>`; after interruption, retry the normal work manually and use any saved suggestion as reference. The advisor is never replayed automatically. Avoid running multiple commands against the same task label at the same time.

## Troubleshooting

- **No Code tab, or `/bouncer` isn't listed:** Check you signed in to the correct account, use a local **Code** session, verify the `SKILL.md` paths above, and open a new session after installing. See [Desktop setup](https://code.claude.com/docs/en/desktop-quickstart).
- **`bouncer` or `claude` not found:** Use the absolute Bouncer path. Run `command -v claude` from a shell where it works and use that absolute executable path in the `cmd` and `write_cmd` arrays if the app's shell cannot find it. Never paste credentials into TOML, skills or task briefs.
- **Config or task not found:** Run from the project directory (check `pwd`). `--config /absolute/path/to/bouncer.toml` goes before the subcommand. `BOUNCER_HOME` selects the state directory; `run`, `verify` and `status` must be using the same one.
- **Permission denied, model unavailable, or unexpected billing:** Check the app's command permissions, `claude auth status --text`, the selected CLI account, model access and any native advisor settings. Fix missing access instead of asking the advisor to work around it. `bouncer cost` is an estimate based on your config, not a provider bill.
- **Checks blocked but no advisor:** Confirm `[advisor] enabled = true`, inspect `bouncer status <label>` and read `bouncer logs <label> --errors`. Missing or ambiguous evidence deliberately fails closed; ordinary fix/retry/review rounds still work.
