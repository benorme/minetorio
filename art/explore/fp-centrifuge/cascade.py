"""Centrifuge: a skid-mounted gas-centrifuge cascade. Eight tall slim machines
stand in a ring on one sprung base and feed one header column. Each is a sealed
stainless casing: the wound rotor turns behind its sight glasses, and the
damping wheel on the rotor's end turns in the open and is the machine's outline."""
import math
import painters
import palette
from kit import Model, anim
from kit.paint import Paint, emit
from painters import (T, add, bolts, box, brushed, chequer, fill, frame, hseam, light, pocket, shade, slots, text)
from shapes import cone, lug, round_cap, skid, vcyl

NAME = "centrifuge"
painters.ERA[NAME] = painters.LATE                      # clean, lit, hardly worn
painters.PAINT.add("uranium")                           # paints.json: the trim of everything nuclear
GLOW = ["#0a3d1a", "#0f6a2b", "#18993f", "#3fd268", "#a6f5b4"]          # the one uranium light (art/review/ITEMS.md)
palette.PALETTE.roles["light"]["glow"] = GLOW
palette.PALETTE.ramps["glow"] = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in GLOW]

C = 48
RING = [(35, 17), (61, 17), (79, 35), (79, 61), (61, 79), (35, 79), (17, 61), (17, 35)]     # clockwise from the north-west
DECK, FOOT, TOP = 20, 31, 113                           # skid deck, top of the drive cans, head of the casings
GLASS = [(37, 66), (74, 101)]                           # sight glasses, in y
OUT = [5, 3, 3, 1, 1, 7, 7, 5]                          # the gore of each casing that faces out at a corner


def casing(k):
    """One gore of a casing: stainless, sight glasses on the four square faces,
    on the others the weld, a conduit and the machine's number."""
    def gore(i):
        def fn(f):
            brushed(.2 if i % 2 else 0)(f)
            row = lambda y: TOP - 1 - y                                 # noqa: E731
            for y in (33, 70):                                          # girth welds: a bright ground bead
                for x in range(f.w):
                    add(f, x, row(y), .7), add(f, x, row(y) + 1, -1.3)
            f.rect(0, row(108), f.w, 5, T("uranium", .1)), f.rect(0, row(103), f.w, 1, T("uranium", -1.2))
            if i % 2 == 0:
                for lo, hi in GLASS:
                    for y in range(lo - 1, hi + 1):
                        for x in range(1, f.w - 1):
                            end = y in (lo - 1, hi)
                            if end and x in (1, f.w - 2):
                                continue
                            f.set(x, row(y), T("graphite", 1.5) if end else None)
            else:
                for j in range(f.h):                                    # the sky down a bright cylinder
                    add(f, 2, j, .5), add(f, 3, j, .5), add(f, f.w - 1, j, -.5)
                if i == OUT[k]:
                    text(str(k + 1), f.w // 2 - 2, row(90), "ink", 0)(f)
                    f.rect(2, row(52), 4, 5, T("ink")), f.rect(3, row(51), 2, 2, ("glow", 3, 1))       # vacuum gauge
                else:                                                   # conduit to the head bearing, clipped
                    for y in range(DECK, 103):
                        f.set(5, row(y), T("graphite", 2.6 if y % 14 else .5)), add(f, 6, row(y), -.9)
        return Paint(fn)
    return gore


def glow(y):
    """The charge glows all down the glass, hottest at the ends of each."""
    e = min(min(abs(y - a), abs(y - b)) for a, b in GLASS)
    return 3 if e < 2 else 2 if e < 11 else 1


def liner(f):
    for k in range(f.h):
        for x in range(f.w):
            f.set(x, k, ("glow", max(0, glow(TOP - 1 - k) - 1), 1))


def rotor(f):
    """The rotor: glowing between two bands of black carbon winding that climb it."""
    for k in range(f.h):
        y = FOOT + f.h - 1 - k
        for x in range(f.w):
            p = (2 * x / f.w + y / 30) % 1
            if p < .34:
                f.set(x, k, T("graphite", .2 + (.8 if .1 < p < .17 else 0)))
            else:
                f.set(x, k, ("glow", max(0, glow(y) + (1 if .56 < p < .78 and glow(y) < 3 else -1 if p < .4 or p > .94 else 0)), 1))


def rim(f):
    """Damping wheel, edge on: a machined band with strobe marks round it."""
    fill("steel", -.5)(f)
    for x in range(f.w):
        add(f, x, 0, .9), add(f, x, f.h - 1, -1.1)
        for y in (2, 3):
            if x % 8 < 4:
                f.set(x, y, T("ink"))
            else:
                add(f, x, y, .9)


def wheel(f):
    """From above: rim, six lightening holes, hub, one painted balance mark."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r, a = math.hypot(dx, dy), math.atan2(dy, dx) / math.tau * 6 % 1
            if 4.5 < r < 8.2 and .2 < a < .8:
                f.set(x, y, ("glow", 1 if 5.2 < r < 7.6 and .27 < a < .73 else 0, 1))     # the head's light through the holes
            else:
                f.set(x, y, T("steel", .4 if r > 9.5 else -.3 if r > 4.2 else .5 if r > 1.5 else -1.8))
    f.rect(int(c) - 1, 0, 2, 3, T("stencil", .4))


def shaft(f):
    fill("steel", .2)(f)
    for y in range(f.h):
        add(f, f.w - 1, y, -1.2), add(f, 0, y, .6)


def tube(m, b, k):
    """One machine: drive can, casing, and the rotor with its wheel on a bare neck."""
    x, z = RING[k]
    cone(b, (x, z), 9, 9, DECK, TOP, casing(k), n=8, inside=Paint(liner))
    b.box((x - 9, TOP - 1, z - 9), (x + 9, TOP, z + 9), None, up=round_cap(fill("stainless", .2) + bolts(y=2, pitch=5), 9.2, 8), solid=False).facet = "lrtb"
    can = fill("graphite", 1.2) + slots((0, 0, -1.1), "v") + box(0, 0, 200, 2, "graphite", 2) + box(0, -1, 200, 1, "graphite", 2)
    vcyl(b, (x, z), 11, DECK, FOOT, can, fill("graphite", 1.8) + bolts(y=1, pitch=4), n=8, rim=False)
    r = m.part("rotor%d" % (k + 1), anim=anim("spin", (x, 0, z), (0, 1, 0), "work", scale=1080 if k % 2 else -1080, offset=k * 53 % 360))
    vcyl(r, (x, z), 7, FOOT, TOP - 4, Paint(rotor), n=8)
    y = TOP + 5
    r.box((x - 3, TOP - 1, z - 3), (x + 3, y, z + 3), Paint(shaft), only=("north", "south", "east", "west"), solid=False)
    vcyl(r, (x, z), 11, y, y + 6, Paint(rim), Paint(wheel), n=8, rim=False)
    r.box((x - 12, y, z - 12), (x + 12, y + 1, z + 12), None, down=round_cap(fill("steel", -1.2), 11.5, 8), solid=False).facet = "lrtb"


def header(b):
    """The column in the middle, and a line in from every machine's neck."""
    vcyl(b, (C, C), 10, DECK, TOP + 2, fill("graphite", 1.4) + hseam(20, 50, 80), n=8)
    vcyl(b, (C, C), 14, TOP - 8, TOP + 13, fill("uranium", 0) + hseam(9) + bolts(y=2, pitch=4) + light(0, 11, 200, 3, "glow", 2), fill("graphite", .8) + emit(trefoil(3, 3, 22, "glow")), n=8, rim=False)
    p = fill("alu", .3) + shade(0, -1, 40, 1, -.8) + shade(0, 0, 40, 1, .6)
    for k in range(8):
        with b.rotated("y", 22.5 + 45 * k, (C, 0, C)):
            b.box((C - 2, TOP - 7, C + 11), (C + 2, TOP - 3, C + 26), p, only=("up", "east", "west", "down"), solid=False)


def trefoil(x, y, n, m):
    """The radiation sign, a lit lens: one blade down, n texels across."""
    def fn(f):
        for j in range(n):
            for i in range(n):
                dx, dy = i + .5 - n / 2, j + .5 - n / 2
                q, a = math.hypot(dx, dy) / n, (math.atan2(dy, dx) / math.tau + 1 / 6) * 3 % 1
                if q < .1 or .19 < q < .5 and a < .5:
                    f.set(x + i, y + j, (m, 3 if q < .1 or .28 < q < .4 else 2))
    return Paint(fn)


def port(b, d):
    """The transfer lock in the middle of a side: the same on all four. A lit
    slot over a steel sill, where a grab puts a canister down or takes one."""
    face = (fill("uranium", 0) + frame("uranium", .6, 1) + box(2, 2, 18, 8, "ink") + light(3, 3, 16, 1, "glow", 4) + light(3, 4, 16, 1, "glow", 3) + light(3, 5, 16, 2, "glow", 2) + light(3, 7, 16, 2, "glow", 1)
            + box(2, 13, 13, 7, "ink") + text("UF6", 3, 14) + light(17, 13, 2, 1, "glow", 3)
            + box(16, 15, 4, 5, "ink") + light(17, 16, 2, 1, "glow", 2))
    side, top = fill("uranium", .1) + hseam(5), fill("uranium", 0) + frame("uranium", .6, 1) + bolts(y=2, pitch=17)
    v = C - 11, C + 11
    lo, hi = {"north": ((v[0], 3), (v[1], 13)), "south": ((v[0], 83), (v[1], 93)), "west": ((3, v[0]), (13, v[1])), "east": ((83, v[0]), (93, v[1]))}[d]
    b.box((lo[0], DECK, lo[1]), (hi[0], DECK + 21, hi[1]), side, up=top, **{d: face})
    lo, hi = {"north": ((v[0] + 1, 0), (v[1] - 1, 3)), "south": ((v[0] + 1, 93), (v[1] - 1, 96)), "west": ((0, v[0] + 1), (3, v[1] - 1)), "east": ((93, v[0] + 1), (96, v[1] - 1))}[d]
    b.box((lo[0], DECK + 9, lo[1]), (hi[0], DECK + 11, hi[1]), fill("steel", -.2), up=fill("steel", .7) + slots((0, -1.4), "v" if d in ("north", "south") else "h"))


def spring(b, x, z):
    """A coil isolator under each corner: foot, spring, and the skid's own
    bracket on top of it with a lifting eye."""
    b.box((x - 8, 0, z - 8), (x + 8, 2, z + 8), fill("graphite", 1.4), up=fill("graphite", 1.8) + bolts(y=2, pitch=11) + bolts(y=-3, pitch=11))

    def coil(f):
        for j in range(f.h):
            for i in range(f.w):
                p = (j + i * 5 / f.w) % 5
                f.set(i, j, T("steel", (.8, .3, -.8)[int(p)]) if p < 3 else T("char", -1.6))
    vcyl(b, (x, z), 7, 2, DECK - 5, Paint(coil), n=8)
    g = lambda a: (3, 22) if a < C else (74, 93)                                   # noqa: E731
    (x0, x1), (z0, z1) = g(x), g(z)
    b.box((x0, DECK - 5, z0), (x1, DECK, z1), fill("uranium", 0) + bolts(y=2, pitch=5), up=fill("graphite", .9) + chequer() + frame("uranium", .1, 2), down=fill("graphite", -1))
    with b.rotated("y", 45 if (x < C) == (z < C) else -45, (x, 0, z)):
        lug(b, x, DECK, z - 1, "x", "steel", .2, s=8)


def build():
    m = Model(NAME, (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    fp = pocket(8, -19, y=3, h=4, c="uranium")
    deck = fill("graphite", .9) + chequer()
    skid(b, (22, 4), (74, 92), 9, DECK - 9, "graphite", up=deck, ns=fp + text("38T", 21, 3), d=.8)
    skid(b, (4, 22), (92, 74), 9, DECK - 9, "graphite", up=deck, ew=fp + text("38T", 21, 3), d=.8)
    for x in (12, 84):
        for z in (12, 84):
            spring(b, x, z)
    header(b)
    for d in ("north", "south", "east", "west"):
        port(b, d)
    for k in range(8):
        tube(m, b, k)
    return m


def models():
    return [build()]
