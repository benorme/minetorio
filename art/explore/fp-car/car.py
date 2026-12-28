"""Car: a one-seat desert patrol field car. Flat wings bolted to a pressed tub on a
ladder chassis, a long louvred bonnet, a split screen, a roll hoop whose stays run
down to the tail with the spare lashed between them, a boot behind. There is one
seat, so only one side has a doorway: the other carries the jerrycans.

Drawn in its own frame, x 0 to 32 (two blocks), z 0 at the bumper to 72 (four and a
half), and moved at the end so its middle is the middle of the 2 by 2 footprint."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint, flip
from painters import (NOTHING, T, add, bolts, box, canvas, chequer, door, fill, frame, h01, hseam, light, louvre, noise, plate, recess, ribs, run,
                      shade, slots, smudge, text, vseam)
from shapes import FACES, sheet, strut

painters.PAINT.add("drab")

R = 8                                            # tyre: a metre across
AXLE = (13, 57)                                  # front and rear, from the bumper
ARCH = 10.2
D = fill("drab")
DK = fill("char", -.2)
BLACK = fill("char", -2)
SIDE = ("north", "south", "east", "west")
W = {"west": lambda a, b: (a, b), "east": lambda a, b: (32 - b, 32 - a)}      # a span of x, given for the left side


# ---- wheels ------------------------------------------------------------------------
def tread(k):
    """One sixteenth of the tyre, five across: a pair of staggered blocks and the groove after them."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                g = y == (0 if x < f.w / 2 else f.h // 2) or x == f.w // 2 and k % 2
                f.set(x, y, T("rubber", -1.4 if g else 1.5 + 1.2 * (h01(x, y + k * 5, 7) > .7)))
    return Paint(fn)


def disc(f):
    """The wheel from outside: sidewall, the rim's lip, a dished centre with its nuts, the hub.
    The same all round, because it turns."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            if r > 7.4:
                t = None
            elif r > 5:
                t = T("dirt", -1.7) if h01(x, y, 3) > .82 else T("rubber", 1.4 if r > 6.6 else .5)
            elif r > 4:
                t = T("drab", .1)
            elif r > 1.6:
                t = T("steel", -.6) if {abs(x + .5 - c), abs(y + .5 - c)} == {2.5, .5} else T("drab", -1.2)
            else:
                t = T("steel", 0) if r < 1 else T("char", .4)
            f.set(x, y, t)


def back(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if r > 8 else T("rubber", .4) if r > 5 else T("char", -1.8 if r > 4 else -.6))


WALL = fill("rubber", .9)


def road_wheel(p, x0, z, out):
    """Sixteen treads five wide, a shoulder, and a sidewall that bulges one further. `out` is the side that shows."""
    x1, k, inn = x0 + 5, 0, "east" if out == "west" else "west"
    e = (x0, x0 + 1) if out == "west" else (x1 - 1, x1)
    for a in (0, 22.5, 45, -22.5):
        rot = ("x", a, (x0, R, z))
        for dy, dz, fs in ((R, 2, ("up", "down")), (2, R, ("north", "south"))):
            b = p.box((x0, R - dy, z - dz), (x1, R + dy, z + dz), None, only=fs, solid=False, rot=rot, **{d: tread(k + i) for i, d in enumerate(fs)})
            b.facet = "lrtb"
            p.box((e[0], R - dy, z - dz), (e[1], R + dy, z + dz), None, solid=False, rot=rot, **{out: WALL}).raw = True
            k += 1
    o = (x0 - 1, x0) if out == "west" else (x1, x1 + 1)
    p.box((o[0], 0, z - R), (o[1], 2 * R, z + R), None, solid=False, **{out: Paint(disc)}).raw = True
    p.box((x0, 0, z - R), (x1, 2 * R, z + R), None, solid=False, **{inn: Paint(back)}).raw = True


def spare(p, c, lean):
    """The same wheel lying back `lean` degrees from flat, drawn as sheets because it is turned as one."""
    a = math.radians(lean)
    n, e, x = (0, math.cos(a), math.sin(a)), (0, -math.sin(a), math.cos(a)), (1, 0, 0)       # axle, towards the tail, across
    for k in range(16):
        q = math.tau * k / 16
        o = [math.cos(q) * x[i] + math.sin(q) * e[i] for i in range(3)]
        t = tuple(-math.sin(q) * x[i] + math.cos(q) * e[i] for i in range(3))
        # n x t points out: a strip 4 along the tread, 5 across it
        cr = (n[1] * t[2] - n[2] * t[1], n[2] * t[0] - n[0] * t[2], n[0] * t[1] - n[1] * t[0])
        s = 1 if sum(i * j for i, j in zip(cr, o)) > 0 else -1
        sheet(p, [c[i] + o[i] * (R - .5) for i in range(3)], n, tuple(s * v for v in t), 5, 4, tread(k))
    up = (0, -e[1], -e[2])
    for k in range(8):                                               # its shoulder
        q = math.tau * k / 16
        o = tuple(math.cos(q) * x[i] + math.sin(q) * up[i] for i in range(3))
        w = tuple(-math.sin(q) * x[i] + math.cos(q) * up[i] for i in range(3))
        sheet(p, [c[i] + n[i] * 2 for i in range(3)], o, w, 16, 4, WALL, raw=True)
    sheet(p, [c[i] + n[i] * 3 for i in range(3)], x, up, 16, 16, Paint(disc), raw=True)


# ---- the skin ----------------------------------------------------------------------
def skin(d, z0, z1, y1, fn):
    """A side panel drawn in the car's own (z, y): `fn` gives a texel, or None where it is cut away."""
    def paint(f):
        for j in range(f.h):
            for i in range(f.w):
                f.set(i, j, fn((z0 + i if d == "west" else z1 - 1 - i) + .5, y1 - 1 - j + .5))
    return Paint(paint)


def arch(z, y, axle):
    """None inside the wheel arch; the rolled lip round it, its shadow, the mud thrown past it."""
    r = math.hypot(z - axle, y - R)
    if r < ARCH:
        return None
    k = 1.1 if r < ARCH + 1 else -.7 if r < ARCH + 2 else 0
    if r < ARCH + 4.5 and noise(z * 3, y * 3, 5, 3) > .35 + .11 * (r - ARCH) + (y - 10) * .02:
        return T("dirt", -.3 + k * .4)
    return T("drab", k)


def front_skin(z, y):
    if z < 6.5 and y > 17 + (z - 3) * 1.1:
        return None
    t = arch(z, y, AXLE[0])
    return t if t is None or 1 else t


def rear_skin(z, y):
    if z > 66 and y < 10 + (z - 66):
        return None
    t = arch(z, y, AXLE[1])
    if t and t[0] == "drab" and 21 <= y < 22:
        return T("drab", t[1] - 3 - 1.1)                             # the pressed swage under the capping
    return t


def side(b, s):
    """One flank: front wing, doorway or can rack, rear quarter."""
    X, back_ = W[s], "east" if s == "west" else "west"
    x0, x1 = X(2, 3)
    p = b.box((x0, 10, 3), (x1, 20, 29), None, solid=False, **{s: skin(s, 3, 29, 20, front_skin) + Paint(lambda f: seams(f, s, (24,)))})
    p.facet = "lrb"
    a0, a1 = X(2, 9)
    top = D + shade(0, 0, 1 if s == "west" else 0, 40, .5) + bolts(x=-2 if s == "west" else 1, pitch=5) + hseam(17)
    b.box((a0, 20, 5), (a1, 21, 29), D, up=top, down=BLACK, only=("up", "down", s))
    b.box((a0, 13, 3), (a1, 17, 5), D, north=D + shade(0, -1, 7, 1, -1), only=("north", "down", "east", "west"))
    sheet(b, ((a0 + a1) / 2, 19, 4.6), (-1, 0, 0), (0, .75, .66), 7, 5, fill("drab", .3) + bolts(y=1, pitch=3))
    l0, l1 = X(3, 8)                                                 # a headlamp in its shell

    def lens(f):
        for y in range(5):
            for x in range(5):
                r = math.hypot(x - 2, y - 2)
                f.set(x, y, T("char", .2) if r > 2.5 else T("steel", .7 if y < 2 else -.4) if r > 1.5 else ("sodium", 1 if r else 2, 1))
    b.box((l0, 13, 1), (l1, 18, 3), fill("char", .4), up=fill("char", 1), only=FACES, north=Paint(lens))
    if s == "west":                                                  # a shovel clipped along the wing
        b.box((5, 21, 8), (6, 22, 21), fill("crate", 1), only=("up", "east", "west", "north"))
        b.box((4, 21, 21), (7, 22, 26), fill("steel", -.4) + shade(1, 0, 1, 4, -1), only=FACES)
    b.box((a0 + (s == "west"), 10, 23), (a1 - (s == "east"), 20, 29), None, north=BLACK, down=BLACK)
    # the rear quarter over its wheel, capped in bare galvanised strip
    p = b.box((x0, 10, 47), (x1, 23, 70), None, solid=False, **{s: skin(s, 47, 70, 23, rear_skin)})
    p.facet = "lrb"
    c0, c1 = X(2, 4)
    b.box((c0, 23, 46), (c1, 24, 70), fill("galv", .2), only=FACES)


def seams(f, s, zs):
    for z in zs:
        i = z - 3 if s == "west" else f.w - 1 - (z - 3)
        for y in range(f.h):
            add(f, i, y, -1.6)


# ---- the body ----------------------------------------------------------------------
def under(b):
    """Ladder chassis, axles on leaf springs, the bumper and its shackles."""
    rail = fill("char", 0) + shade(0, 0, 80, 1, .9) + shade(0, 1, 80, 1, -1)
    for x in (10, 20):
        b.box((x, 9, 2), (x + 2, 13, 71), rail, only=("east", "west", "south", "down"))
    for z in AXLE:
        b.box((6, 7, z - 1), (26, 9, z + 1), fill("char", .2), only=("up", "down", "north", "south"))
        x = 17 if z == AXLE[0] else 14
        b.box((x, 5, z - 3), (x + 4, 11, z + 3), fill("char", .5) + bolts(y=1, pitch=2), only=("north", "south", "east", "west", "down"))
        for q in (8, 22):
            b.box((q, 9, z - 8), (q + 2, 11, z + 8), fill("steel", -1.6) + slots((.5, -.8)), only=("east", "west", "north", "south"))
    ch = fill("char", .3) + shade(0, 0, 40, 1, 1) + shade(0, 1, 40, 1, -1.1) + bolts(y=2, pitch=4)
    b.box((1, 9, 0), (31, 13, 2), ch, up=fill("char", .8), only=(*FACES, "down"))
    for x in (6, 24):                                                # towing eyes
        b.box((x, 10, -2), (x + 2, 13, 0), fill("steel", -.6), only=FACES)


def nose(b):
    """Engine bay, radiator, the sloping bonnet and what is bolted round them."""
    flank = BLACK + box(0, 0, 40, 3, "drab", -.2) + shade(0, 0, 40, 1, -.8) + louvre(None, 1, 14, 2, 2)
    b.box((9, 10, 4), (23, 24, 30), None, east=flank, west=flank)

    def grille(f):
        frame("drab", .3, 1)(f)
        for y in range(1, f.h - 1):
            for x in range(1, f.w - 1):
                f.set(x, y, T("char", (.9, -1.4, -2.2)[y % 3] - (1.2 if x == f.w // 2 else 0)))
    b.box((9, 11, 3), (23, 24, 4), D, north=Paint(grille), only=FACES)

    def lid(f):
        fill("drab", .15)(f)
        for y in range(f.h):
            add(f, 7, y, -1.5), add(f, 8, y, .6)                     # the centre hinge
        for x in (2, 10):
            louvre(x, 5, 4, 9)(f)
        for x in (0, f.w - 2):                                       # rubber catches
            for y in (4, 19):
                f.rect(x, y, 2, 2, T("char", -1))
        text("07", 1, 18, d=-.5)(f)
        smudge(13, 9, 5, 8, -.8)(f)
    with b.rotated("x", -2.5, (16, 23, 3)):
        b.box((8, 23, 2), (24, 24, 30), fill("drab", .1), up=Paint(lid), only=FACES)
    # brush guard: tube, bolted to the bumper
    def tube(f):
        for y in range(f.h):
            for x in range(f.w):
                on = y == 0 or y == 5 or x in (0, 5, f.w - 6, f.w - 1)
                corner = y == 0 and x in (0, f.w - 1)
                f.set(x, y, T("char", 1.2 if y in (0, 5) else .5) if on and not corner else None)
    b.box((8, 13, 0), (24, 23, 1), None, north=Paint(tube), south=Paint(tube), solid=False).facet = "lrtb"
    # intake: up the screen pillar to clean air, its mouth forward
    b.box((26, 21, 26), (28, 31, 29), fill("char", .6) + shade(0, 5, 9, 1, -1.6), only=SIDE)
    b.box((23, 21, 25), (28, 23, 29), fill("char", .3), only=FACES)
    b.box((25, 30, 24), (28, 34, 29), fill("char", .4) + shade(0, 1, 8, 1, -1.2), up=fill("char", 1), only=(*FACES, "down"),
          north=fill("char", .9) + box(1, 1, 1, 2, "ink", 0))
    # a spot lamp on the scuttle, low enough to see over
    b.box((2, 25, 28), (5, 28, 30), fill("char", .4), up=fill("char", 1), only=FACES, north=fill("steel", 0) + box(1, 1, 1, 1, "glass", 5))


def cabin(b):
    """Bulkhead, dash, one seat, the auxiliary tank beside it."""
    def dash(f):
        fill("drab", -.5)(f)
        f.rect(3, 2, 9, 6, T("ink", 1))
        for x, y in ((4, 3), (8, 3)):
            f.rect(x, y, 3, 3, ("room", 0, 1))
            f.set(x + 1, y + 1, ("room", 3, 1)), f.set(x + 2, y, ("room", 3, 1))
        f.rect(4, 7, 7, 1, T("steel", 0))
        door(15, 3, 9, 7, d=0)(f)
        f.set(13, 4, ("amber", 0, 1))
    b.box((2, 11, 29), (30, 25, 32), D, south=Paint(dash), north=D + shade(0, 0, 40, 1, .6), up=fill("drab", .3) + bolts(y=1, pitch=5), only=FACES)

    def glass(f):                                                    # see-through (glass.json), with one raking glint
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, ("pane", 1 if 9 <= x + y < 11 or x + y == 12 else 0))
        for k in range(6):                                           # the wiper, parked
            f.set(1 + k, f.h - 1 - k // 3, T("rubber", 0))
    post = fill("drab", .1)
    with b.rotated("x", 14, (16, 25, 30)):
        for x in (4, 17):
            b.box((x, 25, 30), (x + 11, 33, 31), None, north=Paint(glass), solid=False).facet = "lrtb"
        for x, w in ((3, 1), (15, 2), (28, 1)):
            b.box((x, 25, 30), (x + w, 33, 31), post, only=SIDE)
        b.box((3, 33, 30), (29, 34, 31), post, up=fill("drab", .5), only=(*FACES, "down"))

    b.box((3, 11, 32), (29, 13, 46), DK, up=fill("dirt", -1.2) + slots((.4, -.6)), only=("up", "down"))
    # the doorway: a low step side, a perforated sand channel hung on it
    b.box((2, 10, 32), (5, 15, 47), D, up=fill("galv", .2), only=FACES)

    def channel(f):
        for y in range(f.h):
            for x in range(f.w):
                hole = y in (1, 3) and x % 3 == 1
                f.set(x, y, T("ink", 0) if hole else T("rust" if noise(x, y, 4, 8) > .62 else "steel", -.8 + (.8 if y == 0 else 0)))
    b.box((1, 9, 30), (2, 14, 48), fill("steel", -.8), west=Paint(channel), only=("up", "north", "south", "west"))
    # seat: stitched canvas on a tube frame
    cloth = fill("crate", .9) + frame("crate", -.4, 1) + smudge(4, 5, 4, 5, .8)
    b.box((5, 13, 36), (14, 16, 45), fill("crate", -.4), up=cloth + hseam(4), only=FACES).plain = True
    with b.rotated("x", 10, (9, 15, 45)):
        b.box((5, 15, 43), (14, 26, 45), fill("crate", -.4), north=cloth + hseam(4, 7), south=DK, up=fill("crate", 1.2), only=FACES).plain = True
    # wheel and column, two levers
    strut(b, "x", (9, 10), (17, 31), (24, 35), fill("char", .3), t=2)

    def rim(f):
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                f.set(x, y, T("rubber", 1) if 2.6 < r < 4.2 else T("steel", 0) if y == f.h // 2 or x == f.w // 2 and y > 3 else None)
    b.box((6, 24, 32), (13, 25, 39), None, up=Paint(rim), down=Paint(rim), solid=False, rot=("x", 58, None)).facet = "lrtb"
    b.box((15, 13, 36), (16, 20, 37), fill("steel", 0), up=fill("rubber", 1), only=FACES)
    # long-range tank in place of a second seat
    tank = D + frame("drab", .3, 1) + shade(4, 0, 2, 30, -1.6)
    b.box((17, 13, 33), (26, 22, 45), tank, up=D + frame("drab", .4, 1) + shade(0, 5, 9, 1, -1.8) + shade(0, 9, 9, 1, -1.8) + box(2, 1, 4, 4, "ink", 0) + box(2, 1, 3, 3, "char", 1.2) + box(2, 2, 3, 1, "steel", .8),
          north=tank, only=FACES)
    # two jerrycans racked where the other door would be
    b.box((26, 10, 32), (30, 14, 47), D, up=DK, east=D + shade(0, 0, 40, 1, .5) + bolts(y=2, pitch=5), only=FACES)

    def can(f):
        for y in range(f.h):
            for x in range(f.w):
                e = min(x, y, f.w - 1 - x, f.h - 1 - y)
                a = abs(abs(x + .5 - f.w / 2) / (f.w / 2) - abs(y + .5 - f.h / 2) / (f.h / 2))
                f.set(x, y, T("char", 1.7 if e == 0 or a < .2 else -.2))
    for z, d in ((33, .2), (40, -.3)):
        b.box((28, 13, z), (31, 23, z + 6), fill("char", d), east=Paint(can) + shade(0, 0, 9, 10, d), up=fill("char", d + .8), only=FACES)
        b.box((29, 23, z + 1), (30, 25, z + 5), fill("steel", -.8), only=FACES)
    b.box((27, 17, 32), (32, 18, 47), fill("crate", .2), only=("up", "east", "north", "south"))          # a webbing strap
    # exhaust along that side, tipped out ahead of the rear wheel
    b.box((27, 8, 26), (29, 10, 45), fill("rust", -.8), only=("east", "west", "up", "down"))
    b.box((27, 8, 45), (31, 10, 47), fill("rust", -1.2), east=fill("rust", -.6) + box(0, 0, 1, 2, "ink"), only=(*FACES, "down"))


def tail(b):
    """The tub, the boot lid, the hoop with its stays, the tailgate."""
    b.box((3, 12, 46), (29, 24, 48), D, north=D + frame("drab", .3, 1) + shade(0, -4, 40, 4, -.6), up=fill("galv", .2), only=FACES)
    b.box((7, 11, 48), (25, 22, 69), BLACK, only=("east", "west"))
    b.box((3, 21, 48), (29, 22, 69), None, up=fill("drab", -.6) + ribs(4, 2, .5, start=2) + smudge(13, 8, 13, 9, -1), down=BLACK)

    def gate(f):
        D(f)
        frame("drab", .4, 1)(f)
        for x in (0, 1, f.w - 2, f.w - 1):                           # corner posts with the lamps let in
            for y in range(f.h):
                f.set(x, y, T("drab", .1))
        vseam(3, f.w - 5)(f)
        recess(6, 3, f.w - 12, 7, d=-.4)(f)
        text("1.4T", 7, 4, d=.2)(f)
        for x in (5, f.w - 8):                                       # hinges
            f.rect(x, f.h - 3, 3, 3, T("char", .4))
        f.rect(f.w // 2 - 3, 1, 6, 1, T("steel", .8))
        f.rect(f.w // 2 - 3, 2, 6, 1, T("ink", 0))
        for x in (1, f.w - 3):
            f.rect(x, 3, 2, 5, T("ink", 0))
            f.rect(x, 3, 2, 3, T("valve", 1)), f.set(x, 3, T("valve", 2))
        smudge(f.w / 2, f.h, 20, 5, -.6, "dirt")(f)
    b.box((2, 11, 68), (30, 24, 70), D, south=Paint(gate), north=BLACK, up=fill("galv", .2), only=("south", "north", "up", "down"))
    # boot lid
    lid = fill("drab", .2) + frame("drab", .5, 1) + hseam(3) + box(None, -3, 6, 1, "steel", .8) + box(None, -2, 6, 1, "ink", 0) + box(3, -2, 2, 2, "char", .5) + box(-4, -2, 2, 2, "char", .5)
    b.box((5, 22, 61), (27, 26, 69), D + shade(0, -1, 30, 1, -1), up=lid, only=FACES)
    # hoop and stays, 50 mm tube
    t = fill("char", .7) + shade(0, 0, 1, 60, .7)
    for x in (4, 26):
        b.box((x, 24, 46), (x + 2, 36, 48), t, only=SIDE)
        strut(b, "x", (x, x + 2), (36, 48), (24, 67), t, t=2)
    b.box((5, 35, 46), (27, 37, 48), fill("char", .7) + shade(0, 0, 40, 1, .7), up=fill("char", 1.1), only=(*FACES, "down"))
    spare(b, (16, 28, 55), 32)
    b.box((15, 29, 54), (17, 32, 56), fill("steel", .4), only=FACES, solid=False, rot=("x", 32, (16, 28, 55)))      # its clamp
    # tail irons: bumperettes, a pintle, the exhaust
    for x in (2, 25):
        b.box((x, 9, 69), (x + 5, 13, 72), fill("char", .3) + shade(0, 0, 5, 1, .8), only=(*FACES, "down"))
    b.box((14, 9, 70), (18, 12, 73), fill("steel", -.7), up=fill("steel", 0) + box(1, 1, 2, 1, "ink"), only=FACES)


def car():
    m = Model("car", (2, 2), "none", res=32, contact=0, overhang=True, pose={"aim": -.5, "travel": 0})
    b = m.part("body")
    under(b), nose(b), cabin(b)
    side(b, "west"), side(b, "east")
    tail(b)
    for s, x in (("l", 1), ("r", 26)):
        k = m.part("steer_" + s, anim=anim("swing", (x + 2.5, R, AXLE[0]), (0, 1, 0), "aim", scale=-24))
        q = x + 4 if s == "l" else x - 1                             # the drum behind the wheel turns with it
        k.box((q, 5, AXLE[0] - 3), (q + 2, 11, AXLE[0] + 3), fill("char", .2), only=SIDE)
        w = m.part("wheel_f" + s, parent="steer_" + s, anim=anim("spin", (x, R, AXLE[0]), (1, 0, 0), "travel", scale=-360))
        road_wheel(w, x, AXLE[0], "west" if s == "l" else "east")
    for s, x in (("l", 1), ("r", 26)):
        w = m.part("wheel_r" + s, anim=anim("spin", (x, R, AXLE[1]), (1, 0, 0), "travel", scale=-360))
        road_wheel(w, x, AXLE[1], "west" if s == "l" else "east")
    move(m, (16, 0, -4))
    return m


def move(m, d):
    """Shift a finished model."""
    s = lambda p: tuple(a + b for a, b in zip(p, d))                 # noqa: E731
    for p in m.parts:
        for b in p.boxes:
            b.lo, b.hi = s(b.lo), s(b.hi)
            if b.rot:
                b.rot = b.rot[0], b.rot[1], s(b.rot[2])
        if p.anim:
            p.anim["pivot"] = list(s(p.anim["pivot"]))


def models():
    return [car()]
