"""Lab: the containment gallery. A sealed pale cell stands in a raised glass
gallery on a set-back black base; filters and one exhaust stack on the roof.
Black steel outside, white light inside."""
import math
from kit import Model, anim
from kit.paint import Paint, at
from painters import (T, add, bars, bolts, box, brushed, door, fan, fill, grate, h01, hazard, hseam, ladder, light, louvre, pool, recess, shade, slots, text, vseam)
from shapes import beam, handrail, lamp, ladder_at, ring, ring_cap, vcyl

LO, HI = 45, 80                                                  # gallery floor and ceiling


def cell(n, seed=0):
    """The cell's wall: pale sheet, round-cornered ports lit from inside, glove rings under them."""
    def fn(f):
        fill("white", .3)(f)
        p = f.w // n
        for i in range(n):
            x = i * p + 3
            w = p - 6
            f.rect(x - 1, 7, w + 2, 14, T("graphite", 1.5))
            for j in range(12):
                for q in range(w):
                    f.set(x + q, 8 + j, ("cold", 5 if j < 3 else 4, 1))
            k = h01(i, seed, 3)
            f.rect(x + 2, 14, 4, 6, ("cold", 1, 1)), f.rect(x + 3, 12, 2, 2, ("cold", 2, 1)), f.rect(x + w - 6, 13 + int(3 * k), 4, 7 - int(3 * k), ("cold", 2, 1)), f.rect(x, 19, w, 1, ("cold", 2, 1))
            for c in ((x, 8), (x + w - 1, 8), (x, 19), (x + w - 1, 19)):
                f.set(*c, T("graphite", 1.5))
            for gx in (x + 1, x + w - 6):
                f.rect(gx, 24, 5, 5, T("graphite", 1)), f.rect(gx + 1, 25, 3, 3, T("rubber", 2))
            if i:
                f.rect(i * p, 0, 1, f.h, T("white", -1.2))
        f.rect(0, 0, f.w, 2, ("cold", 6, 1))
        f.rect(0, f.h - 3, f.w, 3, T("graphite", 1))
    return Paint(fn)


def pane(mull=14):
    """Glazing: black mullions, a pale lit head, two raking reflections."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = (x * 2 + y) % 61
                f.set(x, y, ("pane", 1 if 8 < q < 15 or 18 < q < 21 else 0))
        for k in range(0, f.w + 1, mull):
            f.rect(min(k, f.w - 1), 0, 1, f.h, T("graphite", .6))
        f.rect(0, 0, f.w, 1, T("graphite", 1.2)), f.rect(0, 12, f.w, 1, T("graphite", .6)), f.rect(0, f.h - 1, f.w, 1, T("graphite", 1.2))
    p = Paint(fn)
    return p


def lab():
    m = Model("lab", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    g = lambda d=1: fill("graphite", d)                          # noqa: E731
    b.box((1, 0, 1), (95, 3, 95), fill("concrete", -.8), up=fill("concrete", -.6) + vseam(47) + hseam(47) + sum4())
    # shielded base, set back under the gallery: black sheet, one white door a side
    s = g(1.2) + vseam(17, 54) + hseam(5) + at(27, 6, 16, 33, fill("white", 0) + door(1, 1, 14, 31, vent=0) + light(6, 5, 4, 6, "cold", 5)) + light(47, 14, 2, 3, "go", 0) + louvre(58, 9, 9, 12)
    b.box((12, 3, 12), (84, 42, 84), s, only=("north", "south", "east", "west"))
    for x in (5, 85):
        for z in (5, 85):
            b.box((x, 3, z), (x + 6, 42, z + 6), g(2), only=("north", "south", "east", "west")), b.box((x - 1, 3, z - 1), (x + 7, 6, z + 7), fill("steel", -.6))
    # gallery deck, glass on every side, corner posts
    b.box((2, 41, 2), (94, LO, 94), g(1.6) + light(0, 2, 92, 1, "cold", 5), down=g(1) + Paint(lambda f: [f.rect(x, y, 14, 2, ("cold", 5, 1)) for x in (10, 39, 68) for y in (4, 86)] + [f.rect(x, y, 2, 14, ("cold", 5, 1)) for x in (4, 86) for y in (10, 39, 68)] and None),
          up=Paint(lambda f: [f.set(x, y, ("cold", 2 if (x % 6 and y % 6) else 1, 1)) for y in range(f.h) for x in range(f.w)] and None))
    b.box((15, LO, 15), (81, HI, 81), cell(3), only=("north", "south", "east", "west"))
    for x in (2, 90):
        for z in (2, 90):
            b.box((x, LO, z), (x + 4, HI, z + 4), g(2.2), only=("north", "south", "east", "west"))
    for lo, hi, d in (((6, LO, 92), (90, HI, 93), "south"), ((6, LO, 3), (90, HI, 4), "north"), ((92, LO, 6), (93, HI, 90), "east"), ((3, LO, 6), (4, HI, 90), "west")):
        b.box(lo, hi, pane(), only=(d,), solid=False).raw = True
    # benches and instruments in the gallery, against the glass
    for k, (x, z, w, dd) in enumerate(((20, 84, 16, 6), (58, 84, 16, 6), (84, 22, 6, 16), (84, 56, 6, 16), (22, 6, 16, 6), (6, 54, 6, 16))):
        scr = g(1) + light(3, 2, 10, 5, "cold", (4, 3)[k % 2]) + light(4, 3, 5, 1, "cold", 6) + light(4, 5, 7, 1, "cold", 6)
        b.box((x, LO, z), (x + w, LO + 12, z + dd), fill("white", 0), up=g(1))
        i = 1 if w > dd else 0
        b.box((x + i, LO + 12, z + 1 - i + 1), (x + w - i - (1 - i) * 2, LO + 20, z + dd - (1 - i) - 1), scr, only=("north", "south", "up") if w > dd else ("east", "west", "up"))
    # roof: black parapet round a pale deck
    b.box((1, HI, 1), (95, 87, 95), g(1.8) + hseam(5) + light(0, 1, 94, 1, "cold", 6) + bars(1, 4, 3, 2, 3), down=g(0) + Paint(lambda f: [f.rect(i, i, f.w - 2 * i, 1, ("cold", 5, 1)) or f.rect(i, f.h - 1 - i, f.w - 2 * i, 1, ("cold", 5, 1)) or f.rect(i, i, 1, f.h - 2 * i, ("cold", 5, 1)) or f.rect(f.w - 1 - i, i, 1, f.h - 2 * i, ("cold", 5, 1)) for i in (6, 7)] and None),
          up=g(1.8) + bolts(y=2, pitch=8) + bolts(y=-3, pitch=8))
    deck = fill("white", .3) + vseam(28, 57) + hseam(28, 57) + pool(20, 76, 18, .9, 8) + pool(47, 78, 12, .7, 7) + pool(47, 34, 9, .8, 26) + pool(74, 1, 30, .8, 5)
    b.box((6, 87, 6), (90, 88, 90), fill("white", -.6), up=deck)
    # filter canisters in two ranks on a black header
    for x in (12, 32):
        b.box((x, 88, 12), (x + 16, 92, 72), fill("white", -.4), up=fill("white", .1) + hseam(19, 40))
        for z in (21, 42, 63):
            vcyl(b, (x + 8, z), 7, 92, 102, fill("white", 0) + hseam(3) + shade(0, 7, 64, 3, -1.4), fill("white", .6) + shade(4, 4, 6, 6, -2.4), n=8, rim=False)
    b.box((52, 88, 12), (84, 97, 40), g(1.6) + hseam(3), up=g(1.8) + vseam(14))
    b.box((49, 88, 14), (52, 89, 72), None, up=light(0, 0, 9, 99, "cold", 5), side=light(0, 0, 99, 9, "cold", 4)), b.box((12, 88, 76), (50, 89, 82), None, up=light(0, 0, 99, 9, "cold", 5) + shade(0, 0, 0, 0, 0), side=light(0, 0, 99, 9, "cold", 4))
    # the stack
    C = (68, 26)
    vcyl(b, C, 10, 97, 104, g(1.6) + bolts(y=2, pitch=5), g(2), n=16, rim=False)
    vcyl(b, C, 7, 104, 142, brushed(-.6) + hseam(12, 25), n=8)
    vcyl(b, C, 8, 142, 146, g(1.4), g(1), n=8, rim=False, down=("graphite", 0))
    vcyl(b, C, 8, 126, 129, fill("white", .8), n=8)
    for p in ((54, 97, 14), (82, 97, 14), (68, 97, 39)):
        beam(b, (68, 126, 26), p, 1, fill("steel", 0))
    # air handler with two fans, seen from above
    b.box((54, 88, 50), (84, 100, 84), g(1.6) + louvre(3, 3, 24, 6), side=g(1.6) + louvre(3, 3, 24, 6), up=g(1.2) + Paint(lambda f: [add(f, x, y, -1.4) for y in range(f.h) for x in range(f.w) if math.hypot(x - 14.5, (y % 17) - 8) < 7.5] and None))
    lamp(m.part("lamp"), (67, 146, 25), (69, 149, 27), "red", 0)
    for k, z in enumerate((51, 68)):
        r = m.part("fan%d" % k, anim=anim("spin", (69, 0, z + 7.5), (0, 1, 0), "work", scale=300))
        r.box((62, 100, z), (76, 101, z + 15), fan("steel", .2, 5), only=("up",), solid=False)
    return m


def sum4():
    return Paint(lambda f: [pool(x, y, 15, .9)(f) for x, y in ((47, 5), (47, 89), (5, 47), (89, 47))] and None)


def models():
    return [lab()]
