"""Foundation over lava with a foundry line; the ice platform with the machines of the cold.
    python3 art/explore/fp-made-ground/look/others.py [lava|lavaeye|ice|iceeye]"""
import sys
from world import *                                              # noqa: F403

lib = load()
borrow(lib, "fp-foundry", "foundry"), borrow(lib, "fp-big-electric-pole", "big-electric-pole"), borrow(lib, "fp-pipe-c", "pipe")
borrow(lib, "fp-cryogenic-plant", "cryogenic-plant"), borrow(lib, "fp-heating-tower", "heating-tower"), borrow(lib, "fp-heat", "heat-pipe")
X, F, O = "express-transport-belt", "fast-inserter", 10


def wild(x, z, n, sea, land):
    x, z = x - O, z - O
    if 0 <= x < 24 and 0 <= z < 24 and not (x >= 17 and z >= 18) and not (x < 5 and z >= 20):
        return n
    return land if z < -3 + hash_(x // 3, 1) % 2 else sea


def put(rows):
    return [(n, (x + O, z + O), d, s, p) for n, x, z, d, s, p in rows]


works = {
    "lava": ("foundation", "lava", "basalt", [("foundry", x, 3, 0, 0, None) for x in (2, 8, 14)] + [(X, x, 9, 4, 0, None) for x in range(0, 24)]
             + [(F, x, 8, 8, 0, {"arm_rot": a}) for x, a in ((4, .1), (10, .4), (16, .25))] + [("electric-furnace", x, 11, 0, 0, None) for x in (3, 8)]
             + [("storage-tank", 14, 13, 0, 0, None), ("big-electric-pole", 20, 4, 0, 0, None), ("steel-chest", 7, 17, 0, 0, None)] + [("pipe", x, 15, 0, 10, None) for x in (17, 18, 19)]),
    "ice": ("ice-platform", "icesea", "snowfield", [("cryogenic-plant", x, 2, 0, 0, None) for x in (3, 10)] + [("heating-tower", 18, 3, 0, 0, None), ("storage-tank", 5, 12, 0, 0, None), ("storage-tank", 9, 12, 0, 0, None)]
            + [(X, x, 9, 4, 0, None) for x in range(0, 20)] + [(F, x, 8, 8, 0, {"arm_rot": a}) for x, a in ((5, .1), (12, .4))] + [("assembling-machine-3", 14, 11, 0, 0, None), ("steel-chest", 12, 17, 0, 0, None)]
            + [("heat-pipe", x, 7, 0, 10, None) for x in range(2, 21)]),
}
people = [(16.3 + O, 17.2 + O), (7 + O, 19 + O), (21.5 + O, 11 + O)]
if __name__ == "__main__":
    what = sys.argv[1:]
    for k, (n, sea, land, rows) in works.items():
        if k in what or k + "eye" in what:
            w = World(lib, lambda x, z: wild(x, z, n, sea, land), (46, 46), put(rows), people, margin=16)
            if k in what:
                w.iso(1, (23, 23), 1600, 1000).save(OUT / ("look-%s-iso.png" % k))
            if k + "eye" in what:
                w.eye((15.2 + O, 1.7, 22.2 + O), -8, -12).save(OUT / ("look-%s-eye.png" % k))
