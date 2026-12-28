"""The one palette. Every material is seven tones, dark to light, made from one base
colour (tone 3): shadows go cold and near black, lights go dusty. Painters work in
fractions of a tone; painters.finish rounds them at the end.

A name means one colour. Before adding one, look for a near neighbour here."""
from kit import Palette

MID = 3


def _rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def ramp(base, dust=.10, cold=.35, gain=(.36, .55, .77, 1, 1.2, 1.43, 1.72)):
    b, out = _rgb(base), []
    for k, g in enumerate(gain):
        c = [v * g for v in b]
        grey = sum(c) / 3
        if k < MID:                                 # shadows lose colour toward a cold black
            t = cold * (MID - k) / MID
            c = [v * (1 - t) + grey * w * t for v, w in zip(c, (.94, 1, 1.1))]
        else:                                       # lights are bleached and dusty
            t = dust * (k - MID)
            c = [v * (1 - t) + grey * w * t for v, w in zip(c, (1.1, 1.03, .9))]
        out.append("#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c))
    return out


# Coats of paint, and anything else whose lights should look dusty.
PAINTS = {
    # one to a family
    "blue": "#2d465c",                              # assemblers, processing
    "oxide": "#6a3122",                             # furnaces
    "yellow": "#81622a",                            # drills (quarry ochre)
    "orange": "#8a4620",                            # inserters
    "green": "#2c5142",                             # chemistry, and whatever carries fluid
    "white": "#a6acab",                             # science
    "kiosk": "#414c38",                             # power (olive)
    "radome": "#7f8786",                            # beacon
    "cream": "#8a836d",                             # circuit fixtures, trims
    "wine": "#48212a",                              # flamethrower turret: the pilot's gas bottle
    "drab": "#6b6149",                              # turrets, mines, vehicles: greyer than the ochre, browner than the olive
    "darkdrab": "#625a44",                          # radar only: a shade under `drab`
    "railred": "#7e2620",                           # rail
    "damson": "#5c3d4c",                            # biology
    "uranium": "#1f5a2f",                           # trim of everything nuclear; its light is `glow`
    "water": "#25708a",                             # water service
    "signal": "#749486",                            # combinators: instrument green
    "wirered": "#94281f", "wiregreen": "#2b7d3d",   # collars of circuit studs
    "lampgo": "#1f9a4c", "lampamber": "#d2851a", "lampred": "#c92a1d",          # signals: a burning lamp,
    "offgo": "#16301f", "offamber": "#40300f", "offred": "#431813",             # a dark one,
    "washgo": "#22402f", "washamber": "#4a3c22", "washred": "#4d2723",          # and its light on the housing
    "enamel": "#99a5ab",                            # cryogenic plant: a colder white
    "teal": "#28605d", "ice": "#6a8aa2", "rose": "#743648", "lime": "#757b36", "violet": "#524672",     # the five robot chests
    # drawn as they are; the wear pass leaves them alone
    "lens": "#fff3dc",                              # the small lamp's jar, to be tinted by the game
    "cell": "#1b283c",                              # solar cells
    "dullfoil": "#8a6f3a",                          # `foil` with dustier lights: crusher, rocket silo
    "freight": "#304a90", "works": "#a89638",       # the two robots
    "fluid": "#b4b8ba",                             # the fluid wagon's gauge, to be tinted by the game
    "plasma": "#7d76b8",                            # fusion
    "plume": "#7890b8", "fuelmark": "#80545a", "oxmark": "#5c7c8a",     # thruster
    "shoot": "#56663a",                             # seedlings
    "flesh": "#98797a", "gill": "#653b41", "murk": "#5c3f1c", "broth": "#a07838"}      # biochamber's culture
METALS = {
    "iron": "#38332f", "char": "#2d3134", "graphite": "#1f2125", "steel": "#6a6e71",
    "galv": "#6b7375", "stainless": "#87919a", "alu": "#787f81", "copper": "#8a5535",
    "blacked": "#41474d", "blued": "#3b4757", "purpled": "#473c46", "strawed": "#5f5039",       # steel furnace: tempered plate
    "busbar": "#764737",                            # heat pipe and heat exchanger: dark copper
    "contact": "#724638",                           # heating tower's terminals: `busbar` as it stood that day
    "foil": "#8a6f3a"}                              # gold blanket on whatever is built in orbit
EARTH = {
    "rubber": "#1d1e20", "concrete": "#6d6a62", "stone": "#54504a", "brick": "#6b3d29",
    "timber": "#3d3025", "porcelain": "#5c3525", "rust": "#5d3721", "dirt": "#574a38", "oil": "#191613",
    "canvas": "#514b38", "crate": "#5f4b33",
    "firebrick": "#8f6243",                         # stone furnace
    "frost": "#8ba2ae",                             # cryogenic plant
    "specimen": "#80463f", "fungus": "#86705a", "agar": "#a06a2a",      # biolab
    "hide": "#5e3d35", "nestbone": "#8d755b", "ichor": "#a5611d"}       # captive nest
MARKS = {"stencil": ["#6f6d66", "#8f8d84", "#aeaba1", "#c8c5ba"], "ink": ["#141517", "#1d1f21"],
         "safety": ["#4d3a10", "#6b5115", "#8c6a18", "#ad851f", "#c79c2c"], "valve": ["#4a1512", "#6d1f1a", "#8c2b23"]}
LIGHT = {"fire": ["#5a1a08", "#a2300d", "#e05a18", "#ff9a30", "#ffe093"], "sodium": ["#d98a35", "#ffc06a", "#ffe3b0"],
         "room": ["#3b4d55", "#5b727b", "#84a0a8", "#b3cbd0", "#dcebec"],
         "cold": ["#14262d", "#1f3f49", "#2f6470", "#4b8f9b", "#83c1c8", "#c6ebec", "#f2ffff"],
         "arc": ["#a9d4ff", "#eef8ff"], "go": ["#4fd35c"], "amber": ["#ffb02e"], "red": ["#ff3b2c"],
         "glow": ["#0a3d1a", "#0f6a2b", "#18993f", "#3fd268", "#a6f5b4"]}                 # the one uranium light
GLASS = {"pane": ["#84a9b5", "#d6eaf0"],            # see-through
         "glass": ["#0a1013", "#101a1f", "#182830", "#253b45", "#3a5661", "#6b8b95"]}      # painted dark glazing, opaque

# Materials the game draws see-through, and how opaque. No other material may use their colours.
SEE_THROUGH = {"pane": .24, "broth": .27}

PALETTE = Palette({
    "paint": {k: ramp(v) for k, v in PAINTS.items()},
    "metal": {k: ramp(v, .05) for k, v in METALS.items()},
    "earth": {k: ramp(v, .05) for k, v in EARTH.items()},
    "marks": MARKS, "light": LIGHT, "glass": GLASS})
