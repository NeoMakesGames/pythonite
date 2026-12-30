"""A mod project: its folder, its settings and its Python files."""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .errors import PythoniteError, did_you_mean

MINECRAFT, LOADER, FABRIC_API = "26.3", "0.20.1", "0.167.0+26.3"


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
    minecraft: str = MINECRAFT
    loader: str = LOADER
    fabric_api: str = FABRIC_API
    libraries: list = field(default_factory=list)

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
        known = {k for k in cls.__dataclass_fields__ if k != "root"}
        for k, v in data.items():
            if k not in known:
                s = did_you_mean(k, known)
                raise PythoniteError(f"{f}: unknown setting \"{k}\"" + (f", did you mean \"{s}\"?" if s else ""))
            want = type(getattr(p, k))
            if not isinstance(v, want):
                raise PythoniteError(f"{f}: \"{k}\" should be {dict(str='text in quotes', list='a list', dict='a table')[want.__name__]}")
            setattr(p, k, v)
        if not re.fullmatch(r"[a-z][a-z0-9_-]{1,63}", p.id):
            raise PythoniteError(f"{f}: the id \"{p.id}\" must start with a small letter and use only small letters, numbers, - and _")
        return p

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
        return self.root / "build"
