"""Surfaces and marks for Brutalist Works.

Painters here draw one face. Marks that must line up from box to box (board
joints, panel joints, tie holes) and all wear are added afterwards in `finish`,
which works in model space and knows the model's era.
"""
from kit.paint import Paint, at, bevel, emit, frame, hash_, hole, pos, rect, ribs, seams, solid   # noqa: F401

CONC = {"e": "board", "m": "precast", "l": "white"}             # concrete by era
ERA = {}                                                        # model name -> "e", "m" or "l"
SIDES = ("north", "south", "east", "west")
ENAMEL = ("blue", "red", "yellow", "green", "verdigris", "orange")
NONE = Paint(lambda f: None)


# ---- masses -----------------------------------------------------------------------
def mass(p, lo, hi, m, base=2, **kw):
    """A plain mass: flat faces with a lit top edge and a dark foot."""
    kw.setdefault("up", solid(m, base))
    kw.setdefault("down", solid(m, max(0, base - 1)))
    return p.box(lo, hi, bevel(m, base), **kw)


def plinth_side(m, base=2):
    """Plinth edge: lit top row, shadow gap along the ground."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, base))
        if f.h >= 3:
            f.rect(0, 0, f.w, 1, (m, base + 1))
        f.rect(0, f.h - 1, f.w, 1, ("void", 1))
    return Paint(fn)


def plinth(p, lo, hi, m, base=2, **kw):
    kw.setdefault("up", solid(m, base))
    return p.box(lo, hi, plinth_side(m, base), **kw)


# ---- marks ------------------------------------------------------------------------
def lit(x, y, w, h, light="sodium", tone=1):
    return emit(rect(x, y, w, h, light, tone))


def slots(n, x, y, w=2, h=5, gap=1, light="sodium", across=True, tone=1):
    """Tier slots: n lit bars in one black reveal. They are the status light."""
    def fn(f):
        span = n * w + (n - 1) * gap
        W, H = (span, h) if across else (h, span)
        X, Y = pos(x, W, f.w), pos(y, H, f.h)
        f.rect(X - 1, Y - 1, W + 2, H + 2, ("void", 0))
        for k in range(n):
            o = k * (w + gap)
            f.rect(X + (o if across else 0), Y + (0 if across else o), w if across else h, h if across else w, (light, tone, 1))
    return Paint(fn)


def reveal(x, y, w, h, light=None, tone=0):
    """A deep opening, painted: black, with an optional lamp strip inside."""
    p = rect(x, y, w, h, "void", 0)
    if light:
        def fn(f):
            X, Y = pos(x, w, f.w), pos(y, h, f.h)
            if w >= h:
                f.rect(X + 1, Y + h // 2, w - 2, 1, (light, tone, 1))
            else:
                f.rect(X + w // 2, Y + 1, 1, h - 2, (light, tone, 1))
        p = p + Paint(fn)
    return p


def panel(m, colour, base=2, top=1, foot=2, inset=2):
    """A concrete face with one flat enamel field let into it."""
    def fn(f):
        bevel(m, base)(f)
        x0, y0, w, h = inset, top, f.w - 2 * inset, f.h - top - foot
        if w > 0 and h > 0:
            f.rect(x0, y0, w, h, (colour, 1))
            f.rect(x0, y0, w, 1, (colour, 2))
            if h >= 3:
                f.rect(x0, y0 + h - 1, w, 1, (colour, 0))
    return Paint(fn)


def louvre(x, y, w, h, m="steel", tones=(0, 1)):
    return at(x, y, w, h, ribs(m, tones, vertical=True))


def glass(m="glass", glint=True):
    """Dark glass: lighter along the top and left, one short glint."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, 0))
        f.rect(0, 0, f.w, 1, (m, 1))
        f.rect(0, 0, 1, f.h, (m, 1))
        if glint and f.w >= 8 and f.h >= 4:
            f.rect(f.w // 4, 1, 3, 1, (m, 2))
    return Paint(fn)


def rings(m, base=1, every=8, off=0, seam=None):
    """A shell with a seam every few rows: plate rings on a tank (darker), or
    hoops on a vessel (`seam` is their texel)."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, base))
        f.rect(0, 0, f.w, 1, (m, base + 1))
        for y in range(1, f.h - 1):
            if (y + off) % every == every - 1:
                f.rect(0, y, f.w, 1, seam or (m, max(0, base - 1)))
    return Paint(fn)


def stack_rows(rows):
    """Rows painted top to bottom from a list of texels; the last repeats."""
    def fn(f):
        for y in range(f.h):
            f.rect(0, y, f.w, 1, rows[min(y, len(rows) - 1)])
    return Paint(fn)


def soot(x, w, strength=1):
    """Soot rising from an opening below: heaviest at the bottom, thinning upward."""
    def fn(f):
        for j in range(f.h):
            up = f.h - 1 - j                       # rows above the bottom
            for i in range(max(0, x - 1), min(f.w, x + w + 1)):
                edge = i < x or i >= x + w
                if up < 3 * strength - (2 if edge else 0) or (up < 5 * strength and not edge and hash_(i, j, 31) % 3 == 0):
                    f.step(i, j, -1)
    return Paint(fn)


# ---- the last pass: joints and wear, in model space ---------------------------------
def finish(face, d, pos_of, model, box):
    era = ERA.get(model.name, "m")
    vert = d in SIDES
    long_x = box.hi[0] - box.lo[0] >= box.hi[2] - box.lo[2]
    seed = sum(map(ord, model.name))
    for j in range(face.h):
        for i in range(face.w):
            t = face.px[j][i]
            if not t or len(t) > 2:
                continue
            m, tone = t
            x, y, z = pos_of(i, j)
            u = x if d in ("north", "south") else z
            inner = 0 < j < face.h - 1
            if m == "board":
                if vert:
                    if y % 8 == 7 and inner:
                        tone -= 1                                           # lift line: one pour on the next
                    elif face.w >= 8 and face.h >= 7 and u % 8 == 4 and y % 8 == 3 and inner:
                        tone = 0                                            # formwork tie hole
                    elif j == face.h - 2 and face.h >= 6 and hash_(u // 3, x + z, seed) % 3 == 0:
                        tone -= 1                                           # damp along the foot
                elif d == "up" and face.w >= 10 and face.h >= 10:
                    if (z if long_x else x) % 16 == 0 and 0 < (j if long_x else i) < (face.h if long_x else face.w) - 1:
                        tone -= 1                                           # day joint in a slab
            elif m in ("precast", "white"):
                if vert:
                    if u % 16 == 0 and 0 < i < face.w - 1 and face.w >= 12:
                        tone -= 1                                           # panel joint
                elif d == "up" and face.w >= 12 and face.h >= 12:
                    if (x % 16 == 0 and 0 < i < face.w - 1) or (z % 16 == 0 and 0 < j < face.h - 1):
                        tone -= 1
            elif m in ENAMEL:
                edge = any((q is None) or q[0] != m for q in (face.get(i - 1, j), face.get(i + 1, j), face.get(i, j - 1), face.get(i, j + 1)))
                if era == "e":
                    if vert and y % 8 == 7 and inner and not edge:
                        tone -= 1                                           # the lift line shows through the paint
                    if edge and face.w * face.h >= 40 and hash_(x, y, z, seed) % 7 == 0:
                        m, tone = "board", 2                                # paint bitten back to concrete
                elif era == "m":
                    if vert and u % 8 == 0 and inner and not edge and face.w >= 12:
                        tone -= 1                                           # enamel panel joint
                    elif d == "up" and not edge and (z if long_x else x) % 16 == 0 and face.w >= 8 and face.h >= 8:
                        tone -= 1
                elif vert and j == 2 and face.h >= 6 and not edge:
                    tone += 1                                               # gloss
            elif m == "steel" and era == "e" and vert and y < 7:
                if j >= face.h - 2 and face.h >= 4 and hash_(x, y, z, seed) % 4 == 0:
                    m, tone = "rust", (1 if hash_(x, z, seed) % 2 else 0)   # rust at the feet
            if (m, tone) != t:
                face.px[j][i] = (m, model.pal.clamp(m, tone))
