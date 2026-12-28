"""A plain three-lamp main-line signal, and the same signal with a smaller
three-lamp head below it on the same post (the chain signal).

Track on the west, train runs north: its driver sees the south faces.
0 green, 1 amber, 2 red. Only the parts lamp@0..2 differ by code: the burning
lens, the lining of every hood (lit or dark) and the repeater windows."""
import math
from kit import Model
from kit.paint import Paint
from painters import T, add, door, fill, hseam, shade, text
from shapes import _cross, sheet

ASPECTS = ("go", "amber", "red")                 # by shape code
DARK = {"go": ("lampgo", -3), "amber": ("lampamber", -3), "red": ("lampred", -3)}
CX, PZ = 16, 16                                  # the post
F = 21                                           # the plane of every lens
BACK = ("up", "down", "north", "east", "west")   # a head without its face, which the lamps bring
TILT = math.radians(6)                           # hoods droop, so their mouths rake back


def disc(f, cx, cy, d, t):
    """A round of diameter d, even or odd."""
    for y in range(f.h):
        for x in range(f.w):
            if math.hypot(x + .5 - cx, y + .5 - cy) < d / 2 + .04:
                f.set(x, y, t)


def lens(kind, cx, cy, d):
    """Glass that is not burning: nearly black, a trace of its colour, one glint."""
    def fn(f):
        m, k = DARK[kind]
        disc(f, cx, cy, d, T(m, k))
        disc(f, cx, cy + d * .12, d * .62, T(m, k + .9))
        for i in range(2 if d > 9 else 1):
            f.set(int(cx - d * .2) + i, int(cy - d * .16), ("glass", 4))
    return Paint(fn)


def burning(kind, cx, cy, d):
    """Even steps from a pale centre to a deep rim, and below the hood a wash of light on the board."""
    L, C = "lamp" + kind, "core" + kind

    def fn(f):
        for y in range(int(cy - d // 4), f.h):
            for x in range(f.w):
                if math.hypot(x + .5 - cx, y + .5 - cy) < d / 2 + 1.04 and y < cy + d / 2 + (kind == "go"):
                    f.set(x, y, (L, 0, 1))
        for q, t in ((d, (L, 2)), (d - 2, (L, 3)), (d - 4, (L, 5)), (d - 6, (C, 4)), (d - 8, (C, 5))):
            if q > 1:
                disc(f, cx, cy, q, (*t, 1))
    return Paint(fn)


def vanes(cy, r):
    """The three plates of a hood: across, axis and outward, and a point on the
    lens plane at apothem r. The hood drops about its top back edge."""
    c, s = math.cos(TILT), math.sin(TILT)
    top = cy + r

    def droop(v):
        return v[0], v[1] * c - v[2] * s, v[1] * s + v[2] * c
    back = droop((0, 0, -1))
    for a in (0, 45, -45):
        a = math.radians(a)
        n = (math.sin(a), math.cos(a), 0)
        q = droop((n[0] * r, n[1] * r - r, 0))
        out = droop(n)
        yield a, out, _cross(back, out), back, (CX + q[0], top + q[1], F + q[2])


def hood(b, cy, r, w, deep):
    """The outside of a hood: sheet steel, a lit lip along its mouth."""
    skin = Paint(lambda f: [f.set(i, j, T("graphite", .9 + (.9 if j == f.h - 1 else 0))) for j in range(f.h) for i in range(f.w)] and None)
    for a, n, t, u, P in vanes(cy, r + 1):
        C = [P[k] - u[k] * deep / 2 - n[k] * .5 for k in range(3)]
        x = sheet(b, C, t, u, w, deep, out=skin)
        x.paint["down"] = fill("graphite", 1.5)


def lining(b, cy, r, w, deep, kind=None):
    """The inside: dark, or lit from the lens outward."""
    L = "lamp" + (kind or "go")

    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                f.set(i, j, (L, (4, 3, 2, 1, 1, 0, 0, 0)[min(7, j)], 1) if kind else T("graphite", 1.4 if j == f.h - 1 else -1.8))
    for a, n, t, u, P in vanes(cy, r):
        C = [P[k] - u[k] * deep / 2 + n[k] * .5 for k in range(3)]
        sheet(b, C, t, u, w, deep, inn=Paint(fn), raw=True)


class Head:
    """Three lamps in a column on a white-edged black board, a housing behind."""

    def __init__(self, y0, d, pitch, side, foot, cap, r, w, deep, back):
        self.d, self.r, self.w, self.deep, self.back = d, r, w, deep, back
        self.y0, self.half = y0, d // 2 + side
        self.lamps = [y0 + foot + d // 2 + pitch * k for k in range(3)]          # green, amber, red
        self.y1 = self.lamps[2] + d // 2 + cap

    def body(self, b, slim=False):
        y0, y1, h = self.y0, self.y1, self.half
        white = fill("white", .6)
        seams = [y1 - 1 - (self.lamps[k] + self.lamps[k + 1]) // 2 for k in (1, 0)]
        side = fill("char", -.1) + hseam(*seams)
        if slim:                                                 # one shallow case, its front edge the white border
            edge = {"east": lambda f: f.rect(0, 0, 1, f.h, T("white", .6)), "west": lambda f: f.rect(f.w - 1, 0, 1, f.h, T("white", .6)),
                    "up": lambda f: f.rect(0, f.h - 1, f.w, 1, T("white", .6)), "down": lambda f: f.rect(0, 0, f.w, 1, T("white", .3))}
            b.box((CX - h, y0, self.back), (CX + h, y1, F), side, north=fill("char", .1) + hseam(*seams),
                  **{d: (fill("char", .4) if d in ("up", "down") else side) + Paint(fn) for d, fn in edge.items()}, only=BACK).clean = True
        else:
            b.box((CX - h, y0, F - 1), (CX + h, y1, F), white, north=fill("graphite", .3), only=BACK).clean = True
            i = h - 3
            rear = fill("char", .1) + door(1, 12, 2 * i - 2, y1 - y0 - 15)
            b.box((CX - i, y0 + 1, self.back), (CX + i, y1 - 1, F - 1), side, north=rear, up=fill("char", .5)).clean = True
        for cy in self.lamps:
            hood(b, cy, self.r, self.w, self.deep)

    def lit(self, p, k):
        """The board as it shows at shape k, and the linings of its hoods."""
        h, d = self.half, self.d
        face = Paint(lambda f: [f.set(x, y, T("white", 1.2) if min(x, y, f.w - 1 - x, f.h - 1 - y) == 0 else T("graphite", -1.6)) for y in range(f.h) for x in range(f.w)] and None)
        for j, a in enumerate(ASPECTS):
            if j != k:
                face += lens(a, h, self.y1 - self.lamps[j], d)
        face += burning(ASPECTS[k], h, self.y1 - self.lamps[k], d)
        p.box((CX - h, self.y0, F - 1), (CX + h, self.y1, F), None, south=face, solid=False).raw = True
        for j, c in enumerate(self.lamps):
            lining(p, c, self.r, self.w, self.deep, ASPECTS[k] if j == k else None)


def post(b, y0, y1, r=2.414):
    """Eight 2 px flats that close exactly; every one is turned, so its place need not be whole."""
    def paint(i):
        def fn(f):
            fill("galv", -.2)(f)
            for x in range(f.w):
                for y in range(3):
                    f.set(x, y, T("char", .4)), f.set(x, f.h - 1 - y, T("char", .4))
                add(f, x, 3, -1), add(f, x, f.h - 4, .4)
            for x in range(f.w):                                 # a painted band, the rail family's red
                for y in range(f.h - 8, f.h - 6):
                    f.set(x, y, T("railred", .3 if y > f.h - 8 else .8))
            if i == 3:                                           # the cable up the back, clipped
                for y in range(f.h):
                    f.set(0, y, T("steel" if y % 12 == 6 else "rubber", 0))
        return Paint(fn)
    for i in range(8):
        a = math.tau * i / 8
        n, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
        C = [CX + n[0] * (r - .5), (y0 + y1) / 2, PZ + n[2] * (r - .5)]
        if i % 4:
            sheet(b, C, t, (0, 1, 0), 2, y1 - y0, out=paint(i)).clean = True
        else:                                                    # half a turn puts a square-on flat anywhere
            lo = (CX - 1, y0, round(C[2] - .5))
            q = b.box(lo, (CX + 1, y1, lo[2] + 1), None, solid=False, rot=("y", 180, (CX, y0, (C[2] + lo[2] + .5) / 2)), **{"north" if i == 0 else "south": paint(i)})
            q.facet, q.plain, q.clean = "lrtb", True, True
    b.box((CX - 2, y0, PZ - 2), (CX + 2, y1, PZ + 2), None)


def foot(b):
    """One short pressed-steel sleeper on bare ground; the post's flange plate bolted down on it."""
    def top(f):
        fill("char", .3)(f)
        for x in range(f.w):
            f.set(x, 0, T("char", 1.2)), f.set(x, f.h - 1, T("char", .9))
        f.rect(6, 0, 14, f.h, T("char", -1.2))                   # the shadow the plate stands in
        for y in range(f.h):
            for x in range(7, 19):
                f.set(x, y, T("galv", -.1 + (.9 if y == 0 else -.8 if y == f.h - 1 else 0)))
        for x in (8, 16):
            for y in (2, 8):
                f.rect(x, y, 2, 2, T("steel", 1.6)), f.rect(x, y + 2, 2, 1, T("char", -.6))
    x = b.box((CX - 13, 0, PZ - 6), (CX + 13, 3, PZ + 6), fill("char", 0) + shade(0, 0, 26, 1, .8), up=Paint(top))
    x.raw = True


def slot(f, L):
    """The repeater on the roof, for whoever looks down: one bar, and a shorter second one for the head below."""
    for y in range(f.h):
        n = 8 if y < 2 else 0 if y == 2 else 4
        for x in range(n):
            f.set((f.w - n) // 2 + x, y, (L, 1 if x in (0, n - 1) else 4 if n == 8 else 3, 1))


def number(b, y, s):
    face = fill("white", .1) + text(s[0], 1, 1, "ink", 0) + text(s[1], 6, 1, "ink", 0)
    b.box((CX - 5, y, PZ + 3), (CX + 5, y + 7, PZ + 4), None, south=face, north=fill("char", .2), solid=False).clean = True


def make(name, tag, chain):
    m = Model(name, (1, 1), "aspect", res=32, contact=0)
    b = m.part("body")
    main = Head(48, 12, 13, 4, 2, 4, 6.24, 6, 5, 13)
    small = Head(16, 8, 9, 3, 2, 2, 3.83, 4, 4, 16) if chain else None
    foot(b)
    post(b, 3, main.y0 + 1)
    main.body(b)
    if chain:
        small.body(b, slim=True)
    else:
        number(b, 38, tag)
    for k in range(3):
        p = m.part("lamp@%d" % k, shapes=[k])
        main.lit(p, k)
        if chain:
            small.lit(p, k)
        L = "lamp" + ASPECTS[k]
        y = main.y1 - 6
        p.box((CX - 4, y - 4, main.back - 1), (CX + 4, y + 4, main.back), None, north=Paint(lambda f, L=L: [disc(f, 4, 4, q, (L, t, 1)) for q, t in ((8, 1), (6, 3), (3, 5))] and None), solid=False).raw = True
        p.box((CX - 4, main.y1 - 1, main.back + 1), (CX + 4, main.y1, main.back + (6 if chain else 3)), None, up=Paint(lambda f, L=L: slot(f, L)), solid=False).raw = True
    return m


def models():
    return [make("rail-signal", "S7", False), make("rail-chain-signal", "C7", True)]
