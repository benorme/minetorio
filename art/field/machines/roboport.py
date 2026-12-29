"""The roboport, 765, "the substation": a dark tower of twelve cast sides with one large round opening on top, through which robots go in and out.

Cooling columns rise behind the coils, where the current goes, with large service doors between; flat aerial walls make the top angular; the rim is a ring of
blocks with a bar of light inside each. No rivet anywhere: shells are cast or bonded, doors lie flush, latches are let in. Four short coils stand on brackets at
the very top of the dark course below, right under the places where the rules have robots charge: 1.5 tiles aside and 1 tile before and behind the middle. What
the robots need of it: art/field/README.md, "Robots at a roboport"."""
import math
from kit import Model
from kit.paint import Paint
from painters import T, add, fill, h01, noise, text
from shapes import bar, boom, cone, ring_, round_cap, sheet

C = (64, 64)
SPIKES = ((112, 96), (112, 32), (16, 32), (16, 96))
TIP = 58                                            # height of the coils' points
MOUTH = 102                                         # and of the rim
K = 12                                              # sides
SOUTH, NORTH = 0, 6
CORNERS = (2, 4, 8, 10)                             # the sides behind the coils
OFF = Paint(lambda f: None)


def at(deg, r, y):
    """A place round the middle: 0 is south, 90 east."""
    a = math.radians(deg)
    return C[0] + r * math.sin(a), y, C[1] + r * math.cos(a)


def out(deg):
    a = math.radians(deg)
    return math.sin(a), 0, math.cos(a)


def annulus(b, c, r, r0, y, up=None, down=None, n=16):
    """shapes.annulus for any radius: the sheet is whole pixels, the cut is not."""
    w = math.ceil(r)
    b.box((c[0] - w, y, c[1] - w), (c[0] + w, y + 1, c[1] + w), None, solid=False,
          up=up and ring_(round_cap(up, r, n), r0, n), down=down and ring_(round_cap(down, r, n), r0, n)).facet = "lrtb"


def hull(b, rows, n=K):
    """Courses from the ground up: (y, radius, paint of the course above it)."""
    for (y0, r0, p), (y1, r1, _) in zip(rows, rows[1:]):
        cone(b, C, r0, r1, y0, y1, p, n=n)
    for y, r, _ in rows:                            # what is unseen inside shades its neighbours
        b.box((C[0] - int(r * .6), max(0, y - 6), C[1] - int(r * .6)), (C[0] + int(r * .6), y, C[1] + int(r * .6)), None)


def shaft(b, r, r1, y0, y1, n=K):
    """The way in: a dark lining, rungs of light that lead down, and a pad with a ring on it."""
    def lining(i):
        def fn(f):
            for j in range(f.h):
                for x in range(f.w):
                    f.set(x, j, T("graphite", .9 - 1.6 * j / f.h - (.8 if x < 1 else 0)))
            for j in range(5, f.h - 2, 8):
                f.rect(0, j, f.w, 1, T("steel", .4 - j / f.h))
                if i % 2 == 0:
                    f.rect(f.w // 2 - 2, j + 2, 4, 2, ("room", 4 if j < f.h * .6 else 3, 1))
        return Paint(fn)
    cone(b, C, r1, r, y0, y1, None, n=n, inside=lining)

    def pad(f):
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                q = math.hypot(i + .5 - c, j + .5 - c)
                f.set(i, j, ("room", 3, 1) if abs(q - c * .55) < 1 and (i + j) % 7 > 1 else T("graphite", -.4 if q > c * .55 else .5))
    b.box((C[0] - r1, y0, C[1] - r1), (C[0] + r1, y0 + 1, C[1] + r1), None, up=round_cap(Paint(pad), r1, n), solid=False).facet = "lrtb"


@Paint
def hatch(f):
    """Where belts and arms hand things in: a roller shutter in a frame, with the weight it was lifted at."""
    x0, w = f.w // 2 - 6, 12
    f.rect(x0 - 1, f.h - 17, w + 2, 15, T("graphite", .8))
    for j in range(f.h - 16, f.h - 3):
        f.rect(x0, j, w, 1, T("steel", .5 if j % 2 else -.6))
    f.rect(x0 + 4, f.h - 5, 4, 1, ("go", 0, 1))


# ---- surfaces: cast and bonded, not plated ----
def tower(b, rows, seams=()):
    """`hull`, but what runs along the edge of a side follows its taper: a fold, or a narrow shadow gap in the rows of `seams`."""
    def edged(p, r0, r1, L, open_):
        def gore(i):
            def fn(f):
                p(i)(f)
                for y in range(f.h):
                    half = ((r0 + r1) / 2 + (f.h / 2 - y - .5) * (r1 - r0) / L) * math.tan(math.pi / K) + .55
                    x0, x1 = math.ceil(f.w / 2 - half - .5), math.floor(f.w / 2 + half - .5)
                    if open_:
                        f.set(x0, y, T("ink", .3)), f.set(x1, y, T("ink", .3)), add(f, x0 + 1, y, .8), add(f, x1 - 1, y, -.6)
                    else:
                        add(f, x0, y, .6), add(f, x1, y, -.6)
            return Paint(fn)
        return gore
    hull(b, [(y0, r0, edged(q, r0, r1, math.hypot(y1 - y0, r1 - r0), k in seams)) for k, ((y0, r0, q), (y1, r1, _)) in enumerate(zip(rows, rows[1:]))] + [rows[-1]], K)


def skin(m, d, i=0, seed=0, fold=0, dust=.8):
    """A smooth moulded face: hardly any grain, a soft fall of light, dust at its foot, a run or two."""
    def fn(f):
        fill(m, d)(f)
        for x in range(f.w):
            long_ = f.h * (.3 + .6 * h01(x, seed + i, 8)) if h01(x // 2, seed + i, 7) > .86 else 0
            for y in range(f.h):
                q = .35 * (noise(x + 31 * i, y, 9, seed) - .5) + .3 * (.5 - y / f.h) - dust * (y / f.h) ** 5
                add(f, x, y, q - (.45 * (1 - y / long_) if y < long_ else 0))
        for y in range(f.h) if fold else ():
            add(f, 0, y, fold), add(f, f.w - 1, y, -fold)
    return Paint(fn)


def gap(top=True, foot=True):
    """Narrow shadow gaps where one moulding ends and the next begins."""
    def fn(f):
        for x in range(f.w):
            if top:
                f.set(x, 0, T("ink", .3)), add(f, x, 1, .8)
            if foot:
                add(f, x, f.h - 1, -1.6)
    return Paint(fn)


def words(t, y, m="graphite", d=.9):
    """Dark stencilled letters, in the middle of a side."""
    return Paint(lambda f: text(t, (f.w - 4 * len(t) + 1) // 2, y, m, d)(f))


def service(x, y, w, h, vents=0, glow="go"):
    """A flush service door: a hairline round it, two latches, a slotted vent, a small light."""
    def fn(f):
        X = x if x >= 0 else (f.w - w) // 2
        for i in range(X, X + w):
            add(f, i, y, -1.7), add(f, i, y + h - 1, -1.5), add(f, i, y + h, .5)
        for j in range(y, y + h):
            add(f, X, j, -1.5), add(f, X + w - 1, j, -1.5)
        for k in range(vents):
            f.rect(X + 3, y + h - 4 - 2 * k, w - 6, 1, T("ink", .4))
        for j in (y + 3, y + h - 6):
            f.rect(X + w - 5, j, 3, 2, T("ink", .6)), f.rect(X + w - 5, j, 3, 1, T("steel", 1))
        if glow:
            f.rect(X + 2, y + 2, 2, 1, (glow, 0, 1))
    return Paint(fn)


def fins(every=3, y0=2, y1=-2, m="graphite", d=1.9):
    """Cooling fins, upright: a lit edge and black between."""
    def fn(f):
        for y in range(y0, f.h + y1):
            for x in range(1, f.w - 1):
                f.set(x, y, T(m, (d, d - 1.2, -.9)[x % 3] - .5 * y / f.h) if every == 3 else T(m, (d, -.7)[x % 2]))
    return Paint(fn)


# ---- the tower ----
def foot(b, r, r1, m="graphite"):
    cone(b, C, r, r, 3, 7, lambda i: skin(m, .9, i, 3) + gap(foot=False), n=K)
    cone(b, C, r, r1, 7, 9, lambda i: fill(m, 1.7), n=K)
    b.box((C[0] - 32, 2, C[1] - 32), (C[0] + 32, 9, C[1] + 32), None)
    for k in range(8):                              # levelling feet: a rubber pad, a bright stem
        x, _, z = map(round, at(45 * k, r - 5, 0))
        b.box((x - 4, 0, z - 4), (x + 4, 2, z + 4), fill("rubber", .8), up=fill("rubber", 1.2))


def coil(b, x, z, y0=29, arm="graphite", clad=1.5):
    """The short coil on its bracket, cast in one piece, with the cable that feeds it."""
    q = math.degrees(math.atan2(x - C[0], z - C[1]))
    boom(b, at(q, 43, 26), (x, 26, z), 9, 7, skin(arm, clad, 1, 5) + gap(True, False), skin(arm, clad - .7, 2, 5))
    boom(b, at(q, 44, 14), at(q, 55, 23), 5, 3, fill("rubber", .9), fill("rubber", .2), up=out(q))
    b.box((x - 6, y0, z - 6), (x + 6, y0 + 3, z + 6), fill(arm, 1.1), up=fill(arm, 1.7))
    cone(b, (x, z), 6, 3.5, y0 + 3, y0 + 7, lambda i: Paint(lambda f: [f.rect(0, j, f.w, 1, T("porcelain", (1.6, .2)[j % 2])) for j in range(f.h)] and None), n=8)
    annulus(b, (x, z), 6, 3, y0 + 3, down=fill("porcelain", -.6), n=8)

    def wire(i):
        def fn(f):
            for j in range(f.h):
                for c in range(f.w):
                    k = (j + 4 * i / 8 + c / f.w * .5) % 4
                    f.set(c, j, T("copper", (1.5, 2.3, .6, -1.8)[int(k)] + (.5 if i in (0, 1) else 0)))
        return Paint(fn)
    cone(b, (x, z), 3.8, 2.4, y0 + 7, TIP - 8, wire, n=8)
    cone(b, (x, z), 3, 1.8, TIP - 8, TIP - 6, lambda i: fill(arm, 1.6), n=8)
    cone(b, (x, z), 1.7, .3, TIP - 6, TIP, lambda i: fill("stainless", 1.4), n=6)
    b.box((x - 1, TIP - 1, z - 1), (x + 1, TIP + 1, z + 1), fill("cold", 2), glow=True, solid=False)


def aerial(b, deg, r, y, h, w=8, deep=4, lean=5.0, face="cream", d=1.8, back="graphite", front=None, arms=(.2, .8), inner=9, side=None):
    """A flat aerial in a one-piece cover, closed at the top, on two short arms."""
    a = math.radians(lean)
    p, q = at(deg, r, y), at(deg, r + h * math.sin(a), y + h * math.cos(a))
    cover = skin(face, d, int(deg), 9, .5, .5) + Paint(lambda f: (f.rect(0, 0, f.w, 1, T(back, 1.5)), f.rect(0, f.h - 2, f.w, 2, T(back, 1))) and None) + (front or OFF)
    boom(b, p, q, w, deep, cover, side or fill(back, 1.2), up=out(deg))
    t = (math.cos(math.radians(deg)), 0, -math.sin(math.radians(deg)))
    sheet(b, [q[0], q[1] - .5, q[2]], t, (-out(deg)[0], 0, -out(deg)[2]), w, deep, fill(back, 2.0))
    for s in arms:
        m = at(deg, r + h * s * math.sin(a) - deep / 2, y + h * s * math.cos(a))
        bar(b, at(deg, r - inner, m[1]), m, fill("steel", .2), 2)


def ringtop(r, r0, m, d, extra):
    def top(f):
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                q, a = math.hypot(i + .5 - c, j + .5 - c), math.degrees(math.atan2(j + .5 - c, i + .5 - c)) % 360
                f.set(i, j, extra(q, a) or T(m, d - .08 * abs(q - (r + r0) / 2)))
    return Paint(top)


def roboport():
    m = Model("roboport", (4, 4), "none", res=32, contact=0)
    b = m.part("body")
    foot(b, 47, 46)
    big = (SOUTH, NORTH)

    def low(i):
        return skin("graphite", 1.5, i, 1) + gap(False) + (hatch if i % 3 == 0 else OFF)

    def mid(i):
        if i in CORNERS:
            return skin("graphite", 1.4, i, 2) + fins(3, 1, 0)
        door = service(-1, 5, 17, 25, 4) if i % 3 == 0 else service(-1, 5, 17, 25, 0, None)
        return skin("cream", 1.1, i, 2) + gap(True, True) + door + (words("RP", 12) if i in big else OFF)

    def high(i):
        return skin("graphite", 1.4, i, 3) + (fins(3, 0, -1) if i in CORNERS else gap(False, False) + Paint(lambda f: f.rect(2, 2, f.w - 4, 2, T("orange", 0))))
    tower(b, [(9, 45.6, low), (28, 45.6, mid), (62, 41.6, high), (76, 39, lambda i: skin("graphite", 1.6, i, 5)), (96, 36.5, None)], ())
    # the cooling columns stand proud of the wall, right behind the coils
    for i in CORNERS:
        for o in (-7, -2.4, 2.4, 7):
            s, _, c = out(30 * i)
            p, q = at(30 * i, 46.2, 30), at(30 * i, 42.4, 63)
            boom(b, (p[0] + c * o, p[1], p[2] - s * o), (q[0] + c * o, q[1], q[2] - s * o), 1, 6, fill("alu", 1.3), skin("graphite", 1.9, i, 4, 0), up=out(30 * i), hidden=(1,))
    shaft(b, 28, 26, 52, 99, K)
    cone(b, C, 37.5, 37.5, 91, 99, lambda i: skin("graphite", 1.5, i, 6) + gap(True, False), n=K)
    annulus(b, C, 37.5, 28, 98, up=ringtop(37, 28, "graphite", 1.7, lambda q, a: T("orange", .3) if q < 29.6 else None), n=K)
    annulus(b, C, 37.5, 30, 91, down=fill("graphite", .3), n=K)
    # the rim is a ring of blocks with a bar of light on the inside of each
    for i in range(0, K, 2):
        deg = 30 * i + 15
        p, q = at(deg - 12, 33.8, 100), at(deg + 12, 33.8, 100)
        boom(b, p, q, 7, 4, fill("graphite", 2.2), Paint(lambda f: (f.rect(0, 0, f.w, f.h, T("graphite", 1.5)), f.rect(1, 2, 2, f.h - 4, ("room", 3, 1))) and None), up=(0, 1, 0), hidden=(1,))
        for e, w in ((p, -1), (q, 1)):
            a = math.radians(deg)
            sheet(b, [e[0] - w * .5 * math.cos(a), 100, e[2] + w * .5 * math.sin(a)], (-w * math.sin(a), 0, -w * math.cos(a)), (0, 1, 0), 7, 4, fill("graphite", 1.1))
    for x, z in SPIKES:
        coil(b, x, z)

    # flat aerials of many small ones: a wall to the north and south, a smaller one east and west
    def tiles(f):
        n = round(f.w / 13)
        for y in range(2, f.h - 3):
            for x in range(1, f.w - 1):
                u, v = (x - 1) * n / (f.w - 2) % 1 * (f.w - 2) / n, (y - 2) % 14
                edge = u < 1 or v < 1
                f.set(x, y, T("ink", .4) if edge else T("radome", 1.0 - .7 * y / f.h + (.5 if v < 2 or u < 2 else 0) - (.45 if x % 2 and y % 2 else 0)))
        f.rect(f.w - 5, f.h - 2, 3, 1, ("go", 0, 1))
    for deg, w, r in ((0, 40, 44.5), (180, 40, 44.5), (90, 24, 43.5), (270, 24, 43.5)):
        aerial(b, deg, r, 71, 33, w, 5, 7, "graphite", 1.9, front=Paint(tiles), arms=(), side=fins(3, 1, -1))
        for o in (-w / 3, w / 3):                   # thick stays behind it
            s, _, c = out(deg)
            for y in (76, 94):
                p, q = at(deg, 34, y), at(deg, r - 1, y)
                bar(b, (p[0] + c * o, y, p[2] - s * o), (q[0] + c * o, y, q[2] - s * o), fill("steel", .2), 3)
    # four stout rods, two of them tall, and domes that listen to satellites
    for deg, h in ((135, 56), (225, 56), (45, 30), (315, 30)):
        x, _, z = map(round, at(deg, 35.5, 0))
        b.box((x - 2, 96, z - 2), (x + 2, 106, z + 2), fill("graphite", 1.2), only=("up", "north", "south", "east", "west"), solid=False)
        cone(b, (x, z), 1.6, 1.0, 106, 98 + h, lambda i: fill("radome", 1.9), n=6)
    for deg in (165, 195):
        x, _, z = map(round, at(deg, 35, 0))
        cone(b, (x, z), 3, 1.4, 102, 105, lambda i: fill("radome", 2.0), n=6)
        annulus(b, (x, z), 2, 0, 104, up=fill("radome", 2.5), n=6)
    m.attach = {"mouth": [C[0], MOUTH, C[1]], "charge": [SPIKES[0][0], TIP, SPIKES[0][1]]}
    return m


MODELS = {"roboport": roboport}
