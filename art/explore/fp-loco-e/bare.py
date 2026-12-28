"""Blockout."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, fill
from shapes import _cross, _dot, hcyl

painters.PAINT.add("railred")
RED = lambda d=0: fill("railred", d)                             # noqa: E731
DK = lambda d=0: fill("char", d)                                 # noqa: E731


# ---- planes ------------------------------------------------------------------------
def unit(v):
    l = math.sqrt(_dot(v, v))
    return tuple(k / l for k in v)


def sub(a, b): return tuple(p - q for p, q in zip(a, b))
def mid(*p): return tuple(sum(k) / len(p) for k in zip(*p))


def place(b, C, t, u, w, h, d, **faces):
    """A box w along t, h along u, d along t x u, its middle at C. It sits on the
    grid, and one turn about one axis brings it home. Faces: out, back, right, left, top, foot."""
    n = _cross(t, u)
    M = [[t[k], u[k], n[k]] for k in range(3)]
    ang = math.acos(max(-1, min(1, (M[0][0] + M[1][1] + M[2][2] - 1) / 2)))
    if ang < 1e-3:
        ax = (0, 1, 0)
    elif ang > math.pi - 1e-3:
        q = [math.sqrt(max(0, (M[k][k] + 1) / 2)) for k in range(3)]
        m = q.index(max(q))
        ax = tuple(q[k] if k == m else (M[m][k] + M[k][m]) / 4 / q[m] for k in range(3))
    else:
        s = 2 * math.sin(ang)
        ax = (M[2][1] - M[1][2]) / s, (M[0][2] - M[2][0]) / s, (M[1][0] - M[0][1]) / s
    best = None
    for dx in range(-3, 4):
        for dy in range(-3, 4):
            for dz in range(-3, 4):
                lo = round(C[0] - w / 2) + dx, round(C[1] - h / 2) + dy, round(C[2] - d / 2) + dz
                e = C[0] - lo[0] - w / 2, C[1] - lo[1] - h / 2, C[2] - lo[2] - d / 2
                k = _dot(e, e) if ang < 1e-3 else abs(_dot(e, ax)) + .002 * math.sqrt(_dot(e, e))
                if best is None or k < best[0]:
                    best = k, lo, e
    _, lo, e = best
    rot = None
    if ang >= 1e-3:
        al = _dot(e, ax)
        e = [e[k] - al * ax[k] for k in range(3)]
        q, f = _cross(ax, e), 1 / (2 * math.tan(ang / 2)) if ang < math.pi - 1e-3 else 0
        m = [lo[0] + w / 2, lo[1] + h / 2, lo[2] + d / 2]
        rot = ax, round(math.degrees(ang), 5), tuple(round(m[k] + e[k] / 2 + q[k] * f, 4) for k in range(3))
    names = dict(out="south", back="north", right="east", left="west", top="up", foot="down")
    x = b.box(lo, (lo[0] + w, lo[1] + h, lo[2] + d), None, solid=False, rot=rot, **{names[k]: v for k, v in faces.items() if v})
    x.facet, x.plain = "lrtb", True
    return x


def facet(b, pts, paint, proud=0):
    """A flat plate cut to any convex outline. `pts` run anticlockwise seen from outside."""
    n = unit(_cross(sub(pts[1], pts[0]), sub(pts[2], pts[0])))
    t = (1, 0, 0) if abs(n[1]) > .999 else unit(_cross((0, 1, 0), n))
    u = _cross(n, t)
    uv = [(_dot(sub(p, pts[0]), t), _dot(sub(p, pts[0]), u)) for p in pts]
    a0, a1, c0, c1 = min(p[0] for p in uv), max(p[0] for p in uv), min(p[1] for p in uv), max(p[1] for p in uv)
    w, h = max(1, math.ceil(a1 - a0 - .1)), max(1, math.ceil(c1 - c0 - .1))
    ma, mc = (a0 + a1) / 2, (c0 + c1) / 2
    C = tuple(pts[0][k] + t[k] * ma + u[k] * mc + n[k] * (proud - .5) for k in range(3))

    def cut(f):
        paint(f)
        for j in range(f.h):
            for i in range(f.w):
                p = ma - f.w / 2 + i + .5, mc + f.h / 2 - j - .5
                for q, r in zip(uv, uv[1:] + uv[:1]):
                    e = r[0] - q[0], r[1] - q[1]
                    if (e[0] * (p[1] - q[1]) - e[1] * (p[0] - q[0])) / math.hypot(*e) < -.45:
                        f.set(i, j, None)
                        break
    return place(b, C, t, u, w, h, 1, out=Paint(cut))


def rib(b, p, q, n, paint, w=2, d=2, proud=1, ends=False, side=None):
    """A square bar laid along the crease p to q, standing `proud` of it along n."""
    u = unit(sub(q, p))
    n = unit(sub(n, tuple(_dot(n, u) * k for k in u)))
    t = _cross(u, n)
    L = math.sqrt(_dot(sub(q, p), sub(q, p)))
    c = mid(p, q)
    C = tuple(c[k] + n[k] * (proud - d / 2) for k in range(3))
    s = side or paint
    return place(b, C, t, u, w, max(1, round(L)), d, out=paint, right=s, left=s, top=ends and paint, foot=ends and paint)


# ---- running gear ------------------------------------------------------------------
TOP, R, AX = 11, 8, 19                                           # rail head, wheel radius, axle height
RAIL = (18, 43)


def wheel(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if r > c + .1 else T("steel", .9) if r > c - 1.4 else T("char", -1.2) if r > c - 2.4 else T("char", .1) if r > 2.5 else T("steel", -.4))


def bogie(m, b, z, name, wb=28):
    for i, q in enumerate((z - wb // 2, z + wb // 2)):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, AX, q), (1, 0, 0), "travel", scale=-360))
        for x in RAIL:
            a.box((x, AX - R, q - R), (x + 3, AX + R, q + R), None, east=Paint(wheel), west=Paint(wheel), solid=False).facet = "lrtb"
        a.box((21, AX - 2, q - 2), (43, AX + 2, q + 2), fill("steel", -1.4), only=("up", "down", "north", "south"))
    for x0, x1 in ((11, 15), (49, 53)):
        b.box((x0, 18, z - wb // 2 - 6), (x1, 23, z + wb // 2 + 6), DK(.2))
        for q in (z - wb // 2, z + wb // 2):
            b.box((x0 - 2, 15, q - 4), (x1 + 2, 22, q + 4), fill("iron", .5))


# ---- the frame ---------------------------------------------------------------------
FB, FT, BELLY = 22, 34, 14
WB, WT, ROOF, PB = 54, 61, 77, 36


def girders(b, line, z0, z1, web=None):
    """Two plate girders: a recessed web cut to `line` (z, y along the bottom, front to back) between flanges."""
    for s in (0, 1):
        X = (lambda x: x) if s == 0 else (lambda x: 64 - x)
        lo = lambda a, c: (min(X(a), X(c)), max(X(a), X(c)))     # noqa: E731
        pts = [(X(6), FT, z0), *((X(6), y, z) for z, y in line), (X(6), FT, z1)]
        facet_any(b, pts, web or RED(-.3))
        x0, x1 = lo(4, 13)
        b.box((x0, FT - 2, z0), (x1, FT, z1), RED(.2))
        for (za, ya), (zc, yc) in zip(line, line[1:]):
            x0, x1 = lo(4, 9)
            if ya == yc:
                b.box((x0, ya, za), (x1, ya + 2, zc), RED(.1))
            else:
                p, q = ((x0 + x1) / 2, ya, za), ((x0 + x1) / 2, yc, zc)
                n = unit(_cross((1, 0, 0), sub(q, p)))
                n = n if n[1] < 0 else tuple(-k for k in n)
                rib(b, p, q, n, RED(.1), 5, 2, 0)


def facet_any(b, pts, paint):
    """A plate in a plane of constant x, any outline, facing outward."""
    x = pts[0][0]
    zs, ys = [p[2] for p in pts], [p[1] for p in pts]
    z0, z1, y0, y1 = min(zs), max(zs), min(ys), max(ys)
    d = "west" if x < 32 else "east"

    def cut(f):
        paint(f)
        for j in range(f.h):
            for i in range(f.w):
                z, y = (z0 + i + .5 if d == "west" else z1 - i - .5), y1 - j - .5
                on = False
                for (_, ya, za), (_, yb, zb) in zip(pts, pts[1:] + pts[:1]):
                    if (ya > y) != (yb > y) and z < za + (y - ya) * (zb - za) / (yb - ya):
                        on = not on
                if not on:
                    f.set(i, j, None)
    q = b.box((x if d == "west" else x - 1, y0, z0), (x + 1 if d == "west" else x, y1, z1), None, solid=False, **{d: Paint(cut)})
    q.facet = "lrtb"
    return q


def mirror(p): return (64 - p[0], p[1], p[2])


def pod(b):
    """The cab: flat flanks, a raked screen over a tucked chin, a back that falls at the frame's own angle."""
    A1, B1, D, C = (16, WT, -4), (4, WT, 8), (18, ROOF, 12), (7, ROOF, 23)
    A0, B0, D0, C0 = (16, WB, -4), (4, WB, 8), (20, PB, 12), (4, PB, 28)
    G, E1, E0 = (7, ROOF, 44), (4, WT, 60), (4, PB, 60)
    glass, red, chin = fill("glass", 0), RED(0), DK(-.4)
    b.box((14, PB + 1, 16), (50, ROOF - 3, 42), DK(-2), only=("north", "south", "east", "west"))
    M = mirror
    for m in (False, True):
        def F(pts, paint):
            facet(b, [M(p) for p in pts][::-1] if m else pts, paint)

        def K(p, q, n, paint, **k):
            if m:
                p, q, n = M(p), M(q), (-n[0], n[1], n[2])
            rib(b, p, q, n, paint, **k)
        F([A1, B1, C, D], glass)
        F([B1, E1, G, C], red)
        F([D0, C0, B0, A0], chin)
        F([C0, E0, E1, (4, WT, 8), B0], red)
        K(A1, D, (-.7, .5, -1), RED(.2)), K(B1, C, (-1, .4, -.6), RED(.2)), K(E1, G, (-1, .6, .6), RED(.3))
        K(D, C, (-1, 1, -1), RED(.4)), K(C, G, (-1, .8, 0), RED(.4))
        K(B0, C0, (-1, -.3, -.6), RED(.1))
        K(mid(A0, A1), mid(B0, B1), (-1, 0, -1), RED(.2), w=7, d=2, proud=1, side=RED(.3))
        K(mid(B0, B1), (4, (WB + WT) / 2, 60), (-1, 0, 0), RED(.2), w=7, d=2, proud=1, side=RED(.3))
    facet(b, [M(A1), A1, D, M(D)], glass)
    facet(b, [M(D0), D0, A0, M(A0)], chin)
    facet(b, [E1, M(E1), M(G), G], RED(.1))
    facet(b, [E0, M(E0), M(E1), E1], RED(-.2))
    b.box((15, WB, -5), (49, WT, -3), RED(.2))
    rib(b, D, M(D), (0, .8, -1), RED(.4)), rib(b, G, M(G), (0, 1, .5), RED(.4))
    facet(b, [D, C, G, M(G), M(C), M(D)], RED(.2))


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, pose={"work": .3}, overhang=True)
    b = m.part("body")
    bogie(m, b, 48, "axle_a"), bogie(m, b, 150, "axle_b")
    girders(b, [(26, FB), (72, FB), (80, BELLY), (120, BELLY), (128, FB), (196, FB)], 14, 196)
    b.box((9, 24, 14), (55, 30, 192), DK(-.6))
    b.box((9, 15, 80), (55, 24, 120), DK(0))
    b.box((4, FB, 191), (60, FT, 196), RED(.1))
    b.box((22, 23, 2), (42, 33, 16), DK(0))
    for z0, z1 in ((-12, 2), (196, 210)):
        b.box((29, 24, z0), (35, 30, z1), fill("iron", .3))
    b.box((27, 23, -14), (37, 32, -7), fill("iron", .5)), b.box((26, 22, 203), (38, 32, 210), fill("iron", .5))
    pod(b)
    # spine and tail
    b.box((26, WB, 56), (38, WT, 178), RED(.2))
    rib(b, (32, WT, 178), (32, 45, 194), (0, 1, 1), RED(.3), 12, 7, 0)
    b.box((26, FT, 187), (38, 45, 194), RED(.2))
    # engine
    b.box((22, 30, 70), (42, 46, 114), fill("iron", 0))
    for s in (-1, 1):
        e = (s * math.sin(math.radians(40)), math.cos(math.radians(40)), 0)
        t = (0, 0, s)
        n = _cross(t, e)
        place(b, tuple((32, 34, 92)[k] + e[k] * 12 for k in range(3)), t, e, 44, 16, 14, out=fill("iron", .4), back=fill("iron", .4), left=fill("iron", .4), right=fill("iron", .4), top=fill("iron", .5))
        for k in range(6):
            c = (32, 34, 74 + 7.2 * k)
            place(b, tuple(c[i] + e[i] * 22 for i in range(3)), t, e, 6, 4, 12, out=fill("alu", .6), back=fill("alu", .6), left=fill("alu", .6), right=fill("alu", .6), top=fill("alu", 1))
        x = 32 + s * 15
        hcyl(b, "z", (46, x), 7, 118, 141, lambda a: ("galv", 0), (fill("galv", 0), fill("galv", 0)), n=8)
    b.box((18, 30, 118), (46, 40, 140), DK(.3))
    # cooling drum
    hcyl(b, "x", (42, 161), 17, 3, 61, lambda a: ("graphite", .5), (fill("graphite", 1), fill("graphite", 1)), n=8)
    return m


def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    Z0, Z1 = -4, 164
    bogie(m, b, 26, "axle_a"), bogie(m, b, 134, "axle_b")
    girders(b, [(Z0, FB), (50, FB), (58, BELLY), (102, BELLY), (110, FB), (Z1, FB)], Z0, Z1)
    b.box((9, 24, 0), (55, 33, 160), DK(-.6))
    for z0, z1 in ((-18, Z0), (Z1, 178)):
        b.box((29, 24, z0), (35, 30, z1), fill("iron", .3))
    c = 16
    for s in (0, 1):
        X = (lambda x: x) if s == 0 else (lambda x: 64 - x)
        pts = [(X(8), 34, Z0), (X(8), 34, Z1), (X(8), WT - c, Z1), (X(8), WT, Z1 - c), (X(8), WT, Z0 + c), (X(8), WT - c, Z0)]
        facet_any(b, pts, RED(-.3))
        xm = X(8)
        x0, x1 = min(X(4), X(12)), max(X(4), X(12))
        b.box((x0, WB, Z0 + c), (x1, WT, Z1 - c), RED(.2))
        for za, zb, n in ((Z0 + c, Z0, (0, 1, -1)), (Z1 - c, Z1, (0, 1, 1))):
            rib(b, (xm, WT, za), (xm, WT - c, zb), n, RED(.3), 8, 7, 0)
        b.box((x0, FT, Z0), (x1, WT - c, Z0 + 7), RED(.1)), b.box((x0, FT, Z1 - 7), (x1, WT - c, Z1), RED(.1))
        for z in range(18, 144, 18):
            x2, x3 = min(X(5), X(8)), max(X(5), X(8))
            b.box((x2, FT, z), (x3, WB, z + 4), RED(0))
    for z, d in ((Z0, 1), (Z1, -1)):
        b.box((12, FT, min(z, z + d * 5)), (52, WT - c, max(z, z + d * 5)), RED(-.2))
        rib(b, (32, WT, z + d * c), (32, WT - c, z), (0, 1, -d), RED(.1), 40, 5, 0)
    b.box((9, 46, 8), (55, 50, 152), fill("rust", -1))
    return m


def models():
    return [loco(), wagon()]
