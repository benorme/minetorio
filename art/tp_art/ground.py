"""Ground tiles, 16x16, tileable, three variants each. Marks are placed as
small clusters, so the ground stays quiet under the machines."""
from .paint import Face, _hash


def _blobs(f, m, tone, n, seed, shapes):
    for i in range(n):
        x, y = _hash(seed, i, 1) % 16, _hash(seed, i, 2) % 16
        for dx, dy in shapes[_hash(seed, i, 3) % len(shapes)]:
            f.set((x + dx) % 16, (y + dy) % 16, (m, tone))


CLOD = [((0, 0), (1, 0)), ((0, 0), (1, 0), (0, 1)), ((0, 0), (1, 0), (2, 0), (1, 1))]
BLADE = [((0, 0), (0, 1)), ((0, 0), (1, 1)), ((0, 0), (0, 1), (1, 1))]
RIPPLE = [((0, 0), (1, 0), (2, 0), (3, 1)), ((0, 1), (1, 0), (2, 0)), ((0, 0), (1, 0))]


def _cracks(f, m, tone, n, seed):
    """Thin drying cracks that wander and wrap."""
    for i in range(n):
        x, y = _hash(seed, i, 4) % 16, _hash(seed, i, 5) % 16
        for k in range(6 + _hash(seed, i, 6) % 6):
            f.set(x % 16, y % 16, (m, tone))
            step = _hash(seed, i, k, 7) % 5
            x, y = x + (step < 3), y + (step > 1) - 2 * (step == 0) * (i % 2)


def earth(v):
    f = Face(16, 16, ("earth", 2))
    _blobs(f, "earth", 1, 10, 10 + v, CLOD)
    _blobs(f, "earth", 3, 4, 20 + v, CLOD)
    _cracks(f, "earth", 0, 2, 30 + v)
    return f


def turf(v):
    """Dead grass thinning to dirt."""
    f = Face(16, 16, ("earth", 2))
    _blobs(f, "earth", 1, 7, 45 + v, CLOD)
    _blobs(f, "scrub", 1, 16, 40 + v, BLADE)
    _blobs(f, "scrub", 2, 12, 50 + v, BLADE)
    _blobs(f, "scrub", 3, 3, 60 + v, BLADE[:1])
    return f


def sand(v):
    f = Face(16, 16, ("sand", 2))
    _blobs(f, "sand", 1, 7, 70 + v, RIPPLE)
    _blobs(f, "sand", 3, 3, 80 + v, RIPPLE)
    _blobs(f, "earth", 3, 1, 85 + v, CLOD[:1])
    return f


FLAGS = {   # flagstone layouts on an 8-cell grid: (x, y, w, h) in texels
    0: ((0, 0, 8, 6), (8, 0, 8, 9), (0, 6, 8, 10), (8, 9, 8, 7)),
    1: ((0, 0, 10, 8), (10, 0, 6, 8), (0, 8, 6, 8), (6, 8, 10, 8)),
    2: ((0, 0, 6, 10), (6, 0, 10, 6), (6, 6, 10, 10), (0, 10, 6, 6)),
}


def path(v):
    """Worn setts sunk in dirt."""
    f = Face(16, 16, ("earth", 1))
    for i, (x, y, w, h) in enumerate(FLAGS[v]):
        t = 1 + _hash(v, i, 5) % 2
        f.rect(x, y, w - 1, h - 1, ("stone", t))
        f.rect(x, y + h - 2, w - 1, 1, ("stone", t - 1))
        f.set(x, y, ("earth", 1)), f.set(x + w - 2, y + h - 2, ("earth", 1))
    _blobs(f, "dust", 1, 3, 95 + v, CLOD)
    return f


def concrete(v):
    """A poured slab, nearly clean. Any variant may land anywhere, so no mark
    is pale or strong enough to be picked out as a repeat."""
    f = Face(16, 16, ("conc", 1))
    for i in range(2):
        f.set(2 + _hash(v, i, 130) % 11, 2 + _hash(v, i, 131) % 11, ("conc", 0))
    if v == 1:                                      # hairline crack off one joint
        x, y = 11, 15
        for k in range(5):
            f.set(x, y, ("conc", 0))
            x, y = x - (_hash(k, 141) % 3 == 0), y - 1
    if v == 2:                                      # a little pitting by the joint
        for x, y in ((3, 12), (4, 13), (6, 13), (12, 4)):
            f.set(x, y, ("conc", 0))
    f.rect(0, 15, 16, 1, ("conc", 0))
    f.rect(15, 0, 1, 16, ("conc", 0))
    return f


CRACK = [((0, 0), (1, 1), (2, 1), (3, 2)), ((0, 0), (0, 1), (1, 2)), ((0, 1), (1, 1), (2, 0))]


def rock(v):
    f = Face(16, 16, ("basalt", 2))
    _blobs(f, "basalt", 3, 6, 90 + v, CLOD)
    _blobs(f, "basalt", 1, 6, 100 + v, CRACK)
    _cracks(f, "basalt", 0, 1, 105 + v)
    return f


def shallows(v):
    f = Face(16, 16, ("water", 1))
    _blobs(f, "water", 0, 5, 110 + v, RIPPLE)
    _blobs(f, "water", 2, 3, 120 + v, RIPPLE)
    _blobs(f, "earth", 1, 3, 125 + v, CLOD)
    return f


def _crust(v):
    """Distance to the nearest join between plates of cooled crust. Seeds near
    the edge are shared, so cracks carry on from any variant to any other."""
    seeds = [(0, 4), (15, 12), (8, 0)] + [[(7, 9)], [(9, 8)], []][v]
    out = []
    for y in range(16):
        row = []
        for x in range(16):
            d = sorted((min(abs(x - a), 16 - abs(x - a)) ** 2 + min(abs(y - b), 16 - abs(y - b)) ** 2) ** .5 for a, b in seeds)
            row.append(d[1] - d[0])
        out.append(row)
    return out


def lava(v):
    """Black crust over melt: only the joins are alight, and dully."""
    f, c = Face(16, 16, ("basalt", 1)), _crust(v)
    _blobs(f, "basalt", 2, 7, 150 + v, CLOD)
    _blobs(f, "basalt", 0, 5, 155 + v, CLOD)
    for y in range(16):
        for x in range(16):
            if c[y][x] < 1.1:                       # most joins have skinned over
                live = _hash(x // 5, y // 5, v, 161) % 5 < 2
                f.set(x, y, ("glow", 1 if live and c[y][x] < .5 else 0) if live else ("scale", 0))
    return f


def lava_glow(v):
    """The emissive layer: the alight texels of `lava` and nothing else."""
    f = lava(v)
    f.px = [[t if t[0] == "glow" else None for t in row] for row in f.px]
    return f


def space(v):
    """The void round a platform: black, a dim star or two, often none."""
    f = Face(16, 16, ("coal", 0))
    for x, y, t in (((3, 12, ("gun", 3)),), ((11, 4, ("gun", 2)), (6, 9, ("frost", 1))), ())[v]:
        f.set(x, y, t)
    return f


GROUND = {"bare_earth": earth, "turf": turf, "sand": sand, "stone_path": path, "concrete": concrete,
          "rock": rock, "shallows": shallows,
          "lava": lava, "open-space": space}


def textures():
    out = {"%s_%d" % (n, v): fn(v) for n, fn in GROUND.items() for v in range(3)}
    out.update({"lava_%d_glow" % v: lava_glow(v) for v in range(3)})
    return out
