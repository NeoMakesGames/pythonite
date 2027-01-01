"""What editors get: type files, settings and hints. And the cache that projects share."""
import ast
import json
import sys
from pathlib import Path

import pytest
from docs_code import DOCS

from pythonite import cli, settings
from pythonite.hints import missing
from pythonite.output import Compiler

from conftest import toolchain


@pytest.fixture
def mod(tmp_path, monkeypatch, tc):
    tc.prepare()
    monkeypatch.setattr(cli, "NEWEST", tc.mc)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["new", "My Mod"]) == 0
    monkeypatch.chdir(tmp_path / "my_mod")
    return tmp_path / "my_mod"


def test_type_files_in_the_package_are_up_to_date(tc):
    sys.path.insert(0, str(DOCS.parent / "tools"))
    from make_stubs import files
    for n, text in files(tc.index).items():
        assert (DOCS.parent / "src/pythonite" / n).read_text(encoding="utf-8") == text, "run tools/make_stubs.py"


def test_type_files_are_plain_python(mod):
    n = 0
    for f in (mod / "typings").rglob("*.pyi"):
        ast.parse(f.read_text(encoding="utf-8"), feature_version=(3, 9))
        n += 1
    assert n > 500


COMPLETE = [("def f(player: Player):\n    player.|", {"tell", "give", "health", "looking_at"}), ("mod.|", {"item", "block", "every"}), ("@mod.on.|", {"player_join"}),
            ("def f(world: World):\n    world.|", {"spawn", "set_block", "explosion"}), ("Items.|", {"DIAMOND"}), ("from net.minecraft.world.entity.monster import |", {"Creeper"}),
            ("def f(test: Test):\n    test.|", {"at", "world"}), ("class E(BlockEntity):\n    n: saved[int] = 0\n    def tick(self):\n        self.|", {"n", "set_changed"})]


@pytest.mark.parametrize("code, names", COMPLETE)
def test_completion_with_jedi(mod, code, names):
    """Jedi finds everything through the project's own settings."""
    jedi = pytest.importorskip("jedi")
    code = "from pythonite import *\nmod = Mod()\n" + code
    before = code.split("|")[0]
    s = jedi.Script(code.replace("|", ""), path=mod / "src/main.py")
    assert names <= {c.name for c in s.complete(before.count("\n") + 1, len(before) - before.rfind("\n") - 1)}


def test_hints(mod):
    src = mod / "src/main.py"
    src.write_bytes(b"from pythonite import *\r\nmod = Mod()\r\n\r\n@mod.item()\r\ndef a(player, world, n=1): player.tell('\xc3\xb1')\r\n\r\n@mod.on.entity_hurt\r\ndef b(entity, source):\r\n    return True\r\n")
    assert cli.main(["hints"]) == 0
    text = src.read_bytes().decode()
    assert "def a(player: Player, world: World, n=1): player.tell('ñ')\r\n" in text
    assert "def b(entity: LivingEntity, source: DamageSource):\r\n" in text
    assert cli.main(["build"]) == 0
    assert cli.main(["hints"]) == 0 and src.read_bytes().decode() == text


@pytest.mark.parametrize("name", list(cli.templates()))
def test_template(name, mc, tmp_path, monkeypatch):
    """Each ready-made mod works, passes its own test and has all its hints."""
    tc = toolchain(mc)
    tc.prepare()
    monkeypatch.setattr(cli, "NEWEST", mc)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["template", name.lower(), "Other Name"]) == 0
    monkeypatch.chdir(tmp_path / "other_name")
    assert cli.main(["test"]) == 0
    from pythonite.project import Project
    p = Project.load(tmp_path / "other_name")
    c = Compiler(tc.index, p.id, p.name, p.root, True, mc)
    c.assets.game_jar = tc.client_jar
    c.compile(p.sources)
    assert [a.arg for m in c.prog.modules.values() for a, _, _ in missing(c.prog, m)] == []


def test_typings_is_there_before_the_first_build(tmp_path, monkeypatch):
    """ty refuses a project when a folder in its settings is missing."""
    monkeypatch.setenv("PYTHONITE_HOME", str(tmp_path / "empty"))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["new", "Early"]) == 0
    assert (tmp_path / "early/typings").is_dir()


def test_cache_moves_with_its_projects(tmp_path, monkeypatch):
    monkeypatch.delenv("PYTHONITE_HOME", raising=False)
    monkeypatch.setattr(settings, "base", lambda: (tmp_path / "conf", tmp_path / "one"))
    monkeypatch.setattr(settings.Path, "home", lambda: tmp_path / "nobody")
    (tmp_path / "one/typings/x").mkdir(parents=True)
    (tmp_path / "one/typings/x/a.pyi").write_text("")
    (tmp_path / "one/mine.txt").write_text("not Pythonite's")
    p = tmp_path / "mod"
    p.mkdir()
    (p / "pythonite.toml").write_text("")
    assert settings.share(tmp_path / "one/typings/x", p / "typings")
    settings.remember(p)
    assert cli.main(["config", "cache_location", str(tmp_path / "two")]) == 0
    assert json.loads((tmp_path / "conf/config.json").read_text())["cache_location"] == str(tmp_path / "two")
    assert (p / "typings/a.pyi").exists() and (p / "typings").resolve() == (tmp_path / "two/typings/x").resolve()
    assert (tmp_path / "one/mine.txt").exists() and not (tmp_path / "one/typings").exists()
    assert cli.main(["config", "cache_location", str(tmp_path / "conf")]) == 1      # has other things in it
    assert cli.main(["config", "cache_location", "default"]) == 0
    assert (p / "typings/a.pyi").exists() and (tmp_path / "one/typings/x/a.pyi").exists()
