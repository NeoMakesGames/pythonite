import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from pythonite.builder import build                                    # noqa: E402
from pythonite.project import KNOWN, LOADER, LAST, Project          # noqa: E402
from pythonite.toolchain import Toolchain                              # noqa: E402


# Which versions to test: all that Pythonite knows, or for example PYTHONITE_TEST_MC=26.3
MCS = os.environ.get("PYTHONITE_TEST_MC", "").split() or list(KNOWN)
_made = {}


def toolchain(mc):
    """Downloads Minecraft the first time."""
    if mc not in _made:
        _made[mc] = Toolchain(mc, LOADER, KNOWN[mc])
    return _made[mc]


@pytest.fixture(scope="session", params=MCS)
def mc(request):
    return request.param


@pytest.fixture(scope="session")
def tc():
    return toolchain(LAST if LAST in MCS else MCS[-1])


@pytest.fixture
def make(tmp_path):
    """make({"main.py": source}) builds a mod and returns the result."""
    def go(files, settings="", testing=False, mc=LAST if LAST in MCS else MCS[-1]):
        (tmp_path / "pythonite.toml").write_text(f'id = "doc"\nname = "Doc"\nminecraft = "{mc}"\n' + settings, encoding="utf-8")
        for n, text in files.items():
            p = tmp_path / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        return build(Project.load(tmp_path), toolchain(mc), testing)
    return go
