"""Surfaces, features and the light-and-wear pass.

Painters draw the quiet surface and its real features (seams, doors, vents,
bolts, stencils) in fractions of a tone. `finish` then does what paint in the
world gets for free: occlusion worked out from the model's own voxels, light on
free upper edges, chips on outside corners, runs, grime near the ground. Late
machines get the light and almost none of the wear."""
import math
from kit.model import DIRS, SIDES, spin
from kit.paint import Face, Paint, at, emit, hash_, pos as place
from palette import MID, PALETTE

NOTHING = Paint(lambda f: None)
PAINT = {"blue", "oxide", "yellow", "orange", "green", "white", "kiosk", "radome", "wine", "cream"}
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
_G = {"0": ("###", "#.#", "#.#", "#.#", "###"), "1": (".#.", "##.", ".#.", ".#.", "###"), "2": ("###", "..#", "###", "#..", "###"),
      "3": ("###", "..#", ".##", "..#", "###"), "4": ("#.#", "#.#", "###", "..#", "..#"), "5": ("###", "#..", "###", "..#", "###"),
      "6": ("###", "#..", "###", "#.#", "###"), "7": ("###", "..#", ".#.", ".#.", ".#."), "8": ("###", "#.#", "###", "#.#", "###"),
      "9": ("###", "#.#", "###", "..#", "###"), "-": ("...", "...", "###", "...", "..."), "T": ("###", ".#.", ".#.", ".#.", ".#."),
      "P": ("###", "#.#", "###", "#..", "#.."), "L": ("#..", "#..", "#..", "#..", "###"), "R": ("##.", "#.#", "##.", "#.#", "#.#"),
      "H": ("#.#", "#.#", "###", "#.#", "#.#"), "V": ("#.#", "#.#", "#.#", "#.#", ".#."), "K": ("#.#", "#.#", "##.", "#.#", "#.#"),
      "C": ("###", "#..", "#..", "#..", "###"),
      "A": (".#.", "#.#", "###", "#.#", "#.#"), "B": ("##.", "#.#", "##.", "#.#", "##."), "D": ("##.", "#.#", "#.#", "#.#", "##."),
      "E": ("###", "#..", "##.", "#..", "###"), "F": ("###", "#..", "##.", "#..", "#.."), "G": ("###", "#..", "#.#", "#.#", "###"),
      "I": ("###", ".#.", ".#.", ".#.", "###"), "J": ("..#", "..#", "..#", "#.#", "###"), "M": ("#.#", "###", "###", "#.#", "#.#"),
      "N": ("##.", "#.#", "#.#", "#.#", "#.#"), "O": ("###", "#.#", "#.#", "#.#", "###"), "S": ("###", "#..", "###", "..#", "###"),
      "U": ("#.#", "#.#", "#.#", "#.#", "###"), "W": ("#.#", "#.#", "###", "###", "#.#"), "X": ("#.#", "#.#", ".#.", "#.#", "#.#"),
      "Y": ("#.#", "#.#", ".#.", ".#.", ".#."), "Z": ("###", "..#", ".#.", "#..", "###"), " ": ("...",) * 5, ".": ("...", "...", "...", "...", ".#."),
      "/": ("..#", "..#", ".#.", "#..", "#..")}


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


def pocket(*xs, y=2, w=11, h=4, c=None):
    """Fork pockets: a black slot in a welded doubler, its lower lip rubbed
    bright. `c` paints the doubler in the family's colour, so the base of a
    machine names it too."""
    def fn(f):
        for x in xs:
            X = x if x >= 0 else f.w + x
            for i in range(X - 2, X + w + 2):
                for j in range(max(0, y - 2), min(f.h, y + h + 2)):
                    if c:
                        f.set(i, j, T(c, .5 + (.6 if j == max(0, y - 2) else 0)))
                    elif j in (y - 1, y + h):
                        add(f, i, j, .8)
            f.rect(X, y, w, h, T("ink", 0))
            for i in range(X + 1, X + w - 1):
                f.set(i, y + h - 1, T("steel", -.6))
    return Paint(fn)


def castings(m="char", d=.6, s=7):
    """Corner castings: a block with its slot in every corner of a panel."""
    def fn(f):
        for x in (0, f.w - s):
            for y in (0, f.h - s):
                f.rect(x, y, s, s, T(m, d))
                f.rect(x + 2, y + 2, s - 4, s - 4, T("ink", 0))
    return Paint(fn)


def arrow(x, y, up=True, m="stencil", d=.2):
    """This way up, or this way out: 7 by 7."""
    r = ("...#...", "..###..", ".#####.", "#######", "..###..", "..###..", "..###..")
    r = r if up else r[::-1]
    return Paint(lambda f: [f.set((x if x >= 0 else f.w + x) + i, (y if y >= 0 else f.h + y) + j, T(m, d - .8 * (h01(x + i, y + j, 8) > .75))) for j, q in enumerate(r) for i, c in enumerate(q) if c == "#"] and None)


def frame(m, d=0, w=2):
    """A bolted border: lit outside, a shadow line inside."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = min(x, y, f.w - 1 - x, f.h - 1 - y)
                if e < w:
                    f.set(x, y, T(m, d + (.4 if e == 0 else 0)))
                elif e == w:
                    add(f, x, y, -1.1)
    return Paint(fn)


def canvas(d=0, ropes=14):
    """Tarpaulin: soft folds, and a lashing every so often."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("canvas", d + 2.2 * (noise(x * 2 + y * .6, y * .5, 9, 5) - .5)))
                if ropes and x % ropes == ropes // 2:
                    f.set(x, y, T("crate", 1.6 if y % 3 else .4))
    return Paint(fn)


def planks(d=0, along="h", w=5):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = (y, x) if along == "h" else (x, y)
                f.set(x, y, T("crate", d - 1.5 if a % w == w - 1 else d + .9 * (h01(a // w, 3, f.w) - .5) + .8 * (noise(b, a * 6, 13, 4) - .5)))
    return Paint(fn)


def readout(seed=0):
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("cold", 1, 1))
        for x in range(1, f.w - 1):
            f.set(x, min(f.h - 1, max(0, int(f.h * (.45 + .28 * math.sin(x * .9 + seed))))), ("cold", 5 if x % 3 else 4, 1))
    return Paint(fn)


def rack(seed=0, m="graphite", d=1):
    """Instrument rack: drawers with a lamp or two, a screen at the top."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, T(m, d))
        s = min(7, f.h // 3)
        if f.h > 12:
            for j, row in enumerate(readout(seed)(Face(f.w - 2, s, pal=f.pal)).px):
                f.px[2 + j][1:f.w - 1] = row
        for k, y in enumerate(range(4 + s if f.h > 12 else 1, f.h - 3, 4)):
            f.rect(1, y + 3, f.w - 2, 1, T(m, d - 1.6))
            if h01(k, seed, 3) > .3:
                f.set(1 + int(h01(k, seed, 4) * (f.w - 2)), y + 1, (("go", 0, 1), ("cold", 5, 1), ("amber", 0, 1))[int(h01(k, seed, 5) * 2.9)])
    return Paint(fn)


def pane(mull=20, trans=0):
    """See-through glazing (glass.json) in a stainless frame."""
    def fn(f):
        n = max(1, round(f.w / mull))
        X = {i * f.w // n for i in range(1, n)}
        for y in range(f.h):
            for x in range(f.w):
                on = x < 1 or y < 1 or x >= f.w - 1 or y >= f.h - 1 or x in X or (trans and y == trans)
                r = (x + y) % 40
                f.set(x, y, T("stainless", -1) if on else ("pane", 1 if r < 5 or r == 8 else 0))
    return Paint(fn)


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


# ---- the light-and-wear pass -------------------------------------------------------
EARLY, MIDDLE, LATE, NEW = 0, 1, 2, 3        # NEW: a late machine that works in dirt
ERA = {"transport-belt": EARLY, "inserter": EARLY, "assembling-machine-1": EARLY, "stone-furnace": EARLY, "small-electric-pole": EARLY,
       "electric-furnace": NEW, "big-mining-drill": NEW, "steel-furnace": MIDDLE,
       "express-transport-belt": LATE, "assembling-machine-3": LATE, "lab": LATE, "beacon": LATE}
TILES = {"stone-wall", "transport-belt", "express-transport-belt", "pipe"}
CHIP = (.71, .79, 9, .84)            # chips start where noise passes this; none on late machines
RAYS = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (.7, .7, .8), (-.7, .7, .8), (.7, -.7, .8), (-.7, -.7, .8)]
REACH = (1.4, 3, 5, 8, 12)
_V = {}


def _solid(model, box):
    """occupied(p): is there a solid at this voxel, in the box's own frame?"""
    if _V.get("model") is not model:
        _V.clear()
        _V["model"] = model
        for p in model.parts:
            for q in p.boxes:
                _V[id(q)] = p
    part = _V.get(id(box))
    if part is None:
        return lambda p: False
    for r in {None, box.rot}:
        if (id(part), r) not in _V:
            _V[id(part), r] = model._voxels(part, r)
    own, world = _V[id(part), box.rot], _V[id(part), None]
    if not box.rot:
        return lambda p: p in own
    rot = box.rot

    def test(p):
        if p in own:
            return True
        q = spin((p[0] + .5, p[1] + .5, p[2] + .5), rot)
        return (math.floor(q[0]), math.floor(q[1]), math.floor(q[2])) in world
    return test


def finish(f, d, pos, model, box):
    if box.glow or getattr(box, "raw", False):
        _round(f)
        return
    if ERA.get(model.name) == LATE:                 # fresh stencils
        for row in f.px:
            for i, t in enumerate(row):
                if t and t[0] == "stencil":
                    row[i] = ("stencil", 2)
    era = ERA.get(model.name, MIDDLE)
    n, ua, us, va, vs = DIRS[d]
    side = d in SIDES
    occ = _solid(model, box)
    facet = getattr(box, "facet", False)
    clean = getattr(box, "clean", False) or era == LATE
    # a turned face is lit by its nearest direction; correct it to its true angle
    turn = 0
    if box.rot:
        o = box.rot[2]
        q = spin((o[0] + n[0], o[1] + n[1], o[2] + n[2]), box.rot)
        v = [q[k] - o[k] for k in range(3)]
        want = v[0] ** 2 * .6 + v[2] ** 2 * .8 + v[1] ** 2 * (1 if v[1] > 0 else .5)
        a = [abs(c) for c in v]
        got = (1 if v[1] > 0 else .5) if a[1] >= max(a[0], a[2]) - 1e-6 else .8 if a[2] >= a[0] - 1e-6 else .6
        turn = math.log(want / got) / STEP
        side = a[1] < .8
    U = [0, 0, 0]
    V = [0, 0, 0]
    U[ua], V[va] = us, vs
    W, H = f.w, f.h

    def world(i, j):
        p = pos(i, j)
        return p[0] + n[0], p[1] + n[1], p[2] + n[2]

    # occlusion, one sample for every two texels each way
    ao = {}
    q = 2 if W * H > 60 else 1
    for j in range(0, H, q):
        for i in range(0, W, q):
            p = world(i, j)
            s = 0
            for a, b, w in RAYS:
                dx, dy, dz = (U[k] * a + V[k] * b + .55 * n[k] for k in range(3))
                if side and b < 0:
                    w *= 1.7                        # light comes from above
                for r in REACH:
                    if occ((math.floor(p[0] + dx * r + .5), math.floor(p[1] + dy * r + .5), math.floor(p[2] + dz * r + .5))):
                        s += w * (1 - r / 15)
                        break
            ao[i // q, j // q] = s
    # which borders are free outside corners
    edge = {}
    for name, cells, step in (("l", [(0, j) for j in range(H)], [-c for c in U]), ("r", [(W - 1, j) for j in range(H)], U),
                              ("t", [(i, 0) for i in range(W)], [-c for c in V]), ("b", [(i, H - 1) for i in range(W)], V)):
        if facet and name in facet:
            continue
        for i, j in cells:
            p = world(i, j)
            a = (p[0] + step[0], p[1] + step[1], p[2] + step[2])
            b = (a[0] - n[0], a[1] - n[1], a[2] - n[2])
            if not occ(a) and not occ(b):
                edge[i, j] = edge.get((i, j), "") + name
    sd = ua * 7 + n[0] * 3 + n[1] * 5 + n[2] * 11 + (box.lo[0] * 3 + box.lo[2]) % 97
    foot = model.footprint != (1, 1)
    tiles = model.name in TILES
    chip = CHIP[era] if foot else .82
    out = []
    for j in range(H):
        for i in range(W):
            t = f.px[j][i]
            if not t or len(t) > 2:
                continue
            m, k = t
            x, y, z = pos(i, j)
            if box.rot:
                gu, gv, gy = i, j, 99 if not facet else y
            else:
                gu, gv, gy = (x, z, 99) if not side else (z if d in ("east", "west") else x, y, y)
            k += turn - min(2.4, (.2 if getattr(box, "plain", False) else .52) * ao[i // q, j // q])
            e = edge.get((i, j), "")
            if m in PAINT or m in METAL or m in ("concrete", "stone", "brick", "timber", "canvas", "crate"):
                amp = .1 if clean else .75 if m in ("concrete", "iron") and not tiles else .6
                if m not in SMOOTH:
                    k += amp * 1.6 * ((noise(gu, gv, 8, sd % 5, 4) if tiles else noise(gu, gv, 11, sd)) - .5)
                    k += (0 if clean else .18) * (h01(gu, gv, sd + 1) - .5)
            if d == "up" and not box.rot:
                k += .25
            elif d == "down":
                k -= .8
            if side and not clean and m in PAINT | {"char", "iron", "alu", "galv", "concrete"}:
                # rain washes dirt down from the top in narrow runs
                c = h01(gu, sd, 41)
                if c > .9:
                    n0 = 8 + 34 * h01(gu, sd, 42)
                    if j < n0:
                        k -= .75 * (1 - j / n0) + .1
            if side and gy < 16:                    # grime climbs from the ground
                k -= (.25 if clean else .85) * (1 - gy / 16)
                if not clean and gy < 5 + 4 * noise(gu, 0, 6, 9) and m not in ("rubber", "steel") and h01(gu, gv, 51) > .45 + gy / 11:
                    m, k = "dirt", k - .1 if m != "white" else 2.4
            if e and not facet or "t" in e:
                near = noise(gu, gv, 5, sd + 60)
                if "t" in e and side:
                    k += .35 + .5 * near            # upper edge catches the sky
                elif not side:
                    k += .3
                if m in PAINT and not clean:
                    if near + .12 * h01(gu, gv, 61) > chip:
                        m, k = ("steel", 2.6 + near) if near > chip + .02 else ("rust", 2.4)
                elif m in ("iron", "char") and not clean and near > .72:
                    k += .8                         # dark steel rubs bright
            elif m in PAINT and not clean and W > 5 and H > 5:
                b = min(i, j, W - 1 - i, H - 1 - j)
                if b == 1 and noise(gu, gv, 5, sd + 60) > chip + .08 and ((i, 0) in edge or (0, j) in edge or (W - 1, j) in edge):
                    m, k = "rust", 2.5              # the rim of a chip
                elif foot and noise(gu, gv, 9, sd + 90) > (.93 if era != NEW else .97) and h01(gu, gv, 91) > .4:
                    m, k = "rust", 2 + h01(gu, gv, 92)
            elif m in ("char", "iron", "galv") and not clean and foot:
                if noise(gu, gv, 8, sd + 95) > (.86 if m != "galv" and era != NEW else .93) and h01(gu, gv, 96) > .35:
                    m, k = "rust", 1.6 + h01(gu, gv, 97)
            out.append((i, j, m, k))
    for i, j, m, k in out:
        if model.name == "stone-wall":
            k += _pour(d, *pos(i, j))
        f.px[j][i] = (m, k)
    _round(f)


def _pour(d, x, y, z):
    """What a precast panel carries: an open joint every tile, a lifting
    pocket, fork slots through the foot, a wet base and a bleached top."""
    a = x if d in ("north", "south", "up") else z
    if d == "up":
        return (.5 if y > 40 else -.2) - 2.2 * (min(x % 31, z % 31) == 0 and y > 40)
    k = 0
    if a in (0, 31):
        k -= 2.4                                    # the joint
    elif a in (1, 30):
        k += .5
    if y < 6 and (4 <= a < 11 or 21 <= a < 28):
        k -= 3.4 if y > 0 else 1.5                  # fork slots
    if 33 <= y < 38 and 13 <= a < 19:
        k -= 2.6 if y < 37 else 3.2                 # lifting pockets
    elif 22 < y < 33 and 13 <= a < 19 and h01(a, 5, 3) > .5:
        k -= .5 * (y - 22) / 11
    if y == 40:
        k -= .9                                     # the mould's top fillet
    elif y == 39:
        k += .35
    if y > 26:                                      # rain runs from the top edge
        k -= .7 * (h01(a, 1, 71) > .82) * (y - 26) / 20
    return k - max(0, (9 - y) / 9) * .8


def _round(f):
    for row in f.px:
        for i, t in enumerate(row):
            if t and len(t) == 2:
                row[i] = (t[0], PALETTE.clamp(t[0], math.floor(t[1] + .5)))
            elif t:
                row[i] = (t[0], PALETTE.clamp(t[0], int(t[1])), 1)
