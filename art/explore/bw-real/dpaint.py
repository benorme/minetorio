"""Black Works' own painters, in its coarser tone steps. Used by the belts and
assembling machine 3, which are its machines; finish.py knows them by `dark`.

Painters draw the quiet surface and its real features (seams, doors, vents,
bolts, stencils) in fractions of a tone. `finish` then does what paint in the
world gets for free: occlusion worked out from the model's own voxels, light on
free upper edges, chips on outside corners, runs, grime near the ground. Late
machines get the light and almost none of the wear."""
import math
from kit.paint import Face, Paint, at, emit, hash_, pos as place
from palette import PALETTE

MID = 3
ALIAS = {"char": "charcoal", "iron": "cast"}

NOTHING = Paint(lambda f: None)
PAINT = {"blue", "oxide", "yellow", "orange", "green", "white", "kiosk", "radome"}
METAL = {"iron", "char", "graphite", "steel", "galv", "stainless", "alu", "copper"}
SMOOTH = {"stainless", "rubber", "graphite"}
STEP = math.log(1.24)


# ---- noise -------------------------------------------------------------------------
_H = {}


def h01(a, b, s=0):
    k = (a, b, s)
    v = _H.get(k)
    if v is None:
        v = _H[k] = (hash_(a, b, s, 77) % 4096) / 4095
    return v


def noise(x, y, size, s=0, wrap=0):
    """Smooth value noise, 0 to 1; `wrap` repeats it across x every so many cells."""
    x, y = x / size, y / size
    i, j = math.floor(x), math.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    k = i + 1
    if wrap:
        i, k = i % wrap, k % wrap
    a = h01(i, j, s) * (1 - u) + h01(k, j, s) * u
    b = h01(i, j + 1, s) * (1 - u) + h01(k, j + 1, s) * u
    return a * (1 - v) + b * v


# ---- basics ------------------------------------------------------------------------
def T(m, d=0):
    m = ALIAS.get(m, m)
    n = PALETTE.tones(m)
    return (m, (MID if n == 7 else (n - 1) / 2) + d)


def add(f, x, y, d):
    t = f.get(x, y)
    if t and len(t) == 2:
        f.px[y][x] = (t[0], t[1] + d)


def fill(m, d=0):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, T(m, d)))


def box(x, y, w, h, m, d=0):
    return Paint(lambda f: f.rect(place(x, w, f.w), place(y, h, f.h), w, h, T(m, d)))


def shade(x, y, w, h, d):
    """Move a rectangle of texels d tones."""
    def fn(f):
        X, Y = place(x, w, f.w), place(y, h, f.h)
        for j in range(max(0, Y), min(f.h, Y + h)):
            for i in range(max(0, X), min(f.w, X + w)):
                add(f, i, j, d)
    return Paint(fn)


def light(x, y, w, h, m, tone=1):
    return emit(Paint(lambda f: f.rect(place(x, w, f.w), place(y, h, f.h), w, h, (m, tone))))


# ---- plate work --------------------------------------------------------------------
def vseam(*xs, y0=0, y1=None):
    """A butt joint: a dark line and the lit lip of the next plate."""
    def fn(f):
        for x in xs:
            X = x if x >= 0 else f.w + x
            for y in range(y0, f.h if y1 is None else y1):
                add(f, X, y, -1.5), add(f, X + 1, y, .5)
    return Paint(fn)


def hseam(*ys, x0=0, x1=None):
    def fn(f):
        for y in ys:
            Y = y if y >= 0 else f.h + y
            for x in range(x0, f.w if x1 is None else x1):
                add(f, x, Y, -1.5), add(f, x, Y + 1, .55)
    return Paint(fn)


def bolts(y=None, x=None, pitch=6, start=2, d=1.3):
    """A row along y, or a column along x, of one-texel heads with their shadow."""
    def fn(f):
        if y is not None:
            Y = y if y >= 0 else f.h + y
            for i in range(start, f.w - 1, pitch):
                add(f, i, Y, d), add(f, i, Y + 1, -.9)
        if x is not None:
            X = x if x >= 0 else f.w + x
            for j in range(start, f.h - 1, pitch):
                add(f, X, j, d), add(f, X, j + 1, -.9)
    return Paint(fn)


def riveted(pitch=4):
    """Lap plate: rivets one in from every edge."""
    return bolts(y=1, pitch=pitch) + bolts(y=-3, pitch=pitch) + bolts(x=1, pitch=pitch, start=5) + bolts(x=-2, pitch=pitch, start=5)


def door(x, y, w, h, handle=True, vent=0, d=.1):
    """An access door: shadow gap, lit lower lip, hinges on the left, a handle on the right."""
    def fn(f):
        X, Y = place(x, w, f.w), place(y, h, f.h)
        for i in range(X, X + w):
            add(f, i, Y, -1.9), add(f, i, Y + h - 1, -1.2), add(f, i, Y + h, .5)
        for j in range(Y + 1, Y + h - 1):
            add(f, X, j, -1.7), add(f, X + w - 1, j, -1.4)
            for i in range(X + 1, X + w - 1):
                add(f, i, j, d)
        for i in range(X + 1, X + w - 1):
            add(f, i, Y + 1, .6)
        for j in (Y + 3, Y + h - 6):
            if h > 10:
                f.rect(X, j, 1, 3, T("steel", -1))
        if handle:
            f.rect(X + w - 4, Y + h // 2 - 1, 2, 3, T("char", -1.5))
            f.set(X + w - 3, Y + h // 2 - 1, T("steel", 1))
    v = louvre(x + 3, y + 4, w - 6, vent) if vent else NOTHING
    return Paint(fn) + v


def louvre(x, y, w, h, pitch=3):
    """Pressed louvres: black slot, body, lit lip."""
    def fn(f):
        X, Y = place(x, w, f.w), place(y, h, f.h)
        for j in range(h):
            for i in range(w):
                add(f, X + i, Y + j, (-2.4, -.4, .7)[j % 3] if pitch == 3 else (-2.2, .2)[j % 2])
    return Paint(fn)


def ribs(every=8, wide=2, d=.7, axis="v", start=None):
    """Stiffeners: a lit and a shaded flank."""
    def fn(f):
        L = f.w if axis == "v" else f.h
        for k in range(every // 2 if start is None else start, L - wide, every):
            for q in range(f.h if axis == "v" else f.w):
                for i, v in ((k - 1, -.5), *((k + n, d) for n in range(wide)), (k + wide, -1.4)):
                    add(f, *((i, q) if axis == "v" else (q, i)), v)
    return Paint(fn)


def slots(tones, axis="h"):
    """Repeating tones: fins, rollers, flutes."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                add(f, x, y, tones[(y if axis == "h" else x) % len(tones)])
    return Paint(fn)


def recess(x, y, w, h, m=None, d=-1.2):
    """A sunk panel: shadow under its top and left, light on its lower lip."""
    def fn(f):
        X, Y = place(x, w, f.w), place(y, h, f.h)
        for j in range(Y, Y + h):
            for i in range(X, X + w):
                if m:
                    f.set(i, j, T(m))
                add(f, i, j, d - (1.1 if j == Y else 0) - (.6 if i == X or j == Y + 1 else 0))
        for i in range(X, X + w):
            add(f, i, Y + h, .7)
    return Paint(fn)


def chequer(x=0, y=0, w=None, h=None):
    """Tread plate: small alternating ticks, half a tone up."""
    def fn(f):
        for j in range(y, f.h if h is None else y + h):
            for i in range(x, f.w if w is None else x + w):
                q = (i + 2 * (j // 2 % 2)) % 4
                if j % 2 == 0 and q == 0 or j % 2 and q == 1:
                    add(f, i, j, .6)
    return Paint(fn)


def grate():
    """Open floor grating: bearing bars over dark."""
    return Paint(lambda f: [add(f, x, y, .5 if y % 3 == 0 else (-1.0 if x % 2 else -2.2)) for y in range(f.h) for x in range(f.w)])


# ---- marks -------------------------------------------------------------------------
FONT = {"0": "757", "1": "262", "A": "", }
_G = {"0": ("###", "#.#", "#.#", "#.#", "###"), "1": (".#.", "##.", ".#.", ".#.", "###"), "2": ("###", "..#", "###", "#..", "###"),
      "3": ("###", "..#", ".##", "..#", "###"), "4": ("#.#", "#.#", "###", "..#", "..#"), "5": ("###", "#..", "###", "..#", "###"),
      "6": ("###", "#..", "###", "#.#", "###"), "7": ("###", "..#", ".#.", ".#.", ".#."), "8": ("###", "#.#", "###", "#.#", "###"),
      "9": ("###", "#.#", "###", "..#", "###"), "-": ("...", "...", "###", "...", "..."), "T": ("###", ".#.", ".#.", ".#.", ".#."),
      "P": ("###", "#.#", "###", "#..", "#.."), "L": ("#..", "#..", "#..", "#..", "###"), "R": ("##.", "#.#", "##.", "#.#", "#.#"),
      "H": ("#.#", "#.#", "###", "#.#", "#.#"), "V": ("#.#", "#.#", "#.#", "#.#", ".#."), "K": ("#.#", "#.#", "##.", "#.#", "#.#"),
      "C": ("###", "#..", "#..", "#..", "###")}


def text(s, x, y, m="stencil", d=-.3):
    """Three by five stencil letters, thinned by wear."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
        for c in s:
            for j, r in enumerate(_G[c]):
                for i, q in enumerate(r):
                    if q == "#":
                        f.set(X + i, Y + j, T(m, d + .5 - .7 * h01(X + i, Y + j, 5)))
            X += 4
    return Paint(fn)


def bars(n, x, y, w=3, h=9, gap=2, m="stencil", d=.2):
    """Tier: stencilled bars, the same count on front and roof."""
    def fn(f):
        W = n * (w + gap) - gap
        X, Y = x if x >= 0 else f.w + x - W + 1, y if y >= 0 else f.h + y - h + 1
        for k in range(n):
            for j in range(h):
                for i in range(w):
                    f.set(X + k * (w + gap) + i, Y + j, T(m, d - .9 * (h01(X + k * 9 + i, Y + j, 8) > .72)))
    return Paint(fn)


def hazard(x, y, w, h, s=4):
    def fn(f):
        X, Y = place(x, w, f.w), place(y, h, f.h)
        for j in range(h):
            for i in range(w):
                if h01(X + i, Y + j, 21) > .93:
                    continue
                f.set(X + i, Y + j, T("safety", .4) if (i + j) // s % 2 else T("ink"))
    return Paint(fn)


def plate(x, y, w=7, h=4):
    """Maker's plate."""
    return box(x, y, w, h, "steel", .6) + box(x + 1, y + 1, w - 2, 1, "char", 0)


# ---- dirt with a cause -------------------------------------------------------------
def run(x, y, n, m="rust", d=0, w=1):
    """A run down the face from a bolt or a joint, fading out."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
        for j in range(n):
            for i in range(w):
                if h01(X + i, Y + j, 31) > .35 * j / n + .05 and j < n * (.6 + .4 * h01(X + i, 3, 4)):
                    if f.get(X + i, Y + j):
                        f.set(X + i, Y + j, T(m, d - .5 + .5 * j / n))
    return Paint(fn)


def smudge(cx, cy, rx, ry, d=-1.5, m=None):
    """Soot, oil, heat: strongest in the middle, ragged at the edge."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot((x + .5 - cx) / rx, (y + .5 - cy) / ry)
                if r < 1:
                    k = (1 - r) * 1.5
                    if m and k > .35 + .5 * noise(x, y, 4, 3) and f.get(x, y):
                        f.set(x, y, T(m, -.3))
                    else:
                        add(f, x, y, d * min(1, k))
    return Paint(fn)


def polish(x, y, w, h, d=1.0):
    """Where hands, tools or stock rub."""
    return box(x, y, w, h, "steel", d)


# ---- masonry, timber, other --------------------------------------------------------
def masonry(m="stone", bw=16, bh=10, seed=0):
    """Dressed blocks 80 by 45 cm: thin joints, one tone per block, a chipped arris."""
    def fn(f):
        for y in range(f.h):
            row = (f.h - 1 - y) // bh
            k = (f.h - 1 - y) % bh
            for x in range(f.w):
                xx = x + (bw // 2 if row % 2 else 0) + 3
                c = h01(xx // bw, row, 7 + seed)
                if k == bh - 1 or xx % bw == 0:
                    f.set(x, y, T(m, -1.1))
                else:
                    f.set(x, y, T(m, (c - .5) * .9 + (.45 if k == bh - 2 else 0) + (h01(x, y, 9) > .9) * -.5))
    return Paint(fn)


def brick(m="brick", bw=6, bh=3):
    return Paint(lambda f: [f.set(x, y, T(m, -1.6) if y % bh == bh - 1 or (x + (bw // 2) * (y // bh % 2)) % bw == bw - 1
                 else T(m, 1.2 * (h01((x + (bw // 2) * (y // bh % 2)) // bw, y // bh, 12) - .5))) for y in range(f.h) for x in range(f.w)])


def timber(along="v"):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = (x, y) if along == "v" else (y, x)
                f.set(x, y, T("timber", 1.5 * (noise(a * 5, b, 14, 6) - .5) + (-1 if h01(a, b // 13, 2) > .86 else 0)))
    return Paint(fn)


def porcelain():
    return Paint(lambda f: [f.set(x, y, T("porcelain", (1.0 if x == f.w // 3 else 0) + (.4, -1.3)[y % 2])) for y in range(f.h) for x in range(f.w)])


def brushed(d=0, along="v"):
    """Stainless sheet: long soft bands, no grain."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a = x if along == "v" else y
                f.set(x, y, T("stainless", d + 1.7 * (noise(a, 0, 5, 3) - .5) + .4 * (h01(a, 1, 2) - .5)))
    return Paint(fn)


def cloth(d=0):
    """Dark glazing: sky in the upper part, two raking reflections."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                r = (x + y) % 31
                f.set(x, y, ("glass", max(0, min(5, 1 + d + (1 if y < f.h * .3 else 0) + (1 if 4 <= r < 9 or 11 <= r < 13 else 0)))))
    return Paint(fn)


# ---- cut-outs on thin boxes --------------------------------------------------------
def ladder(m="safety", d=-.5):
    return Paint(lambda f: [f.set(x, y, T(m, d + (.6 if y % 5 == 2 else 0)) if x in (0, f.w - 1) or y % 5 == 2 else None) for y in range(f.h) for x in range(f.w)])


def rail(m="safety", d=-.3, post=12):
    """Handrail: 1 px tube, knee rail, posts, toe board."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                on = y == 0 or y == f.h // 2 or x % post == 0 or x == f.w - 1 or y >= f.h - 2
                f.set(x, y, T(m, d + (.6 if y == 0 else -.6 if y >= f.h - 2 else 0)) if on else None)
    return Paint(fn)


def mesh(m="char", d=.5):
    return Paint(lambda f: [f.set(x, y, T(m, d) if x in (0, f.w - 1) or y in (0, f.h - 1) or (x + y) % 3 == 0 else None) for y in range(f.h) for x in range(f.w)])


def lattice(m, d=0, panel=20, w=1.5):
    """Laced bracing between two legs."""
    def fn(f):
        for y in range(f.h):
            k = (y % panel) / panel
            z = y // panel % 2
            for x in range(f.w):
                u = k * f.w
                a = abs(x + .5 - u)
                b = abs(f.w - x - .5 - u)
                on = y % panel < 2 or (a if z else b) < w
                f.set(x, y, T(m, d + (.5 if y % panel == 0 else 0)) if on else None)
    return Paint(fn)


def wheel(m, rim=5, hub=5, n=6, d=0):
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - c, y + .5 - c
                r = math.hypot(dx, dy)
                if r > c + .3:
                    f.set(x, y, None)
                    continue
                sp = any(abs(dx * math.sin(math.pi * k / (n / 2)) - dy * math.cos(math.pi * k / (n / 2))) < 1.6 for k in range(n // 2))
                on = r > c - rim or r < hub or sp
                e = .8 if r > c - 1 else -.9 if c - rim - 1 < r <= c - rim + 1 else .5 if r < hub - 2 else 0
                f.set(x, y, T(m, d + e) if on else None)
    return Paint(fn)


def fan(m="steel", d=-1, n=5):
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - c, y + .5 - c
                r = math.hypot(dx, dy)
                a = (math.atan2(dy, dx) / (2 * math.pi) * n + r * .03) % 1
                f.set(x, y, T(m, d + 1.2 * a) if r < 2.5 or (r <= c and a < .62) else None)
    return Paint(fn)


