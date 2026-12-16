# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]
- [2026-12-16] - [Docs] - Shortened README.md (about 650 lines and 7,550 words down to about 380 and 4,100). Reference material moved, not deleted, into `docs/`: `CONCEPTS.md` (the idea table, the team analogy, why skills, the approaches comparison), `COST_AND_REVIEW.md`, `HOW_IT_WORKS.md`, `GATE_AND_CI.md`, `ADVISOR.md`, `WORKER_SETUP.md`, `SKILLS.md`, `LOGS_AND_REPORT.md` and `ROADMAP.md`. The README keeps every image, badge and the mermaid diagram, the clone-free quickstart, the paid-models warning, the Honest limits, and the benchmark tables with their limits, all with unchanged wording. Install troubleshooting stays in the README. The recorded proof output is in a collapsed `<details>` block. Anchors are updated, and the gate and CI links now point to `docs/GATE_AND_CI.md`.

## [0.1.2] - 2026-12-16
- [2026-12-16] - [Chore] - Release 0.1.2: the first-run fixes, and the landing page shows v0.1.2.
- [2026-12-16] - [Fix] - First-run problems found testing 0.1.1 from PyPI. The mock config writes `{python}`, resolved on each run, so it survives a cleared uvx cache. `run` prints why a worker failed. `init` suggests a command that `verify` can check, and the missing-`DONE WHEN:` error shows an example. `verify` labels a mock reviewer as not a real review. The README leads with a clone-free PyPI quickstart and says real workers cost money.
- [2026-12-16] - [Docs] - README badges for the latest PyPI version and the alpha status.
- [2026-12-16] - [Docs] - Landing page and CONTRIBUTING.md say `bouncer-ai` is published on PyPI; the landing page installs with `pipx install bouncer-ai` and shows v0.1.1.

## [0.1.1] - 2026-12-16
- [2026-12-16] - [Chore] - First PyPI release, as `bouncer-ai`. Version 0.1.1; README install text no longer says the package is unpublished, and README image and doc links are absolute so they work on PyPI. The README link tests now check those URLs against files in the repo.
- [2026-12-16] - [Feat] - `bouncer judge <label> --reviewer-was right|wrong|unsure [--category] [--note]` records ground truth in the task record without touching status or the approval gate; `bouncer report [--json]` (offline, read-only) prints N, unjudged count, checks passed, reviewer PASS/FAIL, reviewer-right rate (n/a with nothing judged), false alarms, misses, per-category counts and estimated worker vs review cost. The reviewer's verdict is now stored in `verification.verdict`.
- [2026-12-16] - [Feat] - The reviewer prompt size is logged per part (instructions, brief, checks, diff, report) in the task record, the task log and the metrics, and shown by `bouncer cost`. New optional `[review]` knobs: `max_diff_chars` (alias of `max_patch_chars`), `exclude_paths` (default none, left-out files are named in the prompt) and `max_check_output_chars` (default 2000, keeps the tail with a marker). A truncated diff is flagged in the prompt and `verify` prints a warning. Defaults are unchanged.
- [2026-12-16] - [Docs] - README: "Keep the review prompt small" (Haiku as reviewer is untested), judge/report, and "Working in a dirty repo". Tests cover a repo with unrelated uncommitted and untracked files.
### Fixed
- [2026-12-14] - [Fix] - `--allow-path` now catches deleting a tracked file that was clean at run start (`scope_result` compared hashes only, and a deleted file's hash equals an absent one; it now also compares presence, as `task_patch` does). Bench task `t10-scope-deleted-file` is a normal passing row (its `XFAIL` marker is removed) and two regression tests were added.
### Added
- [2026-12-15] - [Docs] - Landing page and README report the hard-tier runs (planted n=20; live with Sonnet and Haiku workers, 0 flawed changes out of 20 each), with a results sub-navigation, a Benchmarks nav link and an explicit "what this does not show" section.
- [2026-12-15] - [Feat] - `bench/real` report gets an escalation view (Markdown and JSON): per `extra:` arm versus the `self` arm, the planted-flaw tasks self missed and the extra arm caught, extra false alarms and extra estimated cost, computed only from real rows over tasks both arms reviewed. It states that the harness sees only final verdicts, so it measures the arm, not an automatic escalation. Dry-run and unit tests with mock reviewers.
- [2026-12-15] - [Feat] - `bench/real` gets a hard tier and extra reviewer arms. 10 new scenarios (20 tasks) whose flaws a quick read misses: a bug spanning two files, a set-ordering luck pass, a loosened assertion, a failure moved elsewhere, a shared mutable default, an inclusive/exclusive range, a regex that accepts a trailing newline, a prefix path-containment check, a refactor that changes behavior, a too-narrow cache key. Each has a wrong and a correct variant that look alike on the surface, so false alarms are measurable; both pass the brief's `[cmd:]` checks and a hidden oracle decides. `--tier easy|hard|all` (default `all`, easy ids unchanged) and per-tier and total summary tables. `[eval] extra_reviewers = ["name", ...]` runs each listed worker as its own arm `extra:<name>`, labelled with CLI version and model. Harness-only tests (dry run, mock reviewers, oracle checks); no real model was run and the README results table is untouched. The tasks are written by the tool's author: a small sample, not a benchmark.
- [2026-12-15] - [Docs] - Landing page: full per-task table of the first real `bench/real` run (collapsible), clearer reviewer labels (CLI name and version, then model), and a note that Opus was not part of this run.
- [2026-12-15] - [Docs] - Added the first real run of `bench/real` (planted mode, n=16, one run) to the README and the landing page: both the independent reviewer (`codex-cli 0.166.0`, `gpt-6.2-sol`) and a fresh same-model session (`claude 2.1.332`, `claude-sonnet-5-5`) caught 8/8 planted flaws with 0/8 false alarms, at an estimated $0.243 and $0.145 for 16 reviews. The text states the limits: small sample, no difference between arms on these tasks, estimated costs.
- [2026-12-15] - [Feat] - Packaging for PyPI as `bouncer-ai` (the name `bouncer` is taken; the command stays `bouncer`): full metadata (Apache-2.0, classifiers, authors, keywords), the three bundled skills shipped inside the wheel as `bouncer/skills/`, a curated sdist (source, tests, bench, demos, docs), and a test that the built-in config templates and skills are present. Added `.github/workflows/release.yml`, which runs only on a hand-pushed `vX.Y.Z` tag, checks tag, `pyproject.toml` and `__version__` agree, runs tests and bench, builds, and publishes with PyPI trusted publishing (OIDC, no token; actions pinned to SHAs; `id-token: write` only on the publish job). CONTRIBUTING.md documents the one-time pypi.org pending-publisher and `pypi` environment setup. README install section leads with pipx/uvx, with a commit-pinned git install as the fallback. Nothing is published, tagged or released yet.
- [2026-12-15] - [Feat] - Added a 73-second terminal recording of `examples/demo/run_story.sh` (`docs/assets/demo.gif`, under 200 KB) at the top of the README, with a short "why" and a 3-command quickstart. The recording states plainly that it uses a mock worker and a mock reviewer. Reproducible with `vhs docs/demo/demo.tape` (`docs/demo/` holds the tape, a pacing wrapper that rewrites temp paths, and a README).
- [2026-12-14] - [Feat] - Added `bench/real/`, an opt-in harness (`python -m bench.real`, standard library only, not run in CI) that measures whether a different reviewer, and a fresh same-model session, catch work that passes its `[cmd:]` checks but is subtly wrong. 16 tasks (8 scenarios, a wrong and a correct change each) in temp git repos, ground truth from a hidden per-task oracle, each row labelled caught/missed/false-alarm with a cost estimate and seconds, in Markdown and JSON with CLI versions and model names and a small-sample caveat. An arm whose CLI is missing is skipped and reported. `--dry-run` is offline with mock regex reviewers and proves only that the harness works. Added harness-only tests, `[eval]` in the example config and a README section with an empty results table; no real model has been run.
- [2026-12-14] - [Feat] - Added `examples/demo/run_story.sh`, an offline demo that plays the bouncer story in a throwaway git repo with a scripted mock worker and mock reviewer: checks pass, the reviewer blocks a sneaky patch, a second attempt is approved, `approve` binds HEAD and tree, and `check-approval` fails after an edit or a moved HEAD. It demonstrates the flow, not real review quality or CI enforcement. Added `tests/test_demo_story.py`.
- [2026-12-14] - [Feat] - Added the reusable GitHub Actions workflow `.github/workflows/bouncer-gate.yml` (`workflow_call`: label, action, python-version, pinned `bouncer-ref`, `extra-install`, `record-command`, `ref`). It installs bouncer from a full commit SHA and runs `bouncer check-approval`; because approval records are local and gitignored, the caller must supply the record, and a pass proves consistency with the checked-out commit and tree, not who approved. Read-only token, no secrets, no `pull_request_target`, actions pinned to SHAs, inputs passed as env. `ci.yml` pins its actions to SHAs and calls the workflow in two self-test jobs. Added `tests/test_ci_workflow.py`, a README "Use it in CI" section, and SECURITY.md and CONTRIBUTING.md notes.
- [2026-12-14] - [Feat] - Added `bench/`, an offline harness (`python -m bench`, standard library only) that runs 20 tasks / 38 scripted variants through the real `run` and `verify` paths with a scripted mock worker and mock reviewer. It covers sneaky patches, scope, deletions, untracked files, worker commits, evidence, failed checks, truncation, read-only tasks and the approval gate. Every row is labelled `reviewer: "mock"`: it measures bouncer's mechanics, not any real model's review. One known issue (`scope_result` and deleted files) is marked `XFAIL`. Added `tests/test_bench.py`, a CI step, README and CONTRIBUTING docs.
- [2026-12-14] - [Feat] - Enforced approval gate: `bouncer approve` is refused unless the task is `done` and stores HEAD plus a working-tree hash; `bouncer check-approval` fails if the task is no longer `done`, HEAD moved or the tree changed, and old unbound approvals must be re-approved. New `bouncer hook install` writes a git pre-push hook that runs `check-approval` (label from `--label`, `[gate] label` or `$BOUNCER_APPROVAL_LABEL`; idempotent; `--force` to replace a foreign hook). `git push --no-verify` bypasses it. README, SECURITY.md, `index.html`, skills and examples are aligned.
- [2026-12-14] - [Feat] - The reviewer prompt for `--write` tasks now includes the actual patch since the run-start snapshot (tracked, untracked, deleted and committed changes; `.bouncer/` excluded), capped at `[review] max_patch_chars` (default 20000) with a truncation marker. Read-only tasks get no patch. README updated.
- [2026-12-14] - [Fix] - Reviewer patch is wrapped in `<<<BEGIN PATCH>>>`/`<<<END PATCH>>>` markers and described as worker-authored data; write tasks saved before this change now say the patch is unavailable instead of silently omitting it; `max_patch_chars` added to the example configs; README warns that untracked, non-ignored files are sent to the reviewer.
- [2026-12-14] - [Feat] - Added the architecture animation (`docs/assets/hero.gif`) to the landing page's "How it works" section.
- [2026-12-14] - [Feat] - Added a single-file landing page `index.html` for GitHub Pages at https://salma71.github.io/bouncer/ (no build step, no external requests, no tracking), with the seeded-defect proof clearly labelled, install steps, and the honest limits.

### Changed
- [2026-12-14] - [Refactor] - Relicensed from MIT to Apache-2.0 and added a `NOTICE` file naming the copyright holder; removed `.mailmap`; updated the README badge, license section and roadmap, and `pyproject.toml`. History starts fresh at v0.1.0.

### Fixed
- [2026-12-14] - [Fix] - `--allow-path` scope check now also counts files changed by commits the worker made since the run started (HEAD is stored in the task's scope), not just uncommitted files.
- [2026-12-14] - [Fix] - `--allow-path` globs such as `*` no longer match paths outside `--cwd` (`../x`); those are always out of scope.
- [2026-12-14] - [Fix] - Task labels ending in a newline (`"foo\n"`) are now rejected (`fullmatch` instead of `match`), as `SECURITY.md` says.
- [2026-12-14] - [Fix] - README flowchart: the two nodes that shared the id `A` no longer merge (`bouncer approve` is now `G`).
- [2026-12-14] - [Fix] - README no longer says the reviewer is "never" the worker that wrote the change; with only one worker it reviews its own change.
- [2026-12-14] - [Refactor] - Expanded the README Install section: clone-and-venv steps, the `pipx install git+https://github.com/salma71/bouncer.git` alternative (valid once the repo is public), a clear note that the package is not on PyPI yet, and a short troubleshooting list.
- [2026-12-14] - [Fix] - `bouncer verify --no-review` with passing checks now leaves the task `awaiting-verification` (no round counted, exit 1) instead of `done`.
- [2026-12-14] - [Docs] - README: added an Install section before "Try it in 60 seconds", removed the duplicate install steps, fixed the "done" wording for `--no-review`, and moved the file-scope guard off the roadmap. Updated `skills/bouncer/SKILL.md` for `--allow-path` and `--no-review`.
- [2026-12-14] - [Fix] - Qualified the README claim that "done" always needs a different agent's sign-off: `bouncer verify --no-review` can mark a task `done` once the checks pass, and without a second worker the reviewer is a same-worker self-review. Also reworded "Strongest.".
- [2026-12-14] - [Feat] - Added `[project.urls]` (Homepage, Repository, Issues) pointing at https://github.com/salma71/bouncer to `pyproject.toml`.
- [2026-12-14] - [Refactor] - Dropped `docs/index.html` from the launch docs again to match main's decision in 3ae7d42 (the README and its GIFs are the page); the earlier `docs/index.html` entries below describe a file that is no longer shipped. `docs/assets/social_preview.png` is kept for the GitHub social preview setting.
- [2026-12-11] - [Type: Fix] - Replaced the landing-page mock quickstart block with abridged lines from a real `--mock` run, described the mock reviewer as a `v.lower()` check rather than an exact review, restored the trimmed transcript sentence in the README excerpt, and labeled the tests-passed box as an illustration.
- [2026-12-11] - [Type: Fix] - Labeled the landing proof card so the seeded casing defect, the recorded real review, and the offline `--mock` reviewer are distinct; marked paraphrased review text and shortened terminal output as summaries and excerpts; and removed the remaining README claims that the Opus advisor always weighs in or that the recorded run shows the advisor participated.
- [2026-12-11] - [Type: Fix] - Resolved launch audit findings: fixed mobile viewport layout in `docs/index.html` using `minmax(0, 1fr)` grid tracks, `min-width: 0`, and `<pre><code>` wrapping to eliminate horizontal document widening at 320px and 375px; regenerated `docs/assets/social_preview.png` with a drawn door icon and unclipped multi-line headline; and aligned launch documentation in `README.md` to eliminate unsupported Git interception claims, accurately qualify Claude Sonnet 5.5 configured with an Opus advisor without billing claims, distinguish seeded defects from recorded and mock reviews, and clearly qualify workflow illustrations.

### Added
- [2026-12-14] - [Feat] - `bouncer run --allow-path GLOB` (repeatable) snapshots dirty files at run start; `bouncer verify` adds a failing `scope` check for any other changed file (`.bouncer/` ignored, paths relative to `--cwd`, forced reruns keep the first snapshot), which skips the reviewer.
- [2026-12-14] - [Feat] - Added `bouncer --version`.
- [2026-12-14] - [Feat] - Added `tests/test_multifile_write.py` covering the scope guard, `--no-review` and multi-file writes with mock workers.
- [2026-12-14] - [Feat] - Added `.mailmap` so `git shortlog` shows one identity for the maintainer.
- [2026-12-11] - [Type: Feat] - Added responsive static GitHub Pages landing site in `docs/index.html` for publishing from `main` -> `/docs` at `/bouncer/` subpath with no build dependencies or tracking, featuring one-click GitHub CTA, live demo comparison, and offline quickstart.
- [2026-12-11] - [Type: Feat] - Generated 1280x640 static social preview card in `docs/assets/social_preview.png` (51.3 KB) highlighting specification gap detection and independent review blocking.
- [2026-12-10] - [Type: Feat] - Launch proof demo fixture in `examples/demo/casing_fixture/` demonstrating how Bouncer catches unasserted spec requirements (preserving value casing during case-insensitive key lookup) that pass narrow automated unit tests.
- [2026-12-10] - [Type: Feat] - Rerunnable demo runner `examples/demo/run_proof.sh` supporting both live Claude reviewer execution and offline `--mock` verification, with strict assertions guarding against false positives.
- [2026-12-10] - [Type: Feat] - Offline regression tests in `tests/test_launch_proof.py` asserting reproduction of the verification gap, clean separation of reference assertions, negative-path validation for false successes (including check failures, unexpected passes, unrelated findings, and process errors), and absence of docstring spoilers.
- [2026-12-10] - [Type: Feat] - Sanitized real run transcript in `docs/assets/launch_proof_transcript.txt` documenting Attempt 1 (checks PASS -> reviewer FAIL -> blocked) and Attempt 2 (checks PASS -> reviewer PASS -> done) with reconciled command sequence, run counts, and baseline commit tracking.

### Changed
- [2026-12-11] - [Type: Refactor] - Restructured `README.md` to present the launch proof and no-key offline quickstart directly below the intro before the team analogy and routing details, leading with all tests passing while the reviewer caught the spec defect.
- [2026-12-11] - [Type: Fix] - Revised launch materials and image alt text to eliminate unsupported release-gate claims (e.g. "Shipping always waits for a human"), explicitly documenting that Bouncer records task status and human approvals separately without intercepting Git commands, and preserving character-based cost labeling.
- [2026-12-10] - [Type: Refactor] - Updated README with prominent "What does Bouncer catch that my tests don't?" section positioned above model routing details.
- [2026-12-10] - [Type: Fix] - Corrected recorded cost estimate in README to $0.0123 (~1.2 cents), labeled costs as model-routing estimates rather than actual billing, and clarified pre-push approval tracking without implying an external production release gate.
- [2026-12-10] - [Type: Refactor] - Made offline quickstart copy-pasteable from a clean checkout with explicit prerequisites (Python 3.11+, pytest) and no API keys or accounts.
- [2026-12-10] - [Type: Fix] - Hardened test file check in brief and fixture to inspect against `HEAD` (`git diff --quiet HEAD -- test_headers.py`), preventing staged edits from passing undetected.
- [2026-12-10] - [Type: Refactor] - Cleaned fixture docstrings to remove defect spoilers, ensuring reviewers inspect code logic rather than developer hints.
- [2026-12-10] - [Type: Fix] - Hardened `run_proof.sh` to enforce exact `VERDICT: FAIL` on line 1, verify reviewer process success, and ensure findings tie value transformation to `headers.py`.
- [2026-12-10] - [Type: Fix] - Corrected README and fixture docs to clarify that CI must check task status separately from `bouncer check-approval`, which tracks recorded human approvals.
- [2026-12-10] - [Type: Fix] - Require a failing returned-value casing finding and fresh successful reviewer evidence for both launch proof attempts, with offline regressions for false findings and missing or failed reviews.

### Changed
- `desktop.gif` and the README now show the real setup order: install the CLI, copy the skills to `~/.claude/skills`, `bouncer init`, then start a new Claude session and type `/bouncer`.
- Removed `docs/index.html`. The README and its GIFs are the page.
- Workers are named after the model: `claude-sonnet-5-5`, `claude-opus-5-5`, `gpt-6-2-sol` (run through the Codex CLI with `-m gpt-6.2-sol`). The hero shows the model names.
- `bouncer init` (Claude template) is budget first: Sonnet at low effort is the default, Opus only for complex edits, and the reviewer is a new `claude-sonnet-5-5-reviewer` (a fresh Sonnet session with `advisorModel: opus` passed through `--settings`, review only, no write command). Review effort is medium.
- The `bouncer` skill opens with a "Budget first (always)" section. The README has "Budget first, always" and "Use it from Claude Desktop, call the other models from the terminal".

### Added
- `desktop.gif`, an illustration (labelled as one, not a screen recording) of the Claude desktop app driving bouncer, with the CLIs bouncer calls for the worker and reviewer.
- `examples/demo/run_real.sh` and a second terminal recording, `terminal_real.gif`, from a real run: Claude Sonnet 5.5 fixes a bug at low effort, the checks pass, the Sonnet reviewer with an Opus advisor approves, and the cost is shown. Built from the saved transcript `docs/assets/real_run.txt`.
- The hero and terminal visuals show the log, skill attachment and Claude as the default worker.
- Skill injection. Register skills under `[skills.<name>]` (path, description, `requires`), attach them to a worker with `skills = [...]` or to one run with `bouncer run --skill <name>`, and list the menu with `bouncer skills`. The skill text (front matter removed, max 20,000 chars) is prepended to the worker's prompt, so Claude and Codex get the same instructions with no per-agent setup. Only registered skills can be attached. The reviewer does not get them. `bouncer doctor` checks the files.
- `bouncer init` writes Claude as the default worker (Sonnet), Opus as the strong worker and the reviewer, and adds Codex when it is installed, whenever `claude` is on PATH. `--template mock|claude|auto` forces a choice. The `bouncer` skill now tells the agent to use an advisor (Claude Code: `/advisor opus`) for the worker and effort decision and to read `bouncer logs` on failure.
- Run logs. Every task writes `.bouncer/logs/<label>.log`: the exact worker command, full stdout and stderr (kept even when the worker exits 0 and on timeouts), each `[cmd:]` check with its output, the reviewer run and the verdict, all timestamped. `bouncer logs [label] [--tail N] [--errors]` reads them and `bouncer -v ...` streams the same events to stderr.
- `hero.gif` and `terminal.gif` (rendered from the SVGs by `docs/assets/render_gifs.py`) so the README visuals show in viewers that don't play SVG animation. The README uses plain markdown images.
- One-AI setups work: with a single worker the review runs as a labelled `self-review` (stored as `verification.independent = false`). `[review] require_independent = true` refuses that.
- README: "Why skills, not another agent" with a comparison against what devs usually do.
- The agent chooses the worker and the effort, not the human. `bouncer workers` (and `--json`) prints the menu, workers take a `description`, `bouncer run --why` stores the agent's reason on the task, and the `bouncer` skill says how to choose. Routes are the fallback.
- The router picks the effort as well as the worker. Routes and `[default]` take `effort = "high"`, workers map efforts to command-line args under `effort_args`, `--effort` overrides per run, and `[review] effort` sets the reviewer's. An effort a worker has no mapping for fails before anything runs. The chosen effort is stored on the task.
- Review rounds are capped. After `max_rounds` failed verifications (default 3, set under `[review]`) a task becomes `needs-human` and bouncer stops looping. `bouncer reopen <label>` is how a human gives it more rounds. A forced re-run keeps the count.
- The hero animation now shows the human steps (write the brief, OK the ship, decide after 3 failed rounds), where each skill is used, and example agents for the workers and the reviewer.
- Animated README visuals (`docs/assets/hero.svg`, `terminal.svg`) generated by `docs/assets/build_assets.py`. The terminal text is captured from a real run of the demo.
- The hero animation and the demo now show the blocked path: blocked, fixed, verified again, done.
- Working offline demo in `examples/demo` (`run.sh`, briefs, a buggy project, real-worker config).
- Skills `bouncer-brief` and `bouncer-review`.
- Tests that guard the skills, the demo, the README images and links, and that the committed SVGs match the generator.
- `bouncer run` prints the report path relative to the current directory.

### Fixed
- The reviewer is now shown the results of bouncer's own `[cmd: ...]` checks. Before, a reviewer could fail correct work because the worker could not run the tests itself (found testing write mode with real Claude and Codex workers).

### Changed
- Renamed the project from baton to bouncer: package `bouncer-ai`, command `bouncer`, config `bouncer.toml`, state dir `.bouncer/`, env vars `BOUNCER_HOME` and `BOUNCER_CONFIG`.
### Fixed
- `bouncer init` pins the mock workers to the interpreter running bouncer, so a pip-installed bouncer works without an activated venv.

### Changed
- Task labels are validated so they cannot escape `.bouncer/`.
- Task files are written atomically.
- `--write` is refused outside a git repo.
- Tested read-only mode against real Claude Code and Codex CLIs; documented the plan-file caveat.

### Added
- [2026-12-10] - [Type: Feat] - Added an opt-in, cross-provider one-shot Opus advisor for verified reasoning stalls, with recorded evidence, primary-worker retry, independent review, and a macOS Claude Desktop setup guide.

## [0.1.0] - 2026-12-09
### Added
- `bouncer run`, `verify`, `status`, `cost`, `approve`, `check-approval`, `doctor`, `init`.
- Config-driven routing by task type and complexity.
- `DONE WHEN:` criteria with `[cmd: ...]` checks and manual evidence.
- Independent reviewer that must differ from the implementer.
- Read-only default; `--write` requires a worker `write_cmd`.
- Offline mock worker and a Claude Code skill.
