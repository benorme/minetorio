"""Conveyors: rubber slats between enamelled rails. Item flow is north."""
import math
from tp_art import paint as P
from tp_art.kit import STEEL, SLATE, FIT, DECK
from tp_art.model import Model, anim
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
        m.strips[n] = {"texture": "throughput:block/strip/belt_t%d_%s" % (tier, n), "stopped": "throughput:block/strip/belt_t%d_%s_stopped" % (tier, n), "frame": [16, 16], "frames": 16}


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


def belt(tier):
    m = Model(FAMILY[tier] + "transport-belt", (1, 1), "belt")
    _strips(m, tier, ("straight", "curve_w", "curve_e"))
    m.attach = {"item_y": RIDE}
    _surface(m, "surface", "straight", (1, 0), (15, 16), [0])
    _surface(m, "surface_w", "curve_w", (0, 0), (16, 16), [1])
    _surface(m, "surface_e", "curve_e", (0, 0), (16, 16), [2])
    end = P.plate("gun", 1, seam=0) + P.vent(None, 1, 10, 1)      # open ends: roller shadow
    m.part("bed").box((1, 0, 0), (15, 3, 16), end, only=("north",), solid=False)
    m.part("bed_s", shapes=[0]).box((1, 0, 0), (15, 3, 16), end, only=("south",), solid=False)
    m.part("bed_w", shapes=[1]).box((0, 0, 1), (16, 3, 15), end, only=("west",), solid=False)
    m.part("bed_e", shapes=[2]).box((0, 0, 1), (16, 3, 15), end, only=("east",), solid=False)
    p = m.part("rails", shapes=[0])
    _rail(p, (0, 0), (1, 16))
    _rail(p, (15, 0), (16, 16), tier)         # the right-hand rail is marked
    for name, shape, fx in (("rails_w", 1, lambda a, b: (a, b)), ("rails_e", 2, lambda a, b: (16 - b, 16 - a))):
        p = m.part(name, shapes=[shape])

        def rail(x0, z0, x1, z1, mark=False):
            a, b = fx(x0, x1)
            _rail(p, (a, z0), (b, z1), tier if mark else None)
        rail(0, 0, 1, 1)                    # inner post
        rail(15, 0, 16, 5)                  # outer rail, stepped round the bend
        rail(14, 5, 16, 8)
        rail(12, 8, 14, 11, True)
        rail(8, 12, 11, 14)
        rail(11, 11, 12, 12, True)
        rail(5, 14, 8, 16)
        rail(0, 15, 5, 16)
    return m


def underground(tier):
    m = Model(FAMILY[tier] + "underground-belt", (1, 1), "underground")
    _strips(m, tier, ("straight",))
    m.attach = {"item_y": RIDE}
    for name, shape in (("entry", 0), ("exit", 1)):
        def z(a, b):
            return (a, b) if shape == 0 else (16 - b, 16 - a)
        a, b = z(4, 16)
        _surface(m, name + "_surface", "straight", (1, a), (15, b), [shape])
        p = m.part(name, shapes=[shape])
        a, b = z(4, 16)
        p.box((2, 0, a), (14, 3, b), P.plate("gun", 1, seam=0), only=("south",) if shape == 0 else ("north",))
        a, b = z(9, 16)
        _rail(p, (0, a), (1, b))
        _rail(p, (15, a), (16, b))
        a, b = z(0, 9)                      # hood: cheeks, roof, dark throat
        for x in (0, 14):
            p.box((x, 0, a), (x + 2, 10, b), P.plate("iron", seam=0))
        a, b = z(0, 4)
        p.box((2, 0, a), (14, 10, b), P.plate("iron", seam=0) + P.vent(None, 3, 8, 4),
              **({"south": P.solid("rubber", 0)} if shape == 0 else {"north": P.solid("rubber", 0)}))
        a, b = z(0, 10)
        p.box((0, 10, a), (16, 13, b), P.plate("iron", 1, seam=0) + tag(tier, None, 0, 4, 3), up=P.plate("gun", seam=0)
              + P.glyph(("...##...", "..####..", ".##..##.", "##....##"), "coal", 0, x=1, y=5 if shape == 0 else 1, shade=False)
              + tag(tier, -3, 5 if shape == 0 else 1))
        a, b = z(1, 4)
        p.box((3, 13, a), (13, 15, b), P.plate("gun", seam=0))
    return m


def splitter(tier):
    m = Model(FAMILY[tier] + "splitter", (2, 1), "none")
    _strips(m, tier, ("straight",))
    m.attach = {"item_y": RIDE}
    _surface(m, "surface_l", "straight", (1, 0), (15, 16))
    p2 = m.part("surface_r", strip="straight")
    b = p2.box((17, RIDE - 1, 0), (31, RIDE, 16), None, up=P.solid("rubber"))
    b.uv_override = [1, 0, 15, 16]
    p = m.part("frame")
    for x in (1, 17):
        p.box((x, 0, 0), (x + 14, 3, 16), P.plate("gun", 1, seam=0) + P.vent(None, 1, 10, 1), only=("north", "south"))
    _rail(p, (0, 0), (1, 16))
    _rail(p, (31, 0), (32, 16))
    _rail(p, (15, 0), (17, 5))
    _rail(p, (15, 11), (17, 16))
    p.box((14, 0, 5), (18, 10, 11), P.plate("iron", seam=0))       # diverter pier
    p.box((0, 6, 4), (2, 10, 12), P.plate("iron", seam=0))
    p.box((30, 6, 4), (32, 10, 12), P.plate("iron", seam=0))
    p.box((0, 10, 3), (32, 14, 13), P.plate("iron", 1, seam=0) + tag(tier, None, 0, 6, 3), up=P.plate("gun", seam=0) + P.rivets()
          + P.glyph(("..#..", ".###.", "#####"), "coal", 0, x=2, shade=False) + P.glyph(("..#..", ".###.", "#####"), "coal", 0, x=-2, shade=False)
          + tag(tier, 7, None, 3, 4) + tag(tier, -7, None, 3, 4))
    m.rotor("cam", 16, 15, 8, 3, 1, way=-1, speed=300)
    return m


def models():
    return [f(t) for f in (belt, underground, splitter) for t in FAMILY]
