#!/usr/bin/env python3
"""wip.py <design> [-k n]: the six siblings, four ways, for work in progress."""
import sys
from view import DESIGNS, EAST, OUT, R, TYPES, beside, below, draw, item, person, put
d = sys.argv[1]
k = 6
r = []
for cam, pose in ((R.iso(4), {"arm_rot": .12}), (R.iso(4), {"arm_rot": .62}), (EAST(6), {"arm_rot": 0}), (R.top(7), {"arm_rot": 0})):
    r.append(beside([draw(cam, put(d + "-" + t, (0, 0), 0, **pose) + item(d + "-" + t, (0, 0), 0, pose) + (person(1.4, .2) if cam.m[2][0] and t == "inserter" else [])) for t in TYPES]))
below(r).save(OUT / ("wip-%s.png" % d))
