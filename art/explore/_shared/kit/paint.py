"""Pixel painter. A `Paint` draws on a `Face` of any size; `+` layers them:

    solid("steel", 1) + rect(2, 2, 8, 4, "panel", 2) + emit(rect(3, 3, 1, 1, "lamp", 2))

Nothing here chooses a material or adds wear: every painter takes its materials
as arguments. Write your own in your direction's painters.py; a painter is just
`Paint(fn)` where `fn(face)` calls `face.set / rect / step`.

Positions count from the top-left of the face seen from outside. None centres
on that axis; a negative number counts from the right or bottom edge (-1 is
flush with it). Tones are clamped to the material's ramp.
"""


class Face:
    def __init__(self, w, h, fill=None, pal=None):
        self.w, self.h, self.pal = w, h, pal
        self.px = [[fill] * w for _ in range(h)]

    def get(self, x, y):
        return self.px[y][x] if 0 <= x < self.w and 0 <= y < self.h else None

    def set(self, x, y, texel):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = texel

    def rect(self, x, y, w, h, texel):
        for j in range(max(0, y), min(self.h, y + h)):
            for i in range(max(0, x), min(self.w, x + w)):
                self.px[j][i] = texel

    def step(self, x, y, d):
        """Move a texel `d` tones along its ramp. Emissive texels do not move."""
        t = self.get(x, y)
        if t and len(t) == 2:
            k = max(0, t[1] + d)
            self.px[y][x] = (t[0], self.pal.clamp(t[0], k) if self.pal else k)

    def crop(self, x, y, w, h):
        f = Face(w, h, pal=self.pal)
        f.px = [row[x:x + w] for row in self.px[y:y + h]]
        return f

    def key(self):
        return self.w, self.h, tuple(map(tuple, self.px))


class Paint:
    def __init__(self, fn):
        self.fn = fn

    def __call__(self, face):
        self.fn(face)
        return face

    def __add__(self, other):
        return Paint(lambda f: (self.fn(f), other.fn(f)))


def pos(v, size, full):
    if v is None:
        return (full - size) // 2
    return full + v - size + 1 if v < 0 else v


def hash_(*n):
    """Stable integer noise from integers."""
    h = 2166136261
    for v in n:
        h = ((h ^ (v & 0xffff)) * 16777619) & 0xffffffff
    h ^= h >> 13
    h = (h * 0x5bd1e995) & 0xffffffff
    return h ^ (h >> 15)


# ---- surfaces ----------------------------------------------------------------
def solid(m, tone=1):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, (m, tone)))


def bevel(m, base=1, hi=1, lo=1):
    """Flat sheet, lighter along the top edge, darker along the bottom."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, base))
        if f.h >= 3:
            f.rect(0, 0, f.w, 1, (m, base + hi))
            f.rect(0, f.h - 1, f.w, 1, (m, max(0, base - lo)))
    return Paint(fn)


def bands(m, tones, vertical=False):
    """Even bands of the listed tones: left to right, or top to bottom."""
    def fn(f):
        n = f.h if vertical else f.w
        for k in range(n):
            t = (m, tones[k * len(tones) // n])
            f.rect(0 if vertical else k, k if vertical else 0, f.w if vertical else 1, 1 if vertical else f.h, t)
    return Paint(fn)


def ribs(m, tones, vertical=False):
    """The listed tones repeated one texel each: fins, corrugation, slats.
    Runs across the face; `vertical` runs down it."""
    def fn(f):
        for k in range(f.h if vertical else f.w):
            t = (m, tones[k % len(tones)])
            f.rect(0 if vertical else k, k if vertical else 0, f.w if vertical else 1, 1 if vertical else f.h, t)
    return Paint(fn)


def brick(m, mortar, bw=8, bh=4, tones=(1, 1, 2, 1)):
    """Running bond. `mortar` is a texel. Only for things built of brick."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                xx = x + (bw // 2 if y // bh % 2 else 0)
                f.set(x, y, mortar if y % bh == bh - 1 or xx % bw == bw - 1
                      else (m, tones[hash_(xx // bw, y // bh, f.w) % len(tones)]))
    return Paint(fn)


# ---- stamps ------------------------------------------------------------------
def rect(x, y, w, h, m, tone=1):
    return Paint(lambda f: f.rect(pos(x, w, f.w), pos(y, h, f.h), w, h, (m, tone)))


def frame(m, tone=1, w=1, inset=0):
    """An outline `w` texels wide, `inset` texels in from the edge."""
    def fn(f):
        W, H = f.w - 2 * inset, f.h - 2 * inset
        for r in ((inset, inset, W, w), (inset, inset + H - w, W, w), (inset, inset, w, H), (inset + W - w, inset, w, H)):
            f.rect(*r, (m, tone))
    return Paint(fn)


def seams(m, tone, every, vertical=True, w=1):
    """Joint lines dividing the face into equal panels about `every` wide."""
    def fn(f):
        L = f.w if vertical else f.h
        n = max(1, round(L / every))
        for i in range(1, n):
            k = i * L // n
            f.rect(k if vertical else 0, 0 if vertical else k, w if vertical else f.w, f.h if vertical else w, (m, tone))
    return Paint(fn)


def bolts(m, tone, inset=1, size=1):
    """One in each corner."""
    def fn(f):
        for x in (inset, f.w - inset - size):
            for y in (inset, f.h - inset - size):
                f.rect(x, y, size, size, (m, tone))
    return Paint(fn)


def disc(x, y, d, m, tone=1, hole=0):
    """Filled circle, or a ring if `hole` (its bore diameter) is given."""
    def fn(f):
        X, Y, r = pos(x, d, f.w), pos(y, d, f.h), d / 2
        for j in range(d):
            for i in range(d):
                q = ((i + .5 - r) ** 2 + (j + .5 - r) ** 2) ** .5
                if q <= r and not (hole and q < hole / 2):
                    f.set(X + i, Y + j, (m, tone))
    return Paint(fn)


def glyph(rows, m, tone=1, x=None, y=None):
    """Stamp a drawing given as strings; '#' marks a texel."""
    def fn(f):
        X, Y = pos(x, max(map(len, rows)), f.w), pos(y, len(rows), f.h)
        for j, r in enumerate(rows):
            for i, c in enumerate(r):
                if c == "#":
                    f.set(X + i, Y + j, (m, tone))
    return Paint(fn)


def diagonal(a, b, w=3):
    """Diagonal stripes of two texels, `w` wide."""
    return Paint(lambda f: [f.set(x, y, a if (x + y) // w % 2 else b) for y in range(f.h) for x in range(f.w)])


def mottle(amount=5, size=3, step=-1, seed=0):
    """Shift one patch in `amount` by `step` tones; patches are `size` texels."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if hash_(x // size, y // size, f.w, seed) % amount == 0:
                    f.step(x, y, step)
    return Paint(fn)


# ---- combinators ---------------------------------------------------------------
def _sub(paint, f, w, h):
    return paint(Face(w, h, pal=f.pal))


def _lay(f, g, x, y, lit=False):
    for j, row in enumerate(g.px):
        for i, t in enumerate(row):
            if t:
                f.set(x + i, y + j, (t[0], t[1], 1) if lit else t)


def at(x, y, w, h, paint):
    """Run any paint inside a rectangle of the face."""
    return Paint(lambda f: _lay(f, _sub(paint, f, w, h), pos(x, w, f.w), pos(y, h, f.h)))


def emit(paint):
    """Whatever `paint` draws gives off its own light: full-bright in game,
    untouched by face shading, and still bright at night."""
    return Paint(lambda f: _lay(f, _sub(paint, f, f.w, f.h), 0, 0, True))


def hole(x, y, w, h):
    """Cut the texels away. The game draws them as cutout."""
    return Paint(lambda f: f.rect(pos(x, w, f.w), pos(y, h, f.h), w, h, None))


def flip(paint):
    """Mirror a paint left to right."""
    def fn(f):
        g = _sub(paint, f, f.w, f.h)
        g.px = [r[::-1] for r in g.px]
        _lay(f, g, 0, 0)
    return Paint(fn)
