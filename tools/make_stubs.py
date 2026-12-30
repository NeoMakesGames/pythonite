"""Writes the type files that travel inside the package, for editors that look at installed packages first."""
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pythonite.project import FABRIC_API, LOADER, MINECRAFT   # noqa: E402
from pythonite.stubs import Writer, api, ids                  # noqa: E402
from pythonite.toolchain import Toolchain                     # noqa: E402


def files(ix):
    return {"__init__.pyi": api(ix, Writer(ix)), "ids.pyi": ids(ix)}


if __name__ == "__main__":
    for n, t in files(Toolchain(MINECRAFT, LOADER, FABRIC_API).index).items():
        (ROOT / "src/pythonite" / n).write_text(t, encoding="utf-8")
