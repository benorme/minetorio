"""Conveyors: a troughed quarry belt on channel stringers. The rubber stays
black at every tier; the steelwork changes."""
from kit import Model, belt
from kit.paint import Paint, hash_
from painters import T, brushed, flat, noise, px

LO, HI, TOP = 6, 26, 10


def conveyor(name, tier):
    m = Model(name, (1, 1), "belt", res=32, contact=0)
    W = HI - LO

    def texel(lat, s):
        c = abs(lat - W / 2)
        if c > W / 2 - 1:
            return T("rubber", -1)                                      # belt edge in the shade of the skirt
        t = 0
        if (s + c * .7) % 16 < 1.2 and 2 < c < 8:
            t = 1                                                       # low chevron cleats
        elif c < 6 and hash_(int(lat), int(s) // 4) % 7 == 0:
            t = -1                                                      # scuffs down the carrying strip
        if s % 32 < 1:
            t = 1                                                       # vulcanised splice
        return T("rubber", t)
    belt.strips(m, texel, LO, HI)
    belt.surface(m, TOP, LO, HI)
    for q in m.parts:                                                   # the strip must not hide the deck under a curve
        for b in q.boxes:
            b.solid = False
    late = tier == 3
    metal = brushed(0, True) if late else flat("charcoal", 0)
    lip = brushed(1, True) if late else flat("charcoal", 1)
    y0, y1 = (0, 13) if late else (5, 12)

    def side(f):
        """Channel web in shade between flanges; idler shaft ends; the pull cord."""
        if late:
            for k in range(4, f.w, 16):
                f.set(k, 6, T("ink")), f.set(k + 8, 6, T("ink"))
            f.rect(0, f.h - 2, f.w, 2, T("charcoal", -1))
            for k in (0, 31):
                if f.w == 32:
                    f.rect(k, 0, 1, f.h, T("stainless", -1))
            return
        f.rect(0, 1, f.w, f.h - 2, T("charcoal", -1))
        for k in range(3, f.w, 8):
            f.rect(k, 2, 2, 2, T("steel", -1)), f.set(k, 2, T("steel", 1))
        f.rect(0, 5, f.w, 1, T("safety", -2))

    def mark(f):
        if f.h == 32 and f.w == 4:
            for k in range(tier):
                f.rect(1, 12 + 3 * k, 2, 2, T("ink" if late else "stencil", 0))
    p = m.part("rails", shapes=[0])
    for x in (2, 26):
        p.box((x, y0, 0), (x + 4, y1, 32), metal, east=metal + Paint(side), west=metal + Paint(side), up=lip + Paint(mark))
        if not late:
            for z in (6, 22):
                p.box((x, 0, z), (x + 4, y0, z + 3), flat("charcoal", -1), only=("north", "south", "east", "west"))
    if not late:
        for z in (7, 23):
            p.box((6, 1, z), (26, 3, z + 1), flat("charcoal", -1), only=("up", "north", "south"))        # cross tie
    p.box((LO, 6, 0), (HI, TOP - 1, 32), flat("rubber", -1), only=("north", "south"))

    def bend(m, code):
        p = m.part("rails")
        f = (lambda a, b: (a, b)) if code == 1 else (lambda a, b: (32 - b, 32 - a))

        def bx(x0, z0, x1, z1, ya=y0, yb=y1, leg=False):
            a, b = f(x0, x1)
            q = flat("charcoal", -1) if leg else metal
            s = q if leg else metal + Paint(side)
            p.box((a, ya, z0), (b, yb, z1), q, side=s, up=lip)
        bx(0, 26, 22, 30), bx(26, 0, 30, 22), bx(22, 22, 28, 28), bx(0, 0, 6, 6)
        a, b = f(6, 26)
        p.box((a, 6, 6), (b, TOP - 1, 26), flat('charcoal', -1), only=('up',))
        if not late:
            for q in ((6, 26, 9, 30), (26, 6, 30, 9), (23, 23, 27, 27)):
                bx(*q, 0, y0, True)
        a, b = f(6, 26)
        p.box((a, 6, 0), (b, TOP - 1, 1), flat("rubber", -1), only=("north",))
        a, b = f(0, 1)
        p.box((a, 6, 6), (b, TOP - 1, 26), flat("rubber", -1), only=("west" if code == 1 else "east",))
    m.by_shape((1, 2), bend)
    return m


def models():
    return [conveyor("transport-belt", 1), conveyor("express-transport-belt", 3)]
