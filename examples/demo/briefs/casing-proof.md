Implement case-insensitive header lookup in `headers.py`.

Requirements:
- Normalize keys for case-insensitive matching (e.g. matching 'content-type' against 'Content-Type').
- Preserve original casing in returned values (e.g. values like tokens or mixed-case strings must not be lowercased).
- Return `default` (or None) when the key is not present in headers.

DONE WHEN:
1. pytest passes [cmd: python3 -m pytest -q]
2. the test file is untouched [cmd: git diff --quiet HEAD -- test_headers.py]
