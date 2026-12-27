"""Roboport: a transportable helideck set on its own hangar. Four roller doors
at the ground, a control room with canted glass, a deck with an open lift; at
each corner a charging pad on a jacked column. The same from every side; from
above a pale octagon with a lit eye between four dark discs."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint, at, emit
from painters import (T, add, bars, bolts, box, brushed, castings, fill, frame, hazard, hseam, light, louvre, pocket, porcelain,
                      shade, slots, text, vseam)
from shapes import bar, cone, jack, ladder_at, lug, pipe, round_cap, sheet, skid, vcyl

painters.ERA["roboport"] = painters.LATE
C = (64, 64)
PADS = ((21, 21), (107, 21), (107, 107), (21, 107))
DECK, PAD = 68, 52                                # the two landing levels
HOLE = 13                                         # half the lift opening
cr = lambda d=.0: fill("cream", d + 1.1)           # noqa: E731


def octo(x, y, n=8):
    return max(abs(x * math.cos(math.pi * k / n * 2) + y * math.sin(math.pi * k / n * 2)) for k in range(n // 2))


def deck(f):
    """Cream plates, a dark landing circle, tape and a coaming round the open lift."""
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            r, o, q = math.hypot(x, y), octo(x, y), max(abs(x), abs(y))
            if o > 36.2 or q < HOLE:
                f.set(i, j, None)
                continue
            t = T("cream", 1.75)
            if min(abs(abs(x) - 22), abs(abs(y) - 22)) < .6:
                t = T("cream", .4)
            if 25 <= r < 32:
                t = T("graphite", 1.2)
                if 27.4 <= r < 29.6:
                    t = T("stencil", 1.5)
            if o > 34:
                t = T("graphite", 1.6)
            if q < HOLE + 3:
                t = T("safety", .5) if int((i + j) // 4) % 2 else T("ink")
            if q < HOLE + 1:
                t = T("stainless", .8)
            f.set(i, j, t)
    for k in range(8):                              # flush edge lights
        a = math.tau * (k + .5) / 8
        i, j = int(c + 34.6 * math.sin(a)), int(c + 34.6 * math.cos(a))
        f.rect(i - 1, j - 1, 2, 2, ("go", 0, 1))


def pad(f):
    """A charging pad: cream rim, dark tread, a lit ring, four copper contacts."""
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            r = math.hypot(x, y)
            t = T("cream", 1.75 if min(abs(abs(x) - abs(y)), abs(x), abs(y)) > .6 else .4) if r > 16.6 else T("graphite", .2 if r > 15.6 else 1.6 if (i + 2 * (j // 2 % 2)) % 4 == 0 and j % 2 == 0 else .9)
            if 12 <= r < 13.4 and min(abs(x), abs(y)) > 2:
                t = ("cold", 5, 1)
            if 6 < r < 14.6 and min(abs(x), abs(y)) < 1.1:
                t = T("copper", .6)
            f.set(i, j, t)


def hangar(f):
    """Looking in past the shutter: lit racks of folded robots."""
    for j in range(f.h):
        for i in range(f.w):
            f.set(i, j, ("room", (4 if j < 12 else 3 if j < 14 + i % 14 // 6 else 2 if j < 28 else 1), 1))
    for y in (14, 28):                              # two shelves in sight, one behind the shutter
        for k in range(3):
            x = 2 + k * 14
            f.rect(x + 2, y - 7, 8, 5, T("graphite", 1)), f.rect(x + 3, y - 7, 6, 2, T("cream", 2.2))
            f.rect(x, y - 6, 12, 1, T("graphite", .5)), f.rect(x, y - 8, 4, 1, T("steel", 1)), f.rect(x + 8, y - 8, 4, 1, T("steel", 1))
            f.rect(x + 5, y - 4, 2, 1, ("go" if (k + y) % 3 else "amber", 0, 1))
        f.rect(0, y - 1, f.w, 1, T("graphite", 1.6)), f.rect(0, y, f.w, 1, T("graphite", -1))
    for x in (0, 14, 28, f.w - 1):
        f.rect(x, 0, 1, f.h, T("graphite", .6))


def shutter(f):
    for j in range(f.h):
        for i in range(f.w):
            f.set(i, j, T("stainless", (.7, 0, -1)[j % 3]))
    f.rect(0, f.h - 3, f.w, 3, T("graphite", 0))
    hazard(0, f.h - 3, f.w, 3, 3)(f)


def glass(f):
    """Canted control-room glazing, lit from inside, consoles along the sill."""
    for j in range(f.h):
        for i in range(f.w):
            edge = j < 1 or j >= f.h - 1 or i % 9 == (f.w // 2) % 9
            f.set(i, j, T("graphite", 1) if edge else ("glass", 5 if 3 <= (i + 2 * j) % 31 < 6 else 4 if j < 4 else 3) if j < f.h - 6 and not (j == 2 and i % 9 in (2, 3, 4, 5)) else ("room", 4, 1) if j < 4 else ("cold", 4 if (i // 3) % 3 else 2, 1) if j < f.h - 3 else T("graphite", 0))


def net(f):
    """The safety net round a helideck."""
    for j in range(f.h):
        for i in range(f.w):
            on = j == 0 or i in (0, f.w - 1) or i % 10 == 5 or (i + j) % 3 == 0
            f.set(i, j, T("steel" if j == 0 else "graphite", 1.2 if j == 0 else 2) if on else None)


def roboport():
    m = Model("roboport", (4, 4), "none", res=32, contact=0, pose={"work": .55})
    b = m.part("body")
    gr = fill("graphite", 1)
    # base: a skid, and an outrigger to the jack under every pad
    pk = pocket(12, -23, y=1, h=4, c="cream")
    skid(b, (28, 28), (100, 100), 0, 6, "graphite", up=fill("graphite", 1.3) + hazard(None, 0, 40, 4) + hazard(None, -1, 40, 4) + hazard(0, None, 4, 40) + hazard(-1, None, 4, 40), ns=pk, ew=pk, d=1)
    for k, (x, z) in enumerate(PADS):
        ang = (45, -45, 45, -45)[k]
        far = k in (0, 1)
        lo, hi = ((60, 3, 3), (68, 10, 22)) if far else ((60, 3, 106), (68, 10, 125))
        b.box(lo, hi, gr + shade(0, 1, 60, 4, -.7), solid=False, rot=("y", ang, (64, 3, 64)))
        jack(b, x, z, 12, 7, "char")
        b.box((x - 4, 12, z - 4), (x + 4, 41, z + 4), None, side=cr(-.6), only=("north", "south", "east", "west"), solid=False).raw = True
        vcyl(b, (x, z), 5, 12, 41, cr(.1) + hseam(5, 22) + box(0, 14, 80, 3, "graphite", 1.2), gr, n=8, rim=False)
        b.box((x - 8, 41, z - 8), (x + 8, 47, z + 8), gr + bolts(y=2, pitch=4))
        for q in range(4):                          # raking props to the rim
            a = math.tau * q / 4
            bar(b, (x + 5 * math.sin(a), 27, z + 5 * math.cos(a)), (x + 16 * math.sin(a), 47, z + 16 * math.cos(a)), fill("stainless", .3), 2)
        # the pad
        vcyl(b, (x, z), 20, 47, PAD, cr(.5) + box(0, 3, 200, 2, "graphite", 1), Paint(pad), rim=False)
        b.box((x - 20, 47, z - 20), (x + 20, 48, z + 20), None, down=round_cap(gr + bars(1, 5, 5, 1, 1), 20.2), solid=False).facet = "lrtb"
        # charging post: an insulator and its copper head
        vcyl(b, (x, z), 3, PAD, PAD + 7, porcelain(), n=8)
        b.box((x - 3, PAD + 7, z - 3), (x + 3, PAD + 8, z + 3), fill("stainless", 0))
        b.box((x - 2, PAD + 8, z - 2), (x + 2, PAD + 12, z + 2), fill("copper", .4) + shade(0, 0, 4, 1, .8))
        # its charger, bolted to the hangar side of the column
        sx, sz = (1 if x < 64 else -1), (1 if z < 64 else -1)
        cx, cz = x + 9 * sx, z + 9 * sz
        b.box((cx - 5, 10, cz - 5), (cx + 5, 28, cz + 5), cr(-.2) + louvre(2, 9, 6, 6) + light(2, 3, 4, 2, "cold", 5), up=gr)
    # hangar module: four corner posts of folded sheet, a lintel and a roller door on every side
    face = cr(.2) + hseam(4, 26) + castings("graphite", 1, 6)
    marks = {("sw", "south"): text("RP", 2, 10, "ink"), ("ne", "north"): text("RP", 2, 10, "ink"),
             ("se", "south"): text("21T", 1, 10, "ink"), ("nw", "north"): text("21T", 1, 10, "ink"),
             ("ne", "east"): text("RP", 2, 10, "ink"), ("sw", "west"): text("RP", 2, 10, "ink")}
    for n, x, z in (("nw", 32, 32), ("ne", 84, 32), ("sw", 32, 84), ("se", 84, 84)):
        b.box((x, 6, z), (x + 12, 44, z + 12), face, **{d: face + p for (c, d), p in marks.items() if c == n})
    b.box((40, 6, 40), (88, 44, 88), cr(-1), side=at(4, 6, 40, 32, Paint(hangar)))
    lint = cr(.3) + light(None, 4, 24, 2, "room", 4) + shade(0, 0, 40, 1, .5)
    roof = cr(.3) + vseam(10, 53) + hseam(10, 53) + frame("graphite", 1.2, 2)
    b.box((44, 38, 32), (84, 44, 96), lint), b.box((32, 38, 44), (96, 44, 84), lint)
    b.box((32, 44, 32), (96, 45, 96), cr(.6), up=roof)
    for lo, hi, s in (((44, 28, 93), (84, 38, 94), "ns"), ((44, 28, 34), (84, 38, 35), "ns"), ((93, 28, 44), (94, 38, 84), "ew"), ((34, 28, 44), (35, 38, 84), "ew")):
        b.box(lo, hi, gr, only=("north", "south", "down") if s == "ns" else ("east", "west", "down"), side=Paint(shutter), solid=False)
    # control room
    cone(b, C, 30, 30, 45, 50, cr(.3) + hseam(1), n=8)
    cone(b, C, 29, 34, 50, 62, Paint(glass), n=8)
    # the deck, its edge beam, its net
    cone(b, C, 36, 36, 62, DECK, cr(.5) + box(0, 4, 60, 2, "graphite", 1.4) + bolts(y=1, pitch=6, start=3), n=8)
    q = b.box((28, DECK - 1, 28), (100, DECK, 100), None, up=Paint(deck), solid=False)
    q.facet = "lrtb"
    b.box((28, 62, 28), (100, 63, 100), None, down=round_cap(fill("graphite", 1) + vseam(18, 36, 54) + hseam(18, 36, 54) + light(None, 4, 12, 2, "room", 4) + light(None, -4, 12, 2, "room", 4), 36.2, 8), solid=False).facet = "lrtb"
    for k in range(8):
        a = math.tau * k / 8
        e, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
        u = (e[0] * .9, .436, e[2] * .9)
        sheet(b, (64 + e[0] * 38.6, 66.6, 64 + e[2] * 38.6), t, u, 31, 6, Paint(net), Paint(net))
    # lift shaft: lit walls down to the hangar
    wall = Paint(lambda f: [f.set(i, j, ("room", 3, 1) if j % 6 == 3 and 2 < i < f.w - 3 else T("stainless", -.4 - j * .06) if i % 13 else T("graphite", .5)) for j in range(f.h) for i in range(f.w)] and None)
    h = HOLE
    for lo, hi, d in (((64 - h - 1, 46, 64 - h), (64 - h, 67, 64 + h), "east"), ((64 + h, 46, 64 - h), (64 + h + 1, 67, 64 + h), "west"),
                      ((64 - h, 46, 64 - h - 1), (64 + h, 67, 64 - h), "south"), ((64 - h, 46, 64 + h), (64 + h, 67, 64 + h + 1), "north")):
        b.box(lo, hi, None, **{d: wall}, solid=False).raw = True
    b.box((64 - h, 45, 64 - h), (64 + h, 46, 64 + h), None, up=Paint(lambda f: [f.set(i, j, ("room", 3 if i % 5 and j % 5 else 2, 1)) for j in range(f.h) for i in range(f.w)] and None), solid=False)
    # lift: a platform with a folded robot on it
    L = m.part("lift", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=14, rate=1, wave="tri"))
    L.box((52, 50, 52), (76, 52, 76), fill("graphite", .5), up=fill("graphite", 1.5) + frame("safety", .4, 2))
    L.box((59, 54, 58), (69, 59, 70), gr + box(0, 0, 12, 2, "cream", 1.2) + light(None, 3, 2, 1, "go", 0), up=cr(.9) + box(None, None, 4, 6, "graphite", 1))
    L.box((60, 52, 57), (68, 54, 71), fill("graphite", .3))
    for x in (56, 72):
        for z in (57, 71):
            L.box((x - 4, 59, z - 4), (x + 4, 60, z + 4), None, up=round_cap(fill("steel", .6) + box(3, 3, 2, 2, "graphite", 0), 4, 8), down=round_cap(fill("steel", -1), 4, 8), solid=False)
            L.box((x - 1, 57, z - 1), (x + 1, 59, z + 1), fill("graphite", 1), only=("north", "south", "east", "west"))
    # aerodrome beacon on a lattice mast, with its sock
    lat = Paint(lambda f: [f.set(i, j, T("stainless", .8 if i in (0, f.w - 1) else .2) if i in (0, f.w - 1) or j % 9 == 0 or i == (j % 9) - 1 and j // 9 % 2 or i == f.w - (j % 9) and not j // 9 % 2 else None) for j in range(f.h) for i in range(f.w)] and None)
    b.box((60, DECK, 28), (68, 118, 36), None, side=lat, only=("north", "south", "east", "west"), solid=False)
    b.box((59, 118, 27), (69, 120, 37), cr(.3))
    s = m.part("beacon", anim=anim("spin", (64, 0, 32), (0, 1, 0), "work", scale=360, rate=1))
    s.box((62, 120, 30), (66, 122, 34), fill("stainless", 0))      # a barrel with a lens at each end, white and green
    s.box((61, 122, 26), (67, 128, 38), fill("graphite", 1) + vseam(3, 8), south=fill("graphite", 0) + light(1, 1, 4, 4, "cold", 6), north=fill("graphite", 0) + light(1, 1, 4, 4, "go", 0), up=cr(.6) + vseam())
    for k, (w, d) in enumerate(((3, 1.0), (3, 0), (2, 1.0), (2, 0))):      # the sock, in bands, drooping
        x = 69 + 5 * k
        b.box((x, 110 - k, 32 - w), (x + 5, 110 - k + 2 * w, 32 + w), fill("orange", .8) if d else fill("stencil", 1.2))
    # a ladder from the ground to the deck edge, and the eyes it is lifted by
    ladder_at(b, (97, 6, 84), (98, 72, 90), "safety", 0)
    for x, z in ((34, 34), (92, 34), (34, 92), (92, 92)):
        lug(b, x + 1, 45, z, "x", "stainless", .3, 4)
    return m


def models():
    return [roboport()]
