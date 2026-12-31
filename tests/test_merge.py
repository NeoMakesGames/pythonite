"""Type files for a mod with several Minecraft versions say what is not in all of them."""
import pytest

from pythonite.stubs import write

from conftest import MCS, toolchain


@pytest.fixture(scope="module")
def typings(tmp_path_factory):
    if not {"26.3", "26.4.1"} <= set(MCS):
        pytest.skip("only some versions are tested")
    out = tmp_path_factory.mktemp("t") / "typings"
    write([("26.3", toolchain("26.3").index), ("26.4", toolchain("26.4.1").index)], out)
    return out


def part(typings, pkg, name):
    text = (typings / pkg / "__init__.pyi").read_text(encoding="utf-8")
    return text[text.index(f"\nclass {name}"):].split("\nclass ", 2)[1]


def test_every_file_is_python(typings):
    for p in typings.rglob("*.pyi"):
        compile(p.read_text(encoding="utf-8"), str(p), "exec")


def test_classes(typings):
    assert '"""Only in Minecraft 26.3. In 26.4 it is in net.minecraft.client.renderer.pipeline."""' in part(typings, "net/minecraft/client/renderer", "RenderPipelines:")
    assert '"""Only in Minecraft 26.4. In 26.3 it is in net.minecraft.client.renderer."""' in part(typings, "net/minecraft/client/renderer/pipeline", "RenderPipelines:")
    assert "Only in Minecraft 26.3." in part(typings, "net/minecraft/world/level/block", "SoundType")
    assert "Minecraft 26" not in part(typings, "net/minecraft/core", "Direction(").split("class ")[0].split("\n    def")[0]


def test_methods(typings):
    s = part(typings, "net/minecraft/client/gui/screens", "Screen(")
    # the description comes after the versions
    note = '"""Differs: 26.3 (gui, mouse_x, mouse_y, a); 26.4 (gui).'
    assert note in s and s.count("def extract_render_state(") == 2 and s.count("@_t.overload\n    def extract_render_state(") == 2
    assert '    def init(self) -> None:\n        """Runs when the screen opens' in s       # the same in both: no note
    p = part(typings, "net/minecraft/world/item", "Item(")
    assert "def spawn_egg(" in p and "def spawns(" in p


def test_ids_are_those_of_all(typings):
    new = toolchain("26.4.1").index.ids["item"] - toolchain("26.3").index.ids["item"]
    text = (typings / "pythonite/ids.pyi").read_text(encoding="utf-8")
    assert new and all(f'"{x}"' in text for x in new)
