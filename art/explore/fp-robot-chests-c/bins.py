"""The five chests that robots serve: a bin module out of an automated warehouse.
A galvanised angle frame holds stacked totes, their ends in view on all four
sides; one stands part drawn. Over them a cream deck with a slatted shutter and
four angle guides where a robot docks. One body: the job is the colour of the
totes, one stripe over the deck and its stencil: a load, and which way it goes."""
import painters
from kit import Model, anim
from kit.paint import Paint, at
from painters import T, add, bolts, box, fill, h01, light, shade

KINDS = {"storage-chest": ("teal", "full", ""), "passive-provider-chest": ("ice", "open", ""), "active-provider-chest": ("rose", "full", "<>"),
         "requester-chest": ("lime", "full", "><"), "buffer-chest": ("violet", "full", ">>")}
painters.ERA.update(dict.fromkeys(KINDS, painters.NEW))
painters.METAL.update({"bone", *(k[0] for k in KINDS.values())})     # moulded colour and powder coat: they scuff, they do not rust
INKED = {"ice", "lime"}                          # the pale paints take a black stencil
SIDES = ("north", "south", "east", "west")
LEG = 6                                          # length of a corner guide's leg


def each(fn):
    """fn(x, y) gives a texel, or False to leave what is there."""
    def go(f):
        for y in range(f.h):
            for x in range(f.w):
                t = fn(x, y, f)
                if t is not False:
                    f.set(x, y, t)
    return Paint(go)


def cut(x, y, w, h):
    return Paint(lambda f: f.rect(x, y, w, h, None))


def stamp(paint, x, y, rows, d0=.6):
    """A stencil, thin in places."""
    def fn(f):
        for j, r in enumerate(rows):
            for i, q in enumerate(r):
                if q == "#":
                    d = -.5 * h01(x + i, y + j, 5)
                    f.set(x + i, y + j, T("ink", .6 + d) if paint in INKED else T("stencil", d0 + d))
    return Paint(fn)


def load(kind, n):
    """The load: a full square, or an open one to help yourself from."""
    w = 1 if n < 8 else 2
    return ["".join("#" if kind == "full" or min(i, j, n - 1 - i, n - 1 - j) < w else "." for i in range(n)) for j in range(n)]


def head(way, h):
    """An arrowhead, h tall and half as deep, pointing east or west."""
    d = (h + 1) // 2
    r = ["".join("#" if i <= j < h - i else "." for i in range(d)) for j in range(h)]
    return r if way == ">" else [q[::-1] for q in r]


# ---- the totes ---------------------------------------------------------------------
def tote(c, x, y, w, h, d=0.):
    """One tote's end under its rim: shadow, a card in its holder, a pull."""
    def fn(f):
        f.rect(x, y, w, h, T(c, d))
        for i in range(x, x + w):
            add(f, i, y, -1), add(f, i, y + h - 1, -.5)
        f.rect(x + 1, y + 1, 3, 2, T("stencil", .5))
        f.set(x + 2, y + 2, T("stencil", -.9))
        f.rect(x + w - 3, y + 1, 2, 1, T("ink", 0))
        for i in range(x + w - 3, x + w - 1):
            add(f, i, y + 2, .9)
    return Paint(fn)


def stack(c, kind, flow):
    """22 by 23: two rows of two small totes over one deep bin with the stencil."""
    p = fill(c, -2.6) + box(1, 1, 10, 1, c, .9) + box(11, 1, 10, 1, "galv", .2) + shade(10, 1, 2, 1, -1.5)
    p += tote(c, 2, 2, 8, 4, .6) + tote("galv", 12, 2, 8, 4, -.7)
    p += tote(c, 2, 7, 8, 4, .4) + tote(c, 12, 7, 8, 4, .2)
    p += box(1, 12, 20, 11, c, .3) + shade(1, 12, 20, 1, -1) + shade(1, 20, 20, 3, -.8)
    p += box(2, 15, 3, 2, "steel", .3) + box(2, 16, 2, 1, "char", 0)
    p += stamp(c, 11, 14, load(kind, 5), .3)
    if flow:
        p += stamp(c, 7, 14, head(flow[0], 5), .3) + stamp(c, 17, 14, head(flow[1], 5), .3)
    return p


def goods(x, z):
    """What lies in a tote: cartons with a strip of tape, a few plates."""
    k = x // 5
    m, d = (("crate", 2), ("steel", .8), ("crate", 1.5), ("copper", 0), ("crate", 1.8))[k % 5]
    return T("canvas", 3) if m == "crate" and x % 5 == 2 else T(m, d - (1.6 if x % 5 == 4 else 0) + .5 * h01(x, z, 9))


def inside(c):
    """Down through the slot: the top tote's rim and what is in it."""
    return fill("ink", 0) + each(lambda x, z, f: T(c, .8) if 2 <= x < 20 and z in (18, 19) else goods(x, z) if 3 <= x < 19 and 9 <= z < 18 else False)


def drawn(c, d):
    """The top of the tote that stands out: rim round three sides, cartons inside."""
    def fn(x, y, f):
        out = {"south": f.h - 1 - y, "north": y, "east": f.w - 1 - x, "west": x}[d]
        a, n = (x, f.w) if d in ("north", "south") else (y, f.h)
        return T(c, .7) if out == 0 or a in (0, n - 1) else goods(a + 4, out)
    return each(fn)


# ---- the frame ---------------------------------------------------------------------
def frame(inner=False):
    """26 by 22: two slotted uprights and a beam; the totes show between them."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, None)
        for x0, tones in ((0, (.6, 0, -.6)), (f.w - 3, (.3, 0, .2))):
            for y in range(f.h):
                for i, d in enumerate(tones):
                    f.set(x0 + i, y, T("galv", d - 1.6 if inner else d))
                if y % 4 in (2, 3) and y < 18 and not inner:
                    f.set(x0 + 1, y, T("ink", 0))
        f.rect(3, 19, f.w - 6, 3, T("bone", -1.8 if inner else 0))
        for i in range(3, f.w - 3):
            add(f, i, 19, .8), add(f, i, 21, -.8)
        for x in (4, f.w - 5):
            f.set(x, 20, T("steel", 1.5))
    return Paint(fn)


def deck(c, kind, flow):
    """28 by 28, up: cream plate, the slatted shutter's fixed run, the open slot, the stripe."""
    p = fill("bone", -.3) + bolts(y=2, pitch=6, start=9) + bolts(y=-3, pitch=6, start=9)
    p += box(6, 4, 16, 19, "steel", -.4) + box(7, 5, 14, 12, "galv", .3)
    p += each(lambda x, y, f: T(c, 0) if 5 <= y < 17 and not (x in (6, 21)) else False)
    p += stamp(c, 11, 8, load(kind, 6)) if kind == "full" else stamp(c, 10, 7, load(kind, 8))
    if flow:
        p += stamp(c, 1, 7, head(flow[0], 8)) + stamp(c, 23, 7, head(flow[1], 8))
    p += each(lambda x, y, f: add(f, x, y, -1.1) or False if 7 <= x < 21 and y in (7, 10, 13, 16) else False)
    p += scuffs((1, 23, 3, 1), (2, 24, 3, 1), (24, 3, 3, 1), (23, 2, 2, 1), (10, 24, 4, 1))
    return p + box(7, 22, 14, 1, "steel", 1) + cut(7, 17, 14, 5)


def scuffs(*spots):
    """Rubbed through to bright steel where skids and grabs have touched down."""
    return Paint(lambda f: [f.set(x + i, y + j, T("steel", .4 + h01(x + i, y + j, 6))) for x, y, w, h in spots for j in range(h) for i in range(w)] and None)


def guides(x, z, f):
    """The four angle guides, seen from above."""
    a, b = min(x, 27 - x), min(z, 27 - z)
    return T("steel", 1.4) if min(a, b) == 0 and max(a, b) < LEG else None


def edge(*marks):
    """28 by 6: the deck's cream edge under the two guides that stand on it."""
    p = at(0, 3, 28, 3, fill("bone", .1) + shade(0, 2, 28, 1, -.7) + bolts(y=1, pitch=6, start=8))
    for q in marks:
        p += at(0, 3, 28, 3, q)
    return p + legs(-.4) + Paint(lambda f: [(add(f, x, 1, 1.6), add(f, x, 2, -1)) for x in (3, 24)] and None)


def legs(d):
    return each(lambda x, y, f: False if y > 2 else None if LEG <= x < f.w - LEG else T("steel", d + (.7 if y == 0 else 0)))


def chest(name):
    c, kind, flow = KINDS[name]
    m = Model(name, (1, 1), "none", res=32, contact=0, pose={"work": 0})
    b = m.part("body")
    for x in (3, 23):                               # four pads: a fork goes under from any side
        for z in (3, 23):
            b.box((x, 0, z), (x + 6, 3, z + 6), fill("graphite", .8), only=SIDES)
    b.box((3, 3, 3), (29, 4, 29), fill("graphite", .4), only=("up",), solid=False)      # the tray under the stack
    b.box((5, 3, 5), (27, 26, 27), stack(c, kind, flow), up=inside(c), only=(*SIDES, "up"))
    rim = fill(c, .8)
    b.box((4, 19, 4), (28, 20, 28), rim + shade(11, 0, 2, 1, -2), up=rim, only=(*SIDES, "up"))
    b.box((4, 14, 4), (28, 15, 28), rim + box(9, 0, 6, 1, "ink"), up=rim, only=(*SIDES, "up"))
    end = fill(c, 1) + shade(0, 1, 10, 4, -1.4) + at(1, 1, 8, 4, tote(c, 0, 0, 8, 4, .5))
    for d, lo, hi in (("south", (6, 15, 27), (16, 20, 31)), ("north", (16, 15, 1), (26, 20, 5)), ("east", (27, 15, 16), (31, 20, 26)), ("west", (1, 15, 6), (5, 20, 16))):
        ends = ("east", "west") if d in ("north", "south") else ("north", "south")
        b.box(lo, hi, fill(c, .1) + shade(0, 0, 4, 1, .8), up=drawn(c, d), only=(d, "up", "down", *ends), **{d: end})
    for d, e, lo, hi in (("south", "north", (3, 3, 28), (29, 25, 29)), ("north", "south", (3, 3, 3), (29, 25, 4)), ("east", "west", (28, 3, 3), (29, 25, 29)), ("west", "east", (3, 3, 3), (4, 25, 29))):
        b.box(lo, hi, frame(), only=(d, e), solid=False, **{e: frame(True)})
    show = box(4, 0, 6, 3, "graphite", 1) + light(5, 1, 4, 1, "cold", 3) + light(7, 1, 1, 1, "cold", 1)      # the count, for whoever stands there
    band = lambda x: each(lambda i, y, f: T(c, .2 - .6 * (y == 2)) if x <= i < x + 12 else None)      # noqa: E731
    tag = lambda x: box(x, 1, 4, 1, "steel", 1)     # noqa: E731
    b.box((2, 25, 2), (30, 28, 30), fill("graphite", 1), up=deck(c, kind, flow), only=("up", "down"), solid=False)
    back = fill("galv", -1.5) + legs(.5)
    for d, e, lo, hi, marks in (("south", "north", (2, 25, 29), (30, 31, 30), (show,)), ("north", "south", (2, 25, 2), (30, 31, 3), (show,)),
                                ("east", "west", (29, 25, 2), (30, 31, 30), (band(11), tag(4))), ("west", "east", (2, 25, 2), (3, 31, 30), (band(5), tag(20)))):
        b.box(lo, hi, back, only=(d, e), solid=False, **{d: edge(*marks)})
    b.box((2, 30, 2), (30, 31, 30), each(guides), only=("up",), solid=False)
    s = m.part("shutter", anim=anim("slide", (0, 0, 0), (0, 0, -1), "work", scale=4, rate=1, wave="tri"))
    s.box((8, 26, 17), (24, 27, 21), fill("galv", .2) + box(0, 2, 16, 2, "graphite", 1) + box(5, 2, 6, 1, "steel", 1), only=("up", "south"))
    return m


def models():
    return [chest(n) for n in KINDS]
