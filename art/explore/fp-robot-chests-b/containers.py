"""The five chests that robots serve: a two-metre steel cargo container with a
sliding roof hatch. One body; the job is the band round the top rail and the
stencil. The upper hatch leaf rides on rails over the lower one and stands
ajar, so the boxes in the hold can be seen; it draws right back for a load."""
import painters
from kit import Model, anim
from kit.paint import Paint, at
from painters import T, add, box, fill, h01, hseam, light, planks, run, shade, text, vseam

KINDS = {"storage-chest": ("teal", "SC"), "passive-provider-chest": ("ice", "PC"), "active-provider-chest": ("rose", "AC"),
         "requester-chest": ("lime", "RC"), "buffer-chest": ("violet", "BC")}
painters.PAINT.update(c for c, _ in KINDS.values())

# Stencils: every plate has its bridges, and arrows run along the hatch.
SMALL = {
    "storage-chest": ("..###..", "..###..", "..###..", "..###..", ".......", "###.###", "###.###", "###.###", "###.###"),
    "passive-provider-chest": ("..#.#..", ".##.##.", "##...##", "##...##", "##...##", "##...##", "##...##", ".##.##.", "..#.#.."),
    "active-provider-chest": ("...#...", "..###..", ".#####.", ".......", "..###..", ".......", ".#####.", "..###..", "...#..."),
    "requester-chest": (".#####.", "..###..", "...#...", ".......", "..#.#..", ".......", "...#...", "..###..", ".#####."),
    "buffer-chest": (".#.....", "###....", ".#...#.", ".#...#.", ".#...#.", ".#...#.", ".#...#.", "....###", ".....#.")}
BIG = {
    "storage-chest": ("..#####..", "..#####..", "..#####..", "..#####..", "..#####..", ".........", "####.####", "####.####", "####.####", "####.####", "####.####"),
    "passive-provider-chest": ("..##.##..", ".###.###.", "###...###", "##.....##", "##.....##", "##.....##", "##.....##", "##.....##", "###...###", ".###.###.", "..##.##.."),
    "active-provider-chest": ("....#....", "...###...", "..#####..", ".#######.", ".........", "..#####..", "..#####..", "..#####..", "..#####..", ".........", ".#######.", "..#####..", "...###...", "....#...."),
    "requester-chest": (".#######.", "..#####..", "...###...", "....#....", ".........", ".###.###.", ".#.....#.", ".#.....#.", ".###.###.", ".........", "....#....", "...###...", "..#####..", ".#######."),
    "buffer-chest": ("..#......", ".###.....", "#####....", "..#...#..", "..#...#..", "..#...#..", "..#...#..", "..#...#..", "..#...#..", "..#...#..", "....#####", ".....###.", "......#..")}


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


def chest(name):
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
            + stencil(BIG[name], 0, None))
    q = h.box((8, 28, 6), (19, 30, 26), cream, only=see, up=leaf, east=fill("rubber") + light(8, 1, 4, 1, "room", 2))
    q.clean = True
    return m


def models():
    return [chest(n) for n in KINDS]
