"""Chemical plant, substation, storage tank and beacon."""
from kit import Model, anim
import painters as P
from painters import B, E, L, S, OCT, feature, put, rnd


def stub(p, side, at, length=4):
    """A flanged copper pipe stub at a port, to meet the pipe network (tube y3 to y9)."""
    fl = P.IRON_PLAIN
    if side == "north":
        put(p, (at - 3, 3, 0), (at + 3, 9, length), P.copper("z", 99), skip=("down", "north"))
        put(p, (at - 4, 2, 0), (at + 4, 10, 2), fl, skip=("down",))
    elif side == "south":
        put(p, (at - 3, 3, 48 - length), (at + 3, 9, 48), P.copper("z", 99), skip=("down", "south"))
        put(p, (at - 4, 2, 46), (at + 4, 10, 48), fl, skip=("down",))
    elif side == "west":
        put(p, (0, 3, at - 3), (length, 9, at + 3), P.copper("x", 99), skip=("down", "west"))
        put(p, (0, 2, at - 4), (2, 10, at + 4), fl, skip=("down",))
    else:
        put(p, (48 - length, 3, at - 3), (48, 9, at + 3), P.copper("x", 99), skip=("down", "east"))
        put(p, (46, 2, at - 4), (48, 10, at + 4), fl, skip=("down",))


def _hatch(f, c):
    """A bolted manhole on a vessel's widest south face."""
    if c.d == "south" and f.w >= 8:
        x, y = f.w // 2 - 3, f.h - 14
        P.skin(P.patch(x, y, 6, 6, "iron", S)).fn(f, c)
        f.rect(x + 1, y + 1, 4, 4, ("iron", B))
        f.rect(x + 2, y + 2, 2, 2, ("glass", S))
        f.set(x + 2, y + 2, ("glass", L))


# ---- chemical plant: reactor and column on a bunded pad ---------------------------------------
def chemical_plant():
    m = Model("chemical-plant", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    put(b, (1, 0, 1), (47, 4, 47), P.PAD)
    for lo, hi in (((1, 4, 1), (47, 7, 3)), ((1, 4, 45), (47, 7, 47)), ((1, 4, 3), (3, 7, 45)), ((45, 4, 3), (47, 7, 45))):
        put(b, lo, hi, P.PAD)                           # bund: a poured kerb to hold a spill
    skirt = P.material("iron", lr=False, base=S)
    vessel = P.VERD + P.bands((14, 22), "iron") + feature(2, _hatch)
    rnd(b, (4, 4, 18), (30, 8, 44), [(7, 0), (4, 1), (2, 2), (0, 7)], skirt)      # reactor skirt
    rnd(b, (5, 8, 19), (29, 32, 43), OCT[24], vessel)   # reactor
    rnd(b, (9, 32, 23), (25, 34, 39), OCT[16], P.VERD)  # its dished head
    put(b, (14, 34, 28), (20, 40, 34), P.IRON_PLAIN + P.rows((37,), "iron", E))   # agitator motor
    column = P.VERD + P.bands((14, 22, 30, 38), "iron")
    rnd(b, (33, 4, 5), (45, 8, 17), OCT[12], skirt)     # column skirt
    rnd(b, (33, 8, 5), (45, 46, 17), OCT[12], column)   # column
    rnd(b, (35, 46, 7), (43, 48, 15), OCT[8], P.COPPER_ROUND)
    put(b, (38, 48, 10), (40, 50, 12), P.glow("pilot", 1))            # obstruction light
    put(b, (38, 8, 17), (40, 46, 18), P.rungs("iron", 3), only=("south", "east", "west"))            # ladder up the column
    cab = P.IRON + P.louvre(2, 3, 6, 6) + P.rank(2, -3, 3)
    put(b, (30, 4, 30), (44, 18, 44), P.IRON, south=cab, east=P.IRON + P.door(None, None, 8, 10), up=P.IRON_PLAIN + P.lamp(2, 2))   # pump cabinet
    put(b, (32, 18, 36), (42, 21, 40), P.copper("x", 5))              # pump manifold on the cabinet
    put(b, (36, 21, 37), (38, 23, 39), P.RED)                         # a valve wheel: red on what is turned
    tube_x, tube_z = P.copper("x", 6), P.copper("z", 6)
    put(b, (24, 36, 9), (34, 40, 13), tube_x)           # pipe bridge: from the column, west
    put(b, (20, 36, 9), (24, 40, 25), tube_z)           # then south
    put(b, (20, 32, 21), (24, 36, 25), P.COPPER_ROUND)  # and down into the reactor head
    put(b, (32, 35, 8), (34, 41, 14), P.IRON_PLAIN)     # flange at the column
    for side, at in (("north", 8), ("north", 40), ("south", 8), ("south", 40)):
        stub(b, side, at)
    c = m.part("coupling", anim=anim("spin", (17, 0, 31), (0, 1, 0), "work", scale=150))
    put(c, (13, 40, 30), (21, 42, 32), P.COPPER_PLAIN, skip=("down",))
    put(c, (16, 40, 27), (18, 42, 35), P.COPPER_PLAIN, skip=("down",))
    return m


# ---- substation: a pad transformer ----------------------------------------------------------
def substation():
    m = Model("substation", (2, 2), "none")
    m.attach = {"wire": [16, 46, 16]}
    b = m.part("body")
    put(b, (1, 0, 1), (31, 4, 31), P.PAD)
    front = P.IRON + P.door(4, 4, 9, 14) + P.louvre(5, 6, 5, 5) + P.rank(2, -3, 3) + P.lamp(-4, -4)
    put(b, (6, 4, 8), (26, 24, 24), P.IRON, south=front, north=P.IRON + P.door(None, 4, 12, 14))    # tank
    put(b, (2, 8, 9), (6, 22, 23), P.fins())            # radiator banks
    put(b, (26, 8, 9), (30, 22, 23), P.fins())
    put(b, (5, 24, 7), (27, 26, 25), P.IRON_PLAIN)      # lid
    for x in (7, 23):
        put(b, (x, 26, 9), (x + 2, 28, 11), P.flat("iron", S))        # lifting lugs
        put(b, (x, 26, 21), (x + 2, 28, 23), P.flat("iron", S))
    ins = P.insulator()
    for k in range(9):                                  # one ribbed insulator column
        y, w = 26 + 2 * k, (4 if k % 2 == 0 else 3)
        put(b, (16 - w, y, 16 - w), (16 + w, y + 2, 16 + w), ins, up=P.flat("ceramic", L if k % 2 == 0 else S))
    put(b, (5, 44, 15), (27, 46, 17), P.copper("x", 99, lr=True))     # four-way cross-arm
    put(b, (15, 44, 5), (17, 46, 27), P.copper("z", 99, lr=True))
    return m


# ---- storage tank: a riveted drum --------------------------------------------------------------
def _strakes(f, c):
    """Two strakes of plate: a riveted lap at y20, staggered butt joints on the wide faces."""
    if not c.side:
        return
    for j in range(f.h):
        v = c.gv(j)
        if v == 20:
            f.rect(0, j, f.w, 1, ("iron", E))
        elif v in (19, 22):
            for i in range(f.w):
                if c.gu(i) % 2 == 0:
                    f.set(i, j, ("iron", L))
        elif f.w >= 8:
            for i in range(1, f.w - 1):
                if (c.gu(i) + (6 if v > 20 else 0)) % 12 == 0:
                    f.set(i, j, ("iron", S))


def _seamed(f, c):
    """A standing-seam copper roof: seams run north-south every 6 px."""
    f.rect(0, 0, f.w, f.h, ("copper", B))
    if P.LEVEL >= 2 and c.d == "up":
        for i in range(f.w):
            if c.gu(i) % 8 == 0:
                f.rect(i, 0, 1, f.h, ("copper", S))
    elif P.LEVEL >= 2:
        f.rect(0, 0, f.w, 1, ("copper", L))
        f.rect(0, f.h - 1, f.w, 1, ("copper", S))


def storage_tank():
    m = Model("storage-tank", (3, 3), "none", pose={"progress": .5})
    b = m.part("body")
    put(b, (1, 0, 1), (47, 4, 47), P.PAD)
    rnd(b, (4, 4, 4), (44, 36, 44), OCT[40], P.IRON_ROUND + feature(2, _strakes))                   # shell
    roof = P.Skin(_seamed)
    rnd(b, (6, 36, 6), (42, 38, 42), OCT[36], roof)     # copper roof, stepping in twice
    rnd(b, (10, 38, 10), (38, 40, 38), OCT[28], roof)
    put(b, (20, 40, 20), (28, 44, 28), P.IRON_PLAIN, up=P.COPPER_PLAIN)              # vent cap
    put(b, (44, 4, 22), (46, 36, 26), P.rungs("iron", 3), only=("east", "north", "south", "up"))   # ladder, east
    gauge = P.flat("glass", E) + feature(2, lambda f, c: f.rect(0, 0, f.w, f.h, ("glass", B)) if c.d == "south" else None)
    put(b, (23, 8, 44), (25, 34, 45), gauge, only=("south", "east", "west", "up"))   # level gauge, south
    stub(b, "north", 8, 10), stub(b, "east", 40, 10), stub(b, "south", 40, 10), stub(b, "west", 8, 10)
    fl = m.part("float", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=20))
    put(fl, (22, 10, 45), (26, 12, 46), P.RED, skip=("north",))       # the float: red on what moves
    return m


# ---- beacon: a relay mast ------------------------------------------------------------------------
def beacon():
    m = Model("beacon", (3, 3), "none", pose={"work": .25})
    b = m.part("body")
    put(b, (1, 0, 1), (47, 4, 47), P.PAD)
    deck = P.ALLOY_PLAIN + P.ring(24, 24, 8, 9, ("ice", 1), 1, True, True)
    put(b, (4, 4, 4), (44, 12, 44), P.ALLOY, up=deck)   # base, an ice ring inlaid round the mast foot
    cab = P.ALLOY_PLAIN + feature(2, lambda f, c: P.rim(f, "alloy", S, S, E, E) if c.side else None) \
        + feature(2, lambda f, c: f.rect(2, 2, f.w - 4, 1, ("alloy", L)) if c.side else None) + P.patch(-3, -3, 1, 2, "ice", 1, 1, True)
    for x in (4, 34):
        for z in (4, 34):
            put(b, (x, 12, z), (x + 10, 20, z + 10), cab, up=P.ALLOY_PLAIN)       # equipment cabinets at the corners
    foot = P.ALLOY_PLAIN + P.patch(None, 3, 4, 9, "ceramic", S) + feature(2, lambda f, c: [f.rect(f.w // 2 - 2, j, 4, 1, ("alloy", S)) for j in range(4, 12, 2)] if c.side else None)
    put(b, (18, 12, 18), (30, 28, 30), foot, up=P.ALLOY_PLAIN)        # mast foot
    put(b, (21, 28, 21), (27, 50, 27), P.ALLOY_ROUND)   # mast
    c = m.part("crown", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=80))
    put(c, (19, 50, 19), (29, 54, 29), P.ALLOY_PLAIN, skip=("down",))
    slot = P.patch(None, 2, 2, 10, "ice", 1, 1, True)
    panel = P.CERAMIC_PLAIN
    put(c, (18, 44, 10), (30, 58, 12), panel, north=panel + slot, south=P.ALLOY_PLAIN)              # sector panels, lit on the outside
    put(c, (18, 44, 36), (30, 58, 38), panel, south=panel + slot, north=P.ALLOY_PLAIN)
    put(c, (10, 44, 18), (12, 58, 30), panel, west=panel + slot, east=P.ALLOY_PLAIN)
    put(c, (36, 44, 18), (38, 58, 30), panel, east=panel + slot, west=P.ALLOY_PLAIN)
    for lo, hi in (((22, 51, 12), (26, 53, 19)), ((22, 51, 29), (26, 53, 36)), ((12, 51, 22), (19, 53, 26)), ((29, 51, 22), (36, 53, 26))):
        put(c, lo, hi, P.ALLOY_PLAIN)                   # their arms
    put(c, (22, 54, 22), (26, 57, 26), P.glow("ice", 1), skip=("down", "up"))                       # the lamp: a lens under a cap
    put(c, (21, 57, 21), (27, 58, 27), P.ALLOY_PLAIN)
    return m


def models():
    return [chemical_plant(), substation(), storage_tank(), beacon()]
