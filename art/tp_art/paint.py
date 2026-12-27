"""Pixel painter. A `Paint` draws on a `Face` of any size; add paints to layer
them: `plate("iron") + rivets() + vent(4, 3, 8, 5)`.

Stamp positions count from the top-left of the face. None centres the stamp on
that axis and a negative number counts from the right or bottom edge.
"""


class Face:
    def __init__(self, w, h, fill=None):
        self.w, self.h = w, h
        self.px = [[fill] * w for _ in range(h)]

    def set(self, x, y, texel):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = texel

    def rect(self, x, y, w, h, texel):
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.set(i, j, texel)

    def step(self, x, y, d):
        if 0 <= x < self.w and 0 <= y < self.h and self.px[y][x]:
            r, t = self.px[y][x]
            self.px[y][x] = (r, max(0, min(3, t + d)))

    def crop(self, x, y, w, h):
        f = Face(w, h)
        f.px = [row[x:x + w] for row in self.px[y:y + h]]
        return f

    def key(self):
        return (self.w, self.h, tuple(map(tuple, self.px)))


class Paint:
    def __init__(self, fn):
        self.fn = fn

    def __call__(self, face):
        self.fn(face)
        return face

    def __add__(self, other):
        return Paint(lambda f: (self.fn(f), other.fn(f)))


def _pos(v, size, full):
    if v is None:
        return (full - size) // 2
    return full + v - size + 1 if v < 0 else v


def _hash(*n):
    h = 2166136261
    for v in n:
        h = ((h ^ (v & 0xffff)) * 16777619) & 0xffffffff
    h ^= h >> 13
    h = (h * 0x5bd1e995) & 0xffffffff
    return h ^ (h >> 15)


def _bevel(f, x, y, w, h, m, base=2):
    """One lit edge along the top, one dark edge along the bottom and right.
    The lit edge breaks up, so nothing looks outlined."""
    f.rect(x, y, w, h, (m, base))
    hi, lo = min(3, base + 1), max(0, base - 1)
    if w >= 4:
        f.rect(x + w - 1, y, 1, h, (m, lo))
    if h >= 3:
        for i in range(w):
            if _hash(i // 3, w, h, 17) % 4:
                f.set(x + i, y, (m, hi))
        f.rect(x, y + h - 1, w, 1, (m, lo))


# ---- surfaces: cover the whole face ----------------------------------------

def solid(m, tone=2):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, (m, tone)))


def plate(m, base=2, seam=16):
    """Sheet metal: bevelled edge, seams on the block grid, rivets by seams."""
    def fn(f):
        _bevel(f, 0, 0, f.w, f.h, m, base)
        if seam and f.w >= seam * 2 - 8 and f.h >= 6:
            n = max(2, round(f.w / seam))
            for i in range(1, n):
                x = i * f.w // n
                f.rect(x, 1, 1, f.h - 2, (m, max(0, base - 2)))
                for y in range(2, f.h - 1, 4):          # bolts each side of the joint
                    f.set(x - 2, y, (m, min(3, base + 1)))
                    f.set(x + 2, y, (m, min(3, base + 1)))
    return Paint(fn)


def deck(m="gun", base=2):
    """Walkway tread: short raised dashes in alternating directions."""
    def fn(f):
        _bevel(f, 0, 0, f.w, f.h, m, base)
        for y in range(2, f.h - 2):
            for x in range(2, f.w - 2):
                a, b = x % 8, y % 8
                if f.w * f.h > 900 and (x // 8 + y // 8) % 3:
                    continue
                if (b == 1 and a in (1, 2, 3)) or (b == 5 and a in (5, 6, 7)):
                    f.set(x, y, (m, min(3, base + 1)))
                elif (b == 2 and a in (1, 2, 3)) or (b == 6 and a in (5, 6, 7)):
                    f.set(x, y, (m, base - 1))
    return Paint(fn)


def brick(m, mortar=None, bw=8, bh=4):
    """Running-bond courses. Bricks vary by one tone, never by texel."""
    mortar = mortar or (m, 0)

    def fn(f):
        for y in range(f.h):
            c, r = y // bh, y % bh
            for x in range(f.w):
                xx = x + (bw // 2 if c % 2 else 0)
                b, q = xx // bw, xx % bw
                tone = (2, 2, 1, 2, 3, 2, 1)[_hash(b, c, f.w) % 7]
                if r == bh - 1 or q == bw - 1:
                    f.set(x, y, mortar)
                elif r == 0 and tone < 3:
                    f.set(x, y, (m, tone + 1))
                else:
                    f.set(x, y, (m, tone))
        if f.h > 4:
            for x in range(f.w):
                f.step(x, f.h - 1, -1)
        for y in range(f.h):                            # broad soot patches
            for x in range(f.w):
                if _hash((x + y // 3) // 7, y // 5, f.w, 19) % 4 == 0:
                    f.step(x, y, -1)
    return Paint(fn)


def ashlar(m="conc"):
    """Poured concrete: shutter lines, pores, one crack."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                t = 2 if _hash(x // 4, y // 3, f.w, 20) % 5 else 1
                if f.h > 7 and y % 8 == 7:
                    t = 1
                if _hash(x, y, f.h, 21) % 37 == 0:
                    t = 0
                f.set(x, y, (m, t))
        if f.h > 2:
            f.rect(0, f.h - 1, f.w, 1, (m, 1))
        x, y = _hash(f.w, f.h, 22) % f.w, 0
        while y < f.h * 2 // 3 and f.h > 5 and f.w > 12:
            f.set(x, y, (m, 0))
            x += _hash(x, y, 23) % 3 - 1
            y += 1
    return Paint(fn)


def planks(m="wood", vertical=False, n=4):
    def fn(f):
        L, W = (f.h, f.w) if vertical else (f.w, f.h)
        for a in range(W):
            for b in range(L):
                i, q = a // n, a % n
                t = 0 if q == n - 1 else (3 if q == 0 else 2)
                if t == 2 and _hash(i, b // 5, L) % 4 == 0 and q == 1:
                    t = 1
                x, y = (a, b) if vertical else (b, a)
                f.set(x, y, (m, t))
    return Paint(fn)


def enamel(tier, base=2):
    """The tier band: faded enamel over iron. The weathering pass chips it."""
    m = "t%d" % tier

    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, base))
        for x in range(f.w):
            if f.h >= 3:
                f.set(x, f.h - 1, (m, base - 1))
            if _hash(x // 3, f.w, 18) % 3 == 0:
                f.set(x, 0, (m, base - 1))
        if f.h >= 3 and f.w >= 12:
            n = max(1, round(f.w / 16))
            for i in range(n + 1):
                f.set(min(f.w - 2, max(1, i * f.w // n - (1 if i else -1))), f.h // 2, ("gun", 1))
    return Paint(fn)


def flaps(m="rubber"):
    """Feed slot: a dark opening behind hanging rubber strips."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, 0))
        for x in range(f.w):
            q, i = x % 4, x // 4
            if q == 3:
                continue
            L = f.h - 1 - (_hash(i, f.w) % 2)
            for y in range(L):
                f.set(x, y, (m, 2 if q == 0 else 1))
            f.set(x, L - 1, (m, 3 if q == 0 else 2))
    return Paint(fn)


def fins(m="iron", vertical=True, p=3):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = (x if vertical else y) % p
                f.set(x, y, (m, (3, 1, 0)[q] if p == 3 else (3, 2, 1, 0)[q]))
    return Paint(fn)


def coil(m="rust", p=3, vertical=False):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = (x if vertical else y) % p
                t = (3, 2, 0)[q]
                e = y if vertical else x
                E = f.h if vertical else f.w
                if e in (0, E - 1) and t:
                    t -= 1
                f.set(x, y, (m, t))
    return Paint(fn)


def barrel(m, base=2, vertical=True):
    """Curved shell: light on the upper-left third, dark to the far edge."""
    def fn(f):
        n = f.w if vertical else f.h
        for y in range(f.h):
            for x in range(f.w):
                p = (x if vertical else y) / max(1, n - 1)
                t = base + (1 if 0.12 <= p < 0.38 else 0) - (1 if p > 0.72 else 0)
                f.set(x, y, (m, max(0, min(3, t))))
        if f.h >= 5:
            for x in range(f.w):
                f.step(x, f.h - 1, -1)
    return Paint(fn)


def pane(m="glass", frame="iron", grid=0):
    """Wired glass gone blind with dirt, in an iron frame."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if x in (0, f.w - 1) or y in (0, f.h - 1) or (grid and x % grid == 0):
                    f.set(x, y, (frame, 2 if y == 0 else 1))
                else:
                    f.set(x, y, (m, 2 if (x + y) % 22 in (5, 6) else 0 if _hash(x // 2, y // 2, 26) % 3 == 0 else 1))
    return Paint(fn)


def glazed(m="glass", base=1):
    """Solid tinted glass with glints, for tanks and jars."""
    def fn(f):
        _bevel(f, 0, 0, f.w, f.h, m, base)
        for y in range(1, f.h - 1):
            for x in range(1, f.w - 1):
                d = (x + y) % 11
                if d in (4, 5):
                    f.set(x, y, (m, base + 1))
    return Paint(fn)


def embers():
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                t = 3 if _hash(x // 2, y // 2, 7) % 5 < 2 else 2
                if x in (0, f.w - 1) or y in (0, f.h - 1):
                    t = 1
                f.set(x, y, ("glow", t))
    return Paint(fn)


def spoil(m="earth"):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, (m, (1, 2, 2, 3)[_hash(x // 2, y // 2, 3) % 4]))
    return Paint(fn)


# ---- stamps: drawn on top of a surface -------------------------------------

def rivets(m=None, inset=1, tone=3):
    """One in each corner, dark texel under each."""
    def fn(f):
        if f.w < 6 or f.h < 5:
            return
        for x in (inset + 1, f.w - inset - 2):
            for y in (inset + 1, f.h - inset - 2):
                r = m or (f.px[y][x] or ("iron", 0))[0]
                f.set(x, y, (r, tone))
                if y + 1 < f.h - 1:
                    f.set(x, y + 1, (r, 0 if m else 1))
    return Paint(fn)


def vent(x, y, w, h, m="gun"):
    def fn(f):
        X, Y = _pos(x, w, f.w), _pos(y, h, f.h)
        for j in range(h):
            f.rect(X, Y + j, w, 1, (m, 0 if j % 2 == 0 else 3))
    return Paint(fn)


def panel(x, y, w, h, m="iron", base=1):
    """Recessed panel: the bevel inverted."""
    def fn(f):
        X, Y = _pos(x, w, f.w), _pos(y, h, f.h)
        f.rect(X, Y, w, h, (m, base))
        f.rect(X, Y, w, 1, (m, max(0, base - 1)))
        f.rect(X, Y, 1, h, (m, max(0, base - 1)))
        f.rect(X, Y + h - 1, w, 1, (m, min(3, base + 2)))
    return Paint(fn)


def raised(x, y, w, h, m="iron", base=2):
    return Paint(lambda f: _bevel(f, _pos(x, w, f.w), _pos(y, h, f.h), w, h, m, base))


def spot(x, y, m="glow", tone=2, w=2, h=2):
    def fn(f):
        X, Y = _pos(x, w, f.w), _pos(y, h, f.h)
        f.rect(X, Y, w, h, (m, tone))
        f.set(X, Y, (m, 3))
    return Paint(fn)


def stripe(x, w, m, tone=2):
    """Full-height strap."""
    def fn(f):
        X = _pos(x, w, f.w)
        for i in range(w):
            f.rect(X + i, 0, 1, f.h, (m, tone + (1 if i == 0 else 0) - (1 if i == w - 1 and w > 1 else 0)))
        f.set(X + w // 2, 2, ("worn", 3))
        f.set(X + w // 2, f.h - 3, ("worn", 3))
    return Paint(fn)


def hoop(y, m="worn", tone=2, h=2):
    """Full-width strap."""
    def fn(f):
        Y = _pos(y, h, f.h)
        f.rect(0, Y, f.w, 1, (m, tone))
        f.rect(0, Y + 1, f.w, h - 1, (m, tone - 1))
    return Paint(fn)


def arch(x, y, w, h, rim="iron"):
    """Firebox mouth: voussoir rim, hot core, grate bars."""
    def fn(f):
        X, Y = _pos(x, w, f.w), _pos(y, h, f.h)
        r = w / 2
        for i in range(-1, w + 1):                      # soot licked up the wall
            for j in range(-(_hash(i, w, 24) % 5) - 2, h // 2):
                f.set(X + i, Y + j, ("coal", 1 + (_hash(i, j & 255, 25) % 3 == 0)))
        for j in range(h):
            for i in range(w):
                dx, dy = i + .5 - r, max(0, r - (j + .5))
                d = (dx * dx + dy * dy) ** .5
                if d > r:
                    continue
                if d > r - 2:
                    f.set(X + i, Y + j, (rim, 1 if (i * 3 + j * 5) % 4 == 0 else 2))
                elif d > r - 3:
                    f.set(X + i, Y + j, ("rubber", 0))
                else:
                    k = h - j
                    t = 3 if k <= 2 else 2 if k <= 4 else 1 if k <= 7 else 0
                    f.set(X + i, Y + j, ("glow", t))
                    if i % 3 == 1 and k <= 5:
                        f.set(X + i, Y + j, ("rubber", 1))
    return Paint(fn)


def ring(x, y, d, m, hole=None, tone=2):
    """Round boss seen face-on; `hole` is the bore colour."""
    def fn(f):
        X, Y, r = _pos(x, d, f.w), _pos(y, d, f.h), d / 2
        for j in range(d):
            for i in range(d):
                dx, dy = i + .5 - r, j + .5 - r
                q = (dx * dx + dy * dy) ** .5
                if q > r:
                    continue
                if hole and q < r - 2:
                    f.set(X + i, Y + j, hole)
                elif q > r - 1.1:
                    f.set(X + i, Y + j, (m, tone + 1 if dx + dy < 0 else tone - 1))
                else:
                    f.set(X + i, Y + j, (m, tone))
    return Paint(fn)


def glyph(rows, m, tone=3, x=None, y=None, shade=True):
    """Stamp a drawing: '#' texels in one colour with a drop shadow."""
    def fn(f):
        w, h = max(map(len, rows)), len(rows)
        X, Y = _pos(x, w, f.w), _pos(y, h, f.h)
        on = [(i, j) for j, r in enumerate(rows) for i, c in enumerate(r) if c == "#"]
        if shade:
            for i, j in on:
                f.step(X + i, Y + j + 1, -2)
        for i, j in on:
            f.set(X + i, Y + j, (m, tone))
    return Paint(fn)


# ---- wild surfaces -----------------------------------------------------------

def leaves(m, seed=0, drip=False, crown=False, ember=None):
    """Foliage in 2 px clumps with ragged gaps. `crown` is for the face seen
    from above: its corners fall away, so the canopy is a rough round. `ember`
    smoulders in a few clumps."""
    def fn(f):
        r = min(f.w, f.h) / 2
        for y in range(f.h):
            for x in range(f.w):
                h = _hash(x // 2, (y + x // 4) // 2, seed, 11) % 9
                t = 0 if h < 2 else 1 if h < 5 else 2 if h < 8 else 3
                if y < 2 and t < 3 and not crown:
                    t += 1
                gap = _hash(x // 2, y // 2, seed, 13) % 10
                edge = min(x, f.w - 1 - x, y, f.h - 1 - y)
                if crown:
                    q = ((x + .5 - f.w / 2) ** 2 + (y + .5 - f.h / 2) ** 2) ** .5 / r
                    hole = q + gap * .05 > 1.12 or gap < 2
                else:
                    hole = gap < (6 if edge == 0 else 4 if edge < 3 else 2)
                if hole or (drip and f.h - 1 - y < 6 and _hash(x, seed, 12) % 6 > f.h - 1 - y):
                    f.set(x, y, None)
                elif ember and _hash(x // 3, y // 2, seed, 14) % 17 == 0:
                    f.set(x, y, (ember, 1 if x % 3 == 1 else 0))
                else:
                    f.set(x, y, (m, t))
    return Paint(fn)


def bark(m="wood", base=1):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                t = base + 1 if x == 0 else base
                if _hash(x, y // 4, f.h) % 4 == 0:
                    t = base - 1
                f.set(x, y, (m, max(0, t)))
    return Paint(fn)


def crag(m="stone", seam=None, base=2, seed=0):
    """Split rock: slanted facets, a lit crown, optional glowing seams."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a = (x + y // 2) // 5
                t = base - (_hash(a, (y + a * 3) // 6, seed) % 3 == 0) + (_hash(a, (y + a * 3) // 6, seed, 2) % 4 == 0)
                if (y + a * 3) % 6 == 5 and _hash(a, y, seed) % 3:
                    t = base - 2
                if y == 0:
                    t = base + 1
                if y == f.h - 1 and f.h > 3:
                    t = base - 1
                f.set(x, y, (m, max(0, min(3, t))))
        for i in range(max(1, f.w * f.h // 900) if seam and f.w > 7 and f.h > 7 else 0):
            # A few long fissures: dull red, two wide, hotter where they start.
            x, y = f.w // 5 + _hash(seed, i, f.w, 4) % max(1, f.w * 3 // 5), _hash(seed, i, f.h, 5) % max(1, f.h // 2)
            for k in range(min(f.h, 9 + _hash(seed, i, 6) % 14)):
                f.set(x, y + k, (seam, 1 if 1 < k < 6 else 0))
                f.set(x + 1, y + k, (seam, 0) if k % 5 < 3 else (m, 0))
                x += (_hash(seed, i, k // 2, 7) % 3 - 1) * (k % 2)
    return Paint(fn)


def shell(m="chitin", base=2, rib=5):
    """Overlapping plates: a lit lip, then a dark lap, across the face."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = y % rib
                t = base + 1 if q == 0 else base - 1 if q == rib - 1 else base
                if x in (0, f.w - 1):
                    t -= 1
                f.set(x, y, (m, max(0, min(3, t))))
    return Paint(fn)


def scatter(m, n, seed=0, bed=None):
    """Loose bits on a clear ground: a decal for ore and rubble."""
    def fn(f):
        for i in range(n):
            x, y = _hash(seed, i, 21) % max(1, f.w - 2), _hash(seed, i, 22) % max(1, f.h - 2)
            if bed:
                f.rect(x, y + 1, 3, 2, (bed, 0))
            f.rect(x, y, 2, 2, (m, 1))
            f.set(x, y, (m, 3))
            f.set(x + 1, y, (m, 2))
    return Paint(fn)


def pool(m, rim, tone=1):
    """A round pool with a crusted rim; the corners are clear."""
    def fn(f):
        r = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                q = ((x + .5 - r) ** 2 + (y + .5 - r) ** 2) ** .5 + _hash(x // 3, y // 3, 31) % 3
                if q > r:
                    f.set(x, y, None)
                elif q > r - 3:
                    f.set(x, y, (rim, 1 + (x + y < f.w)))
                else:
                    f.set(x, y, (m, tone + (1 if (x * 2 + y) % 13 in (0, 1) and q < r - 6 else 0)))
    return Paint(fn)


def windows(m="glow", w=3, h=3, gap=3, y=None, tone=2):
    """A row of lit ports across the face."""
    def fn(f):
        Y = _pos(y, h, f.h)
        n = (f.w - 4 + gap) // (w + gap)
        x0 = (f.w - n * (w + gap) + gap) // 2
        for i in range(n):
            f.rect(x0 + i * (w + gap), Y, w, h, (m, tone))
            f.rect(x0 + i * (w + gap), Y, w, 1, ("rubber", 0))
    return Paint(fn)


def hazard(a="ochre", b="gun"):
    """Diagonal warning stripes."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, (a, 2) if (x + y) // 3 % 2 else (b, 1))
    return Paint(fn)
