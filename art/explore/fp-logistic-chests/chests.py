"""The five chests that robots serve: an air-freight transit case with a robot
dock for a lid. One body; the job is the paint and the stencil. The same from
every side. From above: a painted square, four cream corners, a landing ring
and a mark. The dock rises between the horns to take a load, then sinks back."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint, at
from painters import T, box, fill, light, shade, text, vseam

KINDS = {"storage-chest": ("teal", "SC"), "passive-provider-chest": ("ice", "PC"), "active-provider-chest": ("rose", "AC"),
         "requester-chest": ("lime", "RC"), "buffer-chest": ("violet", "BC")}
painters.ERA.update(dict.fromkeys(KINDS, painters.LATE))
painters.PAINT.update(c for c, _ in KINDS.values())


def turned(rows):
    """One quarter drawn, four shown: the mark has no right way up."""
    n = len(rows)
    on = {(x, y) for y, r in enumerate(rows) for x, c in enumerate(r) if c == "#"}
    for _ in range(3):
        on |= {(n - 1 - y, x) for x, y in on}
    return ["".join("#" if (x, y) in on else "." for x in range(n)) for y in range(n)]


def block(n, r):                                  # a full load: a solid square
    return ["#" * n] * n


def ring(n, r):                                   # open, help yourself: a circle
    c = n / 2
    return ["".join("#" if c - r <= math.hypot(x + .5 - c, y + .5 - c) < c + .1 else "." for x in range(n)) for y in range(n)]


def wedge(n, k):
    """Four blunt arrowheads driven in to the middle from every side."""
    return turned(["".join("#" if j < k and abs(x + .5 - n / 2) < k - j else "." for x in range(n)) for j in range(n)])


def away(n, k):
    """A load in the middle and four arrowheads leaving it."""
    c = n / 2
    return turned(["".join("#" if j < k and abs(x + .5 - c) < j + 1 or max(abs(x + .5 - c), abs(j + .5 - c)) < 2 else "." for x in range(n)) for j in range(n)])


UPDOWN = ["..##........", ".####...##..", "######..##..", "..##....##..", "..##....##..", "..##....##..",
          "..##....##..", "..##....##..", "..##....##..", "..##..######", "..##...####.", "........##.."]
SWAP_SMALL = [".##.......", "####...##.", ".##....##.", ".##....##.", ".##....##.", ".##....##.", ".##....##.", ".##....##.", ".##...####", ".......##."]
BIG = {"storage-chest": block(10, 0), "passive-provider-chest": ring(12, 3), "active-provider-chest": away(14, 3),
       "requester-chest": wedge(14, 5), "buffer-chest": UPDOWN}
SMALL = {"storage-chest": block(6, 0), "passive-provider-chest": ring(8, 2), "active-provider-chest": away(10, 2),
         "requester-chest": wedge(10, 3), "buffer-chest": SWAP_SMALL}


INKED = {"ice": ("ink", 0), "lime": ("ink", 0)}                     # the pale paints take a black stencil


def mark(rows, paint, y=None):
    def fn(f):
        X, Y = (f.w - len(rows[0])) // 2, (f.h - len(rows)) // 2 if y is None else y
        for j, r in enumerate(rows):
            for i, c in enumerate(r):
                if c == "#":
                    f.set(X + i, Y + j, T(*INKED.get(paint, ("stencil", 2))))
    return Paint(fn)


def landing(f):
    """A dark touch-down ring, broken by four copper charging contacts."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            a, b = x + .5 - c, y + .5 - c
            if 9 <= math.hypot(a, b) < 10.6:
                f.set(x, y, T("copper", 1) if min(abs(a), abs(b)) < 2 else T("graphite", .6))


def chest(name):
    paint, code = KINDS[name]
    m = Model(name, (1, 1), "none", res=32, contact=0, pose={"work": 0})
    b = m.part("body")
    gr, cr, c = fill("graphite", .8), fill("cream", .5), fill(paint, .3)
    for x in (5, 21):                               # two runners, with room for forks between
        b.box((x, 0, 3), (x + 6, 4, 29), gr)
    # cream case in the robots' paint, a placard in the job's, a lamp and the stencilled code
    s = (cr + vseam(3, -4) + box(0, 0, 24, 1, "graphite", .4) + box(5, 1, 14, 13, "graphite", .8) + box(6, 1, 12, 12, paint, .8) + at(6, 2, 12, 10, mark(SMALL[name], paint))
         + text(code, 6, 15, "ink") + box(14, 15, 5, 4, "graphite", .8) + light(15, 16, 3, 2, "go", 0))
    b.box((4, 4, 4), (28, 24, 28), s, down=gr)
    b.box((3, 23, 3), (29, 27, 29), c + shade(0, 3, 26, 1, -1) + box(6, 1, 3, 3, "graphite", 1) + box(-7, 1, 3, 3, "graphite", 1), up=fill(paint, .8) + box(None, None, 22, 22, "graphite", .2))
    for x in (2, 26):                               # dark corner posts, and the cream horns that guide a robot down
        for z in (2, 26):
            b.box((x, 2, z), (x + 4, 28, z + 4), gr, side=gr + box(1, 2, 2, 3, "ink") + box(1, -3, 2, 2, "ink"))
            hx, hz = x if x < 16 else x + 1, z if z < 16 else z + 1
            b.box((hx, 28, hz), (hx + 3, 31, hz + 3), fill("cream", 1))
    d = m.part("dock", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=2, rate=1, wave="tri"))
    d.box((6, 24, 6), (26, 29, 26), c, up=fill(paint, 0) + Paint(landing) + mark(BIG[name], paint), only=("up", "north", "south", "east", "west"))
    return m


def models():
    return [chest(n) for n in KINDS]
