---
name: bouncer-review
description: Get an independent read-only review of a diff, branch or PR using bouncer, with a worker that did not write the change. Use when asked to review changes.
---

# bouncer-review

Review with a worker that did not write the change. Reviews are read-only.

## Steps
1. Find the change: `git diff <base>...HEAD --stat`. For a PR, `gh pr diff <n>`.
2. Write a brief (see `bouncer-brief`). Put the diff command in the brief so the reviewer reads it itself. Do not paste the diff.

```text
Review the change from `git diff main...HEAD`. Report only real defects: wrong behavior, missing tests,
security problems. Skip style nits.

DONE WHEN:
1. every changed file was read
2. each finding cites file:line and a concrete failing case
3. the report ends with "No blocking findings" or a list of blockers
```

3. Run it with a worker different from the author's:
```bash
bouncer run --label review-<slug> --type review --worker <other-worker> --prompt-file review.md
bouncer status review-<slug>
```
4. Read the report. Verify each cited `file:line` yourself before repeating it to the user. Reviewers can be wrong.
5. Report findings first, worst first. Say what you did not check.

## Do not
- Review your own change with the worker that wrote it.
- Post comments, approve or merge. Those need the user's explicit OK. Do not run `bouncer approve` for a review task.
