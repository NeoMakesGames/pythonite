"""Runs mods inside a real Minecraft server."""
import shutil
from pathlib import Path

import pytest
from docs_code import DOCS, mods

from pythonite import cli

HERE = Path(__file__).parent


@pytest.mark.parametrize("name", ["game", "lang", "ext"])
def test_mod(name, mc, tmp_path, monkeypatch):
    d = tmp_path / name
    shutil.copytree(HERE / "mods" / name, d)
    toml = d / "pythonite.toml"
    toml.write_text(f'minecraft = "{mc}"\n' + toml.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.chdir(d)
    monkeypatch.setattr(cli, "write_stubs", lambda *a, **k: None)
    assert cli.main(["test"]) == 0


@pytest.mark.parametrize("extra", sorted((HERE / "guide").glob("*.py")), ids=lambda p: p.stem)
def test_guide_does_what_it_says(extra, mc, tmp_path, monkeypatch):
    """The examples of a page, with a test added that uses them."""
    page = next(DOCS.rglob(extra.stem + ".md"))
    (tmp_path / "src").mkdir()
    (tmp_path / "src/main.py").write_text(mods(page)[0] + "\n\n" + extra.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "pythonite.toml").write_text(f'id = "doc"\nname = "Doc"\nminecraft = "{mc}"\n' + ('requirements = ["numpy>=2"]\n' if "packages" in extra.stem else ""), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "write_stubs", lambda *a, **k: None)
    assert cli.main(["test"]) == 0
