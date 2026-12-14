# Writing a worker

A worker is a command in `bouncer.toml`. bouncer runs it, writes the brief to its **stdin**, and treats **stdout** as the report.

| Field | Required | Meaning |
|---|---|---|
| `cmd` | yes | Read-only invocation. Used for every run without `--write`, and for all reviews. |
| `write_cmd` | no | Invocation that may edit files. Used only with `--write`. If absent, `--write` is refused. |
| `cost_per_1k_chars` | no | Your USD estimate, multiplied by prompt plus report size. |
| `timeout_s` | no | Seconds before the run is killed. Default 900. |

Exit code 0 means the report is ready to verify. Anything else marks the task `failed`.

## Reviewer contract

A reviewer is an ordinary worker. Its prompt starts with `You are an independent reviewer`. It must reply with `VERDICT: PASS` or `VERDICT: FAIL` on the **first line**, then numbered evidence. Anything else counts as a fail, so an agent that rambles can't wave work through.

## Optional advisor evidence

When `[advisor] enabled = true`, Bouncer asks the primary for an optional diagnostic line at the end of its normal stdout report. A worker that doesn't recognize it still works; it just won't trigger the advisor. Use exactly one line, for example:

```text
BOUNCER_DIAGNOSTIC: {"kind":"attempt","approach":"Normalize each operand before addition"}
BOUNCER_DIAGNOSTIC: {"kind":"reasoning-blocker","approach":"Caller and callee apply incompatible rounding invariants","criterion":1,"evidence":"AssertionError: expected 4 after combining the terms, got 3"}
BOUNCER_DIAGNOSTIC: {"kind":"external"}
```

These are alternatives, not three lines to emit together. A diagnostic is not evidence by itself. Bouncer requires exit code `1` and a recognizable assertion line (`AssertionError`, pytest's `E ... assert`, or `BOUNCER_LOGIC_FAILURE:` from a trusted local check). Use that custom marker only for a product-logic mismatch, with a specific, stable message. Missing manual evidence, nonzero worker exit, or a failing check that doesn't meet the assertion contract blocks escalation. Recognized operational errors (including authentication, missing dependencies and permissions) and clarification requests suppress advice even if accompanied by an assertion.

A reasoning blocker must quote at least 12 consecutive characters from the trusted assertion for its named criterion. For the two-attempt path, verify the first implementation, then use `run --force` with the same label, brief, primary command, effort, selected skills, and directory. Bouncer needs different reported approaches, distinct non-whitespace changes to tracked content on both attempts, and identical observed assertion failure signatures. This is a conservative proxy for distinct approaches, not a proof of semantic differences. Untracked/binary-only edits, changing only whitespace or the report, and reviewer-only failures don't count. When the evidence isn't strong enough, the existing blocked/needs-human workflow applies.

The `[advisor]` command uses the same stdin/stdout process contract but isn't a worker or reviewer candidate. The supplied Claude command disables built-in and MCP tools. A custom command must enforce read-only behavior itself; a temporary working directory is not a sandbox. No environment dump, registered skill, raw report, untracked content, or unrelated worktree diff is forwarded. The advisor receives bounded excerpts of the brief and qualifying check/attempt evidence, plus a bounded tracked diff when attribution to the attempts can be established from a clean baseline. Advice is saved and passed as data, never executed by Bouncer. The primary still needs its usual write permission, the checks still run, and the independent reviewer still decides the verdict.

## Example: wrap any CLI

```bash
#!/usr/bin/env bash
# my_worker.sh: read the brief on stdin, print a report
brief="$(cat)"
my-agent --prompt "$brief" --read-only
```

```toml
[workers.mine]
cmd = ["./my_worker.sh"]
```

## Checklist

- Read-only really is read-only. Test it.
- Exit non-zero on failure.
- Print a report, not a transcript. Short reports keep review cheap.
