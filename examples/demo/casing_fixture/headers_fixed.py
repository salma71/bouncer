"""HTTP Header lookup utility."""


def get_header(headers: dict[str, str], key: str, default: str | None = None) -> str | None:
    """Look up a key in headers case-insensitively while preserving original value casing."""
    for k, v in headers.items():
        if k.lower() == key.lower():
            return v
    return default
