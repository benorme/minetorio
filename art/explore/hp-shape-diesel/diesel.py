"""Diesel works: surfaces, wear pass and shared fittings.

A Paint draws features that exist (laps, rivets, doors, louvres). Grain, shade
under overhangs, edge chips, grime, drips and rust are laid on afterwards by
`finish`, from each texel's place in the model, so they run on across faces and
follow the shape. World-space drawing on round shells uses `hook`.
All lengths are in 1/32 tile: 1 px is about 6 cm; the player is 29 tall.
"""
import math
from contextlib import contextmanager
from kit.model import DIRS, SIDES
from kit.paint import Paint, at, diagonal, disc, emit, hash_, pos as place, rect, solid
from palette import BASE, PALETTE

NOTHING = Paint(lambda f: None)


def T(m, d=0):
    return (m, max(0, BASE[m] + d))


def flat(m, d=0):
    return solid(*T(m, d))


# ---- noise -------------------------------------------------------------------
_L = {}


def _lat(i, j, s):
    k = (i, j, s)
    v = _L.get(k)
    if v is None:
        v = _L[k] = ((hash_(i, j, s) >> 7) & 0xffff) / 65535
    return v


def vn(a, b, s=0):
    """Smooth value noise, 0 to 1."""
    i, j = math.floor(a), math.floor(b)
    u, v = a - i, b - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    p, q = _lat(i, j, s), _lat(i + 1, j, s)
    r, t = _lat(i, j + 1, s), _lat(i + 1, j + 1, s)
    p += (q - p) * u
    r += (t - r) * u
    return p + (r - p) * v


# ---- plate and casting -----------------------------------------------------------
def _rivet(f, x, y, d=1):
    f.step(x, y, d)
    f.step(x, y + 1, -1)


def riveted(m, d=0, w=26, h=0, pitch=4, rim=True):
    """Lapped, riveted plate: seams every `w` across and `h` up, a rivet line each side of a lap, angle rivets round the rim."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T(m, d))
        n = max(1, round(f.w / w)) if w else 1
        for i in range(1, n):
            x = i * f.w // n
            f.rect(x, 0, 1, f.h, T(m, d - 2)), f.rect(x + 1, 0, 1, f.h, T(m, d + 1))
            for y in range(3, f.h - 2, pitch):
                _rivet(f, x - 2, y), _rivet(f, x + 3, y)
        k = max(1, round(f.h / h)) if h else 1
        for i in range(1, k):
            y = i * f.h // k
            f.rect(0, y, f.w, 1, T(m, d + 1)), f.rect(0, y + 1, f.w, 1, T(m, d - 2))
            for x in range(3, f.w - 2, pitch):
                _rivet(f, x, y - 2)
        if rim and f.w > 12 and f.h > 8:
            for x in range(3, f.w - 2, pitch):
                _rivet(f, x, 2), _rivet(f, x, f.h - 4)
            for y in range(2 + pitch, f.h - 5, pitch):
                _rivet(f, 2, y), _rivet(f, f.w - 3, y)
    return Paint(fn)


def welded(m, d=0, w=34, h=0):
    """Welded plate: a quiet bead at each joint, nothing else."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T(m, d))
        n = max(1, round(f.w / w)) if w else 1
        for i in range(1, n):
            f.rect(i * f.w // n, 0, 1, f.h, T(m, d - 1))
        k = max(1, round(f.h / h)) if h else 1
        for i in range(1, k):
            f.rect(0, i * f.h // k, f.w, 1, T(m, d - 1))
    return Paint(fn)


def skin(m, d=0, w=0, h=0):
    """Late casing: formed panels with a tight shadow gap and a flush highlight."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T(m, d))
        n = max(1, round(f.w / w)) if w else 1
        for i in range(1, n):
            x = i * f.w // n
            f.rect(x, 0, 1, f.h, T(m, d - 2)), f.rect(x + 1, 0, 1, f.h, T(m, d + 1))
        k = max(1, round(f.h / h)) if h else 1
        for i in range(1, k):
            y = i * f.h // k
            f.rect(0, y, f.w, 1, T(m, d - 2)), f.rect(0, y + 1, f.w, 1, T(m, d + 1))
    return Paint(fn)


def ribbed(m, d=0, every=4, vertical=True):
    """Cooling fins or corrugation: a light, body, shade, dark cycle."""
    cyc = (1, 0, -1, -2) if every == 4 else (1, 0, -2) if every == 3 else (1, -2) if every == 2 else (1, 0, 0, 0, -1, -2)

    def fn(f):
        for k in range(f.w if vertical else f.h):
            t = T(m, d + cyc[k % len(cyc)])
            f.rect(k if vertical else 0, 0 if vertical else k, 1 if vertical else f.w, f.h if vertical else 1, t)
    return Paint(fn)


def polished(m="steel", d=1, along=False):
    """A rubbed or turned part: tight streaks and one glint."""
    def fn(f):
        L = f.h if along else f.w
        for k in range(L):
            t = T(m, d + (1 if L > 3 and k == L // 4 else -1 if k > L * 3 // 4 else (hash_(k, L, 5) % 3 == 0)))
            f.rect(0 if along else k, k if along else 0, f.w if along else 1, 1 if along else f.h, t)
    return Paint(fn)


def rollers(m="steel", d=-1, pitch=5):
    """A roller table from above, rollers lying east to west, dark between."""
    cyc = {5: (0, 1, 0, -2, None), 4: (0, 1, -1, None)}[pitch]
    return Paint(lambda f: [f.rect(0, y, f.w, 1, ("oil", 1) if cyc[y % pitch] is None else T(m, d + cyc[y % pitch])) for y in range(f.h)])


def chequer(m="charcoal", d=0):
    """Tread plate."""
    return flat(m, d) + Paint(lambda f: [f.step(x, y, 1) for y in range(f.h) for x in range(f.w) if (x % 6 == 1 and y % 6 in (1, 2)) or (x % 6 in (3, 4) and y % 6 == 4)])


def grating(m="charcoal", d=1):
    return Paint(lambda f: [f.set(x, y, T(m, d) if y % 3 == 0 or x % 6 == 0 else ("oil", 0)) for y in range(f.h) for x in range(f.w)])


def blocks(d=0, bw=15, bh=9):
    """Squared rubble masonry for the early hearth: large, uneven, lime joints worn back."""
    def fn(f):
        for y in range(f.h):
            r = (f.h - 1 - y) // bh
            for x in range(f.w):
                xx = x + (bw // 2 + r if r % 2 else 0)
                k = hash_(xx // bw, r, 7)
                e = (f.h - 1 - y) % bh
                if e == bh - 1 or xx % bw == 0:
                    f.set(x, y, T("stone", d - 2))
                else:
                    t = d + (0, 0, 1, -1)[k % 4]
                    f.set(x, y, T("stone", t + (e == bh - 2) - (e == 0)))
    return Paint(fn)


def firebrick(d=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                xx = x + (3 if (y // 3) % 2 else 0)
                f.set(x, y, T("firebrick", d - 2) if y % 3 == 2 or xx % 7 == 6 else T("firebrick", d + (hash_(xx // 7, y // 3, 5) % 3 == 0)))
    return Paint(fn)


def slots(m="steel", d=-1):
    """Bolster plate with T-slots."""
    return flat(m, d) + Paint(lambda f: [(f.rect(0, y, f.w, 1, ("oil", 1)), f.rect(0, y + 1, f.w, 1, T(m, d + 1))) for y in range(4, f.h - 3, 7)])


# ---- features on a face ---------------------------------------------------------
def louvres(x, y, w, h, m="charcoal", d=0, pitch=3):
    """Pressed louvres: a dark slot under each lit lip."""
    def fn(f):
        X, Y = place(x, w, f.w), place(y, h, f.h)
        for j in range(h):
            f.rect(X, Y + j, w, 1, T(m, d + (1, -1, -3)[j % 3] if pitch == 3 else d + (1, 0, -1, -3)[j % 4]))
    return Paint(fn)


def door(x, y, w, h, m, d=0, handle=1):
    """A hinged access door: gap all round, lit top lip, two hinges, a handle."""
    def fn(f):
        X, Y = place(x, w, f.w), place(y, h, f.h)
        f.rect(X, Y, w, h, T(m, d - 2))
        f.rect(X + 1, Y + 1, w - 2, h - 2, T(m, d))
        f.rect(X + 1, Y + 1, w - 2, 1, T(m, d + 1))
        for j in (Y + 3, Y + h - 5):
            f.rect(X + (0 if handle else w - 2), j, 2, 2, T("steel", -1))
        f.rect(X + (w - 4 if handle else 2), Y + h // 2 - 1, 2, 3, T("steel", 1))
    return Paint(fn)


def panel(x, y, w, h, m, d=0):
    """A bolted cover: raised lip, a bolt at each corner."""
    def fn(f):
        X, Y = place(x, w, f.w), place(y, h, f.h)
        f.rect(X, Y, w, h, T(m, d))
        f.rect(X, Y, w, 1, T(m, d + 1)), f.rect(X, Y + h - 1, w, 1, T(m, d - 2)), f.rect(X + w - 1, Y, 1, h, T(m, d - 1))
        for i in (X + 1, X + w - 2):
            for j in (Y + 1, Y + h - 2):
                f.set(i, j, T("steel", 0))
    return Paint(fn)


def gauge(x, y, d=5):
    def fn(f):
        X, Y = place(x, d, f.w), place(y, d, f.h)
        disc(X, Y, d, *T("charcoal", -2))(f)
        disc(X + 1, Y + 1, d - 2, *T("stencil", 0))(f)
        f.set(X + d // 2, Y + d // 2, ("ink", 0)), f.set(X + d // 2 + 1, Y + d // 2 - 1, ("ink", 0)), f.set(X + 1, Y + d - 2, T("stencil", -1))
    return Paint(fn)


def nameplate(x, y, w=9, h=4):
    """Maker's plate: worn metal with raised lettering."""
    def fn(f):
        X, Y = place(x, w, f.w), place(y, h, f.h)
        f.rect(X, Y, w, h, T("steel", 0))
        for i in range(1, w - 1):
            for j in range(1, h - 1, 2):
                if hash_(i, j, w) % 3:
                    f.set(X + i, Y + j, T("cast", -1))
    return Paint(fn)


def bars(n, x=5, y=5, w=3, h=9, m="stencil"):
    """Tier: a count of stencilled bars, with the paint a little worn."""
    def fn(f):
        X = x if x >= 0 else f.w + x - (w + 2) * n + 3
        Y = y if y >= 0 else f.h + y - h + 1
        for i in range(n):
            for a in range(w):
                for b in range(h):
                    f.set(X + i * (w + 2) + a, Y + b, T(m, -1 if hash_(a, b, i, n) % 6 == 0 else 1))
    return Paint(fn)


def hazard(x, y, w, h, s=4):
    return at(x, y, w, h, diagonal(T("safety", -1), ("oil", 1), s))


def px(x, y, m, d=0, w=1, h=1):
    return Paint(lambda f: f.rect(x if x >= 0 else f.w + x, y if y >= 0 else f.h + y, w, h, T(m, d)))


def lamp(x, y, m="lamp", tone=0, w=2, h=2):
    return emit(rect(x, y, w, h, m, tone))


def firelight(x, y, w, h):
    """A fire bed seen through an opening: white-hot at the bottom, broken flame above."""
    def fn(f):
        X, Y = place(x, w, f.w), place(y, h, f.h)
        for j in range(h):
            for i in range(w):
                k = (h - j) / h + .55 * (vn(i / 2.2, j / 3.5, 3) - .5) + .5 * (abs(i - w / 2 + .5) / w)
                t = ("fire", 2) if k < .22 else ("fire", 1) if k < .45 else ("fire", 0) if k < .68 else ("ember", 1) if k < .85 else ("ember", 0) if k < 1.0 else None
                if t:
                    f.set(X + i, Y + j, (*t, 1))
    return Paint(fn)


def oily(x, y, w, h, seed=0):
    """Black oil weeping down from a bearing."""
    def fn(f):
        for i in range(w):
            L = int(h * (.3 + .7 * _lat(i, w, seed)))
            for j in range(L):
                if f.get(x + i, y + j):
                    f.step(x + i, y + j, -2 if j < L * .6 else -1)
    return Paint(fn)


# ---- cut-out drawings on thin boxes --------------------------------------------------
def c_ladder(m="charcoal", d=2):
    return Paint(lambda f: [f.set(x, y, T(m, d + (y % 5 == 1 and 0 < x < f.w - 1)) if x in (0, f.w - 1) or y % 5 == 1 else None) for y in range(f.h) for x in range(f.w)])


def c_rail(m="charcoal", d=2, post=12):
    """Handrail 17 high: top rail rubbed bright by hands, knee rail, toe board, posts."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                on = y in (0, f.h // 2) or y >= f.h - 2 or x % post == 0 or x == f.w - 1
                f.set(x, y, (T("steel", 0) if y == 0 else T(m, d if y < f.h - 2 else d - 1)) if on else None)
    return Paint(fn)


def c_mesh(m="charcoal", d=1, pitch=3):
    """Wire guard in an angle frame."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                rim = x in (0, 1, f.w - 2, f.w - 1) or y in (0, 1, f.h - 2, f.h - 1)
                f.set(x, y, T(m, d + 1) if rim else T(m, d) if (x + y) % pitch == 0 else None)
    return Paint(fn)


def c_spokes(m="cast", d=0, rim=4, hub=5, n=6):
    """A cast wheel: rim, hub and tapering spokes, open between."""
    def fn(f):
        c, R = (f.w - 1) / 2, f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r = math.hypot(dx, dy)
                if r > R:
                    continue
                a = (math.atan2(dy, dx) / math.pi * n / 2) % 1
                off = min(a, 1 - a) * 2 * math.pi / n * r
                if r >= R - 1.2:
                    t = T("steel", 0)
                elif r >= R - rim:
                    t = T(m, d + 1 if dy < 0 else d)
                elif r <= hub:
                    t = T("steel", -1) if r <= 2 else T(m, d + 1)
                elif off < 1.5:
                    t = T(m, d)
                else:
                    t = None
                f.set(x, y, t)
    return Paint(fn)


def c_fan(m="charcoal", d=1, n=6):
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r = math.hypot(dx, dy)
                a = (math.atan2(dy, dx) / (2 * math.pi) * n + r / f.w) % 1
                f.set(x, y, T(m, d + (a < .2)) if r <= f.w / 2 and (r < 2.5 or a < .55) else None)
    return Paint(fn)


def c_lattice(m, d=0, wtop=16, leg=3, panel=22, brace=1.0):
    """One face of a tapering lattice tower: corner angles, struts, crossed braces."""
    def fn(f):
        for y in range(f.h):
            half = (wtop + (f.w - wtop) * y / (f.h - 1)) / 2
            n = max(1, round(f.h / panel))
            q = y * n / f.h
            k = q - int(q)
            for x in range(f.w):
                a = x + .5 - f.w / 2
                if abs(a) > half:
                    f.set(x, y, None)
                    continue
                u = (a / half + 1) / 2
                on = abs(a) > half - leg
                tone = d + (1 if a > 0 else 0)
                if not on:
                    if k * f.h / n < 1.6:
                        on, tone = True, d
                    elif min(abs(u - k), abs(1 - u - k)) * 2 * half < brace:
                        on, tone = True, d - 1
                f.set(x, y, T(m, tone) if on else None)
    return Paint(fn)


# ---- the wear pass ---------------------------------------------------------------------
EARLY, MIDDLE, LATE = 0, 1, 2
ERA = {"transport-belt": EARLY, "inserter": EARLY, "assembling-machine-1": EARLY, "stone-furnace": EARLY, "small-electric-pole": EARLY,
       "express-transport-belt": LATE, "assembling-machine-3": LATE, "lab": LATE, "beacon": LATE}
PAINT = set(PALETTE.roles["family"])
DARK = {"charcoal", "cast", "graphite"}
SHADED = set(PALETTE.roles["structure"]) | PAINT | {"primer", "rust"}
TINY = {"transport-belt", "express-transport-belt", "pipe", "stone-wall"}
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


@contextmanager
def hook(part, fn):
    """Boxes added inside get `fn(x, y, z, dir, texel) -> texel or None` run on
    every texel first: drawing in the model's own space, for round shells."""
    n = len(part.boxes)
    yield
    for b in part.boxes[n:]:
        b.hook = fn


@contextmanager
def tagged(part, **kw):
    """Set wear options on the boxes added inside: clean, soot (a height), hot."""
    n = len(part.boxes)
    yield
    for b in part.boxes[n:]:
        for k, v in kw.items():
            setattr(b, k, v)


def shell(m, d=0, course=14, seams=0, c=(0, 0), pitch=4, riv=True):
    """Hook for riveted drums: ring seams every `course` px of height, butt seams at angles."""
    def fn(x, y, z, dr, t):
        if t[0] != m or dr in ("up", "down"):
            return None
        k = y % course
        a = x if dr in ("north", "south") else z
        if k == 0:
            return T(m, d - 2)
        if k == 1:
            return T(m, d + 1)
        if riv and k in (3, course - 2) and a % pitch == 0:
            return T(m, d + 1)
        if seams and a % seams == (y // course % 2) * (seams // 2):
            return T(m, d - 1)
        return None
    return fn


def finish(f, d, pos, model, box):
    if box.glow or getattr(box, "raw", False):
        return
    era = ERA.get(model.name, MIDDLE)
    vox = _vox(model, box)
    n = DIRS[d][0]
    side = d in SIDES
    clean = getattr(box, "clean", 0)
    sootline = getattr(box, "soot", None)
    hk = getattr(box, "hook", None)
    ao = getattr(box, "ao", 1)
    small = model.footprint == (1, 1)
    wall = model.name == "stone-wall"
    tiny = model.name in TINY
    seed = {"north": 1, "south": 2, "west": 3, "east": 4, "up": 5, "down": 6}[d]
    W, H = f.w, f.h
    chip = (.74, .79, .88)[era] + .1 * clean + (.04 if small else 0) + (.06 if hk else 0)
    _, ua, us, va, vs = DIRS[d]
    # is each border a free, convex edge?
    for j in range(H):
        for i in range(W):
            t = f.px[j][i]
            if not t or len(t) > 2:
                continue
            x, y, z = p = pos(i, j)
            if hk:
                r = hk(x, y, z, d, t)
                if r:
                    f.px[j][i] = t = r
                    if len(t) > 2:
                        continue
            m = t[0]
            if m not in SHADED:
                continue
            u, v = (x, z) if not side else ((x if n[0] == 0 else z) + 37 * seed, y)
            q = (x + n[0], y + n[1], z + n[2])
            s = 0
            low = vn(u / 13, v / 13, seed)
            mid = vn(u / 4, v / 4, seed + 9)
            painted = m in PAINT
            if painted and side:
                low = vn(u / 7, v / 30, seed)
            # grain: broad, one tone either way
            if m == "concrete":
                k = vn(u / 9, v / 7, 4) + .35 * (mid - .5)
                if wall:
                    s += -1 if hash_(u, v // 2, 6) % 9 == 0 else 1 if hash_(u // 3, v, 7) % 11 == 0 else 0
                else:
                    s += -2 if k < .2 else -1 if k < .38 else 1 if k > .66 else 0
                if hash_(x, y, z) % 23 == 0:
                    s -= 1
            elif m != "alu" and m != "stainless":
                k = low + .3 * (mid - .5)
                s += 0 if painted and (clean or era == LATE) else -1 if k < (.24 if painted else .29) else 1 if k > (.68 if d == "up" else .76) else 0
                if m == "cast" and hash_(x, y * 3, z) % 11 == 0:
                    s += 1                                     # sand-cast grain
            elif low < .25:
                s -= 1
            # shade under overhangs and in corners
            if side and not box.rot and ao:
                for k in range(1, 9):
                    if (q[0], q[1] + k, q[2]) in vox:
                        s -= 2 if k <= 2 else 1 if k <= 5 + 3 * mid else 0
                        break
                near = 0
                for a in ((1, 0) if n[0] == 0 else (0, 1)),:
                    for k in (2, 3):
                        if (q[0] + a[0] * k, q[1], q[2] + a[1] * k) in vox or (q[0] - a[0] * k, q[1], q[2] - a[1] * k) in vox:
                            near = 1
                if near and mid < .75 and not hk:
                    s -= 1
                # grime climbing from the ground
                if m != "concrete" and y < 14 and not clean:
                    k = mid * .6 + low * .4 + (14 - y) / 22
                    s -= 2 if k > 1.02 else 1 if k > .72 else 0
            elif d == "up" and not box.rot and ao:
                for k in (2, 3, 4):
                    if any((q[0] + a * k, q[1], q[2] + b * k) in vox for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                        s -= 1 if mid < .8 or k == 2 else 0
                        break
            # drips: a few columns run dark from above
            if side and H > 14 and m != "concrete" and not tiny:
                c = _lat(u, seed, 21)
                if c > (.90 if era < LATE else .96):
                    top = _lat(u, seed, 22) * H * .5
                    if top < j < top + 6 + 16 * _lat(u, seed, 23) and mid > .25:
                        s -= 1
            if sootline is not None and side:
                k = (y - sootline) / 10 + .5 * (mid - .5)
                if k > 0:
                    s -= 1 if k < .8 else 2
            f.step(i, j, s)
            if hk is None and m not in PAINT and m not in DARK or m == "concrete" or tiny and era == LATE:
                continue
            # free edges: a broken light line, chips to primer and iron in clusters
            e = 9
            for a, k, ax, sg in ((i, 0, ua, -us), (W - 1 - i, 0, ua, us), (j, 1, va, -vs), (H - 1 - j, 1, va, vs)):
                if a <= 2:
                    o = [x, y, z]
                    o[ax] += sg * (a + 1)
                    if tuple(o) not in vox and a < e and (o[0] + n[0], o[1] + n[1], o[2] + n[2]) not in vox:
                        e = a
            if e == 9:
                if painted and not clean and era < LATE and mid > .9 and low > .55 and hash_(x, y, z, 3) % 3 == 0:
                    f.px[j][i] = T("primer", -1 if s < 0 else 0)
            else:
                w = vn((x + y) / 5, (z - y) / 5, 31) + .22 * (_lat(x + 5 * z, y, 32) - .5)
                if painted:
                    if e == 0 and w > chip + .07:
                        f.px[j][i] = T("steel", -2 if side else -1) if era else T("cast", 2)
                    elif w > chip + .11 * e:
                        f.px[j][i] = T("primer", (0 if d == "up" else -1) + (e == 0))
                    elif e == 0 and w > .36 and (j == 0 or not side):
                        f.step(i, j, 1)
                elif m in DARK and e == 0 and w > .42:
                    f.step(i, j, 2 if w > .66 else 1)          # iron rubbed bright on its corners
            # rust: on iron, low down and where water sits
            if m in DARK and era < LATE and not clean and not tiny:
                k = vn(u / 6, v / 6, 41) + .5 * (mid - .5) + (.10 if y < 8 else 0) - (.06 if era else 0)
                if k > .93:
                    f.px[j][i] = ("rust", max(0, min(4, (3 if k > 1.0 else 2) + min(0, s))))


# ---- fittings ------------------------------------------------------------------------------
def slab(b, x0, z0, x1, z1, h=5, bolts=True):
    """Foundation: poured block with a chamfer, anchor bolts and an oil-stained top."""
    stain = Paint(lambda f: [f.step(x, y, -1 if vn(x / 11, y / 11, 77) < .62 else -2) for y in range(f.h) for x in range(f.w) if vn(x / 11, y / 11, 77) > .5])
    top = flat("concrete", 0) + stain
    b.box((x0, 0, z0), (x1, h - 1, z1), flat("concrete", -1), up=flat("concrete", 1))
    b.box((x0 + 1, h - 1, z0 + 1), (x1 - 1, h, z1 - 1), flat("concrete", 1), up=top)


def beam(b, lo, hi, m="charcoal", d=0):
    """Rolled channel or I section, seen from the side: lit flange, dark web, lit flange."""
    side = flat(m, d - 1) + Paint(lambda f: (f.rect(0, 0, f.w, 1, T(m, d + 1)), f.rect(0, f.h - 1, f.w, 1, T(m, d)), f.rect(0, 1, f.w, 1, T(m, d - 2))) if f.h > 3 else None)
    b.box(lo, hi, flat(m, d), side=side)


def rail(b, x0, z0, x1, z1, y, h=17, m="charcoal"):
    b.box((x0, y, z0), (max(x1, x0 + 1), y + h, max(z1, z0 + 1)), c_rail(m), solid=False,
          only=("north", "south") if x1 - x0 > z1 - z0 else ("east", "west"))


def ladder(b, x, z, y0, y1, face="east", w=12):
    """Ladder 12 wide, rungs 5 apart, on the given side."""
    if face in ("east", "west"):
        b.box((x, y0, z), (x + 1, y1, z + w), c_ladder(), solid=False, only=("east", "west"))
    else:
        b.box((x, y0, z), (x + w, y1, z + 1), c_ladder(), solid=False, only=("north", "south"))


def pipe(b, pts, r=1, m="cast", d=0, flange=True):
    """Pipe run through right-angle points, `2r` thick; flange at each end."""
    pt = flat(m, d)
    for k, (p, q) in enumerate(zip(pts, pts[1:])):
        a = [i for i in range(3) if p[i] != q[i]][0]
        lo = [min(p[i], q[i]) - (r if i != a or True else 0) for i in range(3)]
        hi = [max(p[i], q[i]) + r for i in range(3)]
        if k == 0:
            (lo if p[a] < q[a] else hi)[a] = p[a]
        if k == len(pts) - 2:
            (hi if p[a] < q[a] else lo)[a] = q[a]
        b.box(lo, hi, pt)


def valve(b, x, y, z, axis="y"):
    """Handwheel on a stem."""
    b.box((x - 1, y, z - 1), (x + 1, y + 3, z + 1), flat("steel", -1))
    b.box((x - 3, y + 3, z - 3), (x + 3, y + 4, z + 3), Paint(lambda f: [f.set(i, j, T("oxide", 1) if f.h < 2 or 2 <= math.hypot(i - 2.5, j - 2.5) <= 3.4 or i in (2, 3) or j in (2, 3) else None) for j in range(f.h) for i in range(f.w)]))


def stack(b, x, z, y0, y1, r=3, m="cast", cap=True, shield=0):
    """Exhaust: scaled, rusted pipe, sooted at the top, with a hinged rain cap."""
    pt = flat(m, 0) + Paint(lambda f: [f.set(i, j, ("rust", 2 if vn(i / 2, j / 6, 5) < .6 else 1)) for j in range(f.h) for i in range(f.w) if vn(i / 3, j / 9, 6) + .3 * (1 - abs(j / max(1, f.h) - .5)) > .72])
    with tagged(b, soot=y1 - 14):
        b.box((x - r, y0, z - r + 1), (x + r, y1, z + r - 1), pt)
        b.box((x - r + 1, y0, z - r), (x + r - 1, y1, z + r), pt, up=flat("oil", -1))
    if shield:
        b.box((x - r - 1, y0 + 4, z - r - 1), (x + r + 1, y0 + 4 + shield, z + r + 1),
              flat("charcoal", 1) + Paint(lambda f: [f.set(i, j, T("oil")) for j in range(2, f.h - 2, 3) for i in range(1 + j // 3 % 2, f.w - 1, 2)]), up=flat("charcoal", 1))
    if cap:
        with b.rotated("x", -24, (x, y1, z - r)):
            b.box((x - r, y1, z - r), (x + r, y1 + 1, z + r), flat("cast", 1), up=flat("rust", -1))


def belt_drive(b, x0, x1, big, R, small, r, m="rubber"):
    """Two strands of flat belt between pulleys whose centres are (y, z)."""
    (Y, Z), (y, z) = big, small
    dist = math.hypot(Y - y, Z - z)
    lean = math.degrees(math.atan2(Z - z, Y - y))             # from vertical, positive to the south
    half = math.degrees(math.asin((R - r) / dist))
    L = round(math.sqrt(dist * dist - (R - r) ** 2))
    for sg in (-1, 1):
        a = lean + sg * half
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        cy, cz = y - sg * s * r, z + sg * c * r                # tangent point on the small pulley
        iy, iz = round(cy), round(cz)
        with b.rotated("x", a, (x0, cy, cz)):
            b.box((x0, iy, iz - (0 if sg < 0 else 1)), (x1, iy + L, iz + (1 if sg < 0 else 0)), flat(m, 1), east=flat(m, 2), west=flat(m, 2), solid=False)


def engine(b, x0, y0, z0, n=3, out="south", m="cast", cover="alu"):
    """Open inline diesel lying along x, crankshaft at y0 + 12: bed, crankcase with
    inspection doors, separate cylinder barrels, head, rocker boxes, manifold and pump
    on the `out` side. 6 + 9 n long, 16 deep, 30 high. Returns (length, manifold y)."""
    L = 6 + 9 * n
    z1 = z0 + 16
    doors = flat(m, 0) + Paint(lambda f: [panel(4 + 9 * i, 3, 7, 7, m, 0)(f) for i in range(n)] and None) + px(0, 0, "steel", -1, L, 1)
    b.box((x0 - 1, y0, z0 - 1), (x0 + L + 1, y0 + 3, z1 + 1), flat("charcoal", 0))
    b.box((x0, y0 + 3, z0 + 1), (x0 + L, y0 + 15, z1 - 1), flat(m, 0), side=doors, east=flat(m), west=flat(m))
    for i in range(n):                                       # barrels
        X = x0 + 4 + 9 * i
        b.box((X, y0 + 15, z0 + 3), (X + 7, y0 + 23, z1 - 3), ribbed(m, 1, 2, False), up=flat(m))
    b.box((x0 + 2, y0 + 23, z0 + 2), (x0 + L - 2, y0 + 26, z1 - 2), flat(m, 1))
    for i in range(n):                                       # rocker boxes
        X = x0 + 4 + 9 * i
        b.box((X, y0 + 26, z0 + 4), (X + 7, y0 + 30, z1 - 4), flat(cover, -1), up=flat(cover, 0) + px(3, 3, "steel", 2, 1, 2))
    a, c = (z1 - 2, z1 + 2) if out == "south" else (z0 - 2, z0 + 2)
    hot = Paint(lambda f: [f.set(i, j, ("rust", 2 + (hash_(i // 2, j, 3) % 3 == 0))) for j in range(f.h) for i in range(f.w)])
    b.box((x0 + 3, y0 + 20, a), (x0 + L - 1, y0 + 24, c), hot)      # exhaust manifold
    return L, y0 + 22
