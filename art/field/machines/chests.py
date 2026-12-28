"""Chests: a box on two bearers with a proud lid, 21, 24 and 28 pixels tall."""
import math
from kit import Model
from kit.paint import Paint
from painters import bars, bolts, box, castings, fill, planks, ribs, run, T, text


# ==== wooden-chest, iron-chest ==== from fp-early-chests/chests.py
# The two early chests: a battened timber crate, then a strapped iron strongbox.
# Steel's chest (bw-field/utility.py) is the third; each stands 4 pixels taller.


def rope():
    """Three-strand manila: a slanting lay."""
    return Paint(lambda f: [f.set(x, y, T("canvas", 2 if (x + y) % 4 else 1)) for y in range(f.h) for x in range(f.w)])


def nails(*at):
    return Paint(lambda f: [f.set(x if x >= 0 else f.w + x, y if y >= 0 else f.h + y, T("char", -1)) for x, y in at] and None)


def wooden():
    m = Model("wooden-chest", (1, 1), "none", res=32, contact=0)
    b = m.part("body")
    new = lambda d=0, along="h": planks(d + .6, along, 5)                   # noqa: E731
    for x in (6, 22):                                            # bearers, their ends proud of the crate
        b.box((x, 0, 3), (x + 4, 4, 29), planks(-1.2, "h", 9))
    side = planks(.1, "h", 5)
    b.box((5, 4, 6), (27, 17, 26), side, north=side + text("50", 8, 5), south=side + text("C1", 8, 5),
          up=planks(-.2, "h", 5))
    for x in (6, 22):                                            # battens up both long sides
        b.box((x, 4, 4), (x + 4, 17, 28), new(0, "v") + nails((1, 2), (2, 7), (1, 11)))
    b.box((4, 17, 4), (28, 19, 28), new(-.3), up=planks(.3, "h", 6))
    for x in (6, 22):                                            # and across the lid
        b.box((x, 19, 4), (x + 4, 21, 28), new(.3, "v") + nails((1, 2), (2, 8), (1, 14), (2, 21)))
    for x0, x1, r0, r1 in ((27, 29, 29, 31), (3, 5, 1, 3)):      # end cleats, rope beckets
        b.box((x0, 11, 7), (x1, 15, 25), new(0))
        see = ("up", "north", "south", "east" if x0 > 16 else "west")
        for z in (10, 20):
            b.box((r0, 7, z), (r1, 14, z + 2), rope(), only=see).raw = True
        b.box((r0, 5, 10), (r1, 7, 22), rope(), only=see).raw = True
    return m
STRAPS = (8, 20)                     # west edges


def bands(x0):
    """The two straps, carried on over a face whose west edge is at x0."""
    def fn(f):
        for x in STRAPS:
            for i in range(max(0, x - x0), min(f.w, x + 4 - x0)):
                for y in range(f.h):
                    if f.get(i, y):
                        f.set(i, y, T("steel", -.8 + (.9 if i == x + 1 - x0 and y % 4 == 1 else 0)))
    return Paint(fn)
LEAN = math.degrees(math.atan2(3, 4))


def gable(paint):
    """The lid's end plate, cut to stay just inside its two canted plates."""
    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                if min(x, f.w - 1 - x) < .75 * (f.h - y) - .3:
                    f.set(x, y, None)
    return Paint(fn)


def iron():
    m = Model("iron-chest", (1, 1), "none", res=32, contact=0)
    b = m.part("body")
    for z in (5, 22):                                            # angle-iron runners
        b.box((4, 0, z), (28, 3, z + 5), fill("char", -.6))
    s = fill("iron", 1.4) + bolts(y=1, pitch=3) + bolts(y=-3, pitch=3)
    b.box((4, 3, 4), (28, 17, 28), s, south=s + text("C3", 9, 6) + run(8, 11, 3), north=s + text("C3", 9, 6) + run(15, 10, 4),
          east=s + run(4, 3, 9) + run(19, 9, 5), west=s + run(18, 3, 9))
    strap = fill("steel", -1.1) + bolts(x=1, pitch=4)
    for x in STRAPS:                                             # straps right round
        b.box((x, 2, 3), (x + 4, 17, 29), strap)
    rim = fill("iron", 1.2) + bolts(y=1, pitch=3)
    b.box((3, 17, 3), (29, 20, 29), rim, up=fill("iron", .4), south=rim + bands(3), north=rim + bands(3))
    lid = fill("iron", 1.2)                                      # canted lid: 4 up, 3 in, so its plates are exactly 5 deep
    b.box((4, 20, 4), (28, 24, 28), lid, east=gable(lid), west=gable(lid), only=("east", "west"), solid=False)
    b.box((4, 20, 7), (28, 24, 25), lid, up=fill("iron", .9) + bands(4) + bolts(y=1, pitch=3) + bolts(y=-3, pitch=3), only=("up",))
    for d, z, piv, a in (("south", 27, 28, -LEAN), ("north", 4, 4, LEAN)):
        b.box((4, 20, z), (28, 25, z + 1), lid, only=("east", "west", d), solid=False, rot=("x", a, (4, 20, piv)), **{d: lid + bands(4)}).facet = "lrb"
    for x in STRAPS:                                             # hasps over their staples
        b.box((x + 1, 12, 29), (x + 3, 19, 30), fill("char", 1.2) + box(0, 4, 2, 1, "ink"))
    for x0, x1 in ((28, 31), (1, 4)):                            # carrying handles
        for z in (9, 21):
            b.box((x0, 11, z), (x1, 14, z + 2), fill("steel", -.6))
        g = (x0 + 1, x1) if x0 > 16 else (x0, x1 - 1)
        b.box((g[0], 11, 11), (g[1], 13, 21), fill("steel", .6))
    return m


# ==== steel-chest ==== from bw-field/utility.py
# Pole, substation, chest, pipe, tank and beacon.


def chest():
    m = Model("steel-chest", (1, 1), "none", res=32, contact=0)
    b = m.part("body")
    for x in (4, 22):
        b.box((x, 0, 3), (x + 6, 4, 29), fill("char", -.4))
    s = fill("steel", -1) + ribs(6, 2, .9, start=3)
    b.box((4, 4, 4), (28, 24, 28), s, south=s + box(9, 2, 7, 7, "steel", -.6) + box(11, 4, 3, 4, "char", -1) + run(5, 2, 10) + text("C7", 8, 12) + castings("char", .5, 4), east=s + castings("char", .5, 4) + run(17, 2, 9))
    for x in (3, 25):
        for z in (3, 25):
            b.box((x, 3, z), (x + 4, 25, z + 4), fill("char", .4))
    b.box((2, 24, 2), (30, 28, 30), fill("char", .6) + bolts(y=1, pitch=5), up=fill("steel", -.5) + ribs(7, 2, .5, start=5) + box(0, 0, 28, 3, "char", .6) + box(0, -1, 28, 3, "char", .6) + box(0, 0, 3, 28, "char", .6) + box(-1, 0, 3, 28, "char", .6) + bars(3, 8, 11, 3, 7, 2, "ink", .3))
    return m


MODELS = {
    "wooden-chest": wooden,
    "iron-chest": iron,
    "steel-chest": chest,
}
