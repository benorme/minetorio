"""Conveyors, handlers and the wall.

Conveyor: black rubber on a riveted channel frame, idler bearings along the web.
Handler: a pedestal grab crane, plate-girder boom between cheek plates.
Wall: one mass of board-marked concrete on a spread footing."""
from kit import Model, anim, belt
from diesel import *            # noqa: F401,F403

LO, HI, TOP = 5, 27, 10


def conveyor(name, tier):
    m = Model(name, (1, 1), "belt", res=32)
    late = tier == 3
    W, pitch = HI - LO, 8 if late else 16

    def texel(lat, s):
        e = min(lat, W - lat)
        if e < 1:
            return T("rubber", -2)
        if (s + e * .6) % pitch < 1.4 and e > 3:
            return T("rubber", 1)                                    # moulded cleat
        if (s + e * .6) % pitch < 2.4 and e > 3:
            return T("rubber", -1)
        return T("rubber", (1 if hash_(int(lat), int(s), 4) % 3 == 0 else 0) if e < 4 else (-1 if hash_(int(lat), int(s) // 6, 8) % 5 == 0 else 0))
    belt.strips(m, texel, LO, HI)
    belt.surface(m, TOP, LO, HI)
    y0, y1 = (0, 13) if late else (4, 12)

    def side(f):
        if late:                                                      # closed aluminium skirt
            f.rect(0, 0, f.w, f.h, T("alu", -1))
            f.rect(0, 0, f.w, 1, T("alu", 1)), f.rect(0, 5, f.w, 1, T("alu", -3)), f.rect(0, 6, f.w, 1, T("alu", 0))
            f.rect(0, f.h - 2, f.w, 2, T("charcoal", -2))
            return
        f.rect(0, 0, f.w, f.h, T("charcoal", -1))
        f.rect(0, 0, f.w, 2, T("charcoal", 1)), f.rect(0, 2, f.w, 1, T("charcoal", -3)), f.rect(0, f.h - 1, f.w, 1, T("charcoal", 1))
        for x in range(4, f.w, 8):
            f.rect(x - 1, 3, 3, 3, T("cast", 1)), f.set(x, 4, T("steel", 1))      # idler bearings
    top = (flat("alu", 0) if late else flat("charcoal", 1))
    mark = Paint(lambda f: [f.rect(1 if f.w < 9 else 0, 16 - 2 * tier + 4 * k, 2, 2, T("ink") if late else T("stencil", 0)) for k in range(tier)] if f.h == 32 and f.w == 4 else None)
    skin_ = Paint(side)

    def under(p, sides, lo, hi):
        p.box(lo, hi, flat("oil", 0), only=sides)
    p = m.part("rails", shapes=[0])
    for x in (1, 27):
        p.box((x, y0, 0), (x + 4, y1, 32), skin_, up=top + mark, only=("up", "east", "west", "north", "south"))
        if not late:
            p.box((x, 0, 14), (x + 4, 4, 18), flat("cast"), only=("north", "south", "east", "west"))
    under(p, ("north", "south"), (5, 2, 0), (27, 8, 32))
    if not late:
        p.box((5, 1, 14), (27, 3, 18), flat("cast"), only=("north", "south"))

    def bend(m, code):
        p = m.part("rails")

        def bx(x0, z0, x1, z1, paint=skin_, ya=y0, yb=y1):
            a, b = (x0, x1) if code == 1 else (32 - x1, 32 - x0)
            p.box((a, ya, z0), (b, yb, z1), paint, up=top)
        for r in ((27, 0, 31, 13), (24, 12, 29, 20), (19, 19, 25, 25), (12, 24, 20, 29), (0, 27, 13, 31), (0, 0, 4, 4)):
            bx(*r)
        if not late:
            bx(25, 14, 28, 18, flat("cast"), 0, 4), bx(14, 25, 18, 28, flat("cast"), 0, 4)
        a, b = (5, 27)
        under(p, ("north",), (a, 2, 0), (b, 8, 2))
        a, b = (0, 2) if code == 1 else (30, 32)
        under(p, ("west" if code == 1 else "east",), (a, 2, 5), (b, 8, 27))
    m.by_shape((1, 2), bend)
    return m


def handler(name, fast=False):
    m = Model(name, (1, 1), "none", res=32, pose={"arm_rot": .12})
    m.attach = {"rest_ext": 1, "hand": {"part": "arm", "pos": [16, 14, -16]}}
    b = m.part("base")
    foot = flat("cast") + Paint(lambda f: [f.rect(x, y, 2, 2, T("steel", 0)) for x in (2, f.w - 4) for y in (2, f.h - 4)] and None)
    b.box((3, 0, 3), (29, 3, 29), flat("cast", -1), up=foot)
    b.box((8, 3, 5), (24, 9, 27), flat("cast"), side=flat("cast") + px(0, 1, "cast", 1, 22, 1))
    b.box((5, 3, 8), (27, 9, 24), flat("cast"), side=flat("cast") + px(0, 1, "cast", 1, 22, 1))
    t = m.part("arm", anim=anim("swing", (16, 0, 16), (0, -1, 0), "arm_rot", scale=360))
    o = flat("orange")
    teeth = Paint(lambda f: [f.set(x, y, T("steel", -2 + 2 * (x % 2))) for y in range(f.h) for x in range(f.w)])
    t.box((6, 9, 6), (26, 11, 26), teeth, up=flat("cast", 0))                                   # slewing ring
    # house over the slew: motor and winch, doubling as counterweight
    if fast:
        h = flat("orange")
        t.box((6, 11, 17), (26, 27, 30), h, south=h + louvres(3, 4, 14, 9, "orange"), east=h + door(2, 2, 9, 12, "orange"), up=flat("orange", 0) + bars(2, 2, -2, 2, 5))
        t.box((8, 27, 19), (24, 29, 28), flat("orange", 0))
        t.box((5, 11, 29), (27, 18, 32), flat("cast", 0))
        t.box((20, 29, 22), (23, 35, 25), flat("rust", 0), up=flat("oil"))
    else:
        t.box((7, 11, 18), (25, 14, 30), flat("cast", 1))
        t.box((9, 14, 20), (23, 24, 28), ribbed("cast", 1, 2, False), up=flat("cast", 1) + panel(3, 2, 8, 4, "cast", 1) + bars(1, 1, -2, 2, 4))   # open motor
        t.box((6, 11, 27), (26, 21, 31), flat("cast", 0), south=flat("cast", 0) + nameplate(None, 3, 10, 4))                                       # counterweight
        t.box((22, 14, 16), (26, 22, 24), flat("cast", 1), east=flat("cast", 1) + disc(None, None, 7, *T("cast", -1)) + disc(None, None, 3, *T("steel", 1)))  # gear case
    cheek = o + px(2, 3, "steel", 0, 3, 3) + px(2, -4, "steel", -1, 1, 1) + px(-3, -4, "steel", -1, 1, 1)
    for x in (9, 20):
        t.box((x, 11, 6), (x + 3, 24, 19), o, side=riveted("orange", 0, 0, 0, 3) + px(0, -2, "orange", -1, 13, 1) + px(6, 0, "orange", 1, 1, 13) + px(7, 0, "orange", -2, 1, 13))
        t.box((x, 24, 8), (x + 3, 33, 16), o, side=cheek)
    pin = polished("steel", 0)
    t.box((8, 28, 11), (24, 30, 13), pin)
    n = 2 if fast else 1

    def web(f):                                                       # plate girder: flanges, web, stiffeners, tier bands
        f.rect(0, 0, f.w, f.h, T("orange", -1))
        f.rect(0, 0, f.w, 1, T("orange", 1)), f.rect(0, 1, f.w, 1, T("orange", 0)), f.rect(0, f.h - 1, f.w, 1, T("orange", 0))
        for x in range(4, f.w, 7):
            f.rect(x, 1, 1, f.h - 2, T("orange", 1))
    band = lambda flipd: Paint(lambda f: [f.rect((f.w - 6 - 4 * k) if flipd else 4 + 4 * k, 0, 2, f.h, T("stencil", 0)) for k in range(n)] and None)   # noqa: E731
    with t.rotated("x", 21, (16, 29, 12)):
        t.box((13, 25, -14), (19, 32, 17), o, west=Paint(web) + band(False), east=Paint(web) + band(True),
              up=o + Paint(lambda f: [f.rect(0, 4 + 4 * k, f.w, 2, T("stencil", 0)) for k in range(n)] and None))
        t.box((15, 32, -11), (17, 34, 9), flat("steel", 0), side=flat("cast", 1) + px(0, 0, "steel", 1, 7, 2))
    if fast:
        for x in (10, 20):
            with t.rotated("x", -27, (16, 13, 7)):
                t.box((x, 13, 6), (x + 2, 32, 8), Paint(lambda f: [f.rect(0, y, f.w, 1, T("steel", 1) if y < 9 else T("cast", 1)) for y in range(f.h)] and None))
    else:
        with t.rotated("x", -27, (16, 13, 7)):
            t.box((15, 24, 6), (17, 33, 8), polished("steel", 1)), t.box((14, 13, 5), (18, 25, 9), flat("cast", 1))
    with t.rotated("x", 12, (16, 37, -12)):                          # dipper
        t.box((14, 17, -14), (18, 40, -10), flat("orange", 0), side=flat("orange", 0) + px(0, 1, "steel", 0, 4, 2) + px(0, -4, "steel" if fast else "orange", -1, 4, 4))
        t.box((12, 35, -13), (20, 38, -11), pin)
    t.box((12, 14, -21), (20, 19, -11), flat("cast", 1))
    shellp = flat("steel", -1) + px(0, 0, "cast", 0, 12, 3) + Paint(lambda f: [f.set(x, f.h - 1, T("steel", 1) if x % 3 else None) for x in range(f.w)] and None)
    for z in (-22, -13):                                             # clamshell halves
        t.box((11, 5, z), (21, 14, z + 3), shellp, up=flat("cast", 1), down=flat("steel", -2))
    return m


def wall():
    m = Model("stone-wall", (1, 1), "wall", res=32)

    def grain(x, y, z, d, t):
        a = x if d in ("north", "south") else z
        if d == "up":
            return None
        k = -1
        if y % 7 == 6 and y < 40:
            return T("concrete", k - 1)                                # board joint
        if a % 32 in (8, 24) and y in (17, 31):
            return T("concrete", -4)                                   # form-tie holes
        if a % 32 == 24 and 9 < y < 17 and hash_(y, a) % 4:
            return T("concrete", k - 1)                                # weep below one of them
        plank = (0, 1, 0, -1, 0, 1)[(y // 7) % 6]
        return T("concrete", k + plank + (1 if y >= 40 else 0) - (2 if y < 3 else 1 if y < 6 and hash_(a // 2, 3) % 2 else 0))
    c = flat("concrete", -1)

    def bar(p, lo, hi, z=False, faces=None):
        """One length of the section: footing, stem, chamfered head."""
        for w, y0, y1 in ((3, 0, 6), (7, 6, 40), (9, 40, 42)):
            l, h = [lo[0], y0, lo[1]], [hi[0], y1, hi[1]]
            for k in (0, 2):
                if l[k] is None:
                    l[k], h[k] = w, 32 - w
                if l[k] == "in":
                    l[k] = 32 - w
                if h[k] == "in":
                    h[k] = w
            p.box(l, h, c, up=flat("concrete", 1))
    hub = m.part("hub", shapes=list(range(16)))
    with hook(hub, grain):
        bar(hub, (None, None), (None, None))

    def arm(p, side):
        lo, hi = {"north": ((None, 0), (None, "in")), "south": ((None, "in"), (None, 32)), "west": ((0, None), ("in", None)), "east": (("in", None), (32, None))}[side]
        with hook(p, grain):
            bar(p, lo, hi)
    m.connect(None, arm)
    return m


def models():
    return [conveyor("transport-belt", 1), conveyor("express-transport-belt", 3), handler("inserter"), handler("fast-inserter", True), wall()]
