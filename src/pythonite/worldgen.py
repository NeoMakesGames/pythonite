"""Dimensions: a mod's own worlds.

Minecraft describes a world in JSON whose format changes from version to version, so nothing is written here from
memory: the overworld's (or the nether's, or the end's) own files are read from the game's jar and changed.
"""
from __future__ import annotations

import gzip
import json
import struct
import zlib
import zipfile

from .errors import CompileError, suggest

# terrain: (noise settings, dimension type, what the biomes come from by itself, the biome if only one is wanted)
TERRAINS = {
    "normal": ("overworld", "overworld", "overworld", "plains"),
    "amplified": ("amplified", "overworld", "overworld", "plains"),
    "large_biomes": ("large_biomes", "overworld", "overworld", "plains"),
    "islands": ("floating_islands", "overworld", None, "plains"),
    "caves": ("caves", "overworld_caves", None, "plains"),
    "nether": ("nether", "the_nether", "nether", "nether_wastes"),
    "end": ("end", "the_end", "end", "the_end"),
    "flat": (None, "overworld", None, "plains"),
    "void": (None, "overworld", None, "the_void"),
    "own": (None, "overworld", None, "plains"),     # terrain=your_function (Terrain.java)
}
TIMES = {"day": 1000, "noon": 6000, "sunset": 12500, "night": 15000, "midnight": 18000}
FLAT = [("bedrock", 1), ("dirt", 2), ("grass_block", 1)]
# the ready-made shapes of a biome's land (Land.java)
LANDS = ("flat", "plains", "hills", "mountains", "plateau", "dunes", "ocean")


class Game:
    """The JSON files inside the game's jar."""

    def __init__(self, jar):
        self.jar = zipfile.ZipFile(jar)
        self.names = set(self.jar.namelist())

    def has(self, kind, name) -> bool:
        return f"data/minecraft/{kind}/{name}.json" in self.names

    def json(self, path):
        return json.loads(self.jar.read(path))

    def read(self, kind, name):
        return self.json(f"data/minecraft/{kind}/{name}.json")

    def list(self, kind) -> list[str]:
        head = f"data/minecraft/{kind}/"
        return [n[len(head):-5] for n in self.names if n.startswith(head) and n.endswith(".json")]


def own_noise(assets, game: Game, data, prefix: str, done: set):
    """The same seed and the same noises make the same hills. So that a dimension isn't a copy of the overworld,
    it gets the noises (and the functions that use them) under its own names."""
    def walk(x, key=None):
        if isinstance(x, dict):
            return {k: walk(v, k) for k, v in x.items()}
        if isinstance(x, list):
            return [walk(v, key) for v in x]
        if not isinstance(x, str) or not x.startswith("minecraft:") or key in ("type", "Name", "material_rule", "default_fluid"):
            return x
        name = x[len("minecraft:"):]
        # a block can be called like a noise (netherrack, gravel), and newer versions write a block as its id alone
        block = key != "noise" and f"assets/minecraft/blockstates/{name}.json" in game.names
        for kind in ("worldgen/density_function", "worldgen/noise"):
            if game.has(kind, name) and not block:
                new = f"{prefix}/{name}"
                if (kind, new) not in done:
                    done.add((kind, new))
                    assets.data(f"{kind}/{new}", walk(game.read(kind, name)))
                return f"{assets.modid}:{new}"
        return x
    return walk(data)


def color(c: int) -> str:
    return f"#{c & 0xFFFFFF:06x}"


def paint(biome: dict, looks: dict, mobs: bool) -> dict:
    """A copy of a biome with other colors. The biome's own colors win over the dimension's, so they go here."""
    attributes = biome.setdefault("attributes", {})
    effects = biome.setdefault("effects", {})
    if "sky" in looks:
        attributes["minecraft:visual/sky_color"] = color(looks["sky"])
    if "fog" in looks:
        attributes["minecraft:visual/fog_color"] = color(looks["fog"])
    if "water" in looks:
        effects["water_color"] = color(looks["water"])
        dark = sum(int((looks["water"] >> s & 255) * .4) << s for s in (0, 8, 16))
        attributes["minecraft:visual/water_fog_color"] = color(dark)
    if "grass" in looks:
        effects["grass_color"] = color(looks["grass"])
        effects.pop("grass_color_modifier", None)
    if "leaves" in looks:
        effects["foliage_color"] = effects["dry_foliage_color"] = color(looks["leaves"])
    if not mobs:
        if "spawners" in biome:             # before 26.3
            biome["spawners"] = {k: [] for k in biome["spawners"]}
        attributes.pop("minecraft:gameplay/natural_mob_spawns", None)
    return biome


def spread(biomes: list[str]) -> list[dict]:
    """Shares the world between several biomes by temperature. Most of it is near 0, so the cuts are too."""
    n = len(biomes)
    cuts = [-1.0] + [round(-0.5 + i / n, 3) for i in range(1, n)] + [1.0]
    any_ = [-1.0, 1.0]
    return [{"biome": b, "parameters": {"temperature": [cuts[i], cuts[i + 1]], "humidity": any_, "continentalness": any_, "erosion": any_,
                                        "weirdness": any_, "depth": 0.0, "offset": 0.0}} for i, b in enumerate(biomes)]


def biome(assets, game: Game, name: str, like: str, looks: dict, mobs: bool, node):
    """Writes a biome of one's own: one of the game's (or one in resources/) with other colors."""
    ns, _, path = like.rpartition(":")
    ns = ns or "minecraft"
    own = assets.root / f"resources/data/{ns}/worldgen/biome/{path}.json"
    if own.exists():
        data = json.loads(own.read_text(encoding="utf-8-sig"))
    elif ns == "minecraft" and game.has("worldgen/biome", path):
        data = game.read("worldgen/biome", path)
    else:
        raise CompileError(f"there is no biome \"{like}\"", node, suggest(path, game.list("worldgen/biome")) or "for example plains, desert, cherry_grove or snowy_taiga")
    assets.data(f"worldgen/biome/{name}", {**paint(data, looks, mobs), **({} if mobs else {"pythonite_mobs": False})})


def biome_ores(assets, name: str, ores: list[tuple], grounds: list[str], old: bool):
    """Veins of blocks that only this biome has: features of the biome itself."""
    path = f"data/{assets.modid}/worldgen/biome/{name}.json"
    data = json.loads(assets.files[path])
    features = data.setdefault("features", [])
    while len(features) < 7:
        features.append([])
    rules = [{"predicate_type": "minecraft:tag_match", "tag": f"minecraft:{t}_ore_replaceables"} for t in ("stone", "deepslate")]
    rules += [{"predicate_type": "minecraft:block_match", "block": b} for b in dict.fromkeys(grounds) if b not in ("minecraft:stone", "minecraft:deepslate")]
    for i, (block, many, low, high) in enumerate(ores):
        n = f"ore/{name}_{i}"
        state = {"Name": block} if old else block
        vein = {"size": 8, "discard_chance_on_air_exposure": 0.0, "targets": [{"state": state, "target": r} for r in rules]}
        assets.data(f"worldgen/{'configured_' if old else ''}feature/{n}", {"type": "minecraft:ore", **({"config": vein} if old else vein)})
        assets.data(f"worldgen/placed_feature/{n}", {"feature": f"{assets.modid}:{n}", "placement": [
            {"type": "minecraft:count", "count": many}, {"type": "minecraft:in_square"},
            {"type": "minecraft:height_range", "height": {"type": "minecraft:uniform", "min_inclusive": {"absolute": low}, "max_inclusive": {"absolute": high}}},
            {"type": "minecraft:biome"}]})
        features[6].append(f"{assets.modid}:{n}")        # 6: underground ores
    assets.data(f"worldgen/biome/{name}", data)


def dimension(assets, game: Game, name: str, terrain: str, biomes: list[str] | None, layers: list[tuple[str, int]] | None,
              time: int | None, looks: dict, light: float | None, scale: float | None, mobs: bool, node, shaped: bool = False) -> list[str]:
    """Writes the files of one dimension. Returns the biomes it made, as "+overworld mod:name" ("-": no creatures)."""
    modid = assets.modid
    noise, type_name, natural, single = TERRAINS[terrain]
    if "sky" in looks:
        looks = {"fog": looks["sky"], **looks}      # or the horizon would stay blue
    copy = bool({"sky", "fog"} & looks.keys()) or not mobs
    if biomes is None and (natural is None or copy):
        biomes = [single]
    if biomes is not None and len(biomes) > 1 and terrain in ("flat", "void"):
        raise CompileError(f"a {terrain} world has one biome", node, "write biome=\"plains\"")

    made, ids = [], []
    for b in biomes or []:
        ns, _, path = b.rpartition(":")
        ns = ns or ("minecraft" if game.has("worldgen/biome", path) else modid)
        own = assets.root / f"resources/data/{ns}/worldgen/biome/{path}.json"
        mine = assets.files.get(f"data/{ns}/worldgen/biome/{path}.json")    # from mod.biome
        if mine is None and not own.exists() and not (ns == "minecraft" and game.has("worldgen/biome", path)):
            if ns not in ("minecraft", modid) and not copy:
                ids.append(f"{ns}:{path}")      # from another mod: the game will say if it is not there
                continue
            raise CompileError(f"there is no biome \"{b}\"", node, suggest(path, game.list("worldgen/biome")) or "for example plains, desert, cherry_grove or snowy_taiga")
        # ores and creatures that the mod adds to a kind of world belong in its own biomes and in the copies too
        where = "nether" if terrain == "nether" else "end" if terrain == "end" else "overworld"
        if not copy:
            ids.append(f"{ns}:{path}")
            if mine is not None:
                made.append(f"{'+' if json.loads(mine).get('pythonite_mobs', True) else '-'}{where} {ns}:{path}")
            continue
        data = json.loads(mine if mine is not None else own.read_text(encoding="utf-8-sig")) if mine is not None or own.exists() else game.read("worldgen/biome", path)
        new = f"{name}/{path}"
        assets.data(f"worldgen/biome/{new}", paint(data, looks, mobs))
        ids.append(f"{modid}:{new}")
        made.append(f"{'+' if mobs else '-'}{where} {modid}:{new}")

    # the shape of the land
    if shaped:
        generator = {"type": f"{modid}:{name}", "biomes": ids}
    elif terrain == "own":
        source = {"type": "minecraft:fixed", "biome": ids[0]} if len(ids) == 1 else {"type": "minecraft:checkerboard", "biomes": ids, "scale": 3}
        generator = {"type": f"{modid}:{name}", "biome_source": source}
    elif noise is None:
        if terrain == "void":
            ground = [("minecraft:air", 1)]
        else:
            ground = layers or [(f"minecraft:{b}", h) for b, h in FLAT]
        generator = {"type": "minecraft:flat", "settings": {
            "biome": ids[0], "features": False, "lakes": False, "layers": [{"block": b, "height": h} for b, h in ground], "structure_overrides": []}}
    else:
        if ids and len(ids) == 1:
            source = {"type": "minecraft:fixed", "biome": ids[0]}
        elif ids and terrain in ("normal", "amplified", "large_biomes", "nether"):
            source = {"type": "minecraft:multi_noise", "biomes": spread(ids)}
        elif ids:
            source = {"type": "minecraft:checkerboard", "biomes": ids, "scale": 3}
        elif natural == "end":
            source = {"type": "minecraft:the_end"}
        else:
            source = {"type": "minecraft:multi_noise", "preset": f"minecraft:{natural}"}
        settings = own_noise(assets, game, game.read("worldgen/noise_settings", noise), name, set())
        if not mobs:
            settings["disable_mob_generation"] = True
        assets.data(f"worldgen/noise_settings/{name}", settings)
        shape = settings["noise"]
        generator = {"type": "minecraft:noise", "biome_source": source, "settings": f"{modid}:{name}"}

    # the sky and the rules
    kind = game.read("dimension_type", type_name)
    attributes = kind.setdefault("attributes", {})
    kind["has_ender_dragon_fight"] = False
    if kind.get("has_ceiling"):
        # where things end, so that player.go_to() looks below the roof of the land, not on it
        kind["logical_height"] = min(kind["logical_height"], shape["min_y"] + shape["height"] - kind["min_y"])
    if "sky" in looks:
        attributes["minecraft:visual/sky_color"] = color(looks["sky"])
    if "fog" in looks:
        attributes["minecraft:visual/fog_color"] = color(looks["fog"])
    if "clouds" in looks:
        attributes["minecraft:visual/cloud_color"] = "#00ffffff" if looks["clouds"] is None else "#cc" + color(looks["clouds"])[1:]
    if light is not None:
        kind["ambient_light"] = light
        attributes["minecraft:visual/ambient_light_color"] = color(round(light * 255) * 0x010101)
    if scale is not None:
        kind["coordinate_scale"] = float(scale)
    if time is not None:
        # The game's own day, on a clock of this dimension's own that stands still (Mods.dimension stops it).
        assets.json(f"data/{modid}/world_clock/{name}.json", {})
        timelines = ["#minecraft:universal"]
        for t in ("day", "moon"):
            data = game.read("timeline", t)
            data["clock"] = f"{modid}:{name}"
            assets.data(f"timeline/{name}_{t}", data)
            timelines.append(f"{modid}:{name}_{t}")
        assets.data(f"tags/timeline/{name}", {"values": timelines})
        kind["timelines"] = f"#{modid}:{name}"
        kind["default_clock"] = f"{modid}:{name}"
    assets.data(f"dimension_type/{name}", kind)
    assets.data(f"dimension/{name}", {"type": f"{modid}:{name}", "generator": generator})
    return made


# ---------------------------------------------------------------- plants and structures
def nbt(value) -> bytes:
    """Minecraft's binary form of a dict, as a structure file has it (whole numbers, text, lists, dicts)."""
    def text(s):
        b = s.encode("utf-8")
        return struct.pack(">H", len(b)) + b

    def kind(v):
        return {int: 3, str: 8, list: 9, dict: 10}[type(v)]

    def body(v):
        if isinstance(v, int):
            return struct.pack(">i", v)
        if isinstance(v, str):
            return text(v)
        if isinstance(v, list):
            return bytes([kind(v[0]) if v else 0]) + struct.pack(">i", len(v)) + b"".join(map(body, v))
        return b"".join(bytes([kind(x)]) + text(k) + body(x) for k, x in v.items()) + b"\0"

    return gzip.compress(b"\x0a\0\0" + body(value), mtime=0)


# ---------------------------------------------------------------- saved structure files
def read_nbt(data: bytes):
    """A structure file as (type, value) pairs, so that it can be written again as it was."""
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    at = 0

    def take(n):
        nonlocal at
        if at + n > len(data) or n < 0:
            raise ValueError("cut short")
        at += n
        return data[at - n:at]

    def text():
        return take(struct.unpack(">H", take(2))[0])

    def value(kind):
        if 1 <= kind <= 6:          # numbers stay as they are written
            return kind, take((1, 2, 4, 8, 4, 8)[kind - 1])
        if kind in (7, 11, 12):     # arrays of numbers
            n = take(4)
            return kind, n + take(struct.unpack(">i", n)[0] * {7: 1, 11: 4, 12: 8}[kind])
        if kind == 8:
            return kind, text()
        if kind == 9:
            of = take(1)[0]
            return kind, (of, [value(of) for _ in range(struct.unpack(">i", take(4))[0])])
        if kind == 10:
            out = {}
            while (k := take(1)[0]):
                name = text()
                out[name] = value(k)
            return kind, out
        raise ValueError("not NBT")

    kind = take(1)[0]
    if kind != 10:
        raise ValueError("not NBT")
    text()
    return value(kind)


def write_nbt(root) -> bytes:
    def text(b):
        return struct.pack(">H", len(b)) + b

    def body(tag):
        kind, v = tag
        if kind == 8:
            return text(v)
        if kind == 9:
            return bytes([v[0]]) + struct.pack(">i", len(v[1])) + b"".join(map(body, v[1]))
        if kind == 10:
            return b"".join(bytes([x[0]]) + text(k) + body(x) for k, x in v.items()) + b"\0"
        return v

    return gzip.compress(b"\x0a\0\0" + body(root), mtime=0)


def saved_structure(data: bytes, version: int, loot: str | None, old: bool) -> bytes:
    """A file saved by a structure block, made fit for the version of the game the mod is built for."""
    root = read_nbt(data)
    top = root[1]
    palettes = [top[b"palette"][1][1]] if b"palette" in top else [x[1][1] for x in top[b"palettes"][1][1]]
    names = []
    for palette in palettes:
        for _, entry in palette:
            for was, now in ((b"id", b"Name"), (b"properties", b"Properties")) if old else ((b"Name", b"id"), (b"Properties", b"properties")):
                if was in entry:
                    entry[now] = entry.pop(was)
    names = [entry[b"Name" if old else b"id"][1].decode() for _, entry in palettes[0]]
    if struct.unpack(">i", top[b"DataVersion"][1])[0] > version:
        top[b"DataVersion"] = (3, struct.pack(">i", version))
    if loot:
        for _, block in top[b"blocks"][1][1]:
            name = names[struct.unpack(">i", block[b"state"][1])[0]]
            if name in CHESTS:
                block[b"nbt"] = (10, {b"id": (8, name.encode()), b"LootTable": (8, loot.encode())})
    return write_nbt(root)


def biome_decorations(assets, game: Game, name: str, games: list[str], plants: bool):
    """The game's decorations that a biome adds, and (plants=False) taking away what came with like=."""
    path = f"data/{assets.modid}/worldgen/biome/{name}.json"
    data = json.loads(assets.files[path])
    features = data.setdefault("features", [])
    while len(features) < 11:
        features.append([])
    if not plants:
        features[9] = []                # 9: trees, grass, flowers
    for i, feature in enumerate(games):
        n = f"deco/{name}_{i}"          # a copy of its own: the game wants all biomes to agree on the order of what they share
        assets.data(f"worldgen/placed_feature/{n}", game.read("worldgen/placed_feature", feature))
        features[9].append(f"{assets.modid}:{n}")
    assets.data(f"worldgen/biome/{name}", data)


# the blocks that loot= fills
CHESTS = ("minecraft:chest", "minecraft:trapped_chest", "minecraft:barrel")


def structure_file(version: int, layers: list[list[str]], key: dict, loot: str | None, old: bool) -> bytes:
    """A structure from layers of text, bottom first. key: letter -> (id, {state}). "." is air, a space stays as it was."""
    palette, blocks = [], []
    for y, rows in enumerate(layers):
        for z, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch == " ":
                    continue
                bid, state = ("minecraft:air", {}) if ch == "." else key[ch]
                entry = {"Name" if old else "id": bid}
                if state:
                    entry["Properties" if old else "properties"] = state
                if entry not in palette:
                    palette.append(entry)
                block = {"pos": [x, y, z], "state": palette.index(entry)}
                if loot and bid in CHESTS:
                    block["nbt"] = {"id": bid, "LootTable": loot}
                blocks.append(block)
    size = [max(len(r) for rows in layers for r in rows), len(layers), max(map(len, layers))]
    return nbt({"DataVersion": version, "size": size, "palette": palette, "blocks": blocks, "entities": []})


def structure(assets, name: str, spacing: int, y: tuple[int, int] | None):
    """The files that make the game put data/<mod>/structure/<name>.nbt into the world."""
    rid = f"{assets.modid}:{name}"
    where = {"project_start_to_heightmap": "OCEAN_FLOOR_WG", "start_height": {"absolute": 0}, "terrain_adaptation": "beard_thin"} if y is None else \
        {"start_height": {"type": "minecraft:uniform", "min_inclusive": {"absolute": y[0]}, "max_inclusive": {"absolute": y[1]}}, "terrain_adaptation": "none"}
    assets.data(f"worldgen/structure/{name}", {"type": "minecraft:jigsaw", "biomes": f"#{assets.modid}:grows/{name}", "step": "surface_structures",
                                               "spawn_overrides": {}, "start_pool": rid, "size": 1, "max_distance_from_center": 80, "use_expansion_hack": False, **where})
    assets.data(f"worldgen/template_pool/{name}", {"fallback": "minecraft:empty", "elements": [{"weight": 1, "element": {
        "element_type": "minecraft:single_pool_element", "location": rid, "processors": "minecraft:empty", "projection": "rigid"}}]})
    assets.data(f"worldgen/structure_set/{name}", {"structures": [{"structure": rid, "weight": 1}], "placement": {
        "type": "minecraft:random_spread", "spacing": spacing, "separation": spacing // 4, "salt": zlib.crc32(rid.encode()) & 0x7FFFFFFF}})


def scatter(assets, name: str, block: str, every: int, size: int, on: list[str] | None, y: tuple[int, int] | None, old: bool, newer: bool):
    """Patches of one block: one patch every `every` chunks or so, of up to `size` blocks. old: before 26.3."""
    state = {"Name": block} if old else {"id": block}
    feature = {"to_place": {"type": "minecraft:simple_state_provider", "state": state} if old else state}
    assets.data(f"worldgen/{'configured_' if old else ''}feature/{name}", {"type": "minecraft:simple_block", **({"config": feature} if old else feature)})

    def spread(n):
        return {"type": "minecraft:trapezoid", "min": -n, "max": n, "plateau": 0}

    def move(x, up):
        if newer:
            return {"type": "minecraft:offset", "x": x, "y": up, "z": x}
        return {"type": "minecraft:random_offset", "xz_spread": x, "y_spread": up}

    if y is None:
        level = [{"type": "minecraft:heightmap", "heightmap": "MOTION_BLOCKING"}]
    else:       # under a roof: from a height, down to the floor below it
        level = [{"type": "minecraft:height_range", "height": {"type": "minecraft:uniform", "min_inclusive": {"absolute": y[0]}, "max_inclusive": {"absolute": y[1]}}},
                 {"type": "minecraft:environment_scan", "direction_of_search": "down", "max_steps": 32,
                  "target_condition": {"type": "minecraft:solid"}, "allowed_search_condition": {"type": "minecraft:matching_block_tag", "tag": "minecraft:air"}},
                 move(0, 1)]
    below = [{"type": "minecraft:solid", "offset": [0, -1, 0]}]
    if on:
        grounds = [{"type": "minecraft:matching_block_tag", "tag": g[1:], "offset": [0, -1, 0]} if g.startswith("#")
                   else {"type": "minecraft:matching_blocks", "blocks": g, "offset": [0, -1, 0]} for g in on]
        below = [{"type": "minecraft:any_of", "predicates": grounds}]
    assets.data(f"worldgen/placed_feature/{name}", {"feature": f"{assets.modid}:{name}", "placement": [
        {"type": "minecraft:rarity_filter", "chance": every}, {"type": "minecraft:in_square"}, *level, {"type": "minecraft:biome"},
        {"type": "minecraft:count", "count": size}, move(spread(6), spread(2) if y is None else spread(1)),
        {"type": "minecraft:block_predicate_filter", "predicate": {"type": "minecraft:all_of", "predicates": [
            {"type": "minecraft:matching_block_tag", "tag": "minecraft:air"}, *below, {"type": "minecraft:would_survive", "state": state}]}}]})
