"""A mod project: its folder, its settings and its Python files."""
from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path

from .errors import PythoniteError, did_you_mean
from .versions import FIRST, Versions, compare, line, number

# Tested with this version of Pythonite: each Minecraft, with its Fabric API. Others are looked up.
KNOWN = {"26.1.2": "0.155.5+26.1.2", "26.2": "0.161.2+26.2", "26.3": "0.170.0+26.3", "26.4.1": "0.170.1+26.4.1"}
# The other patches of the same line. A jar for "26.4" is made with 26.4.1 and checked against 26.4.
PATCHES = {"26.1.2": {"26.1": "0.145.1+26.1", "26.1.1": "0.145.4+26.1.1"}, "26.4.1": {"26.4": "0.169.4+26.4"}}
LOADER = "0.20.1"
MINECRAFT = "26.3"          # for a pythonite.toml that doesn't say; stays the same, so that old mods keep working
LAST = list(KNOWN)[-1]
NEWEST = "26.4"             # for new mods


@dataclass
class Project:
    root: Path
    id: str = "mymod"
    name: str = "My Mod"
    version: str = "1.0.0"
    description: str = ""
    authors: list = field(default_factory=list)
    license: str = "All-Rights-Reserved"
    homepage: str = ""
    requirements: list = field(default_factory=list)
    depends: dict = field(default_factory=dict)
    minecraft: str | list = MINECRAFT
    loader: str = ""
    fabric_api: str | list = ""
    libraries: list | dict = field(default_factory=list)
    label: str = ""             # what the version is called: "26.4" for the whole line, "26.4.1" for only that one
    older: dict = field(default_factory=dict)       # the other patches it may work in -> their Fabric API
    accepts: str = ""           # for fabric.mod.json
    tag: str = ""               # the label, when the mod is made for several
    exact: bool = False         # one version, with everything filled in

    @classmethod
    def find(cls, start: Path) -> "Project":
        for d in (start.resolve(), *start.resolve().parents):
            if (d / "pythonite.toml").exists():
                return cls.load(d)
        raise PythoniteError("there is no pythonite.toml here. Go into your mod's folder, or make a new mod with: pythonite new \"My Mod\"")

    @classmethod
    def load(cls, root: Path) -> "Project":
        f = root / "pythonite.toml"
        try:
            data = tomllib.loads(f.read_text(encoding="utf-8-sig"))
        except tomllib.TOMLDecodeError as e:
            raise PythoniteError(f"{f} has a mistake: {e}")
        p = cls(root)
        known = {k for k in cls.__dataclass_fields__ if k not in ("root", "tag", "exact", "label", "older", "accepts")}
        for k, v in data.items():
            if k not in known:
                s = did_you_mean(k, known)
                raise PythoniteError(f"{f}: unknown setting \"{k}\"" + (f", did you mean \"{s}\"?" if s else ""))
            want = {"minecraft": (str, list), "fabric_api": (str, list), "libraries": (list, dict)}.get(k, (type(getattr(p, k)),))
            if not isinstance(v, want):
                raise PythoniteError(f"{f}: \"{k}\" should be {' or '.join({str: 'text in quotes', list: 'a list', dict: 'a table'}[w] for w in want)}")
            if k in ("minecraft", "fabric_api") and isinstance(v, list) and not (v and all(isinstance(x, str) for x in v)):
                raise PythoniteError(f"{f}: \"{k}\" should be versions in quotes, such as [\"26.3\", \"26.4.1\"]")
            setattr(p, k, v)
        if not re.fullmatch(r"[a-z][a-z0-9_-]{1,63}", p.id):
            raise PythoniteError(f"{f}: the id \"{p.id}\" must start with a small letter and use only small letters, numbers, - and _")
        return p

    # -- versions
    @property
    def versions(self) -> list["Project"]:
        """This mod for each Minecraft version, oldest first."""
        if self.exact:
            return [self]
        if not hasattr(self, "_versions"):
            many = isinstance(self.minecraft, list)
            apis = [self.fabric_api] if isinstance(self.fabric_api, str) else self.fabric_api
            out = {}
            for asked in self.minecraft if many else [self.minecraft]:
                api = next((a for a in apis if a.endswith("+" + asked)), "" if many or len(apis) > 1 else apis[0])
                mc, loader, found, older = (asked, LOADER, api, {}) if api else fabric_for(asked)
                api = api or next((a for a in apis if a.endswith("+" + mc)), found)
                last = not any(mc in v for v in PATCHES.values())
                out.setdefault(mc, replace(self, minecraft=mc, loader=self.loader or loader, fabric_api=api, libraries=self.libraries_for(mc), exact=True,
                                           label=asked if older or asked.endswith(".0") else mc, older=older, accepts=f"~{mc}" if last else mc))
            for p in out.values():
                p.tag = p.label if len(out) > 1 else ""
            self._versions = [out[k] for k in sorted(out, key=number)]
        return self._versions

    @property
    def main(self) -> "Project":
        """The version that is used when you don't say which: the newest."""
        return self.versions[-1]

    def pick(self, mc: str | None) -> "Project":
        if not mc:
            return self.main
        hit = [p for p in self.versions if re.fullmatch(r"\d+(\.\d+)+", mc) and (compare(p.minecraft, "==", mc) or mc in p.older)]
        if not hit:
            raise PythoniteError(f"this mod is not made for Minecraft {mc}, only for {', '.join(p.label for p in self.versions)}. Versions are chosen in pythonite.toml:\n\nminecraft = [{', '.join(chr(34) + v + chr(34) for v in [*(p.label for p in self.versions), mc])}]")
        return hit[-1]

    def libraries_for(self, mc: str) -> list:
        """libraries = [...] is for every version; a [libraries] table says which are for which."""
        if isinstance(self.libraries, list):
            return self.libraries
        for k, v in self.libraries.items():
            if not (k == "all" or re.fullmatch(r"\d+(\.\d+)+", k)) or not isinstance(v, list):
                raise PythoniteError(f"{self.root / 'pythonite.toml'}: write [libraries] like this:\n\n[libraries]\nall = [\"libs/one.jar\"]\n\"26.3\" = [\"libs/two-for-26.3.jar\"]")
        return [x for k, v in self.libraries.items() if k == "all" or compare(mc, "==", k) for x in v]

    @property
    def jar(self) -> Path:
        return self.root / "build" / f"{self.id}-{self.version}{'+' + self.tag if self.tag else ''}.jar"

    @property
    def run(self) -> Path:
        """Where the game runs. Each version has its own worlds, because an older Minecraft can't open newer ones."""
        return self.root / "run" / self.tag

    @property
    def sources(self) -> dict[str, Path]:
        src = self.root / "src"
        out = {}
        for p in sorted(src.rglob("*.py")):
            rel = p.relative_to(src).with_suffix("")
            parts = rel.parts[:-1] if rel.name == "__init__" else rel.parts
            if any(not x.isidentifier() for x in parts):
                raise PythoniteError(f"{p}: file names must be usable as Python names (letters, numbers and _)")
            if parts and p.read_text(encoding="utf-8-sig").strip():
                out[".".join(parts)] = p
        if "main" not in out:
            raise PythoniteError(f"{src / 'main.py'} is missing")
        return {"main": out.pop("main"), **out}

    @property
    def build(self) -> Path:
        return self.root / "build" / self.tag


def groups() -> list[tuple[str, str]]:
    """What a new mod can be made for, newest first: ("26.4", "26.4 and 26.4.1")."""
    out = []
    for mc in reversed(KNOWN):
        every = [*PATCHES.get(mc, {}), mc]
        out.append((".".join(map(str, line(mc))) if len(every) > 1 else mc, " and ".join(filter(None, [", ".join(every[:-1]), every[-1]])) if len(every) > 1 else ""))
    return out


def fabric_for(asked: str) -> tuple[str, str, str, dict]:
    """(Minecraft, Fabric Loader, Fabric API, other patches) for a whole line, "26.4", or only one version, "26.4.1" or "26.4.0"."""
    if not re.fullmatch(r"\d+(\.\d+)+", asked) or not FIRST <= number(asked) < (100,):
        raise PythoniteError(f"Pythonite works with Minecraft 26.1 and newer, not {asked}")
    mc = asked if asked in KNOWN else next((k for k in KNOWN if line(k) == number(asked)), None)
    if mc:
        return mc, LOADER, KNOWN[mc], PATCHES.get(mc, {}) if len(number(asked)) == 2 else {}
    asked = asked.removesuffix(".0") if len(number(asked)) == 3 else asked
    for v in PATCHES.values():
        if asked in v:
            return asked, LOADER, v[asked], {}
    from .settings import home
    f = home() / "versions/chosen.json"         # looked up once, then kept, so that builds stay the same
    known = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    return tuple(known[asked]) if asked in known else look_up(asked, Versions())


def look_up(asked: str, v: Versions) -> tuple[str, str, str, dict]:
    """Asks Mojang and Fabric, and keeps the answer."""
    from .settings import home
    f = home() / "versions/chosen.json"
    mc = v.newest(asked)
    if mc in KNOWN:
        return mc, LOADER, KNOWN[mc], PATCHES.get(mc, {})
    known = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    known[mc] = [mc, *v.fabric(mc), {}]
    known[asked] = [*known[mc][:3], {} if asked == mc and len(number(mc)) > 2 else v.patches(mc)]
    f.write_text(json.dumps(known, indent=2), encoding="utf-8")
    return tuple(known[asked])
