"""HTTP Header lookup utility."""


def get_header(headers: dict[str, str], key: str, default: str | None = None) -> str | None:
    """Look up a key in headers case-insensitively."""
    normalized = {k.lower(): v.lower() for k, v in headers.items()}
    return normalized.get(key.lower(), default)
