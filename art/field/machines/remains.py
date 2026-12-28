"""What the big animals leave: a demolisher's broken rings on Vulcanus, a stomper's empty shell on Gleba.

A demolisher dies ring by ring, and each of its forty rings leaves a heap a little over a step from the last, so a heap is
small change: a few slabs of its back, fallen in on the rock it had swallowed. The black blades in there are wolframite.
The stomper is five-sided as a sea urchin is, and so is its shell: thin lime, set with knobs in rows, its spines dropped."""
import math
from body import around, facet, grain, hull, limb, lit, minus, plus, ring, speck, unit
from machines.demolishers import BIG, MEDIUM, SMALL, flap, plate
from growth import tone
from kit import Model
from painters import h01
from rock import Piece, boulder, cloud, lay, stone_look, turned
from shapes import _cross, _dot

P = 32


# ---- a demolisher ----------------------------------------------------------------------------
RUBBLE = stone_look("lavastone", 5, cracks=.09, edge=1.4, k=-1.2, foot=("ash", 4))


class Set:
    """Where a thing drawn upright about 0, 0, 0 has come to lie."""

    def __init__(self, at, yaw=0, tip=0, about=0):
        self.at, self.axes = at, [n for n, _ in turned([((1, 0, 0), 0), ((0, 1, 0), 0), ((0, 0, 1), 0)], yaw, tip, about)]

    top = 0                                         # of all that was put anywhere since it was last set to nothing

    def out(self, p):
        q = tuple(self.at[k] + sum(p[i] * self.axes[i][k] for i in range(3)) for k in range(3))
        Set.top = max(Set.top, q[1])
        return q

    def way(self, n):
        return tuple(sum(n[i] * self.axes[i][k] for i in range(3)) for k in range(3))

    def own(self, p):
        q = minus(p, self.at)
        return tuple(_dot(q, a) for a in self.axes)

    def skin(self, look):
        """`look(q, p, n, e)`: q is the place as it was before it fell."""
        return lambda p, n, e: look(self.own(p), p, n, e)


def rib(b, put, w, h, l, first, last, n, size, seed, wing=0, boss=False):
    """A stretch of a ring's back, from `first` to `last` of the way over it: horn outside, ribbed within, broken off at its ends."""
    outside, thick = plate(-l, l, seed, size=size, crust=.12), 5.5 * size

    def at(f, wide=1.0):
        a = math.pi * (f - .5) * .98
        x, y = math.sin(a), math.cos(a)
        return w * wide * math.copysign(abs(x) ** (2 / 2.4), x), h * wide * y ** (2 / 2.4)

    def within(q, p, m, e):
        row = (q[2] / (5.5 * size)) % 1
        return tone("scale", -2.3 + .9 * lit(m) + 1.3 * (grain(q, 6 * size, seed) - .5) + (1.1 if row < .35 else 0) - (1.0 if q[2] < -l * .6 else 0))
    cuts = [first + (last - first) * i / n for i in range(n + 1)]
    k = 1 - thick / h
    for f, g in zip(cuts, cuts[1:]):
        (x0, y0), (x1, y1), (u0, v0), (u1, v1) = at(f, .92), at(g, .92), at(f, 1.03), at(g, 1.03)
        q = [(x0, y0, -l), (u0, v0, l), (u1, v1, l), (x1, y1, -l)]
        mid = (x0 + x1) / 2, (y0 + y1) / 2, 0
        facet(b, [put.out(p) for p in q], put.skin(lambda q, p, m, e: outside(q, m, e)), put.way(_normal(q, mid)))
        q = [(x * k, y * k, z) for x, y, z in q]
        facet(b, [put.out(p) for p in q], put.skin(within), put.way(_normal(q, tuple(-c for c in mid))))
    for z, s in ((l, 1.03), (-l, .92)):             # its thickness, before and behind
        arc = [at(f, s) for f in cuts]

        def rim(q, p, m, e, arc=arc):               # all that is not inside the inner facets
            beyond = any((u - x) * (q[1] - k * y) - (v - y) * (q[0] - k * x) > -.5 for (x, y), (u, v) in zip(arc, arc[1:]))
            return tone("scale", .8 * lit(m) - .1 + 1.2 * (speck(q, 3) - .5)) if beyond else None
        facet(b, [put.out((x, y, z)) for x, y in arc] + [put.out((x * k, y * k, z)) for x, y in ((arc[-1], arc[0]) if last - first < .5 else ())], put.skin(rim), put.way((0, 0, 1 if z > 0 else -1)))
    for f, toward in ((first, -1), (last, 1)):      # and where it broke
        if .06 < f < .94:
            (x, y), (u, v) = at(f, .92), at(f, 1.03)
            q = [(x, y, -l), (u, v, l), (u * k, v * k, l), (x * k, y * k, -l)]
            facet(b, [put.out(p) for p in q], put.skin(lambda q, p, m, e: tone("scale" if grain(q, 3, 5) > .4 else "basalt", .3 + 1.6 * (speck(q, 4) - .5))), put.way(_normal(q, (toward * math.cos(math.pi * (f - .5)), -toward * math.sin(math.pi * (f - .5)), 0))))
    for side in range(wing):                        # the wing it carried there
        s = 1 if last > .9 else -1
        q = [(s * w * .97, h * .40, -l * .8), (s * w * 1.42, h * .22, -l * .4), (s * w * 1.6, h * .10, l * .7), (s * w * 1.45, h * .16, l), (s * w * 1.0, h * .38, l * .9)]
        facet(b, [put.out(p) for p in q], put.skin(lambda q, p, m, e: flap()(q, m, e)), put.way(unit((s * .5, .86, 0))), both=True)
    if boss:
        x, y = at(first + (last - first) * .36)
        o = plus(put.out((x, y, l * .2)), put.way(unit((x, y, 0))), -2 * size)
        up = put.way(unit((x, y, 0)))
        hull(b, around(o, (8.5 * size, 8.5 * size, 8.5 * size), [up] + [unit(plus(up, r, 1.5)) for r in ring(5, 0)]) + [(tuple(-c for c in up), -_dot(up, o))], lambda p, n, e: outside(put.own(p), n, e), lambda n: _dot(n, up) > 0)


def tusk(p, q, size):
    """A horn or a spine that has dropped off: grain along it, dark and rough where it was rooted, worn pale to the point."""
    way, long = unit(minus(q, p)), math.dist(p, q)

    def skin(x, n, e):
        d = minus(x, p)
        f = _dot(d, way) / long
        across = plus(d, way, -f * long)
        t = 1.0 * n[1] - 1.5 + 2.2 * f + 1.6 * (grain(plus(across, way, f * long / 7), size * .5, 3) - .5) + .6 * (speck(x, 3) - .5)
        return tone("basalt" if f < .10 + .06 * speck(across, 2) else "scale", t - (1.2 if (f * 9 + .15 * grain(x, size, 5)) % 1 < .12 and f < .7 else 0))
    return skin


def blade(c, x, y, z, r, seed, tip, about):
    """A blade of wolframite: black, bright only where the light runs down a cleavage."""
    def look(p, n, e, up, s):
        k = p[0] * 1.3 + p[2] * .7 + .16 * p[1]
        return tone("wolfram", -.5 + 1.6 * n[1] + (2.6 if k % 6 < 1 and speck((p[0], p[1] / 5, p[2]), s) > .35 else 0) + 1.5 * (speck(p, s) - .5) + (1.0 if e < .8 and speck(p, s + 1) > .5 else 0))
    planes = [((1, 0, 0), r * .20), ((-1, 0, 0), r * .20), ((0, 0, 1), r * .46), ((0, 0, -1), r * .40), ((.5, 1, .9), r * 1.05), ((0, -1, 0), r)]
    return Piece((c + x, y, c + z), turned(planes, 70 * seed, tip, about), look, seed)


def heap(name, tiles, at, *, boss=False, horned=False):
    """A broken ring of the size `at`."""
    c, g = 16 * tiles, at / SMALL                   # the smallest is about three and a half tiles across
    w, h, l = 42 * g, 45 * g, 20 * g

    def one(m, v):
        Set.top = 0
        s = 60 * tiles + 7 * v
        p = m.part("heap%d" % v)
        main = [Piece((c + (4, 0, -4)[v] * g, 1 * g, c + (3, 0, 6)[v] * g), turned(boulder(27 * g, 12 * g, 22 * g, s, 6, .8, 2, .2), 40 * v), RUBBLE, s)]
        for i in range(2):                          # what it had eaten
            b, d = (.4, 3.1)[i] + 1.7 * v, (4 + 5 * i) * g
            main.append(blade(c, d * math.cos(b) + (main[0].at[0] - c), (10 - 2 * i) * g, d * math.sin(b) + (main[0].at[2] - c), (15 - 3 * i) * g, s % 5 + i, 18 + 14 * i, 57 * b))
        lay(p, main, least=50, shows=16)

        def put(x, y, z, yaw=0, tip=0, about=0):
            return Set((c + x * g, y * g, c + z * g), yaw, tip, about)
        if v == 0:                                  # one side of the ring still stands, the other lies before it
            rib(p, put(0, -3, -6, 14, 9, 80), w, h, l, 0, .68, 4, g, s, wing=1, boss=boss)
            rib(p, put(26, -19, 24, 40, 24, 20), w * .9, h * .8, l * .9, .36, .72, 2, g, s + 3)
        elif v == 1:                                # split down its back, the halves fallen apart
            rib(p, put(-8, -6, 4, -10, 15, 176), w, h, l, 0, .46, 3, g, s, wing=1, boss=boss)
            rib(p, put(12, -5, -8, 12, 27, 8), w, h, l, .55, 1, 3, g, s + 1, wing=1)
        else:                                       # over on its side
            rib(p, put(4, 13, 14, 25, 74, 262), w, h * .95, l, .04, .80, 4, g, s, boss=boss)
        if horned:
            q, r = put((34, -36, 30)[v], 5, (-22, -26, -22)[v], (30, 120, 60)[v], 82, (140, 60, 250)[v]), 7.5 * g
            ends = q.out((0, 0, 0)), q.out((4 * g, 46 * g, 0))
            limb(p, *ends, r, .8, tusk(*ends, 7 * g), n=5, keep=lambda n: n[1] > -.8)
        m.solid[v] = [round(w * (1.5, 1.7, 1.6)[v]), round(Set.top)]
    m = Model(name, (tiles, tiles), "variant", overhang=True, res=P, contact=0)
    m.variants = 3
    m.by_shape(range(3), one)
    return m


# ---- a stomper -------------------------------------------------------------------------------
WIDE, NARROW = math.radians(46), math.radians(26)   # the plates of a sea urchin stand in five wide rows and five narrow ones between them


def shell(name, tiles, r, *, spines=0, seed=1):
    """An empty shell, `r` texels in radius, sunk a little askew, one side of it stove in."""
    cx, cz = tiles[0] * 16, tiles[1] * 16
    H, size = r * 1.10, r / 52

    def one(m, v):
        Set.top = 0
        s = seed + 13 * v
        put = Set((cx, -r * .12, cz), 0, 6 + 4 * v, 360 * h01(s, 1, 9))
        edges, a = [], 0
        for i in range(10):
            edges.append(a)
            a += (WIDE, NARROW)[i % 2]
        stove = 2                                   # the wide row that is broken in
        out = edges[stove] + WIDE / 2 + .2 * (v - .5)
        hole = r * .96 * math.cos(out), H * (.42, .55)[v], r * .96 * math.sin(out)

        def gone(q):                                # below 1 is what has broken away
            return math.dist(q, hole) / (r * (.60, .54)[v]) + .55 * (cloud(q, 11 * size, s) - .5) + .3 * (cloud(q, 4 * size, s + 1) - .5)

        def wall(i, inside=False):
            mid = edges[i] + (WIDE, NARROW)[i % 2] / 2

            def look(q, p, n, e):
                a = (math.atan2(q[2], q[0]) - mid + math.pi) % math.tau - math.pi
                far = math.hypot(q[0], q[2])
                u, w, near = a * far / size, math.hypot(q[1], r - far) / size, abs(a / ((WIDE, NARROW)[i % 2] / 2))
                g = gone(q)
                if g < 1:
                    return None
                t = 1.3 * n[1] - .3 + 1.0 * (grain(q, 9 * size, s) - .5) + .7 * (speck(p, s) - .5)
                if inside:
                    return tone("urchin", t - 2.4 + (.9 if near > .86 else 0) - .8 * (w % 7 < 1))
                if p[1] < 2.5 + 7 * speck(p, s + 4) ** 3 + 8 * (cloud(p, 9, s + 4) - .4):
                    return tone("humus", t * .6 + .9)
                t -= max(0, 1.6 - p[1] / (9 * size))     # damp has crept up it
                if g < 1.05:
                    return tone("urchin", t + 1.7)  # the break is white
                k = max(.45, far / r)
                if i % 2:                           # pores for its feet, in pairs
                    pore = w % 3.4 < 1.2 and .30 < near < .86 and round(abs(u) * 1.2 + w / 3.4) % 3
                    return tone("urchinfoot", t + (-2.0 if pore else .3 if near < .2 else 0))
                row = math.floor(w / 7)
                for x, big in ((7.2 * k, 1.0), (13.5 * k, .62)):    # knobs, each a pale bead in a sunk ring
                    d = math.hypot(abs(u) - x, w - 7 * row - 3.5) / big
                    if d < 1.1:
                        return tone("urchin", t + 2.6)
                    if d < 2.4:
                        return tone("urchin", t + .7)
                    if d < 3.2:
                        return tone("urchin", t - 1.7)
                if near < .05 or w % 7 < .8:
                    return tone("urchin", t - 1.0)
                return tone("urchin", t)
            return put.skin(look)
        body = m.part("shell%d" % v)
        tiers = ((.92, 0), (1.0, .38), (.70, .82), (.20, 1.0))
        for i in range(10):
            a, b = edges[i], edges[i] + (WIDE, NARROW)[i % 2]
            facing = math.cos((a + b) / 2 - out)
            for k, ((r0, y0), (r1, y1)) in enumerate(zip(tiers, tiers[1:])):
                low, high = (a, b), (b, a)
                if k == 2:                          # by the top the narrow rows have run out
                    if i % 2:
                        continue
                    low, high = (a - NARROW / 2, a, b, b + NARROW / 2), (b + NARROW / 2, a - NARROW / 2)
                q = [(f * r * math.cos(w), y * H, f * r * math.sin(w)) for f, y, ws in ((r0, y0, low), (r1, y1, high)) for w in ws]
                if k == 2:                          # and the corner between two of them lies on the straight line across
                    f = math.cos(NARROW / 2)
                    q[0], q[3] = [(x * f, y, z * f) for x, y, z in (q[0], q[3])]
                mid = tuple(sum(x[j] for x in q) / len(q) for j in range(3))
                n = _normal([q[0], q[-3 if k < 2 else 3], q[-1]], (mid[0], .4 * r * (k == 2), mid[2]))
                if min(gone(p) for p in (*q, mid)) > .95 or max(gone(p) for p in (*q, mid)) > 1:
                    facet(body, [put.out(p) for p in q], wall(i), put.way(n))
                if facing < -.2:                    # what is seen through the hole
                    facet(body, [put.out(p) for p in q], wall(i, True), put.way(tuple(-c for c in n)))
        top = [(.205 * r * math.cos(edges[i] - NARROW / 2), H * .998, .205 * r * math.sin(edges[i] - NARROW / 2)) for i in range(0, 10, 2)]
        facet(body, [put.out(p) for p in top], put.skin(lambda q, p, n, e: tone("urchin", -4.4) if math.hypot(q[0], q[2]) < r * (.13 + .03 * speck(p, 2)) else tone("urchin", .6 + 1.2 * (speck(p, 5) - .5))), put.way((0, 1, 0)))
        floor = [put.out((.93 * r * math.cos(a), 0, .93 * r * math.sin(a))) for a in edges]
        facet(body, [(x, .5, z) for x, _, z in floor], lambda p, n, e: tone("humus", -.8 + 1.8 * (grain(p, 9 * size, s) - .5) + .9 * (speck(p, s) - .5)), (0, 1, 0))
        for i in range(2):                          # what broke out of it
            b, d, w = out + (.30, -.34)[i], r * (1.16, 1.02)[i], r * (.24, .17)[i]
            o = Set((cx + d * math.cos(b), w * .14, cz + d * math.sin(b)), 57 * b, 17, 70 + 150 * i)
            q = [(w * k * math.cos(g), 0, w * k * math.sin(g)) for g, k in ((0, 1.1), (1.2, .8), (2.4, 1.0), (4.2, .9))]
            facet(body, [o.out(p) for p in q], lambda p, n, e, i=i: tone("urchin", .2 + 1.6 * (grain(p, 5, i) - .5) + (1.2 if e < 1 else -1.2 if (p[0] + p[2]) % (7 * size) < 1 else 0)), o.way((0, 1, 0)))
        for i in range(spines):                     # and the clubs it stood on
            b = out + (.80, -.85, 2.5)[i] + .3 * v
            d, long = r * (1.18, 1.14, 1.16)[i], r * (.95, .8, .7)[i]
            p = (cx + d * math.cos(b) - long / 2 * math.sin(b), 4 * size, cz + d * math.sin(b) + long / 2 * math.cos(b))
            q = (p[0] + long * math.sin(b), 1.6 * size, p[2] - long * math.cos(b))
            limb(body, p, q, 4.4 * size, 1.4 * size, tusk(p, q, 5 * size), n=5, keep=lambda n: n[1] > -.4)
        m.solid[v] = [round(r * 1.62), round(Set.top)]
    m = Model(name, tiles, "variant", overhang=True, res=P, contact=0)
    m.variants = 2
    m.by_shape(range(2), one)
    return m


def _normal(q, toward):
    n = unit(_cross(minus(q[1], q[0]), minus(q[2], q[0])))
    return n if _dot(n, toward) > 0 else tuple(-c for c in n)


MODELS = {
    "small-demolisher-corpse": lambda: heap("small-demolisher-corpse", 4, SMALL),
    "medium-demolisher-corpse": lambda: heap("medium-demolisher-corpse", 6, MEDIUM, boss=True),
    "big-demolisher-corpse": lambda: heap("big-demolisher-corpse", 7, BIG, horned=True),
    "small-stomper-shell": lambda: shell("small-stomper-shell", (4, 3), 48, seed=3),
    "medium-stomper-shell": lambda: shell("medium-stomper-shell", (5, 4), 66, spines=1, seed=5),
    "big-stomper-shell": lambda: shell("big-stomper-shell", (7, 6), 90, spines=3, seed=8)}
