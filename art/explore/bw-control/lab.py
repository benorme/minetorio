"""Lab: the containment gallery. A sealed steel cell inside a glazed gallery,
carried on a shielded base, with canister filters and one exhaust stack. The
plan is design C of the lab study, rebuilt in these paints and this method."""
import math
from kit import Model, anim
from kit.paint import Paint, at
from painters import (T, add, bars, box, brushed, door, fan, fill, h01, hazard, hseam, ladder, light, louvre, recess, shade, slots, text, vseam)
from shapes import lamp, vcyl


def lit(k):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", k, 1)))


def backdrop(f):
    """The gallery's far walls: lit panels, brightest under the ceiling lamps."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, ("cold", 2 if x % 20 == 0 else 5 if y < 3 else 4 if y < 15 else 3, 1))


def ports(n, w):
    """The cell's wall: stainless plate, lit round-cornered windows, glove ports below."""
    def fn(f):
        brushed(1.4)(f)
        p = f.w // n
        for i in range(n):
            x = i * p + (p - w) // 2
            f.rect(x - 1, 7, w + 2, 14, T("graphite", 1))
            f.rect(x, 8, w, 12, ("cold", 5, 1)), f.rect(x, 8, w, 2, ("cold", 6, 1))
            f.rect(x + 2, 14, 4, 6, ("cold", 3, 1)), f.rect(x + w - 6, 12, 3, 8, ("cold", 2, 1)), f.rect(x + w - 2, 16, 1, 4, ("cold", 3, 1))
            for c in ((x, 8), (x + w - 1, 8), (x, 19), (x + w - 1, 19)):
                f.set(*c, T("graphite", 1))
            for gx in (x + 1, x + w - 6):
                f.rect(gx, 23, 5, 5, T("graphite", 0)), f.rect(gx + 1, 24, 3, 3, T("graphite", 3))
            if i:
                f.rect(i * p, 0, 1, f.h, T("stainless", -1.6))
    return Paint(fn)


def screens(seed):
    """A desk monitor: traces on dark glass."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T("graphite", 0))
        f.rect(1, 1, f.w - 2, f.h - 2, ("cold", 1, 1))
        for x in range(1, f.w - 1):
            f.set(x, 2 + int(3 * h01(x // 2, seed)), ("cold", 5, 1))
            if h01(x, seed, 4) > .5:
                f.set(x, f.h - 2, ("cold", 4, 1))
    return Paint(fn)


def rack(seed):
    def fn(f):
        fill("graphite", 1)(f)
        for y in range(2, f.h - 2, 4):
            f.rect(1, y, f.w - 2, 3, T("graphite", -.4))
            for x in range(2, f.w - 2, 2):
                if h01(x, y, seed) > .45:
                    f.set(x, y + 1, ("cold", 5, 1) if h01(x, y, seed + 1) > .2 else ("go", 0, 1))
    return Paint(fn)


def pane(mull=20, trans=15):
    """Glazing with slim bars; the kit's glass is known by its colour, so it stays one tone and two raking reflections."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = (x + y) % 53
                f.set(x, y, T("stainless", -.4) if x % mull == 0 or y in (0, f.h - 1, trans) else ("pane", 1 if 8 <= q < 13 or q == 15 else 0))
    return Paint(fn)


def glaze(b, lo, hi, d):
    q = b.box(lo, hi, None, solid=False, **{d: pane()})
    q.raw = True


def lab():
    m = Model("lab", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    w = fill("white", .9)
    b.box((2, 0, 2), (94, 4, 94), fill("graphite", 1) + shade(0, -1, 92, 1, -1), up=fill("graphite", 1.3) + vseam(30, 61) + hseam(30, 61))
    # shielded base, set back under the gallery
    cast = fill("alu", 1) + hseam(13) + vseam(24, 49)
    b.box((12, 4, 10), (84, 42, 82), cast,
          south=cast + door(49, 5, 16, 32, d=.9) + box(53, 11, 7, 9, "graphite", 0) + light(54, 12, 5, 7, "cold", 4) + box(6, 8, 30, 28, "white", -.3) + hseam(16, x0=6, x1=36) + hseam(24, x0=6, x1=36) + shade(6, 8, 30, 1, -1.5) + hazard(6, 35, 30, 2) + text("C3", 7, 1, "ink", 0),
          east=cast + louvre(8, 9, 24, 12) + door(46, 13, 14, 24, d=.4), west=cast + louvre(40, 9, 24, 12), north=cast + door(30, 6, 16, 31, d=.9))
    lamp(b, (58, 40, 82), (74, 42, 85), "cold", 6)
    for x, z in ((9, 87), (87, 87), (87, 9), (9, 9), (48, 88)):                          # columns under the overhang
        vcyl(b, (x, z), 5, 4, 42, fill("white", .3) + box(0, -3, 40, 3, "graphite", 1), n=8)
    # gallery floor and its two solid walls
    b.box((2, 42, 2), (94, 47, 94), w + vseam(23, 46, 69), up=fill("stainless", -.8) + slots((.4, -.5)), down=w + vseam(30, 61) + hseam(30, 61))
    b.box((2, 47, 2), (94, 80, 12), w + vseam(23, 46, 69) + bars(1, 6, 5, 2, 6, m="ink"), south=Paint(backdrop))
    b.box((2, 47, 12), (12, 80, 94), w + vseam(27, 54) + louvre(33, 6, 16, 9), east=Paint(backdrop))
    # the sealed cell
    b.box((12, 47, 12), (74, 76, 74), None, south=ports(3, 14), east=ports(3, 14))
    b.box((12, 47, 74), (76, 49, 76), fill("graphite", 1)), b.box((74, 47, 12), (76, 49, 74), fill("graphite", 1))
    b.box((12, 76, 12), (75, 80, 75), fill("graphite", 2))
    b.box((91, 47, 91), (94, 80, 94), fill("white", .4))
    glaze(b, (12, 47, 92), (91, 80, 93), "south"), glaze(b, (92, 47, 12), (93, 80, 91), "east")
    for x, k in ((18, 1), (56, 2)):                                                       # gallery desks
        b.box((x, 47, 81), (x + 15, 56, 89), fill("white", 1), up=fill("graphite", 2))
        b.box((x + 2, 56, 86), (x + 13, 64, 87), None, south=screens(k), north=screens(k), up=fill("graphite", 1), east=fill("graphite"), west=fill("graphite"))
    for z, k in ((20, 3), (54, 4)):
        b.box((82, 47, z), (89, 71, z + 14), fill("graphite", 2), east=rack(k), south=rack(k + 4))
    # roof: deep pale eave over a line of light
    b.box((1, 80, 1), (95, 87, 95), w + vseam(31, 62), south=w + vseam(31, 62) + text("L-04", 6, 1, "ink", 0) + light(3, 6, 88, 1, "cold", 6), east=w + vseam(31, 62) + light(3, 6, 88, 1, "cold", 6),
          up=fill("white", 0), down=lit(5))
    b.box((5, 87, 5), (91, 88, 91), brushed(-.5), up=fill("white", 0) + vseam(28, 57) + hseam(14, 71))
    # filter canisters in two ranks on their headers, a plenum, one stack
    lid = fill("stainless", .4) + Paint(lambda f: [add(f, x, y, -1.6) for y in range(f.h) for x in range(f.w) if abs(math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) - 4) < .6] and None) + box(None, None, 2, 2, "graphite", 1)
    for z in (28, 58):
        b.box((8, 88, z - 6), (74, 93, z + 6), brushed(-.9, "h"))
        for x in (16, 32, 48, 64):
            vcyl(b, (x, z), 7, 93, 104, w + hseam(8), lid, n=8, rim=False)
    b.box((74, 88, 20), (88, 98, 66), brushed(-.8) + vseam(22), up=brushed(-.5, "h") + hseam(23))
    vcyl(b, (81, 30), 7, 98, 138, brushed(.1) + hseam(12, 25) + box(0, 1, 60, 4, "orange", .2) + shade(0, 0, 60, 1, -1), fill("graphite", 0) + Paint(lambda f: [f.set(x, y, T("stainless", .5)) for y in range(f.h) for x in range(f.w) if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) > 5] and None), n=8)
    b.box((77, 98, 37), (85, 134, 38), ladder("stainless", .3), only=("south", "north"), solid=False)
    lamp(b, (80, 138, 29), (82, 141, 31), "red", 0)
    ah = w + louvre(4, 3, 12, 8) + louvre(21, 3, 12, 8)
    b.box((14, 88, 70), (50, 101, 88), w + louvre(3, 3, 12, 8), south=ah, north=ah, up=fill("white", .2) + box(1, 1, 16, 16, "graphite", -1) + box(19, 1, 16, 16, "graphite", -1))
    for i, x in enumerate((15, 33)):
        m.part("fan%d" % i, anim=anim("spin", (x + 8, 0, 79), (0, 1, 0), "work", scale=300)).box((x, 101, 71), (x + 16, 102, 87), fan("stainless", -.8), only=("up",))
    return m


def models():
    return [lab()]
