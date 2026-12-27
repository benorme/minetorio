"""The fixed line-up, factory scene and scale field, the same for every
direction. Coordinates are tiles: x east, z south. A placement is
(name, (x, z), direction 0..15, shape code, pose overrides or None).
A tile is two by two Minecraft blocks."""

B, X, W, P = "transport-belt", "express-transport-belt", "stone-wall", "pipe"
FULL_BELT_RUN = [(B, (0, 2), 4, 0, None), (B, (1, 2), 4, 0, None), (B, (2, 2), 0, 1, None), (B, (2, 1), 0, 0, None), (B, (2, 0), 0, 0, None)]


def one(name):
    return [(name, (0, 0), 0, 0, None)]


# How a hero is posed in the line-up when it is not simply one of itself:
# key: (footprint of the group, placements)
POSED = {
    B: ((3, 3), FULL_BELT_RUN),
    X: ((3, 1), [(X, (i, 0), 4, 0, None) for i in range(3)]),
    W: ((3, 3), [(W, (0, 2), 0, 2, None), (W, (1, 2), 0, 10, None), (W, (2, 2), 0, 9, None), (W, (2, 1), 0, 5, None), (W, (2, 0), 0, 4, None)]),
    P: ((3, 3), [(P, (0, 2), 0, 10, None), (P, (1, 2), 0, 10, None), (P, (2, 2), 0, 9, None), (P, (2, 1), 0, 5, None), (P, (2, 0), 0, 5, None)]),
}
for _n in ("fast-transport-belt", "turbo-transport-belt"):
    POSED[_n] = ((3, 1), [(_n, (i, 0), 4, 0, None) for i in range(3)])
LABELS = {W: "wall: end, straight, corner", P: "pipe: straight and corner", B: "transport belt, straight and curve", X: "express belt"}

# The round-one nineteen, grouped. A direction's heroes.json replaces this.
GROUPS = [
    {"title": "Belts and handling", "models": [B, X, "inserter", "fast-inserter", "steel-chest"]},
    {"title": "Science and chemistry", "models": ["lab", "chemical-plant", "beacon"]},
    {"title": "Assembly", "models": ["assembling-machine-1", "assembling-machine-2", "assembling-machine-3"]},
    {"title": "Smelting and mining", "models": ["stone-furnace", "electric-furnace", "electric-mining-drill"]},
    {"title": "Power, fluids and defence", "models": ["small-electric-pole", "substation", P, "storage-tank", W]},
]

# Families whose steps are shown together, whichever members a direction has.
FAMILIES = [
    ("belts", [B, "fast-transport-belt", X, "turbo-transport-belt"]),
    ("underground belts", ["underground-belt", "fast-underground-belt", "express-underground-belt"]),
    ("splitters", ["splitter", "fast-splitter", "express-splitter"]),
    ("inserters", ["burner-inserter", "inserter", "long-handed-inserter", "fast-inserter", "bulk-inserter", "stack-inserter"]),
    ("chests", ["wooden-chest", "iron-chest", "steel-chest"]),
    ("furnaces", ["stone-furnace", "steel-furnace", "electric-furnace"]),
    ("assembling machines", ["assembling-machine-1", "assembling-machine-2", "assembling-machine-3"]),
    ("mining drills", ["burner-mining-drill", "electric-mining-drill", "big-mining-drill"]),
    ("electric poles", ["small-electric-pole", "medium-electric-pole", "big-electric-pole", "substation"]),
    ("turrets", ["gun-turret", "laser-turret", "flamethrower-turret", "rocket-turret"]),
    ("signals", ["rail-signal", "rail-chain-signal"]),
    ("wagons", ["locomotive", "cargo-wagon", "fluid-wagon"]),
]

# ---- the small factory --------------------------------------------------------
SCENE = (28, 21)            # ground, tiles
WATER = lambda x, z: z >= 18 + (x > 7) + (x > 9) and x < 11             # noqa: E731
ORE = lambda x, z: 1 <= x <= 5 and 11 <= z <= 16 and (x, z) not in ((1, 11), (5, 16), (1, 16))      # noqa: E731
STONE = lambda x, z: 20 <= x <= 27 and 0 <= z <= 12                     # noqa: E731
DIRT = lambda x, z: (0 <= z - 6 <= 0 and x < 2) or (x, z) in ((19, 13), (18, 17), (19, 17), (20, 18), (11, 18), (12, 17)) or (12 <= x <= 16 and 8 <= z <= 9)    # noqa: E731
CUBES = [("stone", (48, 28), 0), ("stone", (49, 28), 0), ("stone", (48, 28), 1), ("dirt", (47, 30), 0), ("dirt", (0, 16), 0), ("stone", (0, 18), 0)]    # in blocks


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


PEOPLE = [(22, 16), (6.4, 5.3), (12.6, 10.2), (26, 7.6)]       # tiles

# On the plate belt at its west end, eyes 1.6 blocks (0.8 tiles) up, looking east along it.
EYE = dict(pos=(1.0 * 16, 1.6 * 8, 6.5 * 16), yaw=90, pitch=-7, fov=70)

# ---- the works: used when a direction has the machines for it ------------------
# Each corner is drawn if its first model exists; other models it lacks are left out.
WORKS = (38, 31)
W_WATER = lambda x, z: x < 1 + (z > 15) * .5 + (z > 17) and 13 <= z <= 20                          # noqa: E731
W_STONE = lambda x, z: (x >= 23 and z <= 13) or 21 <= z < 25                                         # noqa: E731
W_DIRT = lambda x, z: (23.5 <= x < 27.5 and 1.5 <= z < 10.5) or (4 <= x < 10 and 24.5 <= z < 29.5)    # noqa: E731
TRACK_Z = 22                    # the track's north edge; it is two tiles wide and runs the ground's whole length
W_PEOPLE = [(30.2, 20.2), (10.6, 12.5), (28.7, 12.2), (24.5, 26.5), (30.6, 24.6)]
W_CUBES = [("dirt", (42, 34), 0), ("stone", (44, 34), 0), ("stone", (44, 35), 0), ("stone", (44, 34), 1)]


def works(has):
    """`has(name)` says whether the direction has a model."""
    s, corners = [], []

    def corner(title, key, eye, items):
        if has(key):
            corners.append((title, eye))
            s.extend((n, at, d, sh, pose or None) for n, at, d, sh, pose in items if has(n))

    def i(n, x, z, d=0, sh=0, **pose):
        return n, (x, z), d, sh, pose
    # trains head east; the stop and signal stand on the right-hand side
    corner("Rail siding", "locomotive", dict(pos=(32.2, 25.7), yaw=295, pitch=3),
           [i("locomotive", 23, TRACK_Z, 4), i("cargo-wagon", 17, TRACK_Z, 4), i("fluid-wagon" if has("fluid-wagon") else "cargo-wagon", 11, TRACK_Z, 4),
            i("train-stop", 28, TRACK_Z + 2, 4), i("rail-signal", 34, TRACK_Z + 2, 4), i("rail-chain-signal", 8, TRACK_Z + 2, 4),
            i("inserter", 18, 21, 8, arm_rot=.4), i("steel-chest", 18, 20), i("inserter", 20, 21, 8, arm_rot=.1), i("steel-chest", 20, 20)])
    power = [i("offshore-pump", 1, 15, 12)]
    for k, x in enumerate((3, 8)):
        power += [i("boiler", x, 14), i("steam-engine", x, 9), i("steam-engine", x, 4)]
    power += [i(P, 2, 15, 0, 10), i(P, 6, 15, 0, 10), i(P, 7, 15, 0, 10)]
    corner("Power plant", "steam-engine" if has("steam-engine") else "boiler", dict(pos=(12.3, 16.6), yaw=311, pitch=9), power)
    corner("Solar and accumulators", "solar-panel", dict(pos=(10.6, 7.5), yaw=78, pitch=2),
           [i("solar-panel", x, z) for x in (12, 15, 18) for z in (1, 4)] + [i("accumulator", x, z) for x in (12, 14, 16, 18) for z in (8,)]
           + [i("substation", 20, 8), i("medium-electric-pole", 11, 12), i("big-electric-pole", 21, 14)])
    corner("Refinery", "pumpjack" if has("pumpjack") else "oil-refinery", dict(pos=(27.6, 12.6), yaw=8, pitch=9),
           [i("pumpjack", 24, 2), i("pumpjack", 24, 7, 4), i("oil-refinery", 30, 3), i("storage-tank", 30, 9), i("storage-tank", 34, 9),
            i(P, 27, 3, 0, 10), i(P, 28, 3, 0, 12), i(P, 27, 8, 0, 10), i(P, 28, 8, 0, 13), i(P, 28, 9, 0, 3), i(P, 29, 9, 0, 10)]
           + [i(P, 28, z, 0, 5) for z in (4, 5, 6, 7)])
    belts = [i(B, x, z, 4) for z in (18, 19) for x in range(3, 23) if x not in (13, 14, 15, 16, 17) and not (x == 9) and (z == 19 or x > 9)]
    belts += [i("splitter", 9, 18, 4)] + [i("underground-belt", 13, z, 4, 0) for z in (18, 19)] + [i("underground-belt", 17, z, 4, 1) for z in (18, 19)]
    belts += [i("fast-transport-belt" if has("fast-transport-belt") else X, 15, z, 8) for z in range(15, 21)]
    corner("Splitter and underground belts", "splitter" if has("splitter") else "underground-belt", dict(pos=(6.6, 20.6), yaw=70, pitch=-14), belts)
    corner("Roboport", "roboport", dict(pos=(11.6, 29.4), yaw=302, pitch=6), [i("roboport", 5, 25), i("steel-chest", 9, 25), i("steel-chest", 9, 26)])
    corner("Defended corner", "gun-turret" if has("gun-turret") else "laser-turret", dict(pos=(25.8, 26.3), yaw=101, pitch=0),
           [i(W, 14, 29, 0, 2)] + [i(W, x, 29, 0, 10) for x in range(15, 36)] + [i(W, 36, 29, 0, 9)] + [i(W, 36, z, 0, 5) for z in (26, 27, 28)] + [i(W, 36, 25, 0, 4)]
           + [i("gun-turret", 33, 26, 4, aim=.1), i("gun-turret", 28, 27, 8, aim=.0), i("laser-turret", 30, 27, 8, aim=.05), i("radar", 17, 25)])
    return s, corners


WORKS_KEYS = ("locomotive", "cargo-wagon", "train-stop", "rail-signal", "boiler", "steam-engine", "solar-panel", "accumulator", "pumpjack", "oil-refinery",
              "gun-turret", "laser-turret", "radar", "roboport", "splitter", "underground-belt")

# ---- the yard: a mine, smelters, a refinery, the lab and beacon, and a train on rails ----
# Drawn when a direction has a locomotive, a refinery or a big mining drill. Whatever it lacks is left out.
YARD = (34, 22)
Y_TRACK = 16                    # the track's north edge; two tiles wide, the ground's whole length
Y_ORE = lambda x, z: 0 <= x <= 13 and 0 <= z <= 10 and (x, z) not in ((0, 0), (13, 0), (12, 10), (13, 10), (13, 9), (0, 10))    # noqa: E731
Y_STONE = lambda x, z: (x >= 25 and z <= 14) or Y_TRACK - 1 <= z < Y_TRACK + 3                                                  # noqa: E731
Y_PEOPLE = [(17.15, 10.3), (24.6, 5.4), (30.25, 14.5), (20.5, 18.6), (6.4, 11.2)]
YARD_KEYS = ("locomotive", "oil-refinery", "big-mining-drill")
Y_EYES = [("Train on rails", dict(pos=(29.3, 18.95), yaw=297, pitch=7)),
          ("The mine, along the ore belt", dict(pos=(13.95, 6.5), yaw=270, pitch=11)),
          ("Big mining drill", dict(pos=(-4.4, 7.9), yaw=61, pitch=16)),
          ("Smelters", dict(pos=(15.8, 13.8), yaw=29, pitch=8)),
          ("Refinery", dict(pos=(33.9, -1.6), yaw=229, pitch=19)),
          ("Lab and beacon", dict(pos=(30.5, 18.2), yaw=0, pitch=8))]


def yard(has):
    """`has(name)` says whether the direction has a model. A drill's direction is the side its ore leaves by."""
    s = []

    def put(n, x, z, d=0, sh=0, **pose):
        if has(n):
            s.append((n, (x, z), d, sh, pose or None))
    put("big-mining-drill", 1, 1, 8)                    # ore south on to the belt
    for x in (7, 10):
        put("electric-mining-drill", x, 3, 8)
    for x in (1, 4, 7, 10):
        put("electric-mining-drill", x, 7, 0)
    for x in range(1, 24):
        put(B, x, 6, 4)
    for i, x in enumerate((15, 18)):                    # ore belt -> furnaces
        put("inserter", x, 7, 0, arm_rot=(.1, .5)[i])
        put("stone-furnace", x, 8)
    put("inserter", 22, 7, 0, arm_rot=.3)
    put("electric-furnace", 21, 8)
    put("oil-refinery", 26, 1), put("storage-tank", 26, 7), put("storage-tank", 30, 7)
    put("lab", 27, 11), put("beacon", 31, 11)
    for x, z in ((13, 5), (24, 7), (24, 12)):
        put("small-electric-pole", x, z)
    put("locomotive", 22, Y_TRACK, 4), put("cargo-wagon", 16, Y_TRACK, 4), put("cargo-wagon", 10, Y_TRACK, 4)       # heading east
    for i, x in enumerate((17, 19)):
        put("inserter", x, Y_TRACK - 1, 8, arm_rot=(.4, .1)[i])
        put("steel-chest", x, Y_TRACK - 2)
    return s


# ---- at the foot of an assembler --------------------------------------------------
A2 = "assembling-machine-2"
FOOT = [(A2, (0, 0), 0, 0, None), ("assembling-machine-3", (4, 0), 0, 0, None), ("assembling-machine-1", (-4, 0), 0, 0, None),
        ("inserter", (2, 3), 0, 0, {"arm_rot": .8}), ("inserter", (5, 3), 0, 0, {"arm_rot": .1}), ("small-electric-pole", (-1, 1), 0, 0, None)] \
    + [(B, (x, 6), 4, 0, None) for x in range(-12, 14)]
FOOT_PERSON = (.15, 3.05)
FOOT_EYE = dict(pos=(1.0 * 16, 1.6 * 8, 5.0 * 16), yaw=3, pitch=13, fov=80)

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
