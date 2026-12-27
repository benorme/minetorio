"""Surfaces and marks. Tones may be fractions here: `finish.py` adds the light,
the grain and the dirt afterwards and rounds once at the end. T(m, d) is a
material `d` tones from its clean flat tone."""
import math
from kit.paint import Paint, at, emit, glyph, hash_, hole, pos, rect      # noqa: F401
from palette import B

SHORT = {"stencil": 1, "ink": 0, "safety": 2, "valve": 1, "window": 0}
NOTHING = Paint(lambda f: None)


def T(m, d=0):
    return (m, max(0, SHORT.get(m, B) + d))


def flat(m, d=0):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, T(m, d)))


def _x(v, size, full):
    return pos(v, size, full)


def px(x, y, m, d=0, w=1, h=1):
    return Paint(lambda f: f.rect(_x(x, w, f.w), _x(y, h, f.h), w, h, T(m, d)))


def tone(x, y, w, h, d):
    """Shift an area, whatever is under it."""
    def fn(f):
        X, Y = _x(x, w, f.w), _x(y, h, f.h)
        for j in range(max(0, Y), min(f.h, Y + h)):
            for i in range(max(0, X), min(f.w, X + w)):
                f.step(i, j, d)
    return Paint(fn)


# ---- fabrication ---------------------------------------------------------------
def seam(xs=(), ys=(), d=-1.7):
    """Panel joints: a dark line, and the next plate's edge catching light."""
    def fn(f):
        for x in xs:
            x = x if x >= 0 else f.w + x
            for y in range(f.h):
                f.step(x, y, d), f.step(x + 1, y, .7)
        for y in ys:
            y = y if y >= 0 else f.h + y
            for x in range(f.w):
                f.step(x, y, d), f.step(x, y + 1, .7)
    return Paint(fn)


def weld(xs=(), ys=()):
    """A ground weld: a faint broken line."""
    def fn(f):
        for x in xs:
            for y in range(f.h):
                f.step(x, y, -.8 if hash_(x, y // 3) % 4 else .4)
        for y in ys:
            for x in range(f.w):
                f.step(x, y, -.8 if hash_(y, x // 3) % 4 else .4)
    return Paint(fn)


def boltrow(x, y, n, dx, dy, d=1.6):
    """Bolt heads: one light texel with its shadow under it."""
    def fn(f):
        for k in range(n):
            X = (x if x >= 0 else f.w + x) + k * dx
            Y = (y if y >= 0 else f.h + y) + k * dy
            f.step(X, Y, d), f.step(X, Y + 1, -1)
    return Paint(fn)


def boltline(y, every=6, x0=2, d=1.6):
    """Bolts right along a flange, whatever its length."""
    def fn(f):
        Y = y if y >= 0 else f.h + y
        for x in range(x0, f.w - 1, every):
            f.step(x, Y, d), f.step(x, Y + 1, -.8)
    return Paint(fn)


def panel(x, y, w, h, d=0, handle=None, hinges=True, m=None):
    """An access door or cover: a shadow gap all round, lit lower lip, hinges, a latch."""
    def fn(f):
        X, Y = _x(x, w, f.w), _x(y, h, f.h)
        for i in range(w):
            f.step(X + i, Y, -2), f.step(X + i, Y + h - 1, -1.4), f.step(X + i, Y + h, .7), f.step(X + i, Y + 1, .5)
        for j in range(1, h - 1):
            f.step(X, Y + j, -1.6), f.step(X + w - 1, Y + j, -1.6), f.step(X + 1, Y + j, .3)
            if d:
                for i in range(1, w - 1):
                    f.step(X + i, Y + j, d)
        if hinges and h >= 9:
            for j in (Y + 3, Y + h - 5):
                f.rect(X, j, 1, 2, T("steel", -1))
        if handle:
            hx = X + (w - 3 if handle == "r" else 2)
            f.rect(hx, Y + h // 2 - 1, 1, 3, T("steel", 1)), f.step(hx + 1, Y + h // 2, -1.5)
    return Paint(fn)


def louvre(x, y, w, h, pitch=3):
    """Pressed slats: a dark slot, a blade in half light, its lip."""
    def fn(f):
        X, Y = _x(x, w, f.w), _x(y, h, f.h)
        for j in range(h):
            for i in range(w):
                f.step(X + i, Y + j, (-2.6, -.4, .8)[j % pitch] if pitch == 3 else (-2.2, .4)[j % 2])
    return Paint(fn)


def stiff(xs, w=2):
    """Welded stiffener bars standing off a plate: lit edge, face, shadow beside."""
    def fn(f):
        for x in xs:
            for y in range(f.h):
                f.step(x, y, 1.1)
                for i in range(1, w):
                    f.step(x + i, y, .3)
                f.step(x + w, y, -1.8), f.step(x - 1, y, -.6)
    return Paint(fn)


def recess(x, y, w, h, d=-1.6):
    """A pocket in a casting or between flanges: shade under its top edge, light on its sill."""
    def fn(f):
        X, Y = _x(x, w, f.w), _x(y, h, f.h)
        for j in range(h):
            for i in range(w):
                k = d - max(0, 1.6 - .5 * j) - (.7 if i < 1 or i >= w - 1 else 0)
                f.step(X + i, Y + j, k + (.9 if j == h - 1 else 0))
        for i in range(w):
            f.step(X + i, Y + h, 1)
    return Paint(fn)


def ibeam(m="charcoal", d=0, vertical=False, every=0):
    """Rolled section from the side: two flanges and a web in shade, web stiffeners if asked."""
    def fn(f):
        n, L = (f.w, f.h) if vertical else (f.h, f.w)
        for k in range(n):
            t = .9 if k == 0 else -.3 if k == n - 1 else -2.1 if k == 1 else -1.4
            if n < 4:
                t = (.8, -1, -.4)[min(k, 2)]
            for s in range(L):
                q = t if not every or s % every != every // 2 or k in (0, n - 1) else -.4
                f.set(k if vertical else s, s if vertical else k, T(m, d + q))
    return Paint(fn)


def corr(m, d=0, vertical=True, period=4):
    """Profiled sheet."""
    w = {4: (.8, .3, -1.3, -.6), 3: (.7, -.2, -1.3), 6: (.7, .5, .3, -1.4, -1, -.3)}[period]

    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, d + w[(x if vertical else y) % period]))
    return Paint(fn)


def fins(m, d=0, vertical=True, period=3):
    w = {2: (.6, -2.2), 3: (.8, -.6, -2.6), 4: (.9, 0, -2.4, -2.8)}[period]
    return Paint(lambda f: [f.set(x, y, T(m, d + w[(x if vertical else y) % period])) for y in range(f.h) for x in range(f.w)] and None)


# ---- materials -------------------------------------------------------------------
def brushed(m="stainless", d=0, along=False):
    """Satin sheet: long soft bands, one broad glint."""
    def fn(f):
        n = f.h if along else f.w
        for k in range(n):
            q = .8 * math.sin(k * .33 + 1) + .5 * math.sin(k * .91) + (hash_(k, 5) % 3 - 1) * .25
            for s in range(f.w if along else f.h):
                f.set(s if along else k, k if along else s, T(m, d + q))
    return Paint(fn)


def rubbed(m="steel", d=0, vertical=False):
    """Bare metal polished by what slides over it."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = (x, y) if vertical else (y, x)
                f.set(x, y, T(m, d + (hash_(a, 3, f.w) % 5 - 2) * .35 + (hash_(a, b // 7, 9) % 3 - 1) * .3))
    return Paint(fn)


def spangle(d=0):
    """Weathered galvanising: dull, with a faint mottle."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("galv", d + (hash_(x // 2, y // 3, 4) % 4 - 1.5) * .4))
    return Paint(fn)


def stone(d=0, bh=7, seed=0):
    """Coursed rubble, dressed on the face: uneven lengths, thin joints, each block its own tone."""
    def fn(f):
        for y in range(f.h):
            yy = f.h - 1 - y
            row = yy // bh
            x0 = -(hash_(row, seed, 1) % 8)
            k = 0
            while x0 < f.w:
                w = 7 + hash_(row, k, seed, 2) % 12
                t = d + (hash_(row, k, seed, 3) % 5 - 2) * .55
                for x in range(max(0, x0), min(f.w, x0 + w)):
                    e = yy % bh
                    q = t + (hash_(x // 2, y // 2, 8) % 3 - 1) * .4
                    if e == 0 or x == x0:
                        q = d - 1.7 - (hash_(x // 3, row, 4) % 3) * .4
                    elif e == bh - 1:
                        q += .5
                    elif e == 1:
                        q -= .5
                    f.set(x, y, T("stone", q))
                x0 += w
                k += 1
    return Paint(fn)


def brick(d=0, seed=0):
    """Real bricks: 4 by 1 texels with the bed joint every other course only hinted.
    At six centimetres a texel the joints are thinner than a texel, so the wall is
    tone from brick to brick, not a drawn grid."""
    def fn(f):
        for y in range(f.h):
            row = f.h - 1 - y
            for x in range(f.w):
                b = (x + (2 if row // 2 % 2 else 0)) // 4
                q = (hash_(b, row // 2, seed, 6) % 7 - 3) * .33
                q += -.55 if row % 2 == 0 else .15
                f.set(x, y, T("brick", d + q))
    return Paint(fn)


def timber(d=0):
    def fn(f):
        for x in range(f.w):
            for y in range(f.h):
                f.set(x, y, T("timber", d + (hash_(x, y // 11, 2) % 5 - 2) * .5))
    return Paint(fn)


def porcelain():
    """Sheds of a brown insulator."""
    return Paint(lambda f: [f.set(x, y, T("porcelain", (1.4, -.4, -2)[y % 3] + (1 if x == f.w // 3 else 0))) for y in range(f.h) for x in range(f.w)] and None)


def pane(d=0, sky=True):
    """Dark window glass: sky in the upper part, a soft diagonal."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = d + (1.6 * (1 - y / max(1, f.h)) if sky else 0)
                if 0 <= (x + y) % 23 < 6:
                    q += .8
                f.set(x, y, T("glass", q))
    return Paint(fn)


def chequer(m="charcoal", d=0):
    """Chequer plate, barely there."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, d + (.9 if (x + 2 * y) % 5 == 0 and (x + y) % 2 else 0)))
    return Paint(fn)


def grating(m="galv", d=-1):
    """Bearing-bar grating from above: bars one way, dark between."""
    return Paint(lambda f: [f.set(x, y, T(m, d + (.4 if x % 2 else -2) + (.5 if y % 6 == 0 else 0))) for y in range(f.h) for x in range(f.w)] and None)


def slab(seed=0, stains=()):
    """Cast-in-place floor. `stains` are (x, y, radius, strength) of oil."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = 0
                for a, b, r, s in stains:
                    k = math.hypot(x - a, (y - b)) / r + (hash_(x // 3, y // 3, seed) % 5 - 2) * .07
                    if k < 1:
                        q -= s * (1 - k) ** .6
                f.set(x, y, T("concrete", -.7 + q))
    return Paint(fn)


# ---- marks --------------------------------------------------------------------------
FONT = {"0": "#### ## ## ####", "1": " # ##  #  # ###", "2": "##   # # #  ###", "3": "##   # #   ### ", "4": "# ## ####  #  #",
        "5": "####  ##   ### ", "6": " ###  #### ####", "7": "###  #  # #  # ", "8": "#### ##### ####", "9": "#### ####  ### ",
        "A": " # # ##### ## #", "B": "## # ### # ### ", "C": " ###  #  #   ##", "D": "## # ## ## ### ", "E": "####  ## #  ###",
        "F": "####  ## #  #  ", "K": "# ## ### # ## #", "M": "# ##### ## ## #", "P": "## # ### #  #  ", "R": "## # ### # ## #", "S": " ###   #   ### ",
        "T": "### #  #  #  # ", "V": "# ## ## ## # # ", "-": "      ###      ", "L": "#  #  #  #  ###", "H": "# ## ##### ## #", " ": " " * 15}


def text(s, x, y, m="stencil", d=0):
    """Stencil lettering, 3 by 5 to a character."""
    def fn(f):
        X = x if x is not None else (f.w - 4 * len(s) + 1) // 2
        X = X if X >= 0 else f.w + X - 4 * len(s) + 2
        Y = y if y >= 0 else f.h + y
        for k, c in enumerate(s):
            for i, ch in enumerate(FONT[c]):
                if ch != " ":
                    f.set(X + k * 4 + i % 3, Y + i // 3, T(m, d + (-1 if hash_(k, i, 3) % 5 == 0 else 0)))
    return Paint(fn)


def bars(n, x=3, y=3, w=3, h=10, m="stencil"):
    """Tier: a count of stencilled bars."""
    def fn(f):
        W = n * (w + 2) - 2
        X, Y = _x(x, W, f.w), _x(y, h, f.h)
        for i in range(n):
            for b in range(h):
                for a in range(w):
                    if hash_(i, a, b, 5) % 53:
                        f.set(X + i * (w + 2) + a, Y + b, T(m, -1 if hash_(i, a, b) % 9 == 0 else 0))
    return Paint(fn)


def hazard(x, y, w, h, s=4):
    def fn(f):
        for j in range(h):
            for i in range(w):
                f.set(i, j, T("safety", -(hash_(i, j) % 7 == 0)) if (i + j) // s % 2 else T("ink", 1 if hash_(i, j, 2) % 5 == 0 else 0))
    return at(x, y, w, h, Paint(fn))


def plate(x, y, w=6, h=4, m="alu", d=0):
    """A maker's plate: engraved lines too small to read."""
    def fn(f):
        X, Y = _x(x, w, f.w), _x(y, h, f.h)
        f.rect(X, Y, w, h, T(m, d))
        for j in range(1, h - 1, 2):
            f.rect(X + 1, Y + j, w - 2, 1, T(m, d - 1.8))
        for i in range(w):
            f.step(X + i, Y + h, -1.2)
    return Paint(fn)


def warning(x, y):
    return glyph(["  #  ", " ### ", " ### ", "#####"], "safety", 2, x, y)


def gauge(x, y, d=5):
    def fn(f):
        X, Y, r = _x(x, d, f.w), _x(y, d, f.h), d / 2
        for j in range(d):
            for i in range(d):
                q = math.hypot(i + .5 - r, j + .5 - r)
                if q <= r:
                    f.set(X + i, Y + j, T("steel", -1.5) if q > r - 1 else T("stencil", 1))
        f.set(X + d // 2, Y + d // 2, T("ink")), f.set(X + d // 2 + 1, Y + d // 2 - 1, T("ink"))
    return Paint(fn)


def lamp(x, y, m, t=0, w=1, h=1):
    return emit(rect(x, y, w, h, m, t))


# ---- cut-out drawings on thin boxes ---------------------------------------------------
def ladder(m="galv", d=0, pitch=5):
    return Paint(lambda f: [f.set(x, y, T(m, d + (.5 if x == 0 else -.6)) if x in (0, f.w - 1) else T(m, d - .5) if y % pitch == 2 else None)
                            for y in range(f.h) for x in range(f.w)] and None)


def railing(m="galv", d=0, post=16, toe=True, mesh=False):
    """Handrail: top rail, knee rail, posts, toe board."""
    def fn(f):
        n = max(1, round((f.w - 1) / post))
        xs = {round(k * (f.w - 1) / n) for k in range(n + 1)}
        for y in range(f.h):
            for x in range(f.w):
                q = None
                if y == 0:
                    q = .8
                elif x in xs:
                    q = -.2
                elif y == f.h // 2 - 1:
                    q = 0
                elif toe and y >= f.h - 2:
                    q = -.6
                elif mesh and (x + y) % 3 == 0:
                    q = -1.4
                f.set(x, y, None if q is None else T(m, d + q))
    return Paint(fn)


def lattice(m, d=0, panel=None, horiz=True):
    """Braced panel between two chords (the chords are the first and last two texels)."""
    def fn(f):
        ph = panel or max(6, f.w)
        for y in range(f.h):
            k, n = y % ph, y // ph
            for x in range(f.w):
                u = k * (f.w - 1) / max(1, ph - 1)
                u = u if n % 2 else f.w - 1 - u
                on = x in (0, 1, f.w - 1, f.w - 2) or horiz and k == 0 or abs(x - u) < 1.05
                f.set(x, y, T(m, d + (.6 if x in (0, f.w - 2) else -.4 if x in (1, f.w - 1) else -.8)) if on else None)
    return Paint(fn)


def mesh(m="safety", d=-1, frame=2):
    """Machine guard: a frame of angle with weldmesh in it."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = min(x, y, f.w - 1 - x, f.h - 1 - y)
                f.set(x, y, T(m, d + (.8 if y == 0 else 0)) if e < frame else T("charcoal", .6) if (x % 3 == 0 or y % 3 == 0) else None)
    return Paint(fn)


def wheel(m="cast", d=0, rim=5, hub=4, n=6, solid=False):
    """Spoked flywheel face; solid ones are dished plate."""
    def fn(f):
        c, R = (f.w - 1) / 2, f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r = math.hypot(dx, dy)
                if r > R:
                    f.set(x, y, None)
                    continue
                q = None
                if r >= R - 1.2:
                    q = 1.1
                elif r >= R - rim:
                    q = 0 if r < R - rim + 1 else .3
                elif r <= 1.6:
                    q = 2.2
                elif r <= hub:
                    q = .9 if r > hub - 1 else 0
                else:
                    a = math.atan2(dy, dx) * n / (2 * math.pi)
                    if abs(a - round(a)) * 2 * math.pi / n * r < 1.5:
                        q = -.3
                    elif solid:
                        q = -1.6
                f.set(x, y, None if q is None else T(m, d + q))
    return Paint(fn)


def rotor(m="charcoal", d=0, n=4):
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r = math.hypot(dx, dy)
                a = (math.atan2(dy, dx) / (2 * math.pi) * n + r * .03) % 1
                f.set(x, y, T(m, d + 1) if r <= 2 else T(m, d + a) if r <= f.w / 2 and a < .55 else None)
    return Paint(fn)


def disc(m, d=0, r=None, ring=None):
    """A round lid cut from a square face; `ring(q, x, y)` may shift the tone at radius q."""
    def fn(f):
        c, R = (f.w - 1) / 2, r or f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x - c, y - c)
                f.set(x, y, T(m, d + (ring(min(q, R), x - c, y - c) if ring else 0)))
    return Paint(fn)
