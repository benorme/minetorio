"""One red sheet folded down the middle, from the prow to the last wagon.

The nose plane, the roof plane and the cab side share one set of directions:
R runs up the raked prow, A runs outward and back, square to R in the nose
plane. The pitch of the roof is worked out so that A also lies in the roof.
So the nose is a true rectangle, and windows, seams and the brow all run with
the texels. Where a plane has to be cut across its texels a trim covers the cut."""
import math
from kit import Model, anim
from kit.paint import Paint, at
from painters import (T, add, bars, bolts, box, chequer, door, fan, fill, frame, h01, hseam, light, louvre, noise, plate, recess, ribs, run, shade,
                      slots, smudge, text, vseam)
from shapes import _cross, _dot, bar, lug, sheet, vcyl

CX, RAIL_TOP = 32, 11
RED = lambda d=0: fill("railred", d)                             # noqa: E731


def unit(v):
    n = math.sqrt(_dot(v, v))
    return tuple(k / n for k in v)


class Fold:
    """The engine's red sheet, from five numbers."""

    def __init__(s, tip=(-6, 14), top=82, rake=27, long=46, half=26, tail=(198, 62)):
        t = math.tan(math.radians(rake))
        s.tip, s.half, s.rake, s.long = tip, half, rake, long
        s.peak = (tip[0] + t * (top - tip[1]), top)
        s.fall = (top - tail[1]) / (tail[0] - s.peak[0])
        s.pitch = long / half * math.cos(math.radians(rake)) ** 2 * (t - s.fall)     # drop of the roof per pixel outward
        s.tan, s.tail = t, tail[0]
        s.R = (0, math.cos(math.radians(rake)), math.sin(math.radians(rake)))
        s.D = unit((0, -s.fall, 1))                              # along the ridge, to the tail

    def ridge(s, z):
        return s.peak[1] - s.fall * (z - s.peak[0])

    def shoulder(s, z):
        return s.ridge(z) - s.pitch * s.half

    def prow(s, y):
        """z of the crease at height y; the nose meets the side `long` behind it."""
        return s.tip[0] + s.tan * (y - s.tip[1])

    def corner(s):
        """Where nose, side and roof meet."""
        y = (s.shoulder(0) - s.fall * (s.prow(0) + s.long)) / (1 + s.fall * s.tan)
        return s.prow(y) + s.long, y

    def A(s, side):
        th = math.atan2(s.half, s.long)
        h = (side * math.sin(th), 0, math.cos(th))
        k = _dot(h, s.R)
        return unit(tuple(h[i] - k * s.R[i] for i in range(3)))


def neg(v):
    return tuple(-k for k in v)


def go(p, *steps):
    """A point, moved: go(p, (dir, n), ...)."""
    for d, n in steps:
        p = tuple(p[k] + d[k] * n for k in range(3))
    return p


def plane(b, o, U, V, w, h, paint, facing, keep=None, inn=None, marks=None, raw=False, lift=0.0):
    """A sheet whose outer face passes through o. It is drawn w texels along U
    and h along V from there, whichever way round that looks from outside, so the
    two sides of the train share one drawing; `marks` (lettering) goes on after
    and is never mirrored. `facing` is any vector to the outside. keep(x, y, z)
    says which texels stay."""
    n = _cross(U, neg(V))
    flip = _dot(n, facing) < 0
    along, n = (neg(U), neg(n)) if flip else (U, n)
    c = go(o, (U, w / 2), (V, h / 2), (n, lift - .5))

    def draw(f, q, mirror, letters=None):
        q(f)
        if keep:
            for j in range(f.h):
                for i in range(f.w):
                    if not keep(*go(o, (U, i + .5), (V, j + .5))):
                        f.set(i, j, None)
        if mirror:
            f.px = [row[::-1] for row in f.px]
        if letters:
            letters(f)
    return sheet(b, c, along, neg(V), w, h, Paint(lambda f: draw(f, paint, flip, marks)), Paint(lambda f: draw(f, inn, not flip)) if inn else None, raw=raw)


def wheel(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if r > c + .1 else T("steel", .6) if r > c - 1.4 else T("char", -1.1) if r > 3 and int(math.degrees(math.atan2(y + .5 - c, x + .5 - c)) // 45) % 2 else T("char", .1))


def bogie(m, b, z, name, wb=30):
    ax = RAIL_TOP + 7
    for i, q in enumerate((z - wb // 2, z + wb // 2)):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, ax, q), (1, 0, 0), "travel", scale=-360))
        for x in (18, 43):
            a.box((x, ax - 7, q - 7), (x + 3, ax + 7, q + 7), None, east=Paint(wheel), west=Paint(wheel), solid=False).facet = "lrtb"
    for x0, x1 in ((11, 15), (49, 53)):
        b.box((x0, 17, z - wb // 2 - 8), (x1, 25, z + wb // 2 + 8), fill("char", .1))


def block(name, F, sill=(26, 32), cab=26, notch=1.0, under=5):
    m = Model(name, (2, 6), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    z1, hx, red, dark = F.tail, F.half, RED(), fill("char", 0)
    bogie(m, b, 38, "axle_a"), bogie(m, b, 154, "axle_b")
    peak = (CX, F.peak[1], F.peak[0])
    down, back = neg(F.R), (0, -F.R[2], F.R[1])
    h = round(math.dist(F.tip[::-1], (F.peak[1], F.peak[0])))
    a = F.A(1)
    lean = a[2] / a[0]                                           # how far the brow runs back per pixel outward
    for s in (-1, 1):
        A = F.A(s)
        w = round(hx / a[0])
        glass = box(4, 5, w - 12, 16, "glass", -1)
        plane(b, peak, A, down, w, h, red + glass, (s, 0, -1), lambda x, y, z: y > sill[0])
        q = go(peak, (A, w))                                     # the corner
        plane(b, go(q, (back, 0), (F.R, 6)), back, down, round(cab * F.R[1]), h, red + box(3, 10, 14, 16, "glass", -1), (s, 0, 0),
              lambda x, y, z: F.shoulder(z) >= y > sill[0])
        out = unit(tuple(A[k] - F.D[k] * _dot(A, F.D) for k in range(3)))
        W, L = round(hx / abs(out[0])), round((z1 - F.peak[0]) / F.D[2])
        plane(b, peak, F.D, out, L, W, red, (0, 1, 0), lambda x, y, z: F.peak[0] + abs(x - CX) * lean <= z <= z1 - (hx - abs(x - CX)) * lean * notch, inn=dark)
    z0 = round(F.prow(sill[1]) + F.long + cab)
    n = 6
    for i in range(n):
        p, c = z0 + (z1 - 4 - z0) * i // n, z0 + (z1 - 4 - z0) * (i + 1) // n
        b.box((CX - hx + under, sill[1], p), (CX + hx - under, int(F.shoulder(c)) + 1, c), fill("char", -.6))
    b.box((CX - hx, sill[0], round(F.prow(29) + F.long)), (CX + hx, sill[1], z1), dark)
    b.box((14, 13, 74), (50, 26, 118), fill("char", -.3))
    b.box((28, 21, -14), (36, 28, 6), dark), b.box((28, 21, z1), (36, 28, z1 + 8), dark)
    return m


def models():
    return [block("locomotive", Fold()), block("loco-steep", Fold(rake=22, long=52, top=84, tail=(198, 58)), notch=.6), block("loco-long", Fold(rake=33, long=46, top=80, tail=(198, 66)), notch=.6)]
