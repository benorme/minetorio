"""Conveyors: a quarry belt on steel channel. Black rubber at every tier; the
rail alone changes. The bend is a real curved rail in four chords."""
from kit import Model, belt
from kit.paint import Paint, hash_
from painters import T, add, bars, bolts, box, brushed, fill, h01, light, noise, shade
from shapes import lamp

LO, HI, TOP, R = 5, 27, 10, 32


def rubber(pitch):
    W = HI - LO

    def texel(lat, s):
        i, k = int(lat), int(s) % R
        t = 1
        if (s + abs(lat - W / 2) * .8) % pitch < 2 and 2 < lat < W - 2:
            t = 3                                               # moulded chevron
        if 6 < lat < W - 6 and hash_(i, k // 11, 3) % 5 == 0:
            t += 1                                              # stock has scuffed the middle
        if lat < 1 or lat > W - 1:
            t = 0                                               # shadow under the rail lip
        elif lat < 2 or lat > W - 2:
            t = 1
        elif hash_(i, k, 9) % 41 == 0:
            t -= 1
        return "rubber", max(0, t)
    return texel


def conveyor(name, tier):
    m = Model(name, (1, 1), "belt", res=32, contact=0)
    belt.strips(m, rubber(16 if tier == 1 else 8), LO, HI)
    belt.surface(m, TOP, LO, HI)
    late = tier == 3
    web = brushed(-1.4, "h") if late else fill("char", 0)

    def side(f):
        for x in range(f.w):
            if late:
                add(f, x, 1, -1.6), add(f, x, f.h - 1, -2), add(f, x, f.h - 2, -1)
            else:                                               # channel section: lit flange, dark web, lit toe
                add(f, x, 0, .8), add(f, x, 1, -1.6), add(f, x, 2, -.8), add(f, x, f.h - 1, .7), add(f, x, f.h - 2, -.4)
        if not late and f.w == R:                               # coupling plates, pinned to the next length
            for x in (0, 1, 2, 3, f.w - 4, f.w - 3, f.w - 2, f.w - 1):
                for y in range(1, f.h - 1):
                    f.set(x, y, T("steel", -1.4 + (.9 if y == 1 else 0)))
            for x in (1, f.w - 2):
                f.set(x, 3, T("steel", 1.4)), f.set(x, 6, T("ink", 0))
        for x in range(4, f.w, 8):
            if not late and 5 < x < f.w - 5 or not late and f.w != R:
                f.rect(x - 1, 3, 3, 3, T("char", .5)), f.set(x, 4, T("steel", .6))      # idler end
    face = web + Paint(side)
    if late:
        face = face + bars(3, 12, 4, 1, 4, 2, "ink", 0) + light(24, 5, 3, 1, "cold", 5)
    y0, y1 = (0, 14) if late else (3, 12)
    lip = brushed(-.4, "v") if late else fill("char", .6)

    def dots(f):
        for k in range(tier):
            f.rect(0, 14 + (k * 3 if f.h == R else 0), f.w, 2 if tier == 1 else 1, T("ink" if late else "stencil", 0))
    p = m.part("rails", shapes=[0])
    p.box((LO, 1, 0), (HI, TOP, R), fill("rubber", -1.5), only=("north", "south"))
    for x in (2, 27):
        p.box((x, y0, 0), (x + 3, y1, R), web, east=face, west=face, up=lip).facet = "lrtb"
        if not late:
            a = 1 if x == 2 else 27
            p.box((a, 12, 0), (a + 4, 13, R), fill("char", .5), up=fill("char", .5) + shade(0 if x == 27 else 3, 0, 1, R, 1.2) + Paint(dots)).facet = "lrtb"
            for z in (4, 24):
                p.box((x, 0, z), (x + 3, 3, z + 4), fill("iron", .2))
                p.box((x - 1, 0, z - 1), (x + 4, 1, z + 5), fill("iron", .4))
        else:
            p.box((x, 14, 0), (x + 3, 15, R), lip, up=lip + Paint(dots)).facet = "lrtb"
    if not late:
        for z in (5, 25):
            p.box((5, 1, z), (27, 3, z + 2), fill("iron", -.6))  # cross ties

    def bend(m, code):
        p = m.part("rails")
        mir = (lambda a, b: (a, b)) if code == 1 else (lambda a, b: (R - b, R - a))
        s = 1 if code == 1 else -1
        for i, a in enumerate((11.25, 33.75, 56.25, 78.75)):
            lo, hi = (-5 if i == 0 else -6), (5 if i == 3 else 6)
            x0, x1 = mir(lo, hi)
            rot = ("y", s * a, (0 if code == 1 else R, 0, 0))
            p.box((x0, y0, 27), (x1, y1, 30), web, south=web + Paint(side), rot=rot, only=("south", "north"), up=lip).facet = "lr"
            x0, x1 = mir(lo, hi)
            p.box((x0, 12, 26), (x1, 13, 30), fill("char", .5), up=fill("char", .5) + shade(0, 0, 12, 1, 1.2), rot=rot).facet = "lr"
            if i in (0, 3):
                p.box((mir(-2, 2)[0], 0, 26), (mir(-2, 2)[1], 3, 30), fill("iron", .2), rot=rot)
        for (ax, az), h in (((5, 3), 13), ((3, 5), 13)):
            x0, x1 = mir(0, ax)
            p.box((x0, 0, 0), (x1, h, az), web, up=fill("char", .5))
        x0, x1 = mir(5, 27)
        p.box((x0, 1, 0), (x1, TOP, 1), fill("rubber", -1.5), only=("north",))
        x0, x1 = mir(0, 1)
        p.box((x0, 1, 5), (x1, TOP, 27), fill("rubber", -1.5), only=("west" if code == 1 else "east",))
    m.by_shape((1, 2), bend)
    return m


def models():
    return [conveyor("transport-belt", 1), conveyor("express-transport-belt", 3)]
