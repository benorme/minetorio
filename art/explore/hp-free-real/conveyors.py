"""Conveyors: a plant belt on pressed channel stringers, idlers under it, at
knee height. The rubber is black at every tier; the steelwork is what changes:
painted channel on trestles, then a closed stainless frame."""
from kit import belt
from kit.paint import Paint, hash_
from painters import T, brushed, flat, ibeam, px, rubbed, seam, tone
from finish import vnoise
from parts import machine

LO, HI, TOP = 5, 27, 13


def conveyor(name, tier):
    m = machine(name, (1, 1), "belt")
    W = HI - LO

    def texel(lat, s):
        q = 1.0
        q += (vnoise(lat / 2.2, 0, 5) - .5) * 1.1                          # worn in lanes along its length
        q += 1.5 if 2.5 < lat < W - 2.5 and int(s + abs(lat - W / 2) * .5) % 16 == 0 else 0      # moulded cleats, low
        q += -1.4 if lat < 1.5 or lat > W - 1.5 else 0                      # in the shade of the rail
        if int(s) == 4 and 1 < lat < W - 1:
            q += 1.1 if int(lat) % 3 else -.6                                # the splice, clipped
        if hash_(int(lat * 1.0), int(s), 8) % 61 == 0:
            q += 1
        return ("rubber", max(0, min(7, int(2.6 + q + .5))))
    belt.strips(m, texel, LO, HI)
    belt.surface(m, TOP, LO, HI)
    late = tier == 3
    n = tier

    def rail_side(f):
        """Channel: top flange, shaded web, bottom flange; idler shaft ends with their nuts."""
        for y in range(f.h):
            q = 1.1 if y == 0 else -1.5 if y == 1 else -.9 if y < f.h - 1 else .4
            if late:
                q = 1 if y == 0 else 0 if y < f.h - 3 else -2.4
            for x in range(f.w):
                f.step(x, y, q)
        if f.w >= 12:
            for x in range(4, f.w, 8):
                f.set(x, 4, T("steel", .6)), f.step(x, 5, -1), f.step(x + 1, 4, -.8)
    base = brushed("stainless", 0, True) if late else flat("charcoal", .4)
    marks = Paint(lambda f: [f.set(1, 13 + 3 * k + j, T("stencil" if not late else "ink")) for k in range(n) for j in range(2)] if f.h == 32 and f.w == 4 else None)
    y0, y1 = (1, 16) if late else (7, 15)

    def run(p, lo, hi, **kw):
        s = base + Paint(rail_side)
        p.box((lo[0], y0, lo[1]), (hi[0], y1, hi[1]), base, side=s, up=base + tone(0, 0, 99, 99, .5) + marks, **kw)

    def trestle(p, lo, hi):
        p.box((lo[0], 0, lo[1]), (hi[0], 7, hi[1]), flat("charcoal", -.4) + tone(0, 6, 99, 1, -1.5), only=("north", "south", "east", "west"))
    p = m.part("rails", shapes=[0])
    for x in (1, 27):
        run(p, (x, 0), (x + 4, 32), only=("up", "east", "west", "north", "south"))
        if not late:
            trestle(p, (x + 1, 14), (x + 3, 18))
    if not late:
        p.box((5, 3, 15), (27, 5, 17), flat("charcoal", -.6), only=("north", "south", "up"))        # cross tie
        p.box((5, 7, 6), (27, 10, 9), rubbed("steel", -2), only=("north", "south", "up"))          # return idler
    p.box((LO, 8, 0), (HI, TOP, 32), flat("rubber", -1), only=("north", "south"))

    def bend(m, code):
        p = m.part("rails")

        def bx(x0, z0, x1, z1, **kw):
            a, b = (x0, x1) if code == 1 else (32 - x1, 32 - x0)
            run(p, (a, z0), (b, z1), **kw)
        bx(0, 27, 22, 31), bx(27, 0, 31, 22)
        bx(22, 22, 28, 28)
        bx(0, 0, 5, 5)
        if not late:
            for lo, hi in (((7, 28), (11, 30)), ((28, 7), (30, 11))):
                a, b = (lo[0], hi[0]) if code == 1 else (32 - hi[0], 32 - lo[0])
                trestle(p, (a, lo[1]), (b, hi[1]))
        a, b = (14, 27) if code == 1 else (5, 18)
        p.box((a, 11, 14), (b, 12, 27), flat("charcoal", -.6), only=("up",), solid=False)            # plate under the outside of the bend
        a, b = (LO, HI)
        p.box((a, 8, 0), (b, TOP, 1), flat("rubber", -1), only=("north",))
        a, b = (0, 1) if code == 1 else (31, 32)
        p.box((a, 8, LO), (b, TOP, HI), flat("rubber", -1), only=("west" if code == 1 else "east",))
    m.by_shape((1, 2), bend)
    return m


def models():
    return [conveyor("transport-belt", 1), conveyor("express-transport-belt", 3)]
