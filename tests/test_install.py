"""The package as people get it: a wheel, installed by pip, which also compiles every .py file in it."""
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


def test_python_3_11_can_read_it():
    """Newer Pythons allow a backslash and the same quotes inside an f-string's {}; 3.11 doesn't."""
    old = shutil.which("python3.11")
    if not old:
        pytest.skip("Python 3.11 is not installed")
    code = "import sys\nfor f in sys.argv[1:]: compile(open(f, encoding='utf-8').read(), f, 'exec')"
    subprocess.run([old, "-c", code, *map(str, (ROOT / "src/pythonite").rglob("*.py"))], check=True)


def test_new_from_wheel(tmp_path, monkeypatch):
    monkeypatch.delenv("PYTHONPATH", raising=False)     # else pip finds the source folder and installs nothing
    subprocess.run([sys.executable, "-m", "pip", "wheel", "-q", "--no-deps", "-w", tmp_path / "dist", ROOT], check=True)
    venv.create(tmp_path / "env", with_pip=True)
    exe = tmp_path / "env" / ("Scripts" if os.name == "nt" else "bin")
    subprocess.run([exe / "python", "-m", "pip", "install", "-q", "--compile", *(tmp_path / "dist").glob("*.whl")], check=True)
    subprocess.run([exe / "pythonite", "new", "My Mod"], check=True, cwd=tmp_path, env={**os.environ, "PYTHONITE_HOME": str(tmp_path / "cache")})
    made = {p.relative_to(tmp_path / "my_mod").as_posix() for p in (tmp_path / "my_mod").rglob("*") if p.is_file()}
    assert {"pythonite.toml", ".gitignore", ".vscode/settings.json", ".idea/pythonite.iml", ".jedi/project.json", "pyproject.toml", "src/main.py"} <= made
    assert not any(n.endswith((".pyc", ".txt")) for n in made if not n.startswith("typings/"))
    listed = subprocess.run([exe / "pythonite", "template"], check=True, cwd=tmp_path, capture_output=True, text=True).stdout
    assert "Magic Wands" in listed and "Spell Book" in listed
