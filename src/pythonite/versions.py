"""Which Minecraft versions exist, and which Fabric goes with each."""
from __future__ import annotations

import json
import re

from .errors import PythoniteError
from .settings import home

FIRST = (26, 1)         # older versions have scrambled names


def number(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v))


def line(v: str) -> tuple:
    """26.4.1 belongs to the 26.4 line."""
    return number(v)[:2]


class Versions:
    """Read from Mojang and Fabric, fresh each time."""
    def __init__(self):
        from .toolchain import FABRIC, MOJANG, fetch

        def get(url, name):
            f = home() / "versions" / name
            old = f.read_bytes() if f.exists() else None
            f.unlink(missing_ok=True)
            try:
                return fetch(url, f, quiet=True).read_text(encoding="utf-8")
            except PythoniteError:
                if old is None:
                    raise
                f.write_bytes(old)          # no internet: what was true last time
                return old.decode()
        m = json.loads(get(MOJANG, "minecraft.json"))
        self.releases = [v["id"] for v in m["versions"] if v["type"] == "release" and re.fullmatch(r"\d+(\.\d+)+", v["id"]) and number(v["id"]) >= FIRST and number(v["id"])[0] < 100]
        self.apis = re.findall(r"<version>([^<]+)</version>", get(FABRIC + "net/fabricmc/fabric-api/fabric-api/maven-metadata.xml", "fabric-api.xml"))
        self.loaders = [v for v in re.findall(r"<version>([^<]+)</version>", get(FABRIC + "net/fabricmc/fabric-loader/maven-metadata.xml", "fabric-loader.xml")) if re.fullmatch(r"[\d.]+", v)]

    def newest(self, wanted: str) -> str:
        """The newest patch of a line: 26.4 -> 26.4.1. A full version stays as it is."""
        if number(wanted) < FIRST or number(wanted)[0] >= 100:
            raise PythoniteError(f"Pythonite works with Minecraft 26.1 and newer, not {wanted}")
        same = [v for v in self.releases if v == wanted or len(number(wanted)) == 2 and line(v) == number(wanted)]
        if not same:
            raise PythoniteError(f"Minecraft {wanted} does not exist. There are: {', '.join(self.lines())}")
        return max(same, key=number)

    def lines(self) -> list[str]:
        """The newest patch of every line, oldest first."""
        best = {}
        for v in self.releases:
            if line(v) not in best or number(v) > number(best[line(v)]):
                best[line(v)] = v
        return [best[k] for k in sorted(best)]

    def fabric(self, mc: str) -> tuple[str, str]:
        """(loader, Fabric API) for a Minecraft version."""
        api = [v for v in self.apis if v.endswith("+" + mc)]
        if not api:
            raise PythoniteError(f"there is no Fabric API for Minecraft {mc} yet")
        return max(self.loaders, key=number), max(api, key=lambda v: number(v.split("+")[0]))
