#!/usr/bin/env python3
"""The walker at work: standing over a line of inserters and belts between two
rows of machines, from the south-east and from the ground. Writes
sheets/scene-stride.png and scene-stride-eye.png.

    python3 art/explore/fp-walker/tools/stride.py
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared2"))
import present as P                                              # noqa: E402

B, W = "transport-belt", (15, 11)


def items():
    s = [("spidertron", (6, 5), 4, 0, None)]
    s += [("assembling-machine-2", (x, 0), 0, 0, None) for x in (0, 3, 11)] + [("chemical-plant", (7, 0), 0, 0, None)]
    s += [(B, (x, z), 4, 0, None) for x in range(15) for z in (5, 6)]
    s += [("inserter", (x, 4), 8, 0, {"arm_rot": r}) for x, r in ((1, .1), (5, .3), (12, .5))] + [("inserter", (x, 7), 0, 0, {"arm_rot": r}) for x, r in ((1, .4), (7, .2))]
    s += [("steel-chest", (7, 8), 0, 0, None), ("steel-chest", (1, 8), 0, 0, None)]
    s += [("stone-wall", (x, 10), 0, 10, None) for x in range(15)]
    return s


lib = P.load("fp-walker")
out = P.OUT / "fp-walker/sheets"
kind = lambda x, z: "stone" if z < 4 else "dirt" if z < 8 else "grass"                 # noqa: E731
pl = P.Place(lib, "stride", W, kind, items(), [(10.4, 8.1), (4.2, 8.3)])
P.save(pl.iso(4), out / "scene-stride.png")
P.save(pl.eye(dict(pos=(13.6 * 16, 1.6 * 8, 8.4 * 16), yaw=-66, pitch=17, fov=74), 1600, 1000), out / "scene-stride-eye.png")
P.save(pl.eye(dict(pos=(3.4 * 16, 1.6 * 8, 8.9 * 16), yaw=52, pitch=30, fov=80), 1600, 1000), out / "scene-stride-under.png")
