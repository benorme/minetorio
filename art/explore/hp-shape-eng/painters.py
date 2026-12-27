"""Engineering-realism surfaces, marks, and the light-and-wear pass.

Names and arguments are a superset of Heavy Plant's painters, so models written
for that direction can be baked through this file unchanged. A surface painter
lays a quiet sheet with real joints; everything that depends on where a texel
is in the machine (occlusion, overhang shade, sun, streaks, dust, chips) is
done once in `finish`.
"""
from kit.model import DIRS, SIDES
from kit.paint import Paint, at, diagonal, emit, glyph, hash_, hole, rect, solid    # noqa: F401
from palette import BASE

NOTHING = Paint(lambda f: None)


def T(m, d=0):
    return (m, max(0, BASE[m] + d))


def flat(m, d=0):
    return solid(*T(m, d))


_N = {}


def noise(x, y, size, seed=0):
    """Smooth value noise, 0 to 1, features about `size` texels."""
    x, y = x / size, y / size
    i, j = int(x // 1), int(y // 1)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)

    def h(a, b):
        k = (a, b, seed)
        if k not in _N:
            _N[k] = (hash_(a, b, seed, 77) % 1024) / 1023
        return _N[k]
    return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v


def speckle(d=1, amount=7, seed=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if hash_(x, y, f.w * 31 + f.h, seed) % amount == 0:
                    f.step(x, y, d)
    return Paint(fn)


def patches(d=-1, amount=11, size=2, seed=0):
    return NOTHING                                  # broad tone variation comes from `finish`


def seam(f, x, y, w, h, m=None):
    """A weld or panel joint: a shade line with light caught on one lip."""
    v = h > w
    for j in range(max(0, y), min(f.h, y + h)):
        for i in range(max(0, x), min(f.w, x + w)):
            f.step(i, j, -2)
            f.step(i + 1, j, 1) if v else f.step(i, j + 1, 1)


def vseams(m, every=24, d=-1, x0=None):
    def fn(f):
        n = max(1, round(f.w / every))
        for i in range(1, n):
            seam(f, i * f.w // n, 0, 1, f.h)
    return Paint(fn)


def hseams(m, every=20, d=-1):
    def fn(f):
        n = max(1, round(f.h / every))
        for i in range(1, n):
            seam(f, 0, i * f.h // n, f.w, 1)
    return Paint(fn)


# ---- construction, by era ----------------------------------------------------
def rivets(pitch=5, d=1, rows=True, cols=False, inset=2):
    """True-size heads: one light texel with its shade under it."""
    def fn(f):
        if f.w < 8 or f.h < 8:
            return
        dots = []
        if rows:
            dots += [(x, y) for x in range(inset, f.w - 1, pitch) for y in (inset, f.h - inset - 2)]
        if cols:
            dots += [(x, y) for y in range(inset + pitch, f.h - inset - 2, pitch) for x in (inset, f.w - inset - 1)]
        for x, y in dots:
            f.step(x, y, d), f.step(x, y + 1, -1)
    return Paint(fn)


def cast(m, d=0, riv=True):
    """Early: paint on cast iron, a lapped plate edge with rivets."""
    return flat(m, d) + (rivets(6) if riv else NOTHING)


def iron(d=0):
    """Bare cast iron: sand-cast grain."""
    return flat("cast", d) + speckle(1, 13) + speckle(-1, 17, 5)


def plate(m, d=0, seam=26):
    """Middle: paint on welded plate."""
    return flat(m, d) + (vseams(m, max(seam, 14)) if seam else NOTHING)


def ribbed(m, d=0, every=14):
    """Welded plate with stiffener ribs: light, body, shade."""
    def fn(f):
        n = max(1, round(f.w / every))
        for i in range(1, n):
            x = i * f.w // n
            for y in range(f.h):
                f.step(x - 1, y, 1), f.step(x + 1, y, -1), f.step(x + 2, y, -1)
    return flat(m, d) + Paint(fn)


def moulded(m, d=0, gap=28, horizontal=False):
    """Late: clean flat panels with shadow-gap joints."""
    def fn(f):
        L = f.h if horizontal else f.w
        n = max(1, round(L / max(gap, 16))) if gap else 1
        for i in range(1, n):
            k = i * L // n
            f.rect(0 if horizontal else k, k if horizontal else 0, f.w if horizontal else 1, 1 if horizontal else f.h, T(m, d - 2))
    return flat(m, d) + Paint(fn)


def stainless(d=0, along=False):
    """Brushed: soft bands along the grain, never mirror stripes."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = (y, x) if along else (x, y)
                v = noise(a, 3, 5, 21) * 1.5 + noise(a, b / 9, 1.5, 22) * .7 - 1.1
                f.set(x, y, T("stainless", d + round(v)))
    return Paint(fn)


def galv(d=0):
    """Hot-dip galvanising: faint irregular spangle."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("galv", d + (1 if noise(x, y, 2.6, 31) > .8 else -1 if noise(x, y, 3.4, 32) > .88 else 0)))
    return Paint(fn)


def bare(d=0, vertical=False, m="steel"):
    """Rubbed metal: fine streaks along the travel."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = (x, y) if vertical else (y, x)
                v = noise(a * 3, b / 6, 1.7, 41)
                f.set(x, y, T(m, d + (1 if v > .68 else -1 if v < .26 else 0)))
    return Paint(fn)


def concrete(d=0):
    return flat("concrete", d)


def stonework(d=0, bw=15, bh=8):
    """Dressed ashlar: thin joints, tooled faces, one tone a block."""
    def fn(f):
        for y in range(f.h):
            k = f.h - 1 - y
            row = k // bh
            for x in range(f.w):
                xx = x + (bw // 2 if row % 2 else 0)
                if k % bh == bh - 1 or xx % bw == 0:
                    f.set(x, y, T("stone", d - 2))
                    continue
                t = d + (0, 0, 1, -1, 0)[hash_(xx // bw, row, 7) % 5]
                if k % bh == bh - 2:
                    t += 1                                      # light on the block's upper arris
                elif hash_(x, y, 9) % 9 == 0:
                    t -= 1
                f.set(x, y, T("stone", t))
    return Paint(fn)


def firebrick(d=0, bw=4, bh=2):
    """True-size brick (25 by 12 cm)."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                r = y // (bh + 1)
                xx = x + (2 if r % 2 else 0)
                f.set(x, y, T("firebrick", d - 2) if y % (bh + 1) == bh or xx % (bw + 1) == bw
                      else T("firebrick", d + (0, 0, 1, -1)[hash_(xx // (bw + 1), r, 5) % 4]))
    return Paint(fn)


def timber(d=0):
    def fn(f):
        for x in range(f.w):
            for y in range(f.h):
                f.set(x, y, T("timber", d + round(noise(x * 2, y / 11, 1.3, 51) * 3 - 1.5)))
    return Paint(fn)


def porcelain():
    """Glazed sheds: light on the skirt, shade under it."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("porcelain", (1, 0, -2)[y % 3] + (1 if x == max(0, f.w // 3 - 1) else 0)))
    return Paint(fn)


def glass(d=0):
    """Dark glazing with one broad, faint reflection."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = (x + y) % 46
                f.set(x, y, T("glass", d + (1 if 8 <= k < 17 else 0) + (1 if 19 <= k < 21 else 0) - (1 if y < 2 else 0)))
    return Paint(fn)


def chequer(m, d=0):
    """Tread plate: short raised bars, alternate directions."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = x % 6, y % 6
                if (a in (1, 2) and b == 1) or (a == 4 and b in (3, 4)):
                    f.step(x, y, 1)
    return flat(m, d) + Paint(fn)


def grating(m="galv", d=-1):
    """Open bar grating: bearing bars with dark slots, a cross rod every eight."""
    return Paint(lambda f: [f.set(x, y, T(m, d if y % 8 == 0 else (d if x % 2 else d - 2))) for y in range(f.h) for x in range(f.w)])


def rows(m, tones, d=0):
    return Paint(lambda f: [f.rect(0, y, f.w, 1, T(m, d + tones[y % len(tones)])) for y in range(f.h)])


def cols(m, tones, d=0):
    return Paint(lambda f: [f.rect(x, 0, 1, f.h, T(m, d + tones[x % len(tones)])) for x in range(f.w)])


def louvre(x, y, w, h, m="charcoal", d=0):
    """Pressed blades in a frame: lit lip, blade, dark slot."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                edge = i in (0, f.w - 1) or j in (0, f.h - 1)
                f.set(i, j, T(m, d - 1) if edge else T(m, d + (1, -1, -3)[(j - 1) % 3]))
    return at(x, y, w, h, Paint(fn))


def strapped(m, every=16, d=0, vertical=False):
    """Clad insulation: a lap joint under a thin band."""
    def fn(f):
        for k in range(f.w if vertical else f.h):
            q = k % every
            if q in (every - 1, every - 2):
                for i in range(f.h if vertical else f.w):
                    f.step(k if vertical else i, i if vertical else k, 1 if q == every - 2 else -1)
    return flat(m, d) + Paint(fn)


def courses(m, h=14, d=0, foot=None):
    """Tank shell: welded strakes, staggered vertical butts, optional dark bottom course."""
    def fn(f):
        for y in range(f.h):
            c, k = (f.h - 1 - y) // h, (f.h - 1 - y) % h
            for x in range(f.w):
                if foot and c == 0:
                    f.set(x, y, T(foot, 0))
                if k == h - 1:
                    f.step(x, y, -1)
                elif k == h - 2:
                    f.step(x, y, 1)
    return flat(m, d) + Paint(fn)


# ---- drawn features, true size -------------------------------------------------------
def on(fn):
    return Paint(fn)


def door(x, y, w=14, h=32, vent=False, window=False, lock=None):
    """A steel door set in a frame, standing on the face's bottom edge if y is -1."""
    def fn(f):
        Y = f.h - h if y == -1 else y
        for j in range(h):
            for i in range(w):
                e = i in (0, w - 1) or j == 0
                if e:
                    f.step(x + i, Y + j, -2)
        for j in range(1, h):
            f.step(x + 1, Y + j, 1)
        for j in (5, h // 2, h - 6):
            f.step(x, Y + j, 3), f.step(x, Y + j + 1, 3)        # hinges
        f.set(x + w - 3, Y + h // 2, T("steel", 2)), f.set(x + w - 3, Y + h // 2 + 1, T("steel", -1))
        f.set(x + w - 4, Y + h // 2, T("steel", 1))
        if window:
            for j in range(8):
                for i in range(w - 6):
                    f.set(x + 3 + i, Y + 4 + j, T("glass", 1 if (i + j) in (5, 6) else 0))
        if vent:
            for j in range(9):
                for i in range(w - 6):
                    f.step(x + 3 + i, Y + h - 13 + j, (1, -1, -3)[j % 3])
        for j in range(3):                                      # kick marks
            for i in range(2, w - 2):
                if hash_(i, j, 5) % 3 == 0:
                    f.step(x + i, Y + h - 1 - j, -1)
    return Paint(fn)


def hatch(x, y, w, h, bolt=True):
    """A bolted access cover."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x - w + 1, y if y >= 0 else f.h + y - h + 1
        for j in range(h):
            for i in range(w):
                if j == h - 1 or i == w - 1:
                    f.step(X + i, Y + j, -2)
                elif j == 0 or i == 0:
                    f.step(X + i, Y + j, 1)
        if bolt:
            for i in range(2, w - 1, max(3, (w - 5) // max(1, round((w - 5) / 6)))):
                for j in (2, h - 3):
                    f.step(X + i, Y + j, 2), f.step(X + i, Y + j + 1, -1)
    return Paint(fn)


def nameplate(x, y, w=8, h=5, m="steel"):
    """Engraved maker's plate."""
    def fn(f):
        f.rect(x, y, w, h, T(m, 0))
        f.rect(x, y, w, 1, T(m, 1))
        for j in range(2, h - 1, 2):
            f.rect(x + 1, y + j, w - 2 - (j % 4 == 0) * 2, 1, T(m, -2))
    return Paint(fn)


def drips(x, y, w, n, m="grime", seed=0):
    """Oil weeping down from a joint."""
    def fn(f):
        for i in range(w):
            for j in range(hash_(i, seed, 9) % n):
                f.set(x + i, y + j, T(m, 0 if j < 3 else 1)) if hash_(i, seed) % 3 == 0 else None
    return Paint(fn)


def bars(n, m="stencil", x=2, y=2, w=2, h=5):
    """Tier: a count of stencilled bars, doubled for the 32 px tile."""
    w, h, g = max(3, w * 2 - 1), max(6, h * 2), 2
    x, y = [2 * v if v >= 0 else 2 * v + 1 for v in (x, y)]

    def fn(f):
        X = x if x >= 0 else f.w + x - (n * (w + g) - g) + 1
        Y = y if y >= 0 else f.h + y - h + 1
        for i in range(n):
            f.rect(X + i * (w + g), Y, w, h, T(m))
    return Paint(fn)


def hazard(x, y, w, h, s=4):
    return at(x, y, w, h, diagonal(("safety", 2), ("ink", 0), max(s, 3)))


def placard(x, y):
    """Small yellow warning triangle with its black bolt."""
    return glyph(["...#...", "..###..", "..###..", ".#####.", "#######"], "safety", 3, x, y) + (glyph(["#", "#"], "ink", 0, x + 3, y + 2) if x is not None and x >= 0 else NOTHING)


def lamp(x, y, m, tone=0, w=1, h=1):
    return emit(rect(x, y, w, h, m, tone))


def px(x, y, m, d=0, w=1, h=1):
    return Paint(lambda f: f.rect(x if x >= 0 else f.w + x, y if y >= 0 else f.h + y, w, h, T(m, d)))


# ---- cut-out drawings on thin boxes ------------------------------------------------
def ladder(m="safety", d=0, pitch=5):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, d) if x in (0, f.w - 1) else T("steel", 0) if y % pitch == 2 else None)
    return Paint(fn)


def railing(m="safety", d=0, post=16, toe=2):
    """Handrail from the side: top rail, knee rail, posts, toe board."""
    def fn(f):
        n = max(1, round((f.w - 1) / post))
        posts = {round(i * (f.w - 1) / n) for i in range(n + 1)}
        for y in range(f.h):
            for x in range(f.w):
                top = y == 0
                if top or x in posts or (f.h >= 9 and y == f.h // 2):
                    f.set(x, y, T(m, d + (1 if top else 0)))
                elif f.h >= 12 and y >= f.h - toe:
                    f.set(x, y, T(m, d - 1))
                else:
                    f.set(x, y, None)
    return Paint(fn)


def xbrace(m, d=0, panel=None, leg=0, t=1.0):
    """Lattice panel: optional legs, struts, crossed diagonals."""
    def fn(f):
        ph = panel or max(6, round(f.h / max(1, round(f.h / (f.w * 1.1)))))
        for y in range(f.h):
            k = y % ph
            for x in range(f.w):
                u = leg + k * (f.w - 1 - 2 * leg) / max(1, ph - 1)
                lg = x < leg or x >= f.w - leg
                on = lg or k == 0 or abs(x - u) < t or abs((f.w - 1 - x) - u) < t
                f.set(x, y, T(m, d + (0 if lg else -1)) if on else None)
    return Paint(fn)


def mesh(m="safety", d=0, frame=1, pitch=3):
    """A guard panel: framed welded mesh."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = x < frame or y < frame or x >= f.w - frame or y >= f.h - frame
                f.set(x, y, T(m, d) if e else T("charcoal", 1) if x % pitch == 0 or y % pitch == 0 else None)
    return Paint(fn)


def spokes(m, d=0, rim=5, hub=5, n=4):
    """A wheel face: rim, hub and tapered spokes, open between."""
    def fn(f):
        c, R = (f.w - 1) / 2, f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r = (dx * dx + dy * dy) ** .5
                if r > R:
                    continue
                sw = 1.2 + (1 - r / R) * 1.3
                on = r >= R - rim or r <= hub or abs(dx) < sw or abs(dy) < sw or (n >= 6 and abs(abs(dx) - abs(dy)) < sw * 1.3)
                t = 1 if r >= R - 1.2 or hub - 1 < r <= hub else -1 if R - rim <= r < R - rim + 1 else 0
                f.set(x, y, T(m, d + t) if on else None)
    return Paint(fn)


def fan(m="steel", d=-1):
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r = (dx * dx + dy * dy) ** .5
                on = r <= 2.5 or (r <= f.w / 2 and (dx * dy > 0) == (abs(dx) > abs(dy)))
                f.set(x, y, T(m, d + (1 if r <= 2.5 else 0)) if on else None)
    return Paint(fn)


# ---- light and wear, by place in the machine ------------------------------------------
EARLY, MIDDLE, LATE = 0, 1, 2
ERA = {"transport-belt": EARLY, "inserter": EARLY, "assembling-machine-1": EARLY, "stone-furnace": EARLY, "small-electric-pole": EARLY,
       "express-transport-belt": LATE, "assembling-machine-3": LATE, "lab": LATE, "beacon": LATE}
PAINT = {"blue", "oxide", "yellow", "orange", "green", "kiosk", "white", "radome"}
CHIPS = PAINT - {"white", "radome"} | {"charcoal"}
DARK = {"charcoal", "cast", "rubber", "graphite", "stone", "timber"}
REPEAT = {"transport-belt", "express-transport-belt", "stone-wall", "pipe"}
MARKS = {"ink", "safety", "glass", "copper", "valve"}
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


AO = (1.35, .85, .5, .3, .15)


def finish(f, d, pos, model, box):
    if getattr(box, "raw", False) or box.glow:
        return
    era = ERA.get(model.name, MIDDLE)
    wear = (1.0, .6, .12)[era]
    if model.name == "lab":
        wear = .05
    rep = model.name in REPEAT
    vox = _vox(model, box)
    n, ua, us, va, vs = DIRS[d]
    side = d in SIDES
    uvec = tuple(us if k == ua else 0 for k in range(3))
    vvec = tuple(vs if k == va else 0 for k in range(3))
    steps = [uvec, tuple(-a for a in uvec), vvec, tuple(-a for a in vvec)]
    W, H = f.w, f.h
    limit = [model.footprint[0] * model.res, 10 ** 6, model.footprint[1] * model.res]

    def free(i, j, s):
        """Is the box's own edge here a real convex corner?"""
        p = pos(i, j)
        q = (p[0] + s[0], p[1] + s[1], p[2] + s[2])
        if rep and (q[0] < 0 or q[2] < 0 or q[0] >= limit[0] or q[2] >= limit[2]):
            return False
        return q not in vox and (q[0] + n[0], q[1] + n[1], q[2] + n[2]) not in vox
    thin = W < 3 or H < 3
    top = [side and free(i, 0, steps[3]) for i in range(W)]
    bot = [free(i, H - 1, steps[2]) for i in range(W)]
    lef = [free(0, j, steps[1]) for j in range(H)]
    rig = [free(W - 1, j, steps[0]) for j in range(H)]
    if not side:
        top = [free(i, 0, steps[3]) for i in range(W)]
    rnd = getattr(box, "cylinder", None)
    static = not box.rot
    wall = model.name == "stone-wall"
    for j in range(H):
        for i in range(W):
            t = f.px[j][i]
            if not t or len(t) > 2:
                continue
            m = t[0]
            x, y, z = pos(i, j)
            o = (x + n[0], y + n[1], z + n[2])
            if o in vox:
                continue
            a, b = (x + z, y) if side else (x, z)
            s = 0.0
            # how close another surface stands, along this face
            for q in steps:
                for k in range(1, 6):
                    if (o[0] + q[0] * k, o[1] + q[1] * k, o[2] + q[2] * k) in vox:
                        s -= AO[k - 1]
                        break
            if side:
                for k, w in ((2, .75), (4, .6), (7, .45), (11, .3), (16, .2)):     # shade under an overhang
                    if (o[0] + n[0] * 2, o[1] + k, o[2] + n[2] * 2) in vox:
                        s -= w * 1.5
                        break
                for k in (4, 9):                                   # facing another mass across a gap
                    if (o[0] + n[0] * k, o[1], o[2] + n[2] * k) in vox:
                        s -= .5
                        break
            elif d == "up":
                for k in (3, 8, 16, 28, 44):
                    if (o[0], o[1] + k, o[2]) in vox:
                        s -= 1.1 if k < 28 else .7
                        break
                else:
                    s += .25 if m in PAINT else 0
            else:
                s -= .8
            if rnd and side or rnd and rnd[0] != 1:                # a round body turns away from the light
                ax, c, r = rnd
                k = [q for q in range(3) if q != ax and not n[q]]
                if k:
                    e = ((x, y, z)[k[0]] + .5 - c[k[0]]) / r
                    if ax != 1 and k[0] == 1:
                        s += e * 1.4 - (.3 if e < -.5 else 0)
                    else:
                        s += .55 - 2.1 * e * e
            # broad unevenness of the material
            grain = .55 if wall else {"concrete": 1.1, "cast": 1.0, "stone": .8, "timber": .7, "rubber": .5}.get(m, (1.0, .62, .3)[era])
            s += (noise(a, b, 13, 3) - .5) * grain + (noise(a, b, 4.5, 4) - .5) * grain * .7
            if static and side and not wall:
                if y < 9:                                           # splashed dust and dirt
                    q = (9 - y) / 9 * (.4 + noise(a, y * 2, 4, 6)) * (wear * .7 + .3)
                    s += q * (1.1 if m in DARK else -1.3)
                if m in PAINT and era != LATE or m in ("concrete", "white", "alu", "galv"):
                    c = noise(a * 5, 7, 6, 8)                       # rain streaks from the top edge
                    if c > .66 and top[i] and j < H * (.3 + c * .5) and H > 9:
                        s -= .8 * (c - .4) * 1.6 * (1 - j / H) * (1 if era != LATE else .4)
            if m not in MARKS:
                if top[i] and j == 0 and not thin:
                    s += .95 if noise(a, 5, 5, 12) > .3 else .3
                if (lef[j] and i == 0 or rig[j] and i == W - 1) and W > 3:
                    s += .45
                if bot[i] and j == H - 1 and side and H > 3:
                    s -= .8
            v = s + .5
            k = int(v // 1)
            if m == "safety":
                k = max(-1, min(0, k))
            elif m == "ink" or m == "copper":
                k = max(-1, min(1, k))
            elif m in ("stencil",):
                k = max(-1, min(1, k)) - (1 if noise(a, b, 2.2, 14) > .8 and era != LATE else 0)
            else:
                k = max(-3, min(3, k))
            if m in CHIPS and wear > .2 and not (rnd and thin):
                e = min(i if lef[j] else 99, W - 1 - i if rig[j] else 99, j if top[i] else 99, H - 1 - j if bot[i] else 99)
                if e < 3:
                    c = noise(a * 1.0, b * 1.0, 3.2, 15) + noise(a, b, 9, 16) * .55
                    lim = (1.2 if era == EARLY else 1.28) + e * .1 + (.12 if min(W, H) < 9 else 0)
                    if c > lim:
                        f.px[j][i] = T("rust", 0 if c < lim + .07 else -1) if m != "charcoal" else T("steel", -2)
                        if e == 0 and c > lim + .13:
                            f.px[j][i] = T("steel", -1)
                        continue
            if m in ("cast", "charcoal") and era != LATE and not rep and noise(a, b, 6, 17) > .93 and (y < 10 or d == "up"):
                f.px[j][i] = T("rust", -1 if k < 0 else 0)
                continue
            f.px[j][i] = (m, f.pal.clamp(m, t[1] + k))
    if wall:
        _pour(f, side, pos, d)


def _pour(f, side, pos, d):
    """Concrete wall marks, by place in the tile so every shape lines up."""
    for j in range(f.h):
        for i in range(f.w):
            x, y, z = pos(i, j)
            a = x if d in ("north", "south") else z
            if not side:
                continue
            if y > 8:
                if (a % 16, y) in ((8, 16), (8, 30)):
                    f.step(i, j, -3)                                # form-tie hole
                elif (a % 16, y) == (8, 15) or (a % 16, y) == (8, 29):
                    f.step(i, j, -1)                                # its weep
                elif y == 23:
                    f.step(i, j, -1 if noise(a, 1, 4, 61) < .75 else 0)     # lift joint
                elif y == 22 and noise(a, 2, 4, 62) > .5:
                    f.step(i, j, 1)
            if y > 28 and hash_(a, 64) % 7 == 0 and y > 40 - hash_(a, 65) % 10:
                f.step(i, j, -1)                                    # drip under the top edge
            if y < 8 and noise(a, y * 2, 4, 66) > .35 + y * .06:
                f.step(i, j, -1)                                    # damp at the base
