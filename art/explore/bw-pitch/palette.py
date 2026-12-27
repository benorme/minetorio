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


PAINTS = {"blue": "#2a4c6b", "oxide": "#7c2f1d", "yellow": "#8b6a2b", "orange": "#9a4a1c",
          "green": "#28614a", "white": "#b2b4ac", "kiosk": "#4c5433", "mauve": "#5d4e6e", "buff": "#8d8062"}
METALS = {"iron": "#2a2624", "char": "#212427", "graphite": "#17191c", "steel": "#5f6366",
          "galv": "#4e5457", "stainless": "#838d95", "alu": "#474c4f", "copper": "#7c4a2d"}
EARTH = {"rubber": "#151618", "concrete": "#48463f", "stone": "#37332f", "brick": "#5a2f20",
         "timber": "#2e251d", "porcelain": "#5a3021", "rust": "#4f2d1b", "dirt": "#46392b", "oil": "#121010", "cast": "#5b5850"}

PALETTE = Palette({
    "paint": {k: ramp(v) for k, v in PAINTS.items()},
    "metal": {k: ramp(v, .05) for k, v in METALS.items()},
    "earth": {k: ramp(v, .05) for k, v in EARTH.items()},
    "marks": {"stencil": ["#6f6d66", "#8f8d84", "#aeaba1", "#c8c5ba"], "ink": ["#141517", "#1d1f21"],
              "safety": ["#4d3a10", "#6b5115", "#8c6a18", "#ad851f", "#c79c2c"], "valve": ["#4a1512", "#6d1f1a", "#8c2b23"]},
    "light": {"fire": ["#3f1105", "#96290b", "#e05a18", "#ff9a30", "#ffe093"], "sodium": ["#d98a35", "#ffc06a", "#ffe3b0"],
              "cold": ["#14262d", "#1f3f49", "#2f6470", "#4b8f9b", "#83c1c8", "#c6ebec", "#f2ffff"],
              "arc": ["#2b4f7d", "#5d8fc4", "#c2dbf0", "#eef6ff"], "mercury": ["#2f6b56", "#6fc2a0", "#b9f2d8", "#effff6"],
              "corona": ["#3a2a66", "#6a4fc0", "#a48cf2", "#ddd2ff"], "go": ["#4fd35c"], "amber": ["#ffb02e"], "red": ["#ff3b2c"]},
    "glass": {"pane": ["#7f9ba3", "#c9dde2"], "glass": ["#0a1013", "#101a1f", "#182830", "#253b45", "#3a5661", "#6b8b95"]},
})
