---
name: bouncer-brief
description: Write a short, checkable brief for bouncer, with numbered DONE WHEN criteria and runnable [cmd:] checks. Use before delegating any task to a worker.
---

# bouncer-brief

A worker can only be held to what the brief says. Write the brief so bouncer can check it.

## Shape
```text
<one line: the outcome you want>
Scope: <files or folders the worker may touch, and what it must leave alone>
Context: <links or paths to read first. Do not paste large files.>

DONE WHEN:
1. <observable result> [cmd: <command that exits 0 when true>]
2. <observable result> [cmd: ...]
3. <a judgment call, no cmd. You will supply "3. PASS: <evidence>" later>
```

## Rules
- One criterion per line. Wrapped lines end the list.
- Prefer a `[cmd: ...]` check. It runs without a shell, so no pipes or `&&`. Put compound checks in a script and call that.
- Every criterion must be observable: "pytest passes", "file X exists", "no change outside src/". Not "code is clean".
- Name what must NOT change (`[cmd: git diff --quiet -- tests/]`).
- Ask for the report format: outcome first, evidence per criterion, gaps, at most 200 words.
- `[cmd: ...]` runs on the user's machine. Only write commands you would run yourself.

## Then
Save the brief to a file and run `bouncer run --label <slug> --prompt-file brief.md`.
See the `bouncer` skill for dispatch and verify.
