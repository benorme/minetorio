"""The roboport: a riveted cask with one large round opening at the top, through which robots go in and out.

A pressure hull of riveted courses that bulges, thicker at the ground than at the top; panel aerials round its neck, whips and a
discone on the rim; four short coils on brackets out of the hoop, right under the places where the rules have robots charge: 1.5
tiles aside and 1 tile before and behind the middle. How robots move here: art/field/README.md."""
import math
from kit import Model
from kit.paint import Paint
from painters import T, add, bolts, box, fill, h01, hseam, text
from shapes import bar, boom, cone, jack, ring_, round_cap

C = (64, 64)
SPIKES = ((112, 96), (112, 32), (16, 32), (16, 96))
TIP = 58                                            # height of the coils' points
MOUTH = 102                                         # and of the rim
N = 16


def at(deg, r, y):
    """A place round the middle: 0 is south, 90 east."""
    a = math.radians(deg)
    return C[0] + r * math.sin(a), y, C[1] + r * math.cos(a)


def out(deg):
    a = math.radians(deg)
    return math.sin(a), 0, math.cos(a)


def cr(d=0.0):
    return fill("cream", d + .9)


def grime(f, seed, more=1.0):
    """Rain has run down it, and dust has settled above the seams."""
    for x in range(f.w):
        q = h01(x, seed, 7)
        long_ = f.h * (.25 + .7 * h01(x, seed, 8))
        for y in range(f.h):
            streak = (1 - y / long_) if q > .72 and y < long_ else 0
            add(f, x, y, more * (.35 * (h01(x // 2, y // 2, seed + 3) - .5) - 1.0 * streak - .8 * (y / f.h) ** 4))


def annulus(b, c, r, r0, y, up=None, down=None, n=16):
    """shapes.annulus for any radius: the sheet is whole pixels, the cut is not."""
    w = math.ceil(r)
    b.box((c[0] - w, y, c[1] - w), (c[0] + w, y + 1, c[1] + w), None, solid=False,
          up=up and ring_(round_cap(up, r, n), r0, n), down=down and ring_(round_cap(down, r, n), r0, n)).facet = "lrtb"


def course(m, d, seed, rivets=True, mark=None, edge=0.0):
    """A ring of plates, two gores to a plate, its joints staggered to the next; `mark` draws over a gore, `edge` sets off the folds."""
    def gore(i):
        def fn(f):
            fill(m, d + .35 * (h01((i + seed) // 2, seed) - .5))(f)
            grime(f, seed * 31 + i)
            for x in range(f.w):
                add(f, x, 0, .8), add(f, x, f.h - 1, -1.3)
                if rivets and x % 3 == 1 and f.h > 8:
                    add(f, x, 2, 1.0), add(f, x, 3, -.8), add(f, x, f.h - 3, .9)
            for y in range(1, f.h - 1) if edge else ():
                add(f, 0, y, edge), add(f, f.w - 1, y, -edge)
            if (i + seed) % 2 == 0:
                for y in range(1, f.h - 1):
                    add(f, 2, y, -1.5), add(f, 3, y, .5)
                    if rivets and y % 3 == 1:
                        add(f, 5, y, .8)
            if mark and i in mark:
                mark[i](f)
        return Paint(fn)
    return gore


def hull(b, rows, n=N):
    """Courses from the ground up: (y, radius, paint of the course above it)."""
    for (y0, r0, p), (y1, r1, _) in zip(rows, rows[1:]):
        cone(b, C, r0, r1, y0, y1, p, n=n)
    for y, r, _ in rows:                            # what is unseen inside shades its neighbours
        b.box((C[0] - int(r * .6), max(0, y - 6), C[1] - int(r * .6)), (C[0] + int(r * .6), y, C[1] + int(r * .6)), None)


def shaft(b, r, r1, y0, y1, n=N):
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


def lip(b, r, r0, y0, y1, m="graphite", lamps=8, turn=22.5, n=N):
    """The rim of the opening: a heavy rolled ring with lamps let into it."""
    band = lambda i: fill(m, 1.6) + bolts(y=2, pitch=4) + Paint(lambda f: [add(f, x, f.h - 1, -1.2) for x in range(f.w)] and None)
    cone(b, C, r, r, y0, y1 - 2, band, n=n)
    cone(b, C, r, r - 2, y1 - 2, y1, lambda i: fill(m, 2.4), n=n)

    def top(f):
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                q = math.hypot(i + .5 - c, j + .5 - c)
                f.set(i, j, T("orange", .4) if r0 < q < r0 + 2.2 and int(math.degrees(math.atan2(j + .5 - c, i + .5 - c)) // 15) % 2 else T(m, 2.2 - .10 * abs(q - (r + r0) / 2)))
    annulus(b, C, r - 1, r0, y1 - 1, up=Paint(top), n=n)
    annulus(b, C, r, r0 + 2, y0, down=fill(m, .4), n=n)
    for k in range(lamps):
        x, _, z = at(turn + 360 / lamps * k, (r + r0) / 2, 0)
        b.box((round(x) - 1, y1, round(z) - 1), (round(x) + 1, y1 + 1, round(z) + 1), fill("sodium" if k % 2 else "room", 1), glow=True, solid=False)


def spike(b, x, z, y0, y1, thick=5, sheds=2, bare=14):
    """What a robot charges over: a pointed steel rod in an earthenware foot, wound with wire from below, thinner and thinner, and its bare point."""
    b.box((x - thick - 1, y0, z - thick - 1), (x + thick + 1, y0 + 3, z + thick + 1), fill("graphite", 1) + bolts(y=1, pitch=thick), up=fill("graphite", 1.5) + bolts(y=1, pitch=2 * thick - 1))
    for k, r in enumerate((thick, thick - 1)[:sheds]):                          # sheds of the insulator
        cone(b, (x, z), r + 1, r - 1.5, y0 + 3 + 4 * k, y0 + 7 + 4 * k, lambda i: fill("oxide", .9) + hseam(2), n=8)
        annulus(b, (x, z), r + 1, r - 2, y0 + 3 + 4 * k, down=fill("oxide", -.5), n=8)
    w0, w1 = y0 + 3 + 4 * sheds, y1 - bare

    def wire(i):
        def fn(f):
            for j in range(f.h):
                for c in range(f.w):
                    k = (j + 4 * i / 8 + c / f.w * .5) % 4
                    f.set(c, j, T("copper", (1.5, 2.3, .6, -1.8)[int(k)] + (.5 if i in (0, 1) else 0)))
        return Paint(fn)
    cone(b, (x, z), thick - 1.2, thick - 2.6, w0, w1, wire, n=8)
    cone(b, (x, z), thick - 2, thick - 3.2, w1, w1 + 2, lambda i: fill("graphite", 1.4), n=8)
    cone(b, (x, z), 1.7, .3, w1 + 2, y1, lambda i: fill("stainless", 1.4), n=6)
    b.box((x - 1, y1 - 1, z - 1), (x + 1, y1 + 1, z + 1), fill("cold", 2), glow=True, solid=False)


def panel(b, deg, r, y, h, w=9, deep=3, lean=6.0, face="cream", back="graphite"):
    """A flat aerial that stands off the tower and leans a little."""
    a = math.radians(lean)

    def front(f):
        fill(face, 1.7)(f)
        for j in range(f.h):
            add(f, 0, j, -1), add(f, f.w - 1, j, -1)
        f.rect(0, 0, f.w, 2, T(back, 1.4)), f.rect(0, f.h - 2, f.w, 2, T(back, 1))
        grime(f, int(deg) + 5, .5)
    boom(b, at(deg, r, y), at(deg, r + h * math.sin(a), y + h * math.cos(a)), w, deep, Paint(front), fill(back, 1.2), up=out(deg))
    for t in (.25, .75):                            # its two brackets
        p = at(deg, r + h * t * math.sin(a) - deep / 2, y + h * t * math.cos(a))
        bar(b, at(deg, r - 9, p[1] - 1), p, fill("steel", .3), 2)


def whip(b, x, y, z, h, foot=8):
    x, z = round(x), round(z)
    b.box((x - 1, y, z - 1), (x + 1, y + foot, z + 1), fill("graphite", 1.2), solid=False)
    b.box((x, y + foot, z), (x + 1, y + h, z + 1), fill("stainless", 1), only=("north", "south", "east", "west"), solid=False)


def discone(b, x, y, z, r=11):
    """A wide-band aerial: spokes over a skirt of rods."""
    cone(b, (x, z), r, 2, y, y + 13, lambda i: box(None, 0, 1, 99, "stainless", 1.4), n=6, inside=lambda i: box(None, 0, 1, 99, "stainless", 0))
    s = 2 * r - 2
    m = s / 2 - .5
    spoke = Paint(lambda f: [f.set(i, j, T("stainless", 1.5)) for j in range(f.h) for i in range(f.w)
                             if abs(i - m) < 1 or abs(j - m) < 1 or abs(i - j) < 1 or abs(i + j - 2 * m) < 1 or m - 1 < math.hypot(i - m, j - m) < m + .2] and None)
    b.box((x - r + 1, y + 14, z - r + 1), (x + r - 1, y + 15, z + r - 1), None, up=round_cap(spoke, r - 1, 16), down=round_cap(spoke, r - 1, 16), solid=False).facet = "lrtb"
    b.box((x - 1, y - 6, z - 1), (x + 1, y + 16, z + 1), fill("graphite", 1), only=("north", "south", "east", "west"), solid=False)


def base(b, r, r1, y, arm=True, n=N):
    """A ring of channel on jacks: nothing is poured. Four outriggers carry the spikes."""
    cone(b, C, r, r, 3, y - 2, lambda i: fill("graphite", .8) + hseam(1, y - 7) + bolts(y=3, pitch=5), n=n)
    cone(b, C, r, r1, y - 2, y, lambda i: fill("graphite", 1.6), n=n)
    b.box((C[0] - 32, 2, C[1] - 32), (C[0] + 32, y, C[1] + 32), None)
    for k in range(8):
        x, _, z = at(45 * k, r - 5, 0)
        jack(b, round(x), round(z), 6, 4, "char")
    if arm:
        for x, z in SPIKES:
            q = math.atan2(x - C[0], z - C[1])
            boom(b, (C[0] + math.sin(q) * (r - 4), 6, C[1] + math.cos(q) * (r - 4)), (x, 6, z), 10, 7, fill("graphite", 1.1) + bolts(y=2, pitch=4), fill("graphite", .6))
            jack(b, x, z, 9, 6, "char")


def hatch(f):
    """Where belts and arms hand things in: a roller shutter in a frame, with the weight it was lifted at."""
    x0, w = f.w // 2 - 6, 12
    f.rect(x0 - 1, f.h - 17, w + 2, 15, T("graphite", .8))
    for j in range(f.h - 16, f.h - 3):
        f.rect(x0, j, w, 1, T("steel", .5 if j % 2 else -.6))
    f.rect(x0 + 4, f.h - 5, 4, 1, ("go", 0, 1))


class Round:
    """As the owner chose it: 760."""
    n, edge = 16, 0.0
    foot = 45, 43
    wall = 42, 46, 45.5, 41, 35, 30, 29             # radius of the hull at the heights below
    hoops = 47, 42.5
    way, rim = (25, 23), (33, 25)                   # the opening: the lining above and below, the rim outside and inside
    aerials, rings, whips = 39, (38, 36), 31


class Straight:
    """The same, changed a little at their word: it bulges less, its plates are flatter with clear folds, and its neck is wider. Theirs to say yes to."""
    n, edge = 12, .8
    foot = 46, 45
    wall = 44.6, 45, 43.2, 40.5, 37.5, 34.5, 33.5
    hoops = 46, 41.8
    way, rim = (28, 26), (37, 28)
    aerials, rings, whips = 41.5, (40.5, 38.5), 34


HEIGHTS = 9, 28, 44, 60, 74, 90, 96


def roboport(k=Round):
    m = Model("roboport", (4, 4), "none", res=32, contact=0)
    b = m.part("body")
    base(b, *k.foot, 9, arm=False, n=k.n)
    plate = lambda *a, **kw: course(*a, edge=k.edge, **kw)
    sides = [k.n // 4 * i for i in range(4)]
    said = dict.fromkeys(sides[::2], text("RP", 5, 5))
    band = Paint(lambda f: f.rect(0, f.h // 2 - 2, f.w, 4, T("orange", -.4)))
    paints = (plate("graphite", 1.5, 1, mark=dict.fromkeys(sides, hatch)), plate("cream", 1.0, 2), plate("cream", 1.2, 3, mark=said),
              lambda i: plate("cream", .9, 4)(i) + band, plate("graphite", 1.7, 5), plate("graphite", 1.7, 6), None)
    hull(b, list(zip(HEIGHTS, k.wall, paints)), k.n)
    for y, r in zip((27, 59), k.hoops):             # where it is widest and where it draws in
        cone(b, C, r, r, y - 1, y + 3, lambda i: fill("graphite", 1.7) + bolts(y=1, pitch=4), n=k.n)
        annulus(b, C, r, r - 4, y + 2, up=fill("graphite", 2.2), n=k.n)
    shaft(b, *k.way, 52, MOUTH, k.n)
    lip(b, *k.rim, MOUTH - 8, MOUTH, n=k.n)
    # Short coils on brackets out of the hoop, at the very top of the dark course; their points are where the robots want them.
    for x, z in SPIKES:
        q = math.degrees(math.atan2(x - C[0], z - C[1]))
        boom(b, at(q, 43, 26), (x, 26, z), 9, 7, fill("graphite", 1.5) + bolts(y=2, pitch=4), fill("graphite", .8))
        bar(b, at(q, 44, 13), at(q, 56, 24), fill("steel", 0), 3)
        spike(b, x, z, 29, TIP, sheds=1, bare=8)
    # panel aerials round the neck, open where robots charge
    for deg in (-24, 0, 24, 156, 180, 204, 90, 270):
        panel(b, deg, k.aerials, 70, 34)
    for y in (77, 96):
        annulus(b, C, *k.rings, y, up=fill("steel", .8), down=fill("steel", -.6), n=k.n)
    for deg in (45, 135, 225, 315):
        x, _, z = at(deg, k.whips, 0)
        whip(b, x, 96, z, 50)
    x, _, z = at(180, k.whips, 0)
    b.box((round(x) - 1, 96, round(z) - 2), (round(x) + 1, 128, round(z)), fill("graphite", 1.2), only=("north", "south", "east", "west"), solid=False)
    discone(b, round(x), 126, round(z) - 1)
    b.box((round(x) - 1, 143, round(z) - 2), (round(x) + 1, 146, round(z)), fill("red", 0), glow=True)
    m.attach = {"mouth": [C[0], MOUTH, C[1]], "charge": [SPIKES[0][0], TIP, SPIKES[0][1]]}
    return m


MODELS = {"roboport": roboport}
