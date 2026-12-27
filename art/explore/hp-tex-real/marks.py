"""The things a fitter would put on a sheet of steel, at true size: 1 px is
6 cm. Tones are fractions around 3, the plain sheet; light.finish rounds them."""
from light import cell, noise


def fill(f, m, t=3):
    f.rect(0, 0, f.w, f.h, (m, t))


def put(f, x, y, w, h, m, t=3):
    f.rect(x, y, w, h, (m, t))


def lit(f, x, y, w, h, m, t=0):
    f.rect(x, y, w, h, (m, t, 1))


def add(f, x, y, w, h, d):
    for j in range(max(0, y), min(f.h, y + h)):
        for i in range(max(0, x), min(f.w, x + w)):
            t = f.px[j][i]
            if t and len(t) == 2:
                f.px[j][i] = (t[0], t[1] + d)


def drip(f, x, y, L, s=.9):
    if not hasattr(f, "drips"):
        f.drips = []
    f.drips.append((x, y, L, s))


def grime(f, x, y, w, h, s=1.2, seed=0):
    """A soft-edged dark patch: oil, soot, hands."""
    cx, cy = x + w / 2, y + h / 2
    for j in range(max(0, y), min(f.h, y + h)):
        for i in range(max(0, x), min(f.w, x + w)):
            r = (((i + .5 - cx) / (w / 2)) ** 2 + ((j + .5 - cy) / (h / 2)) ** 2) ** .5
            k = 1 - r + (noise(i / 4, j / 4, seed, 3) - .5) * .8
            if k > 0:
                add(f, i, j, 1, 1, -s * min(1, k * 1.6))


# ---- joints ----------------------------------------------------------------------------
def gap_v(f, x, y=0, h=None, d=1.3):
    h = f.h - y if h is None else h
    add(f, x, y, 1, h, -d), add(f, x + 1, y, 1, h, .45)


def gap_h(f, y, x=0, w=None, d=1.3):
    w = f.w - x if w is None else w
    add(f, x, y, w, 1, -d), add(f, x, y + 1, w, 1, .5)


def weld_v(f, x, y=0, h=None):
    for j in range(y, f.h if h is None else y + h):
        add(f, x, j, 1, 1, .5 if cell(j // 2, x, 3) > .25 else .1), add(f, x + 1, j, 1, 1, -.65)


def weld_h(f, y, x=0, w=None):
    for i in range(x, f.w if w is None else x + w):
        add(f, i, y, 1, 1, .5 if cell(i // 2, y, 3) > .25 else .1), add(f, i, y + 1, 1, 1, -.65)


def bolt(f, x, y, k=1):
    add(f, x, y, 1, 1, 1.3 * k), add(f, x, y + 1, 1, 1, -1.1 * k)


def bolts_h(f, y, x=2, pitch=6, w=None, k=.8):
    for i in range(x, min(f.w - 1, x + (w or f.w)), pitch):
        bolt(f, i, y, k)


def bolts_v(f, x, y=2, pitch=6, h=None, k=.8):
    for j in range(y, min(f.h - 1, y + (h or f.h)), pitch):
        bolt(f, x, j, k)


def corner_bolts(f, e=2, k=1.2):
    for x in (e, f.w - 1 - e):
        for y in (e, f.h - 2 - e):
            bolt(f, x, y, k)


# ---- fittings ----------------------------------------------------------------------------
def raised(f, x, y, w, h, d=.35):
    """A plate standing a little proud: lit top edge, shadow under it."""
    add(f, x, y, w, h, d), add(f, x, y, w, 1, .6), add(f, x, y + h, w + 1, 1, -1.2), add(f, x + w, y + 1, 1, h, -.7)


def sunk(f, x, y, w, h, d=.9):
    """A pocket: shadow under its top edge, light on its sill."""
    add(f, x, y, w, h, -d), add(f, x, y, w, 2, -.8), add(f, x, y, 1, h, -.5), add(f, x, y + h, w, 1, .8)


def door(f, x, y, w, h, hinge="l", window=False):
    add(f, x, y, w, 1, -1.8), add(f, x, y + 1, 1, h - 1, -1.4), add(f, x + w - 1, y + 1, 1, h - 1, -1.4), add(f, x + 1, y + h - 1, w - 2, 1, -1)
    add(f, x + 1, y + 1, w - 2, 1, .6)
    hx, kx = (x, x + w - 4) if hinge == "l" else (x + w - 1, x + 3)
    for y0 in (y + 3, y + h - 6) if h >= 14 else (y + 2, y + h - 4):
        put(f, hx, y0, 1, 3 if h >= 14 else 2, "steel", 2.6)
    ky = y + h // 2 - 1
    grime(f, kx - 3, ky - 3, 7, 9, .9, x)
    put(f, kx, ky, 1, 4 if h >= 14 else 2, "steel", 4.4)
    add(f, kx, ky + (4 if h >= 14 else 2), 1, 1, -1.2)
    if window:
        put(f, x + 3, y + 4, w - 6, 6, "glass", 1.6)
        for k in range(4):
            put(f, x + 4 + k, y + 7 - k, 1, 1, "glass", 3)
        add(f, x + 3, y + 10, w - 6, 1, .7)
    drip(f, x, y + h, 7), drip(f, x + w - 1, y + h, 5)


def louvre(f, x, y, w, h, stain=True):
    """Pressed slats three pixels apart: lit lip, face, dark throat."""
    add(f, x - 1, y, 1, h, -.7), add(f, x + w, y, 1, h, .4)
    for j in range(h):
        add(f, x, y + j, w, 1, (-2.4, .75, -.35)[j % 3])
    if stain:
        for i in range(x, x + w):
            if cell(i, y, w) > .55:
                drip(f, i, y + h, 4 + int(8 * cell(i, 3, h)), .7)


def tag(f, x, y, w=9, h=6, m="alu"):
    """Maker's plate: four pins, three lines of stamping."""
    put(f, x, y, w, h, m, 3.2), put(f, x, y, w, 1, m, 4.2), add(f, x, y + h, w, 1, -1.2)
    for j in range(2, h - 1, 2):
        for i in range(2, w - 2):
            if cell(i, j, w) > .3:
                add(f, x + i, y + j, 1, 1, -1.6)


def conduit_v(f, x, y=0, h=None, m="galv"):
    h = f.h - y if h is None else h
    put(f, x, y, 1, h, m, 3.2), add(f, x + 1, y, 1, h, -1)
    for j in range(y + 4, y + h - 1, 10):
        put(f, x - 1, j, 3, 1, m, 2)


def conduit_h(f, y, x=0, w=None, m="galv"):
    w = f.w - x if w is None else w
    put(f, x, y, w, 1, m, 3.4), add(f, x, y + 1, w, 1, -1.1)
    for i in range(x + 5, x + w - 1, 12):
        put(f, i, y - 1, 1, 3, m, 2)


def jbox(f, x, y, w=5, h=6, m="galv"):
    put(f, x, y, w, h, m, 2.7), put(f, x, y, w, 1, m, 3.8), put(f, x, y + h - 1, w, 1, m, 1.6)
    add(f, x, y + h, w + 1, 1, -1.4), add(f, x + w, y + 1, 1, h, -1)
    put(f, x + w - 2, y + h // 2, 1, 1, m, 1)


def bars(f, n, x=4, y=4, m="stencil", w=4, h=10):
    """Tier marks: stencilled, so a little paint is missing."""
    if x < 0:
        x = f.w + x - (n * (w + 2) - 2)
    if y < 0:
        y = f.h + y - h
    for k in range(n):
        for j in range(h):
            for i in range(w):
                if noise((x + i) / 3 + 9 * k, (y + j) / 3, n, 40) < .84:
                    f.set(x + k * (w + 2) + i, y + j, (m, 1))


def hazard(f, x, y, w, h, s=4):
    """Hazard tape, scuffed."""
    for j in range(h):
        for i in range(w):
            on = (i + j) // s % 2
            worn = noise((x + i) / 3, (y + j) / 2, 3, 5) > .74
            if not worn:
                f.set(x + i, y + j, ("safety", 2.8) if on else ("graphite", 2))


def warning(f, x, y):
    """A small triangle plate."""
    for j, r in enumerate(("..#..", "..#..", ".###.", ".#.#.", "#####")):
        for i, c in enumerate(r):
            if c == "#":
                f.set(x + i, y + j, ("safety", 3.6))
    f.set(x + 2, y + 2, ("ink", 0)), f.set(x + 2, y + 3, ("ink", 0))


def chequer(f, x=0, y=0, w=None, h=None):
    """Tread plate: short raised dashes, alternating."""
    for j in range(y, f.h if h is None else y + h):
        for i in range(x, f.w if w is None else x + w):
            if (i % 4 == 0 and j % 4 < 2) or (i % 4 in (2, 3) and j % 4 == 2 and i % 4 == 2):
                add(f, i, j, 1, 1, .55)


def oil(f, x, y, w, h, s=1.6):
    grime(f, x, y, w, h, s, 7)
