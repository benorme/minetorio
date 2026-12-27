"""Surfaces for the clean end of Heavy Plant, 32 px to a tile (a texel is 6 cm).

Large quiet sheets, thin panel joints, small true-size fittings. Shade is
painted by `finish`: an occlusion pass over the model's own solid boxes, a light
top edge, a darker foot. The only wear is dust at the ground line."""
import math
from kit.model import DIRS, SIDES
from kit.paint import Face, Paint, at, diagonal, emit, hash_, solid
from palette import BASE

NIL = Paint(lambda f: None)


def T(m, d=0):
    return (m, max(0, BASE[m] + d))


def flat(m, d=0):
    return solid(*T(m, d))


def px(x, y, m, d=0, w=1, h=1):
    return Paint(lambda f: f.rect(x if x >= 0 else f.w + x, y if y >= 0 else f.h + y, w, h, T(m, d)))


def lit(x, y, m, d=0, w=1, h=1):
    return emit(px(x, y, m, d, w, h))


# ---- sheets ---------------------------------------------------------------------
def lines(m, xs=(), ys=(), d=-1):
    """Panel joints at given places; negative counts from the far edge."""
    def fn(f):
        for x in xs:
            f.rect(x if x >= 0 else f.w + x, 0, 1, f.h, T(m, d))
        for y in ys:
            f.rect(0, y if y >= 0 else f.h + y, f.w, 1, T(m, d))
    return Paint(fn)


def panels(m, pw=24, ph=0, d=0, joint=-1, fix=False):
    """Moulded or folded sheet: joints that divide the face evenly, about pw by ph."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T(m, d))
        nx = max(1, round(f.w / pw)) if pw else 1
        ny = max(1, round(f.h / ph)) if ph else 1
        X, Y = [i * f.w // nx for i in range(nx + 1)], [i * f.h // ny for i in range(ny + 1)]
        for x in X[1:-1]:
            f.rect(x, 0, 1, f.h, T(m, d + joint))
        for y in Y[1:-1]:
            f.rect(0, y, f.w, 1, T(m, d + joint))
        if fix:
            for x0, x1 in zip(X, X[1:]):
                for y0, y1 in zip(Y, Y[1:]):
                    if x1 - x0 > 9 and y1 - y0 > 9:
                        for x in (x0 + 2, x1 - 2):
                            for y in (y0 + 2, y1 - 2):
                                f.set(x, y, T(m, d - 1))
    return Paint(fn)


def brushed(m="stainless", d=0, along=False, seed=0):
    """Brushed sheet: broad soft bands, one tone either way."""
    def fn(f):
        for k in range(f.w if not along else f.h):
            s = math.sin(k * .37 + seed) + .6 * math.sin(k * .13 + 2 + seed)
            t = T(m, d + (1 if s > .95 else -1 if s < -1.05 else 0))
            f.rect(*((k, 0, 1, f.h) if not along else (0, k, f.w, 1)), t)
    return Paint(fn)


def turned(m, d=0, hoops=0):
    """A round body unrolled over stepped facets: hoop joints only."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T(m, d))
        if hoops:
            for y in range(hoops, f.h - 2, hoops):
                f.rect(0, y, f.w, 1, T(m, d - 1))
    return Paint(fn)


def poured(d=0):
    """Fresh concrete: big faint clouds, nothing repeating."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                s = math.sin(x * .11 + f.h) + math.sin(y * .17 + x * .05) + math.sin((x - y) * .07 + 2)
                g = 0 if hash_(x, y, 4) % 29 else -1
                f.set(x, y, T("concrete", d + g + (1 if s > 1.7 else -1 if s < -1.8 else 0)))
    return Paint(fn)


def rows(m, tones, d=0):
    return Paint(lambda f: [f.rect(0, y, f.w, 1, T(m, d + tones[y % len(tones)])) for y in range(f.h)])


def cols(m, tones, d=0):
    return Paint(lambda f: [f.rect(x, 0, 1, f.h, T(m, d + tones[x % len(tones)])) for x in range(f.w)])


def louvre(m, d=0):
    """A framed grille: slats every third row."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T(m, d))
        for y in range(1, f.h - 1):
            f.rect(1, y, f.w - 2, 1, T(m, d + (-3, -2, 1)[(y - 1) % 3]))
    return Paint(fn)


def mesh(m="graphite", d=0):
    """Fine perforated plate or grating."""
    return Paint(lambda f: [f.set(x, y, T(m, d - (x % 2 and y % 2))) for y in range(f.h) for x in range(f.w)])


def framed(m, d, inner, w=1):
    return Paint(lambda f: (f.rect(0, 0, f.w, f.h, T(m, d)), _lay(f, inner, w, w, f.w - 2 * w, f.h - 2 * w)))


def _lay(f, paint, x, y, w, h):
    if w <= 0 or h <= 0:
        return
    for j, row in enumerate(paint(Face(w, h, pal=f.pal)).px):
        for i, t in enumerate(row):
            if t:
                f.set(x + i, y + j, t)


def hatch(m, d=0, handle=True):
    """An access panel let into a sheet: joint all round, two latches."""
    def fn(f):
        for x in range(f.w):
            f.set(x, 0, T(m, d - 2)), f.set(x, f.h - 1, T(m, d - 1))
        for y in range(f.h):
            f.set(0, y, T(m, d - 1)), f.set(f.w - 1, y, T(m, d - 1))
        if handle:
            f.rect(f.w - 4, f.h // 2 - 1, 1, 3, T(m, d - 3))
    return Paint(fn)


# ---- fittings ---------------------------------------------------------------------
def door(m="white", d=0, window=True, lamp="go"):
    """Personnel door, drawn in a 16 by 35 frame: leaf 14 by 32, vision panel, lever, lamp above."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T("stainless", -1))
        f.rect(1, 3, f.w - 2, f.h - 3, T(m, d - 2))
        f.rect(2, 4, f.w - 4, f.h - 4, T(m, d))
        if window:
            f.rect(4, 7, 5, 11, T("stainless", -2))
            for y in range(8, 17):
                for x in range(5, 8):
                    f.set(x, y, ("room", 3 + ((x + y) % 7 == 0), 1))
        f.rect(f.w - 5, 19, 2, 1, T("stainless", -3)), f.set(f.w - 5, 20, T("stainless", -3))
        f.rect(2, f.h - 5, f.w - 4, 4, T("stainless", 0))
        if lamp:
            f.rect(f.w // 2 - 1, 1, 2, 1, (*T(lamp), 1))
    return Paint(fn)


def readout(seed=0):
    """A real screen: dark, a trace and a few lines of text."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("screen", 0, 1))
        for x in range(1, f.w - 1):
            y = int(f.h * (.45 + .28 * math.sin(x * .9 + seed)))
            f.set(x, min(f.h - 1, max(0, y)), ("screen", 2 if x % 3 else 1, 1))
        if f.h > 6:
            for x in range(1, f.w - 1):
                if hash_(x, seed) % 3:
                    f.set(x, f.h - 2, ("screen", 1, 1))
    return Paint(fn)


def cabinet(m="graphite", d=1, screen=True, seed=0):
    """An instrument rack front."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T(m, d))
        y = 1
        k = seed
        if screen and f.h > 12 and f.w > 4:
            _lay(f, readout(seed), 1, 2, f.w - 2, min(7, f.h // 3))
            y = 3 + min(7, f.h // 3)
        while y < f.h - 3:
            f.rect(1, y + 3, f.w - 2, 1, T(m, d - 2))
            if hash_(k, 7) % 3:
                f.set(1 + hash_(k, 3) % max(1, f.w - 2), y + 1, (("go", 0, 1), ("led", 0, 1), ("go", 0, 1), ("amber", 0, 1))[hash_(k, 9) % 4])
            y, k = y + 4, k + 1
    return Paint(fn)


def bars(n, x=3, y=4, m="stencil", d=0):
    """Tier: a count of stencilled bars, 3 by 9."""
    def fn(f):
        X = x if x >= 0 else f.w + x - (5 * n - 2)
        Y = y if y >= 0 else f.h + y - 9
        for i in range(n):
            f.rect(X + i * 5, Y, 3, 9, T(m, d))
    return Paint(fn)


def hazard(x, y, w, h):
    return at(x, y, w, h, diagonal(T("safety", -1), T("ink"), 3))


# ---- glass ----------------------------------------------------------------------------
def pane(mull=22, trans=0, m="stainless", d=-1, edge=1):
    """Glazing on a 1 px box: frame and mullions solid, the glass in the one
    material that glass.json declares see-through, with a slanting reflection."""
    def fn(f):
        nx = max(1, round(f.w / mull))
        X = {i * f.w // nx for i in range(1, nx)}
        for y in range(f.h):
            for x in range(f.w):
                on = x < edge or y < edge or x >= f.w - edge or y >= f.h - edge or x in X or (trans and y == trans)
                f.set(x, y, T(m, d) if on else T("pane", 1 if (x + y) % 40 < 5 or (x + y) % 40 == 8 else 0))
    return Paint(fn)


# ---- cut-out drawings --------------------------------------------------------------------
def railing(m="safety", d=-1, post=12):
    """Handrail, 17 high: top rail, knee rail, toe board, posts."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                on = y == 0 or y == f.h // 2 or y >= f.h - 2 or x % post == 0 or x == f.w - 1
                f.set(x, y, T(m, d) if on else None)
    return Paint(fn)


def ladder(m="safety", d=-1):
    return Paint(lambda f: [f.set(x, y, T(m, d) if x in (0, f.w - 1) or y % 5 == 2 else None) for y in range(f.h) for x in range(f.w)])


def rotor(m="graphite", d=1, blades=5):
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                r, a = math.hypot(x - c, y - c), math.atan2(y - c, x - c)
                on = r <= f.w * .13 or (r <= f.w / 2 and (a / math.tau * blades + r * .02) % 1 < .55)
                f.set(x, y, T(m, d if r > f.w * .13 else d + 2) if on else None)
    return Paint(fn)


def ring(r1, r0, paint, rim=None):
    """Any paint, cut to an annulus about the face's centre."""
    def fn(f):
        paint(f)
        cx, cy = f.w / 2, f.h / 2
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - cx, y + .5 - cy)
                if r > r1 or r < r0:
                    f.set(x, y, None)
                elif rim and r > r1 - 1:
                    f.set(x, y, rim)
    return Paint(fn)


def radial(m, d=0, n=12, seam=-1, hoops=()):
    """Sheet divided by joints that run out from the centre."""
    def fn(f):
        cx, cy = f.w / 2, f.h / 2
        f.rect(0, 0, f.w, f.h, T(m, d))
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - cx, y + .5 - cy
                r = math.hypot(dx, dy)
                a = (math.atan2(dy, dx) / math.tau * n) % 1
                if min(a, 1 - a) * math.tau / n * r < .5 or any(abs(r - h) < .5 for h in hoops):
                    f.set(x, y, T(m, d + seam))
    return Paint(fn)


# ---- light and shade ---------------------------------------------------------------------
_V, _P = {}, {}


def _vox(model, box):
    if _P.get("model") is not model:
        _P.clear(), _V.clear()
        _P["model"] = model
        for p in model.parts:
            for q in p.boxes:
                _P[id(q)] = p
    part = _P[id(box)]
    key = (id(part), box.rot)
    if key not in _V:
        _V[key] = model._voxels(part, box.rot)
    return _V[key]


def _rays(d):
    """Directions over a face's outer side, weighted to the sky."""
    n, ua, _, va, _ = DIRS[d]
    out = []
    for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7), (2, 0), (-2, 0), (0, 2), (0, -2)):
        v = [n[0], n[1], n[2]]
        v[ua] += a
        v[va] += b
        l = math.sqrt(sum(c * c for c in v))
        v = tuple(c / l for c in v)
        w = 1.0 / l * (1 + .9 * max(0, v[1]))
        out.append((v, w))
    return out


RAYS = {d: _rays(d) for d in DIRS}
STEPS = (1.5, 3, 5, 8, 12, 17)


def finish(f, d, pos, model, box):
    vox = _vox(model, box)
    side = d in SIDES
    raw = getattr(box, "raw", False)
    if not raw and f.w * f.h > 3 and box.solid:
        rays, total = RAYS[d], sum(w for _, w in RAYS[d])
        steps = STEPS[3:] if getattr(box, "soft", False) else STEPS     # facets of a round body do not shade each other
        q = 2 if f.w * f.h > 60 else 1
        for j0 in range(0, f.h, q):
            for i0 in range(0, f.w, q):
                p = pos(i0, j0)
                c = [p[k] + .5 + DIRS[d][0][k] * .6 for k in range(3)]
                hid = 0
                for v, w in rays:
                    for s in steps:
                        if (math.floor(c[0] + v[0] * s), math.floor(c[1] + v[1] * s), math.floor(c[2] + v[2] * s)) in vox:
                            hid += w * (1 - s / 24)
                            break
                o = hid / total
                k = 0 if o < .45 else -1 if o < .72 else -2        # light: the presenter adds its own smooth shade
                if k:
                    for j in range(j0, min(f.h, j0 + q)):
                        for i in range(i0, min(f.w, i0 + q)):
                            f.step(i, j, k)
    if side and f.h >= 5 and not raw:
        n = DIRS[d][0]
        for i in range(f.w):
            x, y, z = pos(i, 0)
            if (x, y + 1, z) not in vox and (x + n[0], y + 1, z + n[2]) not in vox:
                f.step(i, 0, 1)
    if side and not box.rot and not raw:
        for j in range(f.h):
            for i in range(f.w):
                x, y, z = pos(i, j)
                if y < 3 and hash_(x // 2, z // 2, 5) % 3 == 0:
                    f.step(i, j, -1)
