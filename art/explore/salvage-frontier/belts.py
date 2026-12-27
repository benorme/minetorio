"""Belts: no paint, ever. Tier is the chevron count and the build of the rails."""
from kit import Model, belt
from kit.paint import Paint
import painters as P

LO, HI, Y = 3, 13, 4
BED = P.plain("rubber", 0)


def mirror(code):
    """Box and angle helpers for a bend: code 1 is authored, code 2 is its mirror in x."""
    if code == 1:
        return (lambda lo, hi: (lo, hi)), 1
    return (lambda lo, hi: ((16 - hi[0], lo[1], lo[2]), (16 - lo[0], hi[1], hi[2]))), -1


def rubber(chevrons, mark, rib=4):
    def texel(lat, s):
        d = abs(lat - (HI - LO) / 2)
        if d < 3 and int(s + d) % 16 in chevrons:
            return mark
        return ("rubber", 2 if int(s) % rib == 0 else 1)
    return texel


# ---- Wreck: scaffold-tube rails clamped to timber sleepers ---------------------------
def transport_belt():
    m = Model("transport-belt", (1, 1), "belt")
    belt.strips(m, rubber((10,), ("chalk", 1)), LO, HI)
    belt.surface(m, Y, LO, HI)

    p = m.part("frame", shapes=[0])
    p.box((2, 0, 0), (14, 3, 16), BED)
    for x in (0, 14):
        p.box((x, 0, 6), (x + 2, 2, 10), P.TIMBER_END)              # sleeper end
        p.box((x, 3, 0), (x + 2, 5, 16), P.tube())                  # rail
    for x in (0, 13):
        p.box((x, 2, 7), (x + 3, 6, 9), P.coupler())

    def bend(m, code):
        mx, sg = mirror(code)
        p = m.part("frame")
        for lo, hi in (((0, 0, 0), (14, 3, 7)), ((0, 0, 7), (11, 3, 11)), ((0, 0, 11), (7, 3, 14))):
            p.box(*mx(lo, hi), BED)
        p.box(*mx((9, 0, 9), (13, 2, 13)), P.TIMBER_END)
        p.box(*mx((0, 2, 0), (3, 6, 3)), P.coupler())               # the inside of the bend is one post
        p.box(*mx((0, 3, 13), (8, 5, 15)), P.tube(), rot=("y", 15 * sg, None))
        p.box(*mx((6, 3, 9), (14, 5, 11)), P.tube(), rot=("y", 45 * sg, None))
        p.box(*mx((13, 3, 0), (15, 5, 8)), P.tube(), rot=("y", -15 * sg, None))
        p.box(*mx((6, 2, 11), (9, 6, 14)), P.coupler(), rot=("y", 30 * sg, None))       # couplers where the chords meet
        p.box(*mx((11, 2, 6), (14, 6, 9)), P.coupler(), rot=("y", 60 * sg, None))
    m.by_shape((1, 2), bend)
    return m


# ---- Works: sealed housings, a lit dash on each ---------------------------------------
def dash(n=6):
    """A recessed light along the middle of a housing top."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("graphite", 2))
        if f.h >= f.w:
            for y in range((f.h - n) // 2, (f.h + n) // 2):
                f.set(f.w // 2, y, ("ice", 0, 1))
        else:
            for x in range((f.w - n) // 2, (f.w + n) // 2):
                f.set(x, f.h // 2, ("ice", 0, 1))
    return Paint(fn)


def express_belt():
    m = Model("express-transport-belt", (1, 1), "belt")
    belt.strips(m, rubber((6, 9, 12), ("zinc", 3), rib=2), LO, HI)
    belt.surface(m, Y, LO, HI)
    side = P.GRAPHITE

    p = m.part("frame", shapes=[0])
    p.box((0, 0, 0), (16, 2, 16), side)
    p.box((3, 2, 0), (13, 3, 16), BED)
    p.box((0, 2, 0), (2, 6, 16), side, up=dash())
    p.box((14, 2, 0), (16, 6, 16), side, up=dash())
    for x in (2, 13):
        p.box((x, 2, 0), (x + 1, 5, 16), side, up=P.plain("graphite", 1))

    def bend(m, code):
        mx, sg = mirror(code)
        p = m.part("frame")
        for lo, hi in (((0, 0, 0), (15, 2, 7)), ((0, 0, 7), (12, 2, 11)), ((0, 0, 11), (7, 2, 15))):
            p.box(*mx(lo, hi), side)
        for lo, hi in (((0, 2, 0), (13, 3, 7)), ((0, 2, 7), (10, 3, 10)), ((0, 2, 10), (7, 3, 13))):
            p.box(*mx(lo, hi), BED)
        p.box(*mx((0, 2, 0), (3, 6, 3)), side, up=P.plain("graphite", 2))
        p.box(*mx((0, 2, 12), (8, 6, 15)), side, up=dash(4), rot=("y", 15 * sg, None))
        p.box(*mx((6, 2, 8), (14, 6, 11)), side, up=dash(4), rot=("y", 45 * sg, None))
        p.box(*mx((12, 2, 0), (15, 6, 8)), side, up=dash(4), rot=("y", -15 * sg, None))
    m.by_shape((1, 2), bend)
    return m


def models():
    return [transport_belt(), express_belt()]
