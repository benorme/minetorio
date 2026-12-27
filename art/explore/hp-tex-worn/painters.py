"""Surfaces and marks: how each thing is made, before the years get at it.
The years are in wear.py. What goes on which box is in skins.py.

Sizes are true: a texel is 6 cm. Rivets sit 5 or 6 apart, digits are 5 tall."""
from kit.paint import Paint, hash_
from palette import BASE, kind
from noise import N

def T(m, d=0):
    return m, max(0, BASE[m] + d)


def grain(amount=.16, size=3, seed=0, d=(-1, 1)):
    """Low-contrast clusters, a few texels each."""
    def fn(f):
        s = f.w * 7 + f.h * 13 + seed
        for y in range(f.h):
            for x in range(f.w):
                v = N(size, x + s, y + s * 3)
                if v < amount:
                    f.step(x, y, d[0])
                elif v > 1 - amount * .8:
                    f.step(x, y, d[1])
    return Paint(fn)


def flat(m, d=0):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, T(m, d)))


def sheet(m, d=0):
    """Painted steel plate."""
    return flat(m, d) + grain(.03, 7)


def casting(m="cast", d=0):
    """Sand casting: a fine, slightly lumpy skin."""
    return flat(m, d) + grain(.06, 3) + grain(.06, 7, 4)


def moulded(m, d=0):
    return flat(m, d)


def rub(m="steel", d=0, along="x"):
    """Metal polished by work: long streaks in the direction of travel."""
    def fn(f):
        s = f.w * 3 + f.h
        for y in range(f.h):
            for x in range(f.w):
                a, b = (y, x) if along == "x" else (x, y)
                v = N(3, b // 3 + s, a * 5 + s)
                f.set(x, y, T(m, d + (1 if v > .8 else -1 if v < .16 else 0)))
    return Paint(fn)


def brushed(d=0, m="stainless", along="y"):
    """Sheet stainless: broad soft bands."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a = x if along == "y" else y
                v = N(7, a * 2 + f.h, 3)
                f.set(x, y, T(m, d + (1 if v > .62 else -1 if v < .33 else 0)))
    return Paint(fn)


def galv(d=0):
    return flat("galv", d) + grain(.1, 5, 1)


def concrete(d=0, boards=0):
    """Poured concrete: broad soft mottling, small voids; `boards` shows formwork lines that far apart."""
    def fn(f):
        s = f.w + f.h * 5
        for y in range(f.h):
            for x in range(f.w):
                v = N(18, x + s, y + s) * .7 + N(5, x + s, y) * .3
                k = d + (1 if v > .7 else -1 if v < .3 else 0)
                if hash_(x, y, s, 5) % 131 == 0:
                    k -= 2
                if boards and y % boards == boards - 1:
                    k -= 1
                f.set(x, y, T("concrete", k))
    return Paint(fn)


def stonework(bw=17, bh=9, d=0):
    """Large dressed blocks with soft joints."""
    def fn(f):
        off = 5 if f.dir in ("east", "west") else 0
        for y in range(f.h):
            row, ky = (f.h - 1 - y) // bh, (f.h - 1 - y) % bh
            for x in range(f.w):
                xx = x + off + (bw // 2 if row % 2 else 0) + hash_(row, 3) % 4
                c, kx = xx // bw, xx % bw
                t = (-1, 0, 0, 1, 0)[hash_(c, row, f.w, 7) % 5]
                if ky == bh - 1 or kx == 0:
                    f.set(x, y, ("stone", 1))
                else:
                    v = N(3, x + c * 11, y + row * 7)
                    if ky == bh - 2 or kx == 1:
                        t += v > .45
                    if ky == 0 and v < .5:
                        t -= 1
                    f.set(x, y, T("stone", d + t + (v > .72) - (v < .24)))
    return Paint(fn)


def firebrick(d=0, bw=6, bh=3):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                row = y // bh
                xx = x + (bw // 2 if row % 2 else 0)
                f.set(x, y, ("firebrick", 0) if y % bh == bh - 1 or xx % bw == bw - 1 else T("firebrick", d + hash_(xx // bw, row, 5) % 3 - 1))
    return Paint(fn)


def timber(d=0):
    """Weathered pole: long vertical checks."""
    def fn(f):
        for x in range(f.w):
            for y in range(f.h):
                f.set(x, y, T("timber", d + (0, 1, -1, 0, 1, 0, -2)[hash_(x, (y + x * 7) // 13, f.w, 2) % 7]))
    return Paint(fn)


def glass(d=0):
    """Dark dirty glass with one broad reflection."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = (x + y) % 23
                f.set(x, y, T("glass", d + (1 if k < 6 else 0) + (y < 2) * -1))
    return Paint(fn)


# ---- things on a surface. Negative x or y count from the far edge. ----------------
def _p(f, x, y, w=1, h=1):
    return (f.w + x - w + 1 if x < 0 else x), (f.h + y - h + 1 if y < 0 else y)


def box(x, y, w, h, m, d=0):
    def fn(f):
        X, Y = _p(f, x, y, w, h)
        f.rect(X, Y, w, h, T(m, d))
    return Paint(fn)


def seams(xs=(), ys=(), d=-2):
    """Panel joints: a dark line, and a broken light lip beside it."""
    def fn(f):
        for x in xs:
            x = x if x >= 0 else f.w + x
            for y in range(f.h):
                f.step(x, y, d)
                if N(5, y, x) > .45:
                    f.step(x + 1, y, 1)
        for y in ys:
            y = y if y >= 0 else f.h + y
            for x in range(f.w):
                f.step(x, y, d)
                if N(5, x, y) > .45:
                    f.step(x, y + 1, 1)
    return Paint(fn)


def weld(xs=(), ys=()):
    """A weld bead: one slightly raised, uneven line."""
    def fn(f):
        for x in xs:
            for y in range(f.h):
                f.step(x, y, 1 if hash_(y // 2, x) % 3 else -1)
        for y in ys:
            for x in range(f.w):
                f.step(x, y, 1 if hash_(x // 2, y) % 3 else -1)
    return Paint(fn)


def rivets(xs=(), ys=(), pitch=5, start=2):
    """Rivet heads along lines: a light texel with its shadow beneath."""
    def fn(f):
        spots = [(x if x >= 0 else f.w + x, y) for x in xs for y in range(start, f.h - 1, pitch)]
        spots += [(x, y if y >= 0 else f.h + y) for y in ys for x in range(start, f.w - 1, pitch)]
        for x, y in spots:
            f.step(x, y, 1)
            f.step(x, y + 1, -1)
    return Paint(fn)


def ribs(every=12, start=6, w=2):
    """Welded stiffeners: lit on one side, shaded on the other."""
    def fn(f):
        for x in range(start, f.w - w, every):
            for y in range(f.h):
                f.step(x, y, 1)
                for k in range(1, w):
                    f.step(x + k, y, 0)
                f.step(x + w, y, -2)
    return Paint(fn)


def pocket(x, y, w, h, d=-1):
    """A cast pocket: the web set back between thick ribs, shaded under its top edge."""
    def fn(f):
        X, Y = _p(f, x, y, w, h)
        for j in range(h):
            for i in range(w):
                if (i in (0, w - 1)) and (j in (0, h - 1)):
                    continue
                f.step(X + i, Y + j, d - (j < 2) - (i == 0) + (j == h - 1))
        for i in range(1, w - 1):
            f.step(X + i, Y + h, 1)
    return Paint(fn)


def louvre(x, y, w, h, pitch=3):
    """Pressed louvres: open shadow, slat, lit lip."""
    def fn(f):
        X, Y = _p(f, x, y, w, h)
        for j in range(h):
            for i in range(w):
                f.step(X + i, Y + j, (-3, -1, 1, 0)[j % pitch])
        for j in range(h):
            f.step(X - 1, Y + j, -1), f.step(X + w, Y + j, 1)
    return Paint(fn)


def door(x, y, w, h, handle="right", d=0):
    """An access door: shut line, two hinges, a handle worn bright."""
    def fn(f):
        X, Y = _p(f, x, y, w, h)
        for i in range(w):
            f.step(X + i, Y, -2), f.step(X + i, Y + h - 1, -2)
        for j in range(1, h - 1):
            f.step(X, Y + j, -2), f.step(X + w - 1, Y + j, -2)
            for i in range(1, w - 1):
                f.step(X + i, Y + j, d)
        hx, kx = (X + w - 3, X + 1) if handle == "right" else (X + 2, X + w - 2)
        for j in (h // 5, h - 1 - h // 5):
            f.rect(kx, Y + j - 1, 1, 2, T("steel", -1))
        f.rect(hx, Y + h // 2 - 1, 1, 3, T("steel", 2))
    return Paint(fn)


def panel(x, y, w, h, m, d=0, bolts=5):
    """A replacement panel, bolted over the hole, in whatever paint was in the store."""
    def fn(f):
        X, Y = _p(f, x, y, w, h)
        f.rect(X, Y, w, h, T(m, d))
        for i in range(w):
            f.step(X + i, Y + h, -1), f.step(X + i, Y, 1)
        for j in range(h):
            f.step(X + w, Y + j, -1)
        for i in range(1, w - 1, bolts):
            f.set(X + i, Y + 1, T("steel", 0)), f.set(X + i, Y + h - 2, T("steel", 0))
        f.set(X + w - 2, Y + 1, T("steel", 0)), f.set(X + w - 2, Y + h - 2, T("steel", 0))
    return Paint(fn)


def touch(x, y, w, h, m, d=0, seed=0):
    """Touch-up brushed on by hand: ragged ends, slightly the wrong colour."""
    def fn(f):
        X, Y = _p(f, x, y, w, h)
        for j in range(h):
            a, b = int(N(2, j * 2, seed) * 4), int(N(2, j * 2, seed + 40) * 4)
            for i in range(a, w - b):
                if (j in (0, h - 1)) and N(2, i, j + seed) < .5:
                    continue
                t = f.get(X + i, Y + j)
                if t and kind(t[0]) == kind(m):
                    f.set(X + i, Y + j, (m, max(0, t[1] + d)))
    return Paint(fn)


def plate(x, y, w=8, h=4, m="steel"):
    """A maker's plate with illegible engraving."""
    def fn(f):
        X, Y = _p(f, x, y, w, h)
        f.rect(X, Y, w, h, T(m, 0))
        for j in range(1, h - 1):
            for i in range(1, w - 1):
                if hash_(i, j, w) % 3:
                    f.set(X + i, Y + j, T(m, -2))
        for i in range(w):
            f.step(X + i, Y + h, -1)
    return Paint(fn)


def conduit(pts, m="galv", d=-1):
    """Surface conduit along horizontal and vertical legs, with its shadow and a clip now and then."""
    def fn(f):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            for x in range(min(x0, x1), max(x0, x1) + 1):
                for y in range(min(y0, y1), max(y0, y1) + 1):
                    f.set(x, y, T(m, d + ((x + y) % 11 == 0)))
                    if y0 == y1:
                        f.step(x, y + 1, -2)
                    else:
                        f.step(x + 1, y, -2)
    return Paint(fn)


ROWS = {"0": ("###", "#.#", "#.#", "#.#", "###"), "1": (".#.", "##.", ".#.", ".#.", "###"), "2": ("###", "..#", "###", "#..", "###"),
        "3": ("###", "..#", ".##", "..#", "###"), "4": ("#.#", "#.#", "###", "..#", "..#"), "5": ("###", "#..", "###", "..#", "###"),
        "6": ("###", "#..", "###", "#.#", "###"), "7": ("###", "..#", ".#.", ".#.", ".#."), "8": ("###", "#.#", "###", "#.#", "###"),
        "9": ("###", "#.#", "###", "..#", "..#"), "-": ("...", "...", "###", "...", "...")}


def _gone(f, x, y, lost):
    return N(3, x * 2 + 5, y * 2 + f.w) < lost


def _thin(x, y, lost):
    """Paint rubbed thin rather than gone: one or two tones down."""
    v = N(5, x * 2, y * 2)
    return (v < lost * 1.5) + (v < lost * .7)


def number(text, x, y, m="stencil", d=-1, lost=.35):
    """A stencilled asset number, `lost` of it gone."""
    def fn(f):
        X, Y = _p(f, x, y, len(text) * 4 - 1, 5)
        for k, c in enumerate(text):
            for j, r in enumerate(ROWS[c]):
                for i, v in enumerate(r):
                    if v == "#" and not _gone(f, X + k * 4 + i, Y + j, lost * .22):
                        f.set(X + k * 4 + i, Y + j, T(m, d - _thin(X + k * 4 + i, Y + j, lost)))
    return Paint(fn)


def bars(n, x=4, y=4, w=4, h=9, m="stencil", d=0, lost=.2):
    """Tier: stencilled bars. The count must stay readable, so losses are small."""
    def fn(f):
        X, Y = _p(f, x, y, n * (w + 2) - 2, h)
        for k in range(n):
            for j in range(h):
                for i in range(w):
                    rim = i in (0, w - 1) or j in (0, h - 1)
                    if not (rim and lost > .1 and _gone(f, X + k * (w + 2) + i, Y + j, lost * .3)):
                        f.set(X + k * (w + 2) + i, Y + j, T(m, d - _thin(X + k * (w + 2) + i, Y + j, lost)))
    return Paint(fn)


def hazard(x, y, w, h, s=4, lost=.3, d=0):
    """Hazard stripes scuffed by what goes past them."""
    def fn(f):
        X, Y = _p(f, x, y, w, h)
        for j in range(h):
            for i in range(w):
                if not _gone(f, X + i, Y + j, lost):
                    f.set(X + i, Y + j, T("safety", d) if (i + j) // s % 2 else T("ink"))
    return Paint(fn)


def placard(x, y):
    def fn(f):
        X, Y = _p(f, x, y, 6, 6)
        f.rect(X, Y, 6, 6, T("safety", 0))
        f.rect(X + 2, Y + 1, 2, 3, T("ink")), f.rect(X + 2, Y + 5, 1, 1, T("ink"))
    return Paint(fn)


def lit(x, y, w, h, m, t=0):
    """Something that gives light."""
    def fn(f):
        X, Y = _p(f, x, y, w, h)
        f.rect(X, Y, w, h, (m, t, 1))
    return Paint(fn)


def dot(x, y, m, d=0, w=1, h=1):
    return box(x, y, w, h, m, d)


def lines(m, tones, d=0, along="x"):
    """Tones repeated: rollers, fins, slots. `along` is the way the lines run."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, d + tones[(y if along == "x" else x) % len(tones)]))
    return Paint(fn)


def courses(m, h=14, d=0, foot=None):
    """Welded plate courses; an optional dark bottom course."""
    def fn(f):
        for y in range(f.h):
            c, k = (f.h - 1 - y) // h, (f.h - 1 - y) % h
            mat = foot if foot and c == 0 else m
            for x in range(f.w):
                f.set(x, y, T(mat, d))
                if k == h - 1:
                    f.step(x, y, -1)
                elif k == h - 2 and hash_(x // 2, y) % 3:
                    f.step(x, y, 1)
    return Paint(fn) + grain(.03, 6)


def chequer(m, d=0):
    """Chequer plate at true size: short raised ticks."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if (x % 6 == 1 and y % 6 in (1, 2)) or (x % 6 in (4, 5) and y % 6 == 4):
                    f.step(x, y, 1)
    return flat(m, d) + Paint(fn)


def grating(m="galv", d=-1):
    return Paint(lambda f: [f.set(x, y, T(m, d - 3) if x % 3 and y % 4 else T(m, d)) for y in range(f.h) for x in range(f.w)])


# ---- cut-out drawings on thin boxes -------------------------------------------------
def ladder(m="safety", d=0, pitch=5):
    """Stiles and rungs; the rungs are worn bright by boots."""
    def fn(f):
        if f.w < 5:
            f.rect(0, 0, f.w, f.h, T(m, d))
            return
        for y in range(f.h):
            for x in range(f.w):
                if x in (0, f.w - 1):
                    f.set(x, y, T(m, d))
                elif (f.h - 1 - y) % pitch == pitch - 2:
                    f.set(x, y, T("steel", 1) if 2 <= x < f.w - 2 and hash_(y, x // 3) % 4 else T(m, d - 1))
                else:
                    f.set(x, y, None)
    return Paint(fn)


def railing(m="safety", d=0, post=14):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if y == 0:
                    f.set(x, y, T("steel", 0) if N(5, x, f.w) > .62 else T(m, d + 1))
                elif y == f.h // 2 or x % post == 0 or x == f.w - 1:
                    f.set(x, y, T(m, d))
                elif y >= f.h - 1:
                    f.set(x, y, T(m, d - 1))
                else:
                    f.set(x, y, None)
    return Paint(fn)


def spokes(m, d=0, rim=5, hub=5, n=6):
    """An open wheel: turned rim, hub, spokes."""
    import math

    def fn(f):
        c, R = (f.w - 1) / 2, f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r = math.hypot(dx, dy)
                on = None
                if r <= R:
                    if r >= R - rim:
                        on = T("steel", 0) if r >= R - 1.5 else T(m, d + (r > R - rim + 1))
                    elif r <= hub:
                        on = T("steel", 1) if r < 2 else T(m, d + 1 if r < hub - 1 else d)
                    else:
                        for k in range(n):
                            a = math.pi * 2 * k / n + .3
                            if dx * math.cos(a) + dy * math.sin(a) > 0 and abs(dx * math.sin(a) - dy * math.cos(a)) < 1.3:
                                on = T(m, d)
                f.set(x, y, on)
    return Paint(fn)


def fan(m="steel", d=-1, blades=6):
    import math

    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r = math.hypot(dx, dy)
                a = (math.atan2(dy, dx) / math.pi * blades / 2 + r * .06) % 1
                on = r <= 2 or (r <= f.w / 2 and a < .55)
                f.set(x, y, T(m, d + (a < .15) + (r <= 2)) if on else None)
    return Paint(fn)


def rings(m, tones, d=0):
    """A turned round end: concentric tones from the rim in."""
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                r = max(0, f.w / 2 - ((x - c) ** 2 + (y - c) ** 2) ** .5)
                f.set(x, y, T(m, d + tones[min(len(tones) - 1, int(r / 2))]))
    return Paint(fn)


def ring_bolts(r, n, m="steel", d=0):
    import math

    def fn(f):
        c = (f.w - 1) / 2
        for k in range(n):
            a = 2 * math.pi * (k + .5) / n
            x, y = round(c + r * math.cos(a)), round(c + r * math.sin(a))
            f.set(x, y, T(m, d)), f.step(x, y + 1, -1)
    return Paint(fn)



from skins import belt_texel, skin_of   # noqa: E402,F401
from wear import finish                 # noqa: E402,F401
