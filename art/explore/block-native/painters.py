"""Block Native surfaces.

A Skin is a paint that knows which face of which box it is on, so joints,
courses and seams fall on the world's 16-pixel block grid whatever the box.
`put` and `rnd` are the kit's `box` and `round` taking skins.

BN_LEVEL stages the work as PHASE2.md orders it: 0 block-out (flat family
colours), 1 colour and tier marks, 2 materials, 3 wear and light.
"""
import os
from kit.model import DIRS, SIDES, circle                       # noqa: F401
from kit.paint import Paint, hash_, pos

LEVEL = int(os.environ.get("BN_LEVEL", "9"))
E, S, B, L, H = 0, 1, 2, 3, 4                   # edge, shade, base, light, (copper) highlight


class Ctx:
    def __init__(self, d, lo, hi):
        self.d, self.lo, self.hi = d, lo, hi
        _, self.ua, self.us, self.va, self.vs = DIRS[d]
        self.side = d in SIDES

    def gu(self, i):
        """World coordinate, along the face's u axis, of texel column i."""
        return self.lo[self.ua] + i if self.us > 0 else self.hi[self.ua] - 1 - i

    def gv(self, j):
        """The same for row j: world y on a side face, world z on a top."""
        return self.lo[self.va] + j if self.vs > 0 else self.hi[self.va] - 1 - j

    def g(self, axis, i, j):
        """World coordinate of texel (i, j) along a world axis ("x", "y", "z"),
        or None when the face looks along that axis."""
        a = "xyz".index(axis)
        return self.gu(i) if a == self.ua else self.gv(j) if a == self.va else None


class Skin:
    def __init__(self, fn):
        self.fn = fn

    def __add__(self, other):
        o = skin(other)
        return Skin(lambda f, c: (self.fn(f, c), o.fn(f, c)))

    def on(self, d, lo, hi):
        c = Ctx(d, lo, hi)
        return Paint(lambda f: self.fn(f, c))


def skin(x):
    return x if isinstance(x, Skin) else Skin(lambda f, c: x.fn(f))


def put(part, lo, hi, sk, *, side=None, up=None, down=None, north=None, south=None, east=None, west=None,
        only=None, skip=(), **kw):
    """The kit's `box`, painted with skins. `skip` drops faces nobody can see."""
    faces = dict.fromkeys(DIRS, sk)
    if side is not None:
        faces.update(dict.fromkeys(SIDES, side))
    for k, v in dict(up=up, down=down, north=north, south=south, east=east, west=west).items():
        if v is not None:
            faces[k] = v
    keep = [d for d in DIRS if d not in skip and (only is None or d in only) and faces[d] is not None]
    paints = {d: skin(faces[d]).on(d, tuple(lo), tuple(hi)) for d in keep}
    return part.box(tuple(lo), tuple(hi), None, only=keep, **paints, **kw)


def rnd(part, lo, hi, steps, sk, axis="y", cap=None, **kw):
    """A prism with stepped corners, as the kit's `round`; skins are world-aware
    so a cap drawn from the centre stays one drawing across the strips."""
    a = "xyz".index(axis)
    s, t = {0: (2, 1), 1: (0, 2), 2: (0, 1)}[a]
    depth = [d for _, d in steps] + [(hi[t] - lo[t]) / 2]
    strips = []
    for k, (ins, d) in enumerate(steps):
        strips.append((lo[t] + d, lo[t] + depth[k + 1], ins))
        strips.append((hi[t] - depth[k + 1], hi[t] - d, ins))
    merged = {}
    for t0, t1, ins in strips:
        merged.setdefault(ins, []).append((t0, t1))
    ends = {0: ("west", "east"), 1: ("up", "down"), 2: ("north", "south")}[a]
    for ins, runs in merged.items():
        if ins == steps[-1][0]:
            runs = [(min(r[0] for r in runs), max(r[1] for r in runs))]
        for t0, t1 in runs:
            if t1 <= t0:
                continue
            l, h = list(lo), list(hi)
            l[s], h[s] = lo[s] + ins, hi[s] - ins
            l[t], h[t] = int(t0), int(t1)
            put(part, l, h, sk, **({e: cap for e in ends} if cap is not None else {}), **kw)


def cyl(part, c, r, length, sk, axis="y", cap=None, steps=None, **kw):
    a = "xyz".index(axis)
    lo = [c[k] if k == a else c[k] - r for k in range(3)]
    hi = [c[k] + length if k == a else c[k] + r for k in range(3)]
    rnd(part, lo, hi, steps or circle(r), sk, axis=axis, cap=cap, **kw)


OCT = {         # chunky stepped corners by diameter: (inset, depth) from the outside in
    8: [(2, 0), (0, 2)],
    10: [(3, 0), (1, 1), (0, 3)],
    12: [(3, 0), (1, 1), (0, 3)],
    16: [(4, 0), (2, 1), (0, 4)],
    20: [(6, 0), (3, 1), (1, 3), (0, 6)],
    24: [(7, 0), (4, 1), (2, 2), (0, 7)],
    28: [(8, 0), (4, 2), (2, 4), (0, 8)],
    32: [(9, 0), (5, 2), (2, 5), (0, 9)],
    36: [(10, 0), (6, 2), (3, 4), (1, 7), (0, 10)],
    40: [(11, 0), (7, 2), (4, 4), (2, 7), (0, 11)],
}


# ---- helpers ----------------------------------------------------------------------
def flat(m, tone=B):
    return Skin(lambda f, c: f.rect(0, 0, f.w, f.h, (m, tone)))


def rim(f, m, top=L, left=L, bottom=E, right=E, tb=True, lr=True):
    """The plate rule: light on the top and left edges, edge tone on the bottom and right."""
    if tb and f.h >= 4:
        f.rect(0, 0, f.w, 1, (m, top))
        f.rect(0, f.h - 1, f.w, 1, (m, bottom))
    if lr and f.w >= 4:
        f.rect(0, 0, 1, f.h - (1 if tb and f.h >= 4 else 0), (m, left))
        f.rect(f.w - 1, 1 if tb and f.h >= 4 else 0, 1, f.h, (m, right))
        if tb and f.h >= 4:
            f.set(f.w - 1, f.h - 1, (m, bottom))


def material(m, detail=None, lr=True, tb=True, base=B):
    """Flat until the material stage; then rim, then the material's own grain."""
    def fn(f, c):
        f.rect(0, 0, f.w, f.h, (m, base))
        if LEVEL >= 2:
            if detail:
                detail(f, c)
            rim(f, m, lr=lr, tb=tb)
    return Skin(fn)


def feature(level, fn):
    """An overlay that appears from the given stage on."""
    return Skin(lambda f, c: fn(f, c) if LEVEL >= level else None)


def lit(texel):
    """Light-giving from the last stage; plain colour before it."""
    return (texel[0], texel[1], 1) if LEVEL >= 3 else texel


# ---- structure materials -------------------------------------------------------------
def _stone(bw=8, bh=8, joint=S):
    def d(f, c):
        for j in range(f.h):
            v = c.gv(j)
            for i in range(f.w):
                u = c.gu(i)
                row = v // bh
                uu = u + (bw // 2 if row % 2 else 0)
                if c.side:
                    top, low = v % bh == bh - 1, v % bh == 0
                else:
                    top, low = v % bh == 0, v % bh == bh - 1
                if low or uu % bw == bw - 1:
                    f.set(i, j, ("stone", joint))
                elif top:
                    f.set(i, j, ("stone", L))
    return d


def stone(bw=8, bh=8):
    return material("stone", _stone(bw, bh))


def _concrete(f, c):
    if c.side:
        for j in range(f.h):
            v = c.gv(j)
            if v in (8, 16, 24, 32):                    # lift lines, unbroken
                f.rect(0, j, f.w, 1, ("concrete", S))
            elif v % 8 == 4:                            # form-tie holes, mid-panel and on the block seam
                for i in range(1, f.w - 1):
                    if c.gu(i) % 8 == 0:
                        f.set(i, j, ("concrete", E))


def _sawn(f, c):
    for j in range(f.h):
        for i in range(f.w):
            if c.gu(i) % 16 == 0 or c.gv(j) % 16 == 0:
                f.set(i, j, ("concrete", S))


WALL = Skin(lambda f, c: (f.rect(0, 0, f.w, f.h, ("concrete", B)), LEVEL >= 2 and _concrete(f, c),
                          LEVEL >= 2 and c.side and f.rect(0, 0, f.w, 1, ("concrete", L))))
WALL_TOP = Skin(lambda f, c: f.rect(0, 0, f.w, f.h, ("concrete", L if LEVEL >= 2 else B)))
PAD = material("concrete", lambda f, c: _sawn(f, c) if not c.side else None)
PAD_STONE = stone(16, 8)


def _boards(m, along, board=4):
    """Boards run along a world axis; across it they are `board` wide."""
    def d(f, c):
        a_ = "xyz".index(along)
        if a_ not in (c.ua, c.va):                      # end grain: a square within a square
            if f.w >= 4 and f.h >= 4:
                f.rect(1, 1, f.w - 2, f.h - 2, (m, S))
            return
        for j in range(f.h):
            for i in range(f.w):
                a, b = (c.gu(i), c.gv(j)) if a_ == c.ua else (c.gv(j), c.gu(i))
                wide = f.h if a_ == c.ua else f.w
                if b % board == board - 1 and wide > board:
                    f.set(i, j, (m, E))
                else:
                    k = hash_(a // 6, b // board, 11)
                    if k % 5 == 0 and (a % 6) < 2 + k % 3:
                        f.set(i, j, (m, S))
    return d


def timber(along="z", board=4):
    return material("timber", _boards("timber", along, board))


def _plates(m, every=16, seam=S, rivet=None, pitch=0):
    def d(f, c):
        for j in range(f.h):
            v = c.gv(j)
            for i in range(f.w):
                u = c.gu(i)
                if (u % every == 0 and 0 < i < f.w - 1) or (v % every == (every - 1 if c.side else 0) and 0 < j < f.h - 1 and f.h > 6):
                    f.set(i, j, (m, seam))
        if rivet is not None and f.w >= 8 and f.h >= 8:
            if pitch:
                for i in range(2, f.w - 2, pitch):
                    for j in (2, f.h - 3):
                        f.set(i, j, (m, rivet)), f.set(i, j + 1, (m, S))
                for j in range(2 + pitch, f.h - 3, pitch):
                    for i in (2, f.w - 3):
                        f.set(i, j, (m, rivet)), f.set(i, j + 1, (m, S))
            else:
                for i in (2, f.w - 3):
                    for j in (2, f.h - 3):
                        f.set(i, j, (m, rivet))
    return d


WIRON = material("wiron", _plates("wiron", 16, E, L, 4))
WIRON_PLAIN = material("wiron")
IRON = material("iron", _plates("iron", 16, S, L))
IRON_PLAIN = material("iron")
IRON_ROUND = material("iron", lr=False)
STEEL = material("steel")
STEEL_ROUND = material("steel", lr=False)
CARBON = material("carbon")


def _groove(m, every=16):
    def d(f, c):
        if f.w < 20:
            return
        for i in range(1, f.w - 2):
            if c.gu(i) % every == 0:
                f.rect(i, 0, 1, f.h, (m, E))
                f.rect(i + 1, 0, 1, f.h, (m, L))
    return d


ALLOY = material("alloy", _groove("alloy"))
ALLOY_PLAIN = material("alloy")
ALLOY_ROUND = material("alloy", lr=False)


def _panels(m, pw=16, ph=16):
    def d(f, c):
        for j in range(f.h):
            v = c.gv(j)
            for i in range(f.w):
                u = c.gu(i)
                if (u % pw == 0 and 0 < i < f.w - 1) or (ph and v % ph == (ph - 1 if c.side else 0) and 0 < j < f.h - 1):
                    f.set(i, j, (m, S))
    return d


def ceramic(pw=16, ph=16):
    def fn(f, c):
        f.rect(0, 0, f.w, f.h, ("ceramic", B))
        if LEVEL >= 2:
            _panels("ceramic", pw, ph)(f, c)
            if f.h >= 4:
                f.rect(0, 0, f.w, 1, ("ceramic", L))
                f.rect(0, f.h - 1, f.w, 1, ("ceramic", E if c.side else S))
    return Skin(fn)


CERAMIC = ceramic()
CERAMIC_PLAIN = ceramic(999, 0)


def insulator():
    """Stacked discs: rows alternately light and shade."""
    def fn(f, c):
        f.rect(0, 0, f.w, f.h, ("ceramic", B))
        if LEVEL >= 2 and c.side:
            for j in range(f.h):
                f.rect(0, j, f.w, 1, ("ceramic", L if c.gv(j) % 2 else S))
    return Skin(fn)


# ---- family materials ------------------------------------------------------------------
def _brick(bw=4, bh=3, mortar=E):
    def d(f, c):
        for j in range(f.h):
            v = c.gv(j)
            for i in range(f.w):
                u = c.gu(i)
                row = v // bh
                uu = u + (bw // 2 if row % 2 else 0)
                if v % bh == (0 if c.side else bh - 1) or uu % bw == bw - 1:
                    f.set(i, j, ("brick", mortar))
                else:
                    k = hash_(uu // bw, row, 5) % 8
                    f.set(i, j, ("brick", L if k < 2 else B))
    return d


def _brick_skin(bw, bh, mortar=E):
    def fn(f, c):
        f.rect(0, 0, f.w, f.h, ("brick", B))
        if LEVEL >= 2:
            _brick(bw, bh, mortar)(f, c)
    return Skin(fn)


BRICK = _brick_skin(4, 3, S)
TILE = _brick_skin(8, 4, S)                     # refractory tile on the electric furnace


def enamel(m):
    return material(m)


BLUE, YELLOW, RED = enamel("blue"), enamel("yellow"), material("red", base=2)


def _rolled(m, along, every=8):
    """Rolled joints across a sheet or tube that runs along a world axis; `along`
    None means round a vessel: joints run up the side faces."""
    def d(f, c):
        if along is None:
            u = c.side
        else:
            a_ = "xyz".index(along)
            if a_ not in (c.ua, c.va):
                return
            u = a_ == c.ua
        n = f.w if u else f.h
        for k in range(1, n - 1):
            g = c.gu(k) if u else c.gv(k)
            if g % every == 0:
                if u:
                    f.rect(k, 0, 1, f.h, (m, S))
                    f.rect(k + 1, 0, 1, f.h, (m, L))
                else:
                    f.rect(0, k, f.w, 1, (m, S))
                    f.rect(0, k + 1, f.w, 1, (m, L))
    return d


def copper(along="x", every=8, lr=False):
    return material("copper", _rolled("copper", along, every), lr=lr)


COPPER_PLAIN = material("copper")
COPPER_ROUND = material("copper", lr=False)
VERD = material("verdigris", lr=False)


# ---- glass and light -------------------------------------------------------------------
def _glint(f, c):
    if f.w >= 6 and f.h >= 5:
        for k in range(3):
            f.set(2 + k, 3 - k if f.h < 8 else 4 - k, ("glass", L))


GLASS = Skin(lambda f, c: (f.rect(0, 0, f.w, f.h, ("glass", B if LEVEL >= 2 else S)),
                           LEVEL >= 2 and (rim(f, "glass", S, S, E, E), _glint(f, c))))


def litglass(every=8):
    def fn(f, c):
        f.rect(0, 0, f.w, f.h, lit(("lit", 0)))
        if LEVEL >= 2:
            f.rect(0, 0, f.w, 1, lit(("lit", 1)))
            for i in range(f.w):
                if c.gu(i) % every == 0:
                    f.rect(i, 0, 1, f.h, ("alloy", S))
    return Skin(fn)


def glow(m, tone=1):
    return Skin(lambda f, c: f.rect(0, 0, f.w, f.h, lit((m, tone))))


def lantern(part, lo, hi):
    """A caged work lamp: an iron cap over a flame-coloured body. A real light source, as a player would hang one."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    put(part, (x0, y1 - 1, z0), (x1, y1, z1), flat("wiron", S))
    put(part, (x0, y0, z0), (x1, y1 - 1, z1), Skin(lambda f, c: (f.rect(0, 0, f.w, f.h, lit(("fire", 1))), f.rect(0, 0, 1, 1, lit(("fire", 2))))), skip=("up",))


# ---- overlays (positions as in kit.paint: from the top-left, None centres, negative from the far edge) ----
def patch(x, y, w, h, m, tone=B, level=2, light=False):
    def fn(f, c):
        t = (m, tone)
        f.rect(pos(x, w, f.w), pos(y, h, f.h), w, h, lit(t) if light else t)
    return feature(level, fn)


def lamp(x, y, m="pilot", level=1):
    """A 2x2 lamp in a dark socket."""
    def fn(f, c):
        X, Y = pos(x, 2, f.w), pos(y, 2, f.h)
        if LEVEL >= 2:
            f.rect(X - 1, Y - 1, 4, 4, ("carbon", E))
        f.rect(X, Y, 2, 2, lit((m, 0)))
        f.set(X, Y, lit((m, 1)))
    return feature(level, fn)


def louvre(x, y, w, h, m="iron"):
    def fn(f, c):
        X, Y = pos(x, w, f.w), pos(y, h, f.h)
        f.rect(X, Y, w, h, (m, E))
        for j in range(Y + 1, Y + h - 1, 2):
            f.rect(X + 1, j, w - 2, 1, ("carbon", E))
            f.rect(X + 1, j + 1, w - 2, 1, (m, S))
    return feature(2, fn)


ACCENT = {1: ("copper", B), 2: ("red", 2), 3: ("ice", 1)}


def rank(n, x=2, y=2):
    """Rating plate: n bars, each 3x1, stacked 1 px apart, in the era's accent."""
    def fn(f, c):
        h = 2 * n + 1
        X, Y = pos(x, 5, f.w), pos(y, h, f.h)
        f.rect(X, Y, 5, h, ("carbon", E))
        t = ACCENT[n]
        for k in range(n):
            f.rect(X + 1, Y + 1 + 2 * k, 3, 1, lit(t) if n == 3 else t)
    return feature(1, fn)


def soot(x, w, y0, m="stone"):
    """A fan one tone down above a fire opening: from row y0 upward, narrowing."""
    def fn(f, c):
        X = pos(x, w, f.w)
        for k in range(4):
            j = y0 - k
            for i in range(X + k, X + w - k):
                if 0 <= j < f.h and hash_(i, j, 9) % 4 != 0:
                    f.step(i, j, -1)
    return feature(3, fn)


def polish(x, y, w, h):
    """Wear by use: a few texels one tone lighter where things rub."""
    def fn(f, c):
        X, Y = pos(x, w, f.w), pos(y, h, f.h)
        for j in range(Y, Y + h):
            for i in range(X, X + w):
                if hash_(i, j, 4) % 3 == 0:
                    f.step(i, j, 1)
    return feature(3, fn)


# ---- more surfaces and marks, added while detailing -----------------------------------------
def rows(ys, m, tone=B, level=2, light=False):
    """Horizontal lines at given world heights, on side faces."""
    def fn(f, c):
        if not c.side:
            return
        for j in range(f.h):
            if c.gv(j) in ys:
                t = (m, tone)
                f.rect(0, j, f.w, 1, lit(t) if light else t)
    return feature(level, fn)


def bands(ys, m="iron", h=2):
    """Bands round a vessel at world heights: a light row over a shade row."""
    def fn(f, c):
        if not c.side:
            return
        for j in range(f.h):
            v = c.gv(j)
            for y in ys:
                if y <= v < y + h:
                    f.rect(0, j, f.w, 1, (m, L if v == y + h - 1 else S))
    return feature(2, fn)


def rivets(m, pitch=4, tone=L):
    """Rivets along the rim of a face: a light texel over a shade texel."""
    def fn(f, c):
        if f.w < 8 or f.h < 6:
            return
        for i in range(2, f.w - 2, pitch):
            for j in (1, f.h - 3):
                f.set(i, j, (m, tone)), f.set(i, j + 1, (m, S))
    return feature(2, fn)


def tslots(m="carbon"):
    """A machine table: slots along z every 4 px, seen from above."""
    def fn(f, c):
        if c.d != "up":
            return
        for i in range(1, f.w - 1):
            if c.gu(i) % 4 == 1:
                f.rect(i, 1, 1, f.h - 2, (m, E))
    return feature(2, fn)


def fins(m="iron", pitch=2):
    """Radiator fins: vertical stripes on the side faces."""
    def fn(f, c):
        f.rect(0, 0, f.w, f.h, (m, B))
        if LEVEL >= 2 and c.side:
            for i in range(f.w):
                if c.gu(i) % pitch == 0:
                    f.rect(i, 1, 1, f.h - 2, (m, E))
            f.rect(0, 0, f.w, 1, (m, L))
            f.rect(0, f.h - 1, f.w, 1, (m, E))
        elif LEVEL >= 2:
            for i in range(f.w):
                for j in range(f.h):
                    if (c.gv(j) if f.h > f.w else c.gu(i)) % pitch == 0:
                        f.set(i, j, (m, S))
    return Skin(fn)


def mesh(m="iron"):
    """A cutout guard: posts, a top rail and an open 2 px grid."""
    def fn(f, c):
        for j in range(f.h):
            for i in range(f.w):
                frame_ = j == 0 or i in (0, f.w - 1) or i % 8 == 0
                keep = frame_ or LEVEL < 2 or i % 2 == 0 or j % 2 == 0
                f.set(i, j, (m, B if j == 0 else S if frame_ else E) if keep else None)
    return Skin(fn)


def door(x, y, w, h, m="iron", handle=True):
    def fn(f, c):
        X, Y = pos(x, w, f.w), pos(y, h, f.h)
        f.rect(X, Y, w, h, (m, E))
        f.rect(X + 1, Y + 1, w - 2, h - 2, (m, S))
        f.rect(X + 1, Y + 1, w - 2, 1, (m, B))
        if handle:
            f.rect(X + w - 3, Y + h // 2, 1, 2, (m, L))
    return feature(2, fn)


def spokes(cx, cy, r, m="wiron"):
    """A wheel on a cap face, centred on world (cx, cy) of the face's own axes."""
    def fn(f, c):
        for j in range(f.h):
            for i in range(f.w):
                du, dv = c.gu(i) + .5 - cx, c.gv(j) + .5 - cy
                q = (du * du + dv * dv) ** .5
                if q > r - 2:
                    f.set(i, j, (m, L if q > r - 1 else B))
                elif q < 1.6:
                    f.set(i, j, (m, L))
                elif abs(du) < 1 or abs(dv) < 1:
                    f.set(i, j, (m, B))
                else:
                    f.set(i, j, (m, E))
    return feature(2, fn)


def ring(cx, cz, r0, r1, texel, level=1, light=False, square=False):
    """A ring on a top face, by world x and z: for inlaid lights and ember round an electrode."""
    def fn(f, c):
        if c.d != "up":
            return
        for j in range(f.h):
            for i in range(f.w):
                dx, dz = c.gu(i) + .5 - cx, c.gv(j) + .5 - cz
                q = max(abs(dx), abs(dz)) if square else (dx * dx + dz * dz) ** .5
                if r0 <= q < r1:
                    f.set(i, j, lit(texel) if light else texel)
    return feature(level, fn)


def rungs(m="iron", pitch=3):
    """A ladder strip: two stiles and rungs."""
    def fn(f, c):
        f.rect(0, 0, f.w, f.h, (m, E))
        if LEVEL >= 2 and c.side:
            for j in range(f.h):
                if c.gv(j) % pitch == 0:
                    f.rect(0, j, f.w, 1, (m, L))
            f.rect(0, 0, 1, f.h, (m, B))
            f.rect(f.w - 1, 0, 1, f.h, (m, B))
    return Skin(fn)


def spiral(m, a=B, b=E, pitch=4):
    """Diagonal stripes on side faces: an auger's flights, a kelly's twist."""
    def fn(f, c):
        f.rect(0, 0, f.w, f.h, (m, a))
        if LEVEL >= 2 and c.side:
            for j in range(f.h):
                for i in range(f.w):
                    if (i + c.gv(j)) % pitch == 0:
                        f.set(i, j, (m, b))
    return Skin(fn)


def tread(m="iron"):
    """Deck plate: low-contrast studs at a 4 px pitch on top faces only."""
    def fn(f, c):
        if c.d == "up":
            for j in range(f.h):
                for i in range(f.w):
                    if c.gu(i) % 4 == 2 and c.gv(j) % 4 == 2:
                        f.set(i, j, (m, S))
    return feature(2, fn)


BLUE_RIVET = BLUE + rivets("blue", 4)
