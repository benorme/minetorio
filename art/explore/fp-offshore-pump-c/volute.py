"""Offshore pump C: a dewatering set. One big volute casing on a skid, its bell
mouthed suction trunk plunging into the lake, its valve on the shore flange.
North is the water end."""
import math
from kit import Model, anim
from kit.paint import Paint
import painters
from painters import T, add, bolts, box, fill, grate, h01, hazard, noise, pocket, text
from shapes import _cross, _dot, cone, lug, ring_, round_cap, sheet, skid

painters.PAINT.add("water")                            # paints.json: water service, brighter and greener than the assemblers' navy

YC, ZC = 22, 8                                         # the pump shaft
OX, OY = 16, 12                                        # centre line of Field Plant's pipes
CX0, CX1 = 11, 25                                      # the casing's two cheeks
TY, TZ = 25, -21                                       # suction trunk: height of its top, middle of its drop
X_ = (1, 0, 0)


# ---- shapes ------------------------------------------------------------------------
def tube(b, a, c, r, surf, n=12, sides=None, planes=None, clean=False):
    """An n-sided tube from a to c in the plane across x, or along x. `surf(k, s, q, X)`
    gives a texel: side k (0 on top), s px from a, q px off that side's middle."""
    d = [j - i for i, j in zip(a, c)]
    L = math.sqrt(_dot(d, d))
    u = tuple(v / L for v in d)
    sd = X_ if abs(u[0]) < .5 else (0, 0, 1)
    v = _cross(u, sd)
    half = r * math.tan(math.pi / n)
    w = max(1, math.ceil(2 * half - .15))
    for k in sides or range(n):
        th = math.tau * k / n + 2e-4 * (k - n / 2)
        e = tuple(v[j] * math.cos(th) + sd[j] * math.sin(th) for j in range(3))
        t = _cross(u, e)
        spot = lambda x, s, e=e, t=t: tuple(a[j] + e[j] * r + t[j] * x + u[j] * s for j in range(3))     # noqa: E731
        lo, hi = 0, L
        if planes:
            ends = [[_dot([o - z for o, z in zip(o_, spot(x, 0))], m) / _dot(u, m) for x in (-half, half)] for o_, m in planes]
            lo, hi = min(ends[0]), max(ends[1])
        h, mid = max(1, math.ceil(hi - lo - .02)), (lo + hi) / 2

        def paint(f, k=k, spot=spot, h=h, mid=mid):
            for j in range(f.h):
                for i in range(f.w):
                    x, s = i + .5 - f.w / 2, mid + h / 2 - j - .5
                    X = spot(x, s)
                    if planes and any(g * _dot([p - o for p, o in zip(X, o_)], m) > .55 for g, (o_, m) in zip((-1, 1), planes)):
                        continue
                    f.set(i, j, T(*surf(k, s, x, X)))
        c_ = spot(0, mid)
        sheet(b, [c_[j] - e[j] * .5 for j in range(3)], t, u, w, h, Paint(paint)).clean = clean


def disc(b, axis, c, r, paint, sign, n=12):
    """A flat round face. It lies a pixel inside its rim (at c), which hides the steps in its edge."""
    a = "xz".index(axis) * 2
    c = tuple(v - sign * (i == a) for i, v in enumerate(c))
    lo, hi = [round(v - r) for v in c], [round(v + r) for v in c]
    lo[a], hi[a] = (c[a] - 1, c[a]) if sign > 0 else (c[a], c[a] + 1)
    name = {("x", 1): "east", ("x", -1): "west", ("z", 1): "south", ("z", -1): "north"}[axis, sign]
    b.box(lo, hi, None, solid=False, **{name: round_cap(paint, r + .1, n)}).facet = "lrtb"


def rad(deg):
    """The snail: tight at the tongue (0, south), widest at the bottom (270)."""
    return 12.5 + 7.5 * deg / 270


SPIRAL = [(ZC + rad(a) * math.cos(math.radians(a)), YC + rad(a) * math.sin(math.radians(a))) for a in [22.5 * i for i in range(13)]]
OUT_Z = 21                                             # where the throat meets the valve
POLY = SPIRAL + [(OUT_Z, 2), (OUT_Z, YC)]


def inside(z, y, grow=.2):
    """In the casing's outline, a little generous: its edge hides behind the rim."""
    hit, near = False, 9
    for (a, b), (c, d) in zip(POLY, POLY[1:] + POLY[:1]):
        if (b > y) != (d > y) and z < (c - a) * (y - b) / (d - b) + a:
            hit = not hit
        t = max(0, min(1, ((z - a) * (c - a) + (y - b) * (d - b)) / max(1e-9, (c - a) ** 2 + (d - b) ** 2)))
        near = min(near, math.hypot(z - a - t * (c - a), y - b - t * (d - b)))
    return hit or near < grow


# ---- surfaces ----------------------------------------------------------------------
Z0, Z1, Y0, Y1 = -11, 21, 2, 38
COVER = 9


def cheek(east):
    """The casing's side: the water passage swelling round the cover, shaded as
    a rounded cast channel, with a split flange down its outside."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                z, y = (Z1 - i - .5) if east else (Z0 + i + .5), Y1 - j - .5
                if not inside(z, y):
                    continue
                dz, dy = z - ZC, y - YC
                q, a = math.hypot(dz, dy), math.degrees(math.atan2(dy, dz)) % 360
                R = rad(a) if a <= 270 else 99
                throat = dz > 0 and y < YC and a > 270
                if throat:
                    t = (YC - y) / 20                           # the outlet runs on level to the valve
                    q = COVER + 1.5 if q < COVER + 1.5 else q
                else:
                    t = (q - COVER) / max(1, R - COVER)
                k = 1.4 - 4.2 * abs(t - .42) ** 1.3 + (.5 if dy > 6 else -.4 if dy < -8 else 0)
                if q < COVER + 1.1:
                    k = -2.2                                    # the shadow round the cover
                if R - q < 1.5 and not throat:
                    k = 1.7                                     # the casting's outer lip
                elif R - q < 2.8 and not throat or throat and y < Y0 + 4:
                    k = -1.5                                    # and the groove inside it
                if throat and z > OUT_Z - 2:
                    k = 1.2
                f.set(i, j, T("water", k))
    return Paint(fn)


def back(f):
    """West cheek: bolted stuffing-box cover, the shaft going in."""
    cheek(False)(f)
    for j in range(f.h):
        for i in range(f.w):
            q = math.hypot(Z0 + i + .5 - ZC, Y1 - j - .5 - YC)
            if q < 9.5 and f.get(i, j):
                f.set(i, j, T("char", 1.2 if q > 8.5 else -1.5 if q < 5 else .3))


def drop(f):
    """The bolted cover, stencilled with the mark for water."""
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            q = math.hypot(x, y)
            f.set(i, j, T("water", 1 if q > c - 1.4 else -1.3 if c - 3.6 < q < c - 2.6 else .1))
    for k in range(12):
        a = math.tau * (k + .5) / 12
        i, j = int(c + (c - 1.9) * math.cos(a)), int(c + (c - 1.9) * math.sin(a))
        f.set(i, j, T("steel", 1.6))
    rows = (1, 1, 2, 2, 3, 4, 4, 4, 4, 3, 2)
    for j, w in enumerate(rows):
        for i in range(-w, w):
            wave = i == 2 and 5 <= j <= 7 or j == 8 and 0 <= i <= 1         # the glint cut out of the stencil
            if not wave:
                f.set(int(c) + i, int(c) - 5 + j, T("stencil", .9 - .8 * (h01(i, j, 5) > .8)))


def rim(f):
    """The casing's edge: cast paint, a bolted split flange down the middle."""
    for j in range(f.h):
        for i in range(f.w):
            m = abs(i + .5 - f.w / 2)
            k = 1.2 if m < 1 else -1.4 if m < 2 else .9 if m > f.w / 2 - 1 else .1
            f.set(i, j, T("water", k))
    for i in (f.w // 2 - 4, f.w // 2 + 3):
        f.set(i, f.h // 2, T("steel", 1.4))
        add(f, i, f.h // 2 + 1, -1)


def flange_rim(m="steel", d=-.3):
    return lambda k, s, x, X: (m, d + (.8 if s < 1 else 0)) if not 1 <= s < 2 else ("char", -1.6)


def galv(k, s, x, X):
    return "galv", .35 + .9 * (noise(k * 6 + x + 40, s, 6, 3) - .5)


def trunk_skin(total, s0):
    """Galvanised trunk; a stencilled arrow along its back says which way the water goes."""
    def fn(k, s, x, X):
        S = s0 + s
        if abs(s - .5) < .6 and s0 > 0:
            return "galv", -1.6                         # the lobster-back welds
        return galv(k, S, x, X)
    return fn


def slats(k, s, x, X):
    """Trash screen: flat bars on hoops, the dark behind them; weed below."""
    if s < 1.5 or 5 <= s < 6:
        return "galv", 1.2
    if int(x + 40) % 2:
        return "ink", 0
    return ("galv", .4) if X[1] > -1 else ("char", .6)


def bore(f):
    c = f.w / 2
    fill("steel", -.7)(f)
    for j in range(f.h):
        for i in range(f.w):
            q = math.hypot(i + .5 - c, j + .5 - c)
            if q < 8:
                f.set(i, j, T("ink"))
            elif q < 9:
                add(f, i, j, 1.2)
    for k in range(12):
        a = math.tau * (k + .5) / 12
        f.set(int(c + 10.3 * math.cos(a)), int(c + 10.3 * math.sin(a)), T("steel", 1.6))


def handwheel(f):
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            q = math.hypot(x, y)
            on = c - 2 < q < c + .2 or q < 1.6 or (q < c and min(abs(x), abs(y)) < 1)
            f.set(i, j, ("valve", 2 if q > c - 1.2 or q < 1.6 else 1) if on else None)


# ---- the machine -------------------------------------------------------------------
def pump():
    m = Model("offshore-pump", (1, 1), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    # skid, reaching out over the bank on two short piles
    skid(b, (-2, -9), (30, 28), 0, 5, "char", up=fill("char", .2) + grate() + hazard(0, 0, 32, 3),
         ns=hazard(0, 1, 32, 3), ew=pocket(6, -15, y=1, h=3, w=9, c="water"))
    for x in (-1, 25):
        b.box((x, -5, -8), (x + 4, 0, -4), fill("char", .4), only=("north", "east", "west") if x > 0 else ("north", "west"))
    # casing
    for (z0, y0), (z1, y1) in list(zip(SPIRAL, SPIRAL[1:]))[:10]:
        L = math.hypot(z1 - z0, y1 - y0)
        u = (0, (y1 - y0) / L, (z1 - z0) / L)
        e = (0, -u[2], u[1])
        sheet(b, ((CX0 + CX1) / 2, (y0 + y1) / 2 - e[1] * .5, (z0 + z1) / 2 - e[2] * .5), X_, u, CX1 - CX0, math.ceil(L), Paint(rim))
    b.box((CX1 - 2, Y0, Z0), (CX1 - 1, Y1, Z1), None, east=cheek(True), solid=False).facet = "lrtb"
    b.box((CX0 + 1, Y0, Z0), (CX0 + 2, Y1, Z1), None, west=Paint(back), solid=False).facet = "lrtb"
    b.box((CX0 + 2, 3, -3), (CX1 - 2, 34, 16), None)                                                    # unseen: shades what stands by it
    tube(b, (CX1 - 1, YC, ZC), (CX1 + 3, YC, ZC), COVER, lambda k, s, x, X: ("water", .9 if s > 3 else -.3), 12)
    disc(b, "x", (CX1 + 3, YC, ZC), COVER, Paint(drop), 1)
    lug(b, 17, 36, 5, "x")
    # suction: nozzle, elbow, drop, bell, trash screen
    R = -12 - TZ
    n, O = 3, (OX, TY - R, TZ + R)
    pt = [(OX, O[1] + R * math.sin(math.pi / 2 * i / n), O[2] - R * math.cos(math.pi / 2 * i / n)) for i in range(n + 1)]
    tn = [(0, math.cos(math.pi / 2 * i / n), math.sin(math.pi / 2 * i / n)) for i in range(n + 1)]
    for i in range(n):
        tube(b, pt[i], pt[i + 1], 8, trunk_skin(0, 5 * i), 12, planes=((pt[i], tn[i]), (pt[i + 1], tn[i + 1])))
    tube(b, (OX, TY, -12), (OX, TY, -8), 10, flange_rim("water", .3), 12)
    disc(b, "z", (OX, TY, -12), 10, fill("water", .5) + bolts(y=1, pitch=3), -1), disc(b, "z", (OX, TY, -8), 10, fill("water", 0), 1)
    tube(b, (OX, TY, -8), (OX, TY, 0), 8, lambda k, s, x, X: ("water", .2), 12, sides=range(-3, 4))
    tube(b, (OX, 13, TZ), (OX, O[1], TZ), 8, galv, 12)
    cone(b, (OX, TZ), 12, 8, 5, 13, fill("water", .3) + bolts(y=1, pitch=3) + box(0, -2, 9, 2, "water", 1.3), n=12)
    tube(b, (OX, -5, TZ), (OX, 5, TZ), 13, lambda k, s, x, X: slats(k, 10 - s, x, X), 12)
    b.box((OX - 13, 3, TZ - 13), (OX + 13, 4, TZ + 13), None, up=ring_(round_cap(fill("safety", .4), 12.6, 12), 10, 12), solid=False).facet = "lrtb"
    # discharge: gate valve between two flanges, on the pipes' own centre line
    up = range(-4, 5)
    for z0 in (21, 29):
        tube(b, (OX, OY, z0), (OX, OY, z0 + 3), 12, flange_rim(), 12, sides=up)
    disc(b, "z", (OX, OY, 24), 12, fill("steel", -.6), 1)
    disc(b, "z", (OX, OY, 29), 12, fill("steel", -.8), -1), disc(b, "z", (OX, OY, 32), 12, Paint(bore), 1)
    tube(b, (OX, OY, 24), (OX, OY, 29), 10, lambda k, s, x, X: ("water", .2), 12, sides=range(-3, 4))
    b.box((10, 20, 23), (22, 31, 30), fill("water", 0) + bolts(y=1, pitch=4), south=fill("water", 0) + text("2T", 3, 1), up=fill("steel", 0) + bolts(y=1, pitch=3) + bolts(y=-3, pitch=3))
    b.box((15, 31, 24), (17, 36, 26), fill("steel", .8), only=("north", "south", "east", "west"))
    b.box((9, 36, 18), (23, 37, 32), None, up=Paint(handwheel), down=Paint(handwheel), solid=False)
    # motor on its stool
    b.box((-2, 5, 2), (7, 17, 14), fill("char", .2) + box(2, 6, 5, 6, "ink"), only=("west", "north", "south"))
    tube(b, (-4, YC, ZC), (6, YC, ZC), 8, lambda k, s, x, X: ("galv", .8 if int(s) % 2 else -1.6) if 2 < s < 9 else ("char", 1), 12, sides=range(2, 11))
    disc(b, "x", (-4, YC, ZC), 8, Paint(lambda f: [f.set(i, j, T("char", 1.4) if math.hypot(i + .5 - 8, j + .5 - 8) > 6 or j % 2 == 0 else T("ink")) for j in range(f.h) for i in range(f.w)] and None), -1)
    disc(b, "x", (6, YC, ZC), 8, fill("char", .6), 1)
    b.box((-2, 29, 4), (4, 34, 12), fill("char", .8), up=fill("char", 1) + bolts(y=1, pitch=3))
    # the coupling, turning in the gap between motor and casing
    c = m.part("coupling", anim=anim("spin", (0, YC, ZC), X_, "work", scale=360))
    tube(c, (6, YC, ZC), (11, YC, ZC), 5, lambda k, s, x, X: ("ink", 0) if 2 <= s < 3 else ("safety", .6) if k % 4 == 0 else ("steel", .5), 8)
    return m


def models():
    return [pump()]
