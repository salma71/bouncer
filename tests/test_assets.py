"""Guards for the things a first-time visitor touches: skills, demo, README images."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_every_skill_has_matching_front_matter():
    skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
    assert len(skills) >= 3
    for f in skills:
        head = f.read_text().split("---")[1]
        name = re.search(r"^name:\s*(\S+)", head, re.M).group(1)
        assert name == f.parent.name, f
        assert re.search(r"^description:\s*\S+", head, re.M), f
        assert len(f.read_text()) < 4000, f"{f} is too big to load cheaply"


def test_demo_is_not_empty_and_runs_offline(tmp_path):
    demo = ROOT / "examples" / "demo"
    for f in ("run.sh", "README.md", "bouncer.real.toml", "briefs/good.md", "briefs/sneaky.md", "briefs/fixed.md",
              "buggy/m.py", "buggy/test_m.py"):
        assert (demo / f).exists(), f
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "BOUNCER": f"{sys.executable} -m bouncer.cli",
           "PYTHONPATH": str(ROOT / "src")}
    r = subprocess.run(["bash", str(demo / "run.sh")], capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 0, r.stderr
    assert "add-readme: done" in r.stdout
    assert "fix-login: blocked" in r.stdout
    assert r.stdout.rstrip().count("fix-login: done") == 1  # fixed and verified again


# PyPI cannot resolve relative links, so the README uses absolute URLs into this repo.
OWN_URLS = re.compile(r"https://(?:raw\.githubusercontent\.com/salma71/bouncer/main/"
                      r"|github\.com/salma71/bouncer/(?:blob|tree)/main/)")


def _readme_with_local_paths():
    return OWN_URLS.sub("", (ROOT / "README.md").read_text())


def test_readme_has_no_relative_links():
    readme = (ROOT / "README.md").read_text()
    assert not re.findall(r'(?:src="|href="|\]\()(?!https?:|#|mailto:)[^)"\s]+', readme)


def test_readme_images_exist():
    readme = _readme_with_local_paths()
    paths = re.findall(r'(?:src="|\]\()((?:docs/)?assets/[^")\s]+)', readme)
    assert paths, "README should show visuals"
    for p in paths:
        assert (ROOT / p).exists(), p


def _load_builder():
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_assets", ROOT / "docs/assets/build_assets.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_committed_visuals_match_the_generator():
    """If you change the demo output or the generator, regenerate: python3 docs/assets/build_assets.py"""
    b = _load_builder()
    assert (ROOT / "docs/assets/hero.svg").read_text() == b.hero()
    assert (ROOT / "docs/assets/terminal.svg").read_text() == b.terminal()
    assert (ROOT / "docs/assets/terminal_real.svg").read_text() == b.terminal_real()
    assert (ROOT / "docs/assets/desktop.svg").read_text() == b.desktop()


def test_svgs_are_valid_xml_without_scripts():
    import xml.dom.minidom
    for f in (ROOT / "docs/assets").glob("*.svg"):
        text = f.read_text()
        xml.dom.minidom.parseString(text)
        assert "<script" not in text and "onload" not in text, f


def test_readme_repo_links_resolve():
    readme = _readme_with_local_paths()
    for target in re.findall(r"\]\(((?!http|#)[^)\s]+)\)", readme):
        assert (ROOT / target.split("#")[0]).exists(), target


def test_gifs_are_real_and_used_by_the_readme():
    readme = (ROOT / "README.md").read_text()
    for name in ("hero", "terminal", "terminal_real", "desktop"):
        g = ROOT / f"docs/assets/{name}.gif"
        assert g.read_bytes()[:6] in (b"GIF87a", b"GIF89a"), name
        assert f"docs/assets/{name}.gif" in readme
