# Roadmap

Moved from the README. The text is unchanged.

**Before the first public release**
- [ ] Test `--write` with `--allow-path` on bigger, multi-file tasks with real workers (only mock workers are tested so far), and add a worker preset for each CLI that passes
- [ ] Record a real-worker demo and publish a measured cost comparison (with the method)
- [ ] A real-model reviewer benchmark (the current `bench/` uses a mock reviewer and measures mechanics only)

**Next features (good first issues)**
- [ ] Worker presets for Gemini CLI, Cursor and Aider
- [ ] GitHub Issues as the task source and report sink
- [ ] `bouncer run --parallel` with git worktrees
- [ ] `bouncer report`: a Markdown summary for a PR
- [ ] Real token counts for workers that report them
- [ ] Retry and resume for failed or blocked tasks (`bouncer resume <label>`)
- [ ] Wrapped multi-line criteria in `DONE WHEN:` (today each criterion must fit on one line)
- [ ] Reviewer hardening: treat report text as untrusted input, and support a second reviewer for high-risk tasks
- [ ] Clean up Claude plan-mode files in `~/.claude/plans`, or document a flag that avoids them
- [ ] CI matrix: Windows and macOS
- [x] Publish to PyPI with trusted publishing
