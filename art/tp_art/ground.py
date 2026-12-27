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


def earth(v):
    f = Face(16, 16, ("earth", 2))
    _blobs(f, "earth", 1, 9, 10 + v, CLOD)
    _blobs(f, "earth", 3, 6, 20 + v, CLOD)
    _blobs(f, "stone", 1, 1, 30 + v, CLOD[:1])
    return f


def turf(v):
    f = Face(16, 16, ("moss", 1))
    _blobs(f, "moss", 0, 9, 40 + v, BLADE)
    _blobs(f, "moss", 2, 13, 50 + v, BLADE)
    _blobs(f, "moss", 3, 3, 60 + v, BLADE[:1])
    return f


def sand(v):
    f = Face(16, 16, ("sand", 2))
    _blobs(f, "sand", 1, 6, 70 + v, RIPPLE)
    _blobs(f, "sand", 3, 6, 80 + v, RIPPLE)
    return f


FLAGS = {   # flagstone layouts on an 8-cell grid: (x, y, w, h) in texels
    0: ((0, 0, 8, 6), (8, 0, 8, 9), (0, 6, 8, 10), (8, 9, 8, 7)),
    1: ((0, 0, 10, 8), (10, 0, 6, 8), (0, 8, 6, 8), (6, 8, 10, 8)),
    2: ((0, 0, 6, 10), (6, 0, 10, 6), (6, 6, 10, 10), (0, 10, 6, 6)),
}


def path(v):
    f = Face(16, 16, ("lime", 0))
    for i, (x, y, w, h) in enumerate(FLAGS[v]):
        t = 1 + _hash(v, i, 5) % 2
        f.rect(x, y, w - 1, h - 1, ("lime", t))
        f.rect(x, y, w - 1, 1, ("lime", t + 1))
        f.set(x + 2 + i, y + h // 2, ("lime", t - 1))
    return f


def concrete(v):
    f = Face(16, 16, ("stone", 2))
    f.rect(0, 15, 16, 1, ("stone", 1))
    f.rect(15, 0, 1, 16, ("stone", 1))
    for i in range(2 + v):
        x, y = 3 + _hash(v, i, 8) % 10, 3 + _hash(v, i, 9) % 10
        f.set(x, y, ("stone", 1))
    return f


GROUND = {"bare_earth": earth, "turf": turf, "sand": sand, "stone_path": path, "concrete": concrete}


def textures():
    return {"%s_%d" % (n, v): fn(v) for n, fn in GROUND.items() for v in range(3)}
