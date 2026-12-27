"""Conveyors: a quarry belt conveyor on channel stringers. The rubber is black
at every tier; only the rails change: painted steel, galvanised, stainless."""
from kit import Model, belt
from kit.paint import Paint
from painters import T, flat, galv, plate, px, stainless

LO, HI, TOP = 3, 13, 5


def conveyor(name, tier):
    m = Model(name, (1, 1), "belt")
    pitch = 8 if tier == 1 else 4
    W = HI - LO

    def texel(lat, s):
        cleat = (s + abs(lat - W / 2)) % pitch < 1 and 1 < lat < W - 1
        return T("rubber", 1 if cleat else 0)                   # moulded chevron cleats, one tone up
    belt.strips(m, texel, LO, HI)
    belt.surface(m, TOP, LO, HI)
    mark, n = ("stencil", 1) if tier < 3 else ("ink", 3)

    def side(f):                                                # roller-end caps on the rail's outer face
        for k in range(16 // pitch):
            f.set(pitch // 2 + k * pitch, f.h - 3 if tier < 3 else f.h - 4, T("steel", 1))
        if tier == 3:
            f.rect(0, f.h - 1, f.w, 1, T("stainless", -2))      # shadow kick

    def top(f):                                                 # tier dots along the rail top
        for k in range(n):
            f.set(f.w // 2 - (0 if f.w < 2 else 0), 8 - n + 2 * k if f.h == 16 else f.h // 2, T(mark))
    base = flat("charcoal") if tier == 1 else galv() if tier == 2 else stainless(0, True)
    rail = dict(paint=base, east=base + Paint(side), west=base + Paint(side),
                up=(flat("charcoal", 1) if tier == 1 else base) + Paint(lambda f: [f.set(0, 8 - n + 2 * k, T(mark)) for k in range(n)] if f.h == 16 and f.w == 2 else None))
    y0, y1 = (2, 6) if tier < 3 else (0, 7)

    def box(p, lo, hi, **kw):
        p.box(lo, hi, rail["paint"], east=rail["east"], west=rail["west"], up=rail["up"], **kw)

    def under(p):
        p.box((LO, 1, 0), (HI, TOP - 1, 16), flat("rubber", -1), only=("north", "south"))

    p = m.part("rails", shapes=[0])
    for x in (1, 13):
        box(p, (x, y0, 0), (x + 2, y1, 16), only=("up", "east", "west", "north", "south"))
        if tier < 3:
            p.box((x, 0, 6), (x + 2, 2, 10), flat("charcoal", -1), only=("north", "south", "east", "west"))
    under(p)

    def bend(m, code):
        p = m.part("rails")
        f = (lambda x0, x1: (x0, x1)) if code == 1 else (lambda x0, x1: (16 - x1, 16 - x0))

        def bx(x0, z0, x1, z1, paint=base, ya=y0, yb=y1, **kw):
            a, b = f(x0, x1)
            p.box((a, ya, z0), (b, yb, z1), paint, up=(flat("charcoal", 1) if tier == 1 else base), **kw)
        bx(0, 13, 13, 15)               # outer run along the south
        bx(13, 0, 15, 13)               # outer run along the far side
        bx(9, 9, 13, 13)                # gusset that rounds the corner
        bx(0, 0, 3, 3)                  # hub post
        if tier < 3:
            bx(13, 5, 15, 9, flat("charcoal", -1), 0, 2)
            bx(5, 13, 9, 15, flat("charcoal", -1), 0, 2)
        a, b = f(3, 13)
        p.box((a, 1, 0), (b, TOP - 1, 1), flat("rubber", -1), only=("north",))
        a, b = f(0, 1)
        p.box((a, 1, 3), (b, TOP - 1, 13), flat("rubber", -1), only=("west" if code == 1 else "east",))
    m.by_shape((1, 2), bend)
    return m


def models():
    return [conveyor("transport-belt", 1), conveyor("express-transport-belt", 3)]
