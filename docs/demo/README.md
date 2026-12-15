# Demo recording

`docs/assets/demo.gif` is a recording of [`examples/demo/run_story.sh`](../../examples/demo/run_story.sh),
played at a readable pace. The worker and the reviewer in it are tiny scripts, not models.

- `demo.tape`: the [vhs](https://github.com/charmbracelet/vhs) script (100x28 terminal, clean `$` prompt).
- `play.sh`: runs the demo with temp paths rewritten to `/tmp/demo`, paused per step.
- `pace.py`: the pacing and path-cleaning filter (standard library only).

Re-record from the repo root: `brew install vhs` (or see the vhs docs), then `vhs docs/demo/demo.tape`.
