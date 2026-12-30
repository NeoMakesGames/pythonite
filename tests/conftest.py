import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from pythonite.builder import build                                    # noqa: E402
from pythonite.project import FABRIC_API, LOADER, MINECRAFT, Project   # noqa: E402
from pythonite.toolchain import Toolchain                              # noqa: E402


@pytest.fixture(scope="session")
def tc():
    """Downloads Minecraft the first time."""
    return Toolchain(MINECRAFT, LOADER, FABRIC_API)


@pytest.fixture
def make(tmp_path, tc):
    """make({"main.py": source}) builds a mod and returns the result."""
    def go(files, settings="", testing=False):
        (tmp_path / "pythonite.toml").write_text('id = "doc"\nname = "Doc"\n' + settings, encoding="utf-8")
        for n, text in files.items():
            p = tmp_path / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        return build(Project.load(tmp_path), tc, testing)
    return go
