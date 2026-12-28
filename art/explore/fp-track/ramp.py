"""The ramp: ground track to raised track in 4 by 16 tiles.

The first four tiles are ballast held between bolted steel plates; then the
raised track's own girders climb at one in four over three bents of the approved
support's making, each taller than the last. It is authored climbing north."""
import math
from kit import Model
from kit.paint import Paint
from painters import T, add, bolts, box, fill, frame, pocket, shade, text
from track import DECK, EDGE, LEVEL, RED, STOCK, Climb, Way, deck, ramp_y

C = 64                                                           # the middle, across
FOOT_CUTS, RISE = [0, 43, 86, 128], [128, 384, 427, 470, 512]    # chords, in pixels from the foot
BENTS = ((224, 20), (352, 52), (480, 75))                        # distance from the foot; top of the crosshead
red = lambda d=.1: fill(RED, d)                                  # noqa: E731
SHOWN = ("up", "north", "south", "east", "west")


def screw(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("steel", (.5 if y % 2 else -1.3) + (.3 if x == 1 else -.6 if x == f.w - 1 else 0)))


def column(m="char", d=.2):
    """The open side of a rolled column."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = min(x, f.w - 1 - x)
                f.set(x, y, T(m, d + (1.1 if e == 0 else .3 if e == 1 else -1.5 if x == 2 else -1)))
    return Paint(fn)


def beam(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("char", .2 + (.7 if y == 0 else .2 if y == 1 else -1.3 if y == 2 else .4 if y == f.h - 2 else -.2 if y == f.h - 1 else -.5)))


def bent(b, z, top, marks):
    """One bent of the approved support, cut to height: plates, jacks, sill, raking legs, a red crosshead."""
    cap = top - 11
    tall = cap > 20
    head, foot = 20, round(20 + .354 * (cap - 16)) if tall else 20
    for s in (-1, 1):
        x = C + s * foot
        b.box((x - 9, 0, z - 10), (x + 9, 3, z + 10), fill("char", 0) + shade(0, 0, 99, 1, .8), up=fill("char", .1) + frame("char", .5, 1) + bolts(y=2, pitch=6, start=3) + bolts(y=-3, pitch=6, start=3))
        b.box((x - 3, 3, z - 3), (x + 3, 9, z + 3), Paint(screw), only=("north", "south", "east", "west"))
    if tall:
        side = Paint(beam) + pocket(foot - 11, foot + 14, y=2, w=11, h=3, c=RED)
        b.box((C - foot - 7, 9, z - 3), (C + foot + 7, 16, z + 3), Paint(beam), north=side, south=side, up=fill("char", .3), only=SHOWN)
        w, h = foot - head, cap - 16 + 4
        L = round(math.hypot(w, h))
        for s in (-1, 1):
            m = (C + s * (foot + head) / 2, (16 + cap) / 2, z)
            lo = round(m[0] - 3.5), round(m[1] - L / 2), z - 3
            q = b.box(lo, (lo[0] + 7, lo[1] + L, z + 3), None, north=column(), south=column(), east=fill("char", .3), west=fill("char", .3),
                      solid=False, rot=("z", s * math.degrees(math.atan2(w, h)), m))
            q.facet = "tb"
    if cap > 60:                                                 # the tall one is braced
        flat = Paint(lambda f: [f.set(x, y, T("galv", -.9 + (.8 if x == 0 else -.8 if x == 2 else 0))) for x in range(f.w) for y in range(f.h)] and None)
        dx, dy = foot + head - 10, cap - 17
        L = round(math.hypot(dx, dy))
        for s, k in ((1, -2), (-1, 0)):
            q = b.box((C - 1, 40 - L // 2, z + k), (C + 2, 40 - L // 2 + L, z + k + 2), flat, only=("north", "south"), solid=False,
                      rot=("z", -s * math.degrees(math.atan2(dx, dy)), (C, 40, z)))
            q.facet = "tb"

    def web(on):
        def fn(f):
            f.rect(0, 0, f.w, f.h, T(RED, -.4)), f.rect(0, 2, f.w, 1, T(RED, -1.5))
            for x in (22, 64, 43):
                f.rect(x, 2, 1, f.h - 4, T(RED, .7)), f.rect(x + 1, 2, 1, f.h - 4, T(RED, -1.5))
            if on:
                (text("40T", 27, 3) + text(marks, 49, 3))(f)
            for x in range(16):                                  # the haunch: the cut edge stays behind its flange
                for i in (x, f.w - 1 - x) if tall else ():
                    for j in range(round((16 - x - .5) * 5 / 16 - .1)):
                        f.set(i, f.h - 1 - j, None)
        return Paint(fn)
    b.box((C - 44, cap, z - 4), (C + 44, top, z + 4), None, north=web(False), south=web(True), solid=False).facet = "lrb"
    lip = fill(RED, .4) + shade(0, 1, 99, 1, -.7)
    b.box((C - 44, top - 2, z - 5), (C + 44, top, z + 5), None, up=red(.2) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5), north=lip, south=lip, solid=False)
    w = 28 if tall else 44
    b.box((C - w, cap, z - 5), (C + w, cap + 2, z + 5), None, down=red(.1), north=lip, south=lip, solid=False)
    if tall:
        L, a = round(math.hypot(16, 5)), math.degrees(math.atan2(5, 16))
        for lo, hi, x, k in ((C + 28, C + 28 + L, C + 28, 1), (C - 28 - L, C - 28, C - 28, -1)):
            b.box((lo, cap, z - 5), (hi, cap + 2, z + 5), None, down=red(.1), north=lip, south=lip, solid=False, rot=("z", k * a, (x, cap, z))).facet = "lr"
    end = fill(RED, -2.4) + box(4, 0, 2, 11, RED, .3) + shade(0, 0, 10, 2, 2.6) + shade(0, -2, 10, 2, 2.4)
    b.box((C - 44, cap + (5 if tall else 0), z - 5), (C + 44, top, z + 5), None, east=end, west=end, solid=False)
    b.box((C - 18, top, z - 4), (C + 18, top + 5, z + 4), fill("char", .2) + shade(0, 0, 99, 1, .8), only=("north", "south", "east", "west"), solid=False)     # the rocker the girders sit on


END = 136                                                        # where the plates stop, a little past the first girder


def plates(f):
    """The side of the ramp's foot: bolted sheets staked to the ground, under the kerb."""
    for x in range(f.w):
        top = ramp_y(x + .5)[0] + 1.5
        for y in range(f.h):
            v = f.h - 1 - y
            q = x % 32
            f.set(x, y, T("char", -.3 + (.7 if q == 1 else -1.6 if q == 0 else .5 if q in (14, 15) else -1 if q == 16 else 0)) if v < top else None)
            if q in (4, 27) and v % 6 == 3 and v < top - 3:
                f.set(x, y, T("steel", .2))


def flipped(f):
    """The same plates from the west, stencil still the right way round."""
    g = type(f)(f.w, f.h, pal=f.pal)
    plates(g)
    for y in range(f.h):
        f.px[y] = g.px[y][::-1]


def ramp():
    m = Model("rail-ramp", (4, 16), "none", res=32, contact=0)
    b = m.part("ramp")
    line = Climb()
    # the foot: ballast between plates
    low = Way(m, b, line, FOOT_CUTS, grade=ramp_y)
    for k in range(3):
        low.member((-26, 26), (0, 2), FILL, k)
        low.rails(k, [32, 96], ends=False)
        for u, faces in zip(EDGE, DECK["edge"]):
            low.member(u, LEVEL["edge"], {d: f for d, f in faces.items() if d != "down"}, k, None, k == 0)
    for x, d in ((C - 27, "west"), (C + 26, "east")):
        b.box((x, 0, 512 - END), (x + 1, 20, 512), None, solid=False, **{d: Paint(plates) + text("1 IN 4", 104, 10) if d == "east" else Paint(flipped) + text("1 IN 4", 9, 10)}).facet = "lrt"
    b.box((C - 27, 0, 512 - END), (C + 27, 17, 513 - END), None, north=fill("char", -.3) + bolts(y=3, pitch=8) + bolts(y=12, pitch=8), solid=False)
    # the climb
    high = Way(m, b, line, RISE, grade=ramp_y)
    for k in range(4):
        high.rails(k, [160 + 64 * i for i in range(6)], ends=False)
        deck(high, k, ends=False)
    for i in range(32):
        low.sleeper(i, ("up", "north", "south"))
    for (s, top), marks in zip(BENTS, ("0.8M", "1.8M", "2.5M")):
        bent(b, 512 - s, top, marks)
    return m


def packed():
    """The approved ballast as it lies between two plates: no ragged shoulders."""
    f = STOCK["ballast"]["up"]
    g = type(f)(52, 64, pal=f.pal)
    for y in range(64):
        for x in range(52):
            g.set(x, y, f.px[y][x + 4] or f.px[y][(x * 7 + y * 3) % 20 + 20])
    return {"up": g}


FILL = packed()


def models():
    return [ramp()]
