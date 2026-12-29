"""763 to 765: the changed cask (760) three times over without a rivet, as the owner asked: 'with a bot choosing what changes are made
based on its own taste, with all removing the rivets for something more suitably technologically advanced'. Proposals only.

    763  the phone mast      twelve cast staves from hoop to neck with shadow gaps between; long slim aerials in groups of three, one more group on a pole
    764  the radar station   two smooth bonded shells and a finned cooling collar; covered dishes, a ball, a pale funnel for a rim
    765  the substation      dark, with cooling columns behind the coils and big service doors between; flat aerial walls that make the top angular

The shape, the opening, the coils and the room for robots are those of the changed 760."""
import math
from kit import Model
from kit.paint import Paint
from machines import roboport as chosen
from machines.roboport import C, CORNERS, K, MOUTH, NORTH, OFF, SOUTH, SPIKES, TIP, aerial, annulus, at, coil, fins, foot, gap, hatch, out, ringtop, service, shaft, skin, tower, words
from painters import T, add, fill
from shapes import bar, boom, cone, hcyl

EAST, WEST = 3, 9


def latch(*spots):
    """Quarter-turn latches let in flush: a dark cup and the bright bar in it."""
    return Paint(lambda f: [(f.rect(x % f.w, y % f.h, 3, 3, T("ink", .6)), f.rect(x % f.w, y % f.h + 1, 3, 1, T("steel", 1))) for x, y in spots] and None)


def lights(y, m="room", w=6):
    return Paint(lambda f: f.rect((f.w - w) // 2, y % f.h, w, 1, (m, 2, 1)))


def rod(b, x, y, z, h, m="cream", d=1.6, foot=7):
    """A glass-fibre rod aerial in a dark socket."""
    x, z = round(x), round(z)
    b.box((x - 2, y, z - 2), (x + 2, y + foot, z + 2), fill("graphite", 1.2), solid=False)
    b.box((x - 1, y + foot, z - 1), (x + 1, y + h, z + 1), fill(m, d), solid=False)


# ==== 763: the phone mast ====
def mast():
    m = Model("roboport-763", (4, 4), "none", res=32, contact=0)
    b = m.part("body")
    foot(b, 46, 45)

    def low(i):
        return skin("graphite", 1.7, i, 1) + gap(False) + (hatch if i % 3 == 0 else fins(3, 6, -5) if i in CORNERS else OFF)

    def groove(i):
        return fill("ink", .4) + lights(1, "room", 8)

    def stave(i):
        marks = {SOUTH: service(-1, 22, 15, 20, 3) + words("RP", 28), NORTH: service(-1, 22, 15, 20, 3) + words("RP", 28),
                 EAST: words("07", 28), WEST: words("07", 28)}.get(i, latch((9, 4), (9, -8)))
        return skin("cream", 1.15, i, 2, 0) + gap(True, True) + marks

    def neck(i):
        return skin("graphite", 1.7, i, 5) + gap(True, False)
    tower(b, [(9, 44.6, low), (28, 45.4, groove), (31, 44.4, stave), (76, 37.4, neck), (96, 34, None)], (2, 3))
    annulus(b, C, 45.6, 40, 27, up=fill("graphite", 2.3), n=K)
    # a cable run on either side, from the ground to the neck
    for deg in (30, 210):
        def tray(f):
            f.rect(0, 0, f.w, f.h, T("ink", .5))
            for x in (1, 3, 5):
                f.rect(x, 0, 1, f.h, T("rubber", 1.9))
            for y in range(4, f.h, 9):
                f.rect(0, y, f.w, 2, T("galv", .4)), f.rect(0, y + 2, f.w, 1, T("ink"))
        boom(b, at(deg, 46.8, 9), at(deg, 45.8, 31), 7, 3, Paint(tray), fill("galv", 0), up=out(deg))
        boom(b, at(deg, 45.8, 31), at(deg, 36.4, 92), 7, 3, Paint(tray), fill("galv", 0), up=out(deg))
    shaft(b, 28, 26, 52, MOUTH, K)
    cone(b, C, 37, 37, 93, 101, lambda i: skin("graphite", 1.5, i, 6) + gap(True, False) + Paint(lambda f: f.rect(0, 4, f.w, 1, T("orange", .6))), n=K)
    cone(b, C, 37, 36, 101, 102, lambda i: fill("graphite", 2.5), n=K)
    annulus(b, C, 36.4, 28, 101, up=ringtop(36, 28, "graphite", 2.0, lambda q, a: ("room", 3, 1) if 30.5 < q < 32 and a % 30 < 14 else T("ink", .5) if 29.5 < q < 33 and a % 30 < 16 else None), n=K)
    annulus(b, C, 37, 30, 93, down=fill("graphite", .3), n=K)
    for x, z in SPIKES:
        coil(b, x, z)
    # three groups of long slim aerials on a pipe frame, with their radio units under them
    port = Paint(lambda f: f.rect(f.w // 2 - 1, f.h - 5, 2, 1, T("orange", .8)))
    for deg in (-22, 0, 22, 158, 180, 202, 90, 270):
        aerial(b, deg, 42.5, 72, 46, 7, 4, 2, front=port)
        aerial(b, deg, 41, 61, 10, 8, 5, 0, "galv", .4, "galv", Paint(lambda f: [f.rect(x, 1, 1, f.h - 2, T("ink", .8)) for x in range(1, f.w - 1, 2)] and None), arms=())
    for y in (80, 108):
        for deg in (0, 180):
            bar(b, at(deg - 26, 39.5, y), at(deg + 26, 39.5, y), fill("galv", .9), 2)
    for deg in (0, 180):                            # what holds the upper pipe
        bar(b, at(deg, 36, 100), at(deg, 39.5, 108), fill("galv", .5), 2)
    # the pole with the last group on it
    x, _, z = map(round, at(180, 34, 0))
    b.box((x - 2, 96, z - 2), (x + 2, 152, z + 2), fill("galv", 1.1), solid=False)
    for deg in (0, 120, 240):
        s, _, c = out(deg)
        p, q = (x + 7 * s, 124, z + 7 * c), (x + 7 * s, 150, z + 7 * c)
        boom(b, p, q, 7, 3, skin("cream", 1.8, deg, 9, .5, .5) + gap(True, True), fill("graphite", 1.2), up=out(deg))
        bar(b, (x, 137, z), (x + 6 * s, 137, z + 6 * c), fill("galv", .4), 2)
    b.box((x - 1, 152, z - 1), (x + 1, 155, z + 1), fill("red", 0), glow=True)
    for deg in (52, 308):
        x, _, z = at(deg, 34, 0)
        rod(b, x, 98, z, 34)
    m.attach = {"mouth": [C[0], MOUTH, C[1]], "charge": [SPIKES[0][0], TIP, SPIKES[0][1]]}
    return m


# ==== 764: the radar station ====
def radar():
    m = Model("roboport-764", (4, 4), "none", res=32, contact=0)
    b = m.part("body")
    foot(b, 46, 45)

    def low(i):
        return skin("graphite", 1.7, i, 1) + gap(False) + (hatch if i % 3 == 0 else OFF)

    def shell(d, seed, extra=lambda i: OFF, **kw):
        return lambda i: skin("radome", d, i, seed, 0, .5) + gap(**kw) + extra(i)

    def marks(i):
        return {SOUTH: words("RP07", 6), NORTH: words("RP07", 6), EAST: service(-1, 4, 13, 14, 3), WEST: service(-1, 4, 13, 14, 3)}.get(i, OFF)
    stripe = Paint(lambda f: f.rect(0, f.h - 5, f.w, 3, T("orange", 0)))
    tower(b, [(9, 44.6, low), (28, 45.2, shell(1.0, 2, top=True, foot=False)), (36, 45, shell(.9, 3, marks, top=False, foot=False)), (54, 43.2, shell(1.0, 4, lambda i: stripe, top=True, foot=True)),
             (64, 38.6, lambda i: fill("ink", .6)), (77, 37.6, lambda i: skin("graphite", 1.7, i, 5) + gap(True, False)), (96, 37, None)], ())
    # a cooling collar where it draws in: fins that lie flat, one above another
    for k, r in enumerate((41, 40.7, 40.4, 40.1)):
        y = 64 + 3.4 * k
        cone(b, C, r, r, y, y + 1, lambda i: fill("alu", 1.1), n=K)
        annulus(b, C, r, 36, round(y), up=ringtop(r, 36, "alu", .7, lambda q, a: None), n=K)
    shaft(b, 28, 26, 52, 97, K)
    # a pale moulded funnel for a rim, with chevrons that point in
    cone(b, C, 39.5, 39.5, 90, 99, lambda i: skin("graphite", 1.5, i, 6) + gap(True, False) + (lights(4, "room", 6) if i % 3 else OFF), n=K)

    def funnel(i):
        def fn(f):
            for y in range(f.h):
                for x in range(f.w):
                    q = (y + abs(x + .5 - f.w / 2)) % 8
                    f.set(x, y, T("orange", .2) if i % 2 == 0 and q < 3 and y > 1 else T("graphite", 1.9 - .1 * y))
        return Paint(fn)
    cone(b, C, 39.5, 37, 99, 102, lambda i: skin("radome", 2.1, i, 7, .2, 0), n=K)
    cone(b, C, 28, 37, 96, 102, None, n=K, inside=funnel)
    annulus(b, C, 39.5, 30, 90, down=fill("graphite", .3), n=K)
    for x, z in SPIKES:
        coil(b, x, z)
    # covered dishes round the neck: a drum, its pale lid, a mark on it
    def lid(big):
        def fn(f):
            c = f.w / 2
            for j in range(f.h):
                for i in range(f.w):
                    q = math.hypot(i + .5 - c, j + .5 - c)
                    f.set(i, j, T("radome", 2.3 - .9 * (j / f.h) - (1.3 if abs(q - c + 2) < .6 else 0)))
            if big:
                f.rect(f.w // 2 - 1, f.h // 2 - 1, 2, 2, T("orange", .8))
        return Paint(fn)
    for deg, r, y in ((0, 12, 79), (180, 12, 79), (90, 9, 81), (270, 9, 81)):
        s, _, c = map(round, out(deg))
        ax, side = ("z", c) if c else ("x", s)
        mid = C[1] if c else C[0]
        a, e = sorted((mid + side * 36, mid + side * 49))
        ends = (lid(r > 9), None) if side < 0 else (None, lid(r > 9))
        hcyl(b, ax, (y, C[0] if c else C[1]), r, a, e, lambda q: ("graphite", 1.6) if q < 8 else ("radome", .9), ends=ends, n=8)
    # the ball on its stalk, and three rods
    x, _, z = map(round, at(180, 34, 0))
    cone(b, (x, z), 4, 2.5, 96, 124, lambda i: skin("graphite", 1.5, i, 3, .3), n=6)
    ball = lambda d: (lambda i: skin("radome", d, i, 11, .5, 0) + gap(True, False))
    for r0, r1, y0, y1, d in ((4, 9, 123, 128, .3), (9, 10.4, 128, 134, 1.2), (10.4, 8.6, 134, 140, 1.7), (8.6, 4, 140, 144, 2.2)):
        cone(b, (x, z), r0, r1, y0, y1, ball(d), n=8)
    annulus(b, (x, z), 4.4, 0, 143, up=fill("radome", 2.6), n=8)
    b.box((x - 1, 144, z - 1), (x + 1, 147, z + 1), fill("red", 0), glow=True)
    for deg, h in ((40, 48), (320, 48), (138, 30), (222, 30)):
        x, _, z = at(deg, 37, 0)
        rod(b, x, 98, z, h)
    m.attach = {"mouth": [C[0], MOUTH, C[1]], "charge": [SPIKES[0][0], TIP, SPIKES[0][1]]}
    return m


# ==== 765: the substation, which is the one the owner chose ====
def station():
    m = chosen.roboport()
    m.name = "roboport-765"
    return m
