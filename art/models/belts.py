"""Conveyors: rubber slats between enamelled rails. Item flow is north."""
import math
from tp_art import paint as P
from tp_art.paint import Face, Paint

FAMILY = {1: "", 2: "fast-", 3: "express-", 4: "turbo-"}
# texels per tick is 0.5, 1, 1.5, 2: (frame order step, ticks per frame)
RATE = {1: (1, 2), 2: (1, 1), 3: (3, 2), 4: (2, 1)}
RIDE = 4            # belt surface height; items sit on this


def slat(lat, s, tier, stretch=1.0):
    """One texel of moving surface. lat 0..13 across, s = distance along.
    `stretch` is texels per unit of s, which grows with radius on a bend; the
    chevron is drawn in texels so it keeps its shape there."""
    d = abs(lat + .5 - 7) if stretch != 1 else abs(int(lat) - 6.5)
    back = ((11.99 - s % 16) % 16) * stretch - d
    lat, s = int(lat), int(s) % 16
    q = s % 4
    tone = (0, 1, 2, 1)[q]
    if lat in (0, 13):
        return ("rubber", max(0, tone - 1))
    if d < 4 and 0 <= back < 2 and P._hash(int(lat), int(back), 27) % 9:      # worn paint chevron
        return ("t%d" % tier, 1 if q else 0)
    return ("rubber", tone)


def strip_face(tier, curve):
    """16 frames stacked downward, each scrolled one texel further."""
    f = Face(16, 256, ("rubber", 0))
    for k in range(16):
        for z in range(16):
            for x in range(16):
                if curve:
                    a, b = x + .5, z + .5
                    r = math.sqrt(a * a + b * b)
                    if r >= 16.6:           # outside the bend: ground shows
                        f.set(x, k * 16 + z, None)
                    if not 1 <= r < 15:
                        continue
                    lat, s = r - 1, math.atan2(a, b) / (math.pi / 2) * 16
                    f.set(x, k * 16 + z, slat(lat, s - k + 16, tier, r * math.pi / 32))
                    continue
                else:
                    if not 1 <= x < 15:
                        continue
                    lat, s = x - 1, 15.5 - z
                f.set(x, k * 16 + z, slat(lat, s - k + 16, tier))
    if curve == "east":
        f.px = [row[::-1] for row in f.px]
    return f


def strips(tier):
    step, ticks = RATE[tier]
    out = {}
    for n, c in (("straight", None), ("curve_w", "west"), ("curve_e", "east")):
        out[n] = ("belt_t%d_%s" % (tier, n), strip_face(tier, c), step, ticks)
    return out


def _strips(m, tier, names):
    for n in names:
        m.strips[n] = {"texture": "throughput:block/strip/belt_t%d_%s" % (tier, n), "frame": [16, 16], "frames": 16, "rate": tier / 2}


def _surface(m, name, strip, lo, hi, shapes=None):
    m.part(name, strip=strip, shapes=shapes).box((lo[0], RIDE - 1, lo[1]), (hi[0], RIDE, hi[1]), None, up=P.solid("rubber"))


def _rail(p, lo, hi, tier=None):
    """Iron rail on a gunmetal sill. Belts are most of a factory, so colour is
    rationed: with a `tier` the cap carries one short dash of worn paint."""
    p.box((lo[0], 0, lo[1]), (hi[0], 4, hi[1]), P.plate("gun", seam=0))
    p.box((lo[0], 4, lo[1]), (hi[0], 6, hi[1]), P.solid("gun", 2), up=P.solid("iron", 1) + (_dash(tier) if tier else P.solid("iron", 1)))


def _dash(tier):
    def fn(f):
        L = max(f.w, f.h)
        a, b = (4, 12) if L >= 12 else (0, L)
        for k in range(a, b):
            if P._hash(k, L, 33) % 5:
                f.rect(k if f.w == L else 0, k if f.h == L and f.w != L else 0, 1 if f.w == L else f.w, f.h if f.w == L else 1, ("t%d" % tier, 1))
    return Paint(fn)


def tag(tier, x, y, w=4, h=4):
    """A small painted plate: the tier mark for hoods and housings."""
    def fn(f):
        X, Y = P._pos(x, w, f.w), P._pos(y, h, f.h)
        f.rect(X, Y, w, h, ("t%d" % tier, 1))
        f.rect(X, Y, w, 1, ("t%d" % tier, 2))
        f.set(X + w - 1, Y + h - 1, ("iron", 1))
    return Paint(fn)


def models():
    return []
