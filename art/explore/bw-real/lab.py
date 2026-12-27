"""Lab: the containment gallery. A sealed stainless cell stands in the middle of
a raised glass gallery on a shielded concrete base; bag-out filters and one
exhaust stack on the roof. The gallery is a furnished room and it is lit."""
import math
from kit import anim
from kit.paint import Paint, hash_
from painters import (T, at, bars, boltline, boltrow, brushed, disc, flat, gauge, grating, hazard, lamp, louvre, panel, plate, px, rotor, seam, stiff, text, tone, warning)
from parts import drum, machine, pipe, rail
from rounds import bar, core, ringplate, strut


def L(t):
    return ("room", t, 1)


def cell(n, w, seed=0):
    """The cell wall: stainless plate, round-cornered windows lit from inside, glove ports under them."""
    def fn(f):
        brushed("stainless", .2)(f)
        p = f.w // n
        for i in range(n):
            x = i * p + (p - w) // 2
            f.rect(x - 1, 7, w + 2, 14, T("stainless", -3))
            f.rect(x, 8, w, 12, ("beam", 1, 1)), f.rect(x, 8, w, 2, ("beam", 2, 1)), f.rect(x, 17, w, 3, ("beam", 0, 1))
            k = hash_(i, seed) % 3
            f.rect(x + 2 + k, 12, 4, 6, T("graphite", 0)), f.rect(x + 3 + k, 11, 2, 1, T("graphite", 1)), f.rect(x + w - 5, 13, 3, 5, T("graphite", 1.6))
            for c in ((x, 8), (x + w - 1, 8), (x, 19), (x + w - 1, 19)):
                f.set(*c, T("stainless", -3))
            for gx in (x + 1, x + w - 6):
                f.rect(gx, 23, 5, 5, T("graphite", .5)), f.rect(gx + 1, 24, 3, 3, T("graphite", 3)), f.step(gx, 28, -1)
            if i:
                for y in range(f.h):
                    f.step(i * p, y, -2), f.step(i * p + 1, y, .7)
    return Paint(fn)


def glazing(mull, rail_y=16):
    """Slim dark mullions, clear panes, a faint raking reflection."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = x % mull == 0 or x == f.w - 1 or y < 1 or y >= f.h - 1 or y == f.h - rail_y
                f.set(x, y, T("graphite", 2 if y else 3) if e else T("window", 1 if (x + y) % 47 < 6 else 0))
    return Paint(fn)


def rack(seed=0):
    """An instrument rack: screens, meters, lamps."""
    def fn(f):
        flat("graphite", 1.2)(f)
        for y in range(2, f.h - 4, 7):
            k = hash_(y, seed) % 3
            f.rect(1, y, f.w - 2, 6, T("graphite", 2))
            if k == 0:
                f.rect(2, y + 1, f.w - 5, 4, ("screen", 0, 1)), f.rect(3, y + 2, f.w // 2 - 1, 1, ("screen", 2, 1)), f.rect(3, y + 4, 3, 1, ("screen", 1, 1))
            elif k == 1:
                for x in range(2, f.w - 2, 2):
                    f.set(x, y + 2, ("go", 0, 1) if hash_(x, y, 5) % 3 == 0 else T("graphite", -1)), f.set(x, y + 4, T("graphite", -2))
            else:
                f.rect(2, y + 1, 3, 3, T("stencil", 0)), f.rect(f.w - 5, y + 2, 3, 1, ("cold", 4, 1))
    return Paint(fn)


def lab():
    m = machine("lab", pose={"work": .3})
    b = m.part("body")
    con, white, g = flat("concrete", .3), flat("white", .4), flat("graphite", 1)
    b.box((0, 0, 0), (96, 2, 96), flat("concrete", -1), up=flat("concrete", -.2) + seam(xs=(32, 64), ys=(32, 64), d=-1) + px(6, 89, "graphite", 0, 14, 3) + Paint(lambda f: [f.step(x, 90, 2) for x in range(6, 20, 2)] and None))
    # shielded base: a plain pour, set back under the gallery
    b.box((10, 2, 8), (86, 6, 84), g)
    pour = con + seam(xs=(26, 52), d=-.9) + tone(0, 25, 99, 1, -.8) + boltrow(12, 8, 6, 13, 0, -1.6)
    dr = Paint(lambda f: [f.set(x, y, T("white", .2 if 0 < x < f.w - 1 and y else -1.6)) for y in range(f.h) for x in range(f.w)] and None)
    man = dr + px(9, 6, "glass", 1, 3, 11) + px(11, 21, "stainless", 1, 2, 4) + px(2, 27, "stainless", -.6, 12, 4) + px(3, 3, "blue", 0, 4, 2)
    truck = dr + seam(xs=(16,), d=-2) + Paint(lambda f: [f.step(x, y, -.8) for y in range(4, 24, 5) for x in range(1, f.w - 1)] and None) + warning(5, 9) + px(14, 13, "stainless", 1, 1, 5) + px(18, 13, "stainless", 1, 1, 5)
    b.box((11, 6, 9), (85, 42, 83), con, north=pour + at(8, 10, 24, 14, louvre(0, 0, 24, 14)), west=pour + at(40, 8, 26, 14, louvre(0, 0, 26, 14)),
          south=pour + at(50, 2, 15, 34, man) + at(6, 7, 33, 29, truck) + hazard(6, 34, 33, 2),
          east=pour + at(8, 10, 24, 12, louvre(0, 0, 24, 12)) + text("L-04", 24, 26, "graphite", 1) + at(48, 8, 18, 28, dr + px(13, 13, "stainless", 1, 2, 4) + warning(3, 5)))
    b.box((58, 2, 84), (80, 5, 95), g, up=grating("stainless", -1.6))
    b.box((56, 39, 83), (82, 42, 92), g, down=flat("led", 1), south=flat("graphite", 1.6) + lamp(4, 1, "led", 0, 18, 1))
    for x, z in ((7, 87), (87, 87), (87, 7), (7, 7), (47, 88)):                         # columns carry the overhang
        b.box((x - 3, 4, z - 3), (x + 3, 42, z + 3), flat("white", -.3), side=flat("white", -.3) + tone(0, 26, 6, 12, -.8))
        b.box((x - 5, 2, z - 5), (x + 5, 4, z + 5), flat("steel", -1), up=flat("steel", -.8) + boltrow(1, 1, 2, 7, 0) + boltrow(1, 7, 2, 7, 0))
    # gallery floor and the two service walls
    slabw = white + seam(xs=(23, 46, 69), d=-1.2)
    floor = Paint(lambda f: [f.set(x, y, L(1 + (x % 12 == 0 or y % 12 == 0) * -1)) for y in range(f.h) for x in range(f.w)] and None)
    b.box((2, 42, 2), (94, 48, 94), white, side=slabw + tone(0, 5, 99, 1, -1.4), up=floor, down=flat("white", -1.6) + seam(xs=(23, 46, 69), ys=(23, 46, 69), d=-1))
    b.box((2, 48, 2), (94, 82, 12), white, south=Paint(lambda f: f.rect(0, 0, f.w, f.h, L(3))), north=slabw + louvre(8, 8, 22, 14) + louvre(34, 8, 22, 14) + bars(1, 76, 6, 3, 9, "graphite"))
    b.box((2, 48, 12), (12, 82, 94), white, east=Paint(lambda f: f.rect(0, 0, f.w, f.h, L(3))), west=slabw + panel(8, 6, 13, 27, 0, "r") + louvre(30, 8, 20, 14), south=white)
    # the sealed cell
    b.box((12, 48, 12), (73, 82, 73), brushed("stainless", .2), south=cell(3, 14), east=cell(3, 14, 2))
    b.box((12, 48, 73), (74, 50, 75), g), b.box((73, 48, 12), (75, 50, 74), g)
    # glass on two sides, a corner post between them
    b.box((90, 48, 90), (94, 82, 94), white)
    b.box((12, 48, 92), (90, 82, 93), glazing(26), only=("south",), solid=False).nochip = True
    b.box((92, 48, 12), (93, 82, 90), glazing(26), only=("east",), solid=False).nochip = True
    # the furnished gallery: benches, screens, a microscope, racks, a glassware shelf
    wood = flat("white", .6)
    for x0, x1 in ((16, 40), (56, 76)):
        b.box((x0, 59, 80), (x1, 61, 90), wood), b.box((x0 + 1, 48, 82), (x0 + 3, 59, 89), g), b.box((x1 - 3, 48, 82), (x1 - 1, 59, 89), g)
    b.box((19, 61, 84), (29, 69, 86), g, south=g + lamp(1, 1, "screen", 0, 8, 5) + lamp(2, 2, "screen", 2, 4, 1) + lamp(2, 4, "screen", 1, 6, 1), north=g)
    b.box((33, 61, 83), (37, 62, 88), g), b.box((34, 62, 83), (36, 68, 85), g), b.box((33, 67, 84), (37, 69, 88), brushed("stainless", .4))
    b.box((58, 61, 82), (66, 70, 88), flat("white", -.4), south=flat("white", -.4) + lamp(1, 1, "screen", 0, 4, 4) + lamp(6, 2, "go") + px(1, 6, "graphite", 1, 6, 2))
    for i, x in enumerate((68, 70, 72, 74)):
        b.box((x, 61, 84), (x + 1, 64 + i % 2 * 2, 85), flat("cold", 0), glow=True, only=("south", "east", "up"))
    b.box((44, 48, 82), (50, 56, 88), g, up=flat("blue", .4))
    for z, k in ((18, 3), (36, 5)):
        b.box((82, 48, z), (90, 74, z + 13), g, east=rack(k), north=rack(k + 1))
    b.box((80, 59, 56), (90, 61, 78), wood), b.box((82, 48, 58), (89, 59, 60), g), b.box((82, 48, 74), (89, 59, 76), g)
    b.box((84, 61, 60), (87, 70, 72), g, east=g + lamp(1, 1, "screen", 0, 10, 6) + lamp(2, 2, "screen", 2, 5, 1) + lamp(2, 5, "screen", 1, 7, 1))
    # roof slab, light under its edge
    edge = flat("white", .6) + tone(0, 0, 99, 1, 1) + lamp(0, 6, "led", 0, 94, 1)
    b.box((1, 82, 1), (95, 89, 95), white, side=edge, up=flat("white", 0) + Paint(lambda f: [f.step(x, y, -1.4) for y in range(f.h) for x in range(f.w) if x in (31, 62) or y in (31, 62)] and None), down=Paint(lambda f: f.rect(0, 0, f.w, f.h, L(4))))
    for lo, hi in (((2, 89, 2), (94, 91, 4)), ((2, 89, 92), (94, 91, 94)), ((2, 89, 4), (4, 91, 92)), ((92, 89, 4), (94, 91, 92))):
        b.box(lo, hi, white, up=flat("white", 1.4))
    # bag-out filter canisters on two headers, into one plenum and one stack
    duct = brushed("stainless", -.8, True) + seam(xs=(16, 32, 48), d=-1.2)
    for z in (26, 54):
        b.box((8, 89, z - 6), (72, 95, z + 6), duct, up=flat("stainless", -1))
        for x in (18, 34, 50, 64):
            drum(b, (x, 95, z), 6, 11, flat("white", -.1) + tone(0, 8, 9, 1, -1.6), sides=8, cap=flat("stainless", -.2) + px(None, None, "graphite", 1, 6, 6), gloss=.6)
    b.box((72, 89, 18), (86, 101, 62), duct, side=duct + stiff((10, 30), 2), up=flat("stainless", -.6) + seam(ys=(14, 30), d=-1))
    drum(b, (79, 101, 28), 6, 38, brushed("stainless", .2) + seam(ys=(12, 25), d=-1.6), sides=12, cap=flat("graphite", 0), gloss=1)
    drum(b, (79, 136, 28), 7, 3, flat("orange", 0), sides=12, cap=flat("graphite", .4), proxy=False)
    for p in ((74, 89, 44), (91, 89, 46), (79, 89, 8)):
        strut(b, (79, 126, 28), p, bar("stainless", -.6), 1)
    b.box((14, 89, 70), (54, 102, 88), white, south=white + seam(xs=(20,), d=-1.4) + louvre(3, 4, 14, 7) + louvre(23, 4, 14, 7), east=white + louvre(3, 4, 12, 7), up=flat("white", .6) + px(2, 2, "graphite", 0, 16, 14) + px(22, 2, "graphite", 0, 16, 14))
    for i, x in enumerate((16, 36)):
        r = m.part("fan%d" % i, anim=anim("spin", (x + 8, 0, 79), (0, 1, 0), "work", scale=300))
        r.box((x + 1, 103, 72), (x + 15, 104, 86), rotor("stainless", -1.4, 5), only=("up",), solid=False)
    m.part("lamp").box((78, 139, 27), (80, 142, 29), flat("red"), glow=True)
    return m


def models():
    return [lab()]
