"""Roboport A, the landing port. One low deck on four jacked legs: four lanes
painted in from the edges, a wound copper charging coil on each corner lobe, an
open dock in each side with a robot on its sliding tray and more racked behind,
and one slim comms mast in the middle. The same from every side."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint, at, emit
from painters import (T, add, bars, bolts, box, castings, door, fill, frame, hazard, hseam, light, louvre, pocket, shade, text, vseam)
from shapes import FACES, annulus, cone, jack, lug, ring_, round_cap, sheet, skid, vcyl

painters.ERA["roboport"] = painters.LATE
C = (64, 64)
Q = ((24, 24), (104, 24), (104, 104), (24, 104))  # the four coils, on lobes of the deck
LOBE, EDGE, DECK = 22, 48, 43                      # lobe radius, half the deck's square, its height
SIDES = FACES[1:]
cr = lambda d=.0: fill("cream", d + 1.1)           # noqa: E731
gr = fill("graphite", 1)


def inside(x, y):
    """On the deck: a square, with a sixteen-sided lobe at every corner."""
    a, b = abs(x) - 40, abs(y) - 40
    return max(abs(x), abs(y)) < EDGE or max(a * math.cos(math.tau * k / 16) + b * math.sin(math.tau * k / 16) for k in range(16)) < LOBE + .1


def deck(f):
    for j in range(128):
        for i in range(128):
            x, y = i - 63.5, j - 63.5
            if not inside(x, y):
                f.set(i, j, None)
                continue
            u, v = max(abs(x), abs(y)), min(abs(x), abs(y))     # out along the lane, and across it
            t = T("cream", 1.7)
            if u % 24 < 1 or v % 24 < 1 and v > 20:
                t = T("cream", .7)
            if v < 17:                                          # the lane: dark tread
                t = T("graphite", 1.7 if (i + 2 * (j // 2 % 2)) % 4 == 0 and j % 2 == 0 else 1.2)
                if 15 <= v < 16:
                    t = T("stencil", 1.5)
                r = math.hypot(u - 28, v)                       # touchdown circle
                if 9.6 <= r < 12.2:
                    t = T("stencil", 1.8)
                if r < 9.6:
                    t = T("graphite", .6)
                if (v < 1 and r < 6) or (abs(u - 28) < 1 and r < 6):
                    t = T("stencil", 1.8)
                if u > 40.5 and r > 13 and (u + v) % 5 < 2.2 and v < 14:
                    t = T("stencil", 1.6)                       # chevrons pointing in
            if u > EDGE - 2 and v < 20:
                t = T("safety", .6) if int(i + j) // 3 % 2 else T("ink")
            if not all(inside(x + a, y + b) for a, b in ((1.6, 0), (-1.6, 0), (0, 1.6), (0, -1.6))) and v >= 20:
                t = T("graphite", 1.4)
            f.set(i, j, t)
            if 18 <= v < 20 and int(u) in (22, 23, 34, 35, 44, 45):
                f.set(i, j, ("go", 0, 1) if u > 40 else ("cold", 6, 1))


def under(f):
    for j in range(128):
        for i in range(128):
            x, y = i - 63.5, j - 63.5
            u, v = max(abs(x), abs(y)), min(abs(x), abs(y))
            t = T("graphite", 1.6 if u % 12 < 1 or v % 12 < 1 else .9)
            if 34 < u < 38 and v < 16:
                t = ("room", 4, 1)
            f.set(i, j, t if inside(x, y) else None)


def wound(f):
    """Round turns of copper tube, held clear of the deck; light shows under them."""
    for j in range(f.h):
        for i in range(f.w):
            f.set(i, j, T("copper", (2.4, .7, -2.4)[j % 3]))
    f.rect(0, 7, f.w, 1, T("copper", -1.5))
    f.rect(0, 8, f.w, f.h - 8, None)


def bore(f):
    """The inside of the ring: a lit band under the turns, seen through the gap."""
    wound(f)
    f.rect(0, 7, f.w, 4, ("cold", 5, 1))


def spiral(f):
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            r = math.hypot(x, y)
            t = T("copper", (.6, 2.3, -2.2)[int(r - 10) % 3])
            if min(abs(x), abs(y)) < 1.6:
                t = T("steel", 1.5) if int(r) in (11, 15) and min(abs(x), abs(y)) < 1 else T("graphite", 1.3)
            f.set(i, j, t)


def well(f):
    """Bottom of the coil: a ferrite plate, its spokes and a lit ring."""
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            r = math.hypot(x, y)
            f.set(i, j, ("cold", 4, 1) if r > 8 else T("stainless", .4) if r < 3 else T("graphite", 1.6 if min(abs(x), abs(y)) < 1 else .5))


def racks(f):
    """The back of a dock: lit, with robots stowed on edge and their chargers."""
    for j in range(f.h):
        for i in range(f.w):
            f.set(i, j, ("room", 3 if j < 5 else 2 if j < 14 else 1, 1))
    for x in range(0, f.w, 13):
        f.rect(x, 0, 1, f.h, T("graphite", .8))
    for k in range(3):
        x = 2 + 13 * k
        f.rect(x, 16, 10, 7, T("graphite", .8)), f.rect(x + 1, 16, 8, 2, T("cream", 2)), f.rect(x + 4, 20, 2, 1, ("go", 0, 1))
        f.rect(x, 25, 10, 1, T("steel", 1))
    f.rect(0, 13, f.w, 2, T("graphite", 1.2))


def rotors(d):
    """Four guarded rotors on two arms, as one sheet."""
    def fn(f):
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                x, y = abs(i + .5 - c), abs(j + .5 - c)
                r = math.hypot(x - c + 4, y - c + 4)
                f.set(i, j, T("cream", d + 1.3) if 3 < r <= 4.1 else T("steel", d + 1.4) if r < 1 else T("graphite", d) if r <= 3 else T("graphite", 1.8) if abs(x - y) < 1.2 and x < c - 4 else None)
    return Paint(fn)


def robot(p, x, y, z):
    lid = cr(.9) + box(None, None, 4, 4, "graphite", 1) + light(None, 1, 2, 1, "go", 0)
    p.box((x - 5, y, z - 5), (x + 5, y + 5, z + 5), None, side=gr + box(0, 0, 10, 2, "cream", 1.8) + light(None, 3, 2, 1, "cold", 6), up=lid)
    q = p.box((x - 10, y + 3, z - 10), (x + 10, y + 4, z + 10), None, up=rotors(.6), down=rotors(-.5), solid=False)
    q.facet = "lrtb"


def roboport():
    m = Model("roboport", (4, 4), "none", res=32, contact=0, pose={"work": .42})
    b = m.part("body")
    # base skid, and a jacked leg out under every lobe
    pk = pocket(14, -25, y=1, h=3, c="cream")
    skid(b, (22, 22), (106, 106), 3, 6, "graphite", up=fill("graphite", 1.4), ns=pk, ew=pk, d=1)
    for k, (x, z) in enumerate(((13, 13), (115, 13), (115, 115), (13, 115))):
        sx, sz = (1 if x < 64 else -1), (1 if z < 64 else -1)
        jack(b, x, z, 9, 6, "char")
        b.box((x - 5, 9, z - 5), (x + 5, 36, z + 5), cr(0) + hseam(6) + box(0, 10, 10, 3, "graphite", 1.2) + bolts(y=2, pitch=3))
        lo, hi = sorted((x + 5 * sx, x + 14 * sx)), sorted((z - 3, z + 3))
        b.box((lo[0], 28, hi[0]), (lo[1], 33, hi[1]), gr, only=("north", "south", "down", "up"), solid=False)
        lo, hi = sorted((z + 5 * sz, z + 14 * sz)), sorted((x - 3, x + 3))
        b.box((hi[0], 28, lo[0]), (hi[1], 33, lo[1]), gr, only=("east", "west", "down", "up"), solid=False)
        # power module: feeds the coil above it, walls the docks either side
        a, c = (22, 44) if x < 64 else (84, 106), (22, 44) if z < 64 else (84, 106)
        out = cr(.3) + hseam(5) + door(4, 1, 14, 25, vent=9) + light(9, 13, 3, 1, "go", 0)
        lab = cr(.3) + hseam(5) + castings("graphite", 1, 5) + text("RP", 8, 9, "ink") + bars(3, 7, 17, 2, 6, 1, "ink")
        wall = cr(-.6) + vseam(7, 14) + light(None, 2, 18, 1, "room", 4)
        ns, ew = ("north", "south") if z < 64 else ("south", "north"), ("west", "east") if x < 64 else ("east", "west")
        b.box((a[0], 9, c[0]), (a[1], 36, c[1]), None, **{ns[0]: lab if k % 2 else out, ew[0]: out if k % 2 else lab, ns[1]: wall, ew[1]: wall})
    b.box((44, 9, 44), (84, 36, 84), None, side=Paint(racks))
    # the deck: one sheet of plate, its edge beam, its lit underside
    b.box((0, DECK - 1, 0), (128, DECK, 128), None, up=Paint(deck), solid=False).facet = "lrtb"
    b.box((0, 36, 0), (128, 37, 128), None, down=Paint(under), solid=False).facet = "lrtb"
    b.box((17, 37, 17), (111, 42, 111), None)
    rim = cr(.6) + box(0, 5, 200, 2, "graphite", 1.3)
    lip = rim + light(3, 2, 3, 1, "go", 0) + light(-3, 2, 3, 1, "go", 0) + text("DOCK", 13, 0, "ink")
    b.box((44, 36, 16), (84, DECK, 112), None, north=lip, south=lip, solid=False)
    b.box((16, 36, 44), (112, DECK, 84), None, east=lip, west=lip, solid=False)
    for x, z in Q:
        keep = [i for i in range(16) if max(abs(x - 64 + 21 * math.sin(math.tau * i / 16)), abs(z - 64 + 21 * math.cos(math.tau * i / 16))) > EDGE - 2]
        cone(b, (x, z), LOBE, LOBE, 36, DECK, lambda i: rim + (light(None, 2, 2, 1, "cold", 6) if i % 2 == 0 else fill("cream", 1.7) + box(0, 5, 200, 2, "graphite", 1.3)), only=keep)
        # the charging coil: bar copper wound in a ring round a lit well
        n = 12
        cone(b, (x, z), 17, 17, DECK, DECK + 11, lambda i: Paint(wound) + (box(None, 0, 3, 11, "graphite", 1.4) if i % 3 == 0 else fill_none), n=n)
        cone(b, (x, z), 10, 10, DECK, DECK + 11, None, n=n, inside=Paint(bore))
        annulus(b, (x, z), 17, 10, DECK + 10, Paint(spiral), n=n)
        b.box((x - 10, DECK, z - 10), (x + 10, DECK + 1, z + 10), None, up=round_cap(Paint(well), 10, n), solid=False).facet = "lrtb"
    g = m.part("charge", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=7, rate=2, wave="tri"))
    for x, z in Q:                                  # the field: a lit ring that climbs the well
        annulus(g, (x, z), 8, 5, DECK + 2, emit(Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 5, 1)))), n=12)
    # docks: a shelf of stowed robots, and a tray that runs out with one on it
    for d, (ux, uz) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
        def place(u, v, ux=ux, uz=uz):
            return 64 + u * ux - v * uz, 64 + u * uz + v * ux

        def slab(p, u0, u1, v, y0, y1, **kw):
            (a, c), (e, g_) = place(u0, -v), place(u1, v)
            p.box((min(a, e), y0, min(c, g_)), (max(a, e), y1, max(c, g_)), gr, **kw)
        slab(b, 20, 40, 20, 22, 23, up=gr, solid=False)
        for v in (-10, 10):
            robot(b, *[place(30, v)[0], 23, place(30, v)[1]])
        t = m.part("tray%d" % d, anim=anim("slide", (0, 0, 0), (ux, 0, uz), "work", scale=14, rate=1, wave="tri"))
        slab(t, 26, 50, 11, 10, 12, side=fill("stainless", .3), up=fill("graphite", 1.6) + frame("safety", .5, 2))
        x, z = place(39, 0)
        robot(t, x, 13, z)
        t.box((x - 3, 12, z - 3), (x + 3, 13, z + 3), fill("copper", .5))
    # the mast: one tube, a tier of sector panels, a crossarm of whips
    vcyl(b, C, 10, DECK, DECK + 6, cr(.3) + light(None, 2, 200, 1, "cold", 5), cr(.6) + bolts(y=3, pitch=4), n=8, rim=False)
    st = fill("stainless", .4) + Paint(lambda f: [add(f, 1, j, 1.2) or add(f, f.w - 2, j + 2, 1.2) for j in range(3, f.h, 5)] and None)
    b.box((61, 49, 61), (67, 80, 67), st + box(None, 0, 2, 40, "graphite", 1))       # step pegs, and the feeders up its face
    b.box((62, 80, 62), (66, 108, 66), st)
    face = fill("white", 1.4) + hseam(2, -4) + box(None, -1, 3, 2, "graphite", 1)
    for y, h, r, turn in ((62, 22, 7, 0), (88, 14, 6, 45)):       # sector panels: tall slim radomes on stand-off brackets
        with b.rotated("y", turn, (64, y, 64)):
            for lo, hi in (((61, y, 64 - r - 3), (67, y + h, 64 - r)), ((61, y, 64 + r), (67, y + h, 64 + r + 3)),
                           ((64 - r - 3, y, 61), (64 - r, y + h, 67)), ((64 + r, y, 61), (64 + r + 3, y + h, 67))):
                b.box(lo, hi, face, down=None, solid=False)
            for q in (y + 3, y + h - 5):
                b.box((64 - r, q, 63), (64 + r, q + 2, 65), gr, only=("north", "south"), solid=False)
                b.box((63, q, 64 - r), (65, q + 2, 64 + r), gr, only=("east", "west"), solid=False)
    arm = fill("stainless", -.2)
    b.box((46, 105, 63), (82, 106, 65), arm), b.box((63, 105, 46), (65, 106, 82), arm)
    for x, z, h in ((46, 63, 20), (81, 63, 12), (63, 46, 9), (63, 81, 16)):      # whips, each cut to its own band
        b.box((x, 103, z), (x + 1, 107 + h, z + 1), fill("stainless", 1.3) + box(0, -1, 1, 7, "graphite", 1.4), down=None)
    b.box((63, 108, 63), (65, 111, 65), Paint(lambda f: f.rect(0, 0, f.w, f.h, ("red", 0))), glow=True)
    for x, z in ((44, 44), (84, 44), (44, 84), (84, 84)):
        lug(b, x, DECK, z - 1, "x", "stainless", .3, 6)
    return m


fill_none = Paint(lambda f: None)


def models():
    return [roboport()]
