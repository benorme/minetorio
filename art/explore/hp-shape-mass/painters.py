"""Surfaces, marks and the one shading pass.

A painter only says what a face is made of and where its few real features are
(a seam, a door, a grille). Everything that makes it look like a big real
surface happens in `finish`, which knows each texel's place on the machine:
broad value drift, rain streaks, dust on upward faces, painted shade under
overhangs and in corners, dirt at the foot, and chips on exposed edges.
"""
import math
from kit.model import DIRS, SIDES
from kit.paint import Face, Paint, at, diagonal, emit, hash_, rect
from palette import BASE, STEP

NONE = Paint(lambda f: None)


def T(m, d=0):
    return (m, max(0, BASE.get(m, 0) + d))


def flat(m, d=0):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, T(m, d)))


def px(x, y, m, d=0, w=1, h=1):
    """A rectangle; negative x or y count from the far edge."""
    return Paint(lambda f: f.rect(x if x >= 0 else f.w + x, y if y >= 0 else f.h + y, w, h, T(m, d)))


def shift(x, y, w, h, d):
    """Move what is there by `d` tones."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
        for j in range(Y, Y + h):
            for i in range(X, X + w):
                f.step(i, j, d)
    return Paint(fn)


def seam(v=(), h=(), d=-2):
    """Plate joints at the listed places: a dark line, lit on its far side."""
    def fn(f):
        for x in v:
            x = x if x >= 0 else f.w + x
            for y in range(f.h):
                f.step(x, y, d), f.step(x + 1, y, 1)
        for y in h:
            y = y if y >= 0 else f.h + y
            for x in range(f.w):
                f.step(x, y, d), f.step(x, y + 1, 1)
    return Paint(fn)


def weld(v=(), h=()):
    """A welded joint: a shallow bead, not a gap."""
    def fn(f):
        for x in v:
            for y in range(f.h):
                f.step(x, y, 1 if y % 3 else 0), f.step(x + 1, y, -1)
        for y in h:
            for x in range(f.w):
                f.step(x, y, 1 if x % 3 else 0), f.step(x, y + 1, -1)
    return Paint(fn)


def studs(y, pitch=8, d=2, inset=4):
    """Bolt heads in a row, true size: one texel lit, one in shade below."""
    def fn(f):
        Y = y if y >= 0 else f.h + y
        for x in range(inset, f.w - inset + 1, pitch):
            f.step(x, Y, d), f.step(x, Y + 1, -d)
    return Paint(fn)


def panel(x, y, w, h, d=0, edge=-2):
    """A set-in cover or door: dark joint round it, lit lower lip."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
        for i in range(X, X + w):
            f.step(i, Y, edge), f.step(i, Y + h - 1, edge), f.step(i, Y + h, 1)
        for j in range(Y + 1, Y + h - 1):
            f.step(X, j, edge), f.step(X + w - 1, j, edge)
            for i in range(X + 1, X + w - 1):
                f.step(i, j, d)
    return Paint(fn)


def door(x, y, m="steel"):
    """A personnel door, 14 by 31: the size cue on a big blank wall."""
    return panel(x, y, 14, 31, 0) + px(x + 10 if x >= 0 else x + 10, y + 16 if y >= 0 else y + 16, m, 1, 2, 1) + shift(x + 3, y + 5, 8, 5, -2)


def grille(x, y, w, h, m=None, pitch=3):
    """Deep louvres: a shadow row, a face row, a lit lip."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
        for j in range(h):
            for i in range(w):
                f.step(X + i, Y + j, (-3, -1, 1)[j % pitch] if pitch == 3 else (-3, -2, 0, 1)[j % 4])
    return Paint(fn)


def bars(n, x=6, y=6, w=4, h=12, gap=3, m="stencil", d=-1):
    """Tier: a count of stencilled bars."""
    def fn(f):
        X = x if x >= 0 else f.w + x - (w + gap) * n + gap + 1
        Y = y if y >= 0 else f.h + y - h + 1
        for i in range(n):
            f.rect(X + i * (w + gap), Y, w, h, T(m, d))
    return Paint(fn)


def hazard(x, y, w, h, s=5):
    return at(x, y, w, h, diagonal(("safety", 1), ("ink", 0), s))


def lamp(x, y, m, tone=0, w=1, h=1):
    return emit(rect(x, y, w, h, m, tone))


def rollers(pitch=6, m="steel"):
    """A roller table from above, rollers lying east to west."""
    t = (-3, 0, 1, 1, 0, -2)
    return Paint(lambda f: [f.rect(0, y, f.w, 1, T(m, t[y * 6 // pitch % 6] - 1)) for y in range(f.h)] and None)


def slots(m="steel", pitch=8, d=-1):
    """A machined bolster with T-slots."""
    return flat(m, d) + Paint(lambda f: [f.rect(0, y, f.w, 2, T(m, d - 2)) for y in range(pitch // 2, f.h - 1, pitch)] and None)


def fins(m, pitch=4, vertical=True, d=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = (x if vertical else y) % pitch
                f.set(x, y, T(m, d + (1 if k == 0 else -2 if k == pitch - 1 else 0)))
    return Paint(fn)


def concrete(d=0):
    return flat("concrete", d)


def stonework(bw=20, bh=11, d=0):
    """Big dressed blocks. Joints are narrow and close in tone, so the mass
    reads first and the masonry second."""
    def fn(f):
        for y in range(f.h):
            r, k = divmod(f.h - 1 - y, bh)
            for x in range(f.w):
                c, i = divmod(x + (bw // 2 if r % 2 else 0) + r * 3 % 5, bw)
                j = -2 if k == bh - 1 or i == 0 else 1 if k == bh - 2 else 0
                f.set(x, y, T("stone", d + j + (0, 0, 1, -1, 0)[hash_(c, r, 7) % 5]))
    return Paint(fn)


def firebrick(d=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                xx = x + (4 if (y // 4) % 2 else 0)
                f.set(x, y, T("firebrick", d - 2 if y % 4 == 3 or xx % 8 == 7 else d + (hash_(xx // 8, y // 4, 5) % 3 == 0)))
    return Paint(fn)


def chequer(m, d=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if (x % 6 == 0 and y % 6 < 2) or (x % 6 == 3 and 3 <= y % 6 < 5):
                    f.step(x, y, 1)
    return flat(m, d) + Paint(fn)


def lay(paint, x, y, w, h):
    return at(x, y, w, h, paint)


# ---- round things --------------------------------------------------------------
def cyl(p, c, r, length, paint, axis="y", cap=None, side=None, **kw):
    """The kit's stepped cylinder, tagged so that `finish` can shade it round."""
    n = len(p.boxes)
    p.cyl(c, r, length, paint, axis=axis, cap=cap, side=side, **kw)
    for b in p.boxes[n:]:
        b.cyl = ("xyz".index(axis), tuple(c), r)


# ---- the shading pass --------------------------------------------------------------
_N = 64
_TAB = [hash_(i, 77) % 1000 / 999 * 2 - 1 for i in range(_N * _N)]


def noise(u, v):
    """Smooth value noise, -1 to 1, one lattice step per unit."""
    i, j = math.floor(u), math.floor(v)
    a, b = u - i, v - j
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    r, s = (j % _N) * _N, ((j + 1) % _N) * _N
    i0, i1 = i % _N, (i + 1) % _N
    return (_TAB[r + i0] * (1 - a) + _TAB[r + i1] * a) * (1 - b) + (_TAB[s + i0] * (1 - a) + _TAB[s + i1] * a) * b


ERA = {"transport-belt": 0, "inserter": 0, "assembling-machine-1": 0, "stone-furnace": 0, "small-electric-pole": 0,
       "express-transport-belt": 2, "assembling-machine-3": 2, "lab": 2, "beacon": 2}
PAINT = {"blue", "oxide", "yellow", "orange", "green", "kiosk", "white", "radome"}
DARK = {"charcoal", "cast", "rubber", "graphite"}
FIXED = {"stencil", "ink", "safety", "glass"}
LIGHT = {"up": 1.0, "down": .5, "north": .8, "south": .8, "east": .6, "west": .6}
_CACHE = {}


def _vox(model, box):
    if _CACHE.get("model") is not model:
        _CACHE.clear()
        _CACHE["model"] = model
        _CACHE["part"] = {id(q): p for p in model.parts for q in p.boxes}
    part = _CACHE["part"][id(box)]
    key = (id(part), box.rot)
    if key not in _CACHE:
        _CACHE[key] = model._voxels(part, box.rot)
    return _CACHE[key], part


STEPS = (1, 3, 5, 8, 12, 17, 23)


def _ao(p, n, ta, tb, vox, ground, up):
    """How enclosed a point just outside a surface is, 0 to 1. Directions that
    look up count double, because the light is above."""
    tot = hit = 0.0
    for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        q = [n[k] + a * ta[k] + b * tb[k] for k in range(3)]
        w = 1.0 + (1.6 if q[1] > 0 and not up else 0) - (.4 if q[1] < 0 else 0)
        tot += w
        for s in STEPS:
            x, y, z = p[0] + q[0] * s, p[1] + q[1] * s, p[2] + q[2] * s
            if (ground and y < 0) or (x, y, z) in vox:
                hit += w * (1 - s / 27)
                break
    return hit / tot


def finish(f, d, pos, model, box):
    if getattr(box, "raw", False):
        return
    vox, part = _vox(model, box)
    n, ua, _, va, _ = DIRS[d]
    era, side, rot, moves = ERA.get(model.name, 1), d in SIDES, box.rot, part.moves
    tile = model.footprint == (1, 1)                            # placed by the thousand: quiet and repeatable
    wall = model.name in ("stone-wall", "pipe")
    ta, tb = [0, 0, 0], [0, 0, 0]
    ta[ua], tb[va] = 1, 1
    # enclosure, sampled every third texel and blended between
    G = 3
    gw, gh = (f.w - 1) // G + 2, (f.h - 1) // G + 2
    ao = []
    for b in range(gh):
        row = []
        for a in range(gw):
            p = pos(min(a * G, f.w - 1), min(b * G, f.h - 1))
            row.append(_ao((p[0] + n[0], p[1] + n[1], p[2] + n[2]), n, ta, tb, vox, not moves and not rot, d == "up"))
        ao.append(row)
    H = max(1, f.h - 1)
    cy = getattr(box, "cyl", None)
    seed = hash_(*box.lo, *box.hi) % 40 if not wall else 0
    for j in range(f.h):
        for i in range(f.w):
            t = f.px[j][i]
            if not t or len(t) > 2 or t[0] in ("ink", "safety", "stencil"):
                continue
            m = t[0]
            x, y, z = p = pos(i, j)
            u, v = p[ua], p[va]
            a, b = i / G, j / G
            ia, ib = int(a), int(b)
            a, b = a - ia, b - ib
            occ = (ao[ib][ia] * (1 - a) + ao[ib][ia + 1] * a) * (1 - b) + (ao[ib + 1][ia] * (1 - a) + ao[ib + 1][ia + 1] * a) * b
            calm = 0 if model.name == "lab" else .15 if m == "radome" else .4 if era == 2 else .75 if tile else 1.0
            if wall:
                g = .8 * noise(u / 8, v / 8 + 3) if model.name == "stone-wall" else 0     # repeats every tile
                g = .55 * _loop(u, v, 4) + .35 * _loop(u, v + 9, 8)
            else:
                g = .75 * noise(u / 26 + seed, v / 22) + .35 * noise(u / 8, v / 8 + seed)
            e = g * calm
            e -= 4.9 * max(0, occ - (.0 if d == "up" else .10))
            if side:
                e += (.55 - 1.0 * j / H) * min(1, f.h / 20)     # paler at the shoulder, darker below
                if not rot and not tile and era < 2:
                    s = noise(u / 1.7 + seed, v / 34 + 9)       # rain streaks, long and faint
                    e -= max(0, s - .25) * 1.5 * min(1, j / 6)
            elif d == "up":
                e += .7 if m in PAINT or m in DARK else .3
                e += .5 * calm * noise(u / 13 + 5, v / 13 + seed)  # dust lies in drifts
                if m == "concrete" and not wall:
                    e -= 3 * max(0, noise(u / 9 + seed, v / 11) - .3)      # old oil on the slab
            else:
                e -= 1.2
            if getattr(box, "flight", None) and side:
                cx, cz = box.flight
                q = (y + math.atan2(z + .5 - cz, x + .5 - cx) / (2 * math.pi) * 15) % 15
                e += 2 if q < 2 else .5 if q < 6 else -1.5 if q < 9 else -3
            if model.name == "stone-wall":
                e += _pour(x if d in ("north", "south") else z, y, side)
            if cy:
                e += _round(cy, x, y, z, d, STEP.get(m, 1.15))
            foot = y if not moves and not rot else 99
            if foot < 14 and side and m != "white":
                k = (1 - foot / 14) * (1 + .5 * noise(u / 5, 3))
                e += 1.1 * k if m in DARK else -1.5 * k         # pale dust on black steel, grime on anything light
            e += (hash_(x, y * 5 + z, z * 3 + x, 11) % 100 / 100 - .5) * (.55 if m in ("concrete", "stone", "cast") else 0 if model.name == "lab" else .06 if m in ("radome", "stainless") else .3)
            k = t[1] + math.floor(e + .5)
            f.px[j][i] = (m, model.pal.clamp(m, k)) if m != "glass" else (m, model.pal.clamp(m, t[1] + round(e * .5)))
    if f.w < 3 or f.h < 3 or d == "down":
        return
    _edges(f, d, pos, n, vox, model, era, tile, cy, seed, ua, va)


def _pour(a, y, side):
    """Marks of one honest pour: form-tie holes, a faint lift line, damp foot,
    a stain under the top. By place in the tile, so every shape lines up."""
    if not side:
        return .4
    e = 0
    if a % 16 in (7, 8) and y in (15, 16, 31, 32):
        e -= 3 if y in (16, 32) else 2
    elif y == 23:
        e -= 1.1
    if y < 9:
        e -= (9 - y) / 9 * (1.6 + .8 * _loop(a, 2, 4))
    if y > 28:
        e -= max(0, _loop(a, 40, 2.67)) * (y - 28) / 9
    return e


def _loop(u, v, k):
    """Noise that repeats every 32 texels sideways, for walls and pipes."""
    u, v = u % 32 / 32, v
    a = noise(u * 32 / k, v / k + 7)
    return a if u < .75 else a * (1 - (u - .75) * 4) + noise((u - 1) * 32 / k, v / k + 7) * (u - .75) * 4


def _round(cy, x, y, z, d, step):
    """Tone shift that turns a stepped cylinder's flats into one round face."""
    ax, c, r = cy
    if (ax == 1 and d in ("up", "down")) or (ax == 0 and d in ("east", "west")) or (ax == 2 and d in ("north", "south")):
        return 0
    v = [x + .5 - c[0], y + .5 - c[1], z + .5 - c[2]]
    v[ax] = 0
    L = math.sqrt(sum(a * a for a in v)) or 1
    v = [a / L for a in v]
    want = v[2] ** 2 * .8 + v[0] ** 2 * .6 + v[1] ** 2 * (1.0 if v[1] > 0 else .5)
    return max(-2.5, min(2.5, math.log(want / LIGHT[d]) / math.log(step)))


def _edges(f, d, pos, n, vox, model, era, tile, cy, seed, ua, va):
    """Exposed edges: a broken line of light along the top, and a few chips
    where a hook or a boot would land. None on late machines."""
    ends = [(i, 0, 0, -1) for i in range(f.w)] + [(i, f.h - 1, 0, 1) for i in range(f.w)]
    if not cy:
        ends += [(0, j, -1, 0) for j in range(f.h)] + [(f.w - 1, j, 1, 0) for j in range(f.h)]
    _, _, us, _, vs = DIRS[d]
    for i, j, a, b in ends:
        t = f.px[j][i]
        if not t or len(t) > 2 or t[0] in FIXED:
            continue
        p = list(pos(i, j))
        p[ua] += a * us
        p[va] += b * vs
        if tuple(p) in vox:
            continue                                            # flush with a neighbour: no edge here
        if model.shape_key and (p[ua] in (-1, 32) or va == 2 and p[va] in (-1, 32)):
            continue                                            # the next tile carries on
        q = [p[k] + n[k] for k in range(3)]
        if tuple(q) in vox:
            continue
        along = i if b else j
        w = noise(along / 7 + seed * 1.7 + (i + j) * .01, seed + a * 3 + b * 5)
        top = b < 0 and d != "up"
        if (top or d == "up") and not cy:
            if w > -.35 or tile:
                f.step(i, j, 1)
        elif b > 0 and d in SIDES:
            f.step(i, j, -1)
        if era < 2 and not tile and not cy and t[0] in PAINT and w > .68:
            m = "cast" if era == 0 else "primer"
            f.px[j][i] = T(m, 1)
            if w > .8:
                f.set(i - a, j - b, T(m, 0))
                f.px[j][i] = T("steel", -1)
