"""Surfaces, marks and the wear pass for the arms. Large quiet areas; a few
true-size fittings; light from above painted into the ramp steps."""
from kit.paint import Paint, emit, hash_, rect
from kit.model import DIRS, SIDES
from palette import BASE

NOTHING = Paint(lambda f: None)
CODE = {1: "chalk", 2: "teal", 3: "plum", 4: "ember4"}


def T(m, d=0):
    return (m, max(0, BASE[m] + d))


def flat(m, d=0):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, T(m, d)))


def grain(m, d=0, size=7, amount=11):
    """Paint or casting: flat, with wide soft patches one tone away."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T(m, d))
        for y in range(f.h):
            for x in range(f.w):
                if hash_(x // size, y // max(2, size - 2), f.w * 31 + f.h, 3) % amount == 0:
                    f.step(x, y, -1)
    return Paint(fn)


def rivets(pitch=7):
    def fn(f):
        if f.h < 7 or f.w < 6 or f.h > 2.5 * f.w:
            return
        for x in range(2, f.w - 1, pitch):
            f.step(x, 1, 1), f.step(x, f.h - 2, 1)
    return Paint(fn)


def px(x, y, m, d=0, w=1, h=1):
    return Paint(lambda f: f.rect(x if x >= 0 else f.w + x, y if y >= 0 else f.h + y, w, h, T(m, d)))


def rows(m, tones, d=0):
    return Paint(lambda f: [f.rect(0, y, f.w, 1, T(m, d + tones[y % len(tones)])) for y in range(f.h)])


def cols(m, tones, d=0):
    return Paint(lambda f: [f.rect(x, 0, 1, f.h, T(m, d + tones[x % len(tones)])) for x in range(f.w)])


def sub(x, y, w, h, paint):
    from kit.paint import Face

    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
        g = Face(w, h, pal=f.pal)
        paint(g)
        for j in range(h):
            for i in range(w):
                if g.px[j][i]:
                    f.set(X + i, Y + j, g.px[j][i])
    return Paint(fn)


def louvre(x, y, w, h, m="charcoal"):
    return sub(x, y, w, h, rows(m, (-2, 1)))


def pin(cx, cy, r=2, m="steel"):
    """A pivot pin seen end on: dark ring of grease, bright boss."""
    def fn(f):
        X, Y = cx if cx >= 0 else f.w + cx, cy if cy >= 0 else f.h + cy
        for y in range(Y - r - 1, Y + r + 1):
            for x in range(X - r - 1, X + r + 1):
                q = ((x + .5 - X) ** 2 + (y + .5 - Y) ** 2) ** .5
                if q <= r:
                    f.set(x, y, T(m, 1 if y < Y else -1))
                elif q <= r + 1.05:
                    f.step(x, y, -2)
    return Paint(fn)


def pad():
    """Foundation seen from above: concrete, grout line, an oil stain."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T("concrete"))
        for y in range(f.h):
            for x in range(f.w):
                h = hash_(x // 5, y // 4, 9) % 7
                if h < 2:
                    f.step(x, y, -1 if h else 1)
                d = ((x - f.w * .62) ** 2 + (y - f.h * .55) ** 2) ** .5
                if d < 11.5 and hash_(x // 2, y // 2, 4) % 3:
                    f.step(x, y, -1)
    return Paint(fn)


def studs(m="steel", inset=2):
    def fn(f):
        for x in (inset, f.w - inset - 1):
            for y in (inset, f.h - inset - 1):
                f.set(x, y, T(m, 1)), f.step(x + 1, y, -2), f.step(x, y + 1, -2)
    return Paint(fn)


def ringteeth():
    return Paint(lambda f: [f.rect(x, 0, 1, f.h, T("steel", -2 + (x % 2))) for x in range(f.w)])


def tag(n, long=False, x=None):
    """The type plate: dark enamel, one bar a tier, in the mod's tier code.
    The long arm's single bar runs the plate's full width."""
    m = CODE[n]

    def fn(f):
        w = 11 if long else 3 * n + 1
        X, Y = (f.w - w) // 2 if x is None else x if x >= 0 else f.w + x, max(0, (f.h - 6) // 2)
        f.rect(X, Y, w, min(6, f.h), T("ink"))
        if long:
            f.rect(X + 1, Y + 2, w - 2, 2, T(m))
        else:
            for i in range(n):
                f.rect(X + 1 + 3 * i, Y + 1, 2, 4, T(m))
    return Paint(fn)


def bright(split=None, vertical=False):
    """Polished rod: one light line, one dark."""
    def fn(f):
        n = f.h if vertical else f.w
        for k in range(n):
            t = T("steel", 2 if k == 0 else 0 if k < n - 1 or n == 2 else -1)
            f.rect(0 if vertical else k, k if vertical else 0, f.w if vertical else 1, 1 if vertical else f.h, t)
    return Paint(fn)


def pad_face():
    """Rubber gripping pad on a steel jaw."""
    return Paint(lambda f: [f.rect(0, 0, f.w, f.h, T("steel", -1)), f.rect(0, f.h - 5, f.w, 5, T("rubber")), f.rect(0, f.h - 1, f.w, 1, T("steel", 1))])


def jaw():
    def fn(f):
        f.rect(0, 0, f.w, f.h, T("steel", -1))
        f.rect(0, 0, f.w, 1, T("steel", 1))
        f.rect(0, f.h - 2, f.w, 2, T("steel", 2))
    return Paint(fn)


def lattice(m="orange", d=0, bay=8):
    """Open latticed girder side: chords and a single diagonal per bay."""
    def fn(f):
        for x in range(f.w):
            k = x % (2 * bay)
            y = 1 + (k if k < bay else 2 * bay - k) * (f.h - 3) / bay
            for j in range(f.h):
                chord = j < 2 or j >= f.h - 2
                f.set(x, j, T(m, d + (1 if j == 0 else 0)) if chord else T(m, d - 1) if abs(j - y) < 1.4 else None)
    return Paint(fn)


def lit(x, y, m, w=1, h=1, d=0):
    return Paint(lambda f: [f.set((x if x >= 0 else f.w + x) + i, (y if y >= 0 else f.h + y) + j, (*T(m, d), 1)) for i in range(w) for j in range(h)])


# ---- the wear pass -------------------------------------------------------------
EARLY, MIDDLE, LATE = 0, 1, 2
PAINTS = {"orange"}


def era(name):
    return LATE if "stack" in name else MIDDLE if "fast" in name or "bulk" in name else EARLY


def finish(f, d, pos, model, box):
    e = era(model.name)
    side = d in SIDES
    n = f.w * f.h
    if n < 12 or box.glow:
        return
    for j in range(f.h):
        for i in range(f.w):
            t = f.get(i, j)
            if not t or len(t) > 2:
                continue
            x, y, z = pos(i, j)
            m = t[0]
            if d == "up" and m in ("orange", "charcoal", "cast"):
                f.step(i, j, 1)                                         # faces that see the sky are paler
            if side and f.h >= 7:
                if j == 0:
                    f.step(i, j, 1)
                if j >= f.h - 2:
                    f.step(i, j, -1)                                    # darker toward the foot
            edge = i == 0 or i == f.w - 1 or j == 0 or (d == "up" and j == f.h - 1)
            c = hash_(x // 2, y // 2, z // 2, 5)
            if m in PAINTS and edge and e != LATE and min(f.w, f.h) > 2:
                k = c % (17 if e == EARLY else 26)
                if k == 0:
                    f.set(i, j, T("steel", -1))                         # chipped to metal
                elif k == 1:
                    f.set(i, j, T("primer"))
            elif m in PAINTS and e == EARLY and side and f.h >= 7 and hash_(x, z, 8) % 13 == 0 and j < 2 + hash_(x, z, 2) % 5:
                f.step(i, j, -1)                                        # grime runs from the top edge
            if m == "concrete" and side:
                f.step(i, j, -1)
