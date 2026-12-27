"""Salvage Frontier surfaces: flat tones and edge lines. No dither, no speckle.

Face coordinates count from the top-left seen from outside. On an up face the
top row is north and the left column is west.
"""
from kit.paint import Paint, bevel, diagonal, disc, emit, glyph, hash_, pos, rect, solid      # noqa: F401

NONE = Paint(lambda f: None)


def plain(m, t=1):
    return solid(m, t)


def sheet(m, t=1, hi=1, lo=1):
    """Flat sheet: lighter along the top edge, darker along the bottom."""
    return bevel(m, t, hi, lo)


def px(x, y, m, t=1):
    return rect(x, y, 1, 1, m, t)


def lit(m, t=0):
    return solid(m, t)


def rows(m, tones):
    """One tone per row from the top; the last tone fills what is left."""
    def fn(f):
        for y in range(f.h):
            f.rect(0, y, f.w, 1, (m, tones[min(y, len(tones) - 1)]))
    return Paint(fn)


def cols(m, tones):
    def fn(f):
        for x in range(f.w):
            f.rect(x, 0, 1, f.h, (m, tones[min(x, len(tones) - 1)]))
    return Paint(fn)


def stripes(a, b, every=2, vertical=False, start=0):
    """Texel a on every `every`-th line, b between: rungs, louvres, fins, sheds."""
    def fn(f):
        for k in range(f.w if vertical else f.h):
            t = a if (k + start) % every == 0 else b
            f.rect(k if vertical else 0, 0 if vertical else k, 1 if vertical else f.w, f.h if vertical else 1, t)
    return Paint(fn)


# ---- plain structure -------------------------------------------------------------------
IRON = sheet("iron", 1)
IRON_D = sheet("iron", 0, 1, 0)
IRON_L = sheet("iron", 2)
ZINC = sheet("zinc", 1)
STEEL = sheet("zinc", 2)
GRAPHITE = sheet("graphite", 1, 2, 1)
GRAPHITE_L = sheet("graphite", 2, 1, 1)
CONCRETE = sheet("concrete", 1, 1, 1)
PAD = plain("concrete", 2)
GLASS = plain("glass", 0)
PORCELAIN = stripes(("porcelain", 1), ("porcelain", 2), 2, start=1)


def bolted(m="iron", t=1, pitch=4):
    """A rim with one row of bolt heads."""
    def fn(f):
        sheet(m, t)(f)
        if f.h >= 3 and f.w >= 6:
            for x in range(2, f.w - 1, pitch):
                f.set(x, f.h // 2, (m, t + 2))
    return Paint(fn)


def tube(m="zinc"):
    """Scaffold tube: a light line and a mid line along its length."""
    def fn(f):
        if f.w >= f.h:
            rows(m, [2, 1, 0] if f.h > 2 else [2, 1])(f)
        else:
            cols(m, [2, 1, 0] if f.w > 2 else [2, 1])(f)
    return Paint(fn)


def angle():
    """Bolted angle iron seen flat: one lit flange."""
    def fn(f):
        if f.w >= f.h:
            rows("iron", [2, 1])(f)
        else:
            cols("iron", [2, 1])(f)
    return Paint(fn)


def coupler():
    """Scaffold coupler: a dark block with one bolt head."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", 1))
        f.rect(0, 0, f.w, 1, ("iron", 2))
        if f.w >= 2 and f.h >= 3:
            f.set(f.w // 2, f.h // 2, ("iron", 3))
    return Paint(fn)


def timber(seed=0):
    """Long grain: two tones in strips of seven, running along the member."""
    def fn(f):
        horiz = f.w >= f.h
        L, T = (f.w, f.h) if horiz else (f.h, f.w)
        for t in range(T):
            off = hash_(seed, t, 3) % 7
            for k in range(L):
                tone = 2 if hash_(seed, t, (k + off) // 7, 5) % 3 == 0 else 1
                if horiz and T >= 3 and t == T - 1:
                    tone -= 1
                f.set(k if horiz else t, t if horiz else k, ("timber", tone))
    return Paint(fn)


TIMBER = timber()
TIMBER_END = sheet("timber", 1, 0, 1)


def cribbing():
    """Two crossed layers of timber: long grain over end grain."""
    def fn(f):
        for y in range(f.h):
            layer = y // 3
            for x in range(f.w):
                if layer % 2 == 0:
                    t = 2 if y % 3 == 0 else 1
                else:
                    t = 0 if x % 3 == 2 or y % 3 == 2 else 1
                f.set(x, y, ("timber", t))
    return Paint(fn)


def rubble(seed=0, cell=6):
    """Dry-laid fieldstone: irregular stones, no courses, clay in some joints."""
    ch = cell - 1

    def fn(f):
        def seed_at(i, j):
            return i * cell + 1 + hash_(seed, i, j, 1) % (cell - 1), j * ch + 1 + hash_(seed, i, j, 2) % (ch - 1)

        def owner(x, y):
            cx, cy = x // cell, y // ch
            best = None
            for j in (cy - 1, cy, cy + 1):
                for i in (cx - 1, cx, cx + 1):
                    sx, sy = seed_at(i, j)
                    d = (x - sx) ** 2 + ((y - sy) * 1.3) ** 2
                    if best is None or d < best[0]:
                        best = (d, i, j)
            return best[1], best[2]
        own = [[owner(x, y) for x in range(f.w + 1)] for y in range(f.h + 1)]
        for y in range(f.h):
            for x in range(f.w):
                o = own[y][x]
                if own[y][x + 1] != o or own[y + 1][x] != o:
                    f.set(x, y, ("clay", 0) if hash_(seed, o[0], o[1], 5) % 3 == 0 else ("stone", 0))
                else:
                    f.set(x, y, ("stone", (2, 2, 1, 2, 3, 1)[hash_(seed, o[0], o[1], 9) % 6]))
    return Paint(fn)


# ---- Wreck: hull plate and brushed paint -----------------------------------------------
def hull(seed=0, base=1, rivets=True):
    """Salvaged plate: two or three unequal plates, overlapped, riveted at the corners."""
    def fn(f):
        horiz = f.w >= f.h
        L, T = (f.w, f.h) if horiz else (f.h, f.w)
        if L >= 28:
            cuts = [round(L * (.30 + .04 * (hash_(seed, 1) % 3))), round(L * (.66 + .04 * (hash_(seed, 2) % 3)))]
        elif L >= 14:
            cuts = [round(L * (.40 + .07 * (hash_(seed, 3) % 3)))]
        else:
            cuts = []
        edges = [0, *cuts, L]
        for k in range(len(edges) - 1):
            a, b = edges[k], edges[k + 1]
            tone = base + (k + seed) % 2
            r = (a, 0, b - a, T) if horiz else (0, a, T, b - a)
            f.rect(*r, ("hull", tone))
            if horiz:
                if T >= 3:
                    f.rect(a, 0, b - a, 1, ("hull", tone + 1))
                    f.rect(a, T - 1, b - a, 1, ("hull", tone - 1))
                if k:
                    f.rect(a, 0, 1, T, ("hull", base - 1))
                if rivets and T >= 5 and b - a >= 6:
                    f.set(a + 2, 1, ("hull", 3)), f.set(b - 2, 1, ("hull", 3))
            else:
                if k:
                    f.rect(0, a, T, 1, ("hull", base - 1))
                elif T >= 3:
                    f.rect(0, 0, T, 1, ("hull", tone + 1))
                if rivets and T >= 5 and b - a >= 6:
                    f.set(1, a + 2, ("hull", 3)), f.set(T - 2, a + 2, ("hull", 3))
    return Paint(fn)


HULL = hull()


def livery(y, x0=0, x1=None):
    """A fragment of the ship's charcoal band, cut off dead at a plate edge."""
    return Paint(lambda f: f.rect(x0, y, (f.w if x1 is None else x1) - x0, 2, ("livery", 0)))


def brushed(m, under=None, bare=0, side="bottom", fade=.35, seed=0, lift=True):
    """Hand-brushed family paint over `under`. `bare` texels are left showing
    along `side` behind a ragged edge. `fade` is the share of the paint that
    has faded: a patch from the top-left, or everything but a patch at the
    bottom-right when it is over a half."""
    def fn(f):
        if under:
            under(f)
        w, h = f.w, f.h
        most = fade > .5
        a = (1 - fade if most else fade) ** .5
        fw, fh = w * a * 1.25, h * a / 1.25
        for y in range(h):
            for x in range(w):
                d, t = {"bottom": (h - 1 - y, x), "top": (y, x), "left": (x, y), "right": (w - 1 - x, y)}[side]
                if bare and d < bare + hash_(seed, t // 4, 1) % 2 + (hash_(seed, t // 11, 2) % 3 == 0):
                    continue
                if most:
                    faded = not (w - 1 - x < fw + hash_(seed, y // 4, 3) % 2 and h - 1 - y < fh + hash_(seed, x // 5, 4) % 2)
                else:
                    faded = fade > 0 and x < fw + hash_(seed, y // 4, 3) % 2 and y < fh + hash_(seed, x // 5, 4) % 2
                if faded:
                    f.set(x, y, (m + "_f", 0 if lift and h >= 4 and y == h - 1 else 1))
                else:
                    f.set(x, y, (m, 2 if lift and h >= 3 and y == 0 else 0 if lift and h >= 4 and y == h - 1 else 1))
    return Paint(fn)


# ---- Kit: pressed panels ---------------------------------------------------------------
def pressed(m, module=8, rib=True, base=1, bolts=True):
    """Pressed panels side by side: a joint between, one swage rib across each."""
    def fn(f):
        w, h = f.w, f.h
        sheet(m, base)(f)
        n = max(1, round(w / module))
        for i in range(n):
            a, b = i * w // n, (i + 1) * w // n
            if i:
                f.rect(a, 0, 1, h, (m, base - 1))
                a += 1
            if rib and h >= 7 and b - a >= 4:
                f.rect(a + 1, h // 2 - 1, b - a - 2, 1, (m, base + 1))
                f.rect(a + 1, h // 2, b - a - 2, 1, (m, base - 1))
            if bolts and h >= 6 and b - a >= 6:
                f.set(a + 1, 1, (m, base - 1)), f.set(b - 2, 1, (m, base - 1))
    return Paint(fn)


def plates(m, module=11, base=1):
    """The same panels seen from above: a calm grid of joints, nothing else."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, base))
        for L, vert in ((f.w, True), (f.h, False)):
            n = max(1, round(L / module))
            for i in range(1, n):
                k = i * L // n
                f.rect(k if vert else 0, 0 if vert else k, 1 if vert else f.w, f.h if vert else 1, (m, base - 1))
    return Paint(fn)


def chips(m, n=3, seed=0):
    """Paint knocked off to bare steel at the top corners and along the bottom edge."""
    def fn(f):
        if f.w < 4 or f.h < 4:
            return
        f.set(0, 0, ("zinc", 2))
        if hash_(seed, f.w, 1) % 2:
            f.set(f.w - 1, 0, ("zinc", 2))
        for k in range(n - 1):
            f.set(1 + hash_(seed, f.w, f.h, k) % (f.w - 2), f.h - 1, ("zinc", 1))
    return Paint(fn)


def louvres(x, y, w, n, m="iron", t=0, gap=2):
    def fn(f):
        X, Y = pos(x, w, f.w), pos(y, n * gap - 1, f.h)
        for k in range(n):
            f.rect(X, Y + k * gap, w, 1, (m, t))
    return Paint(fn)


def grating(m="iron"):
    """Open grating as a quiet grid."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, 1))
        for x in range(3, f.w, 4):
            f.rect(x, 0, 1, f.h, (m, 2))
        for y in range(3, f.h, 4):
            f.rect(0, y, f.w, 1, (m, 2))
    return Paint(fn)


def ladder():
    def fn(f):
        stripes(("zinc", 2), ("iron", 0), 2)(f)
        f.rect(0, 0, 1, f.h, ("zinc", 2)), f.rect(f.w - 1, 0, 1, f.h, ("zinc", 2))
    return Paint(fn)


def vessel(m, hoops=(), joint=8):
    """Pressed cladding on a round vessel, with zinc hoops at rows from the top."""
    def fn(f):
        sheet(m, 1)(f)
        if f.w >= 12:
            n = round(f.w / joint)
            for i in range(1, n):
                f.rect(i * f.w // n, 0, 1, f.h, (m, 0))
        for y in hoops:
            f.rect(0, y, f.w, 1, ("zinc", 2))
            f.rect(0, y + 1, f.w, 1, (m, 0))
    return Paint(fn)


def caged_lamp(m="amber"):
    """A lamp behind a cage: the light is the middle, the cage is not lit."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("iron", 1))
        for y in range(f.h):
            for x in range(1, f.w - 1):
                if y < f.h - 1 or f.h < 3:
                    f.set(x, y, (m, 0, 1))
    return Paint(fn)


# ---- pipes -----------------------------------------------------------------------------
def pipe_side(m="zinc"):
    def fn(f):
        n = f.h
        tones = [3] + [2] * (n - 3) + [1, 1] if n >= 4 else [2] * n
        rows(m, tones)(f)
    return Paint(fn)


def pipe_top(ns, m="zinc"):
    def fn(f):
        n = f.w if ns else f.h
        tones = [2] + [3] * (n - 2) + [2] if n >= 3 else [3] * n
        (cols if ns else rows)(m, tones)(f)
    return Paint(fn)


def pipe_end():
    """Looking into the bore."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("zinc", 1))
        if f.w >= 4 and f.h >= 4:
            f.rect(1, 1, f.w - 2, f.h - 2, ("iron", 0))
    return Paint(fn)


def flange():
    """A bolted flange pair: dark iron with a bolt at each corner."""
    def fn(f):
        sheet("iron", 1)(f)
        if f.w >= 6 and f.h >= 6:
            for x in (1, f.w - 2):
                for y in (1, f.h - 2):
                    f.set(x, y, ("iron", 3))
    return Paint(fn)


# ---- Works: enamel, graphite, glass, light ---------------------------------------------
def enamel(m, seam=False):
    def fn(f):
        sheet(m, 1)(f)
        if seam and f.w >= 30:
            f.rect(f.w // 2, 0, 1, f.h, (m, 0))
    return Paint(fn)


def strip(x, y, w, h, m="ice", t=0):
    return emit(rect(x, y, w, h, m, t))


def slot(x, y, w, h):
    return rect(x, y, w, h, "plate", 0)


def hazard(y, h=2, m="yellow", t=1, inset=0):
    """Yellow and black diagonals: the power family's mark, and nobody else's."""
    def fn(f):
        Y = pos(y, h, f.h)
        for j in range(Y, Y + h):
            for i in range(inset, f.w - inset):
                f.set(i, j, (m, t) if (i + j) // 2 % 2 == 0 else ("plate", 0))
    return Paint(fn)


def hazard_border(wd=2, m="yellow", t=1):
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                if min(i, j, f.w - 1 - i, f.h - 1 - j) < wd:
                    f.set(i, j, (m, t) if (i + j) // 2 % 2 == 0 else ("plate", 0))
    return Paint(fn)


def glass(panes=1, frame="white", glints=True):
    """Dark glass in a frame, one slanting reflection a pane, instruments glowing behind."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("glass", 0))
        for i in range(panes):
            a, b = i * f.w // panes + 1, (i + 1) * f.w // panes - 1
            for y in range(1, f.h - 1):
                x = a + 2 + (f.h - y) * 2 // 3 + i
                for k, t in ((0, 1), (1, 2), (2, 1)):
                    if a <= x + k < b:
                        f.set(x + k, y, ("glass", t))
            if glints and f.h >= 8:
                for x in range(a + 1, b - 1):
                    f.set(x, f.h - 2, ("cyan", 0, 1))               # the lit sill inside
                y = f.h - 5
                f.rect(b - 6, y, 3, 2, ("cyan", 0, 1))
                f.set(b - 2, y, ("cyan", 1, 1))
                f.rect(a + 2, y + 1, 2, 1, ("cyan", 0, 1))
                if i % 2 == 0:
                    f.set(a + 5, y + 1, ("cyan", 1, 1))
        if frame:
            f.rect(0, 0, f.w, 1, (frame, 1)), f.rect(0, f.h - 1, f.w, 1, (frame, 1))
            for i in range(panes + 1):
                f.rect(min(f.w - 1, i * f.w // panes), 0, 1, f.h, (frame, 1))
    return Paint(fn)


# ---- tier marks: a count of bars; the medium is the generation -------------------------
def tier(n, era, x=None, y=None, bar=(2, 6), gap=2, vertical=True):
    """`n` bars at (x, y), the mark's top-left. Wreck: brushed chalk. Kit: stencilled
    white on a black plate. Works: lit bars in a black slot."""
    bw, bl = bar

    def fn(f):
        W, H = n * bw + (n - 1) * gap, bl
        if not vertical:
            W, H = H, W
        pad = {"wreck": 0, "kit": 2, "works": 1}[era]
        X, Y = pos(x, W + 2 * pad, f.w) + pad, pos(y, H + 2 * pad, f.h) + pad
        if pad:
            f.rect(X - pad, Y - pad, W + 2 * pad, H + 2 * pad, ("plate", 0))
        for k in range(n):
            o = k * (bw + gap)
            r = [X + o, Y, bw, bl] if vertical else [X, Y + o, bl, bw]
            if era == "wreck":
                f.rect(*r, ("chalk", 1))
                # a brush leaves one end short and one edge thin
                f.set(r[0] + r[2] - 1, r[1], ("chalk", 0)), f.set(r[0], r[1] + r[3] - 1, ("chalk", 0))
            elif era == "kit":
                f.rect(*r, ("stencil", 0))
            else:
                for j in range(r[3]):
                    for i in range(r[2]):
                        f.set(r[0] + i, r[1] + j, ("ice", 0, 1))
    return Paint(fn)


def ring(inset, m, t=0, glow=False, wd=1):
    """A square outline `inset` texels in from the edge."""
    def fn(f):
        for j in range(inset, f.h - inset):
            for i in range(inset, f.w - inset):
                if min(i - inset, j - inset, f.w - 1 - inset - i, f.h - 1 - inset - j) < wd:
                    f.set(i, j, (m, t, 1) if glow else (m, t))
    return Paint(fn)
