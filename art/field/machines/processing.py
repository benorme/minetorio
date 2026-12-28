"""Late processing plant: the recycler, the crusher and the electromagnetic plant."""
import math
from kit import anim, Model
from kit.model import _share
from kit.paint import at, Face, Paint
from painters import (
    add, arrow, bolts, box, brushed, door, fill, frame, h01, hazard, hseam, ladder, light, louvre, noise, pane, pocket, readout, recess, shade,
    slots, T, text, vseam)
from shapes import _facets, _fill, bar, cone, hcyl, lamp, lug, pipe, round_cap, sheet, vcyl


# ==== electromagnetic-plant ==== from fp-electromagnetic-plant/epstein.py
# Electromagnetic plant: an Epstein frame, the square laminated core with a
# coil on every limb that mills test their magnet steel on, built big enough to
# work in. The laminations lap at the corners like a log cabin and run on past
# the joint. In the middle a carousel carries half-made coils round through the field.
#
# Everything but the carousel is drawn once, for the south side, and turned three
# times: the four pipe ports of the footprint make the same pinwheel.

NAME = "electromagnetic-plant"
S, C = 128, 64
AX, Y = 27, 69                                          # a limb's centre line: in from the edge, above ground
CORE = 11                                               # half the core's section
R, RC = 20, 25                                          # winding, bobbin cheek
A0, A1 = 43, 85                                         # winding, along its limb
DECK = 42


# ---- one side, turned four times ---------------------------------------------------
NEXT = {"south": "west", "west": "north", "north": "east", "east": "south", "up": "up", "down": "down"}


def _turned(p, d):
    """The same drawing on a horizontal face, a quarter turn on."""
    def fn(f):
        g = p(Face(f.h, f.w, pal=f.pal))
        for j in range(g.h):
            for i in range(g.w):
                t = g.px[j][i]
                if d == "up":
                    f.px[i][g.h - 1 - j] = t
                else:
                    f.px[g.w - 1 - i][j] = t
    return Paint(fn)


class Turn:
    """A part seen a quarter turn (clockwise from above) on, `k` times over."""

    def __init__(self, p, k):
        self.p, self.k = p, k

    def box(self, lo, hi, paint, *, side=None, only=None, rot=None, solid=True, glow=False, plate=None, **kw):
        f = dict.fromkeys(NEXT, paint)
        if side:
            f.update(dict.fromkeys(("north", "south", "east", "west"), side))
        f.update({d: v for d, v in kw.items() if v})
        if only:
            f = {d: v for d, v in f.items() if d in only}
        for _ in range(self.k):
            lo, hi = (S - hi[2], lo[1], lo[0]), (S - lo[2], hi[1], hi[0])
            f = {NEXT[d]: _turned(v, d) if v and d in ("up", "down") else v for d, v in f.items()}
            if rot:
                a, deg, q = rot
                a = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}.get(a, a)
                rot = ((-a[2], a[1], a[0]), deg, (S - q[2], q[1], q[0]))
        if plate:                                       # lettering that reads from the south on every corner
            f["up"] = f["up"] + plate
        return self.p.box(lo, hi, None, only=[d for d, v in f.items() if v], solid=solid, glow=glow, rot=rot, **{d: v for d, v in f.items() if v})


def drum(b, k, a0, a1, r, tone, ends=None):
    """A lying round body on limb k (0 south, 1 west, 2 north, 3 east), sixteen flats.
    `tone(a, q, w)`: along it from a0, across flat q (0 to 15 from the top) at w."""
    axis = "x" if k % 2 == 0 else "z"
    c = S - AX if k in (0, 3) else AX
    h, turns = _facets(r, 16)
    L = a1 - a0

    def lay(d, g):
        def fn(f):
            for j in range(f.h):
                for i in range(f.w):
                    if axis == "x":
                        a, w = (L - 1 - i if d == "north" else i), j
                    else:
                        a, w = (j, i) if d == "up" else (L - 1 - j, i) if d == "down" else (L - 1 - i if d == "east" else i, j)
                    t = tone(a, g % 16, w)
                    f.set(i, j, t if len(t) == 3 else T(*t))
        return Paint(fn)
    q0 = {"up": 0, "down": 8, "south": 4, "north": 12} if axis == "x" else {"up": 0, "down": 8, "west": 4, "east": 12}
    names = ("west", "east") if axis == "x" else ("north", "south")
    for t in turns:
        g = round(t / 22.5)
        rot = (axis, t, (a0, Y, c) if axis == "x" else (c, Y, a0))
        for dy, dq, fs in ((r, h, ("up", "down")), (h, r, ("south", "north") if axis == "x" else ("west", "east"))):
            lo, hi = ((a0, Y - dy, c - dq), (a1, Y + dy, c + dq)) if axis == "x" else ((c - dq, Y - dy, a0), (c + dq, Y + dy, a1))
            x = b.box(lo, hi, None, only=fs, solid=False, rot=rot, **{d: lay(d, q0[d] + g) for d in fs})
            x.facet = "tb" if axis == "x" else "lr" if dy == r else "tb"
    lo, hi = ((a0, Y - r, c - r), (a1, Y + r, c + r)) if axis == "x" else ((c - r, Y - r, a0), (c + r, Y + r, a1))
    _fill(b, lo, hi, axis)
    if ends:
        x = b.box(lo, hi, None, only=names, solid=False, **{n: round_cap(ends, r + .2) for n in names})
        x.facet = "lrtb"


# ---- surfaces ------------------------------------------------------------------------
def laminated(d=0, axis="h"):
    """Core steel seen on edge: thin sheets, a slightly darker one now and then."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = y if axis == "h" else x
                f.set(x, y, T("steel", d + (.6, -.9)[q % 2] - .5 * (h01(q, 3, 8) > .7)))
    return Paint(fn)


def winding(a, q, w):
    """Copper strip in double discs, a cooling duct after every third, held off by battens."""
    if q in (2, 6, 10, 14) and 2 <= w < 6:
        return "graphite", 2.2 if w == 2 else 1.4
    k = a % 14
    if k > 11:
        return "graphite", -.5
    return "copper", (1.4, .6, -.3, -2.2)[k % 4]


def cheek(a, q, w):
    return "graphite", 2.6 if a == 1 else 1.8


def channel(f):
    """The lower core clamp: a deep painted channel, bolted through."""
    fill("blue", .6)(f)
    for x in range(f.w):
        add(f, x, 0, .9), add(f, x, 1, -1.3), add(f, x, f.h - 1, .3), add(f, x, f.h - 2, -.7)


def side(b, k):
    """One side, facing south, with its left-hand (west) corner."""
    g = fill("graphite", 1)
    blue = fill("blue", .7)
    # corner pedestal: capacitors, in the family's blue
    n = "M%d" % (k + 1)
    face = blue + vseam(8) + hseam(5) + louvre(12, 9, 13, 9) + door(10, 7, 18, 19, handle=False) + light(3, 9, 2, 1, "go", 0) + light(3, 12, 2, 1, "cold", 5)
    b.box((6, 8, 92), (36, 36, 122), blue, south=face, west=blue + vseam(15) + hseam(5) + text(n, 4, 9) + text("9T", 4, 17))
    b.box((3, 8, 110), (4, DECK + 2, 119), ladder("stainless", .6), only=("west",), solid=False)
    # transfer lock: things in and out
    b.box((35, 8, 112), (61, 34, 123), blue, south=Paint(lock), up=blue + frame("blue", 1.2, 1))
    b.box((40, 14, 123), (56, 17, 127), fill("stainless", -.6), up=brushed(.4, "h") + slots((0, -1.2)))
    # the port, on the approved pipe's centre line
    b.box((67, 0, 112), (93, 27, 124), g, up=fill("graphite", 1.6) + box(0, 7, 26, 3, "green", .8), side=g + box(-2, 0, 3, 27, "green", .8), south=g + frame("graphite", 1.8, 1))
    flange(b)
    # leads: up from the deck to the first and last turns
    for x in (49, 74):
        b.box((x, DECK, 120), (x + 5, 66, 122), fill("copper", .6) + bolts(x=2, pitch=5) + box(0, -1, 5, 6, "porcelain", .4), only=("south", "east", "west"))
    # lower clamp, the lapped packs of the two limbs, upper clamp; a stud through all four at the corner
    b.box((8, DECK, 88), (40, Y - CORE, 120), blue + bolts(y=3, pitch=6) + box(0, 10, 32, 6, "graphite", .6) + shade(0, 10, 32, 1, -1), up=blue)
    y = Y - CORE
    for i, h in enumerate((7, 8, 7)):
        lo, hi = ((AX - CORE, y, S - AX + CORE), (AX + CORE, y + h, S - 2)) if i == 1 else ((2, y, S - AX - CORE), (AX - CORE, y + h, S - AX + CORE))
        b.box(lo, hi, laminated(.7), up=fill("steel", .5), down=fill("steel", -.3)).plain = True
        y += h
    b.box((7, y, 88), (40, y + 5, 121), blue + bolts(y=1, pitch=6), up=Paint(lid), plate=text(n, 13, 25, d=.2))
    b.box((10, Y - CORE, 115), (13, y + 8, 118), brushed(.6), only=("north", "south", "east", "west", "up"))
    lug(b, 23, y + 5, 103, "x", "stainless", .4, 8)


def lock(f):
    """The transfer lock: a slatted shutter half up, the lit chamber behind it, a lamp down each jamb."""
    (fill("blue", .8) + frame("blue", 1.3, 1) + box(4, 4, 18, 16, "ink"))(f)
    for y in range(4, 20):
        for x in range(5, 21):
            if y < 11:
                f.set(x, y, T("stainless", (.2, -.5, -1.9)[(y - 4) % 3]))
            elif y == 11:
                f.set(x, y, ("cold", 6, 1))
            else:
                k = 4 - (y - 12) * .45 - (1 if x in (5, 20) else 0) - (2 if x in (9, 10, 15) and y > 13 else 0)
                f.set(x, y, ("cold", max(0, int(k)), 1))
    (light(2, 6, 1, 11, "amber", 0) + light(23, 6, 1, 11, "amber", 0))(f)


def lid(f):
    """The upper clamp from above: a cast cover with a boss for the eye, a web and a nut to each corner."""
    (fill("blue", .5) + frame("blue", 1.1, 2))(f)
    n = f.w
    for y in range(3, n - 3):
        for x in range(3, n - 3):
            r = max(abs(x - 16), abs(y - 15.5))
            if r < 8:
                add(f, x, y, .5 if r < 6.5 else -1.3)
            for q in (x - y, x + y - n + 1):
                if r >= 8 and abs(q) < 4:
                    add(f, x, y, .5 if abs(q) < 3 else -1.1)
    for x in (4, n - 7):
        for y in (4, n - 7):
            f.rect(x, y, 3, 3, T("steel", .9)), f.rect(x, y + 3, 3, 1, T("blue", -1.4))


def flange(b):
    """Twelve px radius, eight flats, to meet the pipe's clamp."""
    def bore(f):
        """Gasket and bolts, and the port's own butterfly valve, shut."""
        for y in range(f.h):
            for x in range(f.w):
                u, v = x + .5 - f.w / 2, y + .5 - f.h / 2
                r, q = math.hypot(u, v), (math.degrees(math.atan2(v, u)) + 22.5) % 45
                t = ("char", 1.4) if r > 9.3 else ("rubber", .3) if r > 8 else ("ink", 0) if r > 7 else ("alu", -1.1 + .5 * (v < 0))
                if r > 9.3 and abs(r - 10.6) < .8 and min(q, 45 - q) < 4:
                    t = ("steel", 1.6)
                if r < 7 and abs(u) < 1.1:
                    t = ("stainless", .6)
                f.set(x, y, T(*t))
    bore = Paint(bore)
    x, y, z0, z1, r, h = 80, 12, 124, 128, 12, 5
    ring = fill("char", 1.2)
    for a in (0, 45):
        rot = ("z", a, (x, y, z0))
        b.box((x - h, y - r, z0), (x + h, y + r, z1), ring, only=("up",), solid=False, rot=rot)
        b.box((x - r, y - h, z0), (x + r, y + h, z1), ring, only=("east", "west") if a == 0 else ("east",), solid=False, rot=rot)
    b.box((x - r, y - r, z0), (x + r, y + r, z1), None, only=("south",), south=round_cap(bore, r + .2, 8), solid=False)


def slits(f):
    """The field gap: a lit slot between every other pair of stator teeth."""
    for x in range(1, f.w, 6):
        f.rect(x, 3, 1, 9, ("cold", 6, 1)), f.rect(x + 1, 3, 1, 9, ("cold", 3, 1))


def carousel(m):
    """Six half-made coils between two plates, like rounds in a cylinder."""
    s = m.part("carousel", anim=anim("spin", (C, 0, C), (0, 1, 0), "work", scale=90))
    spots = [(round(math.sin(math.radians(60 * i)) * 14), round(math.cos(math.radians(60 * i)) * 14)) for i in range(6)]

    def head(f):
        brushed(-.1, "h")(f)
        for y in range(f.h):
            for x in range(f.w):
                u, v = x + .5 - f.w / 2, y + .5 - f.h / 2
                r = math.hypot(u, v)
                d = min(math.hypot(u - a, v - b) for a, b in spots)
                if d < 5.2:                             # the mandrel's nose, the coil round it
                    f.set(x, y, T(*(("steel", .6) if d < 1 else ("ink", 0) if d < 2.4 else ("copper", 1.2) if d < 4.3 else ("graphite", 0))))
                elif r > 19:
                    add(f, x, y, .7)
    wind = Paint(lambda f: [f.set(x, y, T("copper", (1.3, .4, -1.8)[y % 3])) for y in range(f.h) for x in range(f.w)] and None)
    vcyl(s, (C, C), 20, 90, 96, fill("graphite", 1.8) + hseam(3) + bolts(y=1, pitch=8), brushed(-1), rim=False, down=("graphite", .4))
    for x, z in spots:
        vcyl(s, (C + x, C + z), 5, 95, 107, wind, n=8)
    vcyl(s, (C, C), 20, 107, 111, brushed(.2, "h"), Paint(head), down=("graphite", .4))
    vcyl(s, (C, C), 7, 111, 117, fill("blue", .9), fill("blue", 1) + box(5, 5, 4, 4, "steel", 1), n=8, rim=False)


def plant():
    m = Model(NAME, (4, 4), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    g = fill("graphite", 1)
    pk = fill("graphite", .6) + hseam(7) + pocket(10, -22, y=2, h=4, c="blue")
    b.box((4, 0, 4), (124, 8, 124), pk, up=g)
    b.box((12, 8, 12), (116, 36, 116), g + hseam(6) + vseam(52), up=None)
    b.box((4, 36, 4), (124, DECK, 124), Paint(channel) + bolts(y=3, pitch=8), up=fill("graphite", 1.3) + frame("blue", .9, 3))
    for k in range(4):
        side(Turn(b, k), k)
        drum(b, k, A0, A1, R, winding)
        for a in (A0 - 3, A1):
            drum(b, k, a, a + 3, RC, cheek, fill("graphite", 1.9))
    lo, hi = AX - CORE, AX + CORE
    cap = fill("steel", .4)
    for z in (AX, S - AX):
        b.box((lo, Y - CORE, z - CORE), (S - lo, Y + CORE, z + CORE), laminated(1.1), up=cap, down=cap).plain = True
    for x in (AX, S - AX):
        b.box((x - CORE, Y - CORE, hi), (x + CORE, Y + CORE, S - hi), laminated(1.1), up=cap, down=cap, only=("east", "west", "up", "down")).plain = True
    # stator under the carousel, light in the gap
    vcyl(b, (C, C), 15, DECK, 92, fill("graphite", 1.4) + slots((.5, .5, -1.2), "v") + Paint(slits))
    carousel(m)
    return m


# ==== recycler ==== from fp-recycler/shredder.py
# Recycler: a skid-mounted twin-shaft shredder. Goods drop into an open hopper,
# two geared rotors with hooked discs turn into each other and pull them apart, and
# an inclined conveyor carries the shreds out over the north end.

NAME_RECYCLER = "recycler"
CX, CY = (22, 42), 53                            # the two shafts
R_RECYCLER, TIP = 9, 13                                   # disc, and the point of its hooks


# ---- paint -----------------------------------------------------------------------
def scoured(d=0):
    """Hopper lining: plate rubbed bright by what slides down it."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = d + .9 * y / f.h + 1.3 * (noise(x * 2.2, y * .35, 5, 6) - .5) - (.9 if h01(x, y // 7, 14) > .93 else 0)
                f.set(x, y, T("steel", k))
    return Paint(fn)
BITS = ("steel", "steel", "steel", "stainless", "char", "char", "copper", "green", "blue", "oil", "steel")


def shreds(edge=.78):
    """What comes out: strips of plate, wire, board and casing, no two alike."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                if abs(x + .5 - c) / c > edge + .22 * noise(x, y, 5, 4):
                    f.set(x, y, T("rubber", 1))
                    continue
                a, b = (x + y) // 3, (x - y) // 2              # slivers lie at every angle
                k = h01(a, y // 2, 3) if h01(x // 5, y // 5, 8) > .5 else h01(b, x // 2, 9)
                f.set(x, y, T(BITS[int(k * 10.99)], 1.8 * (h01(x // 2, y, 5) - .45)))
    return Paint(fn)
MARK = ("........###........",
        "......#######......",
        "......###.####.#...",
        ".....###...####....",
        ".....##...#####....",
        "............###....",
        "....#.........#....",
        "...###.............",
        "..#####.......##...",
        "...####.......###..",
        "..#####.......####.",
        ".###.#.........###.",
        ".###.......#...###.",
        ".###......###..###.",
        "..######.#########.",
        "...#####.########..",
        "..........###......",
        "...........#.......")


def loop(x, y, d=.1):
    """Stencilled chasing arrows, the scrap trade's own mark."""
    def fn(f):
        X = (f.w - 19) // 2 if x is None else x if x >= 0 else f.w + x
        for j, r in enumerate(MARK):
            for i, c in enumerate(r):
                if c == "#":
                    f.set(X + i, y + j, T("stencil", d - .8 * (h01(X + i, y + j, 8) > .8)))
    return Paint(fn)


def stripes(x, y, w, h, s=4):
    """Hazard paint, fresh."""
    return Paint(lambda f: [f.set((x if x >= 0 else f.w + x - w + 1) + i, y + j, T("safety", .4) if (i + j) // s % 2 else T("ink")) for j in range(h) for i in range(w)] and None)


def blade(phase):
    """The flat of a cutter disc: ground rim, dark hub, two locking keys."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - c, y + .5 - c)
                f.set(x, y, T("steel", .9 if r > c - 2 else -1.1 if r > c - 4 else -.4))
    return Paint(fn)


# ---- shapes ----------------------------------------------------------------------
def plate(b, side, y0, y1, low, top, out, inn):
    """One flat hopper plate. `low` and `top` are (x0, z0, x1, z1) at y0 and y1."""
    ew = side in ("east", "west")
    s = {"south": 1, "west": 1, "east": -1, "north": -1}[side]
    p = {"east": 2, "west": 0, "south": 3, "north": 1}[side]
    q = (1, 3) if ew else (0, 2)
    ends = lambda e: sorted((s * e[q[0]], s * e[q[1]]))        # noqa: E731
    (a0, a1), (c0, c1) = ends(low), ends(top)
    m0, m1 = min(a0, c0), max(a1, c1)
    rise, lean = y1 - y0, top[p] - low[p]
    L = math.hypot(rise, lean)
    along = (m0 + m1) / 2 * s
    across = (low[p] + top[p]) / 2
    t = (0, 0, s) if ew else (s, 0, 0)
    u = (lean / L, rise / L, 0) if ew else (0, rise / L, lean / L)
    n = (t[1] * u[2] - t[2] * u[1], t[2] * u[0] - t[0] * u[2], t[0] * u[1] - t[1] * u[0])
    C = [across, (y0 + y1) / 2, along] if ew else [along, (y0 + y1) / 2, across]
    C = [C[k] - n[k] * .5 for k in range(3)]

    def cut(paint, flip, g):
        def fn(f):
            paint(f)
            for y in range(f.h):
                v = (f.h - y - .5) / f.h
                e0, e1 = a0 + (c0 - a0) * v - g, a1 + (c1 - a1) * v + g
                for x in range(f.w):
                    w = (m1 - x - .5) if flip else (m0 + x + .5)
                    if not e0 <= w <= e1:
                        f.set(x, y, None)
        return Paint(fn)
    return sheet(b, C, t, u, m1 - m0, round(L), cut(out, False, .8), cut(inn, True, .7))


def hook(p, c, z0, z1, a, turn):
    """A hooked tooth: a straight cutting face leading the way the disc turns
    (1 is anticlockwise from the south), a long back sloping to the rim."""
    w, h = 8, TIP - R_RECYCLER + 1
    rise = h / w

    def wedge(f, flip=False):
        for y in range(f.h):
            for x in range(f.w):
                k = x if (turn > 0) != flip else f.w - 1 - x     # texels behind the cutting face
                f.set(x, y, T("stainless", 1 if k < 2 else -.2) if y + .5 > k * rise else None)
    lead = "west" if turn > 0 else "east"
    q = p.box((c[0] - w // 2, c[1] + R_RECYCLER - 1, z0), (c[0] + w // 2, c[1] + TIP, z1), None, solid=False, rot=("z", a, (c[0], c[1], z0)),
              south=Paint(wedge), north=Paint(lambda f: wedge(f, True)), **{lead: fill("stainless", .9)})
    q.plain, q.facet = True, "lrtb"
    # the sloping back: one plate, brought from the grid to its place by one turn
    L = round(math.hypot(w, h))
    tilt = -turn * math.degrees(math.atan2(h, w))
    n = (turn * math.sin(math.atan2(h, w)), math.cos(math.atan2(h, w)))
    x, y = -n[0] * .5, R_RECYCLER - 1 + h / 2 - n[1] * .5
    t = math.radians(a)
    want = c[0] + x * math.cos(t) - y * math.sin(t), c[1] + x * math.sin(t) + y * math.cos(t)
    have = c[0] + .5 * (L % 2), c[1] + .5
    g = math.radians(a + tilt)
    k, s = 1 - math.cos(g), math.sin(g)
    ex, ey = want[0] - have[0] * math.cos(g) + have[1] * s, want[1] - have[0] * s - have[1] * math.cos(g)
    det = k * k + s * s
    if det < 1e-6:
        piv = c[0], c[1], z0
    else:
        piv = (k * ex - s * ey) / det, (s * ex + k * ey) / det, z0
    q = p.box((c[0] - L // 2, c[1], z0), (c[0] - L // 2 + L, c[1] + 1, z1), None, solid=False, rot=("z", a + tilt, piv),
              up=Paint(lambda f: [f.set(u, v, T("stainless", 1.5 if (u if turn > 0 else f.w - 1 - u) < 2 else .1 - .5 * (v in (0, f.h - 1)))) for v in range(f.h) for u in range(f.w)] and None))
    q.plain, q.facet = True, "lrtb"


def rotor(m, i):
    x, turn = CX[i], (-1, 1)[i]
    p = m.part("rotor%d" % i, anim=anim("spin", (x, CY, 74), (0, 0, 1), "work", scale=70 * turn))
    hcyl(p, "z", (CY, x), 5, 37, 106, lambda a: ("char", -.4) if a > 6 else ("steel", 1), n=8)
    p.box((x - 5, CY - 5, 37), (x + 5, CY + 5, 38), None, north=round_cap(fill("steel", .9) + box(1, 1, 8, 8, "steel", -.6) + box(None, None, 4, 4, "steel", 1.2) + box(4, 0, 2, 3, "stencil", -.8), 5, 8), solid=False).facet = "lrtb"
    h, turns = _facets(R_RECYCLER, 8)
    for k in range(4):
        z0 = 46 + 14 * k + 7 * i
        z1, a = z0 + 6, 27 * k * turn + 45 * i
        edge = Paint(lambda f: [f.set(u, v, T("steel", 1.1 if (v if f.w > f.h else u) in (0, 5) else -.4)) for v in range(f.h) for u in range(f.w)] and None)
        for g in turns:
            rot = ("z", a + g, (x, CY, z0))
            p.box((x - h, CY - R_RECYCLER, z0), (x + h, CY + R_RECYCLER, z1), edge, only=("up", "down"), solid=False, rot=rot).facet = "lr"
            p.box((x - R_RECYCLER, CY - h, z0), (x + R_RECYCLER, CY + h, z1), edge, only=("east", "west"), solid=False, rot=rot).facet = "tb"
        q = p.box((x - R_RECYCLER, CY - R_RECYCLER, z0), (x + R_RECYCLER, CY + R_RECYCLER, z1), None, north=round_cap(blade(0), R_RECYCLER, 8), south=round_cap(blade(0), R_RECYCLER, 8), solid=False, rot=("z", a, (x, CY, z0)))
        q.facet = "lrtb"
        for j in range(3):
            hook(p, (x, CY), z0, z1, a + 120 * j, turn)


# ---- the machine -----------------------------------------------------------------
def recycler():
    m = Model(NAME_RECYCLER, (2, 4), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    g, gl, ch = fill("graphite", .4), fill("graphite", 1), fill("char", .3)
    # skid
    kick = shade(0, -1, 200, 3, -1.4)
    side = g + kick + pocket(14, -25, y=2, h=4, c="blue")
    b.box((4, 0, 37), (60, 8, 128), g + kick, south=g + kick + pocket(7, -18, y=2, h=4, c="blue"), east=side, west=side, up=fill("graphite", 1))
    # discharge bay under the mill: clean-out doors each side, a rubber curtain at the mouth
    bay = gl + hseam(3) + door(5, 4, 24, 17, vent=6) + door(32, 4, 24, 17, vent=6)
    b.box((13, 8, 45), (51, 30, 106), gl, east=bay, west=bay,
          north=fill("oil", -.6) + Paint(lambda f: [f.set(x, y, T("rubber", .9 if x % 6 else -.8)) for y in range(9) for x in range(4, f.w - 4)] and None))
    for x in (6, 52):
        for z in (42, 99):
            b.box((x, 8, z), (x + 6, 30, z + 7), brushed(-.8) + bolts(y=2, pitch=3) + bolts(y=-4, pitch=3))
    # the mill: four heavy bolted walls round the rotors, stiffened outside
    w = ch + vseam(32) + bolts(y=4, pitch=6) + bolts(y=-4, pitch=6)
    e = ch + bolts(y=4, pitch=6) + bolts(y=-4, pitch=6)
    dark = fill("oil", 0)
    b.box((7, 30, 42), (9, 56, 106), w, east=dark), b.box((55, 30, 42), (57, 56, 106), w, west=dark)
    b.box((9, 30, 42), (55, 56, 45), e, south=dark, north=e + light(8, 23, 30, 1, "cold", 6)), b.box((9, 30, 103), (55, 56, 106), e, north=dark)
    b.box((9, 30, 45), (55, 34, 103), fill("oil", -1), down=fill("graphite", -1))
    for z in (52, 63, 82, 93):
        b.box((5, 32, z), (7, 53, z + 3), ch + shade(0, 0, 3, 1, .8)), b.box((57, 32, z), (59, 53, z + 3), ch + shade(0, 0, 3, 1, .8))
    for lo, hi in (((4, 53, 40), (60, 57, 42)), ((4, 53, 106), (60, 57, 108)), ((4, 53, 42), (7, 57, 106)), ((57, 53, 42), (60, 57, 106))):
        b.box(lo, hi, fill("steel", -.3) + bolts(y=1, pitch=5))
    # hopper: four scoured plates, wider at the mouth, under a blue rim with a light in its lip
    low, top = (7, 42, 57, 106), (2, 29, 62, 111)
    out = fill("char", .6) + shade(0, -4, 200, 4, -.5)
    flank = out + vseam(26, 56) + loop(None, 1)
    for d, o in (("north", out + loop(None, 0)), ("south", out + text("14 T", 24, 6)), ("east", flank), ("west", flank)):
        plate(b, d, 57, 75, low, top, o, scoured(.2))
    r = fill("blue", .8)
    rb = r + bolts(y=4, pitch=6)
    lip = lambda n: fill("steel", .6) + light(6, 2, n, 1, "cold", 6)              # noqa: E731
    b.box((1, 75, 27), (63, 81, 35), rb, up=r + stripes(9, 2, 16, 4) + stripes(-10, 2, 16, 4) + arrow(28, 0), south=lip(50))
    b.box((1, 75, 106), (63, 81, 112), rb, up=r, north=lip(50))
    b.box((1, 75, 35), (4, 81, 106), rb, up=r, east=lip(59)), b.box((60, 75, 35), (63, 81, 106), rb, up=r, west=lip(59))
    for x in (5, 59):
        lug(b, x, 81, 30, "x", "stainless", 0, 7), lug(b, x, 81, 108, "x", "stainless", 0, 7)
    # bearings at the north end, the shaft ends turning in them
    for x in CX:
        b.box((x - 9, CY - 9, 39), (x + 9, CY + 5, 42), fill("steel", .1) + bolts(y=1, pitch=13, start=2) + bolts(y=-3, pitch=13, start=2))
    # drives at the south end: planetary gearbox, then a finned motor
    for x in CX:
        hcyl(b, "z", (CY, x), 9, 108, 114, lambda a: ("steel", (.6, -1.2, .4, .4, -1.2, .8)[a % 6]), (None, fill("steel", .1) + bolts(y=2, pitch=6)), n=8)
        hcyl(b, "z", (CY, x), 7, 114, 127, lambda a: ("blue", 1 if a < 3 or a % 2 else -1.4), (None, fill("graphite", 1) + slots((.8, -1.2))), n=8)
    # power pack, controls, a running light
    c = gl + hseam(4)
    b.box((8, 8, 107), (56, 36, 126), c, up=gl, south=c + door(2, 8, 17, 18, vent=9) + door(20, 8, 12, 18) + recess(34, 7, 12, 18, "graphite", .2) + light(36, 9, 8, 6, "cold", 4)
          + light(37, 10, 5, 1, "cold", 6) + light(37, 12, 3, 1, "cold", 6) + box(37, 19, 4, 4, "safety", 1) + box(38, 20, 2, 2, "valve", 2), east=c + louvre(4, 9, 11, 15), west=c + louvre(4, 9, 11, 15))
    for x in CX:
        pipe(b, [(x, 36, 120), (x, 47, 120)], 3, "stainless", -.6)
    b.box((52, 36, 121), (55, 44, 124), brushed(0)), b.box((52, 46, 121), (55, 48, 124), gl)
    lamp(b, (52, 44, 121), (55, 46, 124), "go", 0)
    # conveyor: black belt between blue cheeks, heaped with shreds, out over the north end
    tail, head = (13, 49), (32, 10)
    dy, dz = head[0] - tail[0], tail[1] - head[1]
    L, a = round(math.hypot(dy, dz)), math.degrees(math.atan2(dy, dz))
    z0, z1, y = tail[1] - L, tail[1], tail[0]
    with b.rotated("x", a, (32, y, z1)):
        b.box((18, y - 4, z0), (46, y, z1), fill("rubber", .4), up=shreds(), down=fill("char", -1))
        cheek = fill("blue", .6) + Paint(lambda f: [add(f, i, j, v) for i in range(f.w) for j, v in ((0, .7), (1, -.8), (f.h - 1, -.9))] and None) + bolts(y=5, pitch=8)
        for x0, x1 in ((15, 18), (46, 49)):
            b.box((x0, y - 7, z0 - 3), (x1, y + 5, z1), cheek, up=fill("blue", 1))
        for x, z, w_, d_, mat, k in ((21, z0 + 9, 6, 3, "copper", -.5), (34, z0 + 5, 6, 4, "stainless", .2), (28, z0 + 14, 4, 5, "steel", .4), (38, z0 + 13, 4, 4, "char", 1), (24, z0 + 2, 4, 4, "steel", 0)):
            b.box((x, y, z), (x + w_, y + 2, z + d_), fill(mat, k), up=fill(mat, k + .5))
    for i in (0, 1):
        rotor(m, i)
    d = m.part("drum", anim=anim("spin", (32, 29, 10), (1, 0, 0), "work", scale=-160))
    hcyl(d, "x", (29, 10), 4, 14, 50, lambda k: ("steel", .8) if k in (0, 35) else ("rubber", 2.2 if k % 4 else .4), (fill("steel", .6) + box(None, 1, 2, 3, "ink"),) * 2, n=8)
    for x in (16, 45):
        b.box((x - 1, 0, 12), (x + 4, 2, 19), ch, up=fill("char", .6)), b.box((x, 2, 14), (x + 3, 22, 17), ch)
    return m


# ==== crusher ==== from fp-crusher/crusher.py
# Crusher: a jaw crusher sealed for vacuum. Two spoked flywheels turn on one
# eccentric shaft through a finned black barrel; the barrel swings a toothed jaw
# against a fixed one, seen through a window in each side and the glazed lid of
# the hopper. Rock goes in at the top (south), gravel leaves by the tray (north).
#
# z along the machine: tray 0-14, motor 6-20, shaft 30, jaws 54-87, wall 90.

SY, SZ = 52, 30                                    # the shaft
R_CRUSHER, RI = 25, 20                                     # flywheel rim, outer and inner
MY, MZ = 27, 13                                    # motor and pinions


# ---- surfaces ----------------------------------------------------------------------
def tiles(s=8, ox=0, oy=0, seed=0, d=1.25):
    """White thermal tiles: thin dark gaps, each tile its own shade, a few newer ones."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = x + ox, y + oy
                c = h01(a // s, b // s, 11 + seed)
                f.set(x, y, T("white", d - 1.7) if a % s == 0 or b % s == 0 else T("white", d + .7 * (c - .5) - (1.3 if c > .94 else 0)))
    return Paint(fn)


def crinkle(d=0, seed=0, s=8):
    """Thermal blanket: crumpled foil, each facet tipped its own way, a glint along the lit creases."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                near = []
                for i in range(x // s - 1, x // s + 2):
                    for j in range(y // s - 1, y // s + 2):
                        dx, dy = x + .5 - (i + .1 + .8 * h01(i, j, 70 + seed)) * s, y + .5 - (j + .1 + .8 * h01(i, j, 80 + seed)) * s
                        near.append((math.hypot(dx, dy * 1.25), h01(i, j, 90 + seed) * math.tau, dx, dy))
                near.sort()
                r, a, dx, dy = near[0]
                t = 2 * (dx * math.cos(a) + dy * math.sin(a)) / s
                crease = near[1][0] - r < 1.1
                f.set(x, y, T("dullfoil", d + 1.3 * t + (0 if not crease else 1.3 if t > 0 else -.7)))
    return Paint(fn)


def pockets(p=10):
    """Machined plate: pockets milled out to save weight, a rib left between."""
    def fn(f):
        fill("alu", .1)(f)
        n = (f.w - 4) // p
        x0 = (f.w - n * p) // 2 + 1
        for k in range(n):
            recess(x0 + k * p, 2, p - 2, f.h - 4, d=-1.5)(f)
    return Paint(fn)


def teeth(d=0):
    """Jaw plate: upright ridges, worn bright toward the nip."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("steel", d + (1.0, .3, -1.6, -.8)[x % 4] + .9 * y / f.h + .5 * (h01(x, y, 3) - .5)))
    return Paint(fn)


def gravel(d=0, m="stone"):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, d + 2.6 * (noise(x, y, 2.4, 9) - .5) + (1.2 if h01(x // 2, y // 2, 4) > .85 else 0)))
    return Paint(fn)


def bezel(x, y, w, h, m="alu", d=.3, b=2):
    """A bolted frame round an opening."""
    def fn(f):
        for j in range(y - b, y + h + b):
            for i in range(x - b, x + w + b):
                if not (x <= i < x + w and y <= j < y + h):
                    f.set(i, j, T(m, d + (.5 if j == y - b else -.5 if j == y + h + b - 1 else 0)))
        for i in range(x - 1, x + w + 1, 5):
            for j in (y - 1, y + h):
                f.set(i, j, T(m, d - 1.4))
    return Paint(fn)


def grapple(cx, cy):
    """A robot arm's grapple fixture: base plate, three guide ramps, the pin; a target beside it."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - cx, y + .5 - cy)
                if r < 6.3:
                    a = (math.degrees(math.atan2(y + .5 - cy, x + .5 - cx)) + 90) % 120
                    f.set(x, y, T("stainless", 1.4 if r < 1.3 else -1.8 if r < 2.4 else .9 if (a < 26 or a > 94) and r < 5 else -.5 if r < 5.2 else .5))
    return Paint(fn)


# ---- flywheel ----------------------------------------------------------------------
def rim_face(f):
    """One bar of eight across the wheel: only its two ends are drawn, cut to meet their neighbours."""
    for y in range(f.h):
        for x in range(f.w):
            c, r = sorted((abs(x + .5 - f.w / 2), abs(y + .5 - f.h / 2)))
            on = r >= RI and c <= r * math.tan(math.pi / 16) + .5
            f.set(x, y, T("stainless", 1.1 if r > R_CRUSHER - 1 else -.9 if r < RI + 1 else -1.2 if c < 1 and RI + 2 < r < RI + 4 else .3) if on else None)


def web_face(f):
    """Six spokes and a hub; one bay is filled by the counterweight, so the turning shows."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r, a = math.hypot(dx, dy), math.degrees(math.atan2(dy, dx)) % 360
            if r > RI + .6:
                f.set(x, y, None)
                continue
            k = min(abs(r * math.sin(math.radians(a - s))) if math.cos(math.radians(a - s)) > 0 else 99 for s in range(0, 360, 60))
            if r < 7:
                f.set(x, y, T("alu", .9 if r > 5.8 else -.4))
            elif k < 2.3:
                f.set(x, y, T("alu", .9 if k < 1.2 else -.3))
            elif 0 < a < 60 and r > 11:
                f.set(x, y, T("steel", -1 if r > 12.2 and 4 < a < 56 else -2.6))
                if 14.5 < r < 17.5 and abs(a - 30) < 7:
                    f.set(x, y, ("stencil", 2))
            else:
                f.set(x, y, None)


def flywheel(p, x0, x1, out, inn, hub):
    tread = Paint(lambda f: [f.set(x, y, T("stainless", 1.0 if x in (0, f.w - 1) else .2 if (x < 4) == (out == "west") else -.8 if x == (3 if out == "east" else 4) else (.7, .4, -.9)[y % 3]))
                             for y in range(f.h) for x in range(f.w)] and None)
    flat = Paint(lambda f: [f.set(x, y, T("stainless", 1.0 if y in (0, f.h - 1) else .2)) for y in range(f.h) for x in range(f.w)] and None)
    face = Paint(lambda f: [f.set(x, y, T("stainless", (.6, -1.5)[(x if f.w > f.h else y) // 2 % 2])) for y in range(f.h) for x in range(f.w)] and None)
    inner = fill("char", -.2)
    for a in (0, 22.5, 45, -22.5):
        rot = ("x", a, (x0, SY, SZ))
        kw = dict(solid=False, rot=rot)
        for lo, hi, fs in (((x0, SY - R_CRUSHER, SZ - 5), (x1, SY + R_CRUSHER, SZ + 5), ("up", "down")), ((x0, SY - 5, SZ - R_CRUSHER), (x1, SY + 5, SZ + R_CRUSHER), ("north", "south"))):
            p.box(lo, hi, tread, only=fs, **kw).facet = "lrtb"
            p.box(lo, hi, None, **{out: Paint(rim_face), inn: Paint(rim_face)}, **kw).facet = "lrtb"
        for lo, hi, d in (((SY + RI, SZ - 4), (SY + RI + 1, SZ + 4), "down"), ((SY - RI - 1, SZ - 4), (SY - RI, SZ + 4), "up"),
                          ((SY - 4, SZ + RI), (SY + 4, SZ + RI + 1), "north"), ((SY - 4, SZ - RI - 1), (SY + 4, SZ - RI), "south")):
            p.box((x0, *lo), (x1, *hi), inner, only=(d,), **kw).facet = "lrtb"
    p.box((x0 + 3, SY - R_CRUSHER, SZ - R_CRUSHER), (x1 - 3, SY + R_CRUSHER, SZ + R_CRUSHER), None, **{out: Paint(web_face), inn: Paint(web_face)}, solid=False).facet = "lrtb"
    e = brushed(.6) + bolts(y=2, pitch=3, start=3, d=-1.6) + bolts(y=7, pitch=3, start=3, d=-1.6)
    hcyl(p, "x", (SY, SZ), 5, *hub, lambda k: ("steel", .2), (e, None) if out == "west" else (None, e), n=8)


# ---- the machine -------------------------------------------------------------------
def frame_wall(b, lo, hi, axis, hole, paint, back):
    """A wall with a real opening: four pieces that share one drawing. `hole` is (a0, y0, a1, y1)."""
    a0, y0, a1, y1 = hole
    k = 2 if axis == "x" else 0                    # the wall's long axis
    out, inn = (("east", "west") if axis == "x" else ("south", "north"))
    for p, q, r, s in ((lo[k], hi[k], lo[1], y0), (lo[k], hi[k], y1, hi[1]), (lo[k], a0, y0, y1), (a1, hi[k], y0, y1)):
        l, h = list(lo), list(hi)
        l[k], h[k], l[1], h[1] = p, q, r, s
        b.box(l, h, fill("alu", -.3), **{d: _share(paint if d == back[0] else back[1], lo, hi, l, h, d) for d in (out, inn)})


def crusher():
    m = Model("crusher", (2, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    # deck frame on four latches
    b.box((5, 4, 12), (59, 12, 92), pockets(), up=fill("alu", 0) + hseam(38, 78) + bolts(x=2, pitch=6) + bolts(x=-4, pitch=6), down=fill("graphite", 0))
    for x in (4, 48):
        for z in (14, 81):
            b.box((x, 0, z), (x + 12, 7, z + 12), fill("graphite", 1), up=fill("graphite", 1.6) + box(3, 3, 6, 6, "steel", .4), side=fill("graphite", 1) + hazard(0, 0, 12, 2, 2))
    # saddle and barrel
    side = tiles(8, 4, 2, 1) + box(0, -1, 40, 3, "alu", .2)
    b.box((13, 12, 14), (51, 40, 50), side, north=tiles(8, 5, 2, 2))
    fins = lambda a: ("alu", .6) if a < 2 or a > 33 else ("alu", .1) if a in (11, 24) else ("white", 1.1 if a != 18 else -.4) if 11 < a < 24 else ("graphite", (2, .2, -.8)[a % 3])   # noqa: E731
    end = Paint(lambda f: [f.set(x, y, T("alu", .3 if math.hypot(x + .5 - 20, y + .5 - 20) > 17 else -.9 if math.hypot(x + .5 - 20, y + .5 - 20) > 11 else -2)) for y in range(f.h) for x in range(f.w)] and None)
    hcyl(b, "x", (SY, SZ), 20, 14, 50, fins, n=16)
    b.box((14, SY - 20, SZ - 20), (50, SY + 20, SZ + 20), None, east=round_cap(end, 20.2), west=round_cap(end, 20.2), solid=False).facet = "lrtb"
    b.box((26, SY + 18, 24), (38, SY + 22, 36), fill("alu", 0), up=fill("alu", .4) + grapple(6, 6))
    # motor in its blanket, and the discharge tray under it
    n0 = len(b.boxes)
    hcyl(b, "x", (MY, MZ), 7, 16, 48, lambda a: ("dullfoil", 0), (fill("alu", .2), fill("alu", .2)), n=8)
    for i, q in enumerate(b.boxes[n0:]):            # the kit's cylinder knows only bands; lay the blanket on each stave
        for d in ("up", "down", "north", "south"):
            if q.paint.get(d) and q.solid is False and q.hi[0] - q.lo[0] == 32:
                q.paint[d] = crinkle(.2, i) + box(0, 0, 2, 14, "alu", .5) + box(-1, 0, 2, 14, "alu", .5) + box(15, 0, 2, 14, "alu", .5)
    b.box((10, MY - 2, MZ - 2), (54, MY + 2, MZ + 2), fill("steel", 0))
    b.box((18, 4, 1), (46, 6, 14), fill("stainless", -.4), up=gravel(1.2))
    for x in (17, 45):
        b.box((x, 4, 1), (x + 2, 12, 14), brushed(0, "h"), side=brushed(0, "h"))
    b.box((19, 6, 12), (45, 12, 14), None, north=fill("ink") + light(2, 0, 22, 1, "amber", 0))
    # crushing chamber: walls with windows
    wall = tiles(8, 5, 4, 3) + box(0, 0, 3, 60, "alu", .3) + box(-1, 0, 3, 60, "alu", .3) + bolts(x=1, pitch=5, d=-1.4) + bolts(x=-2, pitch=5, d=-1.4) + box(0, -1, 60, 3, "alu", .1)
    inner = fill("char", .8) + slots((.3, 0, 0, -.8), "v")
    win = (57, 20, 86, 54)
    for x, s in ((48, "east"), (13, "west")):
        u = 90 - win[2] if s == "east" else win[0] - 50
        frame_wall(b, (x, 12, 50), (x + 3, 60, 90), "x", win, wall + bezel(u, 60 - win[3], win[2] - win[0], win[3] - win[1]), (s, inner))
        q = x + 2 if s == "east" else x
        b.box((q, win[1], win[0]), (q + 1, win[3], win[2]), None, **{s: pane(26)}, solid=False)
    glow = Paint(lambda f: [f.set(x, y, ("cold", 3 if x % 9 == 0 else 5 if y < f.h * .6 else 4, 1)) for y in range(f.h) for x in range(f.w)] and None)
    for x, d in ((15, "east"), (48, "west")):      # the chamber is lit: what is seen past the jaws is its bright far side
        b.box((x, win[1], win[0]), (x + 1, win[3], win[2]), None, **{d: glow}, solid=False)
    edge = fill("alu", .1) + bolts(x=1, pitch=5, d=-1.4)
    b.box((13, 12, 87), (51, 60, 90), inner, east=edge, west=edge, south=wall + box(5, 14, 14, 27, "white", 1.2) + box(5, 5, 14, 7, "white", 1.4) + door(5, 14, 14, 26) + box(22, 14, 11, 9, "alu", .2) + box(23, 15, 9, 7, "ink") + at(24, 16, 7, 5, readout(2)) + louvre(22, 26, 11, 9) + text("CR2", 6, 6, "ink") + text("9T", 23, 6, "ink") + light(23, 37, 2, 1, "go", 0) + light(26, 37, 2, 1, "amber", 0))
    b.box((13, 12, 50), (51, 60, 54), inner, south=glow, east=edge, west=edge, up=fill("alu", 0), north=tiles(8, 5, 4, 3))
    b.box((16, 12, 54), (48, 14, 87), None, up=gravel(1.6))
    lamp(b, (16, 56, 84), (48, 58, 87), "cold", 5), lamp(b, (16, 56, 54), (48, 58, 56), "cold", 5)
    # hopper
    C = (32, 71)
    cone(b, C, 18.6, 23.4, 60, 74, crinkle(.2) + box(0, 0, 60, 2, "alu", .4) + box(0, -1, 60, 2, "alu", .2) + box(24, 0, 2, 20, "alu", .3), n=4, inside=fill("steel", -.6) + slots((.2, 0, 0, 0, -.7), "v"))
    for x in (-1, 1):
        for z in (-1, 1):
            bar(b, (32 + 18.4 * x, 60, 71 + 18.4 * z), (32 + 23 * x, 74, 71 + 23 * z), fill("alu", .3), 2)
    ring = fill("alu", .3) + bolts(y=1, pitch=6, d=-1.5)
    for lo, hi in (((8, 47), (56, 52)), ((8, 90), (56, 95)), ((8, 52), (13, 90)), ((51, 52), (56, 90))):
        b.box((lo[0], 74, lo[1]), (hi[0], 78, hi[1]), ring, up=fill("alu", .6) + (bolts(y=2, pitch=6, d=-1.5) if hi[0] - lo[0] > 9 else bolts(x=2, pitch=6, d=-1.5)))
    b.box((13, 76, 52), (51, 77, 90), None, up=pane(60), solid=False)
    b.box((30, 76, 52), (34, 79, 90), fill("alu", 0), up=hazard(0, 0, 4, 38, 3))
    for x in (9, 50):                              # lid hinges
        for z in (57, 79):
            b.box((x, 78, z), (x + 5, 80, z + 6), fill("graphite", 1.4), up=fill("graphite", 2) + slots((0, 0, -1.2)))
    for x in (14, 47):                             # a spacewalker's handrails
        b.box((x, 24, 90), (x + 1, 52, 93), None, east=Paint(lambda f: [f.set(i, j, T("safety", .8)) if j in (0, f.h - 1) or i == 0 else None for j in range(f.h) for i in range(f.w)] and None),
              west=Paint(lambda f: [f.set(i, j, T("safety", .8)) if j in (0, f.h - 1) or i == f.w - 1 else None for j in range(f.h) for i in range(f.w)] and None), south=fill("safety", .9), solid=False)
    fixed = m.part("fixed")
    cheek = lambda k: fill("graphite", 0) + box(k, 0, 2, 60, "steel", 1.6) + bolts(x=2, pitch=9, start=5, d=2)   # noqa: E731
    fixed.box((16, 14, 80), (48, 56, 85), fill("steel", -.6), north=teeth(.7), up=fill("steel", .9), east=cheek(-1), west=cheek(0))
    # moving parts
    for k, (x0, x1, o, i, hub) in enumerate(((54, 62, "east", "west", (50, 64)), (2, 10, "west", "east", (0, 14)))):
        w = m.part("flywheel%d" % k, anim=anim("spin", (32, SY, SZ), (1, 0, 0), "work", scale=360))
        flywheel(w, x0, x1, o, i, hub)
        g = m.part("pinion%d" % k, anim=anim("spin", (32, MY, MZ), (1, 0, 0), "work", scale=-1800))
        cap = Paint(lambda f: [f.set(x, y, T("steel", .8 if math.hypot(x - 4.5, y - 4.5) > 3.6 else -1.4 if math.hypot(x - 4.5, y - 4.5) > 1.5 else .4)) for y in range(f.h) for x in range(f.w)] and None)
        hcyl(g, "x", (MY, MZ), 5, x0, x1 - 1, lambda a: ("steel", .3), (cap, cap), n=8)
    j = m.part("jaw", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=4, rate=2, wave="tri"))
    with j.rotated("x", -15, (32, 14, 72)):
        j.box((17, 14, 67), (47, 60, 72), fill("graphite", 0), south=teeth(.7), up=fill("steel", .9), east=cheek(0), west=cheek(-1))
        j.box((24, 16, 65), (40, 40, 67), fill("graphite", .4))
    r = m.part("load", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-4, rate=2, wave="tri"))
    rock = gravel(1.9)
    r.box((29, 38, 64), (44, 51, 78), rock, rot=((1, .6, .3), 35, (36, 45, 71)))
    r.box((20, 29, 70), (31, 38, 80), rock, rot=((.3, 1, .5), 40, (25, 33, 75)))
    return m


MODELS = {
    "electromagnetic-plant": plant,
    "recycler": recycler,
    "crusher": crusher,
}
