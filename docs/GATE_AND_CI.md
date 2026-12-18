# The approval gate and CI

Moved from the README. The text is unchanged. The gate is a guardrail, not a security boundary.

## Enforcing the gate

```bash
bouncer approve fix-login push      # refused unless fix-login is `done`; binds HEAD + working tree
bouncer check-approval fix-login push   # exit 0 only if still `done` and HEAD and the tree are unchanged
bouncer hook install --label fix-login  # writes .git/hooks/pre-push; refuses to overwrite a foreign hook without --force
```

- Typical order: verify, commit, then approve, then push. Approving before you commit binds the approval to the old HEAD, so the commit invalidates it and you approve again. Every later change to HEAD or the working tree needs a fresh approval too.
- The hook reads the label from `$BOUNCER_APPROVAL_LABEL`, or from the `--label` given at install time, or from `[gate] label` in `bouncer.toml`. With no label it blocks the push. It also blocks if `bouncer` is not on `PATH`. Re-running `hook install` is safe.
- The "working tree" hash covers modified and untracked files that git does not ignore, excluding `.bouncer/`. Ignored files are not covered.
- **Limits:** a local hook is a guardrail, not a security boundary. `git push --no-verify` skips it, and anyone with write access to your checkout can edit the hook or the task file. The reusable CI workflow below can run the same check where the author cannot skip it, but only if you supply the approval record (see [Use it in CI](#use-it-in-ci)). Approvals made by an older bouncer have no commit binding and fail until re-approved.

## Use it in CI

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
