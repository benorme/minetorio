"""Palette. Every material is seven tones, dark to light, made from one base
colour (tone 3): shadows go cold and near black, lights go dusty. Painters work
in fractions of a tone; painters.finish rounds them at the end."""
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


PAINTS = {"blue": "#2d465c", "oxide": "#6a3122", "yellow": "#81622a", "orange": "#8a4620",
          "green": "#2c5142", "white": "#a6acab", "kiosk": "#414c38", "radome": "#7f8786",
          "wine": "#48212a", "cream": "#8a836d"}
METALS = {"iron": "#38332f", "char": "#2d3134", "graphite": "#1f2125", "steel": "#6a6e71",
          "galv": "#6b7375", "stainless": "#87919a", "alu": "#787f81", "copper": "#8a5535"}
EARTH = {"rubber": "#1d1e20", "concrete": "#6d6a62", "stone": "#54504a", "brick": "#6b3d29",
         "timber": "#3d3025", "porcelain": "#5c3525", "rust": "#5d3721", "dirt": "#574a38", "oil": "#191613",
         "canvas": "#514b38", "crate": "#5f4b33"}

def make(paints=None, metals=None, earth=None):
    """Field Plant's palette, with any extra base colours a task adds (name: "#rrggbb")."""
    pa, me, ea = {**PAINTS, **(paints or {})}, {**METALS, **(metals or {})}, {**EARTH, **(earth or {})}
    return Palette({
        "paint": {k: ramp(v) for k, v in pa.items()},
        "metal": {k: ramp(v, .05) for k, v in me.items()},
        "earth": {k: ramp(v, .05) for k, v in ea.items()},
        "marks": {"stencil": ["#6f6d66", "#8f8d84", "#aeaba1", "#c8c5ba"], "ink": ["#141517", "#1d1f21"],
                  "safety": ["#4d3a10", "#6b5115", "#8c6a18", "#ad851f", "#c79c2c"], "valve": ["#4a1512", "#6d1f1a", "#8c2b23"]},
        "light": {"fire": ["#5a1a08", "#a2300d", "#e05a18", "#ff9a30", "#ffe093"], "sodium": ["#d98a35", "#ffc06a", "#ffe3b0"],
                  "room": ["#3b4d55", "#5b727b", "#84a0a8", "#b3cbd0", "#dcebec"],
                  "cold": ["#14262d", "#1f3f49", "#2f6470", "#4b8f9b", "#83c1c8", "#c6ebec", "#f2ffff"],
                  "arc": ["#a9d4ff", "#eef8ff"], "go": ["#4fd35c"], "amber": ["#ffb02e"], "red": ["#ff3b2c"]},
        "glass": {"pane": ["#84a9b5", "#d6eaf0"], "glass": ["#0a1013", "#101a1f", "#182830", "#253b45", "#3a5661", "#6b8b95"]},
    })


PALETTE = make()
