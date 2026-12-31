"""Reads Blockbench projects (.bbmodel), so that a creature gets its model, its pictures and its animations from one file.

What comes out is simple on purpose, because the game reads it (Model.java): corners in blocks, measured from the bone they belong to,
and animations as 20 values per second. Everything follows Blockbench's own source: turning is Z, then Y, then X, and files from before
Blockbench 5 have the other sign in some animation values.
"""
from __future__ import annotations

import ast
import base64
import json
import math
import re
from pathlib import Path

from .errors import PythoniteError

RATE = 20       # animation values per second, one for each tick
#        the corners of each side: top left, top right, bottom right, bottom left, as you see it from outside
SIDES = {
    "north": ((1, 1, 0), (0, 1, 0), (0, 0, 0), (1, 0, 0), (0, 0, -1)), "south": ((0, 1, 1), (1, 1, 1), (1, 0, 1), (0, 0, 1), (0, 0, 1)),
    "east": ((1, 1, 1), (1, 1, 0), (1, 0, 0), (1, 0, 1), (1, 0, 0)), "west": ((0, 1, 0), (0, 1, 1), (0, 0, 1), (0, 0, 0), (-1, 0, 0)),
    "up": ((0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1), (0, 1, 0)), "down": ((0, 0, 1), (1, 0, 1), (1, 0, 0), (0, 0, 0), (0, -1, 0)),
}


def turned(p, r):
    """A position after turning around x, then y, then z (degrees)."""
    x, y, z = p
    a, b, c = (math.radians(v) for v in r)
    y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
    x, z = x * math.cos(b) + z * math.sin(b), -x * math.sin(b) + z * math.cos(b)
    x, y = x * math.cos(c) - y * math.sin(c), x * math.sin(c) + y * math.cos(c)
    return x, y, z


class Molang:
    """The small formulas that Blockbench allows instead of numbers: math.sin(query.anim_time * 90) * 10"""
    WORDS = {"sin": lambda x: math.sin(math.radians(x)), "cos": lambda x: math.cos(math.radians(x)), "abs": abs, "floor": math.floor, "ceil": math.ceil, "round": round,
             "sqrt": math.sqrt, "pow": pow, "min": min, "max": max, "mod": math.fmod, "clamp": lambda x, a, b: max(a, min(b, x)), "lerp": lambda a, b, t: a + (b - a) * t, "exp": math.exp}

    def __init__(self, text, where):
        self.number = None
        try:
            self.number = float(text or 0)
            return
        except (TypeError, ValueError):
            pass
        s = re.sub(r"\b(?:query|q)\.(?:anim_time|life_time)\b", "TIME", str(text).lower())
        s = re.sub(r"\bmath\.", "", s).replace("&&", " and ").replace("||", " or ")
        try:
            self.code = ast.parse(s.strip().rstrip(";"), mode="eval").body
            self.at(0)
        except (SyntaxError, ValueError, TypeError, KeyError, ZeroDivisionError, OverflowError):
            raise PythoniteError(f"{where}: Pythonite can't work out `{text}`. Use a number, or a formula with query.anim_time and math.sin, math.cos and the like") from None

    def at(self, t: float) -> float:
        return self.number if self.number is not None else float(self.do(self.code, t))

    def do(self, n, t):
        match n:
            case ast.Constant(value=int() | float() as v):
                return v
            case ast.Name(id="time" | "TIME"):
                return t
            case ast.Name(id="pi"):
                return math.pi
            case ast.UnaryOp(op=ast.USub(), operand=v):
                return -self.do(v, t)
            case ast.UnaryOp(op=ast.UAdd(), operand=v):
                return self.do(v, t)
            case ast.BinOp(left=a, op=o, right=b):
                a, b = self.do(a, t), self.do(b, t)
                match o:
                    case ast.Add():
                        return a + b
                    case ast.Sub():
                        return a - b
                    case ast.Mult():
                        return a * b
                    case ast.Div():
                        return a / b if b else 0
            case ast.Call(func=ast.Name(id=f), args=args) if f in self.WORDS:
                return self.WORDS[f](*(self.do(x, t) for x in args))
        raise ValueError


class Channel:
    """All keyframes of one kind (rotation, position or scale) of one bone."""

    def __init__(self, kind, frames, old, loop, where):
        self.kind, self.loop = kind, loop
        sign = [-1 if old and kind in ("rotation", "position") else 1, -1 if old and kind == "rotation" else 1, 1]
        self.sign, self.frames = sign, []
        for k in sorted(frames, key=lambda k: float(k.get("time", 0))):
            points = [[Molang(p.get(a, 1 if kind == "scale" else 0), where) for a in "xyz"] for p in k.get("data_points") or [{}]]
            self.frames.append((float(k.get("time", 0)), points, k.get("interpolation", "linear"), k))

    def value(self, i, last, t):
        return [m.at(t) * s for m, s in zip(self.frames[i][1][-1 if last else 0], self.sign)]

    def at(self, t):
        fs = self.frames
        i = max((k for k, f in enumerate(fs) if f[0] <= t + 1 / 1200), default=None)
        if i is None:
            return self.value(0, False, t)
        if i == len(fs) - 1 or fs[i][2] == "step":
            return self.value(i, True, t)
        a, b = self.value(i, True, t), self.value(i + 1, False, t)
        gap = fs[i + 1][0] - fs[i][0]
        w = max(0.0, min(1.0, (t - fs[i][0]) / gap)) if gap > 0 else 1.0
        kinds = fs[i][2], fs[i + 1][2]
        if "catmullrom" in kinds:
            wrap = self.loop and len(fs) >= 3
            p = self.value(i - 1, True, t) if i else self.value(len(fs) - 2, True, t) if wrap else a
            q = self.value(i + 2, False, t) if i + 2 < len(fs) else self.value(1, False, t) if wrap else b
            return [0.5 * (2 * y + (z - x) * w + (2 * x - 5 * y + 4 * z - u) * w * w + (3 * y - x - 3 * z + u) * w ** 3) for x, y, z, u in zip(p, a, b, q)]
        if "bezier" in kinds:
            return [self.bezier(i, n, a[n], b[n], gap, w) for n in range(3)]
        return [x + (y - x) * w for x, y in zip(a, b)]

    def bezier(self, i, n, a, b, gap, w):
        def handle(f, side, what):
            return float((f[3].get(f"bezier_{side}_{what}") or [0, 0, 0])[n]) if f[2] == "bezier" else 0.0
        f, g = self.frames[i], self.frames[i + 1]
        t1, t2 = max(0, min(gap, handle(f, "right", "time"))), max(-gap, min(0, handle(g, "left", "time")))
        v1, v2 = a + handle(f, "right", "value") * self.sign[n], b + handle(g, "left", "value") * self.sign[n]
        curve = lambda s, p, q, r, u: p * (1 - s) ** 3 + 3 * q * s * (1 - s) ** 2 + 3 * r * s * s * (1 - s) + u * s ** 3
        lo, hi = 0.0, 1.0
        for _ in range(30):         # the place on the curve where the time is right
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if curve(mid, 0, t1, gap + t2, gap) < w * gap else (lo, mid)
        return curve(lo, a, v1, v2, b)


def tidy(v):
    v = round(v, 4)
    return int(v) if v == int(v) else v


def convert(path: Path, picture) -> dict:
    """picture(number, png or None, name) -> the id of the texture."""
    name = path.name
    try:
        d = json.loads(path.read_text(encoding="utf-8-sig"))
        version = tuple(int(x) for x in re.findall(r"\d+", str(d["meta"].get("format_version", "4")))[:2])
        elements, outliner = {e["uuid"]: e for e in d.get("elements", [])}, d["outliner"]
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        raise PythoniteError(f"{path} is not a Blockbench project. Save it in Blockbench with File > Save Project") from None
    middle = 8 if d["meta"].get("model_format") == "java_block" else 0
    size = d.get("resolution") or {}
    width, height = size.get("width") or 16, size.get("height") or 16
    pictures, sizes = [], []
    for i, t in enumerate(d.get("textures", [])):
        src = t.get("source") or ""
        pictures.append(picture(i, base64.b64decode(src.partition(",")[2]) if src.startswith("data:image/png") else None, t.get("name") or str(i)))
        sizes.append((t.get("uv_width") or width, t.get("uv_height") or height))
    if not pictures:
        raise PythoniteError(f"{name} has no texture. Add one in Blockbench")
    groups = {g["uuid"]: g for g in d.get("groups") or []}
    bones, index = [], {}

    def place(p):
        return [p[0] - middle, p[1], p[2] - middle]

    def cube(e, bone, pivot):
        if e.get("type", "cube") != "cube" or e.get("export") is False or e.get("visibility") is False:
            return
        puff, at, r = float(e.get("inflate") or 0), place(e.get("origin") or [0, 0, 0]), e.get("rotation") or [0, 0, 0]
        lo, hi = [v - puff for v in place(e["from"])], [v + puff for v in place(e["to"])]
        for side, (*corners, normal) in SIDES.items():
            f = (e.get("faces") or {}).get(side)
            if not f or f.get("texture") is None or f.get("enabled") is False:
                continue
            n = f["texture"] if isinstance(f["texture"], int) and 0 <= f["texture"] < len(pictures) else 0
            u1, v1, u2, v2 = f.get("uv") or [0, 0, 0, 0]
            if u1 == u2 or v1 == v2:
                continue
            uvs = [(u1, v1), (u2, v1), (u2, v2), (u1, v2)]
            k = int(f.get("rotation") or 0) // 90 % 4
            uvs = uvs[-k:] + uvs[:-k] if k else uvs
            out = [n]
            for c, (u, v) in zip(corners, uvs):
                p = turned([(hi if c[a] else lo)[a] - at[a] for a in range(3)], r)
                out += [tidy((p[a] + at[a] - pivot[a]) / 16) for a in range(3)] + [tidy(u / sizes[n][0]), tidy(v / sizes[n][1])]
            bone["faces"].append(out + [tidy(x) for x in turned(normal, r)])

    def group(node, parent, above):
        g = {**groups.get(node["uuid"], {}), **{k: v for k, v in node.items() if k != "children"}}
        if g.get("export") is False or g.get("visibility") is False:
            return
        pivot = place(g.get("origin") or [0, 0, 0])
        index[node["uuid"]] = len(bones)
        b = {"name": g.get("name", ""), "parent": parent, "at": [tidy((p - q) / 16) for p, q in zip(pivot, above)], "turn": [tidy(x) for x in g.get("rotation") or [0, 0, 0]], "faces": []}
        bones.append(b)
        walk(node.get("children", []), len(bones) - 1, b, pivot)

    def walk(nodes, i, b, pivot):
        for x in nodes:
            if isinstance(x, dict):
                group(x, i, pivot)
            elif x in elements:
                cube(elements[x], b, pivot)
    top = {"name": "", "parent": -1, "at": [0, 0, 0], "turn": [0, 0, 0], "faces": []}
    bones.append(top)
    walk(outliner, 0, top, [0, 0, 0])
    if not any(b["faces"] for b in bones):
        raise PythoniteError(f"{name} has no cubes with a texture. Pythonite can use cubes, but not meshes")
    anims = {}
    for a in d.get("animations") or []:
        title = re.sub(r"^animation\.(?:[^.]+\.)?", "", a.get("name", ""))
        channels, last = {}, 0.0
        for uuid, an in (a.get("animators") or {}).items():
            if uuid not in index or an.get("type", "bone") != "bone":
                continue
            for kind in ("rotation", "position", "scale"):
                fs = [k for k in an.get("keyframes", []) if k.get("channel") == kind]
                if fs:
                    channels.setdefault(index[uuid], {})[kind] = Channel(kind, fs, version < (5, 0), a.get("loop") == "loop", f"{name}, animation {title}, {an.get('name')}")
                    last = max(last, max(float(k.get("time", 0)) for k in fs))
        length = float(a.get("length") or 0) or last
        n = max(1, round(length * RATE))
        baked = {}
        for bone, kinds in channels.items():
            for kind, ch in kinds.items():
                vs = [[tidy(v / 16 if kind == "position" else v) for v in ch.at(i / RATE)] for i in range(n + 1)]
                baked.setdefault(str(bone), {})[kind[0]] = [x for v in (vs[:1] if all(v == vs[0] for v in vs) else vs) for x in v]
        anims[title] = {"length": n, "loop": a.get("loop") or "once", "bones": baked}
    return {"textures": pictures, "bones": bones, "animations": anims}


def hitbox(d) -> tuple[float, float]:
    """How wide and how tall a model is when it stands still, in blocks. A hitbox is a little narrower than what sticks out."""
    lo, hi, places = [9e9] * 3, [-9e9] * 3, []
    for b in d["bones"]:
        chain = [(b["at"], b["turn"]), *(places[b["parent"]] if b["parent"] >= 0 else [])]
        places.append(chain)
        for f in b["faces"]:
            for k in range(1, 21, 5):
                p = f[k:k + 3]
                for at, turn in chain:
                    p = [x + y for x, y in zip(turned(p, turn), at)]
                lo, hi = [min(x, y) for x, y in zip(lo, p)], [max(x, y) for x, y in zip(hi, p)]
    return round(max(0.2, min(hi[0] - lo[0], hi[2] - lo[2]) * 0.9), 2), round(max(0.2, hi[1]), 2)
