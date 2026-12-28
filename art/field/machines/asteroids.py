"""What flies at a platform: four kinds of rock, in five sizes from the piece one can catch to the one that ends it.

Metallic is an iron meteorite, black from no fire but its own age, thumbed all over with pits, bright where it has broken.
Carbonic is a heap of rubble that holds together by habit, two lobes that once met. Oxide is dirty ice, in long shards.
Promethium is dark stone split open on a bed of crystals, the only one with a light in it, and a faint one.
A kind is known by its outline, whatever its size; a size has more of everything and is not the smaller one blown up.
They stand round their middle and tumble about an axis of their own, so nothing about them is up or down."""
import math
from body import around, facet, grain, hull, limb, lit, minus, plus, speck, unit
from growth import tone
from kit.model import Model, anim
from painters import h01

SIZES = ("chunk", "small", "medium", "big", "huge")
TILES = {"chunk": 1, "small": 1, "medium": 2, "big": 4, "huge": 9}
RADIUS = {"chunk": 7, "small": 14, "medium": 28, "big": 58, "huge": 66}        # pixels; the huge ones are drawn at half size
HALF = 2                                            # and stand twice as large
CLUSTER = (3, 3, 5, 7, 9)                           # crystals in the hollow of a promethium one, by size
FACETS = {"chunk": 9, "small": 13, "medium": 17, "big": 22, "huge": 26}


def sphere(n, seed, rough=.35):
    """Directions spread over a ball, none quite where it should be."""
    out = []
    for i in range(n):
        y = 1 - 2 * (i + .5) / n
        a = i * 2.399963 + seed + rough * 2 * (h01(i, seed, 3) - .5)
        y = max(-.98, min(.98, y + rough * (h01(i, seed, 4) - .5) * 1.6 / math.sqrt(n)))
        r = math.sqrt(1 - y * y)
        out.append((r * math.cos(a), y, r * math.sin(a)))
    return out


def stone(c, r, n, seed, dent=.12, power=2.0, turn=None):
    """A lump: planes round an egg, each pushed in by a chance of its own."""
    return [(d, k - dent * min(r) * h01(i, seed, 9)) for i, (d, k) in enumerate(around(c, r, sphere(n, seed), power))]


def hidden(others):
    """Leaves out facets that end up inside another lump."""
    def inside(p):
        return any(all(sum(a * b for a, b in zip(n, p)) <= d - .5 for n, d in o) for o in others)
    return inside


def covered(poly, inside):
    """Whether nothing of a facet shows: looked at on a net of points out to its very edge."""
    a = [sum(p[k] for p in poly) / len(poly) for k in range(3)]
    for p, q in zip(poly, poly[1:] + poly[:1]):
        for i in range(5):
            e = [u + (v - u) * i / 5 for u, v in zip(p, q)]
            if not all(inside([u + (v - u) * k / 4 for u, v in zip(a, e)]) for k in range(5)):
                return False
    return True


def lump(b, planes, skin, others=()):
    """A hull less the facets that lie wholly inside the others."""
    from body import cut_by
    inside = hidden(others)
    planes = [(unit(n), d) for n, d in planes]
    for (n, _), poly in zip(planes, cut_by(planes)):
        if poly and not covered(poly, inside):
            facet(b, poly, skin, n)


# ---- skins -----------------------------------------------------------------------------
def pits(p, n, scale, seed):
    """How deep in a thumb mark a place is, and which way its side falls: 0 outside, 1 in the middle."""
    best = 0, 0
    q = [v / scale for v in p]
    base = [math.floor(v) for v in q]
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for k in (-1, 0, 1):
                c = base[0] + i, base[1] + j, base[2] + k
                s = c[0] * 7 + c[2] * 131 + seed
                m = c[0] + h01(s, c[1], 1), c[1] + h01(s, c[1], 2), c[2] + h01(s, c[1], 3)
                d = math.dist(m, q) / (.45 + .3 * h01(s, c[1], 4))
                if 1 - d > best[0]:
                    best = 1 - d, q[1] - m[1]
    return best


def iron(size, seed, broken=()):
    s = {"chunk": 5, "small": 7, "medium": 11, "big": 17, "huge": 19}[size]

    def skin(p, n, e):
        t = .9 * lit(n) + 1.0 * (grain(p, 9, seed) - .5) + .6 * (speck(p, seed) - .5) - .3
        if any(sum(a * b for a, b in zip(n, d)) > .97 for d in broken):     # a fresh break: bright, with the lattice showing
            w = (p[0] + p[1] * .6) % 7 < 1 or (p[2] - p[1] * .6) % 7 < 1
            return tone("meteor", t + 1.8 - .7 * w * (grain(p, 6, seed + 3) > .45))
        d, y = pits(p, n, s, seed)
        if d > .12:
            return tone("meteor", t - 1.0 - .8 * d - 1.3 * (y > .12) + 1.1 * (y < -.2))
        return tone("meteor", t + (.9 if e < .9 or 0 < d < .12 else .1))
    return skin


def rubble(size, seed, k=0.0):
    s = {"chunk": 3, "small": 4, "medium": 6, "big": 9, "huge": 10}[size]

    def skin(p, n, e):
        d, y = pits(p, n, s, seed)
        t = k + .8 * lit(n) + 1.3 * (grain(p, 12, seed) - .5) + .9 * (speck(p, seed) - .5) - .2
        if d > .3:                                          # a boulder half sunk in the dust
            return tone("chondrite", t + 1.9 + 1.2 * (y > .1) - 1.0 * (y < -.2))
        return tone("chondrite", t + .7 - .9 * (0 < d < .1))
    return skin


def ice(size, seed, k=0.0):
    def skin(p, n, e):
        t = k + .9 * lit(n) + 1.0 * (grain(p, 10, seed) - .5) + .4 * (speck(p, seed) - .5)
        v = abs(grain((p[0] * .5, p[1], p[2] * .7), 13, seed + 4) - .5)
        if e < 1.1:
            return tone("space ice", t + 1.3)
        if v < .03:
            return tone("space ice", t + 1.5)
        if grain(p, 6, seed + 8) > .70:                     # rust and dust frozen in
            return tone("rufous", t * .4 + .3)
        return tone("space ice", t - .5)
    return skin


def crystal(a, b, seed=0):
    L = math.dist(a, b)

    def skin(p, n, e):
        k = math.dist(p, a) / L
        t = -2.6 + 3.3 * k + .8 * lit(n) + .5 * (speck(p, seed) - .5) + (.8 if e < .8 else 0)
        return tone("promethium", t)
    return skin


def matrix(size, seed, cut=None):
    s = {"chunk": 4, "small": 5, "medium": 8, "big": 12, "huge": 13}[size]

    def skin(p, n, e):
        t = .9 * lit(n) + 1.3 * (grain(p, s, seed) - .5) + .7 * (speck(p, seed) - .5)
        if cut and sum(a * b for a, b in zip(n, cut)) > .97:                 # the hollow: a crust, then druse
            if e < s * .35:
                return tone("matrix", t + 1.2 - 1.5 * (e > s * .22))
            return tone("promethium" if speck(p, 6) > .86 else "matrix", -2.3 + 1.5 * grain(p, 3, seed + 2) + .5 * lit(n))
        v = abs(grain(p, s * 1.6, seed + 5) - .5)
        return tone("promethium", -1.6) if v < .012 else tone("matrix", t - .2)
    return skin


# ---- the four kinds --------------------------------------------------------------------
def rock(kind, size):
    n = TILES[size]
    name = "%s-asteroid-chunk" % kind if size == "chunk" else "%s-%s-asteroid" % (size, kind)
    m = Model(name, (n, n), overhang=True, res=32)
    r, c, g, k = RADIUS[size], (n * 16, 0, n * 16), FACETS[size], SIZES.index(size)
    seed = {"metallic": 11, "carbonic": 23, "oxide": 37, "promethium": 53}[kind] + 5 * k
    axis = unit((h01(seed, 1) - .5, .4 + h01(seed, 2), h01(seed, 3) - .5))
    turn = anim("spin", c, axis, "work", scale=360, rate=round(.16 / (1 + k), 3))
    b = m.part("rock", anim=turn)
    b.lod = "near"
    f = m.part("far", anim=turn)
    f.lod = "far"
    at = lambda x, y, z: (c[0] + r * x, c[1] + r * y, c[2] + r * z)      # noqa: E731
    if kind == "metallic":
        # blunt on one side and drawn out on the other, as if it had flown like that for a long time
        breaks = [unit(d) for d in ((.9, .3, .4), (-.5, -.2, .9), (.1, .9, -.5))[:max(0, k - 1)]]
        main = stone(c, (r, r * .74, r * .82), g, seed, .1) + [(d, sum(a * v for a, v in zip(d, c)) + r * .62) for d in breaks]
        lumps = [stone(at(-.62, .1, -.34), (r * .5, r * .44, r * .5), 11, seed + 1), stone(at(.42, -.3, .5), (r * .5, r * .38, r * .46), 11, seed + 2)][:max(0, k - 2)]
        skin = iron(size, seed, breaks)
        solids, few = [(main, skin)] + [(x, skin) for x in lumps], [(stone(c, (r, r * .74, r * .82), 8, seed, .05), skin)]
    elif kind == "carbonic":
        skin = rubble(size, seed)
        lobes = [stone(at(-.34, -.06, 0), (r * .66, r * .62, r * .64), g - 3, seed), stone(at(.52, .16, .08), (r * .46, r * .44, r * .47), max(8, g - 7), seed + 1)]
        spots = ((-.7, .42, .3), (.1, .42, -.38), (-.2, -.5, .5), (.75, .5, .2), (-.86, -.2, -.42), (.2, -.36, -.5), (-.42, .58, -.2), (.56, -.26, .42))
        lobes += [stone(at(*p), (r * .20, r * .15, r * .19), 9, seed + 2 + i, .05, 2.4) for i, p in enumerate(spots[:(0, 0, 3, 5, 8)[k]])]
        solids, few = [(x, skin) for x in lobes], [(stone(at(-.34, -.06, 0), (r * .66, r * .62, r * .64), 7, seed), skin), (stone(at(.52, .16, .08), (r * .46, r * .44, r * .47), 6, seed + 1), skin)]
    elif kind == "oxide":
        # shards: six-sided columns that grew through each other, snapped off at a slant
        shards = [((.15, .95, .28), 1.0, .40, 0), ((-.85, .30, .42), .84, .32, .1), ((.62, -.35, .70), .80, .30, -.1), ((-.25, .55, -.80), .74, .27, .1), ((.80, .55, -.25), .66, .24, 0), ((-.5, -.75, -.42), .62, .24, 0)]
        solids = []
        for i, (d, long_, wide, off) in enumerate(shards[:(1, 2, 3, 5, 6)[k]]):
            solids.append((prism(at(off, off, 0), unit(d), r * long_ * (1 if k else .95), r * wide * (1.25 if k < 2 else 1), seed + i), ice(size, seed + i)))
        few = [(prism(at(off, off, 0), unit(d), r * long_, r * wide * 1.1, seed + i, 4), ice(size, seed + i)) for i, (d, long_, wide, off) in enumerate(shards[:(1, 2, 3, 3, 3)[k]])]
    else:
        cut = unit((.35, .62, .70))
        lie = sum(a * v for a, v in zip(cut, c)) + r * .18
        half = stone(c, (r * .96, r * .9, r * .94), g, seed, .1) + [(cut, lie)]
        skin = matrix(size, seed, cut)
        solids, few = [(half, skin)], [(stone(c, (r * .96, r * .9, r * .94), 8, seed, .05) + [(cut, lie)], skin)]
        mid = plus(c, cut, r * .12)
        u = unit((cut[1], -cut[0], 0))
        w = (cut[1] * u[2] - cut[2] * u[1], cut[2] * u[0] - cut[0] * u[2], cut[0] * u[1] - cut[1] * u[0])
        for i in range(CLUSTER[k]):
            a, q = i * 2.4 + seed, .62 * math.sqrt((i + .3) / CLUSTER[k])
            foot = plus(plus(mid, u, r * q * math.cos(a)), w, r * q * math.sin(a))
            lean = unit(plus(cut, minus(foot, mid), .9 / r))
            tip = plus(foot, lean, r * (.72 - .42 * q + .16 * h01(i, seed)))
            for part, sides in ((b, 4),) + (((f, 3),) if i < 3 else ()):
                # a square column that comes to a point near its end, as quartz does
                wide = r * (.075 + .05 * h01(i, seed, 7))
                neck = plus(foot, minus(tip, foot), .74)
                limb(part, foot, neck, wide * .92, wide, crystal(foot, tip, i), n=sides)
                limb(part, neck, tip, wide, wide * .06, crystal(foot, tip, i), n=sides)
    for i, (planes, skin) in enumerate(solids):
        lump(b, planes, skin, [o for j, (o, _) in enumerate(solids) if j != i])
    for i, (planes, skin) in enumerate(few):
        lump(f, planes, skin, [o for j, (o, _) in enumerate(few) if j != i])
    return m


def prism(c, d, long_, wide, seed, n=6):
    """A column through c along d: n sides, and at each end two slants."""
    u = unit((d[1], -d[0], 0) if abs(d[2]) < .9 else (0, d[2], -d[1]))
    w = (d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0])
    out = [tuple(math.cos(a) * x + math.sin(a) * y for x, y in zip(u, w)) for a in (math.tau * i / n for i in range(n))]
    planes = [(o, sum(a * b for a, b in zip(o, c)) + wide * (.82 + .3 * h01(i, seed))) for i, o in enumerate(out)]
    for s, k in ((1, 1.0), (-1, .62)):
        for i, q in ((0, .9), (n // 2 + 1, .35)):
            o = unit(tuple(s * a + q * b for a, b in zip(d, out[i])))
            planes.append((o, sum(a * b for a, b in zip(o, plus(c, d, s * long_ * k * .82)))))
    return planes


KINDS = ("metallic", "carbonic", "oxide", "promethium")
MODELS = {("%s-asteroid-chunk" % k if s == "chunk" else "%s-%s-asteroid" % (s, k)): (lambda k=k, s=s: rock(k, s)) for k in KINDS for s in SIZES}
