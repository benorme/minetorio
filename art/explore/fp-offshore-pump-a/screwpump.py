"""Offshore pump: an Archimedes screw pumping station. A great helical screw in
an open half-round trough lifts pockets of lake water to a header tank on the
land tile; the geared motor sits at the top of the screw. North is the water end.

The screw is a true helix: a turn of the screw and a climb of one pitch are the
same movement. The water pockets lie where that puts them at the pose; they stand
still, since the format has no motion that climbs and starts again."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, fill, grate, h01, noise, pocket, slots
from shapes import _cross, _dot, lug, round_cap, sheet, skid

TILT = 40                                               # degrees; a real one stands at 30 to 40
SN, CS = math.sin(math.radians(TILT)), math.cos(math.radians(TILT))
P0 = (16, 2, -28)                                       # foot of the shaft, at the water line
AX, UP, EA = (0, SN, CS), (0, CS, -SN), (1, 0, 0)       # along the screw, square to it, east
LEAD, R, RS, RT = 13, 11, 3.6, 12.2                     # pitch, flight, shaft, trough
TOP = 45                                                # where the trough ends, over the tank
TC, TR, TH, WL = (16, 15), 13, 25, 20                   # header tank: centre, radius, rim, water level
SPEED, POSE = -210, .3                                  # degrees a second, 35 turns a minute; the moment the sheets show


def on(s, n=0, x=0):
    """s px up the screw, n px square above its shaft, x px east."""
    return tuple(P0[k] + AX[k] * s + UP[k] * n + EA[k] * x for k in range(3))


def local(X):
    d = [a - b for a, b in zip(X, P0)]
    return _dot(d, AX), _dot(d, UP), d[0]


def turn_at(X):
    """(px up the screw, radius, angle round it from straight down)."""
    s, n, x = local(X)
    return s, math.hypot(n, x), math.atan2(x, -n)


def lay(b, C, t, u, w, h, out=None, inn=None):
    """A sheet painted by place: out(X, i, j) and inn(X, i, j) give a texel or None."""
    def paint(fn, m):
        def go(f):
            for j in range(f.h):
                for i in range(f.w):
                    a = m * (i + .5 - f.w / 2)
                    q = fn(tuple(C[k] + t[k] * a + u[k] * (f.h / 2 - j - .5) for k in range(3)), a, j)
                    f.set(i, j, q and T(*q))
        return fn and Paint(go)
    return sheet(b, C, t, u, w, h, paint(out, 1), paint(inn, -1))


def barrel(b, o, d, ref, r, a0, a1, n, out, inn=None, sides=None, raw=False):
    """An n-sided shell round the line o + d s. Side 0 faces `ref`.
    out(k, s, X) and inn(k, s, X) give the texels."""
    q = _cross(d, ref)
    tan = math.tan(math.pi / n)
    w = 2 * math.ceil(r * tan - .1)
    for k in sides if sides is not None else range(n):
        th = math.tau * k / n
        e = tuple(ref[j] * math.cos(th) + q[j] * math.sin(th) for j in range(3))
        t = _cross(d, e)
        C = tuple(o[j] + d[j] * (a0 + a1) / 2 + e[j] * (r - .5) for j in range(3))

        def cut(fn, k=k):
            return fn and (lambda X, i, j: None if abs(i) > r * tan + .45 else fn(k, _dot([X[m] - o[m] for m in range(3)], d), X))
        lay(b, C, t, d, w, round(a1 - a0), cut(out), cut(inn)).raw = raw


def plate(b, C, t, u, r, paint, n=12):
    """A round plate, facing t x u."""
    sheet(b, C, t, u, 2 * r, 2 * r, round_cap(paint, r, n))


# ---- the moving parts --------------------------------------------------------------
def screw(m):
    b = m.part("screw", anim=anim("spin", P0, AX, "work", scale=SPEED))
    n = 8
    lam = math.atan(LEAD / (math.tau * 8))
    half = math.tan(math.pi / n)
    first, last = 1, 26                                 # eighths of a turn
    for k in range(first, last):
        th = math.tau * k / n
        e = tuple(-UP[j] * math.cos(th) + EA[j] * math.sin(th) for j in range(3))
        d = tuple(UP[j] * math.sin(th) + EA[j] * math.cos(th) for j in range(3))
        t = tuple(d[j] * math.cos(lam) + AX[j] * math.sin(lam) for j in range(3))
        C = tuple(P0[j] + AX[j] * LEAD * k / n + e[j] * (R + 3) / 2 for j in range(3))

        def face(X, i, j, k=k):
            rr = R - j - .5
            if abs(i) > (rr + .5) * half + .8:
                return None
            if j < 2:
                return "alu", 2.2 - .5 * j              # the edge, rubbed bright in the trough
            return "alu", .7 - .16 * j + .8 * (noise(i + 9 * k, j, 4, 5) - .5)
        x = lay(b, C, t, e, 10, R - 3, face, face)
        x.raw = True
        x.paint["up"] = fill("alu", 2.4)
    # one painted stripe along the shaft shows that it turns
    barrel(b, P0, AX, UP, RS, 0, 52, 6, lambda k, s, X: ("steel", -1 if s < 45 and k % 2 else -.2) if k else ("safety", -.5))


def pockets(m):
    """Level water between the flights, climbing with them."""
    b = m.part("water")
    for k in range(0, 3):
        s0 = LEAD * (k + .02 - SPEED * POSE / 360)      # the flight that holds this pocket, at the bottom of the trough
        y = on(s0, -R + 9)[1]
        z = on(s0 + 5, -5)[2]

        def surf(X, i, j, s0=s0):
            s, r, a = turn_at(X)
            q = (s - s0) / LEAD - a / math.tau
            if s < -.8 or r > R + .6 or not -.02 < q < 1.02:
                return None
            if r > R - .6 or q < .07 or q > .95:
                return "water", 2.6                     # broken water against the steel
            return "water", .9 + 1.6 * (noise(X[0], X[2] * 2, 5, 3) - .5)
        lay(b, (16, round(y) - .5, round(z)), (1, 0, 0), (0, 0, -1), 24, 26, surf).raw = True


# ---- the fixed parts ---------------------------------------------------------------
def in_trough(X, r=RT, wall=False):
    s, n, x = local(X)
    return (X[2] < 11 if wall else s < TOP) and (math.hypot(n, x) < r if n < (-8 if wall else -5) else abs(x) < 15)


def trough(b):
    def out(k, s, X):
        g = s % 14
        if g < 3:
            return "char", (1.2, .5, -.3)[int(g)]       # hoops
        return "galv", -.2 + .9 * (noise(k * 7 + X[0], s, 7, 4) - .5) - (1.6 if X[1] < 5 else 0)

    def inn(k, s, X):
        return "char", -.9 + .8 * (noise(X[0], s, 5, 8) - .5) + (.9 if s > TOP - 2 else 0)
    down = tuple(-v for v in UP)
    o = P0
    n = 12
    # five sides between the two girders, so that the upper half of the screw stands clear
    q = [-2, -1, 0, 1, 2]
    for v in q:
        a = math.tau * v / n
        ref = tuple(down[j] * math.cos(a) + EA[j] * math.sin(a) for j in range(3))
        barrel(b, o, AX, ref, RT + 1, -4, TOP, n, lambda k, s, X, v=v: out(v, s, X), inn, sides=[0], raw=True)


def girders(b):
    """One pair of beams from the lake to the drive: everything hangs on them."""
    z0 = P0[2]
    web = Paint(lambda f: [add(f, i, j, v) for i in range(f.w) for j, v in ((0, 1), (1, -.7), (f.h - 1, -.6))] and None) + bolts(y=2, pitch=7)
    with b.rotated("x", -TILT, P0):
        for x0, x1 in ((0, 4), (28, 32)):
            b.box((x0, -7, z0 - 4), (x1, -2, z0 + 60), fill("galv", .3) + web, up=fill("galv", 1) + bolts(x=1, pitch=7))
        b.box((4, -6, z0 - 4), (28, 4, z0 - 1), fill("char", .6), up=fill("char", 1.2) + bolts(y=1, pitch=5))      # foot bearing
        b.box((4, -7, z0 + 53), (28, -3, z0 + 59), fill("galv", -.4), up=fill("galv", .3))


def drive(b):
    """A bevel gearbox on the end of the shaft with its motor lying across the
    beams, so that nothing stands behind the screw."""
    z0 = P0[2]
    with b.rotated("x", -TILT, P0):
        face = bolts(y=1, pitch=4) + bolts(y=-3, pitch=4)
        b.box((5, -3, z0 + 50), (18, 8, z0 + 62), fill("galv", .1) + face, up=fill("galv", .8) + face)
        lug(b, 12, 8, z0 + 55)

    def fins(k, s, X):
        if s > 12 or s < 2:
            return "char", 1.5
        return "char", (2.1, -1.2)[int(s) % 2]
    barrel(b, on(56, 2, 2), EA, UP, 6, 0, 14, 8, fins)

    def cowl(f):
        fill("char", 1.2)(f)
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                if q < 4.6:
                    f.set(x, y, T("char", 2.2) if y % 2 or q < 1.2 else T("ink"))
    plate(b, on(56, 2, 15.5), tuple(-v for v in AX), UP, 6, Paint(cowl), 8)


def tank(b):
    o = (TC[0], 0, TC[1])

    def out(k, s, X):
        if in_trough(X, wall=True):
            return None
        if s > TH - 2:
            return "galv", 1.3
        across = X[2] - TC[1]
        if k in (2, 10) and 6 < s < TH - 3:             # a sight glass on either side: how full it is
            a = abs(math.hypot(X[0] - TC[0], across) * math.sin(math.atan2(abs(X[0] - TC[0]), across) - math.tau / 6))
            if a < 2:
                return ("char", 1) if a >= 1 or s < 7 or s > TH - 4 else ("water", 2) if s < WL else ("ink", 0)
        if s > TH - 3 or 14 < s < 15:
            return "galv", -1.8
        return "galv", .1 + 1.1 * (noise(k * 7 + X[0], s, 7, 6) - .5) - (.9 if s < 8 else 0)

    def inn(k, s, X):
        return None if in_trough(X, wall=True) else ("galv", -1 if s > WL + 1 else -2)
    barrel(b, o, (0, 1, 0), (0, 0, 1), TR, 4, TH, 12, out)
    barrel(b, o, (0, 1, 0), (0, 0, 1), TR, WL - 1, TH, 12, None, inn, sides=[k for k in range(12) if k != 6])

    def pool(X, i, j):
        dx, dz = X[0] - TC[0], X[2] - TC[1]
        if max(dx * math.sin(math.tau * k / 12) + dz * math.cos(math.tau * k / 12) for k in range(12)) > TR - .6 or in_trough(X):
            return None
        lip = on(TOP, -RT)[2]
        d = math.hypot(dx * .8, X[2] - lip)
        if d < 6 + 3 * noise(X[0], X[2], 3, 2):         # where the screw tips it in
            return "water", 3 if h01(int(X[0]), int(X[2]), 7) > .35 else 2
        return "water", .6 + 1.6 * (noise(X[0], X[2], 4, 3) - .5) + (1 if max(abs(dx), abs(dz)) > TR - 2 else 0)
    lay(b, (16, WL - .5, TC[1]), (1, 0, 0), (0, 0, -1), 26, 26, pool)

    def rim(X, i, j):                                   # a flat bar round the top, open where the trough comes in
        dx, dz = X[0] - TC[0], X[2] - TC[1]
        d = max(dx * math.sin(math.tau * k / 12) + dz * math.cos(math.tau * k / 12) for k in range(12))
        return ("galv", 1.2 if d > TR else .7) if TR - 2 < d < TR + 1 and X[2] > 9 else None
    lay(b, (16, TH + .5, TC[1]), (1, 0, 0), (0, 0, -1), 28, 28, rim)


def outlet(b):
    """A round flange the size of the pipe's, on the pipe's centre line."""
    o = (16, 12, 0)

    def rim(k, s, X):
        return "steel", -1.6 if 29.5 < s < 30.5 else .1
    barrel(b, o, (0, 0, 1), (0, 1, 0), 12, 27, 32, 12, rim, sides=range(-5, 6))

    def face(f):
        fill("steel", -.4)(f)
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - 12, y + .5 - 12)
                if q < 8.6:
                    f.set(x, y, T("ink"))
                elif q < 9.6:
                    add(f, x, y, 1)
        for i in range(12):
            a = math.tau * (i + .5) / 12
            f.set(int(12 + 10.8 * math.sin(a)), int(12 + 10.8 * math.cos(a)), T("steel", 2))
    plate(b, (16, 12, 31.5), (1, 0, 0), (0, 1, 0), 12, Paint(face))


def stand(b):
    skid(b, (0, 0), (32, 31), 0, 4, m="char", up=fill("char", .6) + grate(), ew=pocket(4, 17, y=1, w=8, h=2))
    leg = fill("galv", 0) + slots((.6, -.8, .3), "v")
    for x0, x1 in ((0, 3), (29, 32)):
        b.box((x0, 4, 12), (x1, 30, 16), leg)
        b.box((x0, -6, -13), (x1, 9, -9), leg)


def pump():
    m = Model("offshore-pump", (1, 1), "none", overhang=True, res=32, contact=0, pose={"work": POSE})
    b = m.part("body")
    stand(b), girders(b), trough(b), tank(b), outlet(b), drive(b)
    screw(m), pockets(m)
    return m


def models():
    return [pump()]
