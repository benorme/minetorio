"""Belts, underground belts and splitters. Black rubber at every tier; the rail, the
hood and the gate drive change. Marks across the rail top count the tier."""
import painters
from kit import belt, Model
from kit.paint import hash_, Paint
from painters import add, bars, brushed, fill, light, shade, T


# ==== transport-belt, express-transport-belt ==== from bw-field/conveyors.py
# Conveyors: a quarry belt on steel channel. Black rubber at every tier; the
# rail alone changes. The bend is a real curved rail in four chords.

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


# ==== fast-transport-belt, turbo-transport-belt ==== from fp-belt-tiers/belts.py
# The second and fourth belts, between and beyond Field Plant's own two.
#
# 2, fast:  a ground-hugging mine conveyor of the welded-stringer years: one deep
#           pressed channel under a galvanised cap, flanged and bolted at every
#           length, on one broad skid pan instead of four trestle feet.
# 4, turbo: a linear-motor belt: a stainless hull with nothing turning in it, the
#           finned stators that drive the belt hung outside in the open air.
#
# Belt width, belt height and the rail line are the approved belts'.

FAST, TURBO = "fast-transport-belt", "turbo-transport-belt"


def rubber_fast(tier):
    """The approved belts' black rubber. Fast: the early belt's wide-set chevron,
    doubled. Turbo: a long raked chevron, for a belt too quick for short ones."""
    W = HI - LO

    def texel(lat, s):
        i, k = int(lat), int(s) % R
        a = abs(lat - W / 2)
        t = 1
        if 2 < lat < W - 2:
            q = (s + a * (.8 if tier == 2 else 1.7)) % 16
            if q < 2 or tier == 2 and 4 <= q < 6:
                t = 3
        if 6 < lat < W - 6 and hash_(i, k // 11, 3) % 5 == 0:
            t += 1
        if lat < 1 or lat > W - 1:
            t = 0
        elif lat < 2 or lat > W - 2:
            t = 1
        elif hash_(i, k, 9) % 41 == 0:
            t -= 1
        return "rubber", max(0, t)
    return texel


def ticks(n, along, at, m, d):
    """The tier across the top of the rail: n marks, counted from above."""
    def fn(f):
        for k in range(n):
            f.rect(*((at + 3 * k, 0, 1, f.h) if along == "x" else (0, at + 3 * k, f.w, 1)), T(m, d))
    return Paint(fn)


def patch(along, at, n, m, d):
    return Paint(lambda f: f.rect(*((at, 0, n, f.h) if along == "x" else (0, at, f.w, n)), T(m, d)))


def bends(m, draw):
    """Calls draw(part, mirror, i, turn, side) for the four chords of each bend, and once with i None."""
    for code in (1, 2):
        def one(m, code):
            p = m.part("rails")
            mir = (lambda a, b: (a, b)) if code == 1 else (lambda a, b: (R - b, R - a))
            for i, a in enumerate((11.25, 33.75, 56.25, 78.75)):
                draw(p, mir, i, ("y", (1 if code == 1 else -1) * a, (0 if code == 1 else R, 0, 0)), code)
            draw(p, mir, None, None, code)
            x0, x1 = mir(5, 27)                                 # the ends of the belt's own body
            p.box((x0, 1, 0), (x1, TOP, 1), fill("rubber", -1.5), only=("north",))
            x0, x1 = mir(0, 1)
            p.box((x0, 1, 5), (x1, TOP, 27), fill("rubber", -1.5), only=("west" if code == 1 else "east",))
        m.by_shape((code,), one)


# ---- 2: welded stringer ------------------------------------------------------------
def fast():
    m = Model(FAST, (1, 1), "belt", res=32, contact=0)
    belt.strips(m, rubber_fast(2), LO, HI)
    belt.surface(m, TOP, LO, HI)
    cap = Paint(lambda f: [f.set(x, y, T("galv", -.5 + (.7 if x == 0 else -.5 if x == 2 else 0))) for y in range(f.h) for x in range(f.w)])
    cap_x = Paint(lambda f: [f.set(x, y, T("galv", -.5 + (-.5 if y == 0 else .7 if y == 2 else 0))) for y in range(f.h) for x in range(f.w)])

    def web(f):
        f.rect(0, 0, f.w, f.h, T("char", 0))
        for x in range(f.w):
            f.set(x, 0, T("galv", -.3)), f.set(x, 1, T("galv", -1.2)), add(f, x, 2, -1.6)
            add(f, x, f.h - 1, .8), add(f, x, f.h - 2, -.8)
    side = Paint(web)
    marks = lambda along, at: patch(along, at - 2, 8, "ink", 1) + ticks(2, along, at, "stencil", 1) + ticks(2, along, at + 1, "stencil", 1)   # noqa: E731
    flange = Paint(lambda f: [f.set(x, y, T("char", .9 if y in (0,) else .2)) for y in range(f.h) for x in range(f.w)] + [f.set(x, y, T("steel", .8)) for x in range(0, f.w, 2) for y in (3, 7) if f.h > 8 and f.w < 4] and None)
    pan = fill("iron", .1)

    p = m.part("rails", shapes=[0])
    p.box((LO, 1, 0), (HI, TOP, R), fill("rubber", -1.5), only=("north", "south"))
    for x in (2, 27):
        f = side + bars(2, 13, 4, 2, 5, 2, "stencil", .4)
        p.box((x, 2, 0), (x + 3, 14, R), side, east=f, west=f, up=cap + marks("z", 14)).facet = "lrtb"
        o = 1 if x == 2 else 30
        for z in (0, 30):
            p.box((o, 2, z), (o + 1, 13, z + 2), flange)
    p.box((1, 0, 7), (31, 3, 25), pan, up=pan)

    def draw(p, mir, i, rot, code):
        if i is None:                                           # inner post, and the flanges to the next length
            for a, b in ((5, 3), (3, 5)):
                x0, x1 = mir(0, a)
                p.box((x0, 0, 0), (x1, 14, b), side, up=fill("galv", -.5))
            for lo, hi in (((30, 0), (31, 2)), ((0, 30), (2, 31))):
                x0, x1 = mir(lo[0], hi[0])
                p.box((x0, 2, lo[1]), (x1, 13, hi[1]), flange)
            return
        x0, x1 = mir(-5 if i == 0 else -6, 5 if i == 3 else 6)
        top = cap_x + (marks("x", 4) if i in (0, 3) else painters.NOTHING)
        face = side + (bars(2, 3, 4, 2, 5, 2, "stencil", .4) if i in (1, 2) else painters.NOTHING)
        p.box((x0, 2, 27), (x1, 14, 30), side, south=face, up=top, rot=rot, only=("south", "north", "up")).facet = "lrtb"
        if i in (1, 2):
            x0, x1 = mir(-5, 5)
            p.box((x0, 0, 25), (x1, 3, 31), pan, rot=rot, only=("south", "up", "east", "west"))
    bends(m, draw)
    return m


# ---- 4: linear motor ---------------------------------------------------------------
def turbo():
    m = Model(TURBO, (1, 1), "belt", res=32, contact=0)
    belt.strips(m, rubber_fast(4), LO, HI)
    belt.surface(m, TOP, LO, HI)
    lip = brushed(.1, "v")

    def web(f):
        brushed(-.7, "h").fn(f)
        for x in range(f.w):
            add(f, x, 1, -1.4)
            add(f, x, f.h - 3, .8)
            for y in (f.h - 2, f.h - 1):                        # black plinth: the hull seems to hang clear
                f.set(x, y, T("graphite", -.6))
    side = Paint(web)

    def four(f):                                                # the tier again, between the stators
        for x in (13, 15, 17, 19):
            f.rect(x, 6, 1, 4, T("ink", 0))
    fins = Paint(lambda f: [f.set(x, y, T("char", 1.7 if x % 3 == 0 else .5 if x % 3 == 1 else -2)) for y in range(f.h) for x in range(f.w)])
    fins_z = Paint(lambda f: [f.set(x, y, T("char", 1.9 if y % 3 == 0 else .6 if y % 3 == 1 else -2)) for y in range(f.h) for x in range(f.w)])

    p = m.part("rails", shapes=[0])
    p.box((LO, 1, 0), (HI, TOP, R), fill("rubber", -1.5), only=("north", "south"))
    for x in (2, 27):
        f = side + light(13, 3, 7, 1, "cold", 5) + Paint(four)
        p.box((x, 0, 0), (x + 3, 15, R), side, east=f, west=f, up=lip + ticks(4, "z", 11, "ink", 0)).facet = "lrtb"
        o = 0 if x == 2 else 30
        for z in (1, 21):
            p.box((o, 5, z), (o + 2, 11, z + 10), fins, up=fins_z)

    def draw(p, mir, i, rot, code):
        if i is None:
            for a, b in ((5, 3), (3, 5)):
                x0, x1 = mir(0, a)
                p.box((x0, 0, 0), (x1, 15, b), side, up=brushed(.1, "h"))
            return
        x0, x1 = mir(-5 if i == 0 else -6, 5 if i == 3 else 6)
        p.box((x0, 0, 27), (x1, 15, 30), side, up=brushed(.1, "h") + (ticks(4, "x", 1, "ink", 0) if i in (0, 3) else painters.NOTHING), rot=rot, only=("south", "north", "up")).facet = "lrtb"
        x0, x1 = mir(-4, 4)
        p.box((x0, 5, 30), (x1, 11, 31), fins, up=fins, rot=rot, only=("south", "up", "east", "west"))
    bends(m, draw)
    return m


MODELS = {
    "transport-belt": lambda: conveyor("transport-belt", 1),
    "express-transport-belt": lambda: conveyor("express-transport-belt", 3),
    "fast-transport-belt": fast,
    "turbo-transport-belt": turbo,
}
