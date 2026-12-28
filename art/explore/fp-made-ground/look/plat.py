"""The space platform: 26 by 26 tiles of it with a hub, bays, thrusters, a collector and a line of machines.
    python3 art/explore/fp-made-ground/look/plat.py [iso|edge|under|deck|top]"""
import sys
from world import *                                              # noqa: F403

lib = load()
borrow(lib, "fp-space-hub", "space-platform-hub", "cargo-bay"), borrow(lib, "fp-thruster", "thruster"), borrow(lib, "fp-asteroid-collector", "asteroid-collector")
borrow(lib, "fp-crusher", "crusher"), borrow(lib, "fp-solar-panel", "solar-panel"), borrow(lib, "fp-pipe-c", "pipe")
O = 10
X, F = "express-transport-belt", "fast-inserter"
at = [("space-platform-hub", 9, 5), ("cargo-bay", 17, 5), ("cargo-bay", 17, 9), ("cargo-bay", 5, 5),
      ("thruster", 5, 21), ("thruster", 9, 21), ("thruster", 13, 21), ("solar-panel", 1, 11), ("solar-panel", 1, 14), ("solar-panel", 4, 11), ("solar-panel", 4, 14),
      ("assembling-machine-3", 12, 16), ("assembling-machine-3", 16, 16), ("electric-furnace", 8, 16), ("steel-chest", 21, 17)]
items = [(n, (x + O, z + O), 0, 0, None) for n, x, z in at]
items += [("asteroid-collector", (23 + O, z + O), 4, 0, None) for z in (6, 10)] + [("crusher", (22 + O, 14 + O), 0, 0, None)]
items += [(X, (x + O, 14 + O), 12, 0, None) for x in range(8, 22)]
items += [(F, (x + O, 15 + O), 8, 0, {"arm_rot": a}) for x, a in ((9, .1), (13, .5), (17, .3))]


def kind(x, z):
    x, z = x - O, z - O
    on = 0 <= x < 26 and 3 <= z < 26 and not (x >= 19 and z >= 19) and not (x < 4 and z >= 18) and not (x < 3 and z < 9)
    return "space-platform-foundation" if on else "space"


people = [(23.6 + O, 17.5 + O), (18.3 + O, 22.6 + O), (21.6 + O, 12.8 + O), (3.2 + O, 17.2 + O)]
if __name__ == "__main__":
    what = sys.argv[1:]
    w = World(lib, kind, (46, 46), items, people)
    if "iso" in what:
        w.iso(1, (23.5, 24), 1760, 1060, sky=SPACE).save(OUT / "look-plat-iso.png")
    if "edge" in what:                                               # standing on the south-east corner arm, across the notch
        w.eye((17.6 + O, 1.7, 25.4 + O), 38, -14, sky=SPACE).save(OUT / "look-plat-edge.png")
    if "out" in what:                                                # from outside, a little above the deck
        w.eye((25 + O, 5.5, 31 + O), -28, -14, sky=SPACE).save(OUT / "look-plat-out.png")
    if "under" in what:
        w.eye((23 + O, -9, 33 + O), -30, 16, sky=SPACE).save(OUT / "look-plat-under.png")
    if "deck" in what:
        w.eye((6.5 + O, 1.6, 19.3 + O), 62, -12, sky=SPACE).save(OUT / "look-plat-deck.png")
    if "top" in what:
        w.top(2, (23, 24), 1100, 1000, sky=SPACE).save(OUT / "look-plat-top.png")
