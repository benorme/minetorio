"""Belts, inserters, pipe, wall, pole and chest: the pieces laid by the thousand."""
from kit import Model, anim, belt
import painters as P
from painters import B, E, H, L, S, LEVEL, Skin, cyl, feature, lit, put


# ---- belts -------------------------------------------------------------------------
def _deck(tier):
    """Carbon slats every 4 px; tier n carries n chevrons a tile, apex leading."""
    marks = {1: (8,), 2: (4, 12), 3: (2, 7, 12)}[tier]
    base, slat = (B, S) if tier < 3 else (S, E)

    def texel(lat, s):
        a = abs(lat - 6)
        if LEVEL >= 1 and a < 4.5:
            for p in marks:
                if 0 <= (s + a - p) % 16 < 1:
                    return ("mark", 0)
        if LEVEL >= 2 and int(s) % 4 == 0:
            return ("carbon", slat)
        return ("carbon", base)
    return texel


def _rail(tier, along="z"):
    """Rail faces: the tier's structure material, and what marks each block seam."""
    def seam(f, c):
        for j in range(f.h):
            for i in range(f.w):
                z = c.g(along, i, j)
                if z is None:
                    continue
                if tier == 1:           # an iron bracket straddles the seam; copper roller pins on the side
                    if z in (0, 15):
                        f.set(i, j, ("wiron", L if c.d == "up" or j == 0 else B))
                    elif c.side and z in (4, 11) and c.gv(j) in (2, 3):
                        f.set(i, j, ("copper", B if c.gv(j) == 3 else S))
                elif tier == 2 and z == 0:
                    f.set(i, j, ("steel", E))
                elif tier == 3 and z == 0:
                    f.set(i, j, ("alloy", E))

    def studs(f, c):                    # express: an ice stud on the rail top every 8 px
        if tier == 3 and c.d == "up":
            for j in range(f.h):
                for i in range(f.w):
                    if c.g(along, i, j) % 8 in (3, 4):
                        f.set(i, j, lit(("ice", 1)))
    base = {1: P.timber(along, 3), 2: P.STEEL_ROUND, 3: P.ALLOY_ROUND}[tier]
    return base + feature(2, seam) + feature(1, studs)


def conveyor(name, tier):
    m = Model(name, (1, 1), "belt")
    belt.strips(m, _deck(tier), lo=2, hi=14)
    belt.surface(m, y=4, lo=2, hi=14)
    bed = {1: P.WIRON_PLAIN, 2: P.IRON_PLAIN, 3: P.ALLOY_PLAIN}[tier]
    p = m.part("rails", shapes=[0])
    put(p, (0, 0, 0), (2, 6, 16), _rail(tier))
    put(p, (14, 0, 0), (16, 6, 16), _rail(tier))
    put(p, (2, 0, 0), (14, 4, 16), bed, only=("north", "south"))     # closes the open ends of a run

    def bend(m, code):          # the bend's centre is north-west for code 1, north-east for code 2
        p = m.part("rails")
        fl = (lambda a, b: (a, b)) if code == 1 else (lambda a, b: (16 - b, 16 - a))
        x0, x1 = fl(14, 16)
        put(p, (x0, 0, 0), (x1, 6, 16), _rail(tier))                  # outer rail along the far side
        x0, x1 = fl(0, 14)
        put(p, (x0, 0, 14), (x1, 6, 16), _rail(tier, "x"))            # outer rail along the south
        x0, x1 = fl(0, 2)
        put(p, (x0, 0, 0), (x1, 6, 2), bed)                           # post at the inner corner
    m.by_shape((1, 2), bend)
    # The bed plate under the square corner of a bend. Its own part for both codes, so
    # the kit does not take the (cutout) curve surface above it for a solid lid.
    put(m.part("bedplate", shapes=[1, 2]), (0, 0, 0), (16, 3, 16), bed, only=("up",))
    return m


# ---- inserters ---------------------------------------------------------------------
def inserter(name, tier):
    """Slewing loader crane: plate, turret, boom, elbow motor, stick, grab."""
    m = Model(name, (1, 1), "none", pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [8, 5, -8]}}
    fm = "wiron" if tier == 1 else "iron"
    frame = P.WIRON_PLAIN if tier == 1 else P.IRON_PLAIN
    b = m.part("base")
    bolts = feature(2, lambda f, c: [f.set(i, j, (fm, L)) for i in (1, f.w - 2) for j in (1, f.h - 2)] if c.d == "up" else None)
    put(b, (3, 0, 3), (13, 2, 13), frame + bolts)
    cyl(b, (8, 2, 8), 4, 2, P.material(fm, lr=False, base=S))        # slew ring
    a = m.part("arm", anim=anim("swing", (8, 0, 8), (0, -1, 0), "arm_rot", scale=360))
    cyl(a, (8, 4, 8), 4, 5, P.material(fm, lr=False), skip=("down",))                # turret, y4 to y9
    if tier >= 2:
        put(a, (5, 4, 12), (11, 9, 15), frame, skip=("down",))       # counterweight tail
        put(a, (9, 9, 10), (11, 10, 12), P.flat("carbon", E), up=P.lamp(0, 0), skip=("down",))
    put(a, (6, 9, 6), (10, 12, 10), frame, skip=("down",))           # shoulder block
    ram = P.STEEL_ROUND
    if tier == 1:
        put(a, (7, 9, 3), (9, 14, 5), ram, skip=("down", "up"))      # one ram, turret to boom
    else:
        put(a, (5, 9, 3), (6, 14, 5), ram, skip=("down", "up"))      # twin rams
        put(a, (10, 9, 3), (11, 14, 5), ram, skip=("down", "up"))
    arm = P.STEEL_ROUND + feature(2, lambda f, c: f.rect(0, 0, f.w, 1, ("steel", L)) if c.d == "up" else None)
    with a.rotated("x", 56, (8, 10, 8)):                             # boom: rises to the elbow
        put(a, (6, 9, -3), (10, 12, 8), arm)
    drum = P.copper("x", 2) if tier == 1 else P.RED
    cyl(a, (5, 19, 2), 2, 6, drum, axis="x", cap=frame)              # elbow motor: the tier mark from above
    with a.rotated("x", -40, (8, 19, 2)):                            # stick: drops to the hand
        put(a, (7, 18, -11), (9, 20, 2), P.STEEL_ROUND)
    wrist = frame if tier == 1 else P.RED
    put(a, (6, 9, -10), (10, 12, -6), wrist)
    put(a, (6, 6, -9), (7, 9, -7), P.flat("steel", S), skip=("up",))                 # two fingers
    put(a, (9, 6, -9), (10, 9, -7), P.flat("steel", S), skip=("up",))
    return m


# ---- pipe --------------------------------------------------------------------------
def _tube(axis):
    """Copper tube: light along the top, shade along the bottom, a rolled joint mid-tile."""
    def fn(f, c):
        f.rect(0, 0, f.w, f.h, ("copper", B))
        if LEVEL < 2:
            return
        if c.side:
            f.rect(0, 0, f.w, 1, ("copper", L))
            f.rect(0, 1, f.w, 1, ("copper", H))
            f.rect(0, f.h - 1, f.w, 1, ("copper", E))
            f.rect(0, f.h - 2, f.w, 1, ("copper", S))
        else:
            across_u = axis == "z"                  # tube runs along z: u is across it
            n = f.w if across_u else f.h
            for k in range(n):
                t = L if k in (1, 2) else S if k == n - 1 else B
                if across_u:
                    f.rect(k, 0, 1, f.h, ("copper", t))
                else:
                    f.rect(0, k, f.w, 1, ("copper", t))
        for j in range(f.h):                        # one rolled joint in the middle of the tile
            for i in range(f.w):
                if c.g(axis, i, j) == 8:
                    f.set(i, j, ("copper", S))
    return Skin(fn)


def pipe():
    m = Model("pipe", (1, 1), "pipe")
    flange = P.IRON_PLAIN
    put(m.part("saddle"), (5, 0, 6), (11, 3, 10), P.stone(8, 4), skip=("up",))

    def hub(m, code):
        p = m.part("hub")
        if code == 5:
            put(p, (5, 3, 4), (11, 9, 12), _tube("z"), only=("up", "east", "west"))
        elif code == 10:
            put(p, (4, 3, 5), (12, 9, 11), _tube("x"), only=("up", "north", "south"))
        else:                                                         # junction block: bends, tees, ends
            put(p, (4, 2, 4), (12, 10, 12), P.COPPER_PLAIN, skip=("down",))
    m.by_shape(range(16), hub)

    def arm(p, side):
        if side in ("north", "south"):
            z0, z1, zf = (0, 4, (0, 2)) if side == "north" else (12, 16, (14, 16))
            put(p, (5, 3, z0), (11, 9, z1), _tube("z"), only=("up", "east", "west"))
            put(p, (4, 2, zf[0]), (12, 10, zf[1]), flange, skip=("down",))
        else:
            x0, x1, xf = (0, 4, (0, 2)) if side == "west" else (12, 16, (14, 16))
            put(p, (x0, 3, 5), (x1, 9, 11), _tube("x"), only=("up", "north", "south"))
            put(p, (xf[0], 2, 4), (xf[1], 10, 12), flange, skip=("down",))
    m.connect(None, arm)
    return m


# ---- wall --------------------------------------------------------------------------
def wall():
    """One poured section everywhere: a 12-wide foot, an 8-wide stem to y20, a flat top."""
    m = Model("stone-wall", (1, 1), "pipe", contact=0)
    side, top = P.WALL, P.WALL_TOP
    h = m.part("hub")
    put(h, (2, 0, 2), (14, 4, 14), side)
    put(h, (4, 4, 4), (12, 20, 12), side, up=top)

    def arm(p, s):
        foot = {"north": ((2, 0, 0), (14, 4, 2)), "south": ((2, 0, 14), (14, 4, 16)), "west": ((0, 0, 2), (2, 4, 14)), "east": ((14, 0, 2), (16, 4, 14))}[s]
        stem = {"north": ((4, 4, 0), (12, 20, 4)), "south": ((4, 4, 12), (12, 20, 16)), "west": ((0, 4, 4), (4, 20, 12)), "east": ((12, 4, 4), (16, 20, 12))}[s]
        ends = ("north", "south") if s in ("north", "south") else ("west", "east")
        put(p, *foot, side, skip=ends)
        put(p, *stem, side, up=top, skip=ends)
    m.connect(None, arm)
    return m


# ---- small pole ----------------------------------------------------------------------
def pole():
    m = Model("small-electric-pole", (1, 1), "none")
    m.attach = {"wire": [8, 47, 8]}
    p = m.part("pole")
    put(p, (5, 0, 5), (11, 2, 11), P.stone(8, 4))                    # stone collar
    put(p, (6, 2, 6), (10, 44, 10), P.timber("y", 4))
    put(p, (1, 38, 7), (15, 40, 9), P.timber("x", 4))                # crossarm
    put(p, (5, 36, 6), (11, 38, 10), P.WIRON_PLAIN)                  # iron strap under the arm
    P.lantern(p, (12, 34, 7), (14, 38, 9))                           # yard lantern under the arm's east end
    ins = P.insulator()
    cap = P.flat("copper", B)
    for x in (1, 13):
        put(p, (x, 40, 7), (x + 2, 43, 9), ins, up=cap)
    put(p, (7, 44, 7), (9, 47, 9), ins, up=cap)
    return m


# ---- steel chest ---------------------------------------------------------------------
def chest():
    m = Model("steel-chest", (1, 1), "none")
    p = m.part("box")

    def straps(f, c):
        for i in range(f.w):
            for j in range(f.h):
                if c.g("x", i, j) in (4, 5, 10, 11):
                    f.set(i, j, ("iron", S if c.d == "up" else E))
    body = P.STEEL + feature(2, straps)
    for x in (2, 12):
        put(p, (x, 0, 1), (x + 2, 1, 15), P.WIRON_PLAIN)             # skids
    put(p, (1, 1, 1), (15, 9, 15), body)
    put(p, (1, 9, 1), (15, 11, 15), body + feature(2, lambda f, c: f.rect(0, f.h - 1, f.w, 1, ("steel", E)) if c.side else None))
    put(p, (3, 11, 3), (13, 12, 13), body + P.polish(0, 0, 10, 2))   # raised lid panel, scuffed along one edge
    latch = P.flat("wiron", B) + feature(2, lambda f, c: f.set(f.w // 2, f.h // 2, ("wiron", E)))
    put(p, (6, 6, 15), (10, 10, 16), latch, skip=("north",))
    put(p, (6, 6, 0), (10, 10, 1), latch, skip=("south",))
    return m


def models():
    return [conveyor("transport-belt", 1), conveyor("express-transport-belt", 3),
            inserter("inserter", 1), inserter("fast-inserter", 2), pipe(), wall(), pole(), chest()]
