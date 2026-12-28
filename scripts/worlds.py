#!/usr/bin/env python3
"""Writes the mod's dimensions, their clocks and their biomes.

Every surface has a day of its own length, and a dimension's clock hangs on its
type, so there is one of everything per surface. That is too much to keep alike
by hand. Run it from anywhere after changing a colour; it rewrites the files.
"""
import json
import pathlib

DATA = pathlib.Path(__file__).resolve().parent.parent / "mod/src/main/resources/data/throughput"
POOL = 16
# A day on the clock, whatever its length: noon at 6000, and full light, dusk,
# dark and dawn where the core has its solar panels fade.
DAY, SUNSET, DARK, LIGHTER = 24000, 12000, 16800, 19200

NO_SPAWNS = {"argument": {"spawn_costs": {}, "spawns_by_category": {k: [] for k in (
    "ambient", "axolotls", "creature", "misc", "monster", "underground_water_creature", "water_ambient", "water_creature")}},
    "modifier": "overlay"}


def write(path, data):
    path = DATA / path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent="\t", sort_keys=True) + "\n")


def keys(*pairs, modifier=None):
    out = {"keyframes": [{"ticks": t, "value": v} for t, v in pairs]}
    return out | {"modifier": modifier} if modifier else out


def fade(day, night, begin=SUNSET, end=DARK):
    """Full through the day, down over the evening, back over the morning."""
    return keys((DAY - begin - DAY // 2, day), (begin, day), (end, night), (DAY - end + DAY // 2, night), modifier="multiply")


def timeline(clock):
    warm = "e88a4a"
    return {
        "clock": clock,
        "period_ticks": DAY,
        "tracks": {
            "minecraft:visual/sun_angle": keys((6000, 360.0), (6000, 0.0)),
            "minecraft:visual/moon_angle": keys((6000, 540.0), (6000, 180.0)),
            "minecraft:visual/star_angle": keys((6000, 360.0), (6000, 0.0)),
            # Night is dim, not black: people work through it.
            "minecraft:visual/sky_light_factor": fade(1.0, 0.34),
            "minecraft:visual/sky_light_color": fade("#ffffff", "#8e9cff"),
            "minecraft:visual/sky_color": fade("#ffffff", "#0b0f1c", end=DARK - 900),
            "minecraft:visual/fog_color": fade("#ffffff", "#161a28", end=DARK - 900),
            "minecraft:visual/cloud_color": fade("#ffffffff", "#ff23262f"),
            "minecraft:visual/star_brightness": keys((0, 0.0), (SUNSET, 0.0), (DARK, 0.5), (LIGHTER, 0.5), modifier="maximum"),
            "minecraft:visual/sunrise_sunset_color": keys(
                (900, "#00" + warm), (10800, "#00" + warm), (12600, "#c0" + warm), (14600, "#00a0405a"),
                (21400, "#00a0405a"), (23400, "#b0" + warm)),
            "minecraft:gameplay/sky_light_level": fade(1.0, 0.27),
        },
    }


def dimension_type(attributes, **more):
    return {
        "ambient_light": 0.06,
        "attributes": {"minecraft:" + k: v for k, v in attributes.items()},
        "coordinate_scale": 1.0,
        "has_ceiling": False,
        "has_ender_dragon_fight": False,
        "has_skylight": True,
        "height": 256,
        "infiniburn": "#minecraft:infiniburn_overworld",
        "logical_height": 256,
        "min_y": 0,
        "monster_spawn_block_light_limit": 0,
        "monster_spawn_light_level": 0,
    } | more


def biome(sky, fog, water, *, clear=(48.0, 1500.0), water_fog=None, water_clear=None, rain=False, temperature=0.8, downfall=0.4,
          grass=None, foliage=None, particles=(), clouds=None, light=None, loop=None, more=None):
    attributes = {
        "gameplay/natural_mob_spawns": NO_SPAWNS,
        "visual/sky_color": sky,
        "visual/fog_color": fog,
        "visual/fog_start_distance": clear[0],
        "visual/fog_end_distance": clear[1],
        "visual/sky_fog_end_distance": min(clear[1], 700.0),
    }
    if water_fog:
        attributes["visual/water_fog_color"] = water_fog
    if water_clear:
        attributes["visual/water_fog_end_distance"] = water_clear
    if clouds:
        attributes["visual/cloud_color"] = clouds
    if light:
        attributes["visual/sky_light_color"], attributes["visual/sky_light_factor"] = light
    if loop:
        attributes["audio/ambient_sounds"] = {"loop": loop}
    if particles:
        attributes["visual/ambient_particles"] = {
            "argument": [{"particle": {"type": "minecraft:" + p}, "probability": n} for p, n in particles], "modifier": "append"}
    effects = {"water_color": water}
    if grass:
        effects["grass_color"] = grass
        effects["foliage_color"] = foliage or grass
    return {
        "attributes": {"minecraft:" + k: v for k, v in (attributes | (more or {})).items()},
        "carvers": [],
        "downfall": downfall,
        "effects": effects,
        "features": [],
        "has_precipitation": rain,
        "temperature": temperature,
    }


# The game brightens the fog under water until its strongest colour is full, once eyes
# have grown used to it. It does not if one of them is 0, so murky water has no blue. It
# also mixes biomes near their borders, so land has the same fog under water as its sea.

# One sky to a planet, or it would change with every step over a border.
GREEN = {"sky": "#74a9ec", "fog": "#c3d8ee", "water": "#3a82bd", "water_fog": "#12425f", "temperature": 0.8}
VOLCANIC = {"sky": "#7d5748", "fog": "#8a6a58", "water": "#5b6158", "clear": (16.0, 760.0), "clouds": "#d8453731", "temperature": 2.0,
            "downfall": 0.0, "light": ("#ffe2cc", 0.92)}
STORMY = {"sky": "#40364f", "fog": "#6d5a66", "water": "#1b1518", "clear": (16.0, 820.0), "clouds": "#e8312a38", "temperature": 1.4,
          "downfall": 0.0, "light": ("#e6d6f2", 0.8), "water_fog": "#0b0800", "water_clear": 7.0}
SPORES = {"sky": "#8aa694", "fog": "#a9b598", "water": "#5f6f3d", "water_fog": "#3a4400", "clear": (12.0, 640.0), "rain": True,
          "temperature": 0.9, "downfall": 0.9, "grass": "#6f8f45", "foliage": "#7a8a3c"}
FROZEN = {"sky": "#9fbdd4", "fog": "#dfe9f1", "water": "#4c7f92", "water_fog": "#1c3a48", "clear": (16.0, 700.0),
          # Warm enough that lakes stay open and no snow settles on machines.
          "temperature": 0.2, "downfall": 0.2, "light": ("#e8f3ff", 0.95)}

BIOMES = {
    "grassland": biome(**GREEN, rain=True, grass="#7fb04c", foliage="#6c9c3c"),
    "steppe": biome(**GREEN, rain=True, grass="#a3a850", foliage="#93963f"),
    "desert": biome(**GREEN, grass="#b9aa5e", foliage="#a5984c"),
    "sea": biome(**GREEN, rain=True, grass="#7fb04c", foliage="#6c9c3c"),
    "ash": biome(**VOLCANIC, particles=[("white_ash", 0.02), ("ash", 0.01)], loop="minecraft:ambient.basalt_deltas.loop"),
    "embers": biome(**VOLCANIC, particles=[("ash", 0.05), ("white_ash", 0.02)], loop="minecraft:ambient.basalt_deltas.loop"),
    "ruins": biome(**STORMY),
    "oil_sea": biome(**STORMY),
    "fen": biome(**SPORES, particles=[("spore_blossom_air", 0.004)]),
    "fen_water": biome(**SPORES, water_clear=28.0, particles=[("spore_blossom_air", 0.004)]),
    "ice": biome(**FROZEN, particles=[("snowflake", 0.012)]),
    "ice_sea": biome(**FROZEN, particles=[("snowflake", 0.012)]),
}

MUSIC = {k: {"sound": "minecraft:music." + v, "min_delay": 12000, "max_delay": 24000} for k, v in (("creative", "creative"), ("default", "game"))}
GROUND = {
    "audio/background_music": MUSIC,
    "visual/ambient_light_color": "#0c0c0e",
    "visual/cloud_color": "#ccffffff",
    "visual/has_sky_occluder": True,
}


def main():
    for name, data in BIOMES.items():
        write("worldgen/biome/%s.json" % name, data)
    for i in range(POOL):
        me = "surface_%d" % i
        write("world_clock/%s.json" % me, {})
        write("timeline/%s.json" % me, timeline("throughput:" + me))
        write("dimension_type/%s.json" % me, dimension_type(GROUND, default_clock="throughput:" + me, timelines="throughput:" + me))
        write("dimension/%s.json" % me, {"type": "throughput:" + me, "generator": {
            "type": "throughput:sim", "surface": i, "biome": "throughput:grassland"}})


if __name__ == "__main__":
    main()
