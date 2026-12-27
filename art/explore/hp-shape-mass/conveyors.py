"""Conveyors: black rubber between two deep channel rails. Nothing else shows.
Tier is the rail's metal and construction; the rubber never changes."""
from kit import Model, belt
from kit.paint import Paint
from painters import NONE, T, _loop, flat, px, shift

LO, HI, TOP = 6, 26, 9


def conveyor(name, tier):
    m = Model(name, (1, 1), "belt", res=32, contact=0)
    pitch = 16 if tier == 1 else 8
    W = HI - LO

    def texel(lat, s):
        e = 0
        if (s + abs(lat - W / 2) * .8) % pitch < 2 and 2 < lat < W - 2:
            e += 1                                              # broad moulded cleats
        if 5 < lat < W - 5 and _loop(s, lat * 1.4, 8) > .3:
            e += 1                                              # dust where the load rides
        if lat < 2 or lat > W - 2:
            e -= 1                                              # shade beside the rail
        return T("rubber", e)
    belt.strips(m, texel, LO, HI)
    belt.surface(m, TOP, LO, HI)
    metal = "charcoal" if tier == 1 else "stainless"
    mark = ("stencil", 0) if tier == 1 else ("ink", 0)
    y0, y1 = (2, 12) if tier == 1 else (0, 14)

    def side(f):
        if f.w >= 24:                                           # channel section: flange, shaded web, flange; one roller end
            f.rect(0, 2, f.w, 1, T(metal, -2))
            for c in ((8, 24) if tier == 3 else (16,)):
                f.rect(c - 2, 4, 4, 4, T("steel", 0)), f.rect(c - 2, 7, 4, 1, T("steel", -3)), f.rect(c - 1, 5, 2, 2, T("steel", -2))
    base = flat(metal, 0 if tier == 1 else -1)

    def rail(p, lo, hi, dots=True, **kw):
        n = 1 if tier == 1 else 3
        top = Paint(lambda f: [f.rect(1, 15 + 4 * k - 4 * (n // 2), 3, 2, mark) for k in range(n)] if dots and f.h == 32 else None)
        p.box(lo, hi, base + Paint(side), up=flat(metal, 1 if tier == 1 else 0) + top, **kw)

    def under(p, lo, hi, d):
        p.box(lo, hi, flat("rubber", -2), only=d)
    p = m.part("rails", shapes=[0])
    p.box((LO, 3, 0), (HI, 4, 32), flat("rubber", -2), only=("up",))
    for x in (1, HI):
        rail(p, (x, y0, 0), (x + 5, y1, 32))
        if tier == 1:
            p.box((x, 0, 11), (x + 5, 2, 21), flat("charcoal", -1), side=flat("charcoal", -1), only=("east", "west", "north", "south"))
    under(p, (LO, 2, 0), (HI, TOP, 32), ("north", "south"))

    def bend(m, code):
        p = m.part("rails")

        def bx(x0, z0, x1, z1):
            a, b = (x0, x1) if code == 1 else (32 - x1, 32 - x0)
            rail(p, (a, y0, z0), (b, y1, z1), False)
        p.box((1, 3, 1), (31, 4, 31), flat("rubber", -2), only=("up",))
        bx(0, HI, HI, HI + 5)
        bx(HI, 0, HI + 5, HI)
        bx(19, 19, HI, HI)                                      # one cast corner block
        bx(0, 0, 6, 6)
        a, b = (6, 26)
        under(p, (a, 2, 0), (b, TOP, 1), ("north",))
        a, b = (0, 1) if code == 1 else (31, 32)
        under(p, (a, 2, 6), (b, TOP, 26), ("west" if code == 1 else "east",))
    m.by_shape((1, 2), bend)
    return m


def models():
    return [conveyor("transport-belt", 1), conveyor("express-transport-belt", 3)]
