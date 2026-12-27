"""Offshore pump, B: a river-intake jetty. A short steel pier on tubular piles
steps out over the water (north). At its end stands a vertical turbine pump: a
tall motor on a discharge head, its column straight down into the lake. One fat
line pipe runs back along the pier and down to the shore flange (south)."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, box, fill, grate, h01, noise, planks, rail, slots
from shapes import _cross, _dot, _fill, round_cap, sheet, vcyl

X, Y = 16, 12                   # tile centre; height of Field Plant's pipe centre line
N, R, RF = 16, 9.96, 12         # line pipe: sides, radius, flange radius (as the pipe designs)
TAN = math.tan(math.pi / N)
DECK, HEAD = 20, 32             # top of the pier deck; centre line of the pipe on it
PZ = -15                        # pump shaft
FOOT = -6                       # piles and column run on below the ground line, into the lake


# ---- pipe --------------------------------------------------------------------------
def shell(p, a, b, r, surf, planes=None, sides=range(-6, 7)):
    """A sixteen-sided tube from a to b, cut by the two (point, normal) planes.
    `surf(k, s, q, P)`: side k (0 on top), s px from a, q px round, P its place."""
    d = [j - i for i, j in zip(a, b)]
    L = math.sqrt(_dot(d, d))
    u = tuple(v / L for v in d)
    s_ = _cross(u, (0, 1, 0))
    n_ = math.sqrt(_dot(s_, s_))
    s_ = tuple(v / n_ for v in s_)
    v_ = _cross(s_, u)
    half = r * TAN
    w = 2 * math.ceil(half - .1)
    for k in sides:
        th = math.tau * k / N - 1e-4 * k
        e = tuple(math.cos(th) * v_[j] + math.sin(th) * s_[j] for j in range(3))
        t = _cross(u, e)
        at_ = lambda x, s, e=e, t=t: tuple(a[j] + e[j] * r + t[j] * x + u[j] * s for j in range(3))     # noqa: E731
        lo, hi = 0, L
        if planes:
            ends = [[_dot([o - v for o, v in zip(o_, at_(x, 0))], n) / _dot(u, n) for x in (-half, half)] for o_, n in planes]
            lo, hi = min(ends[0]), max(ends[1])
        h, mid = max(1, math.ceil(hi - lo - .02)), (lo + hi) / 2

        def paint(f, k=k, at_=at_, h=h, mid=mid):
            for j in range(f.h):
                for i in range(f.w):
                    x, s = i + .5 - f.w / 2, mid + h / 2 - j - .5
                    P = at_(x, s)
                    if abs(x) > half + .35:
                        continue
                    if planes and (_dot([v - o for v, o in zip(P, planes[0][0])], planes[0][1]) < -.9 or _dot([v - o for v, o in zip(P, planes[1][0])], planes[1][1]) > .9):
                        continue
                    f.set(i, j, T(*surf(k, s, 4 * k - x, P)))
        c = at_(0, mid)
        sheet(p, [c[j] - e[j] * .5 for j in range(3)], t, u, w, h, Paint(paint)).clean = True


def skin(welds, mark=False):
    """Welded line pipe: a dark girth weld at each mitre, rain-worn plate."""
    def fn(k, s, q, P):
        g = min(abs(_dot([v - o for v, o in zip(P, c)], n)) for c, n in welds)
        if g < 1:
            return "alu", -2.2
        if g < 2:
            return "alu", .3
        if mark and arrow_at(q, s - 3):
            return "stencil", 0
        return "alu", -.4 + .9 * (noise(q + 32, P[2] + 64, 8, 3) - .5) - .8 * max(0, abs(q) - 15) / 9
    return fn


def face(bore):
    """A flange's face: machined step, twelve nuts, and the open bore."""
    def fn(f):
        fill("steel", -.6)(f)
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                if bore and q < 8:
                    f.set(x, y, T("ink"))
                elif bore and q < 9:
                    add(f, x, y, 1)
        for i in range(12):
            a = math.tau * (i + .5) / 12
            x, y = int(f.w / 2 + 10.4 * math.sin(a)), int(f.h / 2 + 10.4 * math.cos(a))
            f.set(x, y, T("steel", 1.6))
            add(f, x, y + 1, -1.2)
    return round_cap(Paint(fn), RF, N)


def flange(p, y, z0, z1, bore=False, north=True):
    """Two rings bolted face to face across the pipe's run."""
    n = z1 - z0

    def rim(k, s, q, P):
        if n > 3 and 1 <= s < n - 1:
            return ("steel", 1) if abs(q - 4 * k) < 1 and k % 2 == 0 else ("char", -2)
        return "steel", -.2
    shell(p, (X, y, z0), (X, y, z1), RF, rim, sides=range(-5, 6))
    p.box((X - RF, y - RF, z1 - 1), (X + RF, y + RF, z1), None, south=face(bore), solid=False).facet = "lrtb"
    if north:
        p.box((X - RF, y - RF, z0), (X + RF, y + RF, z0 + 1), None, north=face(False), solid=False).facet = "lrtb"


def arrow_at(q, s):
    """Flow arrow on the crown of the slope, pointing ashore."""
    return 0 <= s < 6 and abs(q) < 2 or 6 <= s < 12 and abs(q) < 12.5 - s


# ---- marks -------------------------------------------------------------------------
def buoy():
    """A lifebuoy: red ring, four white bands."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                a, b = x + .5 - c, y + .5 - c
                q = math.hypot(a, b)
                if 2.9 < q < c + .1:
                    t = (math.atan2(b, a) / math.tau * 4 + .5) % 1
                    f.set(x, y, ("stencil", 3) if abs(t - .5) < .17 else ("valve", 2 if q > 3.6 else 1))
    return Paint(fn)


def gauge():
    """Depth board: white, a black tick every 2 px, a block every 10."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = f.h - 1 - y
                on = x < 2 and k % 2 or x < 4 and k % 10 in (4, 5)
                f.set(x, y, ("ink", 0) if on else ("stencil", 3 if k > 8 else 1))
    return Paint(fn)


def brace():
    """Crossed flat bars between two piles, as a cut-out."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                u = (y + .5) / f.h * f.w
                a, b = abs(x + .5 - u), abs(f.w - x - .5 - u)
                f.set(x, y, T("galv", .2 if a < 1.3 else -.6) if min(a, b) < 1.3 else None)
    return Paint(fn)


def edging():
    """A painted toe line along the pier's three water edges."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if min(x, f.w - 1 - x, y) in (1, 2):
                    f.set(x, y, T("safety", .2) if (x + y) // 4 % 2 else T("ink"))
    return Paint(fn)


def rotor(n=6):
    """The motor's cooling fan from above."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                a, b = x + .5 - c, y + .5 - c
                q = math.hypot(a, b)
                t = (math.atan2(b, a) / math.tau * n + q * .04) % 1
                f.set(x, y, T("steel", 1.4) if q < 2 else T("steel", .2 + 1.6 * t) if q <= c and t < .5 else None)
    return Paint(fn)


def pump():
    m = Model("offshore-pump", (1, 1), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    # ---- the pier: two tubular piles, crossed bracing, two channels, open grating
    wet = Paint(lambda f: [add(f, x, y, -1.1 - .5 * h01(x, y, 3)) for x in range(f.w) for y in range(f.h) if f.h - y + 2 * h01(x, 1, 4) < 5 - FOOT] and None)
    for x in (2, 25):
        b.box((x, FOOT, -29), (x + 5, DECK - 4, -24), None, side=fill("galv", 0) + slots((-.7, .3, .8, .2, -.8), "v") + wet).clean = True
    for x in (4, 27):
        b.box((x, 0, -24), (x + 1, DECK - 4, 0), brace(), only=("west", "east"), solid=False).clean = True
    b.box((7, 0, -27), (25, DECK - 4, -26), brace(), only=("north", "south"), solid=False).clean = True
    web = fill("char", .4) + Paint(lambda f: [add(f, x, y, v) for x in range(f.w) for y, v in ((0, 1.1), (1, -1), (f.h - 1, .3))] and None)
    b.box((1, DECK - 4, -30), (31, DECK, 5), web + bolts(y=2, pitch=6), up=fill("char", .6) + grate() + edging(), only=("up", "north", "south", "east", "west"))
    # its shore end sits on a timber crib
    for lo, hi, inner in ((0, 6, "west"), (26, 32, "east")):
        b.box((lo, 0, 0), (hi, DECK - 4, 7), planks(-.4, w=4), up=planks(-.1, w=4), only=("up", "south", "north", inner))
    # ---- handrail on the three water sides
    for x in (1, 30):
        b.box((x, DECK, -30), (x + 1, DECK + 15, 4), rail(post=11), only=("east", "west"), solid=False)
    b.box((1, DECK, -30), (31, DECK + 15, -29), rail(post=10), only=("north", "south"), solid=False)
    for x, s in ((31, "east"), (0, "west")):
        b.box((x, DECK + 2, -10), (x + 1, DECK + 14, 2), buoy(), only=("east", "west"), solid=False).raw = True
        b.box((x, FOOT, -29), (x + 1, DECK + 12, -23), gauge(), only=("east", "west"), solid=False).raw = True
    # ---- the pump: column into the lake, discharge head, yoke, motor
    hoops = Paint(lambda f: [add(f, x, y, v) for x in range(f.w) for y, v in ((7, .9), (8, .5), (9, -1.6))] and None)
    n0 = len(b.boxes)
    vcyl(b, (X, PZ), 7, FOOT, DECK - 4, fill("alu", 1.2) + hoops + wet, n=8)
    for q in b.boxes[n0:]:
        q.clean = True
    top = DECK + 24
    vcyl(b, (X, PZ), 12, DECK, top, fill("alu", -.3) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5) + box(0, 4, 200, 1, "alu", -1.7) + box(0, -6, 200, 1, "alu", -1.7),
         cap=fill("alu", .1), n=8)
    mot = top + 8
    for x, sx in ((-8, "west"), (5, "east")):
        for z in (-8, 5):
            b.box((X + x, top, PZ + z), (X + x + 3, mot, PZ + z + 3), fill("alu", -.4), only=("north", "south", "east", "west"))
    H = 28
    fins = slots((.8, .1, -1.3, -.2), "v") + box(0, 0, 200, 3, "char", .9) + box(0, 13, 200, 2, "galv", .3) + box(0, -4, 200, 4, "char", .9) + bolts(y=-3, pitch=4)
    vcyl(b, (X, PZ), 10, mot, mot + H, fill("galv", 0) + fins, n=16)
    b.box((X - 10, mot, PZ - 10), (X + 10, mot + 1, PZ + 10), None, down=round_cap(fill("char", 0), 10, 16), solid=False).facet = "lrtb"
    b.box((X + 9, mot + 7, PZ - 4), (X + 14, mot + 18, PZ + 5), fill("char", .8) + bolts(y=1, pitch=6, start=1) + bolts(y=-3, pitch=6, start=1), only=("up", "down", "east", "north", "south"))
    b.box((X + 11, DECK, PZ - 1), (X + 13, mot + 7, PZ + 1), fill("char", .6), only=("east", "north", "south"))
    t = mot + H
    b.box((X - 10, t - 3, PZ - 10), (X + 10, t - 2, PZ + 10), None, up=round_cap(fill("ink"), 9.6, 16), solid=False).raw = True
    b.box((X - 10, t - 1, PZ - 10), (X + 10, t, PZ + 10), None, up=guard(), solid=False).facet = "lrtb"
    # ---- the pipe: along the pier, down to the shore
    p1, p2, z2 = (X, HEAD, 3), (X, Y, 19), (X, Y, 28)
    u = (0, (Y - HEAD), 16)
    L = math.hypot(u[1], u[2])
    u = tuple(v / L for v in u)
    mid = (0, u[1], u[2] + 1)
    q = math.hypot(mid[1], mid[2])
    mid = tuple(v / q for v in mid)
    s = (0, 0, 1)
    w = skin(((p1, mid), (p2, mid)))
    a0 = (X, HEAD, 0)
    shell(b, a0, p1, R, w, ((a0, s), (p1, mid)), sides=range(-5, 6))
    shell(b, p1, p2, R, skin(((p1, mid), (p2, mid)), True), ((p1, mid), (p2, mid)))
    shell(b, p2, z2, R, w, ((p2, mid), (z2, s)))
    flange(b, HEAD, -3, 1)
    flange(b, Y, 28, 32, bore=True)
    _fill(b, (X - 10, Y - 10, 20), (X + 10, Y + 10, 28), "z")
    # ---- what turns: the coupling in the yoke, the fan on the motor
    c = m.part("coupling", anim=anim("spin", (X, 0, PZ), (0, 1, 0), "work", scale=720))
    c.box((X - 4, top, PZ - 4), (X + 4, mot, PZ + 4), fill("steel", .4) + box(0, 0, 4, 8, "safety", .4), only=("north", "south", "east", "west"))
    f = m.part("fan", anim=anim("spin", (X, 0, PZ), (0, 1, 0), "work", scale=720))
    f.box((X - 8, t - 2, PZ - 8), (X + 8, t - 1, PZ + 8), None, up=rotor(), solid=False)
    return m


def guard():
    """The fan guard: a rim and four bars."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - c, y + .5 - c)
                on = 7.6 < q or abs(x + .5 - c) < 1 or abs(y + .5 - c) < 1 or 4 < q < 5
                f.set(x, y, T("char", 1.3 if q > 8 else .8) if on else None)
    return round_cap(Paint(fn), 10, 16)


def models():
    return [pump()]
