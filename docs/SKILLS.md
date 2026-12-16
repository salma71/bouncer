# Skills

Moved from the README. The text is unchanged.

## Skills for Claude Code

Three small skills teach Claude how to use bouncer. Each is short, so they cost almost nothing to load.

| Skill | What it does |
|---|---|
| [`bouncer`](../skills/bouncer/SKILL.md) | Dispatch a task, verify it, respect the approval gate, report the outcome |
| [`bouncer-brief`](../skills/bouncer-brief/SKILL.md) | Write a brief with checkable `DONE WHEN:` criteria and `[cmd:]` checks |
| [`bouncer-review`](../skills/bouncer-review/SKILL.md) | Get an independent, read-only review of a diff or PR from a worker that didn't write it |

```bash
mkdir -p ~/.claude/skills && cp -R skills/bouncer* ~/.claude/skills/
```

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
