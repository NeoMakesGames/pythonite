"""What Minecraft's methods and their parameters are for. The game itself has no descriptions, so they come from, best first:

    notes/easy.txt and notes/minecraft.txt   written for Pythonite
    notes/fabric.txt                         from Fabric API's source (Apache License 2.0)
    notes/parchment.txt                      from the Parchment project (CC0)
    facts                                    what the game's own code shows: who calls it, which values it passes

The notes look like this. A class is a line with #, a member starts the line, a parameter is indented:

    # net.minecraft.world.entity.ai.goal.GoalSelector: Decides which goal a creature follows.
    add_goal: Adds something for this creature to do.
      priority: Lower numbers win.

`name(a, b):` is only for the form with those parameters, and `init` is the constructor. Under `# *`, `name Type: text`
describes a parameter wherever it has that name and type, and `any Type: text` wherever nothing else is known.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .helpers import snake
from .index import Index, T, show, simple

HERE = Path(__file__).parent / "notes"
FILES = ("easy", "minecraft", "fabric", "parchment")


@dataclass
class Note:
    text: str = ""
    params: dict = field(default_factory=dict)
    source: str = ""

    def lines(self) -> list[str]:
        """For the terminal."""
        head, *code = self.text.split("\n")
        wide = max(map(len, self.params), default=0)
        return [head] * bool(head) + [f"  {k:<{wide}}  {v}" for k, v in self.params.items()] + [f"    {c}" for c in code]

    @property
    def short(self) -> str:
        """The first sentence, if somebody wrote one."""
        s = self.text.split("\n")[0] if self.source or self.text[:2] == "= " else ""
        return re.split(r"(?<=[.!?]) (?=[A-Z])", s)[0]

    def add(self, text: str):
        """Puts a sentence after the text, before the example."""
        head, n, code = self.text.partition("\n")
        self.text = f"{head} {text}".strip() + n + code


def docstring(text: str, params: dict, ind: str) -> list[str]:
    """In the form that editors understand best: they show a parameter's line while you type it.

    The first line of `text` is a sentence, the others are an example."""
    text = text.replace("\\", "\\\\").replace('"""', "'" * 3)
    params = {k: v.replace("\\", "\\\\").replace('"""', "'" * 3) for k, v in params.items()}
    head, *code = text.split("\n")
    if not code and not params:
        return [f'{ind}"""{head}{" " * head.endswith(chr(34))}"""'] if head else []
    out = [head]
    if params:
        out += ["", "Args:", *(f"    {k}: {v}" for k, v in params.items())]
    if code:
        out += ["", "```python", *code, "```"]
    if not head:
        out = out[1:]
    return [f'{ind}"""{out[0]}', *(ind + l if l else "" for l in out[1:]), f'{ind}"""']


def read(text: str, source: str = "") -> dict:
    """class -> {(name, parameters or None): Note}; the class itself is under ("", None)"""
    out, cur, note, last = {}, {}, None, ""
    for n, l in enumerate(text.splitlines(), 1):
        if not l.strip() or l.startswith("##"):
            continue
        if l.startswith("# "):
            name, _, about = l[2:].partition(": ")
            cur = out.setdefault(name.strip(), {})
            note = cur[("", None)] = Note(about, {}, source)
        elif l[0] != " ":
            m = re.match(r"(\w+(?: [\w.]+)?)(\([\w, ]*\))?:(?: |$)(.*)", l)
            if not m:
                raise ValueError(f"{source} line {n}: {l}")
            k = m[1], tuple(re.findall(r"\w+", m[2])) if m[2] else None
            note = cur[k] = Note(m[3], {}, source)
        elif l.startswith("  > "):
            note.text += ("\n" if note.text else "") + l[4:]
        else:
            m = re.match(r"  (\w+): (.*)", l)
            if not m:
                raise ValueError(f"{source} line {n}: {l}")
            note.params[m[1]] = m[2]
    return out


@lru_cache
def written() -> dict:
    return {f: read((HERE / f"{f}.txt").read_text(encoding="utf-8"), f) for f in FILES if (HERE / f"{f}.txt").exists()}


def count(n: int, what: str) -> str:
    return f"{n} {what}{'s' * (n != 1)}"


class Notes:
    def __init__(self, ix: Index):
        self.ix = ix
        self.files = [v for k, v in written().items() if k != "easy"]       # the game's methods
        self.easy = written().get("easy", {})                               # Pythonite's own
        self.ups, self.found = {}, {}
        self.words = {}
        for f in written().values():
            for (k, _), v in f.get("*", {}).items():
                if " " in k:
                    self.words[tuple(k.split())] = v.text

    # -- finding
    def find(self, full: str, name: str, names: tuple) -> Note | None:
        """The note for one method (or field: names is None), from its class or the nearest parent that has one."""
        if (full, name, names) in self.found:
            return self.found[full, name, names]
        got = self.found[full, name, names] = self.look(full, name, names)
        return got

    def look(self, full, name, names):
        if full not in self.ups:
            self.ups[full] = [x.name.replace("/", ".").replace("$", ".") for x in self.ix.walk(T("class", full))]
        ups = self.ups[full][:1] if name == "init" else self.ups[full]
        best, other = None, name[4:] if name.startswith("get_") else f"get_{name}"      # mob.target and mob.get_target()
        for f in [self.easy] if full.startswith("pythonite/") else self.files:
            for up in ups:
                c = f.get(up)
                if c is None:
                    continue
                hit = c.get((name, names)) or c.get((name, None)) or (names in (None, ()) and c.get((other, None)))
                if hit and best is None:
                    best = hit
                if hit and best and hit is not best and best.text and any(p not in best.params for p in hit.params):
                    best = Note(best.text, {**hit.params, **best.params}, best.source)
            if best and best.text:
                return best
        return best

    def helper(self, h) -> Note:
        """For one of Pythonite's own: player.tell and the others."""
        names = tuple(h.m.names[1:])
        c = self.easy.get(h.on.name.replace("/", ".").replace("$", "."), {})
        got = c.get((h.name, names)) or c.get((h.name, None)) or Note()
        return self.own(got, h.doc, names, h.m.params[1:])

    def function(self, name: str, m, doc="") -> Note:
        """For sleep, open_screen and the others."""
        return self.own(self.easy.get("pythonite", {}).get((name, None), Note()), doc, tuple(m.names), m.params)

    def own(self, got, doc, names, types) -> Note:
        params = {k: v for k, v in got.params.items() if k in names}
        for n, t in zip(names, types):
            if n not in params and (w := self.word(n, t)):
                params[n] = w
        return Note(got.text or doc, {n: params[n] for n in names if n in params}, "easy")

    def word(self, name, t) -> str:
        ty = show(t).split("[")[0]
        return self.words.get((name, ty)) or self.words.get((name, ty.rsplit(".", 1)[-1])) or self.words.get((name, "any")) or self.words.get(("any", ty)) or self.words.get(("any", ty.rsplit(".", 1)[-1]), "") if t.kind != "prim" else self.words.get((name, ty), "")

    def about(self, full: str) -> str:
        for f in (*self.files, self.easy):
            c = f.get(full.replace("/", ".").replace("$", "."))
            if c and c[("", None)].text:
                return c[("", None)].text
        i, who = self.ix.get(full), {}
        for m in i.methods.get("<init>", ()) if i else ():
            f = self.fact(full, m.name + m.desc)
            for x in f.users[1] if f else ():
                c, _, by = x.partition("\1")
                if c != full:
                    who[simple(c) if by in ("<init>", "<clinit>") else f"{simple(c)}.{snake(by)}"] = max(f.users[0], len(who) + 1)
        return f"Made or extended by {listed(list(who)[:3], max(who.values()))}." if who else ""

    def method(self, full: str, m, start=0) -> Note:
        name = "init" if m.name == "<init>" else snake(m.name)
        names = tuple(snake(x) for x in m.names)[start:]
        got = self.find(full, name, names)
        out = Note(got.text if got else "", dict(got.params) if got else {}, got.source if got else "")
        out.params = {k: v for k, v in out.params.items() if k in names}
        fact = self.fact(full, m.name + m.desc)
        for i, n in enumerate(names):
            if n not in out.params:
                t = m.params[i + start]
                w = [x for x in (self.word(n, t),) if x]
                extra = fact.passed(i + start, n) if fact and not (w and t.kind != "prim") else ""
                can = "Can be None." if fact and i + start in fact.none and not (w and "None" in w[0]) else ""
                text = " ".join(filter(None, (*w, can, extra)))
                if text:
                    out.params[n] = text
            elif fact and i + start in fact.none and "None" not in out.params[n]:
                out.params[n] += " Can be None."
        if fact:
            if -1 in fact.none and "None" not in out.text:
                out.add("The result can be None.")
            if not got or not got.text:
                out.add(self.enum(full, m) or fact.sentence(full, name))
        if not out.text and name != "init":
            out.text = self.enum(full, m) or self.parent(full, m)
        out.params = {n: out.params[n] for n in names if n in out.params}
        return out

    def parent(self, full: str, m) -> str:
        """Nothing is known about this one, but it replaces a method that others call."""
        top, users = None, ""
        for x in list(self.ix.walk(T("class", full)))[1:]:
            i = self.ix.get(x.name)
            for o in i.methods.get(m.name, ()) if i and not m.static else ():
                if len(o.params) == len(m.params) and not o.static and (o.desc.partition(")")[0] == m.desc.partition(")")[0] or x.args or i.tparams):
                    top, f = top or x.name, self.fact(x.name, o.name + o.desc)
                    if f and f.users[1] and not users:
                        users = " " + f.sentence(x.name, snake(m.name), False)
        return f"Its own version of {simple(top)}.{snake(m.name)}.{users}" if top else ""

    def enum(self, full: str, m) -> str:
        if getattr(self.ix.get(full).super, "name", "") != "java/lang/Enum":
            return ""
        return {("values", 0): "All of them, in order.", ("valueOf", 1): "The one with this name, written as in MAIN_HAND. An error if there is none."}.get((m.name, len(m.params)), "")

    def attribute(self, full: str, name: str, java: str | None = None) -> Note:
        """For a field, or for a property such as player.health that calls get_health."""
        got = self.find(full, name, None)
        fact = self.fact(full, java) if java else None
        text = got.text if got else ""
        if fact:
            if fact.value and fact.value not in text:
                text = f"= {fact.value}" + (f". {text}" if text else "")
            if -1 in fact.none and "None" not in text:
                text += (" " if text else "") + "Can be None."
            if not got and not fact.value:
                text += (" " if text else "") + fact.sentence(full, name)
        return Note(text.strip(), {}, got.source if got else "")

    def fact(self, full: str, member: str) -> "Fact | None":
        r = self.ix.fact(full, member)
        return Fact(*r) if r else None


class Fact:
    """One line of what PyTool's `facts` found."""
    def __init__(self, users, own, none, value, passed):
        self.users, self.own = self.some(users), self.some(own)
        self.none, self.value, self.values = {int(x) for x in none.split(",") if x}, value, passed

    @staticmethod
    def some(s):
        n, *names = s.split(" ")
        return int(n), names

    def sentence(self, full: str, name: str, own=True) -> str:
        out = []
        n, some = self.users
        if some:
            def who(x):
                c, _, m = x.partition("\1")
                c = simple(c)
                return c if m in ("<init>", "<clinit>") else f"{snake(m)}" if x.startswith(full + "\1") else f"{c}.{snake(m)}"
            out.append(f"Used by {listed([who(x) for x in some][:3], n)}.")
        n, some = self.own
        if some and own:
            out.append(f"{listed([simple(x) for x in some][:3], n)} {'have' if n > 1 else 'has'} {'their' if n > 1 else 'its'} own version.")
        return " ".join(out)

    def passed(self, i: int, name: str) -> str:
        """The values the game itself passes here."""
        for part in self.values.split("\2"):
            k, _, v = part.partition("=")
            if k == str(i):
                break
        else:
            return ""
        (total, _, calls), *v = v.split("\3")[0].partition("/"), *v.split("\3")[1:]
        vals = [(a, int(b)) for a, _, b in (x.partition("\4") for x in v)]
        if {a for a, _ in vals} <= {"True", "False"}:
            if total == calls and len(vals) == 1:
                return f"The game passes {vals[0][0]} (all {total} times)."
            return f"Of {calls} times, the game passes {listed([f'{a} in {b}' for a, b in vals], len(vals))}."
        tidy = lambda a: f"{float(a):.6g}" if len(a) > 8 else a
        nums = [(float(a), tidy(a)) for a, _ in vals if re.fullmatch(r"-?[\d.]+(E-?\d+)?", a)]
        if len(nums) == len(vals):
            lo, hi = min(nums), max(nums)
            if total != calls:      # elsewhere it is worked out
                return f"Where the game writes a number here, it is {lo[1]}{'' if lo == hi else f' to {hi[1]}' if len(vals) > 2 else f' or {hi[1]}'}."
            return f"The game uses {lo[1]}." if lo == hi else f"The game uses {lo[1]} to {hi[1]}, most often {tidy(vals[0][0])}." if vals[0][1] > 1 and len(vals) > 2 else f"The game uses {lo[1]} to {hi[1]}." if len(vals) > 2 else f"The game uses {lo[1]} or {hi[1]}."
        names = [a for a, _ in vals if a != "None"][:3]
        return f"For example {listed(names, len(names), 'or')}." if names else ""


def listed(names: list, n: int, word="and") -> str:
    names = list(dict.fromkeys(names))
    more = n - len(names)
    if more > 0:
        return ", ".join(names) + f" and {more} more"
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" {word} " + names[-1]
