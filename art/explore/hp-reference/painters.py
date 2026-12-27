"""Heavy Plant surfaces and marks at 32 px a tile, and the shading pass.

A painter only says what a surface is made of and what is fixed to it. Light,
occlusion, dirt and wear are added once, for every face, by `finish`, from
where the texel is in the machine.
"""
import math
from kit.model import DIRS, SIDES, spin
from kit.paint import Paint, at, diagonal, emit, hash_, rect, solid     # noqa: F401
from palette import BASE, PALETTE, STEP

NOTHING = Paint(lambda f: None)


def T(m, d=0):
    return m, max(0, min(len(PALETTE.ramps[m]) - 1, BASE[m] + d))


def P(v, size, full):
    """A position: None centres, negative counts from the far edge."""
    return (full - size) // 2 if v is None else full + v - size + 1 if v < 0 else v


def flat(m, d=0):
    return solid(*T(m, d))


def px(x, y, m, d=0, w=1, h=1):
    return Paint(lambda f: f.rect(P(x, w, f.w), P(y, h, f.h), w, h, T(m, d)))


def lit(x, y, m, w=1, h=1, d=0):
    return emit(px(x, y, m, d, w, h))


def layers(*ps):
    out = NOTHING
    for p in ps:
        out = out + p
    return out


# ---- plate and panels -------------------------------------------------------------
def seam_v(*xs, d=-3):
    """Joints down the face: a dark gap with a lit lip on its right."""
    def fn(f):
        for x in xs:
            x = P(x, 1, f.w)
            for y in range(f.h):
                f.step(x, y, d), f.step(x + 1, y, 1)
    return Paint(fn)


def seam_h(*ys, d=-3):
    def fn(f):
        for y in ys:
            y = P(y, 1, f.h)
            for x in range(f.w):
                f.step(x, y, d), f.step(x, y + 1, 1)
    return Paint(fn)


def weld_v(*xs):
    """A ground-down weld: a faint raised line, broken."""
    return Paint(lambda f: [f.step(P(x, 1, f.w), y, 1) for x in xs for y in range(f.h)])


def weld_h(*ys):
    return Paint(lambda f: [f.step(x, P(y, 1, f.h), 1) for y in ys for x in range(f.w)])


def rib_v(*xs, w=2):
    """A stiffener standing off the plate: lit edge, face, shaded edge."""
    def fn(f):
        for x in xs:
            x = P(x, w, f.w)
            for y in range(1, f.h - 1):
                f.step(x, y, 2)
                f.step(x + w, y, -2)
                for k in range(1, w):
                    f.step(x + k, y, 1)
    return Paint(fn)


def rib_h(*ys, w=2):
    def fn(f):
        for y in ys:
            y = P(y, w, f.h)
            for x in range(f.w):
                f.step(x, y, 2)
                f.step(x, y + w, -2)
                for k in range(1, w):
                    f.step(x, y + k, 1)
    return Paint(fn)


def rivet_row(y, pitch=5, x0=2, d=2):
    def fn(f):
        Y = P(y, 1, f.h)
        for x in range(x0, f.w - 1, pitch):
            f.step(x, Y, d), f.step(x, Y + 1, -1)
    return Paint(fn)


def rivet_col(x, pitch=5, y0=2, d=2):
    def fn(f):
        X = P(x, 1, f.w)
        for y in range(y0, f.h - 1, pitch):
            f.step(X, y, d), f.step(X, y + 1, -1)
    return Paint(fn)


def bolts(inset=2, m=None):
    """One in each corner."""
    def fn(f):
        for x in (inset, f.w - 1 - inset):
            for y in (inset, f.h - 1 - inset):
                f.set(x, y, T(m, 1)) if m else f.step(x, y, 2)
                f.step(x, y + 1, -2)
    return Paint(fn)


def panel(x, y, w, h, fix=True, d=0):
    """A bolted access panel: a dark gap round it, a lit top lip, corner screws."""
    def fn(f):
        X, Y = P(x, w, f.w), P(y, h, f.h)
        for i in range(w):
            f.step(X + i, Y, -2), f.step(X + i, Y + h - 1, -2)
        for j in range(1, h - 1):
            f.step(X, Y + j, -2), f.step(X + w - 1, Y + j, -2)
            for i in range(1, w - 1):
                f.step(X + i, Y + j, d + (1 if j == 1 else 0))
        if fix and w >= 8 and h >= 7:
            for i in (2, w - 3):
                for j in (3, h - 3):
                    f.step(X + i, Y + j, -1)
    return Paint(fn)


def door(x, y=-1, w=14, h=32, handle=1, vent=True):
    """A person's door, true size: frame gap, lever, hinges, a louvred foot."""
    def fn(f):
        X, Y = P(x, w, f.w), P(y, h, f.h)
        for j in range(h):
            f.step(X, Y + j, -4), f.step(X + w - 1, Y + j, -4)
        for i in range(w):
            f.step(X + i, Y, -4)
        for i in range(1, w - 1):
            f.step(X + i, Y + 1, 1)
        hx = X + (w - 4 if handle > 0 else 3)
        f.rect(hx, Y + h // 2, 1, 3, T("steel", 1)), f.set(hx, Y + h // 2 + 3, T("charcoal", -2))
        ex = X + (1 if handle > 0 else w - 2)
        for j in (4, h - 6):
            f.rect(ex, Y + j, 1, 2, T("charcoal", 0))
        if vent:
            for k in range(4):
                f.rect(X + 4, Y + h - 10 + 2 * k, w - 8, 1, T("charcoal", -2))
    return Paint(fn)


def louvre(x, y, w, h, pitch=3):
    """A bank of pressed louvres in the sheet: each blade a lit lip over a dark slot."""
    def fn(f):
        X, Y = P(x, w, f.w), P(y, h, f.h)
        for j in range(h):
            k = j % pitch
            for i in range(w):
                f.step(X + i, Y + j, (1, -4, -1, 0)[k] if i not in (0, w - 1) or k else 0)
    return Paint(fn)


def mesh(x, y, w, h, m="charcoal"):
    """A dark opening behind wire mesh."""
    def fn(f):
        X, Y = P(x, w, f.w), P(y, h, f.h)
        for j in range(h):
            for i in range(w):
                f.set(X + i, Y + j, T(m, -1 if (i + j) % 3 == 0 else -4))
        for i in range(-1, w + 1):
            f.step(X + i, Y - 1, -1), f.step(X + i, Y + h, 1)
    return Paint(fn)


def slots(every=4, d=-3):
    """T-slots across a machined plate."""
    return Paint(lambda f: [f.step(x, y, d) for y in range(2, f.h, every) for x in range(f.w)])


# ---- materials ---------------------------------------------------------------------
def machined(d=0, vertical=False, m="steel"):
    """Rubbed bright metal: short streaks along the rub."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = (x, y) if vertical else (y, x)
                h = hash_(a, (b + hash_(a, 5) % 9) // 9, f.w, 3) % 6
                if h < 2:
                    f.step(x, y, 1 - 2 * h)
    return flat(m, d) + Paint(fn)


def stainless(d=0, along=False):
    """Brushed sheet: broad soft bands, one tone apart."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = (y if along else x) + 3
                f.set(x, y, T("stainless", d + (0, 0, 0, 1, 1, 0, 0, -1)[k // 3 % 8]))
    return Paint(fn)


def galv(d=0):
    """Hot-dip spangle: crystals one tone apart."""
    return flat("galv", d) + Paint(lambda f: [f.step(x, y, 1) for y in range(f.h) for x in range(f.w) if hash_((x + y // 2) // 3, y // 2, 9) % 9 == 0])


def concrete(d=0, joint=0):
    """Poured slab: quiet, with a few pocks; `joint` cuts expansion joints."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if hash_(x, y, f.w, 4) % 89 == 0:
                    f.step(x, y, -2)
                if joint and f.h > 8 and (x % joint == joint // 2 or y % joint == joint // 2):
                    f.step(x, y, -5)
    return flat("concrete", d) + Paint(fn)


def stonework(d=0, bw=15, bh=9):
    """Dressed blocks, true size: thin tight joints, a tone between stones."""
    def fn(f):
        for y in range(f.h):
            yy = f.h - 1 - y
            row = yy // bh
            for x in range(f.w):
                xx = x + (bw // 2 if row % 2 else 0) + hash_(row, 3) % 4
                k = hash_(xx // bw, row, 7) % 6
                t = d + (0, -1, 1, 0, 0, -1)[k]
                if yy % bh == bh - 1 or xx % bw == 0:
                    t -= 3
                elif yy % bh == bh - 2:
                    t += 1
                elif hash_(x, y, 9) % 23 == 0:
                    t -= 1
                f.set(x, y, T("stone", t))
    return Paint(fn)


def firebrick(d=0, bw=5, bh=3):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                xx = x + (bw // 2 if (y // bh) % 2 else 0)
                f.set(x, y, T("firebrick", d - 3 if y % bh == bh - 1 or xx % bw == bw - 1 else d + (hash_(xx // bw, y // bh, 5) % 3 - 1)))
    return Paint(fn)


def timber(d=0, along=False):
    """Weathered baulk: long grain, a few checks."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = (y, x) if along else (x, y)
                h = hash_(a, (b + hash_(a, 2) % 11) // 13, 2) % 8
                f.set(x, y, T("timber", d + (0, 0, 1, -1, 0, -1, 0, -3 if hash_(a, b // 7) % 3 == 0 else 0)[h]))
    return Paint(fn)


def ballast():
    """Crushed stone: single stones two or three pixels across, each lit on top."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                s = (y // 2) % 2
                k = hash_((x + s) // 3, y // 2, 17) % 7
                f.set(x, y, T("ballast", (-2, -1, 0, 1, 0, -1, 2)[k] - (2 if (x + s) % 3 == 2 and hash_(x, y) % 2 else 0)))
    return Paint(fn)


def ribbed(m, tones=(1, 0, -3, -1), d=0, vertical=True):
    """Fins, corrugation, insulator sheds: a repeating profile."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, d + tones[(x if vertical else y) % len(tones)]))
    return Paint(fn)


def porcelain():
    return ribbed("porcelain", (2, 0, -3), 0, False)


def glass(d=0, m="glass"):
    """Dark glazing with one soft diagonal reflection."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = (x + y) % 34
                f.set(x, y, T(m, d + (1 if 6 <= k < 13 or k == 15 else 0) - (1 if y < 2 else 0)))
    return Paint(fn)


def window(x, y, w, h, m="glass", d=0, frame="charcoal", mull=0, light=False):
    """Glazing set in a rubber gasket, with mullions."""
    def fn(f):
        X, Y = P(x, w, f.w), P(y, h, f.h)
        f.rect(X - 1, Y - 1, w + 2, h + 2, T(frame, -2))
        g = Paint(lambda q: glass(d, m).fn(q))
        (emit(at(X, Y, w, h, g)) if light else at(X, Y, w, h, g)).fn(f)
        if mull:
            for i in range(mull, w - 2, mull):
                f.rect(X + i, Y, 1, h, T(frame, -1))
    return Paint(fn)


def chequer(m, d=0):
    """Raised-pattern floor plate: small ticks, alternating."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if y % 4 == 1 and x % 6 == 1 or y % 4 == 3 and x % 6 == 4:
                    f.step(x, y, 1)
    return flat(m, d) + Paint(fn)


def grate(m="galv", d=-2):
    """Open walkway grating, dark between the bars."""
    return Paint(lambda f: [f.set(x, y, T(m, d if x % 3 == 0 else d - 2 if y % 6 == 0 else -4)) for y in range(f.h) for x in range(f.w)])


def rollers(d=0, pitch=5):
    """A roller table from above: lit crown, shaded flanks, dark gaps."""
    return ribbed("steel", (-1, 1, 1, -1, -4)[:pitch], d, False)


# ---- marks ---------------------------------------------------------------------------
_F = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-/", (
    "25755 65656 34443 65556 74647 74644 34553 55755 72227 11153 55655 44447 57755 65555 25552 65644 25563 65655 34216 72222 55557 55552 55775 55255 55222 71247 "
    "75557 26222 61247 61216 55711 74616 34757 71222 75757 75711 00700 11244").split()))


def text(s, x, y, m="stencil", d=-1):
    """Stencil lettering, 3 by 5."""
    def fn(f):
        X, Y = P(x, 4 * len(s) - 1, f.w), P(y, 5, f.h)
        for i, c in enumerate(s):
            for j, r in enumerate(_F.get(c, "00000")):
                for k in range(3):
                    if int(r) >> (2 - k) & 1:
                        f.set(X + 4 * i + k, Y + j, T(m, d))
    return Paint(fn)


def bars(n, m="stencil", x=3, y=3, w=2, h=9, gap=2):
    """Tier: a count of stencilled bars."""
    W = n * (w + gap) - gap
    return Paint(lambda f: [f.rect(P(x, W, f.w) + i * (w + gap), P(y, h, f.h), w, h, T(m)) for i in range(n)])


def hazard(x, y, w, h, s=4):
    return at(x, y, w, h, diagonal(T("safety", 0), T("ink", 0), s))


def nameplate(x, y, w=9, h=5, m="steel"):
    """A maker's plate: bright sheet with lines of engraving."""
    def fn(f):
        X, Y = P(x, w, f.w), P(y, h, f.h)
        f.rect(X, Y, w, h, T(m, 1))
        for j in range(1, h - 1, 2):
            for i in range(1, w - 1):
                if hash_(i, j, 6) % 4:
                    f.set(X + i, Y + j, T(m, -3))
    return Paint(fn)


def warning(x, y):
    """A small triangular warning placard."""
    def fn(f):
        X, Y = P(x, 5, f.w), P(y, 5, f.h)
        for j, (a, b) in enumerate(((2, 3), (2, 3), (1, 4), (1, 4), (0, 5))):
            f.rect(X + a, Y + j, b - a, 1, T("safety"))
        f.rect(X + 2, Y + 2, 1, 2, T("ink"))
    return Paint(fn)


def gauge(x, y, m="stencil"):
    """A dial gauge, 4 across."""
    def fn(f):
        X, Y = P(x, 4, f.w), P(y, 4, f.h)
        f.rect(X, Y, 4, 4, T("charcoal", -2)), f.rect(X + 1, Y + 1, 2, 2, T(m)), f.set(X + 2, Y + 1, T("signal"))
    return Paint(fn)


# ---- cut-out drawings on thin boxes ------------------------------------------------------
def ladder(m="safety", d=-1, pitch=5):
    """Two stiles, rungs 5 apart."""
    return Paint(lambda f: [f.set(x, y, T(m, d) if x in (0, f.w - 1) else T("steel", 0) if y % pitch == 2 else None) for y in range(f.h) for x in range(f.w)])


def railing(m="safety", d=-1, post=14):
    """Handrail 17 high: top rail, knee rail, toe board, posts."""
    def fn(f):
        n = max(1, round((f.w - 1) / post))
        ps = {round(i * (f.w - 1) / n) for i in range(n + 1)}
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, d + (y == 0)) if y in (0, f.h // 2) or x in ps else T(m, d - 1) if y >= f.h - 2 else None)
    return Paint(fn)


def lattice(m="galv", d=0, panel=None, edge=1, t=.8):
    """Angle-iron lattice: stiles, horizontals and crossed diagonals."""
    def fn(f):
        ph = panel or max(6, round(f.w * 1.1))
        for y in range(f.h):
            k = y % ph
            for x in range(f.w):
                u = k * (f.w - 1) / (ph - 1)
                on = x < edge or x >= f.w - edge or k == 0
                dg = abs(x - u) < t or abs((f.w - 1 - x) - u) < t
                f.set(x, y, T(m, d) if on else T(m, d - 1) if dg else None)
    return Paint(fn)


def spokes(m, d=0, rim=4, hub=5, n=6, thick=1.6):
    """A cast wheel: rim, hub and tapering spokes, open between."""
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r = math.hypot(dx, dy)
                if r > f.w / 2:
                    continue
                on = r >= f.w / 2 - rim or r <= hub
                if not on:
                    a = math.atan2(dy, dx) % (2 * math.pi / n)
                    a = min(a, 2 * math.pi / n - a)
                    on = r * math.sin(a) < thick
                f.set(x, y, T(m, d + (1 if r >= f.w / 2 - 1.2 or hub - 1.3 < r <= hub else 0)) if on else None)
    return Paint(fn)


def rotor(m="steel", d=-1, n=5):
    """Fan blades seen through nothing: hub and pitched blades."""
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r, a = math.hypot(dx, dy), (math.atan2(dy, dx) / (2 * math.pi) * n) % 1
                f.set(x, y, T(m, d + (a < .2)) if r < 2.2 or r < f.w / 2 and a < .55 else None)
    return Paint(fn)


def round_cut(paint, hole=0, n=0):
    """Trim a square face to the many-sided shape a drum of `n` facets has."""
    def fn(f):
        paint.fn(f)
        c, R = (f.w - 1) / 2, f.w / 2
        m = n or sides(round(R))
        ax = [(math.cos(2 * math.pi * k / m), math.sin(2 * math.pi * k / m)) for k in range(m)]
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - (f.h - 1) / 2
                if max(dx * a + dy * b for a, b in ax) > R - .2 or math.hypot(dx, dy) < hole:
                    f.set(x, y, None)
    return Paint(fn)


def sides(r):
    return 8 if r < 6 else 12 if r < 11 else 16 if r < 24 else 20


# ---- the shading pass -----------------------------------------------------------------------
PAINTS = {"blue", "oxide", "yellow", "orange", "green", "white", "kiosk", "radome", "cream", "drab", "maroon"}
DARK = {"charcoal", "cast", "rubber", "graphite", "timber"}
LIGHT = {"up": 1.0, "north": .8, "south": .8, "east": .6, "west": .6, "down": .5}
REACH = (1, 2, 3, 5, 8, 12)
HIT = (1., .85, .7, .5, .3, .16)
PAD = 16


class Grid:
    """Solid voxels of a model's still parts, padded, with the ground under them."""

    def __init__(self, boxes, rounds, y0):
        lo = [min([b.lo[k] for b in boxes] + [r[0][k] for r in rounds] + [0]) - PAD for k in range(3)]
        hi = [max([b.hi[k] for b in boxes] + [r[1][k] for r in rounds] + [1]) + PAD for k in range(3)]
        self.lo, self.n = lo, [h - l for l, h in zip(lo, hi)]
        nx, ny, nz = self.n
        self.sy, self.sz = nx, nx * ny
        g = self.g = bytearray(nx * ny * nz)
        if y0 is not None:
            run = b"\1" * (nx * (y0 - lo[1]))
            for z in range(nz):
                o = z * self.sz
                g[o:o + len(run)] = run
        for b in boxes:
            run = b"\1" * (b.hi[0] - b.lo[0])
            for z in range(b.lo[2] - lo[2], b.hi[2] - lo[2]):
                for y in range(b.lo[1] - lo[1], b.hi[1] - lo[1]):
                    o = z * self.sz + y * nx + b.lo[0] - lo[0]
                    g[o:o + len(run)] = run
        for rl, rh, a, r in rounds:
            s, t = [k for k in range(3) if k != a]
            cs, ct = (rl[s] + rh[s]) / 2, (rl[t] + rh[t]) / 2
            p = [0, 0, 0]
            for i in range(rl[s], rh[s]):
                for j in range(rl[t], rh[t]):
                    if math.hypot(i + .5 - cs, j + .5 - ct) <= r - .6:
                        for k in range(rl[a], rh[a]):
                            p[s], p[t], p[a] = i, j, k
                            g[self.at(*p)] = 1

    def at(self, x, y, z):
        return (z - self.lo[2]) * self.sz + (y - self.lo[1]) * self.sy + x - self.lo[0]


_G = {}


def _grid(model, part):
    if _G.get("model") is not model:
        _G.clear()
        _G["model"] = model
        _G["of"] = {id(b): p for p in model.parts for b in p.boxes}
        _G["top"] = model.height()
    key = id(part) if part.moves else tuple(part.shapes or ())
    if key not in _G:
        ps = [part] if part.moves else [p for p in model.parts if not p.moves and not p.strip and (not p.shapes or part.shapes and set(part.shapes) <= set(p.shapes))]
        _G[key] = Grid([b for p in ps for b in p.boxes if b.solid and not b.rot], [r for p in ps for r in getattr(p, "rounds", ())], None if part.moves else 0)
    return _G[key]


def smooth(x, y, s, seed):
    """Value noise in -1..1 with cells `s` wide."""
    X, Y = x / s, y / s
    i, j = math.floor(X), math.floor(Y)
    a, b = X - i, Y - j
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    v = [hash_(i + p, j + q, seed) % 1000 / 500 - 1 for q in (0, 1) for p in (0, 1)]
    return (v[0] * (1 - a) + v[1] * a) * (1 - b) + (v[2] * (1 - a) + v[3] * a) * b


SOFT = {"early": 1.0, "middle": .8, "late": .3}
WEAR = {"early": 1.0, "middle": .6, "late": .12}


def finish(f, d, pos, model, box):
    """Light, occlusion, dirt and wear for one face, worked out in brightness
    and then snapped to the material's tones."""
    if box.glow:
        return
    part = _G["of"][id(box)] if _G.get("model") is model and id(box) in _G["of"] else None
    if part is None:
        _G.clear()
        _grid(model, next(p for p in model.parts for b in p.boxes if b is box))
        part = _G["of"][id(box)]
    grid = _grid(model, part)
    g, lo, n3 = grid.g, grid.lo, grid.n
    wear, calm = WEAR[model.era], SOFT[model.era]
    n, ua, us, va, vs = DIRS[d]
    nrm = n
    if box.rot:
        z0 = spin((0, 0, 0), (box.rot[0], box.rot[1], (0, 0, 0)))
        nrm = tuple(a - b for a, b in zip(spin(n, (box.rot[0], box.rot[1], (0, 0, 0))), z0))
    # tangents, by the way the face lies in the world
    ref = (0, 1, 0) if abs(nrm[1]) < .8 else (0, 0, 1)
    u = (nrm[1] * ref[2] - nrm[2] * ref[1], nrm[2] * ref[0] - nrm[0] * ref[2], nrm[0] * ref[1] - nrm[1] * ref[0])
    L = math.sqrt(sum(a * a for a in u))
    u = tuple(a / L for a in u)
    v = (u[1] * nrm[2] - u[2] * nrm[1], u[2] * nrm[0] - u[0] * nrm[2], u[0] * nrm[1] - u[1] * nrm[0])   # up the face
    if abs(nrm[1]) < .8 and v[1] < 0:
        v = tuple(-a for a in v)
    side = abs(nrm[1]) < .5
    rays = [((1, 0, 0), 1), ((1, 1, 0), 1), ((1, -1, 0), 1), ((1, 0, 1), 1.6 if side else 1), ((1, 0, -1), .6 if side else 1), ((1, 0, 2.2) if side else (1, 1, 1), 1.4 if side else 1)]
    table, total = [], 0
    for (a, b, c), w in rays:
        q = [nrm[k] * a + u[k] * b + v[k] * c for k in range(3)]
        m = max(abs(x) for x in q)
        table.append(([(round(q[0] / m * r) + round(q[1] / m * r) * grid.sy + round(q[2] / m * r) * grid.sz, h * w) for r, h in zip(REACH, HIT)]))
        total += w
    # smooth the fixed one-level-per-direction light round curved and sloped faces
    want = nrm[0] ** 2 * .6 + nrm[2] ** 2 * .8 + nrm[1] ** 2 * (1 if nrm[1] > 0 else .5)
    ax, ay, az = (abs(a) for a in nrm)
    got = (1 if nrm[1] > 0 else .5) if ay >= max(ax, az) - 1e-6 else .8 if az >= ax - 1e-6 else .6
    turned = math.log(want / got) if box.rot else 0
    top = max(24, _G["top"])
    seed = (abs(n[0]) * 3 + abs(n[2]) * 5 + 1) + (0 if n[0] + n[2] > 0 else 9)
    painted = getattr(box, "clean", False)
    W, H = f.w, f.h
    big = W >= 6 and H >= 6
    dn = [0, 0, 0]
    dn[va] = -vs
    du = [0, 0, 0]
    du[ua] = us
    ol = du[0] + du[1] * grid.sy + du[2] * grid.sz
    ot = dn[0] + dn[1] * grid.sy + dn[2] * grid.sz
    on = n[0] + n[1] * grid.sy + n[2] * grid.sz
    size = len(g)
    base, ofs = [], 0
    for j in range(H):
        for i in range(W):
            t = f.px[j][i]
            if not t or len(t) > 2:
                continue
            m, tone = t
            x, y, z = pos(i, j)
            if box.rot:
                wx, wy, wz = spin((x + .5 + n[0] * 1.2, y + .5 + n[1] * 1.2, z + .5 + n[2] * 1.2), box.rot)
                X, Y, Z = math.floor(wx), math.floor(wy), math.floor(wz)
            else:
                X, Y, Z = x + n[0], y + n[1], z + n[2]
            A, B, C = X - lo[0], Y - lo[1], Z - lo[2]
            occ = 0
            if 12 <= A < n3[0] - 12 and 12 <= B < n3[1] - 12 and 12 <= C < n3[2] - 12:
                k = C * grid.sz + B * grid.sy + A
                if g[k] and not box.rot:
                    continue                            # buried
                for ray in table:
                    for o, w in ray:
                        if g[k + o]:
                            occ += w
                            break
            else:
                k = None
            light = -1.0 * (occ / total) ** 1.15 + turned
            a, b = (X + Z, Y) if side else (X, Z)
            soft = (smooth(a, b, 13, seed) * .5 + smooth(a, b, 5, seed + 1) * .5) * calm
            if part.moves:
                light += .05 * soft
            elif side:
                light += .07 * soft + .10 * min(1, Y / top) - .06
                if Y < 14 and m not in DARK:
                    light -= .13 * (1 - Y / 14) * (1 + soft)            # splash and dirt at the foot
                elif Y < 9:
                    light += .16 * (1 - Y / 9) * (1 + soft)             # dust on dark metal
            else:
                light += .09 * soft
            # dribbles from the top edge and from joints
            if side and H >= 14 and wear > .2 and not painted:
                h = hash_(a, seed, 31)
                if h % 13 == 0 and j < 5 + h // 13 % (H * 2 // 3):
                    light -= .045 if m == "concrete" else .11
            edge = big and (j == 0 or i == 0 or i == W - 1)
            if edge and k is not None and not box.rot:
                q = k - on
                free = not g[q + ot] if j == 0 else not g[q - ol] if i == 0 else not g[q + ol]
                if j == 0 and side and free and not g[k + ot]:
                    light += .13                                        # light catches the top arris
                if free and m in PAINTS and wear > .2 and not painted:
                    c = smooth(a + b * 3, b + a * 2, 6, seed + 7)
                    if c > .9 - .42 * wear and hash_(X, Y, Z) % 4:
                        f.px[j][i] = ("steel", 3) if c > 1.02 - .42 * wear else ("primer", 1)
                        continue
            if side and wear > .2 and m in ("charcoal", "cast", "galv") and not painted and Y < 26 and model.footprint != (1, 1):
                if smooth(a, b, 7, seed + 3) > .62 and hash_(X, Y, Z, 5) % 3 == 0:
                    f.px[j][i] = ("rust", 2 + hash_(X, Z, 8) % 2)
                    continue
            s = tone + light / STEP[m] + (hash_(X, Y * 7 + Z, 77) % 100 / 100 - .5) * .22 * calm
            f.px[j][i] = (m, max(0, min(len(PALETTE.ramps[m]) - 1, math.floor(s + .5))))
