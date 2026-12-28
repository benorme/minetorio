"""Three strokes: a freight diesel run long hood first. Block-out 2."""
import math
from kit import Model, anim
from kit.paint import Paint
import painters
from painters import T, box, fill
from planes import bar, plate
from shapes import round_cap

painters.PAINT.add("railred")
S = math.tan(math.radians(30))
SILL, DECK, H1, H2, H3 = 28, 36, 56, 75, 92
A, B, C, TAIL = 3, 92, 126, 208                                  # where each stroke meets the deck; the crown's rear edge
RED = lambda d=0: fill("railred", d)                             # noqa: E731
DK = lambda d=0: fill("char", d)                                 # noqa: E731
GL = Paint(lambda f: f.rect(0, 0, f.w, f.h, ("glass", 1)))
NF = (0, math.sin(math.radians(30)), -math.cos(math.radians(30)))      # which way a stroke faces
NB = tuple(-k for k in NF)


def at(z0, y):
    return z0 + (y - DECK) * S


def tail(y):
    return TAIL - (H3 - y) * S


def pair(b, pts, paint, x=32, **kw):
    """A plate on the east side, and its mirror on the west. pts seen from the east: front is to the right."""
    plate(b, pts, paint, **kw)
    q = [(2 * x - p[0], *p[1:]) for p in pts]
    plate(b, [q[1], q[0], *q[:1:-1]], paint, **kw)


def rim(b, pts, w, d, paint, skip=(), n=NF, faces="nlrb"):
    for i, (p, q) in enumerate(zip(pts, pts[1:] + pts[:1])):
        if i not in skip:
            bar(b, p, q, w, d, n, paint, faces, ends=w / 2)


def bogie(m, b, z, name, axles, gap=20):
    for i in range(axles):
        q = z + round((i - (axles - 1) / 2) * gap)
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, 20, q), (1, 0, 0), "travel", scale=-360))
        w = round_cap(fill("steel", 0) + box(3, 3, 12, 12, "char", .5), 9, 16)
        for x in (18, 43):
            a.box((x, 11, q - 9), (x + 3, 29, q + 9), None, east=w, west=w, solid=False)
    L = (axles - 1) * gap // 2 + 11
    b.box((22, 14, z - L), (42, 28, z + L), DK(-1.5))
    for x0, x1 in ((9, 15), (49, 55)):
        b.box((x0, 19, z - L), (x1, 26, z + L), DK(.3))
        for i in range(axles):
            q = z + round((i - (axles - 1) / 2) * gap)
            b.box((x0 - 1, 15, q - 4), (x1 + 1, 25, q + 4), DK(.8))


def frame_ends(b, z0, z1):
    for s, z in ((-1, z0), (1, z1)):
        a, c = sorted((z, z + s * 10))
        b.box((28, 20, a), (36, 28, c), fill("iron", .3))


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True, pose={"work": .3})
    b = m.part("body")
    Z0, Z1 = -3, 198
    b.box((4, SILL, Z0), (60, DECK, Z1), DK(0))
    t0, t1 = 70, 118                                             # tank between the bogies, ends undercut
    for s in (1, -1):
        X = 32 + s * 26
        q = [(X, 13, t1 - 6), (X, 13, t0 + 6), (X, SILL, t0 - 2), (X, SILL, t1 + 2)]
        plate(b, q if s > 0 else [q[1], q[0], q[3], q[2]], DK(.4))
    plate(b, [(58, 13, t0 + 6), (6, 13, t0 + 6), (6, SILL, t0 - 2), (58, SILL, t0 - 2)], DK(.2))
    plate(b, [(6, 13, t1 - 6), (58, 13, t1 - 6), (58, SILL, t1 + 2), (6, SILL, t1 + 2)], DK(.2))
    bogie(m, b, 39, "a", 3), bogie(m, b, 151, "b", 3)
    frame_ends(b, Z0 - 6, Z1)
    # the plough carries the first stroke down to the rail
    k = lambda x, y: (x, y, at(A - 2, y))                        # noqa: E731
    plate(b, [k(60, 13), k(4, 13), k(4, SILL + 1), k(60, SILL + 1)], DK(.6), back=DK(-1))
    b.box((6, 14, 184), (58, SILL, 188), DK(-.5))
    # stroke 1: the hood, its sides leaning in
    x0, x1 = 4, 11
    pair(b, [(64 - x0, DECK, at(B, DECK)), (64 - x0, DECK, A), (64 - x1, H1, at(A, H1)), (64 - x1, H1, at(B, H1))], RED(.1))
    b.box((x1, H1 - 1, round(at(A, H1))), (64 - x1, H1, round(at(B, H1))), None, up=RED(.2) + box(14, 0, 14, 200, "char", .3))
    n = [(64 - x0, DECK, A), (x0, DECK, A), (x1, H1, at(A, H1)), (64 - x1, H1, at(A, H1))]
    plate(b, n, RED(.1)), rim(b, n, 3, 2, RED(.5), skip=(0,))
    # stroke 2: the cab, upright
    x = 4
    pair(b, [(64 - x, DECK, C), (64 - x, DECK, B), (64 - x, H2, at(B, H2)), (64 - x, H2, at(C, H2))], RED())
    pair(b, [(64 - x, 54, at(C, 54)), (64 - x, 54, at(B, 54)), (64 - x, 70, at(B, 70)), (64 - x, 70, at(C, 70))], GL, out=.3)
    b.box((x, H2 - 1, round(at(B, H2))), (64 - x, H2, round(at(C, H2))), None, up=RED(.2))
    n = [(64 - x, DECK, B), (x, DECK, B), (x, H2, at(B, H2)), (64 - x, H2, at(B, H2))]
    plate(b, n, RED(.1)), rim(b, n, 4, 3, RED(.5), skip=(0,))
    plate(b, [(64 - x, H1 + 1, at(B, H1 + 1)), (x, H1 + 1, at(B, H1 + 1)), (x, H2 - 2, at(B, H2 - 2)), (64 - x, H2 - 2, at(B, H2 - 2))], GL, out=.3)
    # stroke 3: the crown, its sides leaning out
    F0, F1, X0 = 60, 85, 10
    b.box((X0, DECK, 142), (64 - X0, F0 + 2, round(tail(F0))), DK(-.8), side=DK(-.8))
    pair(b, [(64 - X0, F0, tail(F0)), (64 - X0, F0, at(C, F0)), (64, F1, at(C, F1)), (64, F1, tail(F1))], RED(0))
    pair(b, [(64, F1, tail(F1)), (64, F1, at(C, F1)), (64, H3, at(C, H3)), (64, H3, tail(H3))], RED(.4))
    for s, X, Y in ((1, 64 - X0, 64), (-1, X0, 0)):
        bar(b, (X, F0, at(C, F0)), (Y, F1, at(C, F1)), 4, 3, NF, RED(.5), "nlrb", 1)
        bar(b, (Y - s * 2, F1, at(C, F1)), (Y - s * 2, H3, at(C, H3)), 4, 3, NF, RED(.5), "nlrb", 0)
        bar(b, (X, F0, tail(F0)), (Y, F1, tail(F1)), 4, 3, NB, RED(.5), "nlrb", 1)
        bar(b, (Y - s * 2, F1, tail(F1)), (Y - s * 2, H3, tail(H3)), 4, 3, NB, RED(.5), "nlrb", 0)
        X = 32 + s * 26
        bar(b, (X, DECK, C), (X, H2, at(C, H2)), 4, 4, NF, RED(.5), "nlrb", 0)
    for z, f in ((lambda y: at(C, y), 1), (tail, -1)):
        q = [(64 - X0, F0, z(F0)), (X0, F0, z(F0)), (0, F1, z(F1)), (0, H3, z(H3)), (64, H3, z(H3)), (64, F1, z(F1))]
        q = q if f > 0 else [q[1], q[0], q[5], q[4], q[3], q[2]]
        plate(b, q, DK(-1))
        bar(b, (0, H3 - 1.5, z(H3 - 1.5)), (64, H3 - 1.5, z(H3 - 1.5)), 3, 3, NF if f > 0 else NB, RED(.5), "nlr")
    zf, zt = round(at(C, H3)), TAIL
    b.box((0, H3 - 1, zf), (64, H3, zt), None, up=RED(.3))
    b.box((4, H3 - 1, zf + 4), (60, H3, zt - 4), None, up=DK(-1))
    fan = round_cap(painters.fan("steel", -.3, 7), 13, 16)
    for i, X in enumerate((18, 46)):
        f = m.part("fan%d" % i, anim=anim("spin", (X, 0, (zf + zt) // 2), (0, 1, 0), "work", scale=400))
        f.box((X - 13, H3, (zf + zt) // 2 - 13), (X + 13, H3 + 1, (zf + zt) // 2 + 13), None, up=fan, solid=False)
    return m


def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    b.box((4, SILL, -6), (60, DECK, 166), DK(0))
    frame_ends(b, -6, 166)
    bogie(m, b, 28, "a", 2, 22), bogie(m, b, 132, "b", 2, 22)
    b.box((14, 16, 60), (50, SILL, 100), DK(-.6))
    Y, X0, Z0, Z1 = 60, 8, 12, 148
    e = (Y - DECK) * S
    x1 = 2
    lo = [(X0, DECK, Z0), (64 - X0, DECK, Z0), (64 - X0, DECK, Z1), (X0, DECK, Z1)]
    hi = [(x1, Y, Z0 - e), (64 - x1, Y, Z0 - e), (64 - x1, Y, Z1 + e), (x1, Y, Z1 + e)]
    for i in range(4):
        j = (i + 1) % 4
        plate(b, [lo[j], lo[i], hi[i], hi[j]], RED(-.3), back=fill("rust", -.5))
        bar(b, lo[i], hi[i], 4, 4, (0, 0, -1 if i < 2 else 1), RED(.3), "nlrb")
    b.box((X0, DECK, Z0), (64 - X0, DECK + 1, Z1), None, up=fill("rust", -.8))
    a, z = round(Z0 - e) - 1, round(Z1 + e) + 1
    for l, h in (((0, a), (5, z)), ((59, a), (64, z)), ((5, a), (59, a + 5)), ((5, z - 5), (59, z))):
        b.box((l[0], Y - 1, l[1]), (h[0], Y + 3, h[1]), RED(.4))
    for k in range(6):
        q = Z0 + 5 + k * 25
        for l, h in ((1, 8), (56, 63)):
            b.box((l, SILL, q), (h, Y, q + 4), RED(.2))
    return m


def models():
    return [loco(), wagon()]
