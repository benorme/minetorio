"""The surface engine: how things are built (plates, laps, rivets, hatches),
and one weather pass that knows where every texel is in the machine.

Painters draw construction and leave notes on the face (`f.src`: where dirt
starts and how far it runs; `f.sh`: extra shade). `finish` then shades from the
real boxes, chips the paint at free edges, and runs dirt downward. Nothing is
placed by dice alone: noise only decides how far a cause reaches.
"""
from functools import lru_cache
from kit.model import DIRS, SIDES
from kit.paint import hash_
from palette import B, FAMILY, PALETTE

RAMP7 = {m for r in ("structure", "family") for m in PALETTE.roles[r]}
PAINTS = set(FAMILY) | {"black"}
BARE = {"iron", "steel", "gun", "zinc", "lead", "graphite"}


def T(m, d=0):
    return (m, max(0, (B if m in RAMP7 else 0) + d))


# ---- noise -------------------------------------------------------------------
@lru_cache(None)
def _lat(i, j, seed):
    return hash_(i, j, seed) % 1024 / 1023


def vn(u, v, cell, seed=0, per=0):
    """Smooth noise 0..1 with features about `cell` texels wide; `per` makes it repeat."""
    n = per // cell if per else 0
    iu, iv = u // cell, v // cell
    a, b = u % cell / cell, v % cell / cell
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)

    def L(i, j):
        return _lat(i % n if n else i, j % n if n else j, seed)
    return (L(iu, iv) * (1 - a) + L(iu + 1, iv) * a) * (1 - b) + (L(iu, iv + 1) * (1 - a) + L(iu + 1, iv + 1) * a) * b


def uv(f, i, j):
    """A texel's place on the machine: (along, up) on a side, (x, z) on a top."""
    if f.box is None or f.dir not in DIRS:
        return i, j
    x, y, z = f.box.texel_pos(f.dir, i, j)
    if f.dir in ("north", "south"):
        return x, y
    if f.dir in ("east", "west"):
        return z, y
    return x, z


# ---- notes for the weather pass --------------------------------------------------
def run(f, x, y, kind, n, w=1):
    """Dirt that starts at (x, y) and runs `n` texels down."""
    f.__dict__.setdefault("src", []).append((x, y, kind, n, w))


def shade(f, x, y, s):
    sh = f.__dict__.setdefault("sh", {})
    sh[x, y] = sh.get((x, y), 0) + s


def shade_rect(f, x, y, w, h, s):
    for j in range(max(0, y), min(f.h, y + h)):
        for i in range(max(0, x), min(f.w, x + w)):
            shade(f, i, j, s)


def turned(f, c, r, axis="y", glint=True):
    """Shade a stepped cylinder as if it were round. `c` is its centre across the face."""
    for j in range(f.h):
        for i in range(f.w):
            if f.box is None:
                return
            p = f.box.texel_pos(f.dir, i, j)
            if axis == "y":
                q = p[0] if f.dir in ("north", "south") else p[2]
            elif axis == "x":
                q = p[2] if f.dir in ("up", "down") else p[1]
            else:
                q = p[0] if f.dir in ("up", "down") else p[1]
            t = (q + .5 - c) / r
            shade(f, i, j, .5 - 2.1 * t * t)
            if glint and -.34 < t < -.20:
                shade(f, i, j, .7)


# ---- sheets and castings --------------------------------------------------------
def fill(f, m, d=0):
    f.rect(0, 0, f.w, f.h, T(m, d))


def rivet(f, x, y):
    f.step(x, y, 2)
    f.step(x, y + 1, -1)


def rivets_h(f, y, x0=2, x1=None, pitch=4):
    for x in range(x0, (f.w - 1 if x1 is None else x1), pitch):
        rivet(f, x, y)


def rivets_v(f, x, y0=2, y1=None, pitch=4):
    for y in range(y0, (f.h - 2 if y1 is None else y1), pitch):
        rivet(f, x, y)


def cuts(L, every):
    n = max(1, round(L / every))
    return [i * L // n for i in range(1, n)]


def lapped(f, m, d=0, w=30, h=26, pitch=4, rows=True):
    """Riveted plate, early: upper sheets lap over lower ones, so each lap casts a line of shade."""
    fill(f, m, d)
    side = f.dir in SIDES
    for y in cuts(f.h, h):
        f.rect(0, y - 1, f.w, 1, T(m, d + 1)), f.rect(0, y, f.w, 1, T(m, d - 2))
        for i in range(f.w):
            shade(f, i, y + 1, -.7)
        rivets_h(f, y - 3, 2, None, pitch)
        for x in range(3, f.w - 2, 7):
            if side and hash_(x, y, f.w, 5) % 3 == 0:
                run(f, x, y, "rust", 4 + hash_(x, y) % 9)
    for x in cuts(f.w, w):
        f.rect(x, 0, 1, f.h, T(m, d - 2)), f.rect(x - 1, 0, 1, f.h, T(m, d + 1))
        rivets_v(f, x + 2, 3, None, pitch)
        if side:
            run(f, x, f.h // 3, "rust", f.h // 2)
    if rows and f.w >= 12 and f.h >= 10:
        rivets_h(f, 2, 2, None, pitch)
        if f.h >= 16:
            rivets_h(f, f.h - 4, 2, None, pitch)


def welded(f, m, d=0, w=28, h=0):
    """Welded plate, middle: narrow beads, no fasteners."""
    fill(f, m, d)
    for x in cuts(f.w, w):
        for y in range(f.h):
            f.set(x, y, T(m, d - 1 - (y % 3 == 0)))
        if f.dir in SIDES:
            run(f, x, f.h // 2, "rust", f.h // 3)
    if h:
        for y in cuts(f.h, h):
            for x in range(f.w):
                f.set(x, y, T(m, d - 1 - (x % 3 == 0)))


def fitted(f, m, d=0, w=26, h=0):
    """Close-fitted panels, late: a fine gap with a lit lip, small countersunk screws."""
    fill(f, m, d)
    xs, ys = cuts(f.w, w), cuts(f.h, h) if h else []
    for x in xs:
        f.rect(x, 0, 1, f.h, T(m, d - 3)), f.rect(x + 1, 0, 1, f.h, T(m, d + 1))
    for y in ys:
        f.rect(0, y, f.w, 1, T(m, d - 3)), f.rect(0, y + 1, f.w, 1, T(m, d + 1))
    if f.h >= 14 and f.w >= 14:
        for x in [0, *xs]:
            for y in (3, f.h - 4):
                f.step(x + 3, y, -2)


def casting(f, m="iron", d=0, rib=0):
    """Sand-cast iron: a skin with a fine grain; heavy webs where it needs stiffness."""
    fill(f, m, d)
    for y in range(f.h):
        for x in range(f.w):
            if hash_(x, y, f.w * 7 + f.h, 3) % 9 == 0:
                f.step(x, y, 1 if hash_(x, y, 4) % 2 else -1)
    if rib:
        for x in cuts(f.w, rib):
            f.rect(x - 2, 0, 1, f.h, T(m, d + 2)), f.rect(x - 1, 0, 2, f.h, T(m, d + 1)), f.rect(x + 1, 0, 1, f.h, T(m, d - 2))
            for j in range(f.h):
                shade(f, x + 2, j, -.8)


def worn(f, m="steel", d=0, along="x"):
    """Metal rubbed bright along the direction things travel."""
    fill(f, m, d)
    for y in range(f.h):
        for x in range(f.w):
            a, b = (y, x) if along == "x" else (x, y)
            h = hash_(a, b // 9, f.w + f.h, 3) % 8
            if h < 2:
                f.step(x, y, 1)
            elif h == 7:
                f.step(x, y, -1)


def rollers(f, d=0, pitch=4, along="x"):
    """A roller table from above: polished crowns, black gaps, the frame each side."""
    tones = (-3, -1, 1, 0)
    n, L = (f.h, f.w) if along == "x" else (f.w, f.h)
    for k in range(n):
        for a in range(L):
            x, y = (a, k) if along == "x" else (k, a)
            t = tones[k % pitch]
            if t > 0 and hash_(a // 6, k, 8) % 4 == 0:
                t += 1
            f.set(x, y, T("steel", t))
    for k in (0, 1, L - 2, L - 1):
        f.rect(*((k, 0, 1, f.h) if along == "x" else (0, k, f.w, 1)), T("black", 0 if k in (0, L - 1) else -2))


def slots(f, d=0):
    """A bolster: ground plate cut with T-slots."""
    worn(f, "steel", d)
    for y in range(5, f.h, 8):
        f.rect(0, y, f.w, 1, T("steel", d - 3)), f.rect(0, y + 1, f.w, 1, T("steel", d - 2)), f.rect(0, y + 2, f.w, 1, T("steel", d + 1))


def fins(f, m="iron", d=0, pitch=3, vertical=False):
    for k in range(f.w if vertical else f.h):
        t = (1, -1, -3)[k % 3] if pitch == 3 else (1, 0, -1, -3)[k % 4]
        f.rect(*((k, 0, 1, f.h) if vertical else (0, k, f.w, 1)), T(m, d + t))


def chequer(f, m, d=0):
    """Tread plate: short raised bars, alternating, worn flat where people walk."""
    fill(f, m, d)
    for y in range(f.h):
        for x in range(f.w):
            u, v = uv(f, x, y)
            if (u % 6 in (0, 1) and v % 6 == 0) or (u % 6 == 3 and v % 6 in (3, 4)):
                f.step(x, y, 1)


def grating(f, m="zinc", d=-1):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T(m, d + 1) if y % 4 == 0 else T(m, d) if x % 2 == 0 else T("soot", 1))


def concrete(f, d=0):
    fill(f, "concrete", d)
    for y in range(f.h):
        for x in range(f.w):
            if hash_(x, y, 77) % 23 == 0:
                f.step(x, y, -1 if hash_(x, y, 6) % 3 else 1)


def slab(f, d=-1):
    """A machine foundation: float finish, chamfered lip, oil where it has dripped."""
    concrete(f, d)
    if f.dir == "up":
        for i in range(f.w):
            f.step(i, 0, 1), f.step(i, f.h - 1, 1)
        for j in range(f.h):
            f.step(0, j, 1), f.step(f.w - 1, j, 1)
        for x, y in ((5, 5), (f.w - 7, 5), (5, f.h - 7), (f.w - 7, f.h - 7)):
            anchor(f, x, y)


def anchor(f, x, y):
    """A holding-down bolt on its plate, with a rust halo."""
    f.rect(x - 1, y - 1, 4, 4, T("rust", 1))
    f.rect(x, y, 2, 2, T("steel", 0)), f.set(x, y, T("steel", 2))


def stonework(f, d=0, bw=16, bh=9):
    """Dressed blocks, soot-blackened, thin joints. Only the stone furnace is masonry."""
    for y in range(f.h):
        for x in range(f.w):
            u, v = uv(f, x, y)
            row = v // bh
            uu = u + (bw // 2 if row % 2 else 0) + hash_(row, 3) % 3
            k = hash_(uu // bw, row, 7)
            if v % bh == 0 or uu % bw == 0:
                f.set(x, y, T("stone", -3))
            else:
                f.set(x, y, T("stone", d + (0, 0, 1, -1, 0, 0)[k % 6]))
                if v % bh == bh - 1 and hash_(u // 3, v, 2) % 3:
                    f.step(x, y, 1)
                if v % bh == 1:
                    f.step(x, y, -1)
                if hash_(x, y, 9) % 13 == 0:
                    f.step(x, y, -1)


def firebrick(f, d=0):
    for y in range(f.h):
        for x in range(f.w):
            row = y // 4
            uu = x + (4 if row % 2 else 0)
            f.set(x, y, T("brick", -3) if y % 4 == 3 or uu % 8 == 7 else T("brick", d + (0, 1, -1, 0)[hash_(uu // 8, row, 5) % 4]))


def timber(f, d=0):
    for x in range(f.w):
        for y in range(f.h):
            f.set(x, y, T("timber", d + (0, -1, 0, 1, 0)[hash_(x, y // 17, f.w, 2) % 5]))
    if f.h > 20:
        for y in range(4, f.h - 9, 23):                         # drying checks
            f.rect(1 + hash_(y, 4) % max(1, f.w - 2), y, 1, 8, T("timber", -3))


def porcelain(f):
    for y in range(f.h):
        f.rect(0, y, f.w, 1, T("porcelain", (1, 0, -2)[y % 3]))
        if y % 3 == 0 and f.w > 1:
            f.set(1, y, T("porcelain", 3))


def glass(f, x, y, w, h, d=0):
    """A dark pane: sky in the top corner, frame shadow above."""
    for j in range(h):
        for i in range(w):
            f.set(x + i, y + j, T("glass", d + (2 if (i + j * 2) % 23 in (4, 5, 6) else 1 if (i + j * 2) % 23 in (3, 7, 8, 9) else 0) - (j == 0)))


# ---- fittings ---------------------------------------------------------------------
def hatch(f, x, y, w, h, m, d=0, hinge="left", handle=True):
    """A bolted access door standing slightly proud: lit top and left, shade below and right."""
    f.rect(x, y, w, h, T(m, d))
    f.rect(x, y, w, 1, T(m, d + 1)), f.rect(x, y, 1, h, T(m, d + 1))
    f.rect(x, y + h, w + 1, 1, T(m, d - 3)), f.rect(x + w, y, 1, h + 1, T(m, d - 3))
    hx = x if hinge == "left" else x + w - 1
    for yy in (y + 2, y + h - 5):
        f.rect(hx, yy, 1, 3, T("steel", 0))
        run(f, hx, yy + 3, "rust", 7)
    if handle:
        ox = x + w - 4 if hinge == "left" else x + 2
        f.rect(ox, y + h // 2 - 1, 1, 4, T("steel", 2)), f.set(ox + 1, y + h // 2 + 3, T(m, d - 2))


def louvres(f, x, y, w, h, m, d=0):
    for k in range(h):
        f.rect(x, y + k, w, 1, T(m, d + (1, -1, -3)[k % 3]))
    f.rect(x - 1, y, 1, h, T(m, d - 1)), f.rect(x + w, y, 1, h, T(m, d + 1))
    for i in range(1, w, 5):
        run(f, x + i, y + h, "soot", 6 + hash_(i, h) % 6)


def nameplate(f, x, y, w=9, h=5):
    f.rect(x, y, w, h, T("copper", -2)), f.rect(x, y, w, 1, T("copper", 0))
    for j in range(2, h - 1, 2):
        for i in range(1, w - 1):
            if hash_(i, j, w) % 4:
                f.set(x + i, y + j, T("copper", -3))


def dial(f, x, y):
    for j, r in enumerate((".###.", "#ooo#", "#oxo#", "#oox#", ".###.")):
        for i, c in enumerate(r):
            if c != ".":
                f.set(x + i, y + j, T("iron", -2) if c == "#" else ("stencil", 2) if c == "o" else ("ink", 0))


def bars(f, n, x, y, w=4, h=11, m="stencil"):
    """Tier: a count of stencilled bars, sprayed thin and rubbed at the edges."""
    X = x if x >= 0 else f.w + x - (n * (w + 2) - 2)
    Y = y if y >= 0 else f.h + y - h
    for i in range(n):
        for b in range(h):
            for a in range(w):
                k = hash_(a + i * 9, b, n, 12) % 48
                if m == "ink":
                    f.set(X + i * (w + 2) + a, Y + b, ("ink", 0))
                elif k > 0:
                    f.set(X + i * (w + 2) + a, Y + b, (m, 1 if k < 14 or a == w - 1 or b == h - 1 else 2))


def hazard(f, x, y, w, h, s=4):
    for j in range(h):
        for i in range(w):
            k = hash_(i, j, 31) % 9
            f.set(x + i, y + j, ("ink", 0) if (i + j) // s % 2 == 0 else ("safety", 1 if k < 3 else 2))


def light(f, x, y, w, h, m, tone=0, frame=True):
    """A lamp set in a dark bezel; only the lens gives light."""
    if frame:
        f.rect(x - 1, y - 1, w + 2, h + 2, T("black", -2))
    for j in range(h):
        for i in range(w):
            f.set(x + i, y + j, (m, tone, 1))


def conduit(f, pts, m="black", d=1):
    """A surface-run pipe with saddles: lit on top or left, shade under."""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 == x1:
            for y in range(min(y0, y1), max(y0, y1) + 1):
                f.set(x0, y, T(m, d + 1)), f.set(x0 + 1, y, T(m, d - 2))
                if y % 11 == 5:
                    f.set(x0 - 1, y, T("steel", 0))
        else:
            for x in range(min(x0, x1), max(x0, x1) + 1):
                f.set(x, y0, T(m, d + 1)), f.set(x, y0 + 1, T(m, d - 2))


# ---- cut-out drawings --------------------------------------------------------------
def ladder(f, m="safety", pitch=5):
    for y in range(f.h):
        for x in range(f.w):
            stile, rung = x in (0, f.w - 1), y % pitch == 2
            f.set(x, y, None if not (stile or rung) else (m, 0 if y > f.h - 9 else 1) if stile and hash_(x, y // 3, 5) % 5 else T("steel", 0 if stile else 1))


def railing(f, m="safety", post=14):
    for y in range(f.h):
        for x in range(f.w):
            top, knee, up = y == 0, f.h >= 8 and y == f.h // 2, x % post == 0 or x == f.w - 1
            on = top or knee or up
            f.set(x, y, None if not on else (m, 1 + (top and hash_(x // 5, 3) % 3 > 0)) if top or hash_(x, y, 4) % 6 else T("steel", 0))


def disc_face(f, fn):
    """fn(r, dx, dy, R) -> texel or None, over a round face."""
    cx, cy, R = (f.w - 1) / 2, (f.h - 1) / 2, f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x - cx, y - cy
            f.set(x, y, fn((dx * dx + dy * dy) ** .5, dx, dy, R))


def fan(f, m="gun", d=-1):
    def fn(r, dx, dy, R):
        if r <= 2.2:
            return T(m, d + 2)
        if r > R - .3:
            return None
        import math
        a = (math.atan2(dy, dx) / (2 * math.pi) * 5 + r * .035) % 1
        return T(m, d + (1 if a < .12 else 0)) if a < .56 else None
    disc_face(f, fn)


# ---- the weather pass ----------------------------------------------------------------
EARLY, MIDDLE, LATE = 0, 1, 2
ERA = {"transport-belt": 0, "inserter": 0, "assembling-machine-1": 0, "stone-furnace": 0, "small-electric-pole": 0,
       "express-transport-belt": 2, "assembling-machine-3": 2, "lab": 2, "beacon": 2}
DIRTY = {"stone-wall": .55, "lab": .25, "beacon": .4, "assembling-machine-3": .5, "express-transport-belt": .5}
# where smoke hangs: (x, y, z, reach sideways, reach up, strength), on the model's own grid
SMOKE = {
    "stone-furnace": [(32, 25, 58, 15, 38, 4.4), (32, 92, 28, 11, 22, 4.0), (32, 60, 28, 16, 10, 1.6)],
    "electric-furnace": [(48, 46, 60, 29, 36, 3.0), (48, 27, 94, 12, 18, 3.2), (48, 84, 34, 26, 18, 2.2)],
}
# bearings and glands that weep: (x, y, z, radius)
GREASE = {
    "assembling-machine-1": [(85, 68, 48, 9), (88, 18, 78, 5), (48, 44, 48, 12)],
    "assembling-machine-2": [(48, 92, 48, 14), (74, 92, 48, 11), (48, 50, 48, 14)],
    "electric-mining-drill": [(64, 10, 28, 17), (64, 14, 72, 12), (64, 122, 28, 8)],
    "chemical-plant": [(66, 60, 66, 9), (66, 8, 14, 9)],
    "inserter": [(16, 9, 16, 12)],
    "fast-inserter": [(16, 8, 16, 12)],
}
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


def finish(f, d, pos, model, box):
    if box.glow or not f.w or not f.h:
        return
    name = model.name
    era, G = ERA.get(name, 1), DIRTY.get(name, 1.0)
    per = 32 if model.footprint == (1, 1) else 0
    side, n = d in SIDES, DIRS[d][0]
    vox = _vox(model, box)
    ground = not box.rot and not _PART[id(box)].moves
    seed = DIRS[d][1] * 3 + (n[0] + n[1] * 2 + n[2] * 3) + 11
    lat = (1, 0, 0) if d in ("north", "south") else (0, 0, 1)
    thin = f.w < 4 or f.h < 4
    sh = f.__dict__.get("sh", {})
    P, S = {}, {}
    for j in range(f.h):
        for i in range(f.w):
            t = f.get(i, j)
            if t:
                x, y, z = pos(i, j)
                P[i, j] = (x, y, z, (x if lat[0] else z) if side else x, y if side else z)

    def solid(p, k, v):
        return (p[0] + n[0] + v[0] * k, p[1] + n[1] + v[1] * k, p[2] + n[2] + v[2] * k) in vox

    # 1. paint worn and chipped at free edges
    if not thin:
        us = [None, None]
        for (i, j), p in P.items():
            t = f.get(i, j)
            if len(t) > 2 or t[0] not in PAINTS and t[0] not in BARE:
                continue
            dist = min(i, f.w - 1 - i, j if d != "down" else 9, f.h - 1 - j)
            if dist > 2:
                continue
            # is the nearest border a real, open corner of the machine?
            if i == dist:
                a, b = -dist - 1, 0
            elif f.w - 1 - i == dist:
                a, b = dist + 1, 0
            elif j == dist:
                a, b = 0, -dist - 1
            else:
                a, b = 0, dist + 1
            ua, us_, va, vs = DIRS[d][1:]
            v = [0, 0, 0]
            v[ua] += a * us_
            v[va] += b * vs
            q = (p[0] + v[0], p[1] + v[1], p[2] + v[2])
            if q in vox or (q[0] + n[0], q[1] + n[1], q[2] + n[2]) in vox:
                continue
            c = vn(p[3] + p[0], p[4] + p[2], 5, seed, 0) + (hash_(p[0], p[1], p[2], 6) % 100 - 50) / 420
            touch = .05 if side and 14 < p[1] < 44 else 0
            th = (.70, .76, .90)[era] - touch + (.12 if min(f.w, f.h) <= 8 else 0)     # slim members keep more of their paint
            if t[0] in FAMILY and t[0] not in ("white", "radome"):
                h = hash_(p[0], p[1], p[2], 8) % 10
                if c > th + .10 * dist:
                    if dist == 0:                                   # down to metal: mostly brown and dull, a little still bright
                        f.set(i, j, T("steel", 1) if h < 2 else ("rust", 2 if h < 6 else 1))
                    else:
                        f.set(i, j, ("greyprimer" if t[0] in ("oxide", "orange") else "primer", h % 3))
                elif c > .5 and dist == 0:
                    f.step(i, j, 1)
            elif dist == 0 and c > .5:
                f.step(i, j, 2 if c > .74 and t[0] != "black" else 1)

    # 2. dirt that starts somewhere and runs down
    if side:
        for x, y, kind, L, w in f.__dict__.get("src", []):
            L = round(L * (.4 + .6 * G)) if kind != "rust" else round(L * G * (1.15, .9, .5)[era])
            for k in range(L):
                for a in range(w):
                    if (x + a, y + k) in P and len(f.get(x + a, y + k)) < 3:
                        q, h = k / L, hash_(x + a, y + k, 21) % 10
                        if kind == "rust":
                            if q < .25:
                                f.set(x + a, y + k, ("rust", 3 if k == 0 else 2))
                            elif q < .6 and h < 7:
                                f.set(x + a, y + k, ("rust", 1))
                            elif h < 6:
                                f.step(x + a, y + k, -1)
                        elif kind == "oil":
                            if q < .55 or h < 4:
                                f.set(x + a, y + k, ("oil", 2 if h == 0 else 1))
                            else:
                                f.step(x + a, y + k, -1)
                        elif q < .75 or h < 5:
                            f.step(x + a, y + k, -2 if q < .25 else -1)
        if f.h >= 10 and ground:                                # rain washes the dirt off the top in runs
            for i in range(f.w):
                if (i, 0) not in P:
                    continue
                p = P[i, 0]
                if (p[0], p[1] + 1, p[2]) in vox or solid(p, 1, (0, 1, 0)):
                    continue
                h = hash_(p[3], seed, 41)
                if h % 100 < 26 * G:
                    for k in range(2, 3 + h // 100 % max(3, int(f.h * .55))):
                        if (i, k) in P:
                            f.step(i, k, -1)

    # 3. light and dirt by position
    smoke, grease = SMOKE.get(name, ()), GREASE.get(name, ())
    for (i, j), p in P.items():
        t = f.get(i, j)
        if len(t) > 2:
            continue
        x, y, z, a, b = p
        m = t[0]
        s = sh.get((i, j), 0)
        if side:
            for k in range(1, 15):                              # under an overhang
                if solid(p, k, (0, 1, 0)):
                    s -= 1.9 * (1 - k / 16)
                    break
            for k in range(1, 6):                               # down in a corner
                if solid(p, k, (0, -1, 0)) or (ground and y - k < 0):
                    s -= 1.1 * (1 - k / 6)
                    break
            for sgn in (-1, 1):
                for k in range(1, 6):
                    if solid(p, k, (lat[0] * sgn, 0, lat[2] * sgn)):
                        s -= 1.2 * (1 - k / 6)
                        break
        elif d == "up":
            for v in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)):
                for k in range(1, 8):
                    if solid(p, k, v):
                        s -= 1.3 * (1 - k / 8)
                        break
            if ground:
                for k in (4, 10, 18, 28, 38):
                    if solid(p, k, (0, 1, 0)):
                        s -= 1.2 - k * .015
                        break
        else:
            s -= 1
        # soiling hangs in vertical curtains on a wall and lies in drifts on a top
        g = .6 * vn(a, b, 16, seed + 5, per) + .4 * vn(a, b // 5 if side else b, 4, seed + 6, 0 if per else 0)
        if m in RAMP7 and m not in ("glass", "porcelain"):
            s += (g - .54) * 1.9 * (.55 + .45 * G) + (hash_(a, b, seed, 9) % 100 / 100 - .5) * (.10 if m == "concrete" else .32 * min(1, .2 + G))
        if ground and side and y < 9 and m in RAMP7:            # splashed dirt
            q = (1 - y / 9) * G * (.4 + vn(a, y, 4, seed, per))
            s += q * .9 if m in ("iron", "black", "rubber", "graphite") else -q * 1.4
        if G > .3 and m in RAMP7 and m not in FAMILY and m not in ("concrete", "stone", "glass", "brick", "timber", "rubber", "porcelain", "copper", "graphite") and ground:
            trap = d == "up" and any(solid(p, 1, v) for v in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)))
            r = vn(a + 40, b, 8, seed + 3, per)
            wet = side and y < 4
            if (trap and r > .52 or wet and r > .56 + y * .05) and hash_(x, y, z, 3) % 4:
                f.set(i, j, ("rust", 1 + (r > .66) + (hash_(x, z, 5) % 5 == 0)))
                m = "rust"
        for cx, cy, cz, rh, ru, k in smoke:
            up = (y - cy) / ru if y >= cy else (cy - y) / 7
            q = ((x - cx) ** 2 + (z - cz) ** 2) ** .5 / (rh * (1 + .3 * max(0, up)))
            w = k * (1 - (q * q + up * up) ** .5) if up < 1 else 0
            if w > 0:
                w *= .65 + .7 * vn(a, b, 6, 77)
                if w > 1.7 and m not in ("rust",):
                    f.set(i, j, ("soot", min(3, max(0, 4 - round(w)))))
                    m = "soot"
                    s = 0
                else:
                    s -= w
        for cx, cy, cz, r in grease:
            q = ((x - cx) ** 2 + (z - cz) ** 2 + ((y - cy) * (.45 if y < cy else 1.3)) ** 2) ** .5 / r
            if q < 1:
                w = (1 - q) * 1.6 + vn(a, b, 5, 78) - .5
                if w > .85 and m not in ("stencil", "safety", "ink"):
                    f.set(i, j, ("oil", 3 if hash_(x, y, z, 9) % 17 == 0 else 1 + (w < 1.1)))
                    m, s = "oil", 0
                elif w > 0:
                    s -= w * 1.4
        if m == "soot" or m == "oil":
            continue
        k = round(s)
        if k:
            f.step(i, j, max(-3, min(2, k)))
