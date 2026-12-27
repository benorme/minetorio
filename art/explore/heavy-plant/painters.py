"""Heavy Plant surfaces, marks and the wear pass.

A surface is a Paint for one face. Materials are named in palette.py; BASE is
the tone a flat sheet of each starts from. Rules from the bible: detail uses
adjacent tones only; full contrast is kept for tier bars, hazard marks and
lamps; wear is placed by era, in `finish`.
"""
from kit.model import DIRS, SIDES
from kit.paint import Paint, at, diagonal, emit, glyph, hash_, hole, rect, solid
from palette import BASE

NOTHING = Paint(lambda f: None)


def T(m, d=0):
    return (m, max(0, BASE[m] + d))


def flat(m, d=0):
    return solid(*T(m, d))


def speckle(d=1, amount=7, seed=0):
    """Single texels moved `d` tones: the grain of a casting."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if hash_(x, y, f.w * 31 + f.h, seed) % amount == 0:
                    f.step(x, y, d)
    return Paint(fn)


def patches(d=-1, amount=11, size=2, seed=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if hash_(x // size, y // size, f.w * 31 + f.h, seed) % amount == 0:
                    f.step(x, y, d)
    return Paint(fn)


def vseams(m, every=10, d=-1, x0=None):
    """Vertical joint lines about `every` apart."""
    def fn(f):
        n = max(1, round(f.w / every))
        for i in range(1, n):
            f.rect(i * f.w // n, 0, 1, f.h, T(m, d))
    return Paint(fn)


def hseams(m, every=7, d=-1):
    def fn(f):
        n = max(1, round(f.h / every))
        for i in range(1, n):
            f.rect(0, i * f.h // n, f.w, 1, T(m, d))
    return Paint(fn)


# ---- construction, by era ----------------------------------------------------
def rivets(pitch=3, d=1, rows=True, cols=False):
    """Single light texels one in from the edges."""
    def fn(f):
        if f.w < 6 or f.h < 5:
            return
        if rows:
            for x in range(1, f.w - 1, pitch):
                f.step(x, 1, d), f.step(x, f.h - 2, d)
        if cols:
            for y in range(1, f.h - 1, pitch):
                f.step(1, y, d), f.step(f.w - 2, y, d)
    return Paint(fn)


def cast(m, d=0, riv=True):
    """Early: paint on cast iron, riveted."""
    return flat(m, d) + patches(-1, 41, 2, 3) + (rivets() if riv else NOTHING)


def iron(d=0):
    """Bare cast iron."""
    return flat("cast", d) + speckle(1, 23)


def plate(m, d=0, seam=10):
    """Middle: paint on welded plate."""
    return flat(m, d) + patches(-1, 37, 2) + (vseams(m, seam, d - 1) if seam else NOTHING)


def ribbed(m, d=0, every=6):
    """Welded plate with a stiffener rib (light and shade pair) every few texels."""
    def fn(f):
        n = max(1, round(f.w / every))
        for i in range(1, n):
            x = i * f.w // n
            f.rect(x - 1, 0, 1, f.h, T(m, d + 1)), f.rect(x, 0, 1, f.h, T(m, d - 1))
    return flat(m, d) + patches(-1, 37, 2) + Paint(fn)


def moulded(m, d=0, gap=11, horizontal=False):
    """Late: dead-flat moulded panels with shadow-gap joints."""
    def fn(f):
        L = f.h if horizontal else f.w
        n = max(1, round(L / gap)) if gap else 1
        for i in range(1, n):
            k = i * L // n
            f.rect(0 if horizontal else k, k if horizontal else 0, f.w if horizontal else 1, 1 if horizontal else f.h, T(m, d - 2))
    return flat(m, d) + Paint(fn)


_BRUSH = (0, 0, 0, 1, 1, 1, 1, 2, 1, 0, 0, 0, 0, -1, 0, 0, 1, 1, 1, 0, 0, 0, 1, 1)


def stainless(d=0, along=False):
    """Brushed bands with one glint and one shade column."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("stainless", d + _BRUSH[((y if along else x) + 3) % len(_BRUSH)]))
    return Paint(fn)


def galv(d=0):
    return flat("galv", d) + patches(1, 3, 2, 1)


def bare(d=0, vertical=False, m="steel"):
    """Rubbed metal: light streaks along the direction of travel."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = (x, y) if vertical else (y, x)
                if hash_(a, b // 5, f.w + f.h, 3) % 4 == 0:
                    f.step(x, y, 1)
    return flat(m, d) + Paint(fn)


def concrete(d=0):
    return flat("concrete", d) + patches(-1, 7, 5, 2) + patches(1, 9, 4, 4)


def stonework(d=0, bw=8, bh=5):
    """Large dressed blocks, one tone each. Only the stone furnace is masonry."""
    def fn(f):
        for y in range(f.h):
            row = (f.h - 1 - y) // bh
            for x in range(f.w):
                xx = x + (bw // 2 if row % 2 else 0)
                if (f.h - 1 - y) % bh == bh - 1 or xx % bw == 0:
                    f.set(x, y, ("stone", 0))
                else:
                    k = hash_(xx // bw, row, 7)
                    t = T("stone", d + (0, 0, 1, -1, 0)[k % 5])
                    f.set(x, y, t)
                    if hash_(x, y, 9) % 17 == 0:
                        f.step(x, y, -1)
    return Paint(fn)


def firebrick(d=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                xx = x + (2 if (y // 3) % 2 else 0)
                f.set(x, y, ("firebrick", 0) if y % 3 == 2 or xx % 4 == 3 else T("firebrick", d + (hash_(xx // 4, y // 3, 5) % 3 == 0)))
    return Paint(fn)


def timber(d=0):
    def fn(f):
        for x in range(f.w):
            for y in range(f.h):
                f.set(x, y, T("timber", d + (0, -1, 0, 1)[hash_(x, y // 9, f.w, 2) % 4]))
    return Paint(fn)


def porcelain():
    def fn(f):
        for y in range(f.h):
            f.rect(0, y, f.w, 1, T("porcelain", 0 if y % 2 else -1))
        f.rect(0, 0, 1, f.h, T("porcelain", 1))
    return Paint(fn)


def glass(d=0):
    def fn(f):
        f.rect(0, 0, f.w, f.h, T("glass", d - 1))
        for y in range(f.h):
            for x in range(f.w):
                if 0 <= (x + y * 2) % 14 < 4:
                    f.set(x, y, T("glass", d))
        f.set(min(f.w - 1, 2), 0, T("glass", 2))
    return Paint(fn)


def chequer(m, d=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if (x % 4 == 0 and y % 4 == 0) or (x % 4 == 2 and y % 4 == 2):
                    f.step(x, y, 1)
    return flat(m, d) + Paint(fn)


def grating(m="galv", d=-1):
    return Paint(lambda f: [f.set(x, y, T(m, d + (x + y) % 2)) for y in range(f.h) for x in range(f.w)])


def rows(m, tones, d=0):
    """Tones repeated one texel each down the face: louvres, rollers, fins."""
    return Paint(lambda f: [f.rect(0, y, f.w, 1, T(m, d + tones[y % len(tones)])) for y in range(f.h)])


def cols(m, tones, d=0):
    return Paint(lambda f: [f.rect(x, 0, 1, f.h, T(m, d + tones[x % len(tones)])) for x in range(f.w)])


def louvre(x, y, w, h, m="charcoal", d=0):
    return at(x, y, w, h, rows(m, (-2, 0), d))


def strapped(m, every=8, d=0, vertical=False):
    """Cladding with a strap line every few texels."""
    def fn(f):
        for k in range((f.w if vertical else f.h)):
            if k % every == every - 1:
                f.rect(k if vertical else 0, 0 if vertical else k, 1 if vertical else f.w, f.h if vertical else 1, T(m, d - 1))
    return flat(m, d) + Paint(fn)


def courses(m, h=7, d=0, foot=None):
    """Tank shell: welded plate courses (horizontal lines only), an optional dark bottom course."""
    def fn(f):
        for y in range(f.h):
            c, k = (f.h - 1 - y) // h, (f.h - 1 - y) % h
            if foot and c == 0:
                f.rect(0, y, f.w, 1, T(foot, 1 if k == h - 1 else 0))
            elif k == h - 1:
                f.rect(0, y, f.w, 1, T(m, d - 1))
    return flat(m, d) + Paint(fn)


# ---- marks ---------------------------------------------------------------------
def bars(n, m="stencil", x=2, y=2, w=2, h=5):
    """Tier: a count of stencilled bars."""
    def fn(f):
        X = x if x >= 0 else f.w + x - (3 * n - 1) + 1
        Y = y if y >= 0 else f.h + y - h + 1
        for i in range(n):
            f.rect(X + i * (w + 1), Y, w, h, T(m))
    return Paint(fn)


def hazard(x, y, w, h, s=2):
    return at(x, y, w, h, diagonal(("safety", 2), ("ink", 0), s))


def placard(x, y):
    return glyph([".#.", "###", ".#."], "safety", 2, x, y) + rect(x + 1 if x is not None and x >= 0 else x, y + 1 if y is not None and y >= 0 else y, 1, 1, "ink", 0)


def lamp(x, y, m, tone=0, w=1, h=1):
    return emit(rect(x, y, w, h, m, tone))


def px(x, y, m, d=0, w=1, h=1):
    return Paint(lambda f: f.rect(x if x >= 0 else f.w + x, y if y >= 0 else f.h + y, w, h, T(m, d)))


# ---- cut-out drawings on thin boxes ------------------------------------------------
def ladder(m="safety", d=0, pitch=3):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T(m, d) if x in (0, f.w - 1) or y % pitch == 1 else None)
    return Paint(fn)


def railing(m="safety", d=0, post=6):
    """Handrail seen from the side: top rail, knee rail, posts."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                on = y == 0 or (f.h >= 5 and y == f.h // 2) or x % post == 0 or x == f.w - 1
                f.set(x, y, T(m, d) if on else None)
    return Paint(fn)


def xbrace(m, d=0, panel=None):
    """Lattice between two legs: struts and crossed diagonals."""
    def fn(f):
        ph = panel or max(4, round(f.h / max(1, round(f.h / (f.w * 1.5)))))
        for y in range(f.h):
            k = y % ph
            for x in range(f.w):
                u = k * (f.w - 1) / max(1, ph - 1)
                on = k == 0 or abs(x - u) < .75 or abs((f.w - 1 - x) - u) < .75
                f.set(x, y, T(m, d) if on else None)
    return Paint(fn)


def spokes(m, d=0, rim=3, hub=3, n=4):
    """A wheel face: rim, hub and spokes, open between."""
    def fn(f):
        c, R = (f.w - 1) / 2, f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r = (dx * dx + dy * dy) ** .5
                if r > R:
                    continue
                on = r >= R - rim or r <= hub or abs(dx) < 1 or abs(dy) < 1 or (n == 8 and abs(abs(dx) - abs(dy)) < 1)
                f.set(x, y, (T(m, d + 1) if r >= R - 1 else T(m, d)) if on else None)
    return Paint(fn)


def fan(m="steel", d=-1):
    def fn(f):
        c = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x - c, y - c
                r = (dx * dx + dy * dy) ** .5
                on = r <= 1.5 or (r <= f.w / 2 and (dx * dy > 0) == (abs(dx) > abs(dy)))
                f.set(x, y, T(m, d) if on else None)
    return Paint(fn)


# ---- the wear pass -------------------------------------------------------------------
EARLY, MIDDLE, LATE = 0, 1, 2
ERA = {"transport-belt": EARLY, "inserter": EARLY, "assembling-machine-1": EARLY, "stone-furnace": EARLY, "small-electric-pole": EARLY,
       "express-transport-belt": LATE, "assembling-machine-3": LATE, "lab": LATE, "beacon": LATE}
PAINT = {"blue", "oxide", "yellow", "orange", "green", "kiosk"}
DARK = {"charcoal", "cast", "rubber", "graphite", "stone", "timber"}
_VOX, _PART = {}, {}


def _vox(model, box):
    """Solid voxels around a box, for telling a free edge from a flush joint."""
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


def finish(f, d, pos, model, box):
    """Edge light, foot shade, and wear by era. Runs on every face."""
    if getattr(box, "raw", False):
        return
    era = ERA.get(model.name, MIDDLE)
    wall = model.name == "stone-wall"
    side = d in SIDES
    n = DIRS[d][0]
    if side and f.h >= 4 and f.w >= 2 and not getattr(box, "noedge", False):
        vox = _vox(model, box)
        for i in range(f.w):
            x, y, z = pos(i, 0)
            if (x, y + 1, z) not in vox and (x + n[0], y + 1, z + n[2]) not in vox:
                f.step(i, 0, 1)
            x, y, z = pos(i, f.h - 1)
            if (x, y - 1, z) not in vox and f.h >= 5:
                f.step(i, f.h - 1, -1)
    if wall:
        for j in range(f.h):
            for i in range(f.w):
                x, y, z = pos(i, j)
                a = x if d in ("north", "south") else z
                if side:
                    if a % 8 == 3 and y in (6, 11, 16):
                        f.step(i, j, -3)                        # formwork tie holes
                    elif y == 9 and hash_(a // 3, 2) % 4:
                        f.step(i, j, -1)                        # pour line, broken
                    elif y < 2 or (y == 2 and hash_(a, 5) % 2):
                        f.step(i, j, -2)                        # damp at the base
                    elif y in (17, 18) and hash_(a, y, 3) % 9 == 0:
                        f.step(i, j, -1)                        # drips under the top edge
        return
    if box.glow or box.rot and era == LATE:
        return
    big = f.w >= 4 and f.h >= 4
    rusty = model.footprint != (1, 1)                           # nothing that repeats by the thousand
    for j in range(f.h):
        for i in range(f.w):
            t = f.get(i, j)
            if not t or len(t) > 2:
                continue
            x, y, z = pos(i, j)
            m = t[0]
            h = hash_(x, y * 7 + z, z, DIRS[d][1] + 11)
            edge = i in (0, f.w - 1) or j == 0
            if era != LATE and m in PAINT and big and edge and d != "down":
                if h % (14 if era == EARLY else 23) == 0:       # paint worn off the edges
                    f.set(i, j, ("cast", 3) if era == EARLY else ("steel", 1))
                    continue
            if side and y < 2 and not box.rot:
                if m in DARK and h % 3 == 0:
                    f.step(i, j, 1)                             # dust on the lowest two rows
                elif m not in DARK and m not in PAINT and y < 1 and h % 2:
                    f.step(i, j, -1)
            if era != LATE and rusty and m in ("charcoal", "cast") and (y < 3 or d == "up") and h % (89 if d == "up" else 43) == 7 and not box.rot:
                f.set(i, j, ("oxide", 1))                       # rust specks where water sits
