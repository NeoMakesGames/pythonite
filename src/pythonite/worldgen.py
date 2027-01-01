"""Dimensions: a mod's own worlds.

Minecraft describes a world in JSON whose format changes from version to version, so nothing is written here from
memory: the overworld's (or the nether's, or the end's) own files are read from the game's jar and changed.
"""
from __future__ import annotations

import json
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

    def read(self, kind, name):
        return json.loads(self.jar.read(f"data/minecraft/{kind}/{name}.json"))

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
