# Demo

Three ways to see bouncer work. Start with the first or third. They are free and take ten seconds.

## 1. Offline, no API keys

```bash
cd examples/demo
./run.sh      # works from a git checkout, or after `pip install bouncer-ai`
```

You will see an honest task pass, a task whose report admits a bug get **blocked** by the reviewer, and that same task get fixed, run again and pass.
The mock workers are in [`src/bouncer/mock_worker.py`](../../src/bouncer/mock_worker.py).

## 2. Real workers fixing a real bug

[`buggy/`](buggy) is a tiny project whose `add()` subtracts. Claude Sonnet 5.5 fixes it in `--write` mode and a fresh Sonnet session with an Opus advisor reviews it.

```bash
cp -R examples/demo/buggy /tmp/buggy && cd /tmp/buggy
git init -q && git add . && git commit -qm init
cp /path/to/bouncer/examples/demo/bouncer.real.toml bouncer.toml
cp /path/to/bouncer/examples/demo/briefs/fix-add.md .

bouncer doctor
bouncer run --label fix-add --worker claude-sonnet-5-5 --effort low --write --prompt-file fix-add.md
git diff                      # see exactly what changed
bouncer verify fix-add        # runs pytest, then the Sonnet reviewer
bouncer cost
```

Expected: `git diff` shows `a - b` becoming `a + b`, and `fix-add: done`.
That is the run we tested with Claude Code 2.1.332 (`bouncer.real.toml` also lists GPT-6.2 Sol through codex-cli 0.166.0). Your output will differ in timing and wording.

## 3. Launch Proof: "What does Bouncer catch that my tests don't?"

[`casing_fixture/`](casing_fixture) demonstrates how Bouncer catches unasserted spec requirements that existing test suites miss. An agent implements a case-insensitive header lookup utility, but lowercases the values. The existing unit tests pass because they only test lowercase values, but Bouncer's independent reviewer detects the casing mutation and blocks the task.

**Prerequisites:** Python 3.11+ and `pytest` (`pip install pytest`).

```bash
# Run offline with mock reviewer (free, no keys needed):
./examples/demo/run_proof.sh --mock

# Run live with configured Claude Sonnet 5.5 reviewer (spends a few cents):
./examples/demo/run_proof.sh
```

See [casing_fixture/README.md](casing_fixture/README.md) and [`../../docs/assets/launch_proof_transcript.txt`](../../docs/assets/launch_proof_transcript.txt) for the full transcript and analysis.
