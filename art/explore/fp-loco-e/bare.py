"""A freight engine with no body: a cab pod leading a spine. One band of red plate starts as the belt
round the cab, runs back as the spine, folds down at the tail and returns as the frame; the engine,
silencers and cooling drum hang inside it in the open. The wagon is the same loop, ribbed, with a load in it.
Ancestor: the power unit of a rail-grinding train. The locomotive faces north."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint, at
from painters import T, add, bolts, box, door, fill, grate, h01, hseam, light, louvre, noise, recess, ribs, run, shade, slots, smudge, text, vseam
from shapes import _cross, _dot, _fill, hcyl, round_cap

painters.PAINT.add("railred")                                    # it chips and weathers like the other paints
RED = lambda d=0: fill("railred", d)                             # noqa: E731
DK = lambda d=0: fill("char", d)                                 # noqa: E731

# heights: rail head 11; frame 22 to 34, 14 at the fuel belly; spine, cab belt and wagon rim 54 to 61; cab roof 77
AX, R, RAIL = 19, 8, (18, 43)
FB, FT, BELLY, WB, WT, PB, ROOF = 22, 34, 14, 54, 61, 36, 77


# ---- planes and bars at any angle --------------------------------------------------
def unit(v):
    l = math.sqrt(_dot(v, v))
    return tuple(k / l for k in v)


def sub(a, b):
    return tuple(p - q for p, q in zip(a, b))


def mid(*p):
    return tuple(sum(k) / len(p) for k in zip(*p))


def M(p):
    return 64 - p[0], p[1], p[2]


def place(b, C, t, u, w, h, d, clean=False, **faces):
    """A box w along t, h along u, d along t x u, its middle at C. It sits on the grid, and one turn
    about one axis brings it home. Faces, seen from outside: out, back, right, left, top, foot."""
    n = _cross(t, u)
    A = [[t[k], u[k], n[k]] for k in range(3)]
    ang = math.acos(max(-1, min(1, (A[0][0] + A[1][1] + A[2][2] - 1) / 2)))
    if ang < 1e-3:
        ax = (0, 1, 0)
    elif ang > math.pi - 1e-3:
        q = [math.sqrt(max(0, (A[k][k] + 1) / 2)) for k in range(3)]
        m = q.index(max(q))
        ax = tuple(q[k] if k == m else (A[m][k] + A[k][m]) / 4 / q[m] for k in range(3))
    else:
        s = 2 * math.sin(ang)
        ax = (A[2][1] - A[1][2]) / s, (A[0][2] - A[2][0]) / s, (A[1][0] - A[0][1]) / s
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
    x.facet, x.plain, x.clean = "lrtb", True, clean
    return x


def facet(b, pts, paint, clean=True):
    """A flat plate cut to a convex outline. `pts` run anticlockwise seen from outside."""
    n = unit(_cross(sub(pts[1], pts[0]), sub(pts[2], pts[0])))
    t = (1, 0, 0) if abs(n[1]) > .999 else unit(_cross((0, 1, 0), n))
    u = _cross(n, t)
    uv = [(_dot(sub(p, pts[0]), t), _dot(sub(p, pts[0]), u)) for p in pts]
    a0, a1, c0, c1 = min(p[0] for p in uv), max(p[0] for p in uv), min(p[1] for p in uv), max(p[1] for p in uv)
    w, h = max(1, math.ceil(a1 - a0 - .1)), max(1, math.ceil(c1 - c0 - .1))
    ma, mc = (a0 + a1) / 2, (c0 + c1) / 2
    C = tuple(pts[0][k] + t[k] * ma + u[k] * mc - n[k] * .5 for k in range(3))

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
    return place(b, C, t, u, w, h, 1, clean, out=Paint(cut))


def rib(b, p, q, n, paint, w=2, d=2, proud=1, side=None, ends=None, clean=True, back=None):
    """A bar laid along the line p to q, its face `proud` of it along n. It covers the cut edges of plates."""
    u = unit(sub(q, p))
    n = unit(sub(n, tuple(_dot(n, u) * k for k in u)))
    t = _cross(u, n)
    c = mid(p, q)
    C = tuple(c[k] + n[k] * (proud - d / 2) for k in range(3))
    s = side or paint
    return place(b, C, t, u, w, max(1, round(math.dist(p, q))), d, clean, out=paint, right=s, left=s, top=ends, foot=ends, back=back)


def plate_x(b, x, pts, paint, out):
    """An upright plate at x, facing "west" or "east", cut to any outline of (z, y)."""
    zs, ys = [p[0] for p in pts], [p[1] for p in pts]
    z0, z1, y0, y1 = min(zs), max(zs), min(ys), max(ys)

    def cut(f):
        paint(f)
        for j in range(f.h):
            for i in range(f.w):
                z, y, on = (z0 + i + .5 if out == "west" else z1 - i - .5), y1 - j - .5, False
                for (za, ya), (zb, yb) in zip(pts, pts[1:] + pts[:1]):
                    if (ya > y) != (yb > y) and z < za + (y - ya) * (zb - za) / (yb - ya):
                        on = not on
                if not on:
                    f.set(i, j, None)
    q = b.box((x if out == "west" else x - 1, y0, z0), (x + 1 if out == "west" else x, y1, z1), None, solid=False, **{out: Paint(cut)})
    q.facet = "lrtb"
    return q


# ---- running gear ------------------------------------------------------------------
def wheel(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if r > c + .1 else T("steel", .8) if r > c - 1.4 else T("char", -1.3) if r > c - 2.4 else T("char", .2) if r > 2.5 else T("steel", -.6))


def bogie(m, b, z, name, wb=28):
    """Inside-hung discs under a straight equaliser, an axle box over each and one spring nest between."""
    for i, q in enumerate((z - wb // 2, z + wb // 2)):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, AX, q), (1, 0, 0), "travel", scale=-360))
        for x in RAIL:
            a.box((x, AX - R, q - R), (x + 3, AX + R, q + R), None, east=Paint(wheel), west=Paint(wheel), solid=False).facet = "lrtb"
        a.box((21, AX - 2, q - 2), (43, AX + 2, q + 2), fill("steel", -1.4), only=("north", "south"))
    for x0, x1, d in ((11, 15, "west"), (49, 53, "east")):
        b.box((x0, 18, z - wb // 2 - 6), (x1, 23, z + wb // 2 + 6), DK(.3), only=(d, "north", "south", "down"), **{d: DK(.3) + bolts(y=2, pitch=6)})
        for q in (z - wb // 2, z + wb // 2):
            b.box((x0 - 2, 14, q - 4), (x1 + 2, 22, q + 4), fill("iron", .7), only=(d, "north", "south"), **{d: fill("iron", .8) + box(2, 2, 4, 4, "steel", .2) + shade(0, 0, 8, 1, .8)})
        b.box((x0 - 1, 13, z - 5), (x1 + 1, 21, z + 5), DK(.2), only=(d, "north", "south"), **{d: fill("steel", -1) + slots((.9, -1.5))})


# ---- the frame ---------------------------------------------------------------------
def girders(b, line, z0, z1, web, gap=None):
    """Two plate girders: a set-back web cut to `line` (z, y along the bottom, front to back) between flanges.
    `gap` is where the cooling drum passes through the top one."""
    lit = RED(.2) + shade(0, 0, 999, 1, .6)
    for out, x, f0, f1, e0, e1 in (("west", 6, 4, 13, 4, 9), ("east", 58, 51, 60, 55, 60)):
        plate_x(b, x, [(z0, FT), *((z, y + 1) for z, y in line), (z1, FT)], web[out], out)
        for za, zb in ((z0, gap[0]), (gap[1], z1)) if gap else ((z0, z1),):
            b.box((f0, FT - 2, za), (f1, FT, zb), lit, only=(out, "up", "north", "south"), up=RED(.1) + bolts(x=1 if out == "west" else -2, pitch=8))
        for (za, ya), (zc, yc) in zip(line, line[1:]):
            if ya == yc:
                b.box((e0, ya, za), (e1, ya + 2, zc), lit, only=(out, "up", "down"))
            else:
                p, q = (6.5 if e0 < 9 else 57.5, ya, za), (6.5 if e0 < 9 else 57.5, yc, zc)
                rib(b, p, q, (0, -1, -.9 if yc < ya else .9), RED(-.2), 5, 2, 0, side=RED(.3), clean=False, back=RED(-.3))


def web_paint(z0, z1, marks):
    """The girder's web, lit from above: stiffeners, and marks as (z, y down from the top, width, paint)."""
    def side(out):
        def fn(f):
            RED(-.35)(f)
            shade(0, 2, 999, 2, -.9)(f)
            for z, y, w, paint in marks:
                x = z - z0 if out == "west" else z1 - z - w
                paint(x, y)(f)
        return Paint(fn)
    return {"west": side("west"), "east": side("east")}


def stiff(x, y):
    return box(x, y, 2, 30, "railred", .3) + shade(x + 2, y, 1, 30, -1.1)


def word(s, m="stencil", d=-.2):
    return lambda x, y: text(s, x, y, m, d)


def eye_plate(x, y):
    """A lifting hole in its doubler."""
    return box(x, y, 7, 5, "railred", .9) + shade(x, y + 5, 7, 1, -.8) + box(x + 2, y + 1, 3, 3, "ink", 0) + box(x + 3, y + 3, 1, 1, "steel", .8)


# ---- the cab -----------------------------------------------------------------------
def glazing(*bars, low=2, wiper=()):
    """Dark glass holding a pale sky at its head and one clean reflection."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                r = x + y * .8 + 3
                k = 1 + (y < f.h * .55) + (y < f.h * .25)
                f.set(x, y, ("glass", k + (1 if 9 < r % 34 < 15 or 17 < r % 34 < 19 else 0)))
        for x in bars:
            f.rect(x, 0, 2, f.h, T("rubber", .6))
        f.rect(0, f.h - low, f.w, low, T("rubber", 0))
        for x, y0 in wiper:
            for j in range(y0, f.h):
                f.set(x + (f.h - j) // 5, j, T("ink", 1))
    return Paint(fn)


CAB = 54                                                        # back wall of the cab


def pod(b):
    """Flat flanks, a raked screen over a tucked chin, a back that falls at the frame's own angle."""
    A1, B1, D, C = (16, WT, -4), (4, WT, 8), (18, ROOF, 12), (7, ROOF, 23)
    A0, B0, D0, C0 = (16, WB, -4), (4, WB, 8), (20, PB, 12), (4, PB, 28)
    G, E1, E0 = (7, ROOF, CAB - 16), (4, WT, CAB), (4, PB, CAB)
    b.box((18, PB, 18), (46, ROOF - 3, CAB - 18), DK(-2), only=("north", "east", "west"))
    for lo, hi in (((6, WB, 9), (58, WT, 20)), ((17, WB, -3), (47, WT, 9))):
        b.box(lo, hi, RED(-.4), only=("north", "east", "west"), solid=False)
    b.box((18, FT - 2, 14), (46, PB + 2, 27), DK(-1.6), only=("north", "east", "west"))
    chin = fill("graphite", .8) + shade(0, 0, 99, 1, -1)

    def upper(west):                                            # z 8 to 54, leaning in
        X = lambda z, w: z - 8 if west else 46 - (z - 8) - w     # noqa: E731
        g = at(X(8, 20), 3, 20, 13, glazing(low=1))
        return RED(.1) + g + shade(X(28, 1), 2, 1, 15, -1.6) + shade(X(31, 13), 2, 13, 1, -1.7) + shade(X(31, 1), 2, 1, 15, -1.6) + shade(X(43, 1), 2, 1, 15, -1.6) + at(X(33, 9), 4, 9, 10, glazing(low=0))

    def lower(west):                                            # z 8 to 54, y 61 down to 36
        X = lambda z, w: z - 8 if west else 46 - (z - 8) - w     # noqa: E731
        d = shade(X(31, 1), 0, 1, 23, -1.6) + shade(X(43, 1), 0, 1, 23, -1.6) + shade(X(31, 13), 23, 13, 1, -1.7) + shade(X(31, 13), 24, 13, 1, .5) + box(X(41 if west else 32, 2), 5, 2, 4, "char", -1) + box(X(41 if west else 32, 2), 5, 2, 1, "steel", .8)
        return RED(0) + d + shade(0, 18, 46, 7, -.3) + run(X(47, 1), 17, 6, "dirt", -.4)
    for m in (False, True):
        def F(pts, paint, clean=True):
            facet(b, [M(p) for p in pts][::-1] if m else pts, paint, clean)

        def K(p, q, n, paint, **k):
            if m:
                p, q, n = M(p), M(q), (-n[0], n[1], n[2])
            rib(b, p, q, n, paint, **k)
        F([A1, B1, C, D], glazing(low=1))
        F([B1, E1, G, C], upper(not m))
        F([D0, C0, B0, A0], chin)
        F([C0, E0, E1, B1, B0], lower(not m))
        K(A1, D, (-.7, .5, -1), RED(.2)), K(B1, C, (-1, .4, -.6), RED(.2)), K(E1, G, (-1, .6, .6), RED(.4))
        K(D, C, (-1, 1, -1), RED(.5)), K(C, G, (-1, .8, 0), RED(.5))
        K(B0, C0, (-1, -.3, -.6), RED(.1)), K(A0, D0, (-.6, -.6, -1), fill("graphite", 1.2))
        belt = RED(.3) + shade(0, 0, 99, 1, .7) + shade(0, 6, 99, 1, -.8)     # laid across: its length runs up the bar
        bv = RED(.3) + shade(0, 0, 1, 99, .5 if m else -.8) + shade(6, 0, 1, 99, -.8 if m else .5)
        h = (WB + WT) / 2
        K((16, h, -4), (4, h, 8), (-1, 0, -1), bv, w=7, side=RED(.6))
        x0, x1, d = (3, 5, "west") if not m else (59, 61, "east")
        for z0, z1 in ((7, 30), (45, CAB + 1)):
            b.box((x0, WB, z0), (x1, WT, z1), belt, only=(d, "up", "down", "south" if z1 > 40 else "south")).clean = True
        for z in (29, 45):                                       # grab rails, sill to screen height
            b.box((x0 - 1 if not m else x1, PB + 4, z), (x0 if not m else x1 + 1, WT + 8, z + 1), fill("galv", -.1), only=(d, "north", "south"), solid=False)
    front = glazing(15, wiper=((9, 7), (24, 7)))
    facet(b, [M(A1), A1, D, M(D)], front)
    facet(b, [M(D0), D0, A0, M(A0)], chin + louvre(None, 6, 18, 9) + box(None, 18, 14, 1, "steel", -1))
    back = RED(.1) + at(5, 6, 13, 11, glazing(low=1)) + at(-5, 6, 13, 11, glazing(low=1)) + bolts(y=2, pitch=8)
    facet(b, [E1, M(E1), M(G), G], back)
    b.box((4, PB, CAB - 1), (60, WT, CAB), None, south=RED(-.2) + vseam(17, 37) + louvre(4, 8, 9, 12) + louvre(-4, 8, 9, 12) + shade(0, 18, 60, 9, -.4), solid=False).facet = "lrtb"
    lampbox = lambda x: box(x, 1, 9, 5, "ink", 0) + light(x + 1, 2, 3, 3, "sodium", 2) + light(x + 5, 2, 3, 3, "sodium", 1)      # noqa: E731
    b.box((14, WB, -5), (50, WT, -3), RED(.3), only=("north", "up", "down"), north=RED(.3) + shade(0, 0, 99, 1, .7) + shade(0, 6, 99, 1, -.8) + lampbox(2) + lampbox(25) + text("07", 15, 1, "stencil", 0)).clean = True
    rib(b, D, M(D), (0, .8, -1), RED(.5)), rib(b, G, M(G), (0, 1, .5), RED(.5))
    roof = RED(.2) + hseam(20) + eye_plate(3, 14) + eye_plate(-10, 14)
    facet(b, [D, C, G, M(G), M(C), M(D)], roof)
    b.box((23, ROOF, 24), (41, ROOF + 3, 34), DK(.4), up=DK(.5) + louvre(2, 2, 14, 6))
    # four rubber blocks and a dark subframe between pod and frame
    b.box((9, FT - 1, 26), (55, PB + 1, CAB - 2), DK(-1.2), side=DK(-1.2) + box(2, 0, 6, 4, "rubber", 1.4) + box(-3, 0, 6, 4, "rubber", 1.4), only=("east", "west", "north", "south"))


# ---- what the frame carries --------------------------------------------------------
def engine(b, z0):
    """A twelve-cylinder vee; the spine lies in the vee."""
    n, pitch = 6, 8
    L = n * pitch
    z1, zc = z0 + L, z0 + L / 2
    crank = fill("iron", .1) + shade(0, 0, 99, 2, -1)
    for k in range(n):
        crank = crank + box(1 + 8 * k, 5, 6, 6, "iron", .7) + shade(1 + 8 * k, 5, 6, 1, .6) + shade(1 + 8 * k, 11, 6, 1, -1.2)
    b.box((21, 30, z0), (43, 47, z1), fill("iron", 0), east=crank, west=crank, up=fill("oil", .3))
    for s in (-1, 1):
        a = math.radians(40)
        e, t = (s * math.sin(a), math.cos(a), 0), (0, 0, s)
        low = _cross(t, e)                                       # outward and down
        at_ = lambda r, k=0, z=zc: (32 + e[0] * r + low[0] * k, 34 + e[1] * r + low[1] * k, z)     # noqa: E731
        hd = fill("iron", .5) + Paint(lambda f: [add(f, x, y, -1.5 if x % pitch == 0 else 0) for x in range(f.w) for y in range(f.h)] and None) + bolts(y=2, pitch=4, start=2)
        place(b, at_(13), t, e, L, 14, 14, out=hd, back=hd, left=fill("iron", .3), right=fill("iron", .3))
        lid = fill("alu", .2) + shade(0, 0, 12, 1, .5) + shade(0, 3, 12, 1, -.9)
        for k in range(n):
            place(b, at_(22, 0, z0 + pitch * (k + .5)), t, e, 6, 4, 12, True, out=lid, back=lid, left=lid, right=lid,
                  top=fill("alu", .2) + shade(0, 0, 6, 1, .6) + shade(0, 11, 6, 1, -1) + shade(1, 2, 1, 1, -1.4) + shade(4, 2, 1, 1, -1.4) + shade(1, 8, 1, 1, -1.4) + shade(4, 8, 1, 1, -1.4) + shade(2, 4, 2, 3, .7))
        man = fill("rust", .2) + Paint(lambda f: [add(f, x, y, (-1.3 if x % pitch in (0, 1) else .3)) for x in range(f.w) for y in range(f.h)] and None) + shade(0, 0, 99, 1, .7)
        place(b, at_(15, 9.5, zc + 3), t, e, L + 6, 4, 5, out=man, top=fill("rust", .5), left=fill("rust", 0), right=fill("rust", 0))


def silencers(b, z0, z1):
    first = len(b.boxes)
    for x in (17, 47):
        band = lambda a, L=z1 - z0: ("char", .4) if a in (4, 5, L - 6, L - 5) else ("steel", -.8 + .4 * noise(a, x, 5, 3)) if a > 4 else ("rust", 0)      # noqa: E731
        end = fill("steel", -.9) + smudge(7, 7, 7, 7, -1.2)
        hcyl(b, "z", (46, x), 7, z0, z1, band, (end, end), n=8)
        b.box((x - 3, 50, z1 - 9), (x + 3, WT + 1, z1 - 4), fill("rust", -.4) + shade(0, 0, 9, 2, -1), only=("north", "south", "east", "west", "up"), up=fill("oil", -1.4) + painters.frame("rust", .3, 1))
    for q in b.boxes[first:]:
        q.clean = True
    cab = DK(.5) + door(2, 1, 9, 8) + door(12, 1, 9, 8, False) + box(14, 3, 3, 3, "stencil", 0) + box(15, 4, 1, 1, "ink", 0)
    b.box((16, 30, z0 + 1), (48, 41, z1 - 1), DK(.4), east=cab, west=cab, up=DK(-.6))


def drum(m, b, z, y=42, r=17):
    """The cooling drum: radiator cores round an octagon, a fan drawing through each end. It passes clean
    through the frame, and its ends stand proud of it."""
    L = 58
    def core(f):                                                 # fins between two flanges
        for i in range(f.w):
            e = min(i, f.w - 1 - i)
            f.rect(i, 0, 1, f.h, T("char", .9) if e < 3 else T("char", -.2) if e == 3 else T("graphite", 1.5 if i % 3 == 0 else -.6))
    _fill(b, (3, y - r, z - r), (61, y + r, z + r), "x")
    for k in range(8):                                           # each plate laps the next, so no light shows at the joints
        e = (0, math.cos(math.pi * k / 4), math.sin(math.pi * k / 4))
        u = _cross(e, (1, 0, 0))
        place(b, (32, y + e[1] * (r - .5), z + e[2] * (r - .5)), (1, 0, 0), u, L, 15, 1, True, out=Paint(core))
        for x in (5, 59):                                        # the inside of the casing, seen past the blades
            place(b, (x, y + e[1] * (r - 1.5), z + e[2] * (r - 1.5)), (1, 0, 0), u, 4, 15, 1, back=DK(-2.4)).raw = True

    def casing(f):
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                q = math.hypot(i + .5 - c, j + .5 - c)
                if q < 13.6:
                    f.set(i, j, None)
                else:
                    f.set(i, j, T("char", 1.5 if q < 14.7 and j > c else -1.4 if q < 14.7 else .8))
        for k in range(8):
            t = math.pi * (k + .5) / 4
            f.set(int(c + 16.3 * math.cos(t)), int(c + 16.3 * math.sin(t)), T("steel", .9))

    def blades(f, n=5):
        """Five broad swept blades and a cast hub over the dark inside of the casing."""
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                dx, dy = i + .5 - c, j + .5 - c
                q = math.hypot(dx, dy)
                k = ((math.atan2(dy, dx) / math.tau + q * .012) * n + .1) % 1
                f.set(i, j, None if q > 13.9 else T("char", 1.5 if dy < -.6 else .8) if q < 3.7 else T("ink", 0) if k > .55 else T("steel", 0 if k < .3 else -1.2))
    hole = round_cap(fill("ink", 0), r, 8)
    for d, x0, s in (("west", 3, 1), ("east", 60, -1)):
        def disc(part, at_, k, paint):
            q = part.box((at_, y - k, z - k), (at_ + 1, y + k, z + k), None, solid=False, **{d: paint})
            q.facet, q.clean, q.plain = "lrtb", True, True
        disc(b, x0, r, round_cap(Paint(casing), r + .2, 8))
        disc(m.part("fan_" + d, anim=anim("spin", (32, y, z), (1, 0, 0), "work", scale=400 * s)), x0 + s, 14, Paint(blades))
        disc(b, x0 + 2 * s, r, hole)


def coupler(b, z0, z1):
    """Draft gear and a cast knuckle; z0 at the frame, z1 half way to the next vehicle."""
    s = 1 if z1 > z0 else -1
    lo, hi = min(z0, z1 - 6 * s), max(z0, z1 - 6 * s)
    b.box((29, 24, lo), (35, 30, hi), fill("iron", .2), only=("up", "down", "east", "west"))
    lo, hi = min(z1 - 6 * s, z1), max(z1 - 6 * s, z1)
    k = fill("iron", 0) + shade(0, 0, 9, 1, .7) + box(3, 2, 2, 6, "oil", 0)
    b.box((28, 23, lo), (36, 32, hi), fill("iron", -.2), north=k, south=k, up=fill("iron", .2) + box(3, 2, 2, 2, "steel", 0))


# ---- the two vehicles --------------------------------------------------------------
def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, pose={"work": .3}, overhang=True)
    b = m.part("body")
    bogie(m, b, 48, "axle_a"), bogie(m, b, 150, "axle_b")
    N, S = 28, 196
    fuel = lambda x, y: box(x, y, 7, 6, "char", .2) + box(x + 2, y + 1, 3, 3, "steel", .4) + run(x + 3, y + 6, 6, "oil")      # noqa: E731
    marks = [(z, 2, 2, stiff) for z in (70, 128)] + [(84, 11, 24, word("DIESEL")), (111, 10, 7, fuel), (181, 4, 8, word("07")), (131, 4, 12, word("62T")), (31, 3, 12, lambda x, y: recess(x, y, 12, 6, "ink", 0) + box(x, y + 5, 12, 1, "steel", -.2))]
    girders(b, [(N, FB), (72, FB), (80, BELLY), (120, BELLY), (128, FB), (S, FB)], N, S, web_paint(N, S, marks), (147, 175))
    b.box((9, 25, 24), (55, 30, 192), DK(-.8), up=DK(-.2) + grate(), only=("up", "south"))
    nose = RED(0) + shade(0, 0, 99, 1, .8) + shade(0, 1, 99, 1, .3) + shade(0, 2, 99, 2, -.8) + shade(0, 11, 99, 1, .5)
    for w in (1, -1):
        k = 32 - w * 20
        place(b, (k + w * 1.4, 28, 20 + 1.4), unit((-1, 0, w)), (0, 1, 0), 23, 12, 4, out=nose + bolts(y=5, pitch=7), top=RED(.2), foot=RED(-.8), clean=True)
    b.box((20, FB, 12), (44, FT, 17), RED(-.8), north=nose + box(None, 1, 18, 10, "char", -.8), up=RED(.2))
    b.box((9, 15, 80), (55, 25, 120), DK(.1), only=("north", "south"))
    b.box((4, FB, 191), (60, FT, S), RED(.1), south=RED(.1) + shade(0, 0, 99, 1, .7) + bolts(y=2, pitch=7) + light(4, 5, 4, 3, "red", 0) + light(-5, 5, 4, 3, "red", 0) + box(20, 0, 16, 12, "char", -.6))
    # draft gear and a rail plough tucked back under the chin
    b.box((24, 23, 4), (40, 32, 13), DK(.1), up=DK(.4) + bolts(x=2, pitch=4) + bolts(x=-3, pitch=4))
    blade = DK(.4) + shade(0, 0, 60, 1, .8) + bolts(y=3, pitch=9, start=6) + box(0, -1, 60, 1, "steel", .6) + box(0, -2, 60, 1, "steel", -.4)
    u = unit((0, -10, 5))
    place(b, (32, 17, 15.5), (1, 0, 0), tuple(-k for k in u), 34, 10, 2, out=DK(-1), back=blade, left=DK(0), right=DK(0), top=DK(.6))
    b.box((17, 14, 18), (47, 22, 24), DK(-.8), only=("east", "west", "down"))
    step = Paint(lambda f: [f.set(i, j, T("galv", -.2) if j == f.h - 1 or i in (0, f.w - 1) else None) for i in range(f.w) for j in range(f.h)] and None)
    for x, d in ((4, "west"), (59, "east")):                     # a stirrup under the cab door
        b.box((x, 15, 31), (x + 1, FB, 44), None, solid=False, **{d: step}).facet = "lrtb"
    pod(b)
    coupler(b, 4, -14), coupler(b, S, 210)
    # the spine, bolted up from two lengths, and its fold down to the headstock
    sp = RED(.1) + shade(0, 0, 999, 1, .7) + shade(0, 6, 999, 1, -.8) + bolts(y=3, x=None, pitch=999, start=4)
    def side(out):                                               # z 54 to 178
        X = lambda z, w: z - CAB if out == "west" else 178 - z - w      # noqa: E731
        return sp + eye_plate(X(66, 7), 1) + eye_plate(X(106, 7), 1)
    b.box((26, WB, CAB), (38, WT, 178), RED(.1), up=RED(.2) + bolts(x=1, pitch=8, start=6) + bolts(x=-2, pitch=8, start=6), west=side("west"), east=side("east"), down=RED(-.6))
    for z in (CAB, 116):
        b.box((24, WB - 1, z), (40, WT + 1, z + 4), RED(.4), up=RED(.4) + bolts(y=1, pitch=4), side=RED(.3) + bolts(x=1, pitch=3))
    rib(b, (32, WT, 178), (32, 45, 194), (0, 1, 1), RED(.2) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5), 12, 7, 0, side=RED(.1), clean=False, back=RED(-.6))
    b.box((26, FT, 187), (38, 45, 194), RED(.1), south=RED(.1) + bolts(y=8, pitch=4))
    engine(b, 64)
    silencers(b, 118, 141)
    drum(m, b, 161)
    return m


def ore(seed=0):
    """Broken ore: lumps two to four across, each lit on top and dark beneath, a few of them rusty."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                best = None
                for cy in range(y // 4 - 1, y // 4 + 2):
                    for cx in range(x // 4 - 1, x // 4 + 2):
                        px, py = 4 * cx + 3.5 * h01(cx, cy, seed), 4 * cy + 3.5 * h01(cx, cy, seed + 1)
                        q = math.hypot(x - px, y - py)
                        if best is None or q < best[0]:
                            best = q, cx, cy, y - py
                q, cx, cy, dy = best
                k = 1.5 * (h01(cx, cy, seed + 2) - .5) + (.7 if dy < -.6 else -.6 if dy > 1 else 0) - (1.1 if q > 2.6 else 0)
                f.set(x, y, T("rust" if h01(cx, cy, seed + 3) > .86 else "stone", k - .5))
    return Paint(fn)


def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    Z0, Z1, c = -4, 164, 16
    bogie(m, b, 26, "axle_a"), bogie(m, b, 134, "axle_b")
    marks = [(z, 2, 2, stiff) for z in (8, 48, 110, 150)] + [(62, 11, 12, word("40T")), (84, 11, 12, word("W12"))]
    girders(b, [(Z0, FB), (50, FB), (58, BELLY), (102, BELLY), (110, FB), (Z1, FB)], Z0, Z1, web_paint(Z0, Z1, marks))
    b.box((9, 24, 0), (55, 33, 160), DK(-.6), only=("north", "south", "down"))
    b.box((9, 15, 58), (55, 25, 102), DK(.1), only=("north", "south"))
    coupler(b, Z0, -18), coupler(b, Z1, 178)
    inside = lambda n: fill("rust", -.7) + ribs(18, 2, .4, start=12) + shade(0, 12, 200, 20, -.6)      # noqa: E731
    outline = [(Z0 + 1, 33), (Z1 - 1, 33), (Z1 - 1, WT - c - 3), (Z1 - c, WT - 4), (Z0 + c, WT - 4), (Z0 + 1, WT - c - 3)]
    rim, lit = RED(.2), RED(.2) + shade(0, 0, 999, 1, .7) + shade(0, 6, 999, 1, -.9)
    for out, inn, x, r0, r1, p0, p1 in (("west", "east", 8, 4, 12, 5, 8), ("east", "west", 56, 52, 60, 56, 59)):
        panel = RED(-.4) + shade(0, 7, 999, 2, -1) + run(60, 9, 9) + run(101, 9, 12) + run(31, 9, 8) + smudge(80, 27, 90, 8, -.5)
        plate_x(b, x, outline, panel, out), plate_x(b, 11 if out == "west" else 53, outline, inside(0), inn)
        b.box((r0, WB, Z0 + c), (r1, WT, Z1 - c), lit, up=RED(.3) + bolts(x=2, pitch=9) + bolts(x=-3, pitch=9), only=("up", "east", "west", "down"))
        for za, zb, n in ((Z0 + c, Z0, -1), (Z1 - c, Z1, 1)):
            rib(b, ((r0 + r1) / 2, WT, za), ((r0 + r1) / 2, WT - c, zb), (0, 1, n), RED(.2), 8, 7, 0, side=RED(.1), back=RED(-.6))
            b.box((r0, FT, min(zb, zb - n * 7)), (r1, WT - c, max(zb, zb - n * 7)), RED(.1), only=(out, inn, "north", "south"))
        for z in range(14, 144, 18):
            b.box((p0, FT, z), (p1, WB, z + 4), RED(.1), only=(out, "north", "south"))
    for z, s in ((Z0, 1), (Z1, -1)):
        d, i = ("north", "south") if s > 0 else ("south", "north")
        end = RED(0) + bolts(y=2, pitch=8) + ribs(10, 2, .5, start=9)
        b.box((12, FT, min(z, z + s * 4)), (52, WT - c, max(z, z + s * 4)), None, **{d: end, i: inside(0)})
        hs = RED(.1) + shade(0, 0, 99, 1, .7) + bolts(y=2, pitch=7) + box(18, 0, 20, 12, "char", -.6)
        b.box((4, FB, min(z, z + s * 4)), (60, FT, max(z, z + s * 4)), hs, only=(d, i, "up", "down", "east", "west"), up=RED(.1), east=RED(.1), west=RED(.1), **{i: RED(-.8)})
        b.box((12, WB, min(z + s * c, z + s * (c + 6))), (52, WT, max(z + s * c, z + s * (c + 6))), RED(.1), only=("up", i, "down"), up=RED(.3) + bolts(y=2, pitch=9, start=4))
        rib(b, (32, WT, z + s * c), (32, WT - c, z), (0, 1, -s), RED(.1) + ribs(10, 2, .5, start=9), 40, 4, 0)
        rib(b, (32, WT - 5, z + s * (c + 3)), (32, WT - c - 3, z + s * 3), (0, -1, s), fill("rust", -.8), 40, 1, 1, clean=False)
    b.box((12, FT, Z0 + 4), (52, FT + 1, Z1 - 4), None, up=fill("rust", -.9) + hseam(40, 80, 120) + smudge(20, 84, 40, 90, -.8))
    step = Paint(lambda f: [f.set(i, j, T("galv", -.2) if j == f.h - 1 or i in (0, f.w - 1) else None) for i in range(f.w) for j in range(f.h)] and None)
    for x, d, z in ((4, "west", 148), (59, "east", 0)):          # a stirrup and a hand hold on opposite corners
        b.box((x, 15, z), (x + 1, FB, z + 12), None, solid=False, **{d: step}).facet = "lrtb"
        b.box((x - 1 if x < 9 else x + 1, 38, z + 5), (x if x < 9 else x + 2, 47, z + 6), fill("galv", -.1), only=(d, "north", "south"), solid=False)
    load = m.part("load")
    for k, (z0, z1) in enumerate(((14, 80), (80, 146))):
        heap(load, 12, z0, 52, z1, 47, 14, k)
    return m


def heap(b, x0, z0, x1, z1, y, rise, seed):
    """One loader-tip of ore: four slopes and a crown."""
    ix, iz = 13, 18
    T_ = [(x0 + ix, y + rise, z0 + iz), (x0 + ix, y + rise, z1 - iz), (x1 - ix, y + rise, z1 - iz), (x1 - ix, y + rise, z0 + iz)]
    B_ = [(x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0)]
    for k in range(4):
        j = (k + 1) % 4
        facet(b, [B_[k], B_[j], T_[j], T_[k]], ore(seed * 7 + k), False)
    facet(b, T_, ore(seed + 40), False)


def models():
    return [loco(), wagon()]
