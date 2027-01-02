"""Fills the tables of docs/reference.md from the code, so they are never out of date.

The text lives in docs/reference.md itself, between <!-- NAME --> and <!-- /NAME --> marks.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pythonite import names as N                                            # noqa: E402
from pythonite.decls import SOUNDS                                          # noqa: E402
from pythonite.helpers import default, docs, helpers                                 # noqa: E402
from pythonite.explain import Notes                                     # noqa: E402
from pythonite.index import BOOL, PUBLIC, T, show, simple                   # noqa: E402
from pythonite.project import KNOWN, LOADER, LAST                 # noqa: E402
from pythonite.toolchain import Toolchain                                   # noqa: E402

FRIENDLY = {"Level": "World", "ServerLevel": "World", "BlockGetter": "World", "LevelWriter": "World", "MinecraftServer": "Server", "CommandSourceStack": "CommandSource",
            "GuiGraphicsExtractor": "Gui", "GameTestHelper": "Test", "ServerPlayer": "Player", "EntityType": "EntityType", "Component": "Text", "ItemLike": "Item"}


def nice(s):
    s = re.sub(r"Holder\[(\w+)\]", lambda m: {"MobEffect": "Effect"}.get(m[1], m[1]), s)
    s = re.sub(r"Class\[T\]", "a class", s).replace("[unknown]", "").replace("EntityType[T]", "EntityType").replace("Fn.A0", "function").replace("ParticleOptions", "Particle").replace("SoundEvent", "Sound")
    for a, b in FRIENDLY.items():
        s = re.sub(rf"\b{a}\b", b, s)
    return s.replace("|", "\\|")


def handlers(ix, c):
    out = ["| | Values |", "|---|---|"]
    for n, f in ix.get(N.RT + c).fields.items():
        if n.startswith("on_"):
            out.append(f"| `{n}` | {', '.join(f'`{x}`' for x in ix.functional(f.type).names)} |")
    return "\n".join(out)


def events(ix):
    out = ["| | Values | |", "|---|---|---|"]
    for n, ms in ix.get(N.RT + "Events").methods.items():
        if ms[0].static and ms[0].flags & PUBLIC:
            f = ix.functional(ms[0].params[0])
            doc = docs().get(("Events", n), "")
            stop = "*can stop it.* " if f.ret == BOOL else ""
            out.append(f"| `{n}` | {', '.join(f'`{x}`' for x in f.names)} | {stop}{'' if 'return False' in doc or 'Return False' in doc else doc} |")
    return "\n".join(out)


def menu(ix):
    notes, out = Notes(ix), ["| | |", "|---|---|", "| `menu.player` | who has it open |"]
    for ms in ix.get(N.RT + "Menu").methods.values():
        for m in ms:
            if m.name != "<init>" and m.flags & PUBLIC:
                ps = ", ".join(n + (f" = {d}" if (d := default(m, i)) is not None else "") for i, n in enumerate(m.names))
                out.append(f"| `menu.{m.name}({ps})` | {notes.method(N.RT + 'Menu', m).short} |")
    return "\n".join(out)


def helper_tables(ix):
    order, out = ["Player", "LivingEntity", "Entity", "World", "Server", "BlockPos", "Vec3", "ItemStack", "Item", "Block", "EntityType", "CommandSource", "Gui", "Screen", "Test"], []
    rows = {}
    hs = [h for h in helpers(ix) if h.on.kind == "class"]
    for h in hs:
        who = FRIENDLY.get(simple(h.on.name), simple(h.on.name))
        pair = [x for x in hs if x.prop == h.prop and x.prop and x.on.name == h.on.name]
        if h.prop and h.m.name[0] == "s" and len(pair) > 1:
            continue
        can = " *Can be set.*" if h.prop and any(x.m.name[0] == "s" for x in pair) else ""
        sig = nice(h.signature()) + (f" -> {nice(show(h.m.ret))}" if h.m.ret.name != "void" else "")
        row = f"| `{sig}` | {h.doc}{can} |"
        if row not in rows.setdefault(who, []) and not (h.prop and any(f"`{h.name} ->" in r for r in rows[who])):
            rows[who].append(row)
    assert set(rows) <= set(order), set(rows) - set(order)
    for w in order:
        out += [f"### {w}", "", "| | |", "|---|---|", *rows[w], ""]
    return "\n".join(out).rstrip()


def pen(ix):
    notes, out = Notes(ix), ["| | |", "|---|---|", "| `pen.age` | ticks with decimals; for an entity since it appears in your game, for a block the world\'s game time |"]
    for ms in ix.get(N.RT + "Pen").methods.values():
        for m in ms:
            if m.name != "<init>":
                ps = ", ".join(n + (f" = {d}" if (d := default(m, i)) is not None else "") for i, n in enumerate(m.names))
                note = notes.method(N.RT + "Pen", m)
                out.append(f"| `pen.{m.name}({ps})` | {note.short} |")
    return "\n".join(out)


def fill(text, ix):
    for k, v in {"SOUNDS": ", ".join(f'`"{s}"`' for s in SOUNDS), "ITEM_HANDLERS": handlers(ix, "EasyItem"), "BLOCK_HANDLERS": handlers(ix, "EasyBlock"),
                 "ENCHANTMENT_HANDLERS": handlers(ix, "EasyEnchantment"),
                 "LIQUID_HANDLERS": handlers(ix, "EasyLiquid"),
                 "EVENTS": events(ix), "HELPERS": helper_tables(ix), "PEN": pen(ix), "MENU": menu(ix)}.items():
        nl = "" if k == "SOUNDS" else "\n"
        text = re.sub(rf"#{k}#|<!-- {k} -->.*?<!-- /{k} -->", lambda m: f"<!-- {k} -->{nl}{v}{nl}<!-- /{k} -->", text, flags=re.S)
    return text


if __name__ == "__main__":
    p = ROOT / "docs/reference.md"
    p.write_text(fill(p.read_text(encoding="utf-8"), Toolchain(LAST, LOADER, KNOWN[LAST]).index), encoding="utf-8")
