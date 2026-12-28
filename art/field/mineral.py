"""Broken rock and ore: pieces drawn from above on a sheet that repeats, and lumps to stand on it.

A piece is a small landscape: `form(dx, dy)` gives its height at a place, or None outside it. Light falls from the
north-west, so what faces it is pale, what faces away is dark, and a shadow lies along its south-east foot."""
import math
from kit.paint import Face, Paint
from painters import h01, noise
from growth import jit, tone
from palette import PALETTE

SIDE = 256                                          # a sheet is 8 by 8 tiles, as Minecraft's chunks are


def polygon(r, n, seed, long=1.0, turn=None, uneven=.3):
    """The outline of a broken piece, as half-planes: [(cos, sin, distance)]."""
    turn = h01(seed, 1, 5) * math.tau if turn is None else turn
    out = []
    for i in range(n):
        a = math.tau * i / n + (h01(seed, i, 6) - .5) * 1.6 / n
        d = r * (1 - uneven + uneven * h01(seed, i, 7))
        d *= math.hypot(math.cos(a) * long, math.sin(a) / long) if long != 1 else 1
        out.append((math.cos(a + turn), math.sin(a + turn), d))
    return out


def slab(r, seed, n=6, long=1.0, bevel=2.0, high=3.0, turn=None, dip=.25):
    """A flat-topped piece with chamfered edges, tipped a little."""
    sides, a = polygon(r, n, seed, long, turn), h01(seed, 3, 5) * math.tau

    def form(x, y):
        e = min(d - x * c - y * s for c, s, d in sides)
        return None if e < 0 else high * min(1, (e + .4) / bevel) + dip * (x * math.cos(a) + y * math.sin(a))
    return form


def knob(r, high=None):
    """A round nodule."""
    def form(x, y):
        q = (x * x + y * y) / r / r
        return None if q >= 1 else (high or r) * math.sqrt(1 - q)
    return form


def ridge(r, wide, turn, high=2.5):
    """A long crystal lying down, a crest along its middle."""
    c, s = math.cos(turn), math.sin(turn)

    def form(x, y):
        u, v = x * c + y * s, -x * s + y * c
        w = wide * (1 if abs(u) < r - wide else (r - abs(u)) / wide)
        return None if abs(u) > r or abs(v) > w else high * (1 - abs(v) / max(.5, w))
    return form


def cobble(r, seed, high=None, rough=.35):
    """A weathered stone: rounded, uneven, a little flat on top."""
    sides = polygon(r, 7, seed, 1 + .35 * h01(seed, 9, 5))

    def form(x, y):
        e = min(d - x * c - y * s for c, s, d in sides) + (noise(x + 40, y + 40, 4, seed) - .5) * r * rough
        return None if e < 0 else (high or r * .7) * min(1, (e / (r * .55)) ** .6)
    return form


class Sheet:
    """Pieces and dust on a square that repeats, for every step from nearly gone to rich.
    A piece keeps its place through all the steps in which it lies there: mining only takes them away."""

    def __init__(self, covers, dusts, side=SIDE):
        self.side, self.covers, self.dusts = side, covers, dusts
        self.layers, self.dust_ = [], None

    def dust(self, fn):
        """fn(x, y) -> (texel, rank): grit between the pieces, laid where its rank is under the step's share."""
        n = self.side
        self.dust_ = [[fn(x, y) for x in range(n)] for y in range(n)]

    def piece(self, x, y, reach, form, look, rank, k=0.0, shade=1.5, shadow=None):
        """look(x, y, h) -> (material, step) before light, in the piece's own coordinates."""
        n, cells = self.side, []
        R = math.ceil(reach) + 1
        for j in range(-R, R + 1):
            for i in range(-R, R + 1):
                h = form(i, j)
                if h is None:
                    continue
                west, north = form(i - 1, j), form(i, j - 1)
                east, south = form(i + 1, j), form(i, j + 1)
                g = (h - west if west is not None else h * .7) + (h - north if north is not None else h * .7)
                g -= (h - east if east is not None else h * .7) + (h - south if south is not None else h * .7)
                m, t, *glow = look(i, j, h)
                lit = (m, t, *glow) if glow else tone(m, t + k + max(-3.2, min(2.6, g * .5 * shade)))
                cells.append(((int(x) + i) % n, (int(y) + j) % n, lit))
        self.layers.append((rank, cells, shadow, [((a + 1) % n, (b + 1) % n) for a, b, _ in cells] if shadow else ()))

    def draw(self, step, rich=None):
        n, cover = self.side, self.covers[step]
        px = [[None] * n for _ in range(n)]
        for y in range(n):
            for x in range(n):
                t, rank = self.dust_[y][x]
                if rank < self.dusts[step]:
                    px[y][x] = t
        for rank, cells, shadow, under in self.layers:
            if rank < cover:
                for a, b in under:
                    px[b][a] = shadow
                for a, b, t in cells:
                    px[b][a] = t
        return px

    def face(self, across=3):
        """All steps on one drawing, `across` to a row, poorest first."""
        n, steps = self.side, len(self.covers)
        f = Face(n * across, n * -(-steps // across), pal=PALETTE)
        for s in range(steps):
            for y, row in enumerate(self.draw(s)):
                f.px[s // across * n + y][s % across * n:s % across * n + n] = row
        return f


def places(side, gap, seed, jitter=.8):
    """Spots on a repeating square, about `gap` apart, in a drawing order that shows no rows."""
    n = max(1, round(side / gap))
    g = side / n
    out = [((i + .5 + (j % 2) * .5 + jitter * (h01(i, j, seed) - .5)) * g % side, (j + .5 + jitter * (h01(i, j, seed + 1) - .5)) * g % side, h01(i, j, seed + 2), i * 97 + j) for j in range(n) for i in range(n)]
    return sorted(out, key=lambda p: h01(int(p[3]), 5, seed + 3))


def tiled(x, y, size, s, side=SIDE):
    """Smooth noise that repeats with the sheet, both ways."""
    n = side // size
    x, y = x / size, y / size
    i, j = math.floor(x), math.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    p, q = (h01(i % n, r % n, s) * (1 - u) + h01((i + 1) % n, r % n, s) * u for r in (j, j + 1))
    return p * (1 - v) + q * v


def rank_of(x, y, own, seed, share=.5):
    """When a piece goes as its tile is mined out: by chance, but neighbours about together."""
    return own * (1 - share) + tiled(x, y, 32, seed) * share


# ---- lumps -----------------------------------------------------------------------------
def rock_face(m, seed, k=0.0, grain=3.0, bands=0, band=None, cracks=.35, glow=None, rim=1.2):
    """The side of a lump: planes that catch the light differently, a pale upper edge, a dark foot. `bands` draws layers of
    `band` through it; `glow` is (share, material): seams that give light."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = noise(x, y, grain, seed)
                t = k + 2.2 * (q - .5) + jit(x, y, seed, .9)
                if y == 0:
                    t += rim
                if f.h > 4 and y > f.h - 2:
                    t -= 1.3
                mat = m
                if bands and (y + round(1.6 * noise(x, 1, 7, seed + 2))) % bands == 0:
                    mat = band or m
                    t -= 0 if band else 1.4
                if cracks and abs(noise(x, y, 5, seed + 3) - .5) < cracks * .09:
                    t -= 1.8
                if glow and abs(noise(x, y, 4, seed + 4) - .5) < glow[0]:
                    f.set(x, y, (glow[1], (h01(x, y, seed) > .3) + (h01(x, y, seed + 1) > .7) + (h01(x, y, seed + 2) > .93), 1))
                else:
                    f.set(x, y, tone(mat, t))
    return Paint(fn)


def topped(m, seed, k=.9, **kw):
    """The same seen from above: lit, with a pale edge to the north-west."""
    side = rock_face(m, seed, k, **{**kw, "rim": 0, "bands": 0})        # layers show at the sides

    def fn(f):
        side(f)
        for i in range(f.w):
            f.step(i, 0, 1)
            f.step(i, f.h - 1, -1)
        for j in range(f.h):
            f.step(0, j, 1)
            f.step(f.w - 1, j, -1)
    return Paint(fn)
