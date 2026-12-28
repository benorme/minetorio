"""Large-bore welded steel line pipe, sixteen sided, on timber sleepers.

Straights are bare spiral-welded pipe strapped to a sleeper, so a run reads as
one long line. Every fitting (elbow, tee, cross, blind end) carries its own
bolted flange pair at each joint. The elbow is a swept bend of four mitred
lengths; a tee's shells meet on the true 45 degree line, inside a welded collar.
"""
import math
from kit import Model
from kit.paint import Paint
from painters import T, add, bolts, box, fill, h01, noise, planks
from shapes import _cross, _dot, _fill, sheet

N, C, Y = 16, 16, 12                                    # sides, tile centre, height of the centre line
R, RS, RF = 9.96, 10.5, 12                              # pipe (its sides just lap at 4 px), strap, flange
FL = 3                                                  # a flange pair, gasket and all
TAN = math.tan(math.pi / N)
DIR = {1: (0, 0, -1), 2: (1, 0, 0), 4: (0, 0, 1), 8: (-1, 0, 0)}
UPPER = range(-6, 7)                                    # the three sides against the ground are left out


def at(d, k, y=Y):
    return C + d[0] * k, y, C + d[2] * k


def shell(p, a, b, r, surf, keep=None, planes=None, sides=UPPER):
    """A sixteen-sided tube from a to b. `surf(k, s, q, X)` gives a texel's tone:
    side k (0 on top), s px from a, q px round from the top, X its place.
    `planes` are the (point, normal) cuts at either end, `keep(X)` any other."""
    d = [j - i for i, j in zip(a, b)]
    L = math.sqrt(_dot(d, d))
    u = tuple(v / L for v in d)
    s_ = _cross(u, (0, 1, 0))
    half = r * TAN
    w = round(2 * half) if abs(2 * half - round(2 * half)) < .2 else 2 * math.ceil(half)         # even, or it cannot sit centred on the grid
    for k in sides:
        th = math.tau * k / N - (3e-4 * k / 2 if k in (-2, 2) else 3e-4 * k / 6 if k in (-6, 6) else 0)     # off the 45 degree tie, where the game's light could go either way
        e = tuple(math.cos(th) * (j == 1) + math.sin(th) * s_[j] for j in range(3))
        t = _cross(u, e)
        at_ = lambda x, s, e=e, t=t: tuple(a[j] + e[j] * r + t[j] * x + u[j] * s for j in range(3))     # noqa: E731
        lo, hi = 0, L
        if planes:                                      # how far this side runs between the two cuts
            ends = [[_dot([o - v for o, v in zip(o_, at_(x, 0))], n) / _dot(u, n) for x in (-half, half)] for o_, n in planes]
            lo, hi = min(ends[0]), max(ends[1])
        h, mid = max(1, math.ceil(hi - lo - .02)), (lo + hi) / 2

        def paint(f, k=k, at_=at_, h=h, mid=mid):
            for j in range(f.h):
                for i in range(f.w):
                    x, s = i + .5 - f.w / 2, mid + h / 2 - j - .5
                    X = at_(x, s)
                    if abs(x) > half + .35 or keep and not keep(X):
                        continue
                    if planes and (_dot([v - o for v, o in zip(X, planes[0][0])], planes[0][1]) < -.55 or _dot([v - o for v, o in zip(X, planes[1][0])], planes[1][1]) > .55):
                        continue
                    f.set(i, j, T(*surf(k, s, 4 * k - x, X)))
        mc = at_(0, mid)
        sheet(p, [mc[j] - e[j] * .5 for j in range(3)], t, u, w, h, Paint(paint)).clean = True


def trimmed(paint, r):
    """Cut a face to its sixteen sides."""
    ang = [(math.sin(math.tau * k / N), math.cos(math.tau * k / N)) for k in range(N)]

    def fn(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                if max((x + .5 - f.w / 2) * c + (y + .5 - f.h / 2) * v for c, v in ang) > r - .05:
                    f.set(x, y, None)
    return Paint(fn)


def disc(p, d, k, r, paint, facing):
    """A flat round face, k px out from the tile's centre along d. It sits one
    px inside its rim, which hides the steps in its edge."""
    r, k = round(r), k - facing
    ax = 0 if d[0] else 2
    s = d[ax]
    v = C + s * k
    out = s * facing > 0
    lo, hi = [C - r, Y - r, C - r], [C + r, Y + r, C + r]
    lo[ax], hi[ax] = (v - 1, v) if out else (v, v + 1)
    name = {(0, True): "east", (0, False): "west", (2, True): "south", (2, False): "north"}[ax, out]
    p.box(lo, hi, None, solid=False, **{name: trimmed(paint, r)}).facet = "lrtb"


def ringed(r, base, bolt):
    """A flange's face: a machined step and a circle of nuts."""
    def fn(f):
        base(f)
        for y in range(f.h):
            for x in range(f.w):
                if abs(math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) - r + 3) < .5:
                    add(f, x, y, -1)
        for i in range(12):
            a = math.tau * (i + .5) / 12
            x, y = int(f.w / 2 + bolt * math.sin(a)), int(f.h / 2 + bolt * math.cos(a))
            f.set(x, y, T("steel", 1.4))
            add(f, x, y + 1, -1.2)
    return Paint(fn)


FACE = ringed(RF, fill("steel", -1), 10.8)
BLIND = ringed(RF, fill("steel", -.7), 9.6) + box(9, 9, 6, 6, "steel", -.1) + box(9, 14, 6, 1, "char", -.6) + box(11, 11, 2, 2, "char", -1)


def flange(p, d, k0, k1, faces=(FACE, FACE)):
    """Two rings bolted face to face, from k0 to k1 px out along d."""
    n = k1 - k0

    def rim(k, s, q, X):
        if 1 <= s < n - 1:                              # the gap, and the studs that cross it
            return ("steel", 1) if abs(q - 4 * k) < 1 and k % 2 == 0 else ("char", -2)
        return "steel", -.3
    shell(p, at(d, k0), at(d, k1), RF, rim, sides=range(-5, 6))
    disc(p, d, k0, RF, faces[0], -1)
    disc(p, d, k1, RF, faces[1], 1)


def wear(q, v, wrap=8):
    """One weathering round the whole pipe: faint mottling, splash low down."""
    low = max(0, abs(q) - 15) / 9
    return .9 * (noise(q + 32, v, 8, 3, wrap) - .5) - .8 * low


def pipe_skin(axis, welds=(0, 32)):
    def fn(k, s, q, X):
        v = X[axis]
        g = min(abs(v - w) for w in welds)
        if g < 1:
            return "alu", -2.2                          # the girth weld, blued by its own heat
        if g < 2:
            return "alu", .2
        if g < 4 and 9 < abs(q) < 12 + 11 * h01(int(v), q > 0, 2) and h01(int(v), q > 0, 1) > .7:
            return "rust", -.6 - .06 * abs(q)           # weeps down from the weld
        c = (q + 2 * v) % 64                            # one turn of spiral seam to a tile, so it runs on
        return "alu", -.5 + (-1 if c < 4 else wear(q, v))
    return fn


def strap(p, d, k):
    """A flat steel hold-down over the pipe, bolted through the sleeper."""
    shell(p, at(d, k - 2), at(d, k + 2), RS, lambda n, s, q, X: ("char", .9 if 1 < s < 3 else .2), sides=range(-5, 6))


def sleeper(p, d, k, w=8):
    """A timber across the run at k, with a wedge either side."""
    x, _, z = at(d, k)
    if d[0]:
        p.box((x - w // 2, 0, 2), (x + w // 2, 4, 30), planks(-.9), east=planks(-.9), up=planks(-.3, "v"))
        for lo in (3, 24):
            p.box((x - 3, 4, lo), (x + 3, 8, lo + 5), fill("char", .2), up=fill("char", .5) + bolts(y=1, pitch=3, start=1))
    else:
        p.box((2, 0, z - w // 2), (30, 4, z + w // 2), planks(-.9), up=planks(-.3))
        for lo in (3, 24):
            p.box((lo, 4, z - 3), (lo + 5, 8, z + 3), fill("char", .2), up=fill("char", .5) + bolts(y=1, pitch=3, start=1))


def core(p, d, k0, k1):
    """Unseen solid, so that what stands beside the pipe is shaded by it."""
    a, b = at(d, k0), at(d, k1)
    ax = 0 if d[0] else 2
    lo, hi = [C - 10, Y - 10, C - 10], [C + 10, Y + 10, C + 10]
    lo[ax], hi[ax] = min(a[ax], b[ax]), max(a[ax], b[ax])
    _fill(p, lo, hi, "xyz"[ax])


END = fill("steel", -.9)


def straight(m, code):
    p = m.part("pipe")
    d = DIR[4 if code == 5 else 2]
    core(p, d, -16, 16)
    shell(p, at(d, -16), at(d, 16), R, pipe_skin(0 if d[0] else 2))
    disc(p, d, 16, R, END, 1), disc(p, d, -16, R, END, -1)
    strap(p, d, 0), sleeper(p, d, 0)


def end(m, code):
    p = m.part("pipe")
    d = DIR[code]
    core(p, d, -8, 16)
    ax = 0 if d[0] else 2
    shell(p, at(d, -6), at(d, 16), R, pipe_skin(ax, (at(d, 16)[ax], at(d, -5)[ax])))
    disc(p, d, 16, R, END, 1)
    flange(p, d, -10, -6, (BLIND, FACE))
    strap(p, d, 5), sleeper(p, d, 5)


def spool(m, code):
    p = m.part("pipe")
    d = DIR[4]
    core(p, d, -10, 10)
    shell(p, at(d, -10), at(d, 10), R, pipe_skin(2, (7, 25)))
    flange(p, d, 10, 14, (FACE, BLIND)), flange(p, tuple(-v for v in d), 10, 14, (FACE, BLIND))
    strap(p, d, 0), sleeper(p, d, 0)


def elbow(m, code):
    p = m.part("pipe")
    da, db = [DIR[b] for b in (1, 2, 4, 8) if code & b]
    K = C - FL                                          # bend radius: the sweep starts at the flange
    O = tuple((C, Y, C)[j] + K * (da[j] + db[j]) for j in range(3))
    n = 4
    ray = [tuple(db[j] * math.cos(math.pi / 2 * i / n) + da[j] * math.sin(math.pi / 2 * i / n) for j in range(3)) for i in range(n + 1)]
    tan = [tuple(db[j] * math.sin(math.pi / 2 * i / n) - da[j] * math.cos(math.pi / 2 * i / n) for j in range(3)) for i in range(n + 1)]
    pts = [tuple(O[j] - K * v[j] for j in range(3)) for v in ray]

    def skin(i):
        def fn(k, s, q, X):
            g = min(abs(_dot([v - o for v, o in zip(X, pts[e])], tan[e])) for e in (0, n))
            return "alu", -2.2 if g < 1 else .2 if g < 2 else -.5 + wear(q, X[0] + X[2], 0)
        return fn
    for i in range(n):
        shell(p, pts[i], pts[i + 1], R, skin(i), planes=((pts[i], tan[i]), (pts[i + 1], tan[i + 1])))
    for d in (da, db):
        core(p, d, 2, 13)
        flange(p, d, C - FL, C)
    mx, mz = (round(C + 4 * (da[j] + db[j])) for j in (0, 2))
    p.box((mx - 7, 0, mz - 7), (mx + 7, 3, mz + 7), planks(-.9), up=planks(-.3))


def fitting(m, code):
    """Tee and cross: shells of one bore that meet on the 45 degree line."""
    p = m.part("pipe")
    arms = [b for b in (1, 2, 4, 8) if code & b]
    runs = [(a, b) for a, b in ((1, 4), (2, 8)) if code & a and code & b]
    other = [b for b in arms if not any(b in r for r in runs)]

    def near(X):                                        # px from the line where run and branch meet
        return abs(abs(X[0] - C) - abs(X[2] - C)) / 1.414

    def skin(d):
        ax = 0 if d[0] else 2

        def fn(k, s, q, X):
            out = abs(X[ax] - C)
            side = X[2 - ax] - C
            joined = (code & (1 if ax == 0 else 8)) if side < 0 else (code & (4 if ax == 0 else 2))
            if joined or d in [DIR[b] for b in other]:
                g = near(X)
                if g < 1.1:
                    return "steel", .5                  # the weld bead
                if g < 3.2:
                    return "char", .8                   # the reinforcing collar
                if g < 4.2:
                    return "alu", -1.7
            return "alu", -2.2 if out > 12 else .2 if out > 11 else -.5 + wear(q, X[ax])
        return fn

    def in_arm(X, bits):
        """Is X in one of these quarters? The flat tops share a plane, so they
        are cut exactly; the other sides run on inside their neighbour, to close the joint."""
        lap = 0 if X[1] > Y + R - .1 else 1.5
        x, z = X[0] - C, X[2] - C
        return any({1: -z - abs(x), 4: z - abs(x), 2: x - abs(z), 8: -x - abs(z)}[b] > -lap - 1e-6 * (b in (1, 4)) for b in bits)
    for a, b in runs:
        mine = {a, b} | {q for q in (1, 2, 4, 8) if not code & q}
        shell(p, at(DIR[a], C - FL), at(DIR[b], C - FL), R, skin(DIR[a]), keep=lambda X, mine=mine: in_arm(X, mine))
        core(p, DIR[a], -13, 13)
    for b in other:
        shell(p, at(DIR[b], 0), at(DIR[b], C - FL), R, skin(DIR[b]), keep=lambda X, b=b: in_arm(X, {b}))
        core(p, DIR[b], 0, 13)
    for b in arms:
        flange(p, DIR[b], C - FL, C)
    p.box((8, 0, 8), (24, 3, 24), planks(-.9), up=planks(-.3))


def pipe():
    m = Model("pipe", (1, 1), "pipe", res=32, contact=0)
    m.by_shape([0], spool)
    m.by_shape([1, 2, 4, 8], end)
    m.by_shape([5, 10], straight)
    m.by_shape([3, 6, 9, 12], elbow)
    m.by_shape([7, 11, 13, 14, 15], fitting)
    return m


def models():
    return [pipe()]
