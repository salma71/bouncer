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

## Visuals
Edit `docs/assets/build_assets.py`, run it, then `docs/assets/render_gifs.py` (needs Chrome, Node, `puppeteer-core`; see its docstring) to refresh the GIFs the README shows. A test fails if the SVGs are stale. The real-worker terminal is built from the saved transcript `docs/assets/real_run.txt`. To re-record it, run `examples/demo/run_real.sh`, strip the colour codes from the output into that file, then rebuild.
