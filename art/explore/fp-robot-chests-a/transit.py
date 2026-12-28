"""The five chests that robots serve, variation A: a moulded air-freight transit
case. A ribbed composite tub on two runners slotted for forks from any side, an
aluminium parting frame with its gasket, two draw latches in front, two hinges
behind, a spring handle in each end. The deep lid is the robots' cream; its edge
is painted for the job. Between two stacking ridges a steel docking plate is let
into the lid, with contacts, guide lamps and the mark. It rises to meet a robot."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import NOTHING, T, add, box, fill, h01, light, noise, shade, text

KINDS = {"storage-chest": ("teal", "SC"), "passive-provider-chest": ("ice", "PC"), "active-provider-chest": ("rose", "AC"),
         "requester-chest": ("lime", "RC"), "buffer-chest": ("violet", "BC")}
painters.ERA.update(dict.fromkeys(KINDS, painters.NEW))              # late, but it lives outdoors and is handled
painters.PAINT.update(c for c, _ in KINDS.values())

# ---- the marks: black stencils on bare plate, with bridges ------------------------------
UP10 = ["....##....", "...####...", "..######..", ".########.", "##########", "..........", "...####...", "...####...", "...####...", "...####..."]
UP7 = ["...#...", "..###..", "..###..", ".#####.", "#######"]
IN_OUT = ["....##....", "...####...", "..######..", ".########.", "..........", "..........", ".########.", "..######..", "...####...", "....##...."]   # mirrored: no pinwheel
BIG = {"storage-chest": ["####..####"] * 4 + [".........."] * 2 + ["####..####"] * 4, "active-provider-chest": UP10, "requester-chest": UP10[::-1], "buffer-chest": IN_OUT,
       "passive-provider-chest": ["..##..##..", ".###..###.", "####..####", "###....###", "##......##", "##......##", "###....###", "####..####", ".###..###.", "..##..##.."]}
SMALL = {"storage-chest": ["###.###"] * 2 + ["......."] + ["###.###"] * 2, "passive-provider-chest": [".###.", "#...#", "#...#", "#...#", ".###."],
         "active-provider-chest": UP7, "requester-chest": UP7[::-1], "buffer-chest": ["..###..", "#######", ".......", "#######", "..###.."]}


def stencil(rows, x, y, m="stencil", d=0.):
    def fn(f):
        X = (f.w - len(rows[0])) // 2 if x is None else x
        Y = (f.h - len(rows)) // 2 if y is None else y
        for j, r in enumerate(rows):
            for i, c in enumerate(r):
                if c == "#":
                    f.set(X + i, Y + j, T(m, d + .5 - .8 * h01(X + i, Y + j, 5)))
    return Paint(fn)


# ---- a moulded box: four sides and four cut corners ----------------------------------
def moulding(p, a, s, r, w, y0, y1, side, corner, up=None, rim=None, down=None, clean=False, well=None, **faces):
    """`a` half the width, `s` half a flat side, `r` from the middle to a cut corner, `w` half that corner's width.
    The top is a square drawing cut to texels inside the outline; `rim` (material, tone) fills up to the true edge."""
    c, turn = 16, ("y", 45, (16, y0, 16))
    out = [p.box((c - s, y0, c - a), (c + s, y1, c + a), side, only=("north", "south"), solid=False, **{k: v for k, v in faces.items() if k in ("north", "south")}),
           p.box((c - a, y0, c - s), (c + a, y1, c + s), side, only=("east", "west"), solid=False, **{k: v for k, v in faces.items() if k in ("east", "west")}),
           p.box((c - w, y0, c - r), (c + w, y1, c + r), corner, only=("north", "south"), solid=False, rot=turn),
           p.box((c - r, y0, c - w), (c + r, y1, c + w), corner, only=("east", "west"), solid=False, rot=turn)]

    def cap(paint):
        def fn(f):
            paint(f)
            for y in range(f.h):
                for x in range(f.w):
                    if abs(x + .5 - a) + abs(y + .5 - a) + 1 > r * math.sqrt(2) + .1:
                        f.set(x, y, None)
        return Paint(fn)
    if rim:
        for lo, hi in (((c - w, c - r), (c + w, c + r)), ((c - r, c - w), (c + r, c + w))):
            ends = Paint(lambda f: [f.set(x, y, T(*rim)) for y in range(f.h) for x in range(f.w) if max(abs(x + .5 - f.w / 2), abs(y + .5 - f.h / 2)) > r - 2] and None)
            p.box((lo[0], y1 - 1, lo[1]), (hi[0], y1, hi[1]), None, up=ends, solid=False, rot=turn).raw = True
    if up:
        p.box((c - a, y1 - 1, c - a), (c + a, y1, c + a), None, up=cap(up), solid=False).raw = True
    if down:
        p.box((c - a, y0, c - a), (c + a, y0 + 1, c + a), None, down=cap(down), solid=False)
    for b in out:
        b.facet, b.clean = "lr", clean
    for lo, hi in (((c - s, c - a), (c + s, c + a)), ((c - a, c - s), (c + a, c + s))):   # unseen solid, for shade
        if not well:
            p.box((lo[0], y0, lo[1]), (hi[0], y1, hi[1]), None)
            continue
        p.box((lo[0], y0, lo[1]), (hi[0], y1 - well[1], hi[1]), None)
        g = well[0]
        for l, h in ((lo, (hi[0], c - g)), ((lo[0], c + g), hi), (lo, (c - g, hi[1])), ((c + g, lo[1]), hi)):
            p.box((l[0], y1 - well[1], l[1]), (h[0], y1, h[1]), None)


def corrugated(x, y, w, h):
    """Moulded ribs: soft crown, dark valley, four texels apart."""
    def fn(f):
        for j in range(y, y + h):
            for i in range(x, x + w):
                add(f, i, j, (1.0, .5, -2.2, -.7)[(i - x) % 4])
        for i in range(x, x + w):                                    # the ribs die into the wall
            add(f, i, y, -.5 if (i - x) % 4 < 2 else .7)
            add(f, i, y + h - 1, .7 if (i - x) % 4 > 1 else 0)
    return Paint(fn)


def scuffs(under, seed, much, rows):
    """Where it is knocked and stacked the paint goes: `rows` are the edges that take it."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = min(abs(y - r) for r in rows) if rows else min(x, y, f.w - 1 - x, f.h - 1 - y)
                if f.get(x, y) and e < 1 and noise(x, y, 4, seed) > much:
                    f.set(x, y, T(under, .2 + .6 * h01(x, y, seed)))
    return Paint(fn)


def streaks(y, h, seed, d=-.6):
    """Rain and dust, down from the paint's edge."""
    def fn(f):
        for x in range(f.w):
            if h01(x, seed, 13) > .72:
                for j in range(y, min(f.h, y + 2 + int(h * h01(x, seed, 14)))):
                    add(f, x, j, d)
    return Paint(fn)


def art(rows, key, x, y):
    return Paint(lambda f: [f.set(x + i, y + j, T(*key[c])) for j, r in enumerate(rows) for i, c in enumerate(r) if c in key] and None)


LATCH = [".kk.", "skks", "shhs", "skks", "sWWs", "swws", "sDDs", "ssss"]                    # a keeper on the lid, the folded wing under it
LATCH_KEY = {".": ("steel", -1.2), "s": ("steel", -.7), "k": ("steel", .2), "h": ("char", .3), "W": ("steel", 1.7), "w": ("steel", .8), "D": ("char", -.6)}
LABEL = ["wwwwwwww", "wiwiiwiw", "wiwiiwiw", "wwwwwwww", "wggggwww"]
LABEL_KEY = {"w": ("white", -.2), "i": ("ink", 0), "g": ("white", -1.6)}
TUB, SEAM, LID, TOP = 4, 14, 17, 28                                 # heights: under the tub, the parting frame, the lid, its deck


def chest(name):
    paint, code = KINDS[name]
    own = 13 * list(KINDS).index(name)                               # each has had its own knocks
    m = Model(name, (1, 1), "none", res=32, contact=0, pose={"work": 0})
    b = m.part("body")
    tub, cr = fill("char", 1.8), fill("cream", .4)
    sides = ("north", "south", "east", "west")

    # two runners, cut away in the middle so that forks enter from any side
    slot = Paint(lambda f: [f.set(x, y, None) for y in range(1, f.h) for x in range(8, f.w - 8)] and None)
    run = fill("graphite", .6) + Paint(lambda f: [f.set(x, 3, T("dirt", -1)) for x in range(f.w) if h01(x, f.w, 3) > .45] and None)
    for x in (4, 22):
        b.box((x, 0, 3), (x + 6, TUB, 29), run, east=run + slot, west=run + slot, only=sides).clean = True

    # tub: every flat side is 24 by 10
    front = tub + corrugated(0, 1, 7, 8) + corrugated(17, 1, 7, 8) + art(LABEL, LABEL_KEY, 8, 3)
    back = tub + corrugated(0, 1, 4, 8) + corrugated(20, 1, 4, 8) + text("0.9T", 5, 4)
    end = tub + corrugated(0, 1, 24, 8) + box(5, 1, 14, 6, "char", .1) + shade(5, 1, 14, 1, -1.4) + shade(5, 6, 14, 1, 2.4)
    moulding(b, 14, 12, 18, 2, TUB, SEAM, end, tub, south=front, north=back)

    # parting frame: two aluminium lips and the gasket between them
    lips = fill("alu", -.5) + box(0, 1, 24, 1, "ink", 0) + shade(0, 2, 24, 1, -.5)
    moulding(b, 15, 12, 19, 3, SEAM, LID, lips, lips, up=fill("alu", 0), rim=("alu", 0), south=lips + box(10, 0, 4, 3, "steel", -.8) + box(11, 1, 2, 1, "ink"))

    # lid: the robots' cream, its edge painted for the job and stencilled below
    rows = SMALL[name]
    n = len(rows[0])
    edge = box(0, 0, 24, 4, paint, .2) + scuffs("cream", 7 + own, .66, (0,)) + shade(0, 4, 24, 1, -.5)
    bare = cr + streaks(4, 6, 3 + own) + edge + shade(0, 10, 24, 1, -.4)
    side = bare + stencil(rows, 3, 5, "char", -1.2)                  # the ends carry the mark, front and back its letters too
    long = bare + stencil(rows, 2, 5, "char", -1.2) + text(code, 4 + n, 5, "char", -1.2)
    ring = Paint(lambda f: [f.set(x, y, T(paint, .3)) for y in range(f.h) for x in range(f.w)
                            if min(x, y, f.w - 1 - x, f.h - 1 - y) < 3 or abs(x + .5 - 14) + abs(y + .5 - 14) > 21.5] and None)
    top = fill("cream", 0) + ring + scuffs("cream", 11 + own, .76, None) + box(6, 6, 16, 16, "alu", -1.4) + Paint(lambda f: [f.set(x, y, None) for y in range(7, 21) for x in range(7, 21)] and None)
    moulding(b, 14, 12, 18, 2, LID, TOP, side, cr + box(0, 0, 6, 4, paint, .2) + shade(0, 4, 6, 1, -.5) + shade(0, 10, 6, 1, -.4), north=long, south=long, up=top, rim=(paint, .3), clean=True, well=(7, 1))
    for x in (5, 24):                                               # stacking ridges, rubbed by the case above
        b.box((x, TOP, 5), (x + 3, TOP + 2, 27), cr, up=cr + shade(0, 0, 3, 22, -.5)).clean = True

    # the well, and the plate that rises in it
    wall = fill("graphite", .6)
    for lo, hi, d in (((9, 23), (23, 24), "north"), ((9, 8), (23, 9), "south"), ((23, 9), (24, 23), "west"), ((8, 9), (9, 23), "east")):
        b.box((lo[0], TOP - 1, lo[1]), (hi[0], TOP, hi[1]), wall, only=(d,), solid=False)
    d = m.part("dock", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=1, rate=1, wave="tri"))
    contacts = Paint(lambda f: [f.set(*p, T("copper", 1.2)) for k in (6, 7) for p in ((k, 0), (k, 13), (0, k), (13, k))] and None)
    worn = Paint(lambda f: [add(f, x, y, .9 * (noise(x, y * .4, 3, 5) - .5) - .5 * (min(x, y, 13 - x, 13 - y) < 1)) for y in range(14) for x in range(14)] and None)   # rubbed by landings
    guides = Paint(lambda f: [f.set(x, y, ("cold", 3, 1)) for x in (0, 13) for y in (0, 13)] and None)
    d.box((9, TOP - 2, 9), (23, TOP - 1, 23), None, up=fill("steel", .7) + worn + contacts + guides + stencil(BIG[name], None, None, "ink", .3), solid=False).clean = True

    # two latches in front, two hinges behind, a spring handle in each end
    for x in (6, 22):
        b.box((x, SEAM - 4, 30), (x + 4, LID + 1, 32), fill("steel", -.8), south=art(LATCH, LATCH_KEY, 0, 0), only=("south", "east", "west", "up"))
    for x in (6, 21):
        b.box((x, SEAM - 1, 0), (x + 5, LID + 1, 2), fill("steel", -.5), north=fill("steel", -.9) + box(0, 1, 5, 3, "steel", .2) + shade(1, 1, 1, 3, -1.8) + shade(3, 1, 1, 3, -1.8), only=("north", "east", "west", "up"))
    grip = fill("rubber", 2) + shade(0, 1, 12, 1, -.8) + box(0, 0, 2, 2, "steel", .4) + box(-1, 0, 2, 2, "steel", .4)
    for x, e in ((30, "east"), (1, "west")):
        b.box((x, TUB + 5, 10), (x + 1, TUB + 7, 22), grip, only=(e, "up", "north", "south"))
    return m


def models():
    return [chest(n) for n in KINDS]
