# Contributing

```bash
git clone <repo> && cd bouncer
pip install -e . pytest
pytest
```

- Keep the core dependency-free (standard library only, Python 3.11+).
- Every behavior change needs a test in `tests/`. The mock worker makes that cheap.
- Update `CHANGELOG.md` under `## [Unreleased]`.
- New worker presets go in `examples/` or the commented block in `src/bouncer/bouncer.example.toml`, with the exact CLI version you tested.
- Please don't add a server, a database or a framework. The point is that bouncer stays small.

## Workflows
`.github/workflows/bouncer-gate.yml` is reusable; `ci.yml` calls it in `gate-local` and `gate-pinned`. Pin every `uses:` to a full commit SHA (look it up with `gh api repos/<owner>/<repo>/git/ref/tags/<tag>`, never guess), keep `permissions: contents: read`, and pass inputs to shell through `env:`, never `${{ }}` inside `run:`. `tests/test_ci_workflow.py` checks those rules and runs the workflow's shell steps locally; `actionlint .github/workflows/*.yml` is worth running too. If you change the pinned `bouncer-ref` in `ci.yml`, use a commit that has `approve` and `check-approval`.

## Releasing to PyPI
`.github/workflows/release.yml` runs only when a tag like `v0.1.1` is pushed by hand. It checks that the tag, `pyproject.toml` and `bouncer.__version__` agree, runs the tests and the bench, builds the sdist and wheel, and uploads them with PyPI trusted publishing (OIDC, no token stored anywhere). The distribution name is `bouncer-ai` (the name `bouncer` is taken on PyPI); the command stays `bouncer`. The first release on PyPI was 0.1.1. The setup (steps 1 and 2) is already done; it is recorded here in case it has to be redone, and only the project owner can do it. Step 3 is every release.

1. Sign in to pypi.org, open **Your projects → Publishing** (<https://pypi.org/manage/account/publishing/>) and add a **pending publisher**: PyPI project name `bouncer-ai`, owner `salma71`, repository `bouncer`, workflow filename `release.yml`, environment name `pypi`. A pending publisher reserves nothing until the first upload.
2. On GitHub, open **Settings → Environments**, create an environment named `pypi`, and add yourself as a required reviewer so every upload needs a click. Optionally restrict it to tags matching `v*`.
3. Bump the version in `pyproject.toml` and `src/bouncer/__init__.py`, merge, then from an up-to-date `main`: `git tag vX.Y.Z && git push origin vX.Y.Z`. Approve the `publish` job when it waits for the environment.
4. The pending publisher from step 1 became a normal trusted publisher with the first upload. A published version can be yanked but not replaced, so check `python -m build` output locally first.

## Adding a bench task
`bench/` is an offline test of bouncer's mechanics with a **mock** reviewer; see [bench/README.md](bench/README.md).
1. Make `bench/tasks/<tNN-name>/repo/` with the starting files, including a visible test such as `test_m.py` run by a `[cmd: python3 test_m.py]` check. Keep it to a few lines, standard library only.
2. Write `task.json`: a `brief` ending in numbered `DONE WHEN:` criteria, a `category`, and `variants`. Give each variant a scripted `worker` outcome and the `expected` result (`status`, plus `checks_passed`, `reviewer_verdict`, `reviewer_saw`, `rounds` or `gate` when they matter). For a "sneaky" case add both a wrong variant and a correct one.
3. If the scripted reviewer should object, give it a regex under `reviewer.fail_if_patch_matches` that matches the seeded defect. Say so in `reason`: the mock knows the answer.
4. If bouncer behaves wrongly, do not edit the expectation to match. State the right outcome and set `known_issue` to a one-line explanation.
5. `python -m bench --only <id>`, then `python -m bench` and commit the refreshed `bench/results/latest.json`.

Never add accuracy, catch-rate or cost numbers that did not come from a real model run with the model named.

## Visuals
Edit `docs/assets/build_assets.py`, run it, then `docs/assets/render_gifs.py` (needs Chrome, Node, `puppeteer-core`; see its docstring) to refresh the GIFs the README shows. A test fails if the SVGs are stale. The real-worker terminal is built from the saved transcript `docs/assets/real_run.txt`. To re-record it, run `examples/demo/run_real.sh`, strip the colour codes from the output into that file, then rebuild.
