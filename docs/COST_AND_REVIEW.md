# Cost and the review prompt

Moved from the README. The text is unchanged. Costs are character-based estimates, not a bill (see [Honest limits](https://github.com/salma71/bouncer#honest-limits)).

## Budget first, always

The cheapest setup that still gets a real second look is the default.

- **Sonnet does the work, at low effort.** Your agent raises the effort or the worker only when the task needs it, and says why (`--why`).
- **Keep the strong model off the routine path.** Route directly to one for well-specified, complex work, or opt in to a separate one-shot consultation on a verified stall.
- **The reviewer still has the last word.** It's a separate session, and it only runs after the checks pass.
- **Your checks run first, and they are free.** The reviewer only runs after every `[cmd:]` check passes, so you never pay a model to review work that fails `pytest`.
- **A hard stop.** Three failed rounds and a human decides, so a stuck task can't burn money in a loop.
- **You can see the spend.** `bouncer cost` shows runs, time and estimated cost per worker (character-based estimates).

### Keep the review prompt small

`bouncer cost` ends with a "review prompt breakdown": how many characters of the reviewer's prompt were instructions, the brief, check output, the diff and the worker's report. It is measured, not guessed. The review cost estimate is `cost_per_1k_chars` x (prompt + reply), so the biggest part is where savings are. Three knobs under `[review]`, all optional:

```toml
[review]
max_diff_chars = 20000            # default 20000 (older name: max_patch_chars)
on_truncation = "fail"            # "fail" (default) or "warn"
exclude_paths = ["*.lock", "package-lock.json", "dist/*"]   # default: none
max_check_output_chars = 2000     # per check line in the prompt; keeps the end. default 2000
```

- Excluded paths are named in the prompt ("left out of this diff"), so the reviewer knows it is not seeing everything. Nothing is excluded unless you list it.
- If the diff would be cut at `max_diff_chars`, `bouncer verify` refuses to review it by default (`on_truncation = "fail"`): the task stays `awaiting-verification`, no review round is used and the reviewer is not called, because a PASS would only cover the part it saw. Raise the cap, leave generated files out with `exclude_paths`, or split the task. `on_truncation = "warn"` restores the old behavior: review the cut diff, flag it in the prompt and the log, and print a warning.
- A cheaper reviewer is the other lever (point `[review] reviewer` at a smaller model). Haiku as the reviewer is untested here, so check it on your own tasks before trusting it.

The default Sonnet reviewer is independent in session and context, not in training. Add another vendor's worker and set it as the reviewer if you want that separation too.

### Working in a dirty repo

Unrelated uncommitted and untracked files are fine. `bouncer run` snapshots them first, so `--allow-path` blames the worker only for what changed after that, and the reviewer's diff holds only files that changed since the run started. One caveat: if the worker edits a file that was already dirty, that file's whole diff against HEAD is shown, including your earlier edits. A review loop that requires a clean tree is a separate tool and out of scope here.
