"""Surfaces, marks and the lighting-and-wear pass.

Painters draw structure only: seams, doors, bolts, gauges. All shading is in
`finish`: occlusion read from the model's own boxes, sun on upward faces, soft
low-frequency weathering, and paint worn off where hands, boots and tools go.
One texel is about 6 cm, so a bolt is one texel and a door 14 by 32."""
from kit.model import DIRS, SIDES
from kit.paint import Paint, at, diagonal, emit, glyph, hash_, hole, rect, solid   # noqa: F401
from palette import BASE

NOTHING = Paint(lambda f: None)


def T(m, d=0):
    return (m, max(0, BASE[m] + d))


def flat(m, d=0):
    return solid(*T(m, d))


def px(x, y, m, d=0, w=1, h=1):
    return Paint(lambda f: f.rect(x if x >= 0 else f.w + x, y if y >= 0 else f.h + y, w, h, T(m, d)))


def shift(d):
    return Paint(lambda f: [f.step(x, y, d) for y in range(f.h) for x in range(f.w)])


def noise(x, y, s, seed=0):
    """Smooth value noise, 0 to 1, with features about `s` texels across."""
    gx, gy = x / s, y / s
    i, j = int(gx // 1), int(gy // 1)
    u, v = gx - i, gy - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    h = lambda a, b: (hash_(a, b, seed) & 1023) / 1023               # noqa: E731
    return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v


# ---- plate work --------------------------------------------------------------------
def weld(axis, k, d=-1):
    """A weld line at `k` (negative from the far edge) with a lit lower lip."""
    def fn(f):
        q = k if k >= 0 else (f.h if axis == "h" else f.w) + k
        for i in range(f.w if axis == "h" else f.h):
            a, b = ((i, q), (i, q + 1)) if axis == "h" else ((q, i), (q + 1, i))
            f.step(*a, d)
            if (i * 7) % 11 < 8:
                f.step(*b, 1)
    return Paint(fn)


def boltrow(x, y, n, dx=4, dy=0, m="steel", d=0):
    """Single bolts with the shade under each."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
        for i in range(n):
            f.set(X + i * dx, Y + i * dy, T(m, d) if m else f.get(X + i * dx, Y + i * dy))
            f.step(X + i * dx, Y + i * dy + 1, -1)
    return Paint(fn)


def rivetrow(axis, k, pitch=3, start=1):
    """Rivets in the paint: a lit head and its shade."""
    def fn(f):
        q = k if k >= 0 else (f.h if axis == "h" else f.w) + k
        for i in range(start, (f.w if axis == "h" else f.h) - 1, pitch):
            a, b = (i, q) if axis == "h" else (q, i)
            f.step(a, b, 1), f.step(a, b + 1, -1)
    return Paint(fn)


def door(x, y, w, h, handle="r", vent=0, sign=None):
    """An access door: gap, lit top lip, hinges one side, a handle the other."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
        for i in range(w):
            f.step(X + i, Y, -2), f.step(X + i, Y + h - 1, -2), f.step(X + i, Y + 1, 1)
        for j in range(1, h - 1):
            f.step(X, Y + j, -2), f.step(X + w - 1, Y + j, -2)
        hx, kx = (X + 1, X + w - 3) if handle == "r" else (X + w - 2, X + 2)
        for q in (Y + 3, Y + h - 5):
            f.rect(hx, q, 1, 2, T("steel", -1))
        f.rect(kx, Y + h // 2 - 1, 1, 3, T("steel", 1)), f.step(kx, Y + h // 2 + 2, -2)
        for k in range(vent):
            for i in range(3, w - 3):
                f.step(X + i, Y + 4 + 2 * k, -2)
        if sign:
            f.rect(X + w // 2 - 1, Y + 5 + 2 * vent, 3, 3, T(sign, 1)), f.set(X + w // 2, Y + 6 + 2 * vent, T("ink"))
    return Paint(fn)


def louvre(x, y, w, h, m=None, d=0):
    """A pressed louvre bank: each blade is a shadow over a lit lip."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
        for j in range(h):
            for i in range(w):
                f.step(X + i, Y + j, (-2, 0, 1)[j % 3])
    return Paint(fn)


def conduit(pts, m="galv", d=0, clip=8):
    """Conduit drawn on a face as a run of points: a lit line, its shadow, and
    a saddle clip every few texels."""
    def fn(f):
        n = 0
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            L = max(abs(x1 - x0), abs(y1 - y0))
            for i in range(L + 1):
                x, y = x0 + (x1 - x0) * i // max(1, L), y0 + (y1 - y0) * i // max(1, L)
                n += 1
                f.set(x, y, T(m, d + (1 if n % clip == 0 else 0)))
                if y0 == y1:
                    f.step(x, y + 1, -1)
                else:
                    f.step(x + 1, y, -1)
    return Paint(fn)


def gauge(x, y, d=3):
    """An instrument dial: bezel, white face, needle."""
    def fn(f):
        f.rect(x, y, d, d, T("steel", -1))
        f.rect(x, y, d - 1, d - 1, T("stencil", 1)), f.set(x + d // 2, y + d // 2, T("ink"))
        f.step(x, y + d, -1), f.step(x + 1, y + d, -1)
    return Paint(fn)


def plateplate(x, y, w=6, h=4):
    """A maker's plate: dull aluminium with a line or two of text."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
        f.rect(X, Y, w, h, T("alu", 0))
        for j in range(1, h, 2):
            for i in range(1, w - 1):
                if (i * 3 + j) % 4:
                    f.set(X + i, Y + j, T("ink", 1))
    return Paint(fn)


def slots(d=0, axis="h", every=6):
    def fn(f):
        for k in range(every // 2, f.h if axis == "h" else f.w, every):
            for i in range(f.w if axis == "h" else f.h):
                a = (i, k) if axis == "h" else (k, i)
                f.set(*a, T("steel", d - 2))
                f.step(a[0] + (axis != "h"), a[1] + (axis == "h"), 1)
    return flat("steel", d) + Paint(fn)


def chequer(m, d=0):
    def fn(f):
        for y in range(0, f.h):
            for x in range(0, f.w):
                if (x % 4, y % 4) in ((0, 0), (2, 2)):
                    f.step(x, y, 1)
    return flat(m, d) + Paint(fn)


def grating(m="galv", d=0):
    """Open bar grating: bearing bars over dark, a cross rod every eight."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, d - 1) if y % 8 == 0 or x in (0, f.w - 1) or y == f.h - 1 else T(m, d - 1) if x % 2 == 0 else T("charcoal", -1))
    return Paint(fn)


def rows(m, tones, d=0):
    return Paint(lambda f: [f.rect(0, y, f.w, 1, T(m, d + tones[y % len(tones)])) for y in range(f.h)])


def cols(m, tones, d=0):
    return Paint(lambda f: [f.rect(x, 0, 1, f.h, T(m, d + tones[x % len(tones)])) for x in range(f.w)])


def rollers(d=0, axis="h"):
    """Conveyor rollers from above, four texels a roller, set in side frames."""
    return (rows if axis == "h" else cols)("steel", (0, 1, 0, -2), d)


def concrete(d=0):
    return flat("concrete", d)


def beam(m="charcoal", d=0):
    """A rolled section side on: lit flange, shaded web, lit lower flange."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T(m, d - 1))
        f.rect(0, 0, f.w, 1, T(m, d + 1))
        if f.h > 3:
            f.rect(0, 1, f.w, 1, T(m, d - 2)), f.rect(0, f.h - 1, f.w, 1, T(m, d))
    return Paint(fn)


def brushed(d=0, along=False):
    """Stainless sheet: very soft bands."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = noise((y if along else x), 3, 5, 9)
                f.set(x, y, T("stainless", d + (1 if k > .66 else -1 if k < .2 else 0)))
    return Paint(fn)


def stonework(d=0, bw=12, bh=8):
    """Dressed blocks: 70 by 45 cm. Joints only a tone or two down; the face of
    each block is lit along its top arris."""
    def fn(f):
        for y in range(f.h):
            b = f.h - 1 - y
            r, k = b // bh, b % bh
            for x in range(f.w):
                xx = x + (bw // 2 if r % 2 else 0)
                t = hash_(xx // bw, r, 7) % 5
                v = (0, 0, 1, -1, 0)[t]
                if k == bh - 1 or xx % bw == 0:
                    v = -2
                elif k == bh - 2 and hash_(x, r) % 4:
                    v += 1
                f.set(x, y, T("stone", d + v))
    return Paint(fn)


def firebrick(d=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                xx = x + (3 if (y // 3) % 2 else 0)
                f.set(x, y, T("firebrick", d - 2) if y % 3 == 2 or xx % 6 == 5 else T("firebrick", d + (hash_(xx // 6, y // 3, 5) % 3 == 0)))
    return Paint(fn)


def glass(d=0):
    """Dark glazing with a soft slanting sky reflection."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = (x + y * 1.5 + 5) % 34
                f.set(x, y, T("glass", d + (1 if k < 7 else 0) + (1 if y < 2 else 0)))
    return Paint(fn)


# ---- marks --------------------------------------------------------------------------
def bars(n, m="stencil", x=2, y=2, w=3, h=9, gap=2, d=0):
    """Tier: a count of stencilled bars, slightly worn."""
    def fn(f):
        X = x if x >= 0 else f.w + x - (w + gap) * n + gap + 1
        Y = y if y >= 0 else f.h + y - h + 1
        for i in range(n):
            for j in range(h):
                for k in range(w):
                    if noise(i * 9 + k + 40, j + 40, 2.5, n) < .93:
                        f.set(X + i * (w + gap) + k, Y + j, T(m, d))
    return Paint(fn)


FONT = {c: g.split("/") for c, g in {
    "A": ".#./#.#/###/#.#/#.#", "B": "##./#.#/##./#.#/##.", "C": ".##/#../#../#../.##", "D": "##./#.#/#.#/#.#/##.", "E": "###/#../##./#../###", "F": "###/#../##./#../#..",
    "G": ".##/#../#.#/#.#/.##", "H": "#.#/#.#/###/#.#/#.#", "I": "#/#/#/#/#", "L": "#../#../#../#../###", "M": "#.#/###/###/#.#/#.#", "N": "##./#.#/#.#/#.#/#.#",
    "O": "###/#.#/#.#/#.#/###", "P": "##./#.#/##./#../#..", "R": "##./#.#/##./#.#/#.#", "S": ".##/#../.#./..#/##.", "T": "###/.#./.#./.#./.#.", "V": "#.#/#.#/#.#/#.#/.#.",
    "0": "###/#.#/#.#/#.#/###", "1": ".#/##/.#/.#/.#", "2": "##./..#/.#./#../###", "3": "##./..#/.#./..#/##.", "4": "#.#/#.#/###/..#/..#", "5": "###/#../##./..#/##.",
    "7": "###/..#/.#./.#./.#.", "-": ".../.../###/.../...", " ": "../../../../.."}.items()}


def words(s, x, y, m="stencil", d=-1):
    """Stencilled lettering, five texels (30 cm) high."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
        for c in s:
            for j, r in enumerate(FONT[c]):
                for i, q in enumerate(r):
                    if q == "#":
                        f.set(X + i, Y + j, T(m, d))
            X += len(FONT[c][0]) + 1
    return Paint(fn)


def hazard(x, y, w, h, s=3):
    return at(x, y, w, h, diagonal(T("safety", 0), ("ink", 1), s))


def sign(x, y, m="safety"):
    """A 30 cm warning plate."""
    return Paint(lambda f: (f.rect(x, y, 5, 5, T(m, 0)), f.rect(x + 2, y + 1, 1, 2, T("ink")), f.set(x + 2, y + 4, T("ink")), [f.step(x + i, y + 5, -1) for i in range(5)]))


def lamp(x, y, m, tone=0, w=1, h=1):
    return emit(rect(x, y, w, h, m, tone))


# ---- cut-out drawings on thin boxes ------------------------------------------------
def ladder(m="safety", d=0, pitch=5):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, d) if x in (0, f.w - 1) else T(m, d - 1) if (f.h - 1 - y) % pitch == 2 else None)
    return Paint(fn)


def railing(m="safety", d=0, post=16, kick="charcoal", ends=True):
    """Guardrail: top rail, knee rail, posts, and a two-texel kick plate."""
    def fn(f):
        n = max(1, round((f.w - 1) / post))
        ps = {round(i * (f.w - 1) / n) for i in range(n + 1)}
        for y in range(f.h):
            for x in range(f.w):
                on = y == 0 or y == 8 or (x in ps)
                k = kick and y >= f.h - 2
                f.set(x, y, T(kick, 1 if y == f.h - 2 else 0) if k else T(m, d + (1 if y == 0 else 0)) if on else None)
    return Paint(fn)


def cage(m="safety", d=-1, hoop=12, bar=4):
    """Ladder cage: hoops and vertical flats."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, d) if y % hoop == 0 or y == f.h - 1 or x % bar == 0 or x == f.w - 1 else None)
    return Paint(fn)


def mesh(m="safety", d=-1, frame=True):
    """Machine guard: a tube frame and welded mesh."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = x in (0, f.w - 1) or y in (0, f.h - 1)
                f.set(x, y, T(m, d + 1) if e and frame else T("charcoal", 1) if (x % 4 == 0 or y % 4 == 0) else None)
    return Paint(fn)


def lattice(m, d=0, chord=3, panel=None):
    """Truss side: chords, struts, crossed diagonals, open between."""
    def fn(f):
        n = max(1, round(f.h / (panel or f.w * 1.1)))
        ph = f.h / n
        for y in range(f.h):
            k = (y % ph) / ph
            for x in range(f.w):
                u = k * (f.w - 1)
                on = x < chord or x >= f.w - chord
                br = (y % ph) < 2 or abs(x - u) < 1.1 or abs(f.w - 1 - x - u) < 1.1
                f.set(x, y, T(m, d) if on else T(m, d - 1) if br or y >= f.h - 2 else None)
    return Paint(fn)


def disc(m, d=0, inner=None, rim=None, spokes=0, hub=0, r=None, bolts=0):
    """A round plate cut out of a square face; optional rim, hub, spokes."""
    from math import atan2, cos, pi, sin

    def fn(f):
        c, R = (f.w - 1) / 2, r or f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                q = (dx * dx + dy * dy) ** .5
                t = None
                if q <= R:
                    t = T(m, d)
                    if spokes and hub < q < R - (rim or 2):
                        a = atan2(dy, dx) * spokes / (2 * pi)
                        t = T(m, d - 1) if abs(a - round(a)) * 2 * pi / spokes * q < 1.1 else None
                    elif rim and q > R - rim:
                        t = T(m, d + 1)
                    if inner and q < inner[0]:
                        t = T(inner[1], inner[2])
                f.set(x, y, t)
        for i in range(bolts):
            a = 2 * pi * (i + .5) / bolts
            f.set(round(c + (R - 2) * cos(a)), round(c + (R - 2) * sin(a)), T("steel", 0))
    return Paint(fn)


def fan(m="steel", d=-1, n=5):
    from math import atan2, pi

    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                q = (dx * dx + dy * dy) ** .5
                a = (atan2(dy, dx) / (2 * pi) * n + q * .06) % 1
                f.set(x, y, T(m, d) if q <= 2 or (q <= f.w / 2 and a < .55) else None)
    return Paint(fn)


def finned(m="charcoal", d=0, axis="v"):
    return (cols if axis == "v" else rows)(m, (0, -2), d + 1)


# ---- lighting and wear ----------------------------------------------------------------
EARLY, MIDDLE, LATE = 0, 1, 2
ERA = {"transport-belt": EARLY, "inserter": EARLY, "assembling-machine-1": EARLY, "stone-furnace": EARLY, "small-electric-pole": EARLY,
       "express-transport-belt": LATE, "assembling-machine-3": LATE, "lab": LATE, "beacon": LATE}
PAINTS = {"blue", "oxide", "yellow", "orange", "green", "kiosk", "white", "radome"}
DARK = {"charcoal", "cast", "rubber", "graphite", "stone", "timber"}
STILL = {"stencil", "ink", "signal", "glass", "litglass"}
_VOX, _PART = {}, {}


def _vox(model, box):
    if _PART.get("model") is not model:
        _PART.clear(), _VOX.clear()
        _PART["model"] = model
        for p in model.parts:
            for q in p.boxes:
                _PART[id(q)] = p
    part = _PART[id(box)]
    key = (id(part), box.rot)
    if key not in _VOX:
        _VOX[key] = model._voxels(part, box.rot)
    return _VOX[key]


OVER = ((1, 1.5), (2, 1.3), (4, 1.0), (7, .75), (11, .5), (16, .3))
BESIDE = ((1, .7), (2, .5), (4, .25))
BELOW = ((1, .8), (2, .45), (4, .2))
COVER = ((3, 1.4), (8, 1.1), (16, .8), (28, .5), (44, .3))


def _first(vox, q, step, table):
    for k, w in table:
        if (q[0] + step[0] * k, q[1] + step[1] * k, q[2] + step[2] * k) in vox:
            return w
    return 0


def shade(q, d, n, vox, top):
    """Tones of darkness at the open cell `q` in front of a texel."""
    if d == "down":
        return 1.5
    if d == "up":
        s = _first(vox, q, (0, 1, 0), COVER)
        return s + sum(_first(vox, q, e, BESIDE) for e in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1))) - .35
    u = (n[2], 0, n[0])
    s = _first(vox, q, (0, 1, 0), OVER)
    s = max(s, .7 * _first(vox, (q[0] + 3 * n[0], q[1], q[2] + 3 * n[2]), (0, 1, 0), OVER))
    s += _first(vox, q, u, BESIDE) + _first(vox, q, (-u[0], 0, -u[2]), BESIDE)
    s += _first(vox, q, (0, -1, 0), BELOW) if q[1] > 1 else .6
    s += _first(vox, q, n, ((4, .5), (9, .25)))
    return s


def rot_end(box, d):
    """The end faces of a drum's crossed slabs overlap, so they must stay one tone."""
    return d in getattr(box, "ends", ())


def finish(f, d, pos, model, box):
    if getattr(box, "raw", False):
        return
    if rot_end(box, d):
        return
    era = ERA.get(model.name, MIDDLE)
    amp = (.85, .72, .42)[era]
    if model.name in ('lab', 'beacon'):
        amp = .3
    n, side, up = DIRS[d][0], d in SIDES, d == "up"
    solid_, rot = box.solid, box.rot
    vox = _vox(model, box) if solid_ else None
    small = model.footprint == (1, 1)
    seed = DIRS[d][1] * 3 + (int(rot[1] * 10) & 255 if rot else 0) + (1 if d in ("north", "east") else 0)
    if model.name == "stone-wall":
        from wall import surface
        surface(f, d, pos)
        amp = .6
    wallish = model.name == "stone-wall"
    for j in range(f.h):
        for i in range(f.w):
            t = f.get(i, j)
            if not t or len(t) > 2:
                continue
            x, y, z = pos(i, j)
            m = t[0]
            a, b = (x, z) if not side else (x + z, y)
            s = 0
            edge = False
            if solid_:
                q = (x + n[0], y + n[1], z + n[2])
                s = min(3, .85 * shade(q, d, n, vox, 0))        # the presenter and the game darken corners a little too
                if side and j == 0 and (x, y + 1, z) not in vox and (q[0], y + 1, q[2]) not in vox:
                    edge = True
                elif (i in (0, f.w - 1) or (up and j in (0, f.h - 1))) and f.w > 3 and f.h > 3:
                    ua, us = DIRS[d][1], DIRS[d][2]
                    o = [x, y, z]
                    if i in (0, f.w - 1):
                        o[ua] += us if i else -us
                    else:
                        o[DIRS[d][3]] += DIRS[d][4] if j else -DIRS[d][4]
                    edge = tuple(o) not in vox and (o[0] + n[0], o[1] + n[1], o[2] + n[2]) not in vox
            else:
                s = getattr(box, "dim", 0)
            if m in STILL:
                if s > 1.4:
                    f.step(i, j, -1)
                continue
            v = -s
            if m not in ("primer", "rust"):
                v += (noise(a + 900, b + 900, 15, seed) - .5) * 1.6 * amp + (noise(a + 900, b + 900, 4, seed + 5) - .5) * .45 * amp
                if side and not wallish:                                 # rain runs straight down
                    v += (noise(a + 900, b / 14 + 60, 1.6, seed + 8) - .5) * .8 * amp
                if edge:
                    v += .55 if side else .3
            if side and solid_ and not rot and y < 7 and not wallish:    # splash and dust at the foot
                k = noise(a + 900, 7, 3, 3) * 7
                if y < k:
                    v += .8 if m in DARK else -.7
            if edge and m in PAINTS and era != LATE:                     # paint gone at corners, in runs
                k = noise(a + 900, b + 900, 2.6, seed + 21) + (.08 if y < 34 else 0)
                if k > (.74 if era == EARLY else .82):
                    f.set(i, j, T("cast", 2) if era == EARLY else T("primer", 0) if k < .9 else T("steel", 0))
                    f.step(i, j, -round(s * .6))
                    continue
            elif not small and era != LATE and m in ("charcoal", "cast") and (up or y < 5) and noise(a + 900, b + 900, 4, seed + 30) > .87 and not rot:
                f.set(i, j, T("rust", -1))
                continue
            if v:
                f.step(i, j, int(v + 9.5) - 9)
