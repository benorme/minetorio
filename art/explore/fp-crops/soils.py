"""Four planting soils, one tile each. Red laterite for the banana, black volcanic
gravel for the prickly pear; each laid in ridges with a drip line, or given over to
what is let grow under the crop.

Every variant is drawn from the kinds of its four corners (code = north-west 1,
north-east 2, south-west 4, south-east 8). What lies on a corner is fixed by that
corner, and what crosses an edge by the two corners at its ends, so any two tiles
that share an edge always meet, and no two variants repeat side by side by rule."""
import math
from kit import Model
from brush import draw, h01, jit

N = 32


def tnoise(x, y, cells, s):
    """Smooth noise that repeats every tile, so it runs on across any edge."""
    a, b = x / N * cells, y / N * cells
    i, j = math.floor(a), math.floor(b)
    u, v = a - i, b - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    h = lambda p, q: h01(p % cells, q % cells, s)                     # noqa: E731
    return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v


def spots(seed, code, r, corner=1, edge=1, inner=2):
    """Patches (x, z, radius) spread evenly over the tile and its edges."""
    nw, ne, sw, se = (code >> k & 1 for k in range(4))
    out = []

    def one(key, x0, x1, z0, z1):
        a, b, q = (h01(key, seed, j) for j in (1, 2, 3))
        out.append((x0 + (x1 - x0) * a, z0 + (z1 - z0) * b, r * (.45 + .95 * q)))
    for i in range(corner):
        for k, x, z in ((nw, 0, 0), (ne, N, 0), (sw, 0, N), (se, N, N)):
            one(100 + 10 * i + k, x - 4, x + 4, z - 4, z + 4)
    for i in range(edge):
        for a, b, z in ((nw, ne, 0), (sw, se, N)):
            one(200 + 10 * i + 2 * a + b, 10, 22, z - 5, z + 5)
        for a, b, x in ((nw, sw, 0), (ne, se, N)):
            one(300 + 10 * i + 2 * a + b, x - 5, x + 5, 10, 22)
    for i in range(inner):
        one(400 + 10 * i + 100 * code, 8, 24, 8, 24)
    return out


def cover(x, y, ps, seed, rough=3.0):
    """How deep inside a patch a texel lies, negative outside."""
    best = max(r - math.hypot(x + .5 - a, y + .5 - b) for a, b, r in ps)
    return best + rough * (tnoise(x, y, 8, seed) - .5) + rough * .6 * (tnoise(x, y, 16, seed + 1) - .5)


def lump(x, y, ps):
    """Clods and stones: lit on the near-north side, shaded on the other. None off them."""
    for a, b, r in ps:
        dx, dy = x + .5 - a, y + .5 - b
        if dx * dx + dy * dy * 1.4 < r * r:
            return 1.5 if dy + .4 * dx < -r * .15 else -.3
        if dx * dx + (dy - 1) ** 2 * 1.4 < r * r:
            return -1.8
    return None


def bed(x, y, code, depth):
    """Two ridges to a tile, running west to east, crumbled at their edges."""
    y = y + 2.2 * (tnoise(x, y, 6, 71) - .5)
    v = (y + .5 - 8) / 16 * math.tau
    return depth * (math.cos(v) + .35 * math.sin(v))


def grit(x, y, code, a):
    return jit(x, y, code, a) + a * 1.1 * (tnoise(x, y, 11, 5) - .5)


def drip(x, y):
    """One line to a tile, a dripper to every block; the ground under each is wet."""
    if y == 11:
        return "hose", 1.6 if x % 16 == 8 else .2 + .4 * (x % 2)
    if y == 12 and x % 16 not in (7, 8, 9):
        return "shadow", 0
    q = math.hypot((x % 16) - 8, (y - 13) * 1.3)
    return ("wet", 0) if q < 2.9 else None


def laterite(code):
    clods = spots(11, code, 1.6, 1, 2, 5)

    def fn(x, y, f):
        k = bed(x, y, code, 1.15) + grit(x, y, code, 1.5) + (lump(x, y, clods) or 0)
        d = drip(x, y)
        if d and d[0] == "hose":
            return d
        return "laterite", k + (0 if not d else -1.1 if d[0] == "shadow" else -1.7)
    return draw(fn)


def mulched(code):
    mats, trash, clods = spots(21, code, 6.6), spots(31, code, 3.2, 0, 1, 1), spots(11, code, 1.5, 1, 1, 3)

    def fn(x, y, f):
        d = cover(x, y, mats, 21, 4.5)
        if d > 0:                                                     # living mulch: a creeping legume
            if d > 1.5 and h01(x, y, code + 3) > .993:
                return "straw", 3
            return "clover", 4.2 * (tnoise(x, y, 16, 7) - .5) + 1.0 * (tnoise(x, y, 8, 9) - .5) + jit(x, y, 5, 1.6) - (1.7 if d < .9 else 0)
        q = cover(x, y, trash, 31, 4.0)
        if q > 0:                                                     # torn banana leaf, left where it fell
            return ("straw", (.6 if (x + 3 * y) % 5 < 2 else -1.2) + jit(x, y, 9, 1.0)) if (x + 3 * y) % 5 < 4 else ("humus", -1.5)
        k = bed(x, y, code, .5) + grit(x, y, code, 1.5) + (lump(x, y, clods) or 0) - (1.2 if d > -1.3 else 0)
        return ("humus", k + .7) if tnoise(x, y, 8, 41) + .35 * h01(x, y, 6) > .62 else ("laterite", k - 1.5)
    return draw(fn)


def ash(code):
    stones = spots(41, code, 1.35, 1, 1, 4)

    def fn(x, y, f):
        k = bed(x, y, code, .95) + jit(x, y, code, 2.4)                # loose cinders, not earth
        d = drip(x, y)
        if d and d[0] == "hose":
            return "hose", d[1] - 1.8
        s = lump(x, y, stones)
        if s is not None and s > -1:
            return "pumice", s * .9 - 1.1
        return "ash", k + (s or 0) + (0 if not d else -1.0 if d[0] == "shadow" else -1.6)
    return draw(fn)


def lichened(code):
    mats, sed, stones = spots(51, code, 6.6), spots(61, code, 3.0, 1, 0, 1), spots(41, code, 1.35, 1, 1, 3)

    def fn(x, y, f):
        q = cover(x, y, sed, 61, 6.0)
        if q > 0:                                                     # stonecrop, red where the ground is poor
            return "sedum", 3.6 * (tnoise(x, y, 16, 17) - .5) + jit(x, y, 8, 1.4) - (1.5 if q < .9 else 0)
        d = cover(x, y, mats, 51, 4.5)
        if d > 0:                                                     # foam lichen, the first thing to take on lava
            return "lichen", 3.4 * (tnoise(x, y, 16, 27) - .5) + 1.2 * (tnoise(x, y, 8, 19) - .5) + jit(x, y, 6, 1.6) - (1.6 if d < .9 else 0)
        s = lump(x, y, stones)
        if s is not None and s > -1:
            return "pumice", s * .8 - 1.8
        return "ash", bed(x, y, code, .5) + jit(x, y, code, 2.2) - .4 + (s or 0) - (1.2 if max(q, d) > -1.3 else 0)
    return draw(fn)


def soil(name, top, edge):
    m = Model(name, (1, 1), "variant", res=32, contact=0)
    m.variants = 16
    m.part("edge").box((0, 0, 0), (N, 1, N), draw(lambda x, y, f: (edge, -1.4 + jit(x, 0, 3))), only=("north", "south", "east", "west"), solid=False).raw = True
    for code in range(16):
        m.part("top%d" % code, shapes=[code]).box((0, 0, 0), (N, 1, N), top(code), only=("up",), solid=False).raw = True
    return m


def models():
    return [soil("artificial-yumako-soil", laterite, "laterite"), soil("overgrowth-yumako-soil", mulched, "humus"),
            soil("artificial-jellynut-soil", ash, "ash"), soil("overgrowth-jellynut-soil", lichened, "ash")]
