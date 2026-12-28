"""Small solid things, for item icons: shapes as distances, drawn from one side in one light, and cleaned up into pixels.

A thing is a list of `Part`s in a space of its own: x to the right and away, y up, z to the left and near, any size, for it is
fitted into the picture. Shapes are functions of points; `at`, `turn`, `cut`, `both` and `join` put them together. A part
has a colour ramp, and may have `tone`, a number or a function of the points, to paint on it."""
import math
import numpy as np

SIZE = 32
R2, S30, C30 = math.sqrt(.5), .5, math.sqrt(.75)
RIGHT = np.array((R2, 0, -R2))                      # as Minecraft shows blocks in a slot: from a corner, 30 degrees down
NEAR = np.array((C30 * R2, S30, C30 * R2))
UP = np.array((-S30 * R2, C30, -S30 * R2))


class Part:
    def __init__(self, f, ramp, tone=0, shine=0, rough=0, glow=0, scale=9):
        self.f, self.ramp, self.tone, self.shine, self.rough, self.glow, self.scale = f, ramp, tone, shine, rough, glow, scale

    def moved(self, op):
        old = self.tone
        return Part(op(self.f), self.ramp, op(old) if callable(old) else old, self.shine, self.rough, self.glow, self.scale)


# ---- shapes: p is (3, n) ---------------------------------------------------------------------
def _len(*v):
    return np.sqrt(sum(a * a for a in v))


def box(x, y, z, r=.0):
    """Half sizes, and how round its edges are."""
    h = np.array((x, y, z))[:, None] - r

    def f(p):
        q = np.abs(p) - h
        return _len(*np.maximum(q, 0)) + np.minimum(q.max(0), 0) - r
    return f


def ball(r, sx=1, sy=1, sz=1):
    k = np.array((sx, sy, sz))[:, None]
    return lambda p: (_len(*(p / k)) - r) * min(sx, sy, sz)


def rod(r, h, axis="y", soft=0, r2=None):
    """A cylinder, half as long as `h` says each way; `r2` is its radius at the far end."""
    i = "xyz".index(axis)

    def f(p):
        a, b = p[i], _len(*(p[k] for k in range(3) if k != i))
        rr = r if r2 is None else r + (r2 - r) * (np.clip(a / h, -1, 1) + 1) / 2
        u, v = b - rr + soft, np.abs(a) - h + soft
        return (np.minimum(np.maximum(u, v), 0) + _len(np.maximum(u, 0), np.maximum(v, 0)) - soft) * (1 if r2 is None else .8)
    return f


def ring(r, t, axis="y"):
    i = "xyz".index(axis)
    return lambda p: _len(_len(*(p[k] for k in range(3) if k != i)) - r, p[i]) - t


def line(a, b, r, r2=None):
    """A rod with round ends between two points."""
    a, d = np.array(a, float)[:, None], np.subtract(b, a, dtype=float)[:, None]

    def f(p):
        h = np.clip(((p - a) * d).sum(0) / (d * d).sum(), 0, 1)
        return _len(*(p - a - d * h)) - (r if r2 is None else r + (r2 - r) * h)
    return f


def path(points, r):
    return join(*[line(a, b, r) for a, b in zip(points, points[1:])])


def flat(shape, depth, soft=0):
    """A drawing in x and y, made `depth` thick each way in z."""
    def f(p):
        u, v = shape(p[0], p[1]) + soft, np.abs(p[2]) - depth + soft
        return np.minimum(np.maximum(u, v), 0) + _len(np.maximum(u, 0), np.maximum(v, 0)) - soft
    return f


def spun(shape):
    """A drawing in radius and height, turned about the upright."""
    return lambda p: shape(_len(p[0], p[2]), p[1])


def poly(*pts):
    """The area within a line through these points."""
    v = np.array(pts, float)

    def f(x, y):
        d, s = np.full(x.shape, 1e9), np.ones(x.shape)
        for i in range(len(v)):
            (ax, ay), (bx, by) = v[i], v[i - 1]
            ex, ey, wx, wy = bx - ax, by - ay, x - ax, y - ay
            t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
            d = np.minimum(d, (wx - ex * t) ** 2 + (wy - ey * t) ** 2)
            a, b, c = y >= ay, y < by, ex * wy > ey * wx
            s = np.where((a & b & c) | (~a & ~b & ~c), -s, s)
        return s * np.sqrt(d)
    return f


def gear(r, teeth, deep=.2, hole=.3):
    def f(x, y):
        a, b = np.arctan2(y, x), _len(x, y)
        w = np.cos(a * teeth)
        return np.maximum(b - r + deep * .5 - deep * .5 * np.clip(w * 3, -1, 1), hole - b) * .75
    return f


def disc(r, hole=0):
    return lambda x, y: np.maximum(_len(x, y) - r, hole - _len(x, y))


def rect(x, y, r=0):
    def f(a, b):
        u, v = np.abs(a) - x + r, np.abs(b) - y + r
        return np.minimum(np.maximum(u, v), 0) + _len(np.maximum(u, 0), np.maximum(v, 0)) - r
    return f


def lump(r, seed, rough=.25, n=9, sx=1, sy=1, sz=1):
    """A broken stone: a ball cut by planes."""
    g = np.random.default_rng(seed)
    d = g.normal(size=(n, 3))
    d /= np.linalg.norm(d, axis=1)[:, None]
    e = r * (1 - rough * g.random(n) - .12)
    k = np.array((sx, sy, sz))[:, None]
    return lambda p: np.maximum(np.max(d @ (p / k) - e[:, None], 0), _len(*(p / k)) - r) * min(sx, sy, sz)


# ---- putting together ------------------------------------------------------------------------
def join(*fs):
    return lambda p: np.min([f(p) for f in fs], 0)


def both(*fs):
    return lambda p: np.max([f(p) for f in fs], 0)


def cut(f, *gs):
    return lambda p: np.max([f(p)] + [-g(p) for g in gs], 0)


def blend(k, *fs):
    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            e = g(p)
            h = np.clip(.5 + .5 * (e - d) / k, 0, 1)
            d = e * (1 - h) + d * h - k * h * (1 - h)
        return d
    return f


def _matrix(x, y, z):
    x, y, z = map(math.radians, (x, y, z))
    a = np.array(((1, 0, 0), (0, math.cos(x), -math.sin(x)), (0, math.sin(x), math.cos(x))))
    b = np.array(((math.cos(y), 0, math.sin(y)), (0, 1, 0), (-math.sin(y), 0, math.cos(y))))
    c = np.array(((math.cos(z), -math.sin(z), 0), (math.sin(z), math.cos(z), 0), (0, 0, 1)))
    return b @ a @ c


def _op(op, what):
    if isinstance(what, Part):
        return what.moved(op)
    if isinstance(what, (list, tuple)):
        return [_op(op, w) for w in what]
    return op(what)


def at(x, y, z, what):
    d = np.array((x, y, z), float)[:, None]
    return _op(lambda f: lambda p: f(p - d), what)


def turn(x, y, z, what):
    """Turned about z, then x, then y, in degrees."""
    m = _matrix(x, y, z).T
    return _op(lambda f: lambda p: f(m @ p), what)


def sized(k, what):
    return _op(lambda f: lambda p: f(p / k) * (k if not getattr(f, "paint", 0) else 1), what)


def facing(what, yaw=14, pitch=-12, roll=0):
    """Held up: what lies in x and y is turned to the eye, all but a little so that its thickness shows."""
    return turn(0, 45 + yaw, 0, turn(-30 - pitch, 0, 0, turn(0, 0, roll, what)))


# ---- the picture -----------------------------------------------------------------------------
def _noise(p, s, seed=0):
    q = np.floor(p * s).astype(np.int64)
    h = (q[0] * 73856093 ^ q[1] * 19349663 ^ q[2] * 83492791 ^ seed * 2654435761) & 0xffffffff
    h = (h ^ (h >> 13)) * 1274126177 & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffff) / 65535


def _extent(parts):
    g = np.linspace(-2.4, 2.4, 56)
    p = np.array(np.meshgrid(g, g, g, indexing="ij")).reshape(3, -1)
    p = p[:, np.min([q.f(p) for q in parts], 0) < .05]
    x, y = RIGHT @ p, UP @ p
    return x.min(), x.max(), y.min(), y.max()


def draw(parts, fill=1.0, n=SIZE, ss=4, gain=8.5):
    """RGBA, n by n. `fill` is how much of the picture the thing takes up."""
    parts = _flat(parts)
    x0, x1, y0, y1 = _extent(parts)
    room = (n - 2) * fill
    k = max(x1 - x0, y1 - y0) / room                # units to a pixel; one pixel all round is the outline's
    s = ((np.arange(n * ss) + .5) / ss - n / 2) * k
    X, Y = np.meshgrid(s + (x0 + x1) / 2, -s + (y0 + y1) / 2)
    o = RIGHT[:, None] * X.ravel() + UP[:, None] * Y.ravel() + NEAR[:, None] * 4
    N = o.shape[1]
    t, live = np.zeros(N), np.arange(N)
    hit = np.zeros(N, bool)
    for _ in range(110):
        d = np.min([q.f(o[:, live] - NEAR[:, None] * t[live]) for q in parts], 0)
        hit[live[d < .004]] = True
        t[live] += np.maximum(d, .003) * .85
        live = live[(d >= .004) & (t[live] < 8)]
        if not len(live):
            break
    H = np.flatnonzero(hit)
    p = o[:, H] - NEAR[:, None] * t[H]
    ds = np.array([q.f(p) for q in parts])
    who = ds.argmin(0)

    def f(q):
        return np.min([a.f(q) for a in parts], 0)
    e = .012
    nv = sum(np.array(v)[:, None] * f(p + e * np.array(v)[:, None]) for v in ((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)))
    nv /= np.maximum(_len(*nv), 1e-9)
    sq = nv * nv
    light = sq[1] * np.where(nv[1] > 0, 1.0, .42) + sq[2] * np.where(nv[2] > 0, .80, .5) + sq[0] * np.where(nv[0] > 0, .58, .7)
    w = 1.6 * k                                     # about a pixel and a half: worn edges and dark corners
    edge = np.clip(1 + f(p - nv * w) / w, 0, 1)
    dark = np.clip(1 - f(p + nv * 2.2 * w) / (2.2 * w), 0, 1)
    half = nv[0] * -.10 + nv[1] * .86 + nv[2] * .50
    tone = np.zeros(len(H))
    for i, q in enumerate(parts):
        m = who == i
        if not m.any():
            continue
        c = (len(q.ramp) - 1) / 2
        v = c + (gain * (light[m] - .90) + 1.6 * edge[m] - 2.6 * dark[m]) * (0 if q.glow else 1) * len(q.ramp) / 9
        v = v + q.glow + (q.tone(p[:, m]) if callable(q.tone) else q.tone) + q.rough * (_noise(p[:, m], q.scale) - .5)
        tone[m] = v + q.shine * np.clip(half[m], 0, 1) ** 24
    return _pixels(parts, n, ss, H, who, tone, t, k)


def _flat(parts):
    out = []
    for q in parts:
        out += [q] if isinstance(q, Part) else _flat(q)
    return out


def _pixels(parts, n, ss, H, who, tone, t, k):
    """Each pixel is of the material that most of it shows, in one of its tones; then edges, and a dark line all round."""
    mats = list({id(q.ramp): q.ramp for q in parts}.values())
    of = np.array([next(i for i, r in enumerate(mats) if r is q.ramp) for q in parts])
    cell = (H // (n * ss)) // ss * n + (H % (n * ss)) // ss
    count = np.zeros((len(mats), n * n))
    total = np.zeros((len(mats), n * n))
    np.add.at(count, (of[who], cell), 1)
    np.add.at(total, (of[who], cell), tone)
    depth = np.full(n * n, 0.0)
    np.add.at(depth, cell, t[H])
    full = count.sum(0)
    on = full >= ss * ss * .5
    depth = np.where(on, depth / np.maximum(full, 1), 99).reshape(n, n)
    best = count.argmax(0)
    v = total[best, np.arange(n * n)] / np.maximum(count[best, np.arange(n * n)], 1)
    v, on, best = v.reshape(n, n), on.reshape(n, n), best.reshape(n, n)
    jump = np.zeros((n, n))                         # what lies behind is darker along the edge of what stands before it
    for ax, st in ((0, 1), (0, -1), (1, 1), (1, -1)):
        near = np.roll(depth, st, ax)
        jump = np.maximum(jump, np.clip((depth - near) / k / 4 - .5, 0, 1) * (near < 90) * on)
    v = v - 1.7 * jump
    out = np.zeros((n, n, 4), np.uint8)
    rgb = [np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in r]) for r in mats]
    for m, r in enumerate(rgb):
        w = on & (best == m)
        out[w, :3] = r[np.clip(np.round(v[w]), 0, len(r) - 1).astype(int)]
        out[w, 3] = 255
    return outlined(out)


def outlined(a):
    """A dark line round it, of the colour it touches, so that it stands out on a grey slot and on snow alike."""
    n = a.shape[0]
    on = a[..., 3] > 0
    acc, cnt = np.zeros((n, n, 3)), np.zeros((n, n))
    for ax, st in ((0, 1), (0, -1), (1, 1), (1, -1)):
        s, w = np.roll(on, st, ax).copy(), np.roll(a, st, ax)
        if ax == 0:
            s[0 if st == 1 else -1] = False
        else:
            s[:, 0 if st == 1 else -1] = False
        acc += w[..., :3] * s[..., None]
        cnt += s
    ring_ = ~on & (cnt > 0)
    a[ring_, :3] = (acc[ring_] / cnt[ring_][:, None] * .20 + (5, 5, 7)).astype(np.uint8)
    a[ring_, 3] = 255
    return a
