# Casing Fixture: What Bouncer Catches That Tests Miss

This fixture provides a safe, reproducible demonstration answering:
**"What does Bouncer catch that my tests don't?"**

## The Scenario

An agent is tasked with implementing header lookup:
1. Normalize keys for case-insensitive matching (`Content-Type` matches `content-type`).
2. **Preserve original casing in returned values** (e.g. `Authorization: Bearer AbCd123` must not lowercase the token).
3. Return `default` (or `None`) when the key is missing.

## The Blind Spot

In `headers.py`, the initial patch is intentionally seeded with an incomplete implementation:
```python
normalized = {k.lower(): v.lower() for k, v in headers.items()}
return normalized.get(key.lower(), default)
```

The existing test suite in `test_headers.py` tests `'application/json'`, `'text/html'`, and `'default'`—all lowercase strings.
Therefore:
- `pytest` reports **3 passed**.
- Automated CI says **PASS**.
- Automated gate says **Ready to ship**.

Yet the implementation actively corrupts auth tokens, headers, and casing-sensitive payloads.

## How Bouncer Stops It

1. **Checks pass**: Bouncer runs `pytest` and `git diff --quiet HEAD -- test_headers.py`. Both pass.
2. **Independent Reviewer inspects diff**: A fresh reviewer session compares the diff against the full prompt specification.
3. **Reviewer catches the unasserted requirement**: It flags `v.lower()` as violating the requirement to preserve value casing and issues `VERDICT: FAIL`.
4. **Task marked blocked**: The code is marked `blocked` in `.bouncer/tasks/proof-casing.json` and cannot advance to `done`. `bouncer approve` refuses a task that is not `done`, so this one cannot be approved until the fix passes. An approval, once given, is bound to the commit and working tree and checked by `bouncer check-approval` (or the optional pre-push hook).
5. **Fixed and verified**: Replacing `headers.py` with `headers_fixed.py` (which preserves value casing) passes both automated checks and reviewer sign-off, marking the task `done`.
