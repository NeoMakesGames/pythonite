"""Makes the JSON files and stand-in pictures a mod needs."""
from __future__ import annotations

import colorsys
import json
import math
import struct
import zlib
from pathlib import Path

from .bbmodel import convert, hitbox
from .errors import PythoniteError


def png(pixels: list[list[tuple]]) -> bytes:
    h, w = len(pixels), len(pixels[0])
    raw = b"".join(b"\0" + b"".join(bytes(p) for p in row) for row in pixels)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


SHAPES = {
    "flower": ["................", "................", "......###.......", ".....#+++#......", "....#+ooo+#.....", "....#+o#o+#.....", "....#+ooo+#.....", ".....#+++#......",
               "......###.......", ".......=........", ".......=..==....", "...==..=.===....", "...===.=.==.....", "....===.==......", "......==........", ".......=........"],
    "gem": ["......####......", ".....#++++#.....", "....#+oo++-#....", "...#+oo+++--#...", "..#+oo++++---#..", ".#+oo+++++----#.", ".#+o++++++----#.", "..#+++++++---#..",
            "...#+++++---#...", "....#+++---#....", ".....#+---#.....", "......#--#......", ".......##.......", "................", "................", "................"],
    "tool": ["............###.", "...........#+o#.", "..........#+o+#.", ".........#+o+#..", "........#+o+#...", ".......#+o+#....", "......#+o+#.....", ".##..#+o+#......",
             ".#-##+o+#.......", "..#-#++#........", "...#-##.........", "..=.#-#.........", ".==..##.........", "==..............", "=...............", "................"],
    "rod": ["................", "...........###..", "..........#o++#.", ".........#o+++#.", ".........#++++#.", ".........#+++-#.", "........==###-#.", ".......==..###..",
            "......==........", ".....==.........", "....==..........", "...==...........", "..==............", ".==.............", ".=..............", "................"],
    "egg": ["................", "......####......", ".....#+oo+#.....", "....#+oo-++#....", "....#+o+++-#....", "...#++-++++-#...", "...#+++++-+-#...", "...#+-++++--#...",
            "...#+++-++--#...", "...#++++++--#...", "....#+-++--#....", "....#++++--#....", ".....##--##.....", ".......##.......", "................", "................"],
    "armor": ["................", "................", "...####..####...", "..#+oo#..#oo+#..", "..#+oo+##+oo+#..", "..#++o++++o++#..", "..##++++++++##..", "...#++oooo++#...",
              "...#++o++o++#...", "...#+++++++-#...", "...#++++++--#...", "...#+++++---#...", "...##########...", "................", "................", "................"],
}


def shades(color: int):
    r, g, b = (color >> 16) & 255, (color >> 8) & 255, color & 255
    mix = lambda t, k: tuple(round(c + (t - c) * k) for c in (r, g, b)) + (255,)
    return {"#": mix(0, .6), "+": mix(0, 0), "o": mix(255, .55), "-": mix(0, .28), "=": (110, 78, 42, 255), ".": (0, 0, 0, 0)}


HUES = {"ruby": 0xE0243C, "blood": 0xA01020, "fire": 0xF07018, "lava": 0xF06010, "flame": 0xF07018, "gold": 0xF5C83A, "sun": 0xFFD040, "emerald": 0x20C060, "poison": 0x70B030,
        "sapphire": 0x2850E0, "water": 0x3070E0, "ice": 0x90D0F8, "frost": 0x90D0F8, "amethyst": 0x9A5CD0, "magic": 0x9040E0, "void": 0x301050, "shadow": 0x302840, "steel": 0x9AA4AE,
        "silver": 0xC8D0D8, "copper": 0xD87850, "bronze": 0xB87838, "tin": 0xB8C4C8, "topaz": 0xF0A028, "pink": 0xF080B0, "red": 0xD83030, "green": 0x40B040, "blue": 0x3060D8, "slime": 0x70C050}


def color_for(name: str) -> int:
    for word in name.split("_"):
        if word in HUES:
            return HUES[word]
    r, g, b = colorsys.hls_to_rgb((zlib.crc32(name.encode()) % 360) / 360, .52, .68)
    return round(r * 255) << 16 | round(g * 255) << 8 | round(b * 255)


def icon(name, color, shape="gem") -> bytes:
    s = shades(color)
    return png([[s[c] for c in row] for row in SHAPES[shape]])


def swirl(color: int, frames=32) -> bytes:
    """A see-through, moving picture for a portal: 16 x 16, the frames below each other."""
    r, g, b = (color >> 16) & 255, (color >> 8) & 255, color & 255
    rows = []
    for f in range(frames):
        t = 2 * math.pi * f / frames
        for y in range(16):
            row = []
            for x in range(16):
                a = 2 * math.pi / 16
                v = (math.sin(a * x + math.sin(a * y + t) * 2 + t) + math.sin(a * (x + 2 * y) - t) + math.sin(a * y * 2 + math.cos(a * x - t) * 2)) / 3
                k = .35 + .55 * max(0, v) ** .8 if v > 0 else .35 * (1 + v)
                mix = lambda c: round(c * (.45 + .55 * min(1, k * 1.4)) + (255 - c) * max(0, k - .6) * 1.5)
                row.append((min(255, mix(r)), min(255, mix(g)), min(255, mix(b)), round(150 + 90 * k)))
            rows.append(row)
    return png(rows)


def cube(name, color, ore=False, glass=False) -> bytes:
    s, seed, rows = shades(color), zlib.crc32(name.encode()), []
    stone = {"+": (127, 127, 127, 255), "-": (116, 116, 116, 255), "o": (136, 136, 136, 255)}
    for y in range(16):
        row = []
        for x in range(16):
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            n = "o-++"[(seed >> 16) % 4]
            edge = x in (0, 15) or y in (0, 15)
            if ore:
                row.append(s["o" if n == "o" else "+"] if (x // 3 + y // 3 * 5 + (seed >> 28)) % 4 == 0 and not edge else stone[n])
            elif glass:
                row.append(s["+"] if edge else s["+"][:3] + (70,))
            else:
                row.append(s["#"] if edge and (x in (15,) or y in (15,)) else s["o"] if edge else s[n])
        rows.append(row)
    return png(rows)


class Assets:
    """Collects every resource file that goes into the jar."""

    def __init__(self, modid: str, root: Path):
        self.modid, self.root = modid, root
        self.files: dict[str, bytes] = {}
        self.lang: dict[str, str] = {}
        self.tags: dict[str, list] = {}
        self.sounds: dict[str, dict] = {}
        self.stand_ins: list[str] = []
        self.zombies: dict[str, str] = {}      # missing picture -> the creature class that looks like a zombie without it
        self.game_jar: Path | None = None
        self.bb: dict[str, dict | None] = {}

    def json(self, path, data):
        self.files[path] = (json.dumps(data, indent=2) + "\n").encode()

    def asset(self, path, data):
        self.json(f"assets/{self.modid}/{path}.json", data)

    def asset_meta(self, path, data):
        """How the game should load a picture, unless you brought your own .mcmeta."""
        self.files.setdefault(f"assets/{self.modid}/{path}.mcmeta", (json.dumps(data) + "\n").encode())

    def data(self, path, data):
        self.json(f"data/{self.modid}/{path}.json", data)

    def tag(self, path, *values):
        ns, _, p = path.rpartition(":")
        kind, _, name = p.partition("/")
        if name.startswith("minecraft/"):
            ns, name = "minecraft", name[10:]
        t = self.tags.setdefault(f"data/{ns or self.modid}/tags/{kind}/{name}.json", [])
        t.extend(v for v in values if v not in t)

    def rid(self, name: str) -> str:
        return name if ":" in name else f"{self.modid}:{name}"

    def find(self, kind, name) -> Path | None:
        for p in (f"textures/{kind}/{name}.png", f"textures/{name}.png"):
            if (self.root / p).exists():
                return self.root / p
        return None

    def texture(self, kind: str, name: str, make) -> str:
        """The texture id for a picture in textures/, making a stand-in if there is none."""
        if ":" in name:
            return name
        name = name.removesuffix(".png")
        out = f"assets/{self.modid}/textures/{kind}/{name}.png"
        if out not in self.files:
            p = self.find(kind, name)
            if p is None and (self.root / "resources" / out).exists():
                pass
            elif p is None:
                self.files[out] = make()
                self.stand_ins.append(f"textures/{kind}/{name}.png")
            else:
                b = p.read_bytes()
                if b[:8] != b"\x89PNG\r\n\x1a\n":
                    raise PythoniteError(f"{p} is not a PNG picture. Export it as .png from your drawing program (renaming the file is not enough).")
                self.files[out] = b
                if p.with_suffix(".png.mcmeta").exists():
                    self.files[out + ".mcmeta"] = p.with_suffix(".png.mcmeta").read_bytes()
        return f"{self.modid}:{kind}/{name}"

    def blockbench(self, name) -> dict | None:
        """models/dragon.bbmodel, made ready for the game: {"animations": names, "size": of the hitbox}. None if there is no such file."""
        if name not in self.bb:
            p = self.root / f"models/{name}.bbmodel"
            self.bb[name] = None
            if p.exists():
                def picture(i, data, title):
                    own = self.root / "textures" / title if title.endswith(".png") else None
                    if data is None and not (own and own.exists()):
                        raise PythoniteError(f"{p.name}: the texture {title} is not in the file. In Blockbench, turn on Settings > Export > Embed Textures, or put it in textures/")
                    self.files[f"assets/{self.modid}/textures/entity/{name}_{i}.png"] = data or own.read_bytes()
                    return f"{self.modid}:textures/entity/{name}_{i}.png"
                d = convert(p, picture)
                self.files[f"assets/{self.modid}/pythonite/{name}.json"] = json.dumps(d, separators=(",", ":")).encode()
                self.bb[name] = {"animations": list(d["animations"]), "size": hitbox(d)}
        return self.bb[name]

    def own_model(self, model, name):
        """models/ruby.json, for example from Blockbench, is the model of "ruby"."""
        if model is None and (self.root / f"models/{name}.json").exists():
            model = name
        return f"{self.modid}:item/{model}" if model and ":" not in model and (self.root / f"models/{model}.json").exists() else model

    def item_model(self, name, texture, handheld=False, model=None):
        if model is None:
            self.asset(f"models/item/{name}", {"parent": "minecraft:item/" + ("handheld" if handheld else "generated"), "textures": {"layer0": texture}})
            model = f"{self.modid}:item/{name}"
        self.asset(f"items/{name}", {"model": {"type": "minecraft:model", "model": model}})

    def finish(self) -> dict[str, bytes]:
        for p in sorted((self.root / "models").glob("*.bbmodel")):
            self.blockbench(p.stem)        # pen.model(...) can use all of them
        if self.lang:
            self.asset("lang/en_us", dict(sorted(self.lang.items())))
        for path, values in self.tags.items():
            self.json(path, {"values": values})
        if self.sounds:
            self.json(f"assets/{self.modid}/sounds.json", self.sounds)
        for folder, where in (("textures", f"assets/{self.modid}/textures"), ("models", f"assets/{self.modid}/models/item"), ("sounds", f"assets/{self.modid}/sounds"), ("resources", "")):
            base = self.root / folder
            for p in sorted(base.rglob("*")) if base.exists() else ():
                if p.is_file() and not p.name.startswith(".") and p.suffix != ".bbmodel" and (folder != "textures" or p.parent != base):      # textures/x.png was put where it belongs
                    self.merge(f"{where}/{p.relative_to(base).as_posix()}".lstrip("/"), p)
        return self.files

    def merge(self, path, p: Path):
        """Your own files win. Language files and tags are combined with the generated ones."""
        b = p.read_bytes()
        if path.endswith(".json"):
            try:
                new = json.loads(b.decode("utf-8-sig"))
            except (ValueError, UnicodeDecodeError) as e:
                raise PythoniteError(f"{p} is not valid JSON: {e}")
            if path in self.files and isinstance(new, dict):
                old = json.loads(self.files[path])
                if "/lang/" in path or path.endswith("sounds.json"):
                    return self.json(path, {**old, **new})
                if "/tags/" in path and not new.get("replace"):
                    return self.json(path, {**new, "values": old["values"] + [v for v in new.get("values", []) if v not in old["values"]]})
        self.files[path] = b
