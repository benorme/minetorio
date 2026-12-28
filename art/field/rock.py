"""Broken rock as solids with flat faces: one quad for each face that shows.

A piece is what several planes leave of space: `(normal, distance)`, seen from the piece's own middle. Every face is
a flat sheet, cut to its outline, so a stone of a dozen faces is a dozen quads and has no crate in it. Its drawing is
taken from the place in space, so layers and cracks run on round the edges. What lies in the ground or inside another
piece is left out, and a face of which nothing shows is no quad."""
import math
from growth import jit, tone
from kit.paint import Paint
from painters import h01, noise
from shapes import _cross, _dot, sheet

OUT = .62                                           # how far a face runs past its edge, so that no slit shows


def unit(v):
    n = math.sqrt(_dot(v, v)) or 1
    return tuple(a / n for a in v)


def cloud(p, size, s):
    """Smooth noise in space, 0 to 1."""
    x, y, z = (a / size + 300 for a in p)
    i, j, k = math.floor(x), math.floor(y), math.floor(z)
    u, v, w = (a * a * (3 - 2 * a) for a in (x - i, y - j, z - k))

    def layer(m):
        a, b, c, d = (h01(i + q, j + r + 57 * m, s) for r in (0, 1) for q in (0, 1))
        return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v
    return layer(k) * (1 - w) + layer(k + 1) * w


def area(poly):
    c = [0, 0, 0]
    for a, b in zip(poly[1:], poly[2:]):
        q = _cross([a[k] - poly[0][k] for k in range(3)], [b[k] - poly[0][k] for k in range(3)])
        c = [c[k] + q[k] for k in range(3)]
    return math.sqrt(_dot(c, c)) / 2


class Piece:
    def __init__(self, at, planes, look, seed=0):
        self.at, self.look, self.seed = at, look, seed
        self.planes = [(unit(n), d) for n, d in planes]

    def holds(self, p, by=.0):
        q = [p[k] - self.at[k] for k in range(3)]
        return all(_dot(n, q) <= d - by for n, d in self.planes)

    def simplest(self, least):
        """Without the cuts that make a face smaller than `least`: such a face would cost a quad and leave a hole if left out.
        A cut stays if the stone would run out into a needle without it."""
        def reach():
            ps = [p for _, q in self.faces() for p in q]
            return max((max(p[k] for p in ps) - min(p[k] for p in ps) for k in range(3)), default=0)
        far, stays = 1.35 * reach(), set()
        while True:
            a, n = min(((area(q), n) for n, q in self.faces() if n[1] > -.75 and n not in stays), default=(least, None))
            if a >= least or len(self.planes) < 6:
                return self
            before = self.planes
            self.planes = [p for p in before if p[0] != n]
            if reach() > far:
                self.planes = before
                stays.add(n)

    def faces(self):
        """[(normal, corners)], in the model's own coordinates."""
        out = []
        for i, (n, d) in enumerate(self.planes):
            t = unit(_cross((0, 1, 0) if abs(n[1]) < .9 else (0, 0, 1), n))
            u = _cross(n, t)
            c = [a * d for a in n]
            poly = [tuple(c[k] + 400 * (a * t[k] + b * u[k]) for k in range(3)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for j, (m, e) in enumerate(self.planes):
                if j == i or not poly:
                    continue
                new = []
                for a, b in zip(poly, poly[1:] + poly[:1]):
                    da, db = _dot(m, a) - e, _dot(m, b) - e
                    if da <= 0:
                        new.append(a)
                    if (da < 0 < db) or (db < 0 < da):
                        f = da / (da - db)
                        new.append(tuple(a[k] + f * (b[k] - a[k]) for k in range(3)))
                poly = new
            if len(poly) > 2:
                out.append((n, [tuple(p[k] + self.at[k] for k in range(3)) for p in poly]))
        return out


def lay(part, pieces, floor=0, among=(), least=24, shows=7, under=False):
    """Draw `pieces` into a part. What is under `floor` or within another piece, or one of `among`, is left out.
    `least` is the smallest face a stone may have, `shows` the fewest texels worth a quad.
    `under`: with the faces that look down."""
    count = 0
    for piece in pieces:
        piece.simplest(least)
    for piece in pieces:
        rest = [q for q in (*pieces, *among) if q is not piece]
        for n, poly in piece.faces():
            if n[1] < -.75 and not under:           # seen from below only
                continue
            if abs(n[1]) < .9:
                u = unit([(k == 1) - n[1] * n[k] for k in range(3)])
            else:
                u = unit([-(k == 2) + n[2] * n[k] for k in range(3)])
            t = _cross(u, n)
            flat = [(_dot(p, t), _dot(p, u)) for p in poly]
            depth = _dot(poly[0], n)
            if sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(flat, flat[1:] + flat[:1])) < 0:
                flat = flat[::-1]
            edges = []
            for (ax, ay), (bx, by) in zip(flat, flat[1:] + flat[:1]):
                l = math.hypot(bx - ax, by - ay)
                if l > 1e-6:
                    edges.append((-(by - ay) / l, (bx - ax) / l, (ay * (bx - ax) - ax * (by - ay)) / -l, (bx - ax) / l))
            x0, y1 = math.floor(min(a for a, _ in flat) - .4), math.ceil(max(b for _, b in flat) + .4)
            w, h = math.ceil(max(a for a, _ in flat) + .4) - x0, y1 - math.floor(min(b for _, b in flat) - .4)
            px, used = {}, []
            for j in range(h):
                for i in range(w):
                    a, b = x0 + i + .5, y1 - j - .5
                    near = min(((e[0] * a + e[1] * b + e[2]), e[3]) for e in edges)
                    if near[0] < -OUT:
                        continue
                    p = tuple(a * t[k] + b * u[k] + depth * n[k] for k in range(3))
                    if p[1] < floor - .6 or any(q.holds(p, .8) for q in rest):
                        continue
                    px[i, j] = piece.look(p, n, near[0], -near[1], piece.seed)       # the last: 1 at an upper edge, -1 at a lower
                    used.append((i, j))
            if len(used) < shows:
                continue
            i0, i1, j0, j1 = min(i for i, _ in used), max(i for i, _ in used) + 1, min(j for _, j in used), max(j for _, j in used) + 1
            w, h = i1 - i0, j1 - j0
            a, b = x0 + (i0 + i1) / 2, y1 - (j0 + j1) / 2
            C = [a * t[k] + b * u[k] + (depth - .5) * n[k] for k in range(3)]

            def fn(f, px=px, i0=i0, j0=j0):
                for y in range(f.h):
                    for x in range(f.w):
                        f.set(x, y, px.get((x + i0, y + j0)))
            sheet(part, C, t, u, w, h, Paint(fn), raw=True)
            count += 1
    return count


# ---- shapes of stone -------------------------------------------------------------------------
def turned(planes, yaw=0, tip=0, about=0):
    """The planes turned about the upright by `yaw`, then tipped by `tip` toward `about`, all in degrees."""
    a, b, c = math.radians(yaw), math.radians(tip), math.radians(about)
    ax = (math.sin(c), 0, -math.cos(c)) if tip else (0, 1, 0)
    out = []
    for n, d in planes:
        x, y, z = n
        x, z = x * math.cos(a) + z * math.sin(a), z * math.cos(a) - x * math.sin(a)
        if tip:
            v, k = (x, y, z), _dot(ax, (x, y, z))
            q = _cross(ax, v)
            x, y, z = (v[i] * math.cos(b) + q[i] * math.sin(b) + ax[i] * k * (1 - math.cos(b)) for i in range(3))
        out.append(((x, y, z), d))
    return out


def boulder(rx, ry, rz, seed, sides=6, lean=.22, chips=3, uneven=.22, turn=None):
    """An angular stone, rx, ry, rz from middle to face: broken along joints, with corners knocked off."""
    out = [((.1 * (h01(seed, 1, 7) - .5), 1, .3 * (h01(seed, 2, 7) - .5)), ry), ((0, -1, 0), ry)]
    turn = h01(seed, 3, 7) * math.tau if turn is None else turn
    for i in range(sides):
        a = turn + math.tau * (i + .55 * (h01(seed, i, 8) - .5)) / sides
        n = math.cos(a), lean * (2.2 * h01(seed, i, 9) - .5), math.sin(a)
        out.append((n, math.hypot(rx * n[0], rz * n[2]) * (1 - uneven * h01(seed, i, 10))))
    for i in range(chips):
        a = turn + math.tau * (i + .6 * h01(seed, i, 11)) / chips
        n = unit((math.cos(a), .75 + .7 * h01(seed, i, 12), math.sin(a)))
        out.append((n, math.sqrt((rx * n[0]) ** 2 + (ry * n[1]) ** 2 + (rz * n[2]) ** 2) * (1.0 - .16 * h01(seed, i, 13)) * .97))
    return out


def prism(r, up, down, seed, n=6, slope=.12, uneven=.16, turn=None):
    """A column with n sides, its head broken a little aslant. With `turn` one side faces there, and the opposite one away
    from it, both just `r` from the middle, so that columns can stand side by side without a gap."""
    a0 = h01(seed, 4, 7) * math.tau if turn is None else turn
    out = [((slope * 2 * (h01(seed, 5, 7) - .5), 1, slope * 2 * (h01(seed, 6, 7) - .5)), up), ((0, -1, 0), down)]
    for i in range(n):
        joint = turn is not None and i % 3 == 0
        a = a0 + math.tau * (i + .35 * (h01(seed, i, 8) - .5) * (not joint)) / n
        out.append(((math.cos(a), 0, math.sin(a)), r * (1 - uneven * h01(seed, i, 9) * (not joint))))
    return out


# ---- what stone looks like -------------------------------------------------------------------------
def lit(n, s):
    """Steps of tone for a face. Rocks and cliffs are turned, so nothing here may know north from south: the game darkens a
    side by where it faces, and this adds what its six directions cannot tell, the slope, and that no two faces are alike."""
    x, y, z = map(abs, n)
    has = (1.0 if n[1] > 0 else .5) if y >= max(x, z) else .7
    return 8.5 * (.64 + .30 * n[1] - .9 * has) + 1.8 * (h01(round(n[0] * 50), round(n[2] * 50 + n[1] * 7), s + 40) - .5)


def stone_look(m, grain=5.0, beds=0, bed=None, cracks=.05, edge=1.5, k=0.0, cover=None, foot=None, slope=(.12, .05), seam=None):
    """A look for `lay`. `beds` is the height of the layers that run through it, `bed` a second material for some of them;
    `cover` (material, share) lies on what faces up; `foot` (material, height) is what the ground leaves on it;
    `seam` (share, texels) are cracks that give light."""
    def look(p, n, e, up, s):
        y = p[1] + slope[0] * p[0] + slope[1] * p[2]
        q, fine = cloud(p, grain, s), cloud(p, 1.8, s + 1)
        t, mat = k + lit(n, s) + 2.6 * (q - .5) + 1.7 * (fine - .5) + jit(math.floor(p[0] * 7), math.floor(p[1] * 7 + p[2] * 13), s, .9), m
        if beds:
            row = (y + 2.2 * cloud(p, 14, s + 2)) / beds
            r, i = row % 1 * beds, math.floor(row)
            t += 1.3 * (h01(i, 3, 17) - .5)
            if bed and h01(i, 4, 17) < .3:
                mat = bed
            if r < .9 and abs(n[1]) < .8:
                t -= 2.0
            elif r < 1.9 and abs(n[1]) < .8:
                t += .7
        if seam and abs(cloud(p, 9, s + 5) - .5) < seam[0]:
            g = seam[1]
            return g[min(len(g) - 1, int(h01(math.floor(p[0] * 3), math.floor(p[1] * 3 + p[2]), s) ** 1.6 * len(g)))]
        if abs(cloud(p, 9, s + 5) - .5) < cracks * .5:
            t -= 2.2
        if e < 1.1:
            t += edge * (1 if up > .2 else -.3) * (.5 + cloud(p, 3, s + 6))       # broken edges are fresh and pale
        if cover and n[1] > .35 and cloud(p, 8, s + 7) * .7 + fine * .3 < cover[1] * min(1, n[1] + .25):
            mat, t = cover[0], .2 + 1.6 * (fine - .5) + jit(math.floor(p[0] * 9), math.floor(p[2] * 9), s, 1.6) + (n[1] < .8) * -.8
        if foot and p[1] < foot[1] * (.35 + 1.1 * cloud(p, 4, s + 8)):
            mat, t = foot[0], -.6 + 1.6 * (fine - .5)
        elif p[1] < 2.2:
            t -= 1.2
        return tone(mat, t)
    return look
