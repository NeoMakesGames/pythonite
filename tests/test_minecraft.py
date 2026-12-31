"""One mod for several Minecraft versions."""
import ast
import json
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

from pythonite import builder, cli, project
from pythonite.builder import build
from pythonite.errors import CompileError, PythoniteError
from pythonite.project import KNOWN, LOADER, NEWEST, Project
from pythonite.versioned import decide
from pythonite.versions import compare, java_for

from conftest import MCS, toolchain


def left(code, mc="26.4.1"):
    return ast.unparse(decide(ast.parse("from pythonite import MINECRAFT\n" + code), mc)).partition("\n")[2].strip()


def test_compare():
    assert compare("26.4.1", "==", "26.4") and compare("26.4.1", "<=", "26.4") and not compare("26.4.1", ">", "26.4")
    assert compare("26.4", "<", "26.4.1") and compare("26.10", ">", "26.9") and compare("26.3", "!=", "26.4") and compare("26.3", "==", "26.3.0")


@pytest.mark.parametrize("test, ok", [
    ('MINECRAFT >= "26.4"', True), ('MINECRAFT < "26.4"', False), ('"26.3" <= MINECRAFT', True), ('"26.3" <= MINECRAFT < "26.4"', False),
    ('MINECRAFT in ("26.2", "26.4")', True), ('MINECRAFT not in ["26.4"]', False), ('not MINECRAFT == "26.3"', True),
    ('MINECRAFT == "26.3" or MINECRAFT == "26.4"', True), ('MINECRAFT > "26.1" and MINECRAFT < "26.3"', False)])
def test_conditions(test, ok):
    assert left(f"if {test}:\n    a()\nelse:\n    b()") == ("a()" if ok else "b()")
    assert left(f"x = 1 if {test} else 2") == f"x = {1 if ok else 2}"


def test_only_this_version_is_left():
    assert left('if MINECRAFT < "26.2":\n    a()\nelif MINECRAFT < "26.4":\n    b()\nelse:\n    c()\nd()') == "c()\nd()"
    assert left('if MINECRAFT < "26.4" and x:\n    a()') == ""
    assert left('if MINECRAFT >= "26.4" and x:\n    a()') == "if x:\n    a()"
    assert left('if x and MINECRAFT < "26.4":\n    a()') == "if x and False:\n    a()"
    assert left('def f():\n    if MINECRAFT < "26.4":\n        a()') == "def f():\n    pass"
    assert left('def f():\n    if MINECRAFT >= "26.4":\n        return a()\n    return b()') == "def f():\n    return a()"
    assert left('class A:\n    if MINECRAFT < "26.4":\n        x = 1\n    else:\n        y = 2') == "class A:\n    y = 2"
    assert left('for i in y:\n    if MINECRAFT < "26.4":\n        a()') == "for i in y:\n    pass"
    assert left("print(MINECRAFT)") == "print('26.4.1')"
    assert "MINECRAFT" in ast.unparse(decide(ast.parse('if MINECRAFT < "26.4":\n    a()'), "26.3"))      # not imported, so not ours


@pytest.mark.parametrize("code, says", [
    ("if MINECRAFT >= 26.4:\n    a()", 'compared with a version'), ("if MINECRAFT > x:\n    a()", "compared with a version"),
    ('MINECRAFT = "26.3"', "can't be changed"), ("if MINECRAFT is x:\n    a()", "can be compared with"),
    ("@python\ndef f():\n    return MINECRAFT", "outside the game")])
def test_mistakes(code, says):
    with pytest.raises(CompileError, match=says):
        left(code)


def test_java_helpers():
    t = "a\n//#if < 26.4\nb\n//#else\nc\n//#end\nd"
    assert java_for(t, "26.3").split() == ["a", "b", "d"] and java_for(t, "26.4.1").split() == ["a", "c", "d"]
    assert java_for(t, "26.3").count("\n") == t.count("\n")


def toml(folder, text) -> Project:
    (folder / "pythonite.toml").write_text('id = "doc"\n' + text, encoding="utf-8")
    return Project.load(folder)


def test_settings(tmp_path):
    p = toml(tmp_path, 'minecraft = ["26.4", "26.1.2", "26.4.1"]\nfabric_api = "0.99.0+26.1.2"')
    assert [(v.minecraft, v.loader, v.fabric_api) for v in p.versions] == [("26.1.2", LOADER, "0.99.0+26.1.2"), ("26.4.1", LOADER, KNOWN["26.4.1"])]
    assert p.main.jar.name == "doc-1.0.0+26.4.jar" and p.main.run == tmp_path / "run/26.4" and p.pick("26.1").minecraft == "26.1.2"
    with pytest.raises(PythoniteError, match='not made for Minecraft 26.3.*\n\nminecraft = ."26.1.2", "26.4", "26.3".'):
        p.pick("26.3")
    one = toml(tmp_path, 'minecraft = "26.3"\nloader = "0.19.0"\nfabric_api = "0.1.0+special"').main
    assert (one.loader, one.fabric_api, one.jar.name, one.run) == ("0.19.0", "0.1.0+special", "doc-1.0.0.jar", tmp_path / "run")
    assert toml(tmp_path, "").main.minecraft == "26.3"
    for bad, says in (('minecraft = 26.3', "text in quotes or a list"), ("minecraft = [26.3]", "versions in quotes"), ("minecraft = []", "versions in quotes"), ('minecraft = "1.21.4"', "26.1 and newer")):
        with pytest.raises(PythoniteError, match=says):
            toml(tmp_path, bad).versions


def test_libraries_for_each_version(tmp_path):
    p = toml(tmp_path, 'minecraft = ["26.3", "26.4.1"]\n[libraries]\nall = ["a.jar"]\n"26.4" = ["b.jar"]')
    assert [v.libraries for v in p.versions] == [["a.jar"], ["a.jar", "b.jar"]]
    with pytest.raises(PythoniteError, match="libraries"):
        toml(tmp_path, '[libraries]\nnew = ["b.jar"]').versions


def test_other_versions_are_looked_up_once(tmp_path, monkeypatch):
    class Web:
        def newest(self, v):
            return "26.7.2"

        def fabric(self, mc):
            return "0.30.0", "0.200.0+26.7.2"

        def patches(self, mc):
            return {"26.7": "0.190.0+26.7"}
    monkeypatch.setenv("PYTHONITE_HOME", str(tmp_path))
    (tmp_path / "versions").mkdir()
    monkeypatch.setattr(project, "Versions", Web)
    assert project.fabric_for("26.7") == ("26.7.2", "0.30.0", "0.200.0+26.7.2", {"26.7": "0.190.0+26.7"})
    monkeypatch.setattr(project, "Versions", None)
    assert project.fabric_for("26.7")[3] and project.fabric_for("26.7.2") == ("26.7.2", "0.30.0", "0.200.0+26.7.2", {})


CODE = '''
from pythonite import *
if MINECRAFT >= "26.4":
    from net.minecraft.world.level.block.sounds import BlockSoundSets
else:
    from net.minecraft.world.level.block import SoundType

mod = Mod()
GEM = mod.item("gem")
WHICH = MINECRAFT


@mod.command
def which():
    if MINECRAFT < "26.4":
        return str(SoundType.WOOD)
    return str(BlockSoundSets.WOOD)
'''
WRONG = CODE.replace('''    if MINECRAFT < "26.4":
        return str(SoundType.WOOD)
    return str(BlockSoundSets.WOOD)''', "    return str(SoundType.WOOD)")


@pytest.mark.skipif(len(MCS) < 4, reason="only some versions are tested")
def test_one_jar_for_each_version(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "write_stubs", lambda *a, **k: None)
    real = builder.Toolchain

    def without_26_4(mc, *a):       # or a computer that can download 26.4 checks it, and then promises it too
        if mc == "26.4":
            raise PythoniteError("26.4 is not downloaded")
        return real(mc, *a)
    monkeypatch.setattr(builder, "Toolchain", without_26_4)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "src").mkdir()
    main = tmp_path / "src/main.py"
    main.write_text(CODE, encoding="utf-8")
    toml(tmp_path, 'minecraft = ["26.3", "26.4"]')
    assert cli.main(["build"]) == 0
    for mc, accepts in (("26.3", "~26.3"), ("26.4", "~26.4.1")):       # 26.4 is not downloaded here, so it is not promised
        with zipfile.ZipFile(tmp_path / f"build/doc-1.0.0+{mc}.jar") as z:
            assert json.loads(z.read("fabric.mod.json"))["depends"]["minecraft"] == accepts
    main.write_text(WRONG + "\n\nx: int = nothing\n", encoding="utf-8")
    capsys.readouterr()
    assert cli.main(["build"]) == 1
    e = capsys.readouterr().err
    assert "`nothing`" in e and "(only on Minecraft 26.4)" in e and "2 errors. Nothing was built." in e and e.count("nothing`") == 1
    main.write_text(WRONG, encoding="utf-8")
    assert cli.main(["build"]) == 1
    assert "Built only for Minecraft 26.3." in capsys.readouterr().err
    assert cli.main(["build", "--mc", "26.3"]) == 0
    assert cli.main(["build", "--mc", "26.2"]) == 1


def test_new_mods(tmp_path, monkeypatch):
    assert Project(tmp_path, minecraft=NEWEST).main.minecraft == list(KNOWN)[-1]
    assert project.groups() == [("26.4", "26.4 and 26.4.1"), ("26.3", ""), ("26.2", ""), ("26.1", "26.1, 26.1.1 and 26.1.2")]
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "write_stubs", lambda *a, **k: None)
    assert cli.main(["new", "One", "--mc", "26.1, 26.4"]) == 0 and 'minecraft = ["26.1", "26.4"]' in (tmp_path / "one/pythonite.toml").read_text()
    monkeypatch.setattr("pythonite.ask.can_ask", lambda: True)
    monkeypatch.setattr("pythonite.ask.keys", lambda: (k for k in ("space", "enter", "down", "space", "up", "up", "space", "enter")))
    assert cli.main(["template", "Gem Tools", "Two"]) == 0 and 'minecraft = ["26.1", "26.3"]' in (tmp_path / "two/pythonite.toml").read_text()
    assert cli.main(["new", "Three", "--mc", "1.21"]) == 1 and not (tmp_path / "three").exists()


def test_templates_are_listed_in_groups(tmp_path, monkeypatch, capsys):
    for d, text in {"a": "Loose\nno group", "b": "Screen\nb\ngroup: Screens and containers", "c": "Own\nc\ngroup: Zoo",
                    "d": "Wand\nd\ngroup: Items and blocks"}.items():
        (tmp_path / "templates" / d).mkdir(parents=True)
        (tmp_path / "templates" / d / "about.txt").write_text(text + "\n", encoding="utf-8")
    monkeypatch.setattr(cli, "HERE", tmp_path)
    assert cli.main(["template"]) == 0
    out = capsys.readouterr().out
    assert [n for n in cli.templates()] == ["Wand", "Screen", "Own", "Loose"]
    assert "Items and blocks\n  Wand    d\n\nScreens and containers\n  Screen  b\n\nZoo\n  Own     c\n\nOther\n  Loose   no group\n" in out


def test_patches():
    """A mod for "26.4" is checked against every 26.4."""
    v = Project(Path("."), minecraft=["26.1", "26.4.1"]).versions
    assert [(x.label, x.minecraft, list(x.older), x.accepts) for x in v] == [("26.1", "26.1.2", ["26.1", "26.1.1"], "~26.1.2"), ("26.4.1", "26.4.1", [], "~26.4.1")]
    v = Project(Path("."), minecraft=["26.4.0", "26.4.1"]).versions
    assert [(x.label, x.minecraft, x.accepts) for x in v] == [("26.4.0", "26.4", "26.4"), ("26.4.1", "26.4.1", "~26.4.1")]
    with pytest.raises(CompileError, match="for every 26.4"):
        decide(ast.parse('from pythonite import MINECRAFT\nif MINECRAFT >= "26.4.1":\n    a()'), "26.4", True)
    assert Project(Path("."), minecraft="26.1").pick("26.1.1").label == "26.1"


@pytest.mark.skipif(len(MCS) < 4, reason="only some versions are tested")
def test_a_jar_promises_only_what_fits(tmp_path, monkeypatch):
    """26.3 plays the part of an older patch of 26.4.1."""
    from pythonite.toolchain import Toolchain
    start = "from pythonite import *\nmod = Mod()\nGEM = mod.item('gem')\n@GEM.on_use\ndef f(player):\n    player.heal(1)\n"
    p = tmp_path / "src/main.py"
    p.parent.mkdir()
    p.write_text(start, encoding="utf-8")
    line = lambda: replace(toml(tmp_path, 'minecraft = "26.4.1"').main, older={"26.3": KNOWN["26.3"]}, label="26.4")
    b = build(line(), toolchain("26.4.1"))
    assert b.since == "26.4.1" and "how recipes" in b.problem
    monkeypatch.setattr(Toolchain, "packs", (1, 1))
    b = build(line(), toolchain("26.4.1"))
    assert (b.since, b.problem) == ("26.3", "")
    with zipfile.ZipFile(b.jar) as z:
        assert json.loads(z.read("fabric.mod.json"))["depends"]["minecraft"] == "~26.3"
    for more, why in (("mod.block('box', sound='wood')\n", "BlockSoundSets"),                                                     # a class
                      ("class S(Screen):\n    def extract_render_state(self, gui):\n        pass\n", "Screen.extractRenderState"),     # a method it replaces
                      ("@mixin(LivingEntity, 'aiStep')\ndef g(self):\n    pass\n", "LivingEntity.aiStep (changed by a mixin)")):
        p.write_text(start + more, encoding="utf-8")
        b = build(line(), toolchain("26.4.1"))
        assert b.since == "26.4.1" and why in b.problem, b.problem
    assert "{{minecraft}}" in (Path(cli.__file__).parent / "templates/new/pythonite.toml").read_text(encoding="utf-8")
