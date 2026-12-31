"""The descriptions of Minecraft's methods and parameters."""
import ast
import re

import pytest
from conftest import toolchain
from pythonite import names as N
from pythonite.explain import FILES, HERE, Notes, docstring, read, written
from pythonite.helpers import helpers, snake
from pythonite.index import T, show
from pythonite.project import KNOWN


@pytest.fixture(scope="module")
def notes(tc):
    return Notes(tc.index)


def test_every_file_can_be_read():
    assert set(written()) == set(FILES)
    with pytest.raises(ValueError, match="x line 2"):
        read("# a.B\n   wrong", "x")


def names_of(full, every, own):
    """member -> its parameters, in all versions"""
    p, out = full.split("."), {}
    for ix in every:
        for i in range(1, len(p)):
            if not ix.get(n := "/".join(p[:i]) + "/" + "$".join(p[i:])):
                continue
            for x in ix.walk(T("class", n)):
                c = ix.get(x.name)
                for f in c.fields if c else ():
                    out.setdefault(snake(f), set())
                for k, ms in c.methods.items() if c else ():
                    if k != "<init>" or x.name == n:
                        out.setdefault("init" if k == "<init>" else snake(k), set()).update(snake(a) for m in ms for a in m.names)
                for k, ps in own.get(x.name, {}).items():
                    out.setdefault(k, set()).update(ps)
    return out


def test_what_is_described_exists():
    """A description of something that Minecraft renamed would never be seen."""
    every, own, bad = [toolchain(v).index for v in KNOWN], {}, []
    for h in helpers(every[-1]):
        own.setdefault(h.on.name, {}).setdefault(h.name, set()).update(h.m.names)
    api = {c.name: {("init" if f.name == "__init__" else f.name): {a.arg for a in (*f.args.args, *f.args.kwonlyargs)} for f in c.body if isinstance(f, ast.FunctionDef)}
           for c in ast.parse(re.sub(r"#[\w.]+#", "1", (HERE.parent / "api.pyi").read_text(encoding="utf-8").replace("#EVENTS#", ""))).body if isinstance(c, ast.ClassDef)}
    functions = {k: {a for m in every[-1].get(c).methods[n] for a in m.names} for k, (c, n) in N.FUNCTIONS.items()}
    for file in ("easy", "minecraft"):
        for cls, rows in written()[file].items():
            if cls == "*":
                continue
            have = functions if cls == "pythonite" else api[cls.rpartition(".")[2]] if cls.startswith("pythonite.") and not cls.startswith("pythonite.rt.") else names_of(cls, every, own)
            for (name, form), note in rows.items():
                bad += [f"{cls}.{name}({x})" for x in (*note.params, *(form or ())) if x not in have.get(name, ())] if name in have or not name else [f"{cls}.{name}"]
            if not have:
                bad.append(cls)
    assert not bad


def test_names_in_the_text_exist():
    """SoundEvents.BAT_HURT and the like: in every version, or the text says where not."""
    text = "\n".join((HERE / f"{f}.txt").read_text(encoding="utf-8") for f in ("easy", "minecraft"))
    every, bad = [toolchain(v).index for v in KNOWN], []
    for c, f in sorted(set(re.findall(r"\b([A-Z]\w+(?:\.[A-Z]\w*[a-z]\w*)*)\.([A-Z][A-Z0-9_]+|[a-z]\w+)\b", text)) - {("BLOCK", "default_block_state"), ("Dino", "create"), ("EntityType", "COW"), ("EntityTypes", "COW")}):
        for v, ix in zip(KNOWN, every):
            up = [ix.get(x.name) for n in ix.by_simple_name(c.rpartition(".")[2]) if n.startswith(("net/", "com/mojang/")) for x in ix.walk(T("class", n))]
            if not any(f in map(snake, (*i.fields, *i.methods)) for i in up if i):
                bad.append(f"{c}.{f} in {v}")
    assert not bad


def test_glossary():
    """The words under # * are used somewhere."""
    have = set()
    for ix in (toolchain(v).index for v in KNOWN):
        for n in ix.names():
            if n.startswith(("net/", "com/mojang/")):
                for m in (m for ms in ix.get(n).methods.values() for m in ms):
                    for a, t in zip(m.names, m.params):
                        t = show(t).split("[")[0]
                        have |= {(x, y) for x in (snake(a), "any") for y in (t, t.rpartition(".")[2])}
    assert not [k for k in Notes(ix).words if k not in have]


def test_everything_easy_is_described(tc, notes):
    for h in helpers(tc.index):
        if h.prop and h.m.name[0] == "s":
            continue
        assert notes.helper(h).text, h.signature()


def method(notes, cls, name, n=0):
    cls = N.MC + cls
    return notes.method(cls, notes.ix.get(cls).methods[name][n])


def test_written_and_worked_out(notes):
    n = method(notes, "world/entity/ai/goal/GoalSelector", "addGoal")
    assert n.text.startswith("Adds something") and "Lower numbers win" in n.params["prio"] and "add_goal(2," in n.text
    # written once for the parent, seen in the child
    assert method(notes, "world/entity/monster/zombie/Zombie", "registerGoals").text == method(notes, "world/entity/Mob", "registerGoals").text != ""
    # nobody wrote about this one: the game's code says who uses it
    assert re.search(r"Used by .+\.", method(notes, "world/entity/Entity", "canInteractWithLevel").text)
    assert notes.attribute(N.MC + "world/entity/monster/zombie/Zombie", "DROWNING_CONVERSION_TICKS", "DROWNING_CONVERSION_TICKS").text == "= 300"
    assert method(notes, "core/Direction", "values").text == "All of them, in order."


def test_docstring():
    text = docstring('A \\ and """ and "', {"a": "x"}, "  ")
    assert ast.literal_eval("\n".join(text).strip())
    assert docstring('ends with "', {}, "") == ['"""ends with " """'] and docstring("", {}, "") == []
    assert "\n".join(docstring("Does.\nf(1)", {"n": "how many"}, "")) == '"""Does.\n\nArgs:\n    n: how many\n\n```python\nf(1)\n```\n"""'


def test_values_are_not_overstated():
    from pythonite.explain import Fact
    f = lambda passed: Fact("0", "0", "", "", passed).passed(0, "x")
    assert f("0=3/3\x030\x043") == "The game uses 0."
    assert f("0=8/12\x030.0\x048") == "Where the game writes a number here, it is 0.0."
    assert f("0=4/4\x031\x043\x034\x041") == "The game uses 1 or 4."
    assert f("0=5/9\x03True\x043\x03False\x042") == "Of 9 times, the game passes True in 3 and False in 2."
    assert f("0=2/2\x03True\x042") == "The game passes True (all 2 times)."
