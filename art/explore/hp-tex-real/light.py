"""Light, dirt and wear, worked out from where a texel is on the machine.

`finish` runs on every face after its painter. Painters leave tones as
fractions; this adds the light a texel gets (how much open sky and floor it
sees past the rest of the machine), the dirt that gravity would put there, and
chips on corners that stand proud, then rounds to the ramp."""
import math
import random
from kit.model import DIRS, SIDES

EARLY, MIDDLE, LATE, CLEAN = 0, 1, 2, 3
ERA = {"transport-belt": EARLY, "inserter": EARLY, "assembling-machine-1": EARLY, "stone-furnace": EARLY,
       "small-electric-pole": EARLY, "express-transport-belt": LATE, "assembling-machine-3": LATE,
       "lab": CLEAN, "beacon": CLEAN}
CHIP = (.72, .77, .91, 2)                       # noise above this is a chip
GRIME = (1, .85, .5, .25)
PAINT = {"blue", "oxide", "yellow", "orange", "green", "kiosk", "white", "radome", "safety"}
DARK = {"charcoal", "cast", "rubber", "graphite", "stone", "timber"}
BARE = {"charcoal", "cast", "steel", "galv", "graphite"}
LIT = {"fire", "arc", "lamp", "led", "screen", "go", "amber", "red", "ember", "litglass"}
GRAIN = {"cast": .55, "concrete": .2, "stone": .5, "rubber": .25, "galv": .2, "timber": .4, "firebrick": .6, "charcoal": .3}

_rng = random.Random(77)                        # seeded: the same table on every run
_P = list(range(256))
_rng.shuffle(_P)
_R = [(k + .5) / 256 for k in range(256)]
_rng.shuffle(_R)


def cell(*n):
    h = 0
    for v in n:
        h = _P[(h + v) & 255]
    return _R[h]


def noise(x, y=0, z=0, seed=0):
    """Smooth noise, 0 to 1, features one unit across."""
    a, b, c = math.floor(x), math.floor(y), math.floor(z)
    u, v, w = x - a, y - b, z - c
    u, v, w = u * u * (3 - 2 * u), v * v * (3 - 2 * v), w * w * (3 - 2 * w)
    t = 0
    for i, p in ((0, 1 - u), (1, u)):
        for j, q in ((0, 1 - v), (1, v)):
            for k, r in ((0, 1 - w), (1, w)):
                if p and q and r:
                    t += p * q * r * cell(a + i, b + j, c + k, seed)
    return t


# ---- how open a place is ------------------------------------------------------------
_cache = {}


def _grid(model, box):
    """Solid voxels that can shade this box, once per part and rotation."""
    if _cache.get("model") is not model:
        _cache.clear()
        _cache["model"] = model
        _cache["part"] = {id(b): p for p in model.parts for b in p.boxes}
    part = _cache["part"][id(box)]
    key = id(part), box.rot
    if key not in _cache:
        _cache[key] = model._voxels(part, box.rot)
    return _cache[key], part


REACH = (1, 2, 4, 6, 9, 12, 16, 21, 27)


def _rays(d):
    n, ua, _, va, _ = DIRS[d]
    u, v = [0, 0, 0], [0, 0, 0]
    u[ua], v[va] = 1, 1
    out = []
    for a, b, c in ((1, 0, 0), (.7, .7, 0), (.7, -.7, 0), (.7, 0, .7), (.7, 0, -.7), (.35, .93, 0), (.35, -.93, 0), (.35, 0, .93), (.35, 0, -.93),
                    (.5, .6, .6), (.5, -.6, .6), (.5, .6, -.6), (.5, -.6, -.6)):
        r = tuple(a * n[k] + b * u[k] + c * v[k] for k in range(3))
        w = a * (.55 + .45 * r[1] if r[1] >= 0 else .55 + .2 * r[1])
        out.append((r, w))
    s = sum(w for _, w in out)
    return [(r, w / s) for r, w in out]


RAYS = {d: _rays(d) for d in DIRS}


def openness(vox, p, d, floor):
    lx, ly, lz = vox.lo
    nx, ny, nz = vox.n
    g, tot = vox.g, 0
    x, y, z = p[0] - lx + .5, p[1] - ly + .5, p[2] - lz + .5
    for (a, b, c), w in RAYS[d]:
        s = 1
        for t in REACH:
            i, j, k = int(x + a * t), int(y + b * t), int(z + c * t)
            if floor and j < 0:
                s = .75
                break
            if 0 <= i < nx and 0 <= j < ny and 0 <= k < nz and g[(k * ny + j) * nx + i]:
                s = t / 34
                break
        tot += s * w
    return tot


def light(f, d, pos, vox, floor):
    """Tones to add for light, on a coarse grid, smoothed between."""
    st = 1 if min(f.w, f.h) < 5 else 2 if min(f.w, f.h) < 14 else 3
    n = DIRS[d][0]
    xs = sorted({*range(0, f.w, st), f.w - 1})
    ys = sorted({*range(0, f.h, st), f.h - 1})
    val = {}
    for j in ys:
        for i in xs:
            p = pos(i, j)
            q = (p[0] + n[0], p[1] + n[1], p[2] + n[2])
            val[i, j] = None if q in vox else openness(vox, q, d, floor)
    out = []
    for j in range(f.h):
        j0 = min(j // st * st, f.h - 1)
        j1 = min(j0 + st, f.h - 1)
        v = (j - j0) / (j1 - j0) if j1 > j0 else 0
        row = []
        for i in range(f.w):
            i0 = min(i // st * st, f.w - 1)
            i1 = min(i0 + st, f.w - 1)
            u = (i - i0) / (i1 - i0) if i1 > i0 else 0
            s = t = 0
            for a, wa in ((i0, 1 - u), (i1, u)):
                for b, wb in ((j0, 1 - v), (j1, v)):
                    q = val[a, b]
                    if q is not None and wa * wb:
                        s, t = s + q * wa * wb, t + wa * wb
            row.append(s / t if t else .4)
        out.append(row)
    return out


# ---- round bars built of steps --------------------------------------------------------
LEVEL = {"up": 1, "down": .5, "north": .8, "south": .8, "east": .6, "west": .6}


def roundness(d, p, axis, c):
    """The engine lights a stepped cylinder as flat faces. This is the tone that
    gives each texel the light its place on the true curve would have."""
    v = [p[k] + .5 - c[k] for k in range(3)]
    v["xyz".index(axis)] = 0
    s = sum(a * a for a in v) or 1
    b = (v[0] ** 2 * .6 + v[2] ** 2 * .8 + v[1] ** 2 * (1 if v[1] > 0 else .5)) / s
    return max(-1.6, min(1.6, math.log(b / LEVEL[d]) / .26))


# ---- the pass ---------------------------------------------------------------------------
def finish(f, d, pos, model, box):
    if box.glow:
        for row in f.px:
            row[:] = [t and (t[0], int(t[1])) for t in row]
        return
    era = ERA.get(model.name, MIDDLE)
    dirt, thr = GRIME[era], CHIP[era]
    vox, part = _grid(model, box)
    small = model.footprint == (1, 1)
    ground = not part.moves and not box.rot
    side = d in SIDES
    n, ua, us, va, vs = DIRS[d]
    name = getattr(box, "name", "")
    curve = f.curve if hasattr(f, "curve") else getattr(box, "curve", None)
    opens = light(f, d, pos, vox, ground)
    ref = {"up": .97, "down": .9}.get(d, .93)
    # which of the face's four edges stand proud
    def free(i, j, di, dj):
        q = list(pos(i, j))
        q[ua] += di * us
        q[va] += dj * vs
        return tuple(q) not in vox and (q[0] + n[0], q[1] + n[1], q[2] + n[2]) not in vox
    src = list(getattr(f, "drips", ()))
    if side and f.h >= 10 and not box.rot and f.px[0][0] and f.px[0][0][0] not in ("stainless", "steel"):                          # rain runs down from the top edge
        for i in range(f.w):
            p = pos(i, 0)
            r = cell(p[0], p[2], 3, len(name))
            if r > .86:
                src.append((i, 0, int(f.h * (.25 + .6 * cell(p[0], p[2], 9))), .55 * dirt))
    run = {}
    for x, y, L, s in src:
        for k in range(L):
            if 0 <= x < f.w and y + k < f.h:
                run[x, y + k] = run.get((x, y + k), 0) - s * (1 - k / L) ** .7
    chips = {}
    if thr < 1 and f.w >= 4 and f.h >= 4 and d != "down":
        for i in range(f.w):
            for j in {0, 1, 2, f.h - 3, f.h - 2, f.h - 1} if 2 < i < f.w - 3 else range(f.h):
                e = min((k for k, q in ((i, (0, j, -1, 0)), (f.w - 1 - i, (f.w - 1, j, 1, 0)), (j, (i, 0, 0, -1)), (f.h - 1 - j, (i, f.h - 1, 0, 1)))
                         if k < 3 and free(*q)), default=9)
                if e < min(3, max(1, min(f.w, f.h) // 5)):
                    x, y, z = pos(i, j)
                    touch = .06 if ground and 8 < y < 40 else 0
                    k = noise(x / 5, y / 5, z / 5, 21) * .8 + cell(x, y, z, 4) * .2 + touch - thr - e * .055
                    if k > 0:
                        chips[i, j] = k
    for j in range(f.h):
        for i in range(f.w):
            t = f.px[j][i]
            if not t:
                continue
            m, v = t[0], t[1]
            if len(t) > 2 or m in LIT or m == "ink":
                f.px[j][i] = (m, int(v), *t[2:])
                continue
            x, y, z = pos(i, j)
            if m == "stencil":
                f.px[j][i] = (m, 0 if noise(x / 3, y / 3, z / 3, 8) > .62 or opens[j][i] < .6 else 1)
                continue
            q = (opens[j][i] / ref - 1) * (3.0 if d != "up" else 2.2)
            v += max(-1.8, q)
            if curve:
                v += roundness(d, (x, y, z), *curve)
            # broad, soft unevenness, stretched down a wall and round on a floor
            wide = noise(x / 13, y / 24, z / 13, 1) - .5 if side else noise(x / 14, y / 9, z / 14, 1) - .5
            v += wide * (.62 if era < LATE else .35) * (1 if m not in ("stainless", "steel") else .5)
            v += (cell(x, y, z, 2) - .5) * GRAIN.get(m, .06)
            if d == "up":
                dust = noise(x / 12, z / 12, 0, 6) * .7 + noise(x / 4, z / 4, 0, 6) * .3
                v += dirt * .62 * dust * max(0, opens[j][i] - .45) / .5 if m != "stainless" and model.name != "stone-wall" else .1
            elif side and ground:
                if m in DARK and y < 12:                              # dust and mud splashed up from the ground
                    v += dirt * (1 - y / 12) * (.5 + 1.4 * noise(x / 4, y / 6, z / 4, 7)) * .9
                elif m not in DARK and y < 7:
                    v -= dirt * (1 - y / 7) * (.3 + noise(x / 4, y / 5, z / 4, 7))
                elif y < 40:
                    v -= dirt * .35 * (1 - y / 40)
            v += run.get((i, j), 0)
            k = chips.get((i, j), 0)
            if k:
                if m in PAINT:
                    if k > .075:
                        m, v = "cast", 3.6 + v / 6
                        if noise(x / 2, y / 2, z / 2, 12) > .6 and not small:
                            m, v = "rust", 2.6
                    else:
                        m, v = "primer", 1.6 + v * .3
                elif m in BARE:
                    v += .9                                           # rubbed bright
                elif m in ("concrete", "stone", "firebrick"):
                    v += .8 if k > .07 else -.5
            f.px[j][i] = (m, max(0, min(6, round(v))))
