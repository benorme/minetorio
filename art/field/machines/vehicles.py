"""Vehicles, driven by `travel` and `aim`."""
import math
import painters
from kit import anim, Model
from kit.paint import Paint
from painters import (
    add, bolts, box, canvas, chequer, door, fan, fill, frame, h01, hazard, hseam, light, louvre, noise, recess, ribs, shade, slots, smudge, T,
    text, vseam)
from shapes import FACES, hcyl, sheet, strut, vcyl


# ==== car ==== from fp-car/car.py
# Car: a one-seat desert patrol field car. Flat wings bolted to a pressed tub on a
# ladder chassis, a long louvred bonnet, a split screen, a roll hoop whose stays run
# down to the tail with the spare lashed between them, a boot behind. There is one
# seat, so only one side has a doorway: the other carries the jerrycans.
#
# Drawn in its own frame, x 0 to 32 (two blocks), z 0 at the bumper to 72 (four and a
# half), and moved at the end so its middle is the middle of the 2 by 2 footprint.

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


# ==== tank ==== from fp-tank/vehicle.py
# Tank: an armoured engineering vehicle, the kind that clears the road for
# others. A push-blade, a short fat demolition gun in a turret bolted from flat
# plate, a recovery winch, and an unditching beam carried along one side.
#
# Every plate is a whole rectangle, so no armour edge is a cut-out stair. The
# track round each end wheel is a full ring of sixteen links that simply turns;
# the straight runs between are strips that scroll.

D_TANK, DK_TANK = fill("drab"), fill("char", .1)
IDLER, SPROCKET, AXLE_TANK, R_TANK = 22, 82, 14, 10                  # end wheels: z, z, height, radius over the links
ROAD = (36, 47, 58, 69)
TRACKS = {"l": (3, 17, "west"), "r": (47, 61, "east")}
TC, RING = (32, 50), 40                                    # turret centre (x, z), underside
GUN = (46, 32)                                             # trunnion (y, z)


# ---- tracks -------------------------------------------------------------------------
LINK = (1, 0, -1, -3)                                      # grouser, pad, pad, the gap before the next link


def link(x, k, w=14):
    """One texel of a 25 cm cast link: x across, k along."""
    if k == 3:
        return "ink", 0
    if k == 0:
        return ("steel", 2) if 1 <= x < w - 1 else ("char", 3)
    return ("char", 1) if x in (4, w - 5) else ("char", 3 + LINK[k] + (k == 1 and x % 5 == 2))


def tracks(m, b):
    # one pixel a frame: four links in sixteen frames
    m.strip("left", lambda f, n: [f.set(x, z, link(x - 3, (z + n) % 4)) for z in range(32) for x in range(3, 17)] and None)
    m.strip("right", lambda f, n: [f.set(x, z, link(x - 15, (z + n) % 4)) for z in range(32) for x in range(15, 29)] and None)
    ends = Paint(lambda f: [f.set(x, y, ("ink", 0) if x % 4 == 0 else ("char", 4 - (y > 0) - (x % 4 == 1))) for y in range(f.h) for x in range(f.w)] and None)
    for s, (x0, x1, out) in TRACKS.items():
        xo = x1 - 2 if out == "east" else x0 + 1
        xi, inn = (x0 + 1, "west") if out == "east" else (x1 - 2, "east")
        for name, cz, a in (("idler", IDLER, -157.5), ("sprocket", SPROCKET, 157.5)):
            w = m.part("%s_%s" % (name, s), anim=anim("spin", (32, AXLE_TANK, cz), (1, 0, 0), "travel", scale=-225))
            for k in range(16):
                q = w.box((x0, AXLE_TANK + R_TANK - 2, cz - 2), (x1, AXLE_TANK + R_TANK, cz + 2), None, solid=False, rot=("x", k * 22.5, (x0, AXLE_TANK, cz)),
                          up=Paint(lambda f: [f.set(x, j, link(x, j)) for j in range(4) for x in range(f.w)] and None), **{out: ends})
                q.raw = True
            xe = x1 - 1 if out == "east" else x0
            w.box((xe, AXLE_TANK - 8, cz - 8), (xe + 1, AXLE_TANK + 8, cz + 8), None, solid=False, **{out: Paint(idler if name == "idler" else sprocket)}).facet = "lrtb"
            w.box((xi, AXLE_TANK - 9, cz - 9), (xi + 1, AXLE_TANK + 9, cz + 9), None, solid=False, **{inn: Paint(lambda f: disc_tank(f, ((7, "char", -1.5), (9.4, "char", -.4))))}).facet = "lrtb"
            lo, hi = (cz - 12, cz + 2) if a < 0 else (cz - 2, cz + 12)
            run_ = m.part("%s_run_%s" % (name, s), strip="left" if s == "l" else "right")
            run_.box((x0, AXLE_TANK + R_TANK - 2, lo), (x1, AXLE_TANK + R_TANK, hi), None, up=D_TANK, solid=False, rot=("x", a, (x0, AXLE_TANK, cz)))
            b.box((x0, AXLE_TANK + R_TANK - 2, lo), (x1, AXLE_TANK + R_TANK, hi), None, down=fill("char", -2), solid=False, rot=("x", a, (x0, AXLE_TANK, cz)), **{out: ends}).raw = True
        b.box((x0, 0, 30), (x1, 2, 74), None, up=fill("char", -2), solid=False, **{out: ends}).raw = True
        for i, z in enumerate(ROAD):
            w = m.part("road_%s%d" % (s, i), anim=anim("spin", (32, 7, z), (1, 0, 0), "travel", scale=-458))
            w.box((xo, 2, z - 5), (xo + 1, 12, z + 5), None, solid=False, **{out: Paint(road)}).facet = "lrtb"
        b.box((x0 + 4, 3, 25), (x1 - 4, 10, 79), fill("char", -2), only=(out, inn, "north", "south"), solid=False).raw = True


def disc_tank(f, rings, holes=0, r0=0, r1=0, turn=0):
    """A dished wheel seen square on: `rings` lists (radius, material, tone)."""
    import math
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r = math.hypot(dx, dy)
            t = next(((m, d) for q, m, d in rings if r <= q), None)
            if holes and r0 < r < r1 and (math.degrees(math.atan2(dy, dx)) + turn) % (360 / holes) < 180 / holes:
                t = "ink", 0
            f.set(x, y, t and T(*t))


def road(f):
    disc_tank(f, ((1.5, "steel", .4), (2.3, "char", -.8), (3.7, "drab", .5), (5.3, "rubber", .9)))


def idler(f):
    disc_tank(f, ((1.6, "steel", .6), (3, "drab", .7), (6.6, "drab", 0), (8, "steel", -.9)), 6, 3, 6.4)


def sprocket(f):
    disc_tank(f, ((2, "steel", .8), (4.2, "drab", .5), (6, "char", .6), (8, "steel", .1)), 12, 5.8, 9, 6)


# ---- hull ---------------------------------------------------------------------------
def visor(x, y, w=12):
    """A driver's flap: a hinged block with a slit and thick glass behind it."""
    return box(x, y, w, 6, "drab", .6) + shade(x, y + 5, w, 1, -1.4) + box(x + 2, y + 2, w - 4, 2, "ink", 0) + box(x + 3, y + 2, 3, 1, "glass", 1) + box(x + 1, y, 2, 1, "steel", .3) + box(x + w - 3, y, 2, 1, "steel", .3)


def rope(d=0):
    return Paint(lambda f: [f.set(x, y, T("steel", d - 1 + (.9 if (x + y) % 3 == 0 else -.7 if (x + y) % 3 == 1 else 0))) for y in range(f.h) for x in range(f.w)] and None)


def core(p, axis, c, a0, a1, m):
    """Dark metal behind the joints of an eight-sided vessel of radius 5."""
    for du, dv in ((4, 3), (3, 4)):
        if axis == "y":
            lo, hi, fs = (c[0] - du, a0, c[1] - dv), (c[0] + du, a1 - 1, c[1] + dv), ("east", "west") if du == 4 else ("north", "south")
        else:
            lo, hi, fs = (c[1] - du, c[0] - dv, a0), (c[1] + du, c[0] + dv, a1), ("east", "west") if du == 4 else ("up", "down")
        p.box(lo, hi, fill(m, -2), only=fs, solid=False).raw = True


def octagon(p, face, c, r, a, m, d=0):
    """The flat end of an eight-sided vessel, laid from four crossed strips, so
    its edge is eight straight lines and not a stair. `a` is the plane."""
    h = {4: 2, 5: 2, 7: 3}[r]
    flat = Paint(lambda f: f.rect(0, 0, f.w, f.h, T(m, d)))
    k = {"up": 1, "east": 0, "west": 0, "north": 2, "south": 2}[face]
    lo_a, hi_a = (a - 1, a) if face in ("up", "east", "south") else (a, a + 1)
    u, v = [i for i in range(3) if i != k]
    for turn in (0, 45):
        for du, dv in ((h, r), (r, h)):
            lo, hi, o = [0] * 3, [0] * 3, [0] * 3
            lo[k], hi[k], o[k] = lo_a, hi_a, a
            lo[u], hi[u], o[u] = c[0] - du, c[0] + du, c[0]
            lo[v], hi[v], o[v] = c[1] - dv, c[1] + dv, c[1]
            p.box(lo, hi, None, **{face: flat}, solid=False, rot=("xyz"[k], turn, o)).raw = True


def eye(b, x, y, z):
    """A small welded lifting eye."""
    q = Paint(lambda f: (fill("drab", .5)(f), f.rect(1, 1, 2, 2, None)))
    b.box((x, y, z - 2), (x + 1, y + 4, z + 2), q, only=("east", "west"), solid=False)


def hull(m, b):
    dark = fill("char", -1.2)
    low = D_TANK + shade(0, -5, 60, 5, -.7)
    # the tub between the tracks, its nose and glacis
    b.box((18, 5, 15), (46, 19, 28), dark, north=low + bolts(y=1, pitch=5) + hseam(9), up=None)
    rear = D_TANK + hseam(9) + bolts(y=11, pitch=5) + recess(2, 12, 8, 7, None, -.6) + recess(18, 12, 8, 7, None, -.6) + shade(0, -3, 40, 3, -.9)
    b.box((18, 5, 28), (46, 27, 92), dark, south=rear, up=DK_TANK + chequer(), north=None)
    with b.rotated("x", -31.6, (18, 27, 28)):
        b.box((18, 25, 13), (46, 27, 28), D_TANK, up=D_TANK + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4), only=("up", "north"))
        spare = Paint(lambda f: [f.set(x, y, T("ink", 0) if x % 5 == 4 else T("char", (1.2, .5, -.2, -.4)[x % 5] + (.5 if y == 0 else 0) - (1.4 if y in (4, 5) else 0))) for y in range(f.h) for x in range(f.w)] and None)
        b.box((23, 27, 15), (42, 29, 25), fill("char", .1), up=spare, only=("up", "north", "east", "west"))
    # guards over the tracks, rubber flaps behind
    for x0, x1, out in ((1, 18, "west"), (46, 63, "east")):
        edge = fill("drab", .3) + bolts(y=0, pitch=9)
        b.box((x0, 25, 18), (x1, 27, 89), D_TANK, up=fill("drab", -.5) + chequer() + hseam(10, 64), only=("up", "north", "south", out), **{out: edge})
        # skirt: four bolt-on plates a side
        sk = D_TANK + vseam(12, 24, 36) + bolts(y=1, pitch=6, start=3) + shade(0, -1, 60, 1, -.8)
        for k in range(4):
            sk += box(2 + 12 * k, -3, 3, 1, "ink") + box(8 + 12 * k, -3, 3, 1, "ink")
        sk += text("T-04", 27, 4) + text("38T", 3, 4) if out == "east" else text("T-04", 3, 4) + text("38T", 27, 4)
        X = 62 if out == "east" else 1
        b.box((X, 13, 30), (X + 1, 25, 78), sk, only=(out, "north", "south"))
    # the fighting compartment: one bolted box across both tracks
    side = D_TANK + bolts(y=1, pitch=6) + vseam(26) + shade(0, -2, 60, 2, -.5)
    front = D_TANK + bolts(y=1, pitch=6) + vseam(27)
    top = fill("drab", -.9) + chequer() + frame("drab", .3, 2) + box(3, 3, 14, 12, "drab", .1) + door(4, 4, 12, 10) + box(-3, 3, 14, 12, "drab", .1) + door(-4, 4, 12, 10) + smudge(27, 22, 27, 26, -.7)
    b.box((5, 27, 28), (59, 37, 82), side, north=front, south=D_TANK + louvre(4, 3, 13, 6) + louvre(-4, 3, 13, 6) + bolts(y=1, pitch=5), up=top)
    for x in (10, 42):                                     # visor blocks standing off the front plate
        b.box((x, 30, 26), (x + 12, 36, 28), fill("drab", .5), north=visor(0, 0), only=("up", "north", "east", "west"))
    # engine cover: two fans under a guard, lifting eyes at the corners
    ec = D_TANK + frame("drab", .5, 1) + bolts(y=1, pitch=6)
    for x in (4, 24):
        ec += recess(x, 1, 10, 9, "ink", 0)
    b.box((13, 37, 71), (51, 39, 82), D_TANK, up=ec + louvre(16, 2, 6, 7, 2))
    for i, x in enumerate((22, 42)):
        f = m.part("fan%d" % i, anim=anim("spin", (x, 0, 77), (0, 1, 0), "work", scale=400 if i else -400))
        f.box((x - 4, 39, 73), (x + 4, 40, 81), None, up=fan("steel", -2, 7), solid=False)
    # lamps on the guards, in armoured cans
    for x in (7, 50):
        face = fill("drab", .3) + box(1, 1, 5, 5, "ink", 0) + light(2, 2, 3, 3, "sodium", 1)
        b.box((x, 27, 19), (x + 7, 34, 24), D_TANK, north=face, only=FACES)
    # right side: the unditching beam. left side: tool chest and towing cable
    beam = Paint(lambda f: [f.set(x, y, T("crate", (.5 if y == 0 else -.2 if y < 3 else -.9) + 1.3 * (h01(y, x // 11, 4) - .5) - (h01(y, x // 3, 9) > .9))) for y in range(f.h) for x in range(f.w)] and None)
    strap = Paint(lambda f: [f.set(x, y, T("char", .6 if x in (9, 36) else -.4)) for x in (9, 10, 11, 36, 37, 38) for y in range(f.h)] and None)
    strapu = Paint(lambda f: [f.set(x, y, T("char", .9)) for y in (8, 9, 10, 35, 36, 37) for x in range(f.w)] and None)
    grain = fill("crate", .3) + box(None, None, 2, 2, "crate", -1.2) + frame("crate", -.4, 1)
    beamu = Paint(lambda f: [f.set(x, y, T("crate", .9 - .5 * (x == 3) + 1.3 * (h01(x, y // 11, 5) - .5) - (h01(x, y // 3, 9) > .9))) for y in range(f.h) for x in range(f.w)] and None)
    b.box((59, 27, 33), (63, 32, 80), None, east=beam + strap, up=beamu + strapu, north=grain, south=grain)
    chest = D_TANK + frame("drab", .4, 1) + hseam(2) + box(4, 2, 2, 2, "steel", 0) + box(-5, 2, 2, 2, "steel", 0)
    b.box((1, 27, 32), (5, 33, 50), chest, up=fill("drab", .4) + bolts(x=1, pitch=5), only=FACES)
    b.box((2, 27, 53), (5, 31, 79), rope(0), up=rope(.5), only=FACES)
    # behind: a recovery winch, its fairlead and hook, and two silencers
    wrap = lambda k: ("steel", (-.2, -1.6)[k % 2]) if 2 <= k < 20 else ("char", .9)      # noqa: E731
    cap = fill("char", .5) + box(None, None, 4, 4, "steel", 0)
    hcyl(b, "x", (32, 87), 5, 21, 43, wrap, (cap, cap), n=8)
    for x in (18, 43):
        b.box((x, 27, 83), (x + 3, 35, 91), DK_TANK, up=fill("char", .8), only=FACES)
    b.box((26, 20, 92), (38, 26, 95), fill("char", .4), south=fill("char", .5) + box(2, 1, 8, 4, "ink") + box(3, 1, 1, 4, "steel", .8) + box(8, 1, 1, 4, "steel", .8) + box(5, 2, 2, 2, "steel", -.6), only=FACES)
    b.box((30, 11, 92), (34, 15, 95), fill("steel", -.8), up=fill("steel", 0) + box(1, 1, 2, 1, "ink"), only=FACES)
    for x in (20, 41):
        b.box((x, 22, 92), (x + 3, 25, 93), fill("char", .3), south=fill("char", .3) + light(1, 1, 1, 1, "red", 0), only=FACES)
    for x in (10, 54):
        pipe_ = fill("rust", -.7) + hseam(2, 10) + smudge(20, 0, 60, 6, -1.8)
        vcyl(b, (x, 87), 5, 27, 38, pipe_, n=8)
        core(b, "y", (x, 87), 27, 38, "rust")
        octagon(b, "up", (x, 87), 5, 38, "rust", -.6)
        b.box((x - 2, 38, 85), (x + 2, 41, 89), fill("rust", -1), up=fill("rust", -.4) + box(1, 1, 2, 2, "ink", 0), only=FACES)
    for x, z in ((6, 32), (57, 32), (6, 78), (57, 78)):
        eye(b, x, 37, z)


# ---- blade --------------------------------------------------------------------------
def blade(m):
    """A push-blade carried high, on two arms and a lift ram."""
    p = m.part("blade", anim=anim("swing", (32, 11, 18), (1, 0, 0), "progress", scale=-14))
    worn = Paint(lambda f: [f.set(x, y, T("steel", 1.5 * (painters.noise(x, y * .35, 6, 6) - .5) + .7 * (h01(x, 0, 8) - .5) + .1 * y - .4)) for y in range(f.h) for x in range(f.w)] and None)   # scoured bright toward the edge
    back = fill("drab", -.4) + bolts(y=1, pitch=6)
    t = (-1, 0, 0)
    ends = hazard(0, 0, 9, 40, 4) + hazard(53, 0, 9, 40, 4)
    for (z0, y0), (z1, y1), front in (((6, 20), (2, 27), D_TANK + ends + bolts(y=1, pitch=6)), ((6, 11), (6, 20), D_TANK + ends + smudge(31, 9, 34, 7, -.2, "steel")), ((2, 4), (6, 11), worn)):
        dy, dz = y1 - y0, z1 - z0
        L = (dy * dy + dz * dz) ** .5
        sheet(p, (32, (y0 + y1) / 2, (z0 + z1) / 2 + .5), t, (0, dy / L, dz / L), 62, round(L) + 1, front, back)
    p.box((1, 2, 1), (63, 5, 3), fill("steel", .3), north=fill("steel", .8) + bolts(y=1, pitch=8, d=-2))
    p.box((1, 26, 1), (63, 28, 3), fill("drab", .5))
    for x in (0, 62):
        p.box((x + (x == 0), 4, 1), (x + 1 + (x == 0), 27, 8), D_TANK + bolts(y=2, pitch=3) + bolts(y=-4, pitch=3), only=("east", "west", "south"))
    p.box((4, 12, 7), (60, 17, 10), fill("drab", -.1) + bolts(y=1, pitch=7), only=("up", "south", "east", "west"))
    for x in (12, 49):
        p.box((x, 5, 6), (x + 3, 25, 9), fill("drab", 0), only=("up", "south", "east", "west"))
    for x in (21, 39):
        p.box((x, 9, 9), (x + 4, 14, 18), DK_TANK + bolts(y=1, pitch=4), only=("up", "east", "west"))
    for x in (27, 34):                                     # lift rams: a bright rod out of a dark barrel
        p.box((x, 20, 8), (x + 3, 23, 13), fill("steel", -.5), up=fill("steel", .3), only=("up", "east", "west"))
        p.box((x - 1, 19, 13), (x + 4, 24, 19), DK_TANK, up=fill("char", .7), only=("up", "north", "east", "west"))


# ---- turret -------------------------------------------------------------------------
def turret(m):
    t = m.part("turret", anim=anim("swing", (*TC[:1], 0, TC[1]), (0, -1, 0), "aim", scale=360))
    cx, cz = TC
    vcyl(t, TC, 17, 37, RING, fill("steel", -.9) + slots((.7, -1.4), "v"), n=8)
    lower = shade(0, -2, 60, 2, -.8)
    cheek = D_TANK + bolts(y=1, pitch=4) + bolts(y=-4, pitch=4) + lower
    for a in (45, -45):
        t.box((24, RING, 31), (40, 52, 42), D_TANK, north=cheek, up=fill("drab", .3) + bolts(y=1, pitch=4), only=("north", "up"), rot=("y", a, (cx, RING, cz)))
    t.box((24, RING, 31), (40, 53, 42), D_TANK, north=fill("drab", -.6), up=D_TANK + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4) + smudge(8, 0, 9, 4, -.8), only=("north", "up", "east", "west"))
    num = D_TANK + bolts(y=1, pitch=6) + lower
    roof = D_TANK + vseam(18, y0=3) + door(3, 6, 12, 12) + text("04", 7, 20, d=0) + smudge(28, 14, 12, 12, -.7) + bolts(y=-3, pitch=6)
    t.box((13, RING, 42), (51, 53, 70), D_TANK, north=D_TANK, up=roof, south=num + vseam(18), only=FACES,
          east=num + text("04", 9, 5) + box(-3, 5, 5, 4, "drab", -1) + box(-4, 6, 3, 2, "steel", -.4),
          west=num + text("04", 11, 5) + box(3, 5, 5, 4, "drab", -1) + box(4, 6, 3, 2, "steel", -.4))
    # commander's cupola: a glass block in every face, a domed lid
    glass = Paint(lambda f: [f.set(x, y, ("glass", 2 + (y == 1) + (x % 6 == 2)) if 1 <= x % 6 < 5 else T("drab", -.6)) for y in (1, 2) for x in range(f.w)] and None)
    vcyl(t, (41, 56), 7, 53, 57, D_TANK + glass, n=8)
    octagon(t, "up", (41, 56), 7, 57, "drab", .8)
    t.box((37, 57, 52), (45, 58, 60), fill("drab", .4), up=fill("drab", .9) + shade(0, 6, 8, 1, -1), only=FACES).clean = True
    # searchlight over the gun, vent, eyes, aerial
    t.box((15, 53, 44), (21, 59, 49), D_TANK, north=D_TANK + frame("drab", .4, 1) + light(1, 1, 4, 4, "sodium", 1), only=FACES)
    t.box((29, 53, 62), (34, 56, 67), fill("drab", .2), up=fill("drab", .7) + box(None, None, 3, 3, "char", 0), only=FACES)
    for x, z in ((14, 60), (49, 47), (31, 34)):
        eye(t, x, 53, z)
    # stowage behind: a bin and a rolled sheet
    bn = D_TANK + frame("drab", .4, 1) + hseam(3) + box(4, 2, 2, 3, "steel", -.2) + box(-4, 2, 2, 3, "steel", -.2)
    t.box((14, 42, 70), (33, 51, 76), bn, up=fill("drab", .4) + bolts(y=1, pitch=5), only=FACES)
    t.box((34, 44, 70), (50, 50, 75), canvas(0, 8), up=canvas(.6, 8), only=FACES)
    t.box((34, 42, 70), (50, 43, 76), DK_TANK, only=FACES)
    t.box((15, 53, 66), (18, 56, 69), fill("char", .3), only=FACES)
    t.box((16, 56, 67), (17, 80, 68), fill("char", -.6), only=FACES[1:], solid=False)


def gun(m):
    y, z = GUN
    g = m.part("gun", parent="turret", anim=anim("swing", (32, y, z), (1, 0, 0), "aim", scale=0, offset=3))
    hcyl(g, "x", (y, z), 7, 22, 42, lambda k: ("drab", 1.3 if k in (2, 17) else .8 if k in (0, 19) else .1), n=8)
    for x, d in ((22, "west"), (42, "east")):                # flat ends, a trunnion boss on each
        octagon(g, d, (y, z), 7, x, "drab", -.2)
        x0 = x - 1 if d == "west" else x
        g.box((x0, y - 2, z - 2), (x0 + 1, y + 2, z + 2), fill("drab", .5), **{d: fill("drab", .5) + box(None, None, 2, 2, "char", 0)}, only=FACES)
    hcyl(g, "z", (y, 32), 5, 15, 26, lambda k: ("drab", (.8 if k in (0, 9) else -1.2 if k in (1, 8) else .1)), n=8)
    octagon(g, "north", (32, y), 5, 15, "drab", .3)
    core(g, "z", (y, 32), 15, 26, "drab")
    r = m.part("barrel", parent="gun", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=7, rate=1, wave="tri"))
    hcyl(r, "z", (y, 32), 4, -2, 16, lambda k: ("char", .9 if k in (6, 7) else .3), n=8)
    octagon(r, "north", (32, y), 5, -7, "steel", 0)          # a bright worn lip round a very large bore
    bore = Paint(lambda f: disc_tank(f, ((3.4, "ink", 0),)))
    r.box((29, y - 3, -8), (35, y + 3, -7), None, north=bore, solid=False).facet = "lrtb"
    hcyl(r, "z", (y, 32), 5, -7, -2, lambda k: ("char", 1.1 if k == 0 else -.9 if k == 4 else .4), n=8)
    octagon(r, "south", (32, y), 5, -2, "char", -.6)
    core(r, "z", (y, 32), -7, -2, "char")


def tank():
    m = Model("tank", (2, 3), "none", res=32, contact=0, pose={"aim": 0, "work": 0, "progress": 0})
    b = m.part("body")
    hull(m, b)
    tracks(m, b)
    blade(m)
    turret(m)
    gun(m)
    return m


MODELS = {
    "car": car,
    "tank": tank,
}
