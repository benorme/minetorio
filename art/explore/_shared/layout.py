"""The fixed line-up, factory scene and scale field, the same for every
direction. Coordinates are tiles: x east, z south. A placement is
(name, (x, z), direction 0..15, shape code, pose overrides or None)."""

B, X, W, P = "transport-belt", "express-transport-belt", "stone-wall", "pipe"
FULL_BELT_RUN = [(B, (0, 2), 4, 0, None), (B, (1, 2), 4, 0, None), (B, (2, 2), 0, 1, None), (B, (2, 1), 0, 0, None), (B, (2, 0), 0, 0, None)]


def one(name):
    return [(name, (0, 0), 0, 0, None)]


# (label, footprint of the group, placements), in the brief's order
LINEUP = [
    ("transport belt, straight and curve", (3, 3), FULL_BELT_RUN),
    ("express belt", (3, 1), [(X, (i, 0), 4, 0, None) for i in range(3)]),
    ("inserter", (1, 1), one("inserter")),
    ("fast inserter", (1, 1), one("fast-inserter")),
    ("assembling machine 1", (3, 3), one("assembling-machine-1")),
    ("assembling machine 2", (3, 3), one("assembling-machine-2")),
    ("assembling machine 3", (3, 3), one("assembling-machine-3")),
    ("stone furnace", (2, 2), one("stone-furnace")),
    ("electric furnace", (3, 3), one("electric-furnace")),
    ("electric mining drill", (3, 3), one("electric-mining-drill")),
    ("lab", (3, 3), one("lab")),
    ("chemical plant", (3, 3), one("chemical-plant")),
    ("small pole", (1, 1), one("small-electric-pole")),
    ("substation", (2, 2), one("substation")),
    ("steel chest", (1, 1), one("steel-chest")),
    ("wall: end, straight, corner", (3, 3), [(W, (0, 2), 0, 2, None), (W, (1, 2), 0, 10, None), (W, (2, 2), 0, 9, None), (W, (2, 1), 0, 5, None), (W, (2, 0), 0, 4, None)]),
    ("pipe: straight and corner", (3, 3), [(P, (0, 2), 0, 10, None), (P, (1, 2), 0, 10, None), (P, (2, 2), 0, 9, None), (P, (2, 1), 0, 5, None), (P, (2, 0), 0, 5, None)]),
    ("storage tank", (3, 3), one("storage-tank")),
    ("beacon", (3, 3), one("beacon")),
]
ROWS = (7, 7, 5)                                # how LINEUP breaks into rows

TIERS = [
    ("belt | express belt", [LINEUP[0][:2] + ([(B, (i, 0), 4, 0, None) for i in range(3)],), LINEUP[1]]),
    ("inserter | fast inserter", [LINEUP[2], LINEUP[3]]),
    ("assembling machine 1 | 2 | 3", LINEUP[4:7]),
    ("stone furnace | electric furnace", [LINEUP[7], LINEUP[8]]),
]
TIERS[0][1][0] = ("transport belt", (3, 1), TIERS[0][1][0][2])

# ---- the small factory --------------------------------------------------------
SCENE = (28, 21)            # ground, tiles
WATER = lambda x, z: z >= 18 + (x > 7) + (x > 9) and x < 11             # noqa: E731
ORE = lambda x, z: 1 <= x <= 5 and 11 <= z <= 16 and (x, z) not in ((1, 11), (5, 16), (1, 16))      # noqa: E731
STONE = lambda x, z: 20 <= x <= 27 and 0 <= z <= 12                     # noqa: E731
DIRT = lambda x, z: (0 <= z - 6 <= 0 and x < 2) or (x, z) in ((19, 13), (18, 17), (19, 17), (20, 18), (11, 18), (12, 17)) or (12 <= x <= 16 and 8 <= z <= 9)    # noqa: E731
CUBES = [("stone", (24, 14), 0), ("stone", (25, 14), 0), ("stone", (24, 14), 1), ("dirt", (23, 15), 0), ("dirt", (0, 8), 0), ("stone", (0, 9), 0)]


def factory():
    s = []

    def put(n, x, z, d=0, sh=0, **pose):
        s.append((n, (x, z), d, sh, pose or None))
    put("electric-mining-drill", 2, 12)                 # ore north on to the ore belt
    for x in range(2, 13):
        put(B, x, 11, 4)
    for i, x in enumerate((4, 7, 10)):                  # ore belt -> furnaces -> plate belt
        put("inserter", x, 10, 8, arm_rot=(0, .5, .2)[i])
        put("stone-furnace", x, 8)
        put("inserter", x, 7, 8, arm_rot=(.5, .1, .4)[i])
    put("inserter", 7, 12, 0, arm_rot=.3)               # and one electric furnace
    put("electric-furnace", 6, 13)
    for x in range(1, 18):                              # plate belt, east then north
        put(B, x, 6, 4)
    put(B, 18, 6, 0, 1)
    for z in range(6):
        put(B, 18, z)
    for i, x in enumerate((4, 8, 12)):                  # assemblers, one of each tier
        put("fast-inserter" if i == 2 else "inserter", x + 1, 5, 8, arm_rot=(.1, .5, .35)[i])
        put("assembling-machine-%d" % (i + 1), x, 2)
    put("fast-inserter", 15, 3, 12, arm_rot=.4)
    put("steel-chest", 16, 3)
    for z in range(13):                                 # express belt feeding the labs
        put(X, 19, z)
    put("fast-inserter", 20, 6, 12, arm_rot=.15), put("fast-inserter", 20, 10, 12, arm_rot=.5)
    for x, z in ((21, 5), (21, 9), (24, 5), (24, 9)):
        put("lab", x, z)
    put("beacon", 21, 1), put("substation", 25, 2)
    put("storage-tank", 10, 13)                         # tank -> pipe -> chemical plant
    for x in (13, 14, 15):
        put(P, x, 15, 0, 10)
    put(P, 16, 15, 0, 9)
    put("chemical-plant", 16, 12)
    for x, z in ((6, 9), (12, 9), (2, 1), (11, 4), (15, 11)):
        put("small-electric-pole", x, z)
    put(W, 14, 18, 0, 2)                                # wall: end, run, corner, run, end
    for x in range(15, 26):
        put(W, x, 18, 0, 10)
    put(W, 26, 18, 0, 9)
    for z in range(14, 18):
        put(W, 26, z, 0, 5)
    put(W, 26, 13, 0, 4)
    return s


# On the plate belt at its west end, eyes 1.6 blocks up, looking east along it.
EYE = dict(pos=(1.0 * 16, 1.6 * 16, 6.5 * 16), yaw=90, pitch=-7, fov=70)

# ---- the scale field ----------------------------------------------------------
CELL, REPEAT = (80, 26), (2, 6)                 # 160 by 156 tiles
ROW_A = (("assembling-machine-2", "lab"), ("electric-furnace", "chemical-plant"))
ROW_B = (("assembling-machine-3", "electric-mining-drill"), ("stone-furnace", "assembling-machine-1"))


def field_cell():
    """Two production lines, each 13 tiles deep: machines, inserters, two input
    belts, inserters, machines, inserters, one output belt, inserters. Twelve
    machines to a block, a service avenue of 4 tiles between blocks. One cell
    holds all eight machine types, 96 machines and 464 belts."""
    s = []

    def put(n, x, z, d=0, sh=0, **pose):
        s.append((n, (x, z), d, sh, pose or None))
    for line in (0, 1):
        z0 = line * 13
        fast = line == 1
        for x in range(80):
            put(B, x, z0 + 4, 4), put(X if fast else B, x, z0 + 5, 4)
        for block in (0, 1):
            x0 = block * 40
            for row, zm in ((ROW_A[line][block], z0), (ROW_B[line][block], z0 + 7)):
                for i in range(12):
                    small = row == "stone-furnace"
                    put(row, x0 + i * 3, zm + (1 if small and zm == z0 else 0), 0 if zm == z0 else 8)
            for i in range(12):
                x = x0 + i * 3 + 1
                ins = "fast-inserter" if fast else "inserter"
                put(ins, x, z0 + 3, 8, arm_rot=i % 4 / 6), put(ins, x, z0 + 6, 0, arm_rot=(i + 2) % 4 / 6)
                put("inserter", x, z0 + 10, 0, arm_rot=(i + 1) % 4 / 6), put("inserter", x, z0 + 12, 0, arm_rot=i % 3 / 5)
                if i % 3 == 0:
                    put("small-electric-pole", x + 1, z0 + 3), put("small-electric-pole", x + 1, z0 + 10)
            for x in range(x0, x0 + 36):
                put(B, x, z0 + 11, 12)
            put("substation", x0 + 37, z0 + 1), put("steel-chest", x0 + 36, z0 + 11)
            put("storage-tank" if (line + block) % 2 else "beacon", x0 + 36, z0 + 7)
            for z in range(6, 13):
                put(P, x0 + 39, z0 + z, 0, 5)
    return s
