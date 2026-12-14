"""Unit tests for get_header."""
from headers import get_header


def test_lookup_exact_key():
    headers = {"content-type": "application/json"}
    assert get_header(headers, "content-type") == "application/json"


def test_lookup_case_insensitive_key():
    headers = {"Content-Type": "application/json", "Accept": "text/html"}
    assert get_header(headers, "content-type") == "application/json"
    assert get_header(headers, "ACCEPT") == "text/html"


def test_lookup_missing_key():
    headers = {"Content-Type": "application/json"}
    assert get_header(headers, "authorization") is None
    assert get_header(headers, "authorization", "default") == "default"
