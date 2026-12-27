"""Lab: the containment gallery. A sealed stainless cell with lit ports, seen
through a glass gallery that runs all the way round it, raised on a shielded
base; filters, a lit lantern and one tall stack above."""
import math
from kit import Model
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, brushed, dial, door, fill, h01, hseam, light, louvre, recess, shade, slots, text, vseam)
from shapes import cone, lamp, ladder_at, vcyl, strut

G0, G1 = 44, 80                                     # gallery floor and ceiling


def ports(n, wide, seed=0):
    """The cell's wall: plate, a row of windows, glove ports, all lit from inside."""
    def fn(f):
        [f.set(x, y, ("room", 2 - (y > f.h - 9) - (x % 26 == 0), 1)) for y in range(f.h) for x in range(f.w)]
        p = f.w // n
        for i in range(n):
            x = i * p + (p - wide) // 2
            f.rect(x - 1, 8, wide + 2, 14, T("graphite", 1))
            for j in range(12):
                for q in range(wide):
                    f.set(x + q, 9 + j, ("cold", 6 if j < 2 else 5 if j < 7 else 4, 1))
            for q in range(3):                      # glassware against the light
                a = x + 1 + int(h01(i, q, seed) * (wide - 5))
                h = 3 + int(h01(q, i, seed + 1) * 5)
                f.rect(a, 21 - h, 3, h, ("cold", 2 + q % 2, 1))
            for gx in (x + 1, x + wide - 6):
                f.rect(gx, 25, 5, 4, T("graphite", 0)), f.rect(gx + 1, 26, 3, 2, T("graphite", 2))
            if i:
                for y in range(f.h):
                    f.set(i * p, y, ("room", 0, 1))
        f.rect(0, 0, f.w, 1, ("cold", 6, 1))
    return Paint(fn)


def pane(mull=22):
    """Glazing: white mullions, a rail, a slanting reflection."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = (x + y) % 47
                f.set(x, y, ("pane", 2 if 6 <= k < 12 or k == 15 else 1 if y < 4 else 0))
        for x in range(0, f.w, mull):
            f.rect(x, 0, 1, f.h, T("white", .4))
        f.rect(f.w - 1, 0, 1, f.h, T("white", .4))
        f.rect(0, f.h - 14, f.w, 1, T("stainless", .5))
    return Paint(fn)


def room(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, ("room", 1 if x % 10 and y % 10 else 0, 1))


def bench(b, x, z, ew):
    w, d = (8, 18) if ew else (18, 8)
    b.box((x, G0, z), (x + w, G0 + 9, z + d), fill("white", 0), up=fill("graphite", 1.5))
    scr = lambda f: [f.rect(0, 0, f.w, f.h, T("graphite", .5)), [f.set(i, j, ("cold", 5 if h01(i // 2, j, x + z) > .6 else 3, 1)) for j in range(1, f.h - 1) for i in range(1, f.w - 1)]] and None   # noqa: E731
    lo, hi = ((x + 3, G0 + 9, z + 3), (x + 5, G0 + 17, z + 15)) if ew else ((x + 3, G0 + 9, z + 3), (x + 15, G0 + 17, z + 5))
    b.box(lo, hi, Paint(scr), up=fill("graphite", 1))


def lab():
    m = Model("lab", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    w = fill("white", .8)
    b.box((1, 0, 1), (95, 3, 95), fill("concrete", 0), up=fill("concrete", .4) + vseam(46) + hseam(46))
    # shielded base, set back
    cast = fill("concrete", 1) + hseam(18) + vseam(23, 47)
    b.box((13, 3, 13), (83, 8, 83), fill("graphite", .5))
    b.box((14, 8, 14), (82, 40, 82), cast, south=cast + door(42, 1, 16, 31) + light(47, 5, 6, 5, "cold", 5) + box(6, 3, 26, 29, "white", -.4) + slots_in(7, 4, 24, 27) + text("L4", 34, 6, "ink", 0),
          east=cast + louvre(6, 6, 24, 15) + door(44, 1, 15, 31), west=cast + louvre(38, 6, 24, 15), north=cast + louvre(8, 6, 20, 12) + door(44, 1, 15, 31))
    for x in (5, 85):
        for z in (5, 85):
            b.box((x, 3, z), (x + 6, 40, z + 6), fill("white", .1), only=("north", "south", "east", "west"))
            b.box((x - 1, 3, z - 1), (x + 7, 5, z + 7), fill("steel", 0))
    # gallery floor, with a dark shadow line and its own light below
    b.box((2, 39, 2), (94, 44, 94), w + hseam(3) + vseam(30, 61), up=Paint(room), down=fill("white", -.8) + light(None, 86, 60, 2, "cold", 6) + light(None, 4, 60, 2, "cold", 6) + light(4, None, 2, 60, "cold", 6) + light(86, None, 2, 60, "cold", 6))
    # sealed cell
    b.box((19, G0, 19), (77, G1, 77), None, south=ports(3, 14), east=ports(3, 14, 2), north=ports(3, 14, 4), west=ports(3, 14, 6))
    b.box((18, G0, 18), (78, G0 + 3, 78), fill("graphite", 1))
    for x in (2, 91):
        for z in (2, 91):
            b.box((x, G0, z), (x + 3, G1, z + 3), w)
    for d, lo, hi in (("south", (5, G0, 92), (91, G1, 93)), ("north", (5, G0, 3), (91, G1, 4)), ("east", (92, G0, 5), (93, G1, 91)), ("west", (3, G0, 5), (4, G1, 91))):
        b.box(lo, hi, pane(), only=(d,), solid=False).raw = True
    bench(b, 12, 80, False), bench(b, 52, 80, False), bench(b, 80, 16, True), bench(b, 80, 54, True), bench(b, 38, 8, False), bench(b, 8, 38, True)
    b.box((34, G0, 82), (44, G0 + 25, 90), fill("graphite", 1.2) + slots((0, 0, -1)), south=fill("graphite", 1.2) + dial(2, 3, 2, 1) + light(2, 10, 6, 1, "go", 0) + light(2, 13, 4, 1, "amber", 0) + louvre(1, 16, 8, 6))
    # roof: one white slab, a deep fascia with a light line
    fas = w + hseam(5) + vseam(30, 61)
    b.box((1, G1, 1), (95, G1 + 7, 95), fas, up=fill("white", .85) + vseam(30, 61) + hseam(30, 61), down=Paint(lambda f: [f.set(x, y, ("cold", 6, 1) if (x // 10) % 2 == 0 and 3 < y < 90 else ("room", 2, 1)) for y in range(f.h) for x in range(f.w)] and None))
    R = G1 + 7
    # lantern over the cell
    lan = Paint(lambda f: [f.set(x, y, T("white", .5) if x in (0, f.w - 1) or y in (0, f.h - 1) or x % 9 == 0 else ("cold", 5 if (x + y) % 23 < 5 else 4, 1)) for y in range(f.h) for x in range(f.w)] and None)
    b.box((34, R, 34), (62, R + 7, 62), brushed(-.3), side=lan, up=lan)
    # filter canisters along the north, header and stack
    b.box((10, R, 8), (72, R + 5, 26), brushed(-.6, "h"), up=brushed(-.2, "h") + vseam(15, 31, 46))
    for x in (18, 33, 48, 63):
        vcyl(b, (x, 17), 7, R + 5, R + 17, fill("white", -.1) + hseam(3, 9), fill("stainless", 0) + box(5, 5, 4, 4, "graphite", 1), n=8, rim=False)
    b.box((72, R, 8), (90, R + 12, 26), brushed(-.5, "h"), up=brushed(-.2, "h"))
    vcyl(b, (81, 17), 6, R + 12, 142, brushed(.1) + hseam(14, 29) + shade(0, 0, 60, 4, -1.2), n=8)
    vcyl(b, (81, 17), 7, 132, 137, fill("radome", .5), n=8, rim=False, cap=fill("graphite", 0))
    vcyl(b, (81, 17), 7, 142, 144, fill("graphite", 1), fill("graphite", -1), n=8, rim=False)
    lamp(b, (74, 134, 15), (76, 137, 18), "red", 0)
    # plant room, sheet-clad, along the west
    b.box((8, R, 44), (26, R + 12, 88), w + slots((0, 0, 0, -.5), "v"), east=w + louvre(4, 3, 15, 7) + louvre(24, 3, 15, 7), south=w + louvre(3, 3, 12, 7), up=w + louvre(3, 4, 12, 14) + louvre(3, 25, 12, 14))
    b.box((74, R, 74), (88, R + 1, 88), None, up=fill("stainless", -.4) + bars(3, 2, 3, 2, 8, m="ink", d=0))
    return m


def slots_in(x, y, w, h):
    """A roller door: fine horizontal slats."""
    return Paint(lambda f: [add(f, x + i, y + j, (.3, 0, -1)[j % 3]) for j in range(h) for i in range(w)] and None)


def models():
    return [lab()]
