"""Chests: a box on two bearers with a proud lid, 21, 24 and 28 pixels tall."""
import math
from kit import anim, Model
from kit.paint import Paint
from painters import add, bars, bolts, box, castings, fill, h01, light, planks, ribs, run, shade, T, text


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
# Steel chest: a ribbed case under a proud lid, castings at its corners.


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


# ==== storage-chest, passive-provider-chest, active-provider-chest, requester-chest, buffer-chest ==== from fp-robot-chests-b/containers.py
# The five chests that robots serve: a two-metre steel cargo container with a
# sliding roof hatch. One body; the job is the band round the top rail and the
# stencil. The upper hatch leaf rides on rails over the lower one and stands
# ajar, so the boxes in the hold can be seen; it draws right back for a load.

KINDS = {"storage-chest": ("teal", "SC"), "passive-provider-chest": ("ice", "PC"), "active-provider-chest": ("rose", "AC"),
         "requester-chest": ("lime", "RC"), "buffer-chest": ("violet", "BC")}

# Stencils: every plate has its bridges, and arrows run along the hatch.
SMALL = {
    "storage-chest": ("..###..",) * 4 + (".......",) + ("###.###",) * 4,
    "passive-provider-chest": ("..#.#..", ".##.##.") + ("##...##",) * 5 + (".##.##.", "..#.#.."),
    "active-provider-chest": ("...#...", "..###..", ".#####.", ".......", "..###..", ".......", ".#####.", "..###..", "...#..."),
    "requester-chest": (".#####.", "..###..", "...#...", ".......", "###.###", ".......", "...#...", "..###..", ".#####."),
    "buffer-chest": ("...#...", "..###..", ".#####.", "#######", ".......",
                     "#######", ".#####.", "..###..", "...#...")}
BIG = {
    "storage-chest": ("..###..",) * 4 + (".......",) + ("###.###",) * 4,
    "passive-provider-chest": ("..#.#..", ".##.##.") + ("##...##",) * 7 + (".##.##.", "..#.#.."),
    "active-provider-chest": ("...#...", "..###..", ".#####.", "#######", ".......") + (".#####.",) * 4 + (".......", "#######", ".#####.", "..###..", "...#..."),
    "requester-chest": ("#######", ".#####.", "..###..", "...#...", ".......", "###.###", "#.....#", "#.....#", "###.###", ".......", "...#...", "..###..", ".#####.", "#######"),
    "buffer-chest": ("...#...", "..###..", ".#####.", "#######", "..###..", "..###..", ".......",
                     ".......", "..###..", "..###..", "#######", ".#####.", "..###..", "...#...")}


def stencil(rows, x, y, m="ink", d=1):
    """Sprayed through a plate: thin where the wind took it."""
    def fn(f):
        X, Y = (f.w - len(rows[0])) // 2 if x is None else x, (f.h - len(rows)) // 2 if y is None else y
        for j, r in enumerate(rows):
            for i, c in enumerate(r):
                w = h01(X + i, Y + j, 5)
                if c == "#":
                    f.set(X + i, Y + j, T(m, d) if w < .85 else T("char", -1))
    return Paint(fn)


def corrugated(x0=0, x1=None, pitch=5):
    """Pressed sheet: lit flank, crown, shaded flank, valley."""
    def fn(f):
        for y in range(1, f.h - 1):
            for x in range(x0, f.w if x1 is None else x1):
                add(f, x, y, (1, .5, .2, -1.2, -1.9)[(x - x0) % pitch])
    return Paint(fn)


def scuff(*at_, m="steel", d=.6):
    """Bare metal where something slid along: (x, y, length)."""
    return Paint(lambda f: [f.set((x if x >= 0 else f.w + x) + i, y if y >= 0 else f.h + y, T(m, d - .8 * h01(i, y, 9))) for x, y, n in at_ for i in range(n) if h01(x + i, y, 14) > .25] and None)


def post(f, lamp=False):
    """Corner post between two cast ISO corners, each with its slot. One post
    on every side has a status lamp sunk in it, under the casting."""
    if lamp:
        f.rect(1, 7, 1, 5, T("ink"))
        f.rect(1, 8, 1, 2, ("cold", 4, 1))
    for y in (0, f.h - 5):
        f.rect(0, y, f.w, 5, T("steel", -.1))
        f.rect(1, y + 1, f.w - 2, 3, T("ink"))
    for x in range(f.w):
        add(f, x, 5, -1.1), add(f, x, f.h - 6, -.7)


def forks(f):
    """Two fork pockets through the bottom rail, their lower lips rubbed bright."""
    for x in (5, f.w - 11):
        f.rect(x, 1, 6, 3, T("ink"))
        for i in range(6):
            f.set(x + i, 4, T("steel", .5 - h01(x, i, 3)))


def label(x, y, c):
    """A paper load label: a strip in the job's colour over a bar code."""
    return box(x, y, 7, 5, "stencil", .8) + box(x, y, 7, 1, c, .6) + Paint(lambda f: [f.rect(x + 1 + i, y + 2, 1, 2, T("ink")) for i in (0, 2, 4)] and None)


def chest_robot(name):
    c, code = KINDS[name]
    m = Model(name, (1, 1), "none", res=32, contact=0, pose={"work": 0})
    b = m.part("body")
    galv, cream, band = fill("galv", -.4), fill("cream", .2), fill(c, .1)
    see = ("up", "north", "south", "east", "west")
    for lo, hi in (((4, 6, 4), (28, 24, 6)), ((4, 6, 26), (28, 24, 28)), ((4, 6, 6), (6, 24, 26)), ((26, 6, 6), (28, 24, 26)), ((6, 6, 6), (26, 12, 26))):
        b.box(lo, hi, None)                         # the steel itself, unseen: it shades what is round it
    # bottom rail, corrugated sides with a flat for the data, door end
    rail = fill("char", .5)
    b.box((3, 1, 3), (29, 6, 29), rail, only=see, up=fill("char", .8), east=rail + Paint(forks), west=rail + Paint(forks))
    wall = cream + corrugated(1, 12) + corrugated(22, 24) + shade(12, 0, 1, 18, .5) + shade(21, 0, 1, 18, -.9)
    data = wall + text(code, 14, 1, "ink", 1) + stencil(SMALL[name], 14, 7) + label(3, 11, c) + run(4, 0, 8) + run(11, 0, 5)
    doors = (cream + box(1, 0, 22, 1, "rubber", 0) + box(12, 1, 1, 17, "rubber", -.4) + shade(13, 1, 1, 17, .6) + shade(1, 1, 1, 17, -1.2) + shade(22, 1, 1, 17, -1.2)
             + box(2, 1, 3, 17, c, .1) + stencil(SMALL[name], 14, 1))
    b.box((4, 6, 4), (28, 24, 28), data, south=doors, only=see[1:], solid=False).clean = True
    for x in (2, 27):                               # corner posts
        for z in (2, 27):
            shaft, lit = galv + Paint(post), galv + Paint(lambda f: post(f, True))
            side = {(27, 27): "south", (27, 2): "east", (2, 2): "north", (2, 27): "west"}[x, z]
            b.box((x, 0, z), (x + 3, 30, z + 3), shaft, only=see, up=fill("steel", 0) + box(1, 1, 1, 1, "ink"), **{side: lit})
    # top rail in the job's paint, round the hatchway, a rubber seal inside
    seal = {"s": (0, -1, 22, 1), "n": (0, 0, 22, 1), "e": (-1, 0, 1, 22), "w": (0, 0, 1, 22)}
    wear = {"north": ((4, 1, 5), (17, 0, 3)), "south": ((2, 0, 3), (13, 3, 3)), "east": ((9, 0, 4), (15, 1, 2)), "west": ((5, 3, 2), (12, 0, 6))}
    for lo, hi, out, d in (((5, 24, 3), (27, 28, 6), "north", "s"), ((5, 24, 26), (27, 28, 29), "south", "n"), ((3, 24, 5), (6, 28, 27), "west", "e"), ((26, 24, 5), (29, 28, 27), "east", "w")):
        b.box(lo, hi, band, only=("up", out), up=band + box(*seal[d], "rubber"), **{out: band + scuff(*wear[out])})
    # the hold and what is in it
    b.box((6, 12, 6), (26, 13, 26), None, up=fill("char", -1.5), solid=False)
    for lo, hi, d in (((26, 13, 6), (27, 28, 26), "west"), ((6, 13, 5), (26, 29, 6), "south"), ((6, 13, 26), (26, 29, 27), "north"), ((15, 13, 6), (16, 28, 26), "east")):
        b.box(lo, hi, fill("char", -.4), only=(d,), solid=False)
    b.box((17, 13, 7), (25, 26, 15), planks(1.2, "v", 4), only=("up", "south", "west"))
    b.box((17, 13, 16), (25, 23, 21), fill("galv", 1), only=("up", "south", "west", "north"), up=fill("galv", 1.2) + box(3, 1, 3, 3, "char", 0))
    b.box((18, 13, 22), (25, 25, 26), planks(.9, "h", 3), only=("up", "west", "north"))
    # hatch: lower leaf let in flush, rails, upper leaf riding over it
    b.box((6, 24, 6), (16, 28, 26), band, only=("up",))
    for z, out in ((5, "north"), (26, "south")):
        b.box((5, 28, z), (27, 29, z + 1), fill("steel", .2), only=("up", out))
    # doors: two lock rods, a cross handle, the electronic lock with its lamp under a hood
    for x in (10, 25):
        b.box((x, 6, 28), (x + 1, 24, 29), fill("galv", .8), only=("south", "east", "west"))
    b.box((10, 10, 28), (26, 11, 29), fill("galv", .8), only=("south", "up"))
    lock = fill("steel", -1.2)
    b.box((14, 8, 28), (19, 13, 30), lock, only=see, south=lock + box(1, 1, 3, 2, "steel", .6) + box(2, 2, 1, 2, "ink"))
    h = m.part("hatch", anim=anim("slide", (0, 0, 0), (-1, 0, 0), "work", scale=2, rate=.5, wave="tri"))
    leaf = (cream + box(-1, 0, 2, 20, c, .2) + shade(0, 0, 9, 1, .4) + shade(0, 19, 9, 1, -.5) + shade(8, 0, 1, 20, -.7)
            + box(1, 1, 2, 1, "copper", .5) + box(6, 1, 2, 1, "copper", .5) + box(1, -2, 2, 1, "copper", .5) + box(6, -2, 2, 1, "copper", .5)
            + stencil(BIG[name], 1, None))
    q = h.box((8, 28, 6), (19, 30, 26), cream, only=see, up=leaf, east=fill("rubber") + light(8, 1, 4, 1, "room", 2))
    q.clean = True
    return m


MODELS = {
    "wooden-chest": wooden,
    "iron-chest": iron,
    "steel-chest": chest,
    "storage-chest": lambda: chest_robot("storage-chest"),
    "passive-provider-chest": lambda: chest_robot("passive-provider-chest"),
    "active-provider-chest": lambda: chest_robot("active-provider-chest"),
    "requester-chest": lambda: chest_robot("requester-chest"),
    "buffer-chest": lambda: chest_robot("buffer-chest"),
}
