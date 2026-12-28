"""Made ground: four floors that end at a drop. The game lays the drawings in SHEETS by the
rules in laying.py; a model is one tile alone, for the tools."""
import math
from kit import Model
from kit.paint import Face, Paint
from painters import _G, _round, h01, PALETTE, T


# ==== landfill, foundation, ice-platform, space-platform-foundation ==== from fp-made-ground/ground.py
# Made ground: landfill, foundation, ice platform, space platform foundation.
#
# A tile is 32 px. Every ground is drawn as sheets, not as tiles, so that nothing
# repeats where a player can see it:
#   <name>_top.png    512 by 512: four fields of 8 by 8 tiles that share their borders
#   <name>_side.png   256 px along an edge (8 tiles), going down: the drop
#   <name>_lip.png    256 px along an edge, a strip lying on the top along a drop
# and, where it has one, _verge (the lip against natural ground), _corner, _under, _rim.
# Edge drawings have the outside at the bottom and are turned to the side they serve.
# `models()` cuts the one-tile models of tile 0,0 from the same sheets.
#
# Shape code: the sum of the neighbours that are the same ground,
# N 1, E 2, S 4, W 8, NE 16, SE 32, SW 64, NW 128; plus 256 when the open sides meet
# natural ground at the same height and not a drop. 0 stands alone, 255 is inside.

P, S, H = 32, 256, 32                   # a tile, a field, how deep a side is drawn (two blocks)
SIDES = (("north", 1), ("east", 2), ("south", 4), ("west", 8))
CORNERS = (("ne", 16, 1, 2), ("se", 32, 4, 2), ("sw", 64, 4, 8), ("nw", 128, 1, 8))
LAND = 256


# ---- noise that wraps -----------------------------------------------------------------
def tn(x, y, sx, sy, seed, w=S, h=S):
    """Smooth noise, 0 to 1, repeating every w by h px; sx, sy divide them."""
    i, j = x // sx, y // sy
    u, v = (x % sx + .5) / sx, (y % sy + .5) / sy
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    a, b, c, d = i % (w // sx), (i + 1) % (w // sx), j % (h // sy), (j + 1) % (h // sy)
    return (h01(a, c, seed) * (1 - u) + h01(b, c, seed) * u) * (1 - v) + (h01(a, d, seed) * (1 - u) + h01(b, d, seed) * u) * v


def own(x, y, soft):
    """0 on a field's border, where all four agree, 1 inside, where each is its own."""
    e = min(x, y, S - 1 - x, S - 1 - y) / soft
    return 1 if e >= 1 else e * e * (3 - 2 * e)


def field(q, x, y, sx, sy, seed):
    """Noise on a lattice turned 45 degrees and pushed about by a second noise, or its squares would show."""
    k = own(x, y, 9 + max(sx, sy) // 5)
    u, v = x + y, y - x
    u, v = u + round(sx * .8 * (tn(u, v, 32, 32, seed + 7) - .5)), v + round(sy * .8 * (tn(u, v, 32, 32, seed + 8) - .5))
    a = .5 + .8 * (tn(u, v, sx, sy, seed) - .5) if k < 1 else 0
    return a * (1 - k) + ((tn(u, v, sx, sy, seed + 100 * (q + 1)) + .5 - mean(sx, sy, seed + 100 * (q + 1))) * k if k else 0)

_MEAN = {}


def mean(sx, sy, seed):
    """No field is darker on the whole than the next."""
    if (sx, sy, seed) not in _MEAN:
        c = [h01(i, j, seed) for i in range(S // sx) for j in range(S // sy)]
        _MEAN[sx, sy, seed] = sum(c) / len(c)
    return _MEAN[sx, sy, seed]


def add(f, x, y, d):
    t = f.get(x, y)
    if t and len(t) == 2:
        f.px[y][x] = (t[0], t[1] + d)


def letters(f, s, x, y, m="stencil", d=0, w=None):
    for c in s:
        for j, r in enumerate(_G[c]):
            for i, k in enumerate(r):
                if k == "#":
                    f.set((x + i) % f.w, y + j, T(m, d - .8 * h01(x + i, y + j, 5)))
        x += 4


def fields(fn, after=None):
    """The four fields side by side: fn(q, x, y) gives a texel."""
    f = Face(2 * S, 2 * S, pal=PALETTE)
    for q in range(4):
        a, b = q % 2 * S, q // 2 * S
        g = Face(S, S, pal=PALETTE)
        for y in range(S):
            row = g.px[y]
            for x in range(S):
                row[x] = fn(q, x, y)
        if after:
            after(g, q)
        for y in range(S):
            f.px[b + y][a:a + S] = g.px[y]
    _round(f)
    return f


def strip(h, fn, after=None, w=S):
    f = Face(w, h, pal=PALETTE)
    for y in range(h):
        for x in range(w):
            f.px[y][x] = fn(x, y)
    if after:
        after(f)
    _round(f)
    return f


# ---- landfill: tipped spoil, rolled flat -----------------------------------------------
def stone(f, x, y, rx, ry, seed, m="rubble", d=0.0, wet=0):
    """A stone rolled in flush: flat on top, a lit edge up and left, a thin shadow below."""
    W, H_ = 2 * rx + (h01(seed, 1, 11) < .6), 2 * ry + (h01(seed, 2, 11) < .5)          # never a plus: broken stone has corners
    W, H_ = max(2, W), max(1, H_)
    off = {(0, 0), (W - 1, 0), (0, H_ - 1), (W - 1, H_ - 1)} if W > 3 and H_ > 2 else set()
    off = {c for k, c in enumerate(sorted(off)) if h01(seed, k, 13) < .7} or ({(W - 1, 0)} if W > 2 and H_ > 1 else set())
    cells = {(x + i, y + j) for j in range(H_) for i in range(W) if (i, j) not in off}
    for i, j in cells:
        top = (i, j - 1) not in cells or (i - 1, j) not in cells
        f.set(i % f.w, j, T(m, d + (1.0 if top else 0) - (.9 if (i, j + 1) not in cells else 0) + .5 * (h01(i, j, 12) - .5)))
        if (i, j + 1) not in cells and (i, j + 1) not in cells and f.get(i % f.w, j + 1):
            add(f, i % f.w, j + 1, -1.3)


def spoil(q, x, y):
    big = field(q, x, y, 64, 64, 1) - .5
    mid = field(q, x, y, 16, 16, 2) - .5
    clod = h01(x // 2 + 128 * q, y // 2, 3)
    grain = h01(x + 256 * q, y, 4)
    return T("spoil", 1.6 * big + 1.3 * mid + (.9 if clod > .84 else -.9 if clod < .16 else 0) + (.8 if grain > .93 else -.8 if grain < .08 else 0))


def rolled(g, q):
    # a few passes of the roller that do not quite meet: a thin raised line and a smoother band
    for k in range(3):
        along, c = (q + k) % 2, 40 + int(176 * h01(q, k, 21))
        a, b = 20 + int(60 * h01(q, k, 22)), 236 - int(70 * h01(q, k, 23))
        for t in range(a, b):
            fade = min(1, (t - a) / 24, (b - t) / 24)
            w = c + round(2 * (tn(t, 0, 32, 32, 24 + q + k) - .5))
            for s in range(-1, 34):
                x, y = (t, w + s) if along else (w + s, t)
                if 0 <= x < S and 0 <= y < S:
                    add(g, x, y, fade * (.7 if s in (-1, 33) and h01(t // 3, s + q, 25) > .45 else -.15 if 0 <= s < 33 else 0))
    for k in range(150):                                            # stones of a fist to a bucket
        x, y = 8 + int(240 * h01(q, k, 31)), 8 + int(240 * h01(q, k, 32))
        r = h01(q, k, 33)
        if field(q, x, y, 64, 64, 1) + .35 * h01(k, q, 35) < .55:
            continue
        rx, ry = (1, 0) if r < .45 else (1, 1) if r < .75 else (2, 1) if r < .9 else (2, 2) if r < .97 else (3, 2)
        stone(g, x, y, rx, ry, k + 200 * q, d=1.6 * (h01(k, q, 34) - .5))


def landfill_side(x, y):
    """The tipped face: lifts of spoil one above another, coarser and wetter going down."""
    lift = (y + round(3 * tn(x, 0, 32, 32, 41))) // 7
    v = .9 * (h01(lift, 0, 42) - .5) + 1.4 * (tn(x, y * 2, 16, 16, 43) - .5) - .075 * y
    c = h01(x // 2, y // 2, 44)
    return T("spoil", v + (.9 if c > .82 else -1 if c < .18 else 0) + (1.2 if y == 0 else .5 if y == 1 else 0))


def boulders(f):
    for k in range(60):
        r, y = h01(k, 1, 51), 3 + int(27 * h01(k, 2, 52) ** .8)
        rx, ry = (1, 1) if r < .4 else (2, 1) if r < .65 else (3, 2) if r < .88 else (4, 3)
        if y + ry < H - 1 and y - ry > 1 and not (y - ry <= 16 <= y + ry + 1):
            stone(f, int(S * h01(k, 3, 53)), y, rx, ry, k, d=.6 - .06 * y)


def landfill_lip(x, y):
    """Rows 0 to 8 lie on the tile, 9 to 11 hang over the drop: loose stones and a crumbling edge."""
    c, reach = h01(x // 2, y // 2, 61), 8.4 + 2.6 * (tn(x, 0, 8, 8, 62) - .3)
    if y > reach or c > .25 + .085 * y:
        return None
    return T("spoil", -1.2 + 2 * (h01(x // 2, y // 2, 63) - .5) + (1 if y + 1 > reach else 0))


def lip_stones(f):
    for k in range(46):
        r = h01(k, 1, 64)
        rx, ry = (1, 0) if r < .3 else (1, 1) if r < .6 else (2, 1) if r < .85 else (3, 2)
        stone(f, int(S * h01(k, 2, 65)), 3 + int(6 * h01(k, 3, 66)), rx, ry, k + 7, d=1.4 * (h01(k, 4, 67) - .4))


def landfill_verge(x, y):
    """Against grass: rows 0 to 2 on the tile, 3 to 11 over the neighbour, thinning out."""
    reach = 4.5 + 7 * (tn(x, 0, 16, 16, 71) - .15) + 3 * (tn(x, 0, 4, 4, 72) - .5)
    if y > reach and h01(x // 2, y // 2, 73) > .30 - .03 * y:
        return None
    big = tn(x, 0, 64, 64, 1) - .5
    return T("spoil", big - .3 + 1.8 * (h01(x // 2, y // 2, 74) - .5) - (.7 if y > reach - 1 else 0))


# ---- foundation: caissons floated in, sunk side by side and lidded ---------------------
def caisson(q, x, y):
    ux, uy, lx, ly = x % 128, y % 128, x % 64, y % 64
    e, l = min(ux, uy, 127 - ux, 127 - uy), min(lx, ly, 63 - lx, 63 - ly)
    if e == 0:
        return T("char", -.4)                                       # the joint between two caissons, a rubber seal in it
    if e == 1:
        return T("char", 1.9 + (.6 if h01(x // 5 + 60 * q, y // 5, 81) > .7 else 0))    # steel angle, rubbed
    v = 1.7 * (field(q, x, y, 64, 64, 82) - .5) + 1.1 * (field(q, x, y, 16, 16, 83) - .5) + .9 * (h01(x // 64 + 8 * q, y // 64, 84) - .5)
    n = h01(x + 256 * q, y, 85)
    v += -.9 if n > .955 else .7 if n < .05 else 0
    if e == 2:
        v -= .9
    elif l == 0:
        v -= 1.8
    elif l == 1:
        v += .8
    return T("caisson", v)


def lids(g, q):
    for j in range(4):
        for i in range(4):
            X, Y = i * 64, j * 64
            for a, b in ((12, 12), (46, 46)) if h01(i + 4 * q, j, 87) < .5 else ((46, 12), (12, 46)):    # two lifting pockets to a lid
                g.rect(X + a, Y + b, 6, 6, T("caisson", -2.6))
                g.rect(X + a, Y + b + 6, 6, 1, T("caisson", 1.3))
                g.rect(X + a + 1, Y + b + 3, 4, 1, T("caisson", .6))
            if h01(i + 4 * q, j, 88) > .88:                           # the plug its ballast went in by
                for y in range(24, 41):
                    for x in range(24, 41):
                        d = math.hypot(x - 32, y - 32)
                        if d < 8:
                            g.set(X + x, Y + y, T("char", .4 + (.7 if y < 29 else 0)) if d >= 6.8 else T("caisson", -2.6) if d >= 5.8 else T("caisson", .5))
            elif h01(i + 4 * q, j, 89) > .92:
                letters(g, "212 T", X + 22, Y + 30, "ink", 1)


def caisson_side(x, y):
    """Row 0 stands 1 px proud of the top; then a steel nosing, then the wall."""
    u, c = x % 128, x % 32
    if y < 5:
        v = (2.2, .9, .3, .1, -1.2)[y]
        return T("char", v + (1.3 if y == 2 and c % 8 == 4 else 0) + (.5 if y == 0 and h01(x // 5, 1, 91) > .5 else 0) - (2.5 if u in (0, 127) else 0))
    if u in (0, 127):
        return T("ink", 0)
    v = 1.3 * (tn(x, y * 2, 32, 32, 92) - .5) + .8 * (tn(x, y, 8, 8, 93) - .5) - .06 * y
    if y == 5:
        v -= 2.5
    if u in (1, 2, 125, 126):
        return T("char", .5 if u in (1, 126) else -.3)
    v += -1.3 if c == 0 else .7 if c == 1 else 0                     # a cell wall behind every tile
    if y == 17:
        v -= 1.6                                                    # one pour of the slip form to the next
    elif y == 18:
        v += .7
    if h01(x, 5, 94) > .86:
        v -= .8 * (1 - abs(y - 12) / 20)
    if y > 18 and tn(x, y, 8, 8, 95) > .55 - .012 * (y - 18):       # what the liquid leaves on it
        v -= 1.6
    return T("caisson", v)


def marks(f):
    for k in (0, 1):
        X = 128 * k
        letters(f, "8", X + 42, 7, "stencil", .4), letters(f, "6", X + 42, 13, "stencil", -.2)
        for y in (7, 10, 13, 16):
            f.rect(X + 47, y, 4 if y in (7, 13) else 2, 1, T("stencil", 0))
        f.rect(X + 74, 7, 12, 9, T("char", .6))                     # the eye it was towed by
        f.rect(X + 74, 7, 12, 1, T("char", 1.8)), f.rect(X + 74, 15, 12, 1, T("char", -1.5))
        for a, b in ((75, 8), (84, 8), (75, 14), (84, 14)):
            f.set(X + a, b, T("steel", 1))
        for y in range(5):
            for x in range(6):
                r = math.hypot(x - 2.5, y - 2)
                if 1.4 < r < 3:
                    f.set(X + 77 + x, 9 + y, T("steel", .6 - .4 * y))
                elif r <= 1.4:
                    f.set(X + 77 + x, 9 + y, T("ink", 0))


def caisson_lip(x, y):
    """Steel nosing in two-tile lengths, countersunk bolts."""
    u = x % 64
    v = (-1.3, .6, .2, .3, 1.7)[y]
    if u == 0:
        v = -2.6
    elif u in (6, 22, 40, 56) and y == 2:
        v = -2
    return T("char", v + (.6 if h01(x // 4, y, 96) > .75 else 0))


# ---- ice platform: sea ice sawn in slabs, laid herringbone, dogged together ------------
def slab(x, y):
    """The slab at a texel: its corner, its size in 64 px, and the place within it."""
    i, j = x // 64, y // 64
    d = (i - j) % 4
    i0, j0, w, h = ((i, j, 2, 1), (i - 1, j, 2, 1), (i, j - 1, 1, 2), (i, j, 1, 2))[d]
    return i0 % 4, j0 % 4, w, h, (x - i0 * 64) % S, (y - j0 * 64) % S


def floe(q, x, y):
    i, j, w, h, a, b = slab(x, y)
    e = min(a, b, w * 64 - 1 - a, h * 64 - 1 - b)
    fine = h01(x + 256 * q, y, 101)
    drift = field(q, x, y, 128, 32, 102) * .7 + field(q, x, y, 32, 8, 103) * .3        # combed one way by the wind
    tone = 1.0 * (h01(i, j, 104) - .5) + 1.3 * (field(q, x, y, 32, 32, 105) - .5) + (.8 if fine > .94 else -.7 if fine < .07 else 0)
    if e == 0:
        return T("snow", -.9 + fine) if drift > .42 else T("floe", -3.2)
    if e == 1:
        tone += .9 if min(a, b) == 1 else -.9
    if drift + .14 * (fine - .5) + (.04 if e < 5 else 0) > .60:
        return T("snow", -1.6 + 5 * (drift - .60) + .8 * (fine - .5))
    tone += 6 * max(0, drift - .46)                                 # a dusting round the drifts
    return T("floe", tone)


def dogs(g, q):
    for k in range(7):                                              # healed cracks
        x, y = 30 + 196 * h01(q, k, 111), 30 + 196 * h01(q, k, 112)
        t = math.tau * h01(q, k, 113)
        for n in range(18 + int(40 * h01(q, k, 114))):
            if 1 < x < S - 2 and 1 < y < S - 2 and g.get(int(x), int(y))[0] == "floe":
                add(g, int(x), int(y), 1.3), add(g, int(x), int(y) + 1, -.6)
            t += .8 * (h01(n // 5 + 40 * k, q, 115) - .5) * (-1 if n // 5 % 2 else 1)
            x, y = x + math.cos(t), y + math.sin(t)
    for j in range(4):
        for i in range(4):
            d = (i - j) % 4
            if h01(i, j, 116) > .55:
                continue
            if d == 0:
                staple(g, i * 64 + 40, j * 64 + 64, True)
            elif d == 3:
                staple(g, i * 64 + 64, j * 64 + 88, False)


def staple(g, x, y, up):
    """A galvanised dog across a joint: two washer plates and the bar between."""
    def put(a, b, t, shadow=False):
        X, Y = ((x + a, y + b) if up else (x + b, y + a))
        X, Y = X % S, Y % S
        if shadow:
            add(g, X, Y, t)
        else:
            g.set(X, Y, t)
    for b in range(-8, 9):
        for a in range(-2, 3):
            plate, bar = abs(b) >= 4, abs(a) <= 0
            if plate or bar:
                edge = a == -2 or b in (-8, 4) if plate else False
                far = a == 2 or b in (-4, 8) if plate else False
                put(a, b, T("galv", .7 if edge else -1.1 if far else 0))
    for b in (-6, 6):
        put(0, b, T("ink", 1))


def floe_side(x, y):
    """Sawn face: snow, white ice, then darker and bluer; kerf marks down it."""
    u = x % 128
    if y < 2 + round(2.2 * tn(x, 0, 8, 8, 121)):
        return T("snow", .8 if y == 0 else -.6)
    if u in (0, 127) and y > 2:
        return T("deepice", -3)
    v = .8 * (h01(x // 2, 0, 122) - .5) + 1.2 * (tn(x, y * 2, 32, 16, 123) - .5) + (.8 if u == 1 else 0)
    band = 1.5 * (h01((y + round(2 * tn(x, 0, 64, 64, 124))) // 3, 0, 125) - .5)
    k = y + 3 * (tn(x, 0, 16, 16, 126) - .5) + 2 * (h01(x // 2, y // 2, 127) - .5)
    return T("floe", v + band + .6 - .2 * y) if k < 11 else T("deepice", v + band + 2.6 - .17 * y)


def pins(f):
    for X in (9, 119, 137, 247):                                    # rods through the slab, a washer plate on the end
        f.rect(X - 2, 6, 5, 5, T("galv", 0)), f.rect(X - 2, 6, 5, 1, T("galv", 1.3)), f.rect(X - 2, 10, 5, 1, T("galv", -1.6))
        f.set(X, 8, T("ink", 1))


def floe_lip(x, y):
    """A crust of blown snow along the sawn arris, with bites out of it."""
    n = tn(x, 0, 16, 16, 131) * .6 + tn(x, 0, 4, 4, 132) * .4
    if y < 6 - 6.5 * n or (y == 5 and tn(x, 0, 8, 8, 133) > .62):
        return None
    return T("snow", (1.6 if y >= 4 else .3) - (1.2 if y < 7 - 6.5 * n else 0) + .8 * (h01(x, y, 134) - .5))


# ---- space platform: aluminium deck panels on a truss ----------------------------------
def layout(q):
    """Panels of one, two and four tiles filling a field, the same every time."""
    if q in _PLAN:
        return _PLAN[q]
    of = {}
    if q in GRATED:                                                 # a single panel for the grating
        of[GRATED[q]] = (*GRATED[q], 1, 1)
    for j in range(8):
        for i in range(8):
            if (i, j) in of:
                continue
            r = h01(i + 9 * q, j, 141)
            for w, h in ((2, 2), (2, 1), (1, 2), (1, 1)) if r < .55 else ((2, 1), (1, 1)) if r < .8 else ((1, 2), (1, 1)):
                c = [(i + a, j + b) for a in range(w) for b in range(h)]
                if all(a < 8 and b < 8 and (a, b) not in of for a, b in c):
                    of.update(dict.fromkeys(c, (i, j, w, h)))
                    break
    return _PLAN.setdefault(q, of)

_PLAN, GRATED = {}, {0: (5, 2), 3: (2, 5)}


def deck(q, x, y):
    i, j, w, h = layout(q)[x // P, y // P]
    a, b, W, D = x - i * P, y - j * P, w * P, h * P
    e = min(a, b, W - 1 - a, D - 1 - b)
    k = h01(i + 8 * q, j, 142)
    if e == 0:
        return T("deck", -4)
    run = (a, b) if h > w or (w == h and k < .5) else (b, a)          # which way it was rolled
    v = 1.6 * (k - .5) + .9 * (h01(run[0], i + 8 * j + 64 * q, 143) - .5) + .9 * (field(q, x, y, 32, 32, 144) - .5)
    if e == 1:
        v += 1.7 if a == 1 or b == 1 else -.9
    elif 4 <= e:
        v -= .5 + (0 if e > 4 else 1.1)                             # the field inside the frame, pressed for grip
        if (a + 2 * (b // 3 % 2)) % 4 == 0 and b % 3 == 0:
            v += 1.0
    if e in (2, 3) and (a % P in (3, 28) and b in (2, 3, D - 3, D - 4) and b in (2, D - 3) or b % P in (3, 28) and a in (2, W - 3)):
        v = -3
    return T("deck", v)


def sockets(g, q):
    for (i, j, w, h) in sorted(set(layout(q).values())):
        k = h01(i + 8 * q, j, 145)
        X, Y = i * P, j * P
        if GRATED.get(q) == (i, j):                                   # a grating, for the lines below
            for y in range(5, 27):
                for x in range(5, 27):
                    g.set(X + x, Y + y, T("deck", -2.5) if y % 4 == 1 else T("ink", 1) if x % 3 else T("graphite", 1))
        elif (w, h) == (2, 2) and k < .55:                            # a tie-down socket, flush
            for y in range(28, 36):
                for x in range(26, 38):
                    e = min(x - 26, y - 28, 37 - x, 35 - y)
                    if e or (x not in (26, 37) or y not in (28, 35)):
                        g.set(X + x, Y + y, T("alu", .3 if y in (28, 35) else -.4) if e == 0 else T("alu", .6) if y in (31, 32) and 28 <= x < 36 else T("ink", 1))


def deck_lip(x, y):
    """A worn yellow line, black grip, the bright edge of the last extrusion."""
    u = x % P
    if y < 2:
        return T("safety", -.4 - .9 * (h01(x, y, 151) > .72)) if 2 <= u < 30 else None
    if u == 0:
        return T("ink", 0)
    return T("graphite", 1.4 if (x + y) % 3 else .4) if y < 4 else T("alu", (.4, 1.6)[y - 4] - (1.8 if y == 4 and u % 8 == 4 else 0))


def truss(x, y):
    """The rim, seen from outside: an edge beam, open lacing with a wrapped line
    running behind it, a bottom chord. One bay to a tile, the diagonals in pairs."""
    u, t = x % P, x // P
    if y < 6:
        v = (1.7, .7, .1, 0, .2, -1.2)[y]
        return T("alu", v - (1.6 if u in (0, 31) else 0) + (1.0 if y == 3 and u % 8 == 4 else 0))
    if y >= 28:
        return T("alu", (1.1, .3, 0, -1.2)[y - 28] - (.9 if u in (0, 31) else 0))
    if u < 2 or u > 29:
        return T("alu", .5 if u in (1, 31) else -.2)
    c = min(u, 31 - u) + min(y - 6, 27 - y)
    s = (y - 6) * 27 / 21 + 2                                       # where the diagonal is on this row
    d = (u if t % 2 else 31 - u) - s
    if abs(d) < 2.2:
        return T("alu", .9 if (d > .7) == bool(t % 2) else 0)
    if c < 5:
        return T("graphite", 1.6 if c < 4 else .4)
    if 9 <= y < 13:
        return T("foil", (1.0, .4, -.4, -1.4)[y - 9] + 1.2 * (h01(x // 2, y, 161) - .5)) if u % 16 not in (7, 8) else T("graphite", .6)
    return None


def lamps(f):
    for t in (1, 5):
        X = t * P + 12
        f.rect(X, 1, 8, 4, T("graphite", 0))
        for y in (2, 3):
            for x in range(2, 6):
                f.set(X + x, y, ("sodium", 2 if x in (3, 4) else 1, 1))


def belly(x, y):
    """The deck from below: black ribs between alu stringers, a blanket here and there."""
    a, b = x % P, y % P
    if a in (0, 1, 30, 31) or b in (0, 1, 30, 31):
        return T("alu", -1.3 if a in (0, 31) or b in (0, 31) else -.4)
    if h01(x // P, y // P, 171) > .72 and 4 <= a < 28 and 4 <= b < 28:
        return T("foil", -.4 + 1.6 * (tn(x, y, 4, 4, 172, 128, 128) - .5) - (1 if a in (4, 27) or b in (4, 27) else 0))
    if abs(a - b) < 2:
        return T("alu", -.9)
    return T("graphite", 1.2 if b % 6 == 2 else .2)


def lattice(x, y):
    """The bottom of the rim's box truss."""
    a, b = x % P, y % P
    e = min(a, b, 31 - a, 31 - b)
    d = a - b if (x // P + y // P) % 2 else a + b - 31
    if e < 3 or abs(d) < 2:
        return T("alu", (-1.2, .2, -.4)[e] if e < 3 else -.3)
    return T("graphite", .8) if min(a, 31 - a) + min(b, 31 - b) < 8 else None


# ---- the sheets --------------------------------------------------------------------------
# lip: how many rows, how many of them hang outside; side: how far it stands above the top
SPEC = {
    "landfill": dict(lip=(12, 3), verge=(12, 9), proud=0),
    "foundation": dict(lip=(5, 0), corner="char", proud=1),
    "ice-platform": dict(lip=(6, 0), proud=0),
    "space-platform-foundation": dict(lip=(6, 0), corner="alu", proud=1),
}
_SHEETS = {}


def ends(h, fn, after=None, turn=True):
    """A lip four times over: plain, its left end turning a corner, its right end, both.
    Only the strips of east and west sides turn; north and south ones stop short of them."""
    f = Face(S, 4 * h, pal=PALETTE)
    for k in range(4):
        g = Face(S, h, pal=PALETTE)
        for y in range(h):
            for x in range(S):
                u, t = x % P, x - x % P
                e = min(u if k & 1 else P, P - 1 - u if k & 2 else P)
                g.px[y][x] = fn(t + 9 + e, h - 1 - min(e, h - 1 - y)) if turn and e < h else fn(x, y)
        if after:
            after(g)
        f.px[k * h:k * h + h] = g.px
    _round(f)
    return f


def corner(m, w):
    """Fills the notch where two lips meet round an inside corner. Outside is bottom right."""
    return strip(w, lambda x, y: T(m, 1.6 if x == w - 1 and y == w - 1 else .4 if x and y else -1.2), w=w)


def sheets(name):
    if name not in _SHEETS:
        s, k = SPEC[name], {}
        if name == "landfill":
            k = {"top": fields(spoil, rolled), "side": strip(H, landfill_side, boulders), "lip": ends(12, landfill_lip, lip_stones, False), "verge": ends(12, landfill_verge, None, False)}
        elif name == "foundation":
            k = {"top": fields(caisson, lids), "side": strip(H + 1, caisson_side, marks), "lip": ends(5, caisson_lip)}
        elif name == "ice-platform":
            k = {"top": fields(floe, dogs), "side": strip(H, floe_side, pins), "lip": ends(6, floe_lip)}
        else:
            k = {"top": fields(deck, sockets), "side": strip(H, truss, lamps), "lip": ends(6, deck_lip), "under": strip(128, belly, w=128), "rim": strip(64, lattice, w=64)}
        if "corner" in s:
            k["corner"] = corner(s["corner"], s["lip"][0])
        _SHEETS[name] = k
    return _SHEETS[name]


# ---- one-tile models --------------------------------------------------------------------
def cut(f, x, y=0):
    return Paint(lambda g: setattr(g, "px", f.crop(x, y, g.w, g.h).px))


def turned(f, x, side, w, a, b, k=0):
    """Columns a to b of a lip's tile, version k, turned so that its outside faces `side`."""
    def fn(g):
        s = f.crop(x, k * w, P, w).px
        for j in range(g.h):
            for i in range(g.w):
                u, v = {"south": (a + i, j), "north": (P - 1 - (a + i), w - 1 - j), "east": (P - 1 - (a + j), i), "west": (a + j, w - 1 - i)}[side]
                g.px[j][i] = s[v][u]
    return Paint(fn)


def tile(name):
    s, k = SPEC[name], sheets(name)
    top = H + s["proud"]
    m = Model(name, (1, 1), "joined8", res=32, contact=0, overhang=name == "landfill")
    m.part("top").box((0, 0, 0), (P, H, P), cut(k["top"], 0), only=("up",), solid=False).raw = True
    codes, space = range(512 if "verge" in s else 256), "under" in k
    if space:
        m.part("under").box((0, H - 5, 0), (P, H, P), cut(k["under"], 0), only=("down",), solid=False).raw = True
        opened = lambda c: 4 - bin(c & 15).count("1")
        m.part("rim", shapes=[c for c in codes if opened(c)]).box((0, 1, 0), (P, 4, P), cut(k["rim"], 0), only=("down",), solid=False).raw = True
        m.part("rim_top", shapes=[c for c in codes if opened(c) in (1, 2, 4)]).box((0, 1, 0), (P, 4, P), cut(k["rim"], 0), only=("up",), solid=False).raw = True
    for side, bit in SIDES:
        at = {"north": 7, "east": 7, "south": 0, "west": 0}[side] * P
        lo = 1 if space else 0
        m.part("side_" + side, shapes=[c for c in codes if not c & (bit | LAND)]).box((0, lo, 0), (P, top, P), cut(k["side"], at), only=(side,), solid=False).raw = True
        if space:                                                    # the truss from behind, up to the underside; a tile on its own goes without
            back = {"north": "south", "south": "north", "east": "west", "west": "east"}[side]
            def behind(g, x=at, f=k["side"]):
                g.px = [r[::-1] for r in f.crop(x, 6, g.w, g.h).px]
            # the face that looks inwards of a slab one pixel in from the side
            far = {"south": ((0, 1, P - 1), (P, 27, P)), "north": ((0, 1, 0), (P, 27, 1)), "east": ((P - 1, 1, 0), (P, 27, P)), "west": ((0, 1, 0), (1, 27, P))}[side]
            m.part("back_" + side, shapes=[c for c in codes if not c & bit and opened(c) < 4]).box(*far, Paint(behind), only=(back,), solid=False).raw = True
        for kind in ("lip", "verge"):
            if kind not in s:
                continue
            w, out = s[kind]
            here = [c for c in codes if not c & bit and bool(c & LAND) == (kind == "verge")]
            d = w - out
            for lo_, hi_ in ((0, 0), (1, 0), (0, 1), (1, 1)):        # is the side at its west or north end open too, and at its east or south end?
                before, after = (8, 2) if side in ("north", "south") else (1, 4)
                on = [c for c in here if (not c & before, not c & after) == (bool(lo_), bool(hi_))]
                if side in ("north", "south"):
                    a, b, v = d * lo_, P - d * hi_, 0
                    x0, z0, x1, z1 = (a, P - d, b, P + out) if side == "south" else (a, -out, b, d)
                else:                                                # an east strip runs north, a west one south
                    a, b, v = 0, P, (hi_ + 2 * lo_ if side == "east" else lo_ + 2 * hi_)
                    x0, z0, x1, z1 = (P - d, 0, P + out, P) if side == "east" else (-out, 0, d, P)
                m.part("%s_%s_%d%d" % (kind, side, lo_, hi_), shapes=on).box((x0, H, z0), (x1, H + 1, z1), turned(k[kind], at, side, w, a, b, v), only=("up",), solid=False).raw = True
    if "corner" in k:
        w = s["lip"][0]
        for c, bit, ns, ew in CORNERS:
            x, z = (P - w if ew == 2 else 0), (P - w if ns == 4 else 0)
            def fn(g, f=k["corner"], fx=ew == 8, fz=ns == 1):
                for j in range(g.h):
                    for i in range(g.w):
                        g.px[j][i] = f.px[g.h - 1 - j if fz else j][g.w - 1 - i if fx else i]
            m.part("corner_" + c, shapes=[q for q in codes if q & ns and q & ew and not q & bit]).box((x, H, z), (x + w, H + 1, z + w), Paint(fn), only=("up",), solid=False).raw = True
    return m


MODELS = {
    "landfill": lambda: tile("landfill"),
    "foundation": lambda: tile("foundation"),
    "ice-platform": lambda: tile("ice-platform"),
    "space-platform-foundation": lambda: tile("space-platform-foundation"),
}

SHEETS = {
    "landfill": lambda: sheets("landfill"),
    "foundation": lambda: sheets("foundation"),
    "ice-platform": lambda: sheets("ice-platform"),
    "space-platform-foundation": lambda: sheets("space-platform-foundation"),
}
