"""Packaging guards: metadata, bundled data, and that the release workflow only fires on a hand-pushed tag."""
import re
import tomllib
from pathlib import Path

import pytest

import bouncer

ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text())


def test_metadata_is_complete():
    p = PYPROJECT["project"]
    assert p["name"] == "bouncer-ai"
    assert p["version"] == bouncer.__version__
    assert p["license"] == "Apache-2.0"
    assert p["requires-python"] == ">=3.11"
    assert p["dependencies"] == []
    assert p["scripts"]["bouncer"] == "bouncer.cli:main"
    assert p["readme"] == "README.md" and p["classifiers"] and p["description"]
    assert {"Homepage", "Repository", "Issues"} <= set(p["urls"])


def test_package_data_is_present():
    pkg = Path(bouncer.__file__).parent
    for name in ("bouncer.example.toml", "bouncer.claude.toml", "mock_worker.py"):
        assert (pkg / name).is_file(), name
    # skills are shipped in the wheel under bouncer/skills via force-include; in a source checkout they live at the root
    skills = pkg / "skills" if (pkg / "skills").is_dir() else ROOT / "skills"
    names = sorted(f.parent.name for f in skills.glob("*/SKILL.md"))
    assert names == ["bouncer", "bouncer-brief", "bouncer-review"]
    assert PYPROJECT["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"] == {"skills": "bouncer/skills"}


def test_release_workflow_is_tag_only_oidc_and_pinned():
    text = (ROOT / ".github" / "workflows" / "release.yml").read_text()
    on = text.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
    assert "tags:" in on and "branches" not in on and "pull_request" not in on and "workflow_dispatch" not in on
    assert "password:" not in text and "secrets." not in text  # trusted publishing: no stored token
    assert text.count("id-token: write") == 1 and "permissions: {}" in text
    for line in text.splitlines():
        m = re.search(r"uses:\s*(\S+)", line)
        if m:
            assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", m.group(1)), line
