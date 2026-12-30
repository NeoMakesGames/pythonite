"""Collects the Python examples of the docs into mods, so that every one of them gets compiled."""
import re
from pathlib import Path

DOCS = Path(__file__).parent.parent / "docs"
PRELUDE = "from pythonite import *\n\nmod = Mod()\n\n"


def blocks(md: Path):
    """(marker, code) of each ```python block. <!-- alone --> makes its own mod; <!-- plain --> is not mod code."""
    for m in re.finditer(r"(?:<!-- (\w+) -->\n)?```python\n(.*?)```", md.read_text(encoding="utf-8"), re.S):
        yield m[1], m[2]


def mods(md: Path) -> list[str]:
    """The sources to compile for one page: one mod per marked block, and one with all the others."""
    together, out = [], []
    for mark, code in blocks(md):
        if mark == "plain":
            continue
        if mark == "alone":
            out.append(code if "Mod()" in code else PRELUDE + code)
        else:
            together.append(code)
    if together:
        t = "\n\n".join(together)
        out.insert(0, t if "Mod()" in t else PRELUDE + t)
    return out


def pages():
    return [p for p in [DOCS.parent / "README.md", *sorted(DOCS.rglob("*.md"))] if any(m != "plain" for m, _ in blocks(p))]
