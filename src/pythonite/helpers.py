"""Lists Pythonite's own helpers, for editor stubs, `pythonite show` and the reference docs."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from . import names as N
from .index import Index, Method, PUBLIC, T, show

RUNTIME = Path(__file__).parent / "runtime/pythonite/rt"
CONVERTS = {      # what else is accepted where one of these is expected
    N.MC + "network/chat/Component": ("str",), N.MC + "resources/Identifier": ("str",), N.MC + "world/item/Item": ("str",), N.MC + "world/level/ItemLike": ("str",),
    N.MC + "world/item/ItemStack": ("Item", "str"), N.MC + "world/level/block/Block": ("str",), N.MC + "world/level/block/state/BlockState": ("Block", "str"),
    N.MC + "world/entity/EntityType": ("str",), N.MC + "sounds/SoundEvent": ("str",), N.MC + "world/phys/Vec3": ("BlockPos", "Entity", "tuple"),
    N.MC + "core/BlockPos": ("Vec3", "Entity", "tuple"), N.MC + "core/Holder": ("str",), N.MC + "core/particles/ParticleOptions": ("str",),
}
DEFAULTS = {"null": "None", "true": "True", "false": "False", "net.minecraft.network.chat.Component.empty()": '""'}


@lru_cache(None)
def snake(n: str) -> str:
    """The Python name of a Java member."""
    if n.isupper() or "_" in n:
        return n
    return re.sub(r"(?<=[a-z0-9])([A-Z])|(?<=[A-Z])([A-Z])(?=[a-z])", lambda m: "_" + m[0], n).lower()


@lru_cache
def docs() -> dict:
    """(class, method) -> the comment above it in the Java source."""
    out = {}
    for f in RUNTIME.glob("*.java"):
        for m in re.finditer(r"/\*\*((?:(?!\*/).)*)\*/\s*(?:@\w+(?:\([^)]*\))?\s*)*public (?:static )?(?:final )?(?:<[^(]*?> )?[\w.<>?, \[\]]+? (\w+)\(((?:\([^()]*\)|[^()])*)\)", f.read_text(encoding="utf-8"), re.S):
            args = tuple(re.findall(r"(\w+)(?=,|$)", re.sub(r"@Opt\((?:\"(?:\\.|[^\"])*\")\)|<[^<>]*(?:<[^<>]*>[^<>]*)*>", "", m[3])))
            doc = re.sub(r"\s*\n\s*\*?\s*", " ", m[1]).strip()
            out[f.stem, m[2], args] = doc
            out.setdefault((f.stem, m[2]), doc)
    return out


def default(m: Method, i: int):
    d = m.defaults[i] if i < len(m.defaults) else None
    return None if d is None else DEFAULTS.get(d, d.rstrip("fL") if re.match(r"[\d.]+[fL]$", d) else d)


class Helper:
    """player.tell(message), world.time and the rest."""
    def __init__(self, cls_: str, m: Method):
        self.cls, self.m, self.on = cls_, m, m.params[0] if m.params else None
        self.prop = m.name[4:] if re.match(r"[gs]et_", m.name) and m.name != "set_on_fire" and len(m.params) == (1 if m.name[0] == "g" else 2) else None
        self.name = self.prop or m.name
        self.doc = docs().get((cls_, m.name, tuple(m.names)), docs().get((cls_, m.name), ""))

    def signature(self, typed=True) -> str:
        if self.prop:
            return self.name
        out = []
        for i, p in enumerate(self.m.params[1:], 1):
            s = self.m.names[i]
            if typed:
                s += ": " + show(p).replace("ItemLike", "Item").replace("Component", "Text").replace("Level", "World").replace("Supplier", "Callable")
            d = default(self.m, i)
            out.append(s + (f" = {d}" if typed and d is not None else f"={d}" if d is not None else ""))
        return f"{self.name}({', '.join(out)})"


def helpers(ix: Index, classes=("Easy", "EasyClient", "EasyTest")) -> list[Helper]:
    out = []
    for c in classes:
        for ms in ix.get(N.RT + c).methods.values():
            for m in ms:
                if m.static and m.flags & PUBLIC and m.params and m.name not in HIDDEN and (N.RT + c, m.name) not in N.FUNCTIONS.values():
                    out.append(Helper(c, m))
    return out


HIDDEN = {"run_test", "init", "key", "hud", "everyTick", "receive", "send"}


def fits(ix: Index, t: T, h: Helper) -> bool:
    return h.on.kind == "class" and ix.is_sub(t, h.on.name)
