"""Palette: Heavy Plant's families, slightly dulled, in seven close tones so
that shading and dust are single small steps. Ramps run dark to light and are
interpolated between a few chosen anchors. BASE names the tone a flat sheet
starts from."""
from kit import Palette


def ramp(n, *anchors):
    a = [tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for h in anchors]
    out = []
    for k in range(n):
        t = k * (len(a) - 1) / (n - 1)
        i = min(int(t), len(a) - 2)
        out.append("#%02x%02x%02x" % tuple(round(p + (q - p) * (t - i)) for p, q in zip(a[i], a[i + 1])))
    return out


PALETTE = Palette({
    "structure": {
        "rubber":    ramp(6, "0e1012", "1a1c1f", "303338"),
        "charcoal":  ramp(7, "0e1012", "24282b", "565c60"),
        "cast":      ramp(7, "100f0e", "2a2726", "5a5450"),
        "steel":     ramp(7, "2c3136", "646a70", "b4bac0"),
        "galv":      ramp(7, "343b3f", "6b7478", "a0a7aa"),
        "stainless": ramp(7, "3a434a", "7f8990", "d2d8dc"),
        "alu":       ramp(7, "3d4448", "7c8488", "b2b7b8"),
        "graphite":  ramp(6, "0c0d0f", "1e1f22", "3a3c40"),
        "concrete":  ramp(9, "35342f", "6a6861", "9c9a92"),
        "stone":     ramp(7, "1e1d1b", "45433f", "77746d"),
        "firebrick": ramp(6, "34190f", "6b3a28", "a3735a"),
        "timber":    ramp(6, "1b140e", "382b1f", "62513d"),
        "porcelain": ramp(6, "241009", "4f2c1e", "8a5f49"),
        "copper":    ramp(6, "3c2113", "8a5231", "c08a64"),
        "glass":     ramp(7, "070d10", "142a32", "5f8a92"),
        "primer":    ramp(4, "3a221c", "6a4438"),
        "rust":      ramp(5, "2c1a12", "5a3421", "8a5a3a"),
        "dirt":      ramp(4, "2e2820", "6a6052"),
    },
    "family": {
        "blue":   ramp(7, "0f1823", "264058", "6f8798"),
        "oxide":  ramp(7, "210f0b", "5c2c20", "925442"),
        "yellow": ramp(7, "3a2c0e", "8e6d28", "c9b480"),
        "orange": ramp(7, "35180c", "8c421f", "c69576"),
        "green":  ramp(7, "0b1e1a", "24503f", "618474"),
        "white":  ramp(7, "6a6f6e", "b1b5b0", "e6e7e2"),
        "kiosk":  ramp(7, "10180f", "31402f", "6d7e69"),
        "radome": ramp(7, "545b59", "9aa19f", "ccd0cd"),
    },
    "tier": {
        "stencil": ["#8f8d85", "#b9b7ae", "#d8d6cc"],
        "ink":     ["#141618", "#1f2225"],
        "safety":  ["#4d3a0a", "#7a5c12", "#a98118", "#caa02a"],
        "signal":  ["#4c1610", "#80241a", "#a83526"],
    },
    "light": {
        "fire":   ["#e8621a", "#ffa53a", "#ffdc8a"],
        "arc":    ["#cfefff", "#ffffff"],
        "lamp":   ["#ffcf85"],
        "led":    ["#eaf4ff"],
        "screen": ["#2f8c9a", "#7fe0ee"],
        "go":     ["#57e06a"],
        "amber":  ["#ffb52e"],
        "red":    ["#ff3a2e"],
        "ember":  ["#7a2510", "#b83c12", "#e2611e"],
        "litglass": ["#1f4f5a", "#3f8894", "#93cfd6"],
    },
})

BASE = {"ember": 1, "litglass": 1, "red": 0, "fire": 1, "lamp": 0, "led": 0, "screen": 1, "go": 0, "amber": 0, "arc": 0,
        "rubber": 2, "charcoal": 3, "cast": 3, "steel": 3, "galv": 3, "stainless": 3, "alu": 3, "graphite": 2,
        "concrete": 5, "stone": 3, "firebrick": 3, "timber": 3, "porcelain": 3, "copper": 3, "glass": 2,
        "blue": 3, "oxide": 3, "yellow": 3, "orange": 3, "green": 3, "white": 4, "kiosk": 3, "radome": 4,
        "stencil": 1, "ink": 0, "safety": 2, "signal": 1, "primer": 2, "rust": 2, "dirt": 2}
