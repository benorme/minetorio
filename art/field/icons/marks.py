"""A mark in the corner of what else would be mistaken for its neighbour: bars for the level, as the approved belts, portals and
presses wear them, or a sign for what it does. It is the upper left corner, for a slot writes the count at the lower right and
the notches of quality at the lower left. Every stroke is two pixels wide on even pixels, so that it is whole at half the size."""
import numpy as np

CREAM, DARK = (242, 230, 196, 255), (14, 15, 16, 255)
LEVEL = {**{t + k: i for i, t in enumerate(("", "fast-", "express-", "turbo-"), 1) for k in ("transport-belt", "underground-belt", "splitter")},
         **{"assembling-machine-%d" % i: i for i in (1, 2, 3)}, "inserter": 1, "fast-inserter": 2,
         **{k + "-module" + ("-%d" % i if i > 1 else ""): i for k in ("speed", "efficiency", "productivity", "quality") for i in (1, 2, 3)},
         "battery-equipment": 1, "battery-mk2-equipment": 2, "battery-mk3-equipment": 3, "energy-shield-equipment": 1, "energy-shield-mk2-equipment": 2,
         "personal-roboport-equipment": 1, "personal-roboport-mk2-equipment": 2, "power-armor": 1, "power-armor-mk2": 2}
SIGN = {"arithmetic-combinator": ("..#..", "..#..", "#####", "..#..", "..#.."), "decider-combinator": ("##...", "..##.", "....#", "..##.", "##..."), "selector-combinator": ("#####", ".....", "#####", ".....", "#####"),
        "burner-inserter": ("..#..", ".##..", ".###.", "#####", ".###."), "long-handed-inserter": (".....", ".#.#.", "#####", ".#.#.", "....."),
        "bulk-inserter": ("..#..", "#####", "#...#", "#...#", ".#.#."), "landing-pad-unloading-bay": ("..#..", "..#..", "#####", ".###.", "..#.."),
        "stack-inserter": ("#####", ".....", "#####", ".....", "#####")}


def marked(name, a):
    if name in LEVEL:
        m = np.zeros((12, 4 * LEVEL[name] + 2), bool)
        m[2:-2] = [(x % 4) in (2, 3) for x in range(m.shape[1])]
    elif name in SIGN:
        m = np.pad(np.array([[c == "#" for c in r] for r in SIGN[name]]).repeat(2, 0).repeat(2, 1), 2)
    else:
        return a
    h, w = m.shape
    a[:h, :w] = np.where(m[..., None], CREAM, DARK)
    return a
