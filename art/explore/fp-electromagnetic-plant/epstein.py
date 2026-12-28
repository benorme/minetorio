"""Electromagnetic plant: an Epstein frame, the square laminated core with a
coil on every limb that mills test their magnet steel on, built big enough to
work in. The laminations lap at the corners like a log cabin and run on past
the joint. In the middle a carousel carries half-made coils round through the field.

Everything but the carousel is drawn once, for the south side, and turned three
times: the four pipe ports of the footprint make the same pinwheel."""
import math
import painters
from kit import Model, anim
from kit.paint import Face, Paint
from painters import (T, add, bolts, box, brushed, door, fill, frame, h01, hseam, ladder, light, louvre, pocket, shade, slots, text, vseam)
from shapes import _facets, _fill, lug, round_cap, vcyl

NAME = "electromagnetic-plant"
painters.ERA[NAME] = painters.LATE                      # clean, sealed, lit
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


def models():
    return [plant()]
