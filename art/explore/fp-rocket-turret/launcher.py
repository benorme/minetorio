"""Rocket turret: a ship's box launcher on a pedestal. Twelve launch tubes bound
into one tilted box, carried on an A-frame yoke that turns right round. The pedestal
stands on four sloping outriggers and jacks; on every side a loading trough holds
the next rocket, so the base has no front."""
import painters
from kit import Model, anim
from kit.paint import Paint, at
from painters import (NOTHING, T, add, bolts, box, brushed, chequer, door, fill, frame, h01, hazard, hseam, light, louvre, pocket, recess,
                      shade, slots, text, vseam)
from shapes import FACES, boom, cone, hcyl, lug, round_cap, vcyl

painters.PAINT.add("drab")
painters.ERA["rocket-turret"] = painters.LATE

C = (48, 48)
D = fill("drab", -.2)
G = fill("graphite", 1.1)
DK = fill("char", -.2)
FLAT = ("north", "south", "east", "west")
P = (48, 63, 52)                                  # the trunnion
TILT = 28
TX, TY = (30, 42, 54, 66), (56, 68, 80)           # the tubes, in the launcher's own level frame


# ---- the base ----------------------------------------------------------------------
def turned(side):
    """A box placed on the south side, carried round to `side`; faces are named out, in, left, right, up."""
    def fn(b, lo, hi, paint, only=("up", "out", "in", "left", "right"), **over):
        (u0, y0, v0), (u1, y1, v1) = lo, hi
        l, h, names = {"south": ((u0, v0), (u1, v1), dict(out="south", left="west", right="east", **{"in": "north"})),
                       "north": ((96 - u1, 96 - v1), (96 - u0, 96 - v0), dict(out="north", left="east", right="west", **{"in": "south"})),
                       "east": ((v0, 96 - u1), (v1, 96 - u0), dict(out="east", left="south", right="north", **{"in": "west"})),
                       "west": ((96 - v1, u0), (96 - v0, u1), dict(out="west", left="north", right="south", **{"in": "east"}))}[side]
        names["up"] = "up"
        return b.box((l[0], y0, l[1]), (h[0], y1, h[1]), paint, only=tuple(names[o] for o in only), **{names[k]: v for k, v in over.items()})
    return fn


def skin(k):
    """A rocket along its length, k px from the tail: olive motor, pale warhead, one yellow band."""
    return ("drab", .9) if k < 11 else ("safety", 0) if k < 13 else ("white", -.7)


TROUGH = ("up", "out", "left", "right")


def loader(b, side):
    """A trough at the foot of the pedestal: the next rocket lies on rollers before a shuttered port."""
    q = turned(side)
    face = D + shade(0, 0, 40, 1, .5) + text("LOAD", 13, 3) + pocket(3, -11, y=5, h=3, w=8)
    rollers = G + Paint(lambda f: [add(f, x, y, -1.6 if (x if f.w > f.h else y) % 4 == 3 else .7 if (x if f.w > f.h else y) % 4 == 0 else 0) for y in range(f.h) for x in range(f.w)] and None)
    q(b, (28, 2, 77), (68, 12, 94), D, out=face, up=rollers, only=TROUGH)
    for u in (28, 65):
        q(b, (u, 12, 77), (u + 3, 21, 94), D + bolts(y=1, pitch=5) + hseam(4), up=fill("drab", .8), only=TROUGH)
    port = D + frame("drab", .5, 2) + Paint(lambda f: [f.rect(2, 4 + j, f.w - 4, 1, T("graphite", (1.6, .4, -1)[j % 3])) for j in range(f.h - 4)] and None) + light(None, 2, 20, 1, "cold", 5)
    q(b, (32, 12, 71), (64, 26, 77), D, out=port, up=fill("drab", .6) + bolts(y=1, pitch=6), only=TROUGH)
    ax, end = ("x", (15, 86)) if side == "south" else ("x", (15, 10)) if side == "north" else ("z", (15, 86)) if side == "east" else ("z", (15, 10))
    nose = fill("white", -1.3)
    rev = side in ("north", "east")               # tail to the left as you face it
    a0 = 34
    L = 21
    s0, s1 = (96 - a0 - L, 96 - a0) if rev else (a0, a0 + L)
    n = len(b.boxes)
    hcyl(b, ax, end, 4, s0, s1, (lambda k: skin(L - 1 - k)) if rev else skin, (nose, None) if rev else (None, nose), under=False)
    b.boxes[n:] = [x for x in b.boxes[n:] if not getattr(x, "raw", False)]     # four px across closes without its dark core
    q(b, (55, 12, 83), (59, 18, 89), fill("white", -.9), only=("up", "out", "in", "right"))      # the nose
    q(b, (59, 13, 84), (63, 17, 88), fill("char", .9), only=("up", "out", "in", "right"))
    q(b, (33, 14, 80), (39, 16, 92), fill("drab", .4), only=("up", "out", "in", "left"))       # fins
    q(b, (33, 12, 85), (39, 21, 87), fill("drab", .7), only=("up", "out", "in", "left"))


def base(b):
    arm = G + shade(0, 0, 1, 80, .7) + shade(-1, 0, 1, 80, .7)
    flank = G + shade(0, 0, 1, 80, .8) + shade(-1, 0, 1, 80, -.8) + bolts(x=2, pitch=7) + bolts(x=-3, pitch=7)
    for sx in (-1, 1):
        for sz in (-1, 1):
            boom(b, (48 + 14 * sx, 22, 48 + 14 * sz), (48 + 38 * sx, 11, 48 + 38 * sz), 11, 9, arm, flank)
            x, z = 48 + 38 * sx, 48 + 38 * sz
            b.box((x - 8, 0, z - 8), (x + 8, 3, z + 8), G, up=fill("graphite", 1.7) + bolts(y=1, pitch=12) + bolts(y=-3, pitch=12), only=FACES)
            b.box((x - 3, 3, z - 3), (x + 3, 7, z + 3), brushed(-.6), only=FLAT)
            b.box((x - 6, 7, z - 6), (x + 6, 19, z + 6), D + hseam(3) + shade(0, -1, 12, 1, -.8) + bolts(y=1, pitch=8) + louvre(3, 6, 6, 3), up=fill("drab", .6) + box(None, None, 6, 6, "graphite", .4) + box(None, None, 4, 4, "stainless", -.4), only=FACES)
    cone(b, C, 25, 25, 3, 20, D + hseam(3) + bolts(y=1, pitch=5), n=8)
    cone(b, C, 25, 18.6, 20, 26, D + shade(0, 0, 40, 1, .5) + bolts(y=2, pitch=5), n=8)
    cone(b, C, 19, 19, 26, 30, fill("stainless", -.7) + slots((.8, -1.8), "v"), n=8)
    for s in FLAT:
        loader(b, s)


# ---- what turns ---------------------------------------------------------------------
def deck(t):
    side = D + shade(0, 0, 80, 1, .6) + hseam(-2) + bolts(y=1, pitch=6)
    t.box((13, 30, 26), (83, 36, 72), D, side=side, up=fill("graphite", 1.3) + chequer() + frame("drab", .4, 3), down=fill("graphite", -.5))
    # blast apron: a scorched lip that turns the exhaust up, off the troughs below
    from shapes import sheet
    import math
    a = math.radians(58)
    burnt = fill("steel", -1) + Paint(lambda f: [add(f, x, y, -1.9 * h01(x // 2, y // 5, 6) * (1 - .4 * y / f.h)) for y in range(f.h) for x in range(f.w)] and None)
    sheet(t, (48, 36, 78), (1, 0, 0), (0, math.cos(a), math.sin(a)), 56, 16, D + vseam(13, 27, 41) + shade(0, 0, 80, 1, .6), burnt + shade(0, 0, 80, 1, 1.5))
    def wing(west):                                # side cheeks of the scoop, cut along the apron
        return burnt + Paint(lambda f: [f.set(x, y, None) for y in range(f.h) for x in range(f.w) if 41 - y < 32.4 + .62 * (x if west else f.w - 1 - x)] and None)
    for x in (20, 75):
        t.box((x, 31, 72), (x + 1, 41, 86), None, west=wing(True), east=wing(False), solid=False)
    # yoke: an A-frame each side up to the trunnion
    leg = D + shade(0, 0, 1, 80, .6) + shade(-1, 0, 1, 80, -.7) + bolts(x=2, pitch=8) + bolts(x=-3, pitch=8)
    for x in (18, 78):
        for z in (34, 68):
            boom(t, (x, 65, 52 + (z - 51) * .12), (x, 34, z), 8, 9, leg, leg)
        hcyl(t, "x", (63, 52), 10, x - 5, x + 4, lambda k: ("drab", .5 if k in (0, 8) else -.2), (cap(), None) if x < 48 else (None, cap()), n=8)
    # drive cabinet under the box
    t.box((34, 36, 29), (62, 47, 43), G, north=G + frame("graphite", 1.8, 1) + box(3, 3, 9, 5, "cold", 1) + light(4, 4, 7, 1, "cold", 5) + light(4, 6, 4, 1, "cold", 4) + louvre(15, 3, 10, 6), only=("up", "north", "east", "west"))
    # elevating rams
    for x in (28, 68):
        boom(t, (x, 50, 34), (x, 35, 42), 6, 6, fill("drab", -.2) + shade(0, 0, 80, 2, 1))
        boom(t, (x, 61, 28), (x, 49, 34), 3, 3, brushed(1))
    # sighting head
    t.box((82, 68, 47), (86, 74, 53), G, only=("north", "south", "east"))
    t.box((79, 74, 43), (89, 84, 56), D, up=fill("drab", .7) + bolts(y=1, pitch=7), north=fill("ink", 0) + frame("drab", .6, 1) + box(2, 2, 4, 5, "glass", 1) + box(3, 3, 1, 2, "glass", 4) + light(-3, 3, 1, 2, "cold", 5),
          east=D + louvre(4, 3, 6, 4, 2))


def cap():
    return D + Paint(lambda f: [f.set(x, y, T("char", .3 if (x + y) % 2 else -.4)) for y in range(f.h) for x in range(f.w) if (x + .5 - f.w / 2) ** 2 + (y + .5 - f.h / 2) ** 2 < 22] and None) + box(None, None, 3, 3, "stainless", .6)


NOSE = ("north", "up", "down", "east", "west")


def mouth(f):
    """A tube end-on: lit lip, black bore, the shoulder of the rocket inside."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = max(abs(x + .5 - c), abs(y + .5 - c), (abs(x + .5 - c) + abs(y + .5 - c)) * .7072)
            f.set(x, y, T("char", 1.6) if r > c - 1.1 else T("ink", 0) if r > c - 2.1 else T("white", -.4 if y < c else -1.5))


def tail(f):
    """The blast end: twelve nozzles in a scorched plate."""
    fill("steel", -1.2)(f)
    for cx in (7, 19, 31, 43):
        for cy in (7, 19, 31):
            for y in range(-6, 6):
                for x in range(-6, 6):
                    r = max(abs(x + .5), abs(y + .5), (abs(x + .5) + abs(y + .5)) * .7072)
                    if r < 5:
                        f.set(cx + x, cy + y, T("steel", .4 - .8 * (y > 0)) if r > 4 else T("ink", 1 if r > 2.8 else 0) if r > 2 else T("char", -.6))
                    elif r < 6.4:
                        add(f, cx + x, cy + y, -1.2 * h01(cx + x, cy + y, 4))


def launcher(m):
    p = m.part("launcher", parent="turret", anim=anim("swing", P, (1, 0, 0), "aim", scale=0, offset=TILT))
    # twelve tubes, seen between the front frame and the armoured casing
    p.box((28, 54, 22), (68, 82, 38), fill("ink", 0), only=("up", "down", "east", "west"), solid=False)
    ring = lambda k: ("char", 1.2 if k in (1, 2) else 1.6 if k == 0 else 2.2 if k == 16 else .7)      # noqa: E731
    for y in TY:
        for x in TX:
            hcyl(p, "z", (y, x), 5, 13, 38, ring, (None, None), n=8)
            q = p.box((x - 5, y - 5, 13), (x + 5, y + 5, 14), None, north=round_cap(Paint(mouth), 5, 8), solid=False)
            q.facet = "lrtb"
            p.box((x - 2, y - 2, 9), (x + 2, y + 2, 13), fill("white", -.3), up=fill("white", .3), down=fill("white", -1.6), north=fill("white", .4), only=NOSE, solid=False)
            p.box((x - 1, y - 1, 7), (x + 1, y + 1, 9), fill("white", -.6), up=fill("white", .3), down=fill("white", -1.8), north=fill("white", -1), only=NOSE, solid=False)
    fr = D + bolts(y=1, pitch=6)
    p.box((23, 49, 17), (73, 87, 22), D, side=D + shade(0, 0, 1, 80, .4), up=D + hseam(1), north=D, south=D)
    # the casing
    side = D + frame("drab", .3, 1) + hseam(13) + bolts(y=2, pitch=6) + bolts(y=-3, pitch=6)
    warn = Paint(lambda f: hazard(0, 0, f.w, 4)(f))
    p.box((22, 48, 38), (74, 88, 78), D, east=side + hazard(0, 0, 4, 40) + text("12", 6, 5) + text("4.2T", 17, 5) + at(6, 17, 9, 7, Paint(state)) + louvre(6, 27, 9, 9) + vseam(16, y0=14),
          west=side + hazard(-1, 0, 4, 40) + text("12", 3, 5) + text("4.2T", 18, 5) + at(25, 17, 9, 7, Paint(state)) + louvre(25, 27, 9, 9) + vseam(23, y0=14),
          up=fill("drab", -.1) + frame("drab", .3, 1) + vseam(25, y1=17) + hseam(16) + text("NO STEP", 12, 24) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6) + hazard(0, -1, 52, 4) + door(7, 4, 13, 10) + door(32, 4, 13, 10),
          north=fill("char", -1), south=Paint(lambda f: (fill("drab", .2)(f), _inlay(f, 50, 38, tail)) and None), down=G + vseam(12, 38))
    for x in (26, 68):                                                     # lifting eyes
        for z in (42, 70):
            lug(p, x, 88, z, "z", "char", .9, 6)
    p.box((36, 44, 26), (60, 48, 64), DK, down=fill("char", 1) + vseam(6, 16) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6), only=("down", "east", "west", "north"))      # cradle beam


def _inlay(f, w, h, paint):
    g = painters.Face(w, h, pal=f.pal)
    paint(g)
    for j, row in enumerate(g.px):
        f.px[(f.h - h) // 2 + j][(f.w - w) // 2:(f.w - w) // 2 + w] = row


def state(f):
    """One lamp for each tube: loaded or empty."""
    fill("graphite", 0)(f)
    for k in range(12):
        f.set(1 + 2 * (k % 4), 1 + 2 * (k // 4), ("go", 0, 1) if k != 9 else ("amber", 0, 1))


def rocket_turret():
    m = Model("rocket-turret", (3, 3), "none", res=32, contact=0, pose={"aim": .2, "work": 0})
    base(m.part("body"))
    t = m.part("turret", anim=anim("swing", (48, 0, 48), (0, -1, 0), "aim", scale=360))
    deck(t)
    launcher(m)
    return m


def models():
    return [rocket_turret()]
