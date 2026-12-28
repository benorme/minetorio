"""yard.py <out> iso|top|eyes|night: one yard that uses all five, joined as a player would."""
import sys
from scene import *                                              # noqa: F403

ROWS = """
................................
................................
...sssssscccccccccccccc.........
..sssssssccccccccccccccrrrrrrr..
..sssssssccccccccccccccrrrrrrr..
..sssssssccccccccccccccrrrrrrr..
..sssssssccccccccccccccrrrrrrr..
..sssssssccccccccccccccrrrrrrr..
..sssssssccccccccccccccrrrrrrr..
..sssssssccccccccccccccrrrrrrr..
..sshhhhhhhhhhhhhhhhhhhRRRRRRR..
..ssccccccccccccccccccccrrrrrr..
..sshhhhhhhhhhhhhhhhhhhRRRRRRR..
..sssssssccccccccccccccrrrrrrr..
..sssssssccccccccccccccrrrrrrr..
..sssssssccchhhhhhccccrRRRRRrr..
...sssssscccH....HccccrRrrrRrr..
....sssssccch....hccccrRrrrRrr..
......sssccch....hccccrRrrrRrr..
.........ccch....hccccrRRRRRrr..
.........ccchhhhhhccccrrrrrrrr..
.........cccccccccccc...........
.........cccccccccccc...........
................................
""".split()
KEY = {".": None, "s": "stone-brick", "c": "concrete", "h": "hazard-concrete", "H": "hazard-concrete", "r": "refined-concrete", "R": "refined-hazard-concrete"}


def at(x, z):
    if not (0 <= z < len(ROWS) and 0 <= x < 32):
        return None
    c = ROWS[z][x]
    if c == "." and 13 <= x <= 16 and 16 <= z <= 19:
        return "concrete"
    n = KEY[c]
    return n + "/right" if n and "hazard" in n and (z == 12 or z == 20) else n


def items():
    s = []

    def put(n, x, z, d=0, sh=0, **pose):
        s.append((n, (x, z), d, sh, pose or None))
    for x in range(2, 30):
        put("transport-belt" if x < 20 else "express-transport-belt", x, 11, 4)
    put("assembling-machine-1", 5, 6), put("inserter", 6, 9, 8, arm_rot=.4)
    put("stone-furnace", 4, 14), put("stone-furnace", 7, 14), put("inserter", 4, 13, 0, arm_rot=.3), put("inserter", 7, 13, 0, arm_rot=.05)
    put("assembling-machine-2", 11, 6), put("assembling-machine-2", 16, 6), put("inserter", 12, 9, 8, arm_rot=.1), put("inserter", 17, 9, 8, arm_rot=.5)
    put("steel-chest", 14, 9), put("steel-chest", 15, 9)
    put("storage-tank", 10, 2), put("chemical-plant", 18, 2)
    for x in range(13, 18):
        put("pipe", x, 3, 0, 10)
    put("roboport", 13, 16)
    put("assembling-machine-3", 25, 6), put("fast-inserter", 26, 9, 8, arm_rot=.3)
    put("electric-furnace", 24, 16), put("lab", 25, 3)
    put("small-electric-pole", 10, 9), put("small-electric-pole", 9, 13), put("medium-electric-pole", 21, 14), put("beacon", 19, 15)
    put("accumulator", 3, 3), put("accumulator", 5, 3)
    return s


PEOPLE = [(9.4, 14.6), (21.4, 9.4), (27.7, 19.2), (28.2, 14.3), (7.2, 4.6), (18.4, 13.6)]
Y = Yard("yard", (32, 24), at, items(), PEOPLE)
EYES = [("Off the setts, on to the slabs", (2.7, 1.6, 17.9, 74, -13)), ("The refined floor, its steel edge and a marked bay", (21.3, 1.6, 21.7, 27, -14)),
        ("Along the marked lane beside the belt", (9.2, 1.6, 12.6, 82, -15)), ("From a roof", (6.0, 11, 25.2, 38, -34))]
if __name__ == "__main__":
    out, what = sys.argv[1], sys.argv[2:]
    for w in what:
        if w == "iso":
            im = Y.iso(1, 60).image(P.BG)
        elif w == "top":
            im = Y.top(2).image(P.BG)
        else:
            cs = [Y.eye(*e, 960, 540) for _, e in EYES]
            im = grid([c.image() if w == "eyes" else c.night(P.BG) for c in cs], 2)
        im.save("%s/fpfloors_yard_%s.png" % (out, w))
        print(w, im.size, flush=True)
