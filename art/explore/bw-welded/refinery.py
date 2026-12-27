"""Oil refinery: one crude unit. A tall distillation column in green cladding,
the fired heater that feeds it, and a pipe rack across the middle that every
line runs through. Crude in on two sides, products out."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bars, bolts, box, brushed, chequer, clad, dial, door, embers, fill, grate, hseam, lagged, lagging, light, louvre,
                      ribs, run, shade, slots, smudge, text, tray, vseam)
from shapes import FACES, caged, cone, fence, handrail, hcyl, ladder_at, lamp, pipe, slab, slope, strut, swanneck, vcyl


def deck(b, lo, hi, y, sides="nsew"):
    """A grated walkway in a green frame."""
    (x0, z0), (x1, z1) = lo, hi
    w, d = x1 - x0, z1 - z0
    b.box((x0, y, z0), (x1, y + 3, z1), fill("green", .3), up=fill("char", .6) + grate() + box(0, 0, w, 3, "green", .6) + box(0, -1, w, 3, "green", .6) + box(0, 0, 3, d, "green", .6) + box(-1, 0, 3, d, "green", .6), down=fill("char", -.6))
    fence(b, x0, z0, x1, z1, y + 3, sides=sides)


def nozzle(b, x, z, north, n=8):
    """A flanged connection at the plot's edge."""
    z0, z1 = (1, 12) if north else (148, 159)
    hcyl(b, "z", (12, x), 6, z0, z1, lambda a: ("steel", -.4), n=n, under=False)
    f = 0 if north else 158
    b.box((x - 8, 4, f), (x + 8, 20, f + 2), fill("steel", -.5) + bolts(y=1, pitch=6, d=1.5) + bolts(y=-3, pitch=6, d=1.5))


def refinery():
    m = Model("oil-refinery", (5, 5), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    g = lambda d=.4: fill("green", d)                            # noqa: E731
    slab(b, 1, 1, 159, 159, 4, 1)
    b.box((6, 4, 14), (154, 6, 146), fill("green", -.2), up=fill("char", .2) + grate() + box(0, 0, 148, 5, "green", .3) + box(0, -1, 148, 5, "green", .3) + box(0, 0, 5, 132, "green", .3) + box(-1, 0, 5, 132, "green", .3) + box(0, 60, 148, 6, "green", .3) + box(76, 0, 6, 132, "green", .3))
    # the column: skirt, wide shell, swage, narrow shell, head. Unrolled 128, south at 64
    C = (46, 44)
    vcyl(b, C, 20, 6, 26, g(0) + bolts(y=17, pitch=4) + box(58, 6, 12, 14, "char", -1.5))
    vcyl(b, C, 22, 24, 29, fill("char", .4) + bolts(y=1, pitch=5), n=16, cap=fill("char", .5), rim=False, down=("char", -1))
    vcyl(b, C, 20, 28, 125, lagging(.4, 14, "green", 24) + bars(2, 74, 34, 4, 13) + text("C1", 56, 38) + run(30, 30, 22) + run(101, 58, 26) + run(84, 72, 18))
    cone(b, C, 20, 15, 124, 136, g(.5) + hseam(2), inside=None)
    vcyl(b, C, 15, 135, 198, lagging(0, 14, "alu", 24), n=16)
    vcyl(b, C, 16, 196, 201, g(.5) + bolts(y=2, pitch=4), n=16, down=("green", -1))
    cone(b, C, 15, 7, 201, 208, g(.7))
    vcyl(b, C, 7, 206, 211, g(.5), g(.9), n=8, rim=False)
    lamp(b, (44, 211, 42), (48, 215, 46), "red", 0)
    for y, r, s in ((76, 27, "nsew"), (128, 27, "nsew"), (178, 21, "nsew")):
        deck(b, (C[0] - r, C[1] - r), (C[0] + r, C[1] + r), y, s)
        lamp(b, (C[0] + r - 5, y - 3, C[1] + r - 5), (C[0] + r - 1, y, C[1] + r - 1))
    for x0, y0, y1, z in ((26, 6, 92, 70), (56, 79, 144, 71), (40, 131, 194, 64)):
        ladder_at(b, (x0, y0, z), (x0 + 8, y1, z + 1))
    # overhead line, out of the head and straight down to the rack
    hcyl(b, "x", (203, 44), 5, 50, 74, lagged(.2), (None, None), n=8)
    vcyl(b, (74, 44), 5, 72, 208, lagging(.2, 16), n=8, cap=fill("alu", .4), rim=False)
    # fired heater: a clad green house on legs, burners below, stack above
    for x in (92, 146):
        for z in (14, 56):
            b.box((x, 6, z), (x + 6, 22, z + 6), fill("char", 0))
    hs = clad("green", .3, 5, (24,))
    b.box((90, 22, 12), (154, 66, 64), hs, south=hs + door(6, 26, 14, 17) + box(26, 8, 10, 6, "char", -1) + light(28, 10, 6, 2, "fire", 2) + text("H2", 48, 6) + run(40, 6, 20), east=hs + louvre(8, 6, 36, 10) + box(8, 30, 8, 5, "char", -1) + light(10, 31, 4, 2, "fire", 2) + run(34, 18, 18),
          north=hs + louvre(12, 8, 40, 10), west=hs, down=fill("brick", -1) + light(None, None, 44, 30, "fire", 1))
    b.box((89, 20, 11), (155, 25, 65), fill("char", .3) + bolts(y=2, pitch=8))
    m.part("burners").box((100, 11, 22), (144, 15, 54), Paint(lambda f: [f.set(x, y, ("fire", (3, 2, 1, 2)[(x // 3 + y) % 4], 1) if x % 12 < 8 else ("fire", 0, 1)) for y in range(f.h) for x in range(f.w)] and None), only=("north", "south", "east", "west"), solid=False)
    b.box((87, 63, 9), (157, 66, 67), g(.2), down=g(-1))
    slope(b, (88, 10), (156, 66), 65, 15, (20, 16), g(.6) + vseam(17, 34, 51))
    b.box((108, 79, 26), (136, 84, 50), fill("char", .3), up=fill("char", .4))
    vcyl(b, (122, 38), 10, 84, 150, fill("alu", -.3) + hseam(16, 32, 48) + smudge(32, 0, 90, 22, -1.8) + run(20, 10, 22), n=16)
    vcyl(b, (122, 38), 12, 144, 150, fill("char", .4), fill("oil", -1), n=8, rim=False, down=("char", -1))
    # pipe rack, east to west across the middle
    for x in (8, 78, 148):
        for z in (74, 98):
            b.box((x, 6, z), (x + 5, 56, z + 4), fill("char", .2), only=FACES[1:])
        b.box((x, 52, 72), (x + 5, 57, 104), fill("green", .3) + bolts(y=2, pitch=6))
        b.box((x, 32, 72), (x + 5, 36, 104), fill("char", .3))
    for z, r_, mm, d in ((78, 4, "alu", .2), (88, 5, "alu", .5), (98, 4, "green", .4)):
        hcyl(b, "x", (57 + r_, z), r_, 4, 156, lagged(d, 16, mm), (fill(mm, d - .6),) * 2, n=8, under=False)
    b.box((4, 36, 74), (156, 39, 82), fill("galv", -.3), up=tray())
    hcyl(b, "x", (41, 92), 4, 4, 156, lagged(-.2, 16), (fill("alu", -.6),) * 2, n=8, under=False)
    # receiver drum, long and level across the south
    hcyl(b, "x", (38, 126), 15, 12, 100, lambda a: ("char", .4) if a in (18, 19, 20, 68, 69, 70) else ("green", -1 if a in (1, 44, 86) else .5), (g(.4) + bolts(y=14, pitch=4), g(.4) + box(9, 9, 12, 12, "green", .8) + bolts(y=14, pitch=4)), n=16)
    for x in (28, 78):
        b.box((x, 6, 114), (x + 7, 30, 138), fill("char", .2) + hseam(3))
    vcyl(b, (56, 126), 5, 52, 60, g(.5) + bolts(y=1, pitch=3), fill("steel", 0), n=8, rim=False)
    # exchangers: two shells, one above the other
    for y in (20, 42):
        hcyl(b, "z", (y, 128), 10, 108, 144, lambda a: ("steel", .3) if a in (6, 7, 30, 31) else ("green", .5), (g(.3), g(.3) + bolts(y=9, pitch=3) + box(6, 6, 8, 8, "steel", -.6)), n=8)
    for z in (114, 134):
        b.box((117, 6, z), (139, 40, z + 4), fill("char", .1))
    pipe(b, [(128, 52, 124), (128, 58, 124), (128, 58, 102)], 5, "alu", .1)
    # connections, each on a riser to the rack
    for x in (16, 80, 144):
        nozzle(b, x, 0, True)
    for x in (48, 112):
        nozzle(b, x, 0, False)
    pipe(b, [(16, 12, 12), (16, 12, 80), (16, 58, 80)], 5, "alu", .1), pipe(b, [(80, 12, 12), (80, 12, 80), (80, 58, 80)], 5, "alu", .1)
    pipe(b, [(144, 12, 11), (144, 24, 11)], 5, "alu", -.2)
    pipe(b, [(48, 12, 148), (48, 12, 108), (48, 58, 108), (48, 58, 100)], 5, "alu", .1), pipe(b, [(112, 12, 148), (112, 12, 108), (112, 58, 108), (112, 58, 100)], 5, "alu", .1)
    # control kiosk with a gauge board
    cab = fill("green", .4) + hseam(2)
    b.box((140, 6, 108), (154, 38, 142), cab, east=cab + dial(4, 6, 3, 1) + dial(13, 6, 3, 2) + dial(22, 6, 3, 3) + light(5, 15, 3, 1, "go", 0) + light(11, 15, 3, 1, "amber", 0) + louvre(4, 20, 24, 8), south=cab + door(0, 1, 14, 30), up=fill("green", .7) + louvre(3, 6, 8, 12))
    swanneck(b, 8, 4, 150, 40, (1, 0)), swanneck(b, 150, 4, 150, 40, (-1, 0))
    return m


def models():
    return [refinery()]
