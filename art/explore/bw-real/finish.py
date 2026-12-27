"""The finishing pass, from Heavy Plant, Real, with Black Works' darker foot and
its causes for wear: every texel gets the sky it can see, the grain of its
material, and the dirt and wear its age and place would give it. Rounds the
fractional tones the painters left. Runs on every face of every model.

Sky: nine rays from the texel into the model's own voxels. Under a deck or
beside a cabinet the paint is simply darker, over several texels, the way it is
on a dull day when there are no cast shadows."""
import math
from kit.model import DIRS, SIDES, spin
from kit.paint import hash_
from palette import B, PALETTE, nearest

EARLY, MIDDLE, LATE = 0, 1, 2
ERA = {"transport-belt": EARLY, "inserter": EARLY, "assembling-machine-1": EARLY, "stone-furnace": EARLY, "small-electric-pole": EARLY,
       "express-transport-belt": LATE, "assembling-machine-3": LATE, "lab": LATE, "beacon": LATE, "electric-furnace": LATE, "big-mining-drill": LATE}
DARK = {"transport-belt", "express-transport-belt", "assembling-machine-3"}      # painted in Black Works' own coarser steps
PAINT = {"blue", "oxide", "yellow", "orange", "green", "kiosk", "plum", "charcoal", "cast"}
COARSE = 1.9                                                                     # fine tones to one of Black Works'
GRAIN = {"concrete": .4, "stone": .45, "brick": .5, "stainless": .12, "white": 0, "radome": 0, "glass": .1, "rubber": .35,
         "galv": .4, "ballast": .8, "soil": .8, "graphite": .1, "steel": .35, "alu": .2, "timber": .3}
STEPS = (1.3, 3.2, 6.5, 12, 21)
NEAR = (1.0, .8, .56, .34, .16)
_state = {}


def vnoise(x, y, s):
    i, j = math.floor(x), math.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    a, b = hash_(i, j, s) & 1023, hash_(i + 1, j, s) & 1023
    c, d = hash_(i, j + 1, s) & 1023, hash_(i + 1, j + 1, s) & 1023
    return ((a + (b - a) * u) * (1 - v) + (c + (d - c) * u) * v) / 1023


def _vox(model, box):
    if _state.get("model") is not model:
        _state.clear()
        _state["model"] = model
        _state["part"] = {id(q): p for p in model.parts for q in p.boxes}
        _state["vox"] = {}
    part = _state["part"][id(box)]
    key = id(part) if part.moves or part.shapes else None
    if key not in _state["vox"]:
        _state["vox"][key] = model._voxels(part, None)
    return _state["vox"][key], part


def _rays(n, side):
    """(direction, weight) of the rays a face with normal n sends out."""
    up = (0, 1, 0) if abs(n[1]) < .8 else (1, 0, 0)
    t = (n[1] * up[2] - n[2] * up[1], n[2] * up[0] - n[0] * up[2], n[0] * up[1] - n[1] * up[0])
    k = math.sqrt(sum(a * a for a in t))
    t = tuple(a / k for a in t)
    b = (t[1] * n[2] - t[2] * n[1], t[2] * n[0] - t[0] * n[2], t[0] * n[1] - t[1] * n[0])
    out = []
    for p, q, w in ((0, 0, 1.2), (1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, .7), (-1, 1, .7), (1, -1, .7), (-1, -1, .7)):
        d = tuple(.62 * n[a] + p * t[a] + q * b[a] for a in range(3))
        k = math.sqrt(sum(a * a for a in d))
        d = tuple(a / k for a in d)
        w *= 1 + .9 * d[1] if side else 1                       # what blocks the sky matters most
        out.append((d, max(.15, w)))
    s = sum(w for _, w in out)
    return [(tuple(tuple(a * r for a in d) for r in STEPS), w / s, d[1]) for d, w in out]


def _true_light(n):
    """The game lights a face by its nearest direction; give a turned one the light its real angle has."""
    x, y, z = map(abs, n)
    got = (1.0 if n[1] > 0 else .5) if y >= max(x, z) - 1e-6 else .8 if z >= x - 1e-6 else .6
    want = n[0] ** 2 * .6 + n[2] ** 2 * .8 + n[1] ** 2 * (1 if n[1] > 0 else .5)
    return max(-2.2, min(2.2, math.log(want / got) / math.log(1.12)))


def finish(f, d, pos, model, box):
    if box.glow or not f.w or not f.h:
        return _round(f)
    if model.name == "stone-wall":
        import wall
        wall.marks(f, d, pos)
    if model.name in DARK:                                       # bring its tones into ours
        for row in f.px:
            for i, t in enumerate(row):
                if t and len(t) == 2 and PALETTE.tones(t[0]) == 7:
                    row[i] = (t[0], B + (t[1] - 3) * COARSE)
    era = ERA.get(model.name, MIDDLE)
    tiny = model.footprint == (1, 1)
    vox, part = _vox(model, box)
    side = d in SIDES
    n = DIRS[d][0]
    # the texel's middle, on the surface, in model space
    c0 = [a + .5 + b * .5 for a, b in zip(pos(0, 0), n)]
    du = [b - a for a, b in zip(pos(0, 0), pos(1, 0))]
    dv = [b - a for a, b in zip(pos(0, 0), pos(0, 1))]
    N = n
    if box.rot:
        o = spin((0, 0, 0), box.rot)
        turn = lambda v: tuple(a - b for a, b in zip(spin(v, box.rot), o))       # noqa: E731
        c0, du, dv, N = spin(c0, box.rot), turn(du), turn(dv), turn(n)
    upright = abs(N[1]) < .5
    top = N[1] > .7
    rays = _rays(N, upright)
    lit = _true_light(N) if box.rot and not getattr(box, "lit", False) else 0
    lo, (nx, ny, nz), g = vox.lo, vox.n, vox.g
    seed = hash_(*[int(v) for v in box.lo], DIRS[d][1] * 3 + n[0] + n[2]) & 0xffff
    seed2 = (0 if top else 7) + (13 if n[0] else 0)
    H = max(1, model.footprint[0] * 26)
    raw = getattr(box, "raw", False)
    chips = era != LATE and not box.rot and "belt" not in model.name and not getattr(box, "nochip", False)
    sky = .7 if era == LATE else 1

    def solid(p):
        return p in vox

    for j in range(f.h):
        for i in range(f.w):
            t = f.px[j][i]
            if not t:
                continue
            if len(t) > 2:
                continue
            m, q = t
            x, y, z = (c0[k] + i * du[k] + j * dv[k] for k in range(3))
            # sky
            occ = 0
            for steps, w, dy in rays:
                for (a, b, c), r in zip(steps, NEAR):
                    Y = y + b
                    if Y < 0:
                        occ += w * r * .5
                        break
                    X, Y, Z = int(x + a) - lo[0], int(Y) - lo[1], int(z + c) - lo[2]
                    if 0 <= X < nx and 0 <= Y < ny and 0 <= Z < nz and g[(Z * ny + Y) * nx + X]:
                        occ += w * r
                        break
            q += lit - 3.3 * occ * sky
            if raw:
                f.px[j][i] = (m, q)
                continue
            # grain, continuous from box to box
            u, v = (x, z) if top or N[1] < -.7 else ((z if abs(N[0]) > abs(N[2]) else x), y)
            ga = (.4 if tiny and top else 1) * GRAIN.get(m, .5 if m in PAINT else 0) * (0 if era == LATE and m in PAINT else 1)
            if ga:
                q += ga * ((vnoise(u / 11, v / 9, seed2) - .5) * (1.2 if top else 1.9) + (vnoise(u / 3.1, v / 3.7, seed2 + 1) - .5) * 1.1)
            if upright:
                q += .55 * (min(1, y / H) - .45)
            if y < 18 and era != LATE and not tiny:                # the foot of everything is darker
                q -= 1.3 * (1 - y / 18) if upright else 0
            if m in PAINT and era != LATE and not box.rot:
                if upright and f.h > 8:                          # rain has drawn the dirt down
                    s = vnoise(u / 1.4, v / 26 + 40, seed2 + 5)
                    if s > .66:
                        q -= (s - .66) * 3.4
                if m + "_d" in PALETTE.ramps:
                    if top:                                      # dust settles, thickest away from feet and edges
                        s = vnoise(u / 8, v / 8, 91) * .65 + vnoise(u / 2.6, v / 2.6, 92) * .35 + occ * .5
                        if s > (.64 if era == EARLY else .69) + (9 if tiny else 0):
                            m += "_d"
                    elif upright and y < 16:                     # splash from the yard
                        s = (1 - y / 16) * .8 + (vnoise(u / 5, v / 5, 93) - .5) * .9
                        if s > .5:
                            m, q = m + "_d", q + .4
            elif m == "concrete" and upright:
                if y < 7 and vnoise(u / 4, 0, 71) * 7 > y - 1:
                    q -= 1
            f.px[j][i] = (m, q)
    if raw:
        return _round(f)
    # free edges: paint polished thin along them, and chipped where it is old
    W, Hh = f.w, f.h
    if (side or top) and W >= 3 and Hh >= 3 and not box.rot:
        for k, (ii, jj, ax) in enumerate((("*", 0, 1), ("*", Hh - 1, 1), (0, "*", 0), (W - 1, "*", 0))):
            for s in range(W if ii == "*" else Hh):
                i, j = (s, jj) if ii == "*" else (ii, s)
                t = f.px[j][i]
                if not t or len(t) > 2:
                    continue
                p = pos(i, j)
                e = dv if ax else du
                sg = -1 if (jj if ax else ii) == 0 else 1
                a = tuple(int(p[r] + e[r] * sg) for r in range(3))
                if a in vox or tuple(a[r] + n[r] for r in range(3)) in vox:
                    continue
                m, q = t
                base = m[:-2] if m.endswith("_d") else m
                low = side and k == 1
                if low:
                    f.px[j][i] = (m, q - .6)
                    continue
                along = p[0] * 3 + p[1] * 5 + p[2] * 7
                line = p[0] + p[1] + p[2]
                wear = vnoise(line / 5.3, (p[0] // 9 + p[2] // 9) * .7, 31) * .7 + vnoise(line / 1.7, 3, 32) * .3
                if base in PAINT and chips and min(W, Hh) >= 4:
                    lim = .80 if era == EARLY else .85
                    if wear > lim:
                        f.px[j][i] = ("steel", .8 + 4 * (wear - lim) * 3) if base in ("charcoal", "cast") else ("rust", 3 + (along % 3) * .6)
                        jn, inn = (j + 1 if ax and jj == 0 else j), (i + 1 if ii == 0 else i - 1 if ii == W - 1 else i)
                        if wear > lim + .06 and 0 <= jn < Hh and 0 <= inn < W and f.px[jn][inn] and len(f.px[jn][inn]) == 2:
                            f.px[jn][inn] = ("rust", 2.6)
                        if side and k == 0 and hash_(along, 4) % 4 == 0 and not tiny:     # and it weeps
                            for r in range(1, 3 + hash_(along, 5) % 7):
                                if j + r < Hh and f.px[j + r][i] and len(f.px[j + r][i]) == 2 and f.px[j + r][i][0].replace("_d", "") == base:
                                    f.px[j + r][i] = ("rust", 2.8 - r * .1) if r < 3 else (f.px[j + r][i][0], f.px[j + r][i][1] - .7)
                        continue
                f.px[j][i] = (m, q + (.9 if wear > .4 else .45))
    _round(f)


def _round(f):
    for row in f.px:
        for i, t in enumerate(row):
            if not t:
                continue
            n = PALETTE.tones(t[0])
            if len(t) == 2:
                row[i] = (t[0], nearest(t[1])) if n == 7 else (t[0], PALETTE.clamp(t[0], int(max(0, t[1]) + .5)))
            else:
                row[i] = (t[0], PALETTE.clamp(t[0], int(t[1])), 1)
