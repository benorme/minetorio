"""Precision Works surfaces and marks.

Surfaces by construction era: `cast` (enamel on iron castings), `sheet`
(enamel on pressed steel), `shell` (smooth late housings). No wear lives here:
age is construction. Positions follow the kit: from the top-left of the face
seen from outside, None centres, negative counts from the right or bottom.
"""
from kit.paint import Paint, bands, bevel, disc, emit, frame, pos, rect, ribs, solid  # noqa: F401

NOP = Paint(lambda f: None)
TIER = {1: "ivory", 2: "orange", 3: "ice"}


def px(x, y, m, t=1):
    return rect(x, y, 1, 1, m, t)


# ---- surfaces: sides ---------------------------------------------------------
def cast(m, t=1):
    """Enamel on a casting: light top row, dark bottom row, dark corner texels."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, t))
        if f.h >= 3:
            f.rect(0, 0, f.w, 1, (m, t + 1))
            f.rect(0, f.h - 1, f.w, 1, (m, max(0, t - 1)))
        if f.w >= 4 and f.h >= 4:
            for x in (0, f.w - 1):
                for y in (0, f.h - 1):
                    f.set(x, y, (m, max(0, t - 1)))
    return Paint(fn)


def sheet(m, t=1, mod=12, seam=True):
    """Enamel on pressed steel: folded top edge, dark foot, panel seams."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, t))
        if f.h >= 3:
            f.rect(0, 0, f.w, 1, (m, t + 1))
            f.rect(0, f.h - 1, f.w, 1, (m, max(0, t - 1)))
        if seam and f.w > mod + 3:
            n = max(1, round(f.w / mod))
            for i in range(1, n):
                f.rect(i * f.w // n, 1, 1, f.h - 1, (m, max(0, t - 1)))
    return Paint(fn)


def shell(m="shell", t=1, gap=24, band=True):
    """Late housing: one unbroken field, a satin band along the foot, shadow gaps."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, t))
        if band and f.h >= 8:
            f.rect(0, f.h - f.h // 4, f.w, f.h // 4, (m, max(0, t - 1)))
        if f.h >= 3:
            f.rect(0, 0, f.w, 1, (m, t + 1))
        if gap and f.w > gap + 6:
            n = max(1, round(f.w / gap))
            for i in range(1, n):
                f.rect(i * f.w // n, 0, 1, f.h, ("mgrey", 0))
    return Paint(fn)


def matte(m="graphite", t=1):
    """Graphite and other matte neutrals: a light top row, nothing else."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, t))
        if f.h >= 3:
            f.rect(0, 0, f.w, 1, (m, t + 1))
    return Paint(fn)


def plinth(m="graphite", kick=2):
    """A base: light top row, the bottom rows one tone down as a toe-kick."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, 1))
        f.rect(0, 0, f.w, 1, (m, 2))
        f.rect(0, f.h - kick, f.w, kick, (m, 0))
    return Paint(fn)


def castbase(arches=2):
    """A cast-iron base seen from the side: foot arches as shadow, bolt bosses."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("cast", 1))
        f.rect(0, 0, f.w, 1, ("cast", 2))
        n = arches
        gap = f.w // (2 * n + 1)
        for i in range(n):
            x = gap + i * 2 * gap + (f.w - (2 * n + 1) * gap) // 2
            f.rect(x, f.h - 4, gap, 4, ("cast", 0))
            f.rect(x + 1, f.h - 5, gap - 2, 1, ("cast", 0))
        for x in (2, f.w - 4):
            f.rect(x, f.h - 3, 2, 2, ("cast", 2))
            f.set(x + 1, f.h - 2, ("cast", 1))
    return Paint(fn)


def steel(vertical=False, t=(0, 1, 2, 2, 1, 0)):
    """Machined bar: bands across its short side. `vertical` for an upright bar."""
    return bands("steel", list(t), vertical=not vertical)


def round_(m, upright=True, t=(0, 1, 1, 2, 1, 1, 0)):
    """Painted roundness for a pipe or can: bands across the short side."""
    return bands(m, list(t), vertical=not upright)


def lagged(m="galv"):
    """Side of a horizontal lagged pipe: light on top, dark underneath."""
    def fn(f):
        for j in range(f.h):
            k = j * 6 // f.h
            f.rect(0, j, f.w, 1, (m, (2, 2, 1, 1, 0, 0)[k]))
    return Paint(fn)


def cladding(m="galv", sheet_w=7, rings=()):
    """Upright vessel wall: vertical sheets with seams, darker band rings."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, 1))
        f.rect(0, 0, f.w, 1, (m, 2))
        n = max(1, round(f.w / sheet_w))
        for i in range(1, n):
            f.rect(i * f.w // n, 1, 1, f.h - 1, (m, 0))
        for r in rings:
            f.rect(0, r, f.w, 1, (m, 0))
            f.rect(0, r + 1, f.w, 1, (m, 2))
        f.rect(0, f.h - 1, f.w, 1, (m, 0))
    return Paint(fn)


def ashlar(course=6, length=10, off=0):
    """Dressed stone: large blocks in courses, thin joints. Stone furnace only."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("stone", 1))
        for j in range(f.h):
            c = j // course
            if j % course == course - 1:
                f.rect(0, j, f.w, 1, ("stone", 0))
                continue
            if j % course == 0:
                f.rect(0, j, f.w, 1, ("stone", 2))
            for x in range(f.w):
                if (x + off + (length // 2 if c % 2 else 0)) % length == length - 1:
                    f.set(x, j, ("stone", 0))
    return Paint(fn)


def poured(y_top, x0=0, holes=True, along=8, step=1):
    """Poured concrete. `y_top` is the model height of the face's top row and
    `x0` the position along the wall of its left column (`step` -1 if the face
    runs the other way), so that lift lines and tie holes run through
    neighbouring pieces."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("concrete", 2))
        f.rect(0, 0, f.w, 1, ("concrete", 3))
        for j in range(f.h):
            y = y_top - 1 - j
            if y == 10:
                f.rect(0, j, f.w, 1, ("concrete", 1))
            if holes and y in (6, 14):
                for i in range(f.w):
                    if (x0 + step * i) % along == 1:
                        f.set(i, j, ("concrete", 0))
        if y_top - f.h <= 0:
            f.rect(0, f.h - 1, f.w, 1, ("concrete", 1))
    return Paint(fn)


def timber():
    def fn(f):
        f.rect(0, 0, f.w, f.h, ("timber", 1))
        for i in range(f.w):
            for j in range(0, f.h, 9):
                if (i * 7 + j) % 4 == 0:
                    f.rect(i, j + (i * 3) % 5, 1, 4, ("timber", 0))
        if f.w >= 3:
            f.rect(0, 0, 1, f.h, ("timber", 2))
    return Paint(fn)


def porcelain(vertical=True):
    """Ribbed insulator: a shade row every second texel."""
    return ribs("porcelain", [1, 0], vertical=vertical)


def fins(m, tones=(1, 0)):
    return ribs(m, list(tones))


# ---- surfaces: tops ------------------------------------------------------------
def deck(m, t=1, rim=None, rim_t=2, w=1):
    """A roof or top: flat, with an optional rim (another material or a tone)."""
    p = solid(m, t)
    if rim is not None:
        p = p + frame(rim, rim_t, w)
    return p


def castdeck(m, t=1):
    return solid(m, t) + frame(m, t + 1, 1)


def grille(m="graphite", w=None):
    """A vent top or face: alternating rows inside a frame."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, 2))
        for j in range(2, f.h - 2):
            f.rect(2, j, f.w - 4, 1, (m, 0 if j % 2 else 1))
    return Paint(fn)


# ---- stamps -------------------------------------------------------------------
def window(x, y, w, h, m="graphite", t=2, lit=None):
    """Tinted pane in a 1 px frame, a diagonal glint at its top-left, and
    optionally a few lit texels of what is behind: lit=((dx, dy, material, tone), ...)."""
    def fn(f):
        X, Y = pos(x, w, f.w), pos(y, h, f.h)
        f.rect(X, Y, w, h, (m, t))
        f.rect(X + 1, Y + 1, w - 2, h - 2, ("glass", 1))
        f.rect(X + 1, Y + h - 2, w - 2, 1, ("glass", 0))
        if w >= 6 and h >= 5:
            for k in range(3):
                f.set(X + 2 + k, Y + 3 - k, ("glass", 3) if k == 1 else ("glass", 2))
        elif w >= 4 and h >= 4:
            f.set(X + 1, Y + 1, ("glass", 2))
        for dx, dy, lm, lt in lit or ():
            f.set(X + dx, Y + dy, (lm, lt, 1))
    return Paint(fn)


def litpane(x, y, w, h, scene=0):
    """Glass with light behind it: the lab. The room glows; a bench line and
    instrument shapes stand dark against it. `scene` varies what is on the bench."""
    def fn(f):
        X, Y = pos(x, w, f.w), pos(y, h, f.h)
        f.rect(X, Y, w, h, ("litglass", 1, 1))
        f.rect(X, Y, w, 2, ("litglass", 2, 1))
        f.rect(X, Y + h - 5, w, 5, ("litglass", 0))
        f.rect(X + 1, Y + h - 6, w - 2, 1, ("shell", 0))
        shapes = (((2, 5, 3, 5), (7, 7, 2, 3), (11, 4, 3, 6)), ((1, 6, 4, 4), (8, 3, 2, 7), (12, 7, 2, 3)))[scene % 2]
        for sx, sy, sw, sh in shapes:
            if sx + sw < w:
                f.rect(X + sx, Y + h - 6 - sh, sw, sh, ("litglass", 0))
                f.set(X + sx + 1, Y + h - 5 - sh, ("ice", 0, 1))
        if w >= 12:
            f.rect(X + w - 6, Y + 4, 4, 3, ("glass", 1))
            f.set(X + w - 5, Y + 5, ("ice", 1, 1))
            f.set(X + w - 4, Y + 5, ("ice", 0, 1))
    return Paint(fn)


def louvre(x, y, w, h, m, a=1, b=0):
    def fn(f):
        X, Y = pos(x, w, f.w), pos(y, h, f.h)
        for j in range(h):
            f.rect(X, Y + j, w, 1, (m, b if j % 2 == 0 else a))
    return Paint(fn)


def door(x, y, w, h, m, t=0, handle="left"):
    """A seam rectangle and a steel handle."""
    def fn(f):
        X, Y = pos(x, w, f.w), pos(y, h, f.h)
        for r in ((X, Y, w, 1), (X, Y + h - 1, w, 1), (X, Y, 1, h), (X + w - 1, Y, 1, h)):
            f.rect(*r, (m, t))
        if handle:
            hx = X + 2 if handle == "left" else X + w - 3
            f.rect(hx, Y + h // 2 - 1, 1, 3, ("steel", 2))
    return Paint(fn)


def plate(x, y, bars, tier):
    """Rating plate. Bars count the tier; a machine with no ladder has a blank ivory plate."""
    def fn(f):
        if not bars:
            X, Y = pos(x, 4, f.w), pos(y, 3, f.h)
            f.rect(X, Y, 4, 3, ("ivory", 2))
            f.rect(X + 1, Y + 1, 2, 1, ("cast", 1))
            return
        w = 2 * bars + 1
        X, Y = pos(x, w, f.w), pos(y, 5, f.h)
        f.rect(X, Y, w, 5, ("cast", 0))
        for i in range(bars):
            for j in range(3):
                f.set(X + 1 + 2 * i, Y + 1 + j, (TIER[tier], 1, 1) if tier == 3 else (TIER[tier], 2))
    return Paint(fn)


def label(x, y, w=4, h=3, lines=1):
    def fn(f):
        X, Y = pos(x, w, f.w), pos(y, h, f.h)
        f.rect(X, Y, w, h, ("ivory", 2))
        for k in range(lines):
            f.rect(X + 1, Y + 1 + 2 * k, w - 2, 1, ("cast", 1))
    return Paint(fn)


def tag(x, y):
    """Warning tag: yellow 3x3 with a dark centre."""
    return rect(x, y, 3, 3, "yellow", 2) + Paint(lambda f: f.set(pos(x, 3, f.w) + 1, pos(y, 3, f.h) + 1, ("cast", 0)))


def screen(x, y, w=6, h=4, bars=(2, 1, 3, 2), m="ice", hot=None):
    """A dark screen with lit bars; never text. `hot` adds one bar of another light."""
    def fn(f):
        X, Y = pos(x, w, f.w), pos(y, h, f.h)
        f.rect(X, Y, w, h, ("glass", 0))
        for i, b in enumerate(bars[:w - 2]):
            for j in range(min(b, h - 1)):
                f.set(X + 1 + i, Y + h - 1 - j, (m, 0, 1))
        if hot:
            f.set(X + w - 2, Y + h - 1, (hot, 0, 1))
            f.set(X + w - 2, Y + h - 2, (hot, 1, 1))
    return Paint(fn)


def lamps(x, y, vertical=False, on=0):
    """Three status lamps: run, idle, fault. The one that is `on` gives light."""
    def fn(f):
        X, Y = pos(x, 1 if vertical else 5, f.w), pos(y, 5 if vertical else 1, f.h)
        dim = (("green", 0), ("yellow", 0), ("red", 0))
        for i in range(3):
            t = ("status", i, 1) if i == on else dim[i]
            f.set(X + (0 if vertical else 2 * i), Y + (2 * i if vertical else 0), t)
    return Paint(fn)


def lamp(x, y, w=1, h=1, m="lamp", t=1):
    return emit(rect(x, y, w, h, m, t))


def gauge(x, y, d=4):
    """Round ivory dial with a needle."""
    def fn(f):
        X, Y = pos(x, d, f.w), pos(y, d, f.h)
        disc(X, Y, d, "ivory", 2)(f)
        f.set(X + d // 2, Y + d // 2 - 1, ("cast", 0))
        f.set(X + d // 2 - 1, Y + d // 2, ("cast", 0))
    return Paint(fn)


def mesh(m="yellow", t=1):
    """Guard: a frame with a checker of two graphite tones inside."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                f.set(i, j, ("graphite", 1 if (i + j) % 2 else 0))
        for r in ((0, 0, f.w, 1), (0, f.h - 1, f.w, 1), (0, 0, 1, f.h), (f.w - 1, 0, 1, f.h)):
            f.rect(*r, (m, t))
    return Paint(fn)


def boss(x, y, m, t=1):
    """2x2 bolt boss with a light top-left texel."""
    return rect(x, y, 2, 2, m, t) + Paint(lambda f: f.set(pos(x, 2, f.w), pos(y, 2, f.h), (m, t + 1)))


def hline(y, m, t=1, x=0, w=None):
    return Paint(lambda f: f.rect(x, pos(y, 1, f.h), f.w - x if w is None else w, 1, (m, t)))


def vline(x, m, t=1, y=0, h=None):
    return Paint(lambda f: f.rect(pos(x, 1, f.w), y, 1, f.h - y if h is None else h, (m, t)))


def rows(spec):
    """Paint whole rows by model height is the caller's job; this paints rows
    from the top: spec is ((row, material, tone), ...)."""
    def fn(f):
        for r, m, t in spec:
            f.rect(0, pos(r, 1, f.h), f.w, 1, (m, t))
    return Paint(fn)


def dial(nests=6, m="steel"):
    """Top of an index table: machined disc, a boss, tool nests round the rim."""
    import math

    def fn(f):
        f.rect(0, 0, f.w, f.h, (m, 1))
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                q = math.hypot(i + .5 - c, j + .5 - c)
                if q > c - 1.5:
                    f.set(i, j, (m, 0))
                elif q < 2.2:
                    f.set(i, j, (m, 2))
                elif abs(q - 5) < .6:
                    f.set(i, j, (m, 0))
        for k in range(nests):
            a = 2 * math.pi * (k + .5) / nests
            x, y = round(c + (c - 5) * math.cos(a) - 1), round(c + (c - 5) * math.sin(a) - 1)
            f.rect(x, y, 2, 2, ("cast", 0))
            f.set(x, y, ("cast", 2))
    return Paint(fn)


def wheel(m="steel"):
    """A handwheel: rim, four spokes and a hub, the rest cut away."""
    def fn(f):
        f.rect(0, 0, f.w, f.h, None)
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                q = ((i + .5 - c) ** 2 + (j + .5 - c) ** 2) ** .5
                if c - 1.6 < q <= c:
                    f.set(i, j, (m, 2))
                elif q < 1.5 or abs(i + .5 - c) < 1 or abs(j + .5 - c) < 1:
                    f.set(i, j, (m, 1) if q < c else None)
    return Paint(fn)


def spoked(m="steel", hub="cast"):
    """A handwheel or fan seen face on."""
    def fn(f):
        c = f.w // 2
        for j in range(f.h):
            for i in range(f.w):
                if i == c or j == f.h // 2 or i == c - 1 + f.w % 2 or j == f.h // 2 - 1 + f.h % 2:
                    f.set(i, j, (m, 1))
                else:
                    f.set(i, j, (hub, 0))
        for r in ((0, 0, f.w, 1), (0, f.h - 1, f.w, 1), (0, 0, 1, f.h), (f.w - 1, 0, 1, f.h)):
            f.rect(*r, (m, 2))
    return Paint(fn)


def fire(x, y, w, h, bars=0, arch=True):
    """A furnace mouth: light-giving fire, a pale bed with flames standing on it, behind fire bars."""
    def fn(f):
        X, Y = pos(x, w, f.w), pos(y, h, f.h)
        for i in range(w):
            tongue = (0, 2, 1, 3, 1, 0, 2, 1)[i % 8]            # how far each flame reaches above the bed
            bed = max(1, h // 4)
            for j in range(h):
                up = h - 1 - j                                  # height above the hearth
                t = 2 if up < bed + (tongue > 1) else 1 if up < bed + h // 4 + 1 + tongue else 0
                f.set(X + i, Y + j, ("fire", t, 1))
        if arch:
            for cx in (X, X + w - 1):
                f.set(cx, Y, ("cast", 0))
                f.set(cx, Y + 1, ("cast", 0))
            for cx in (X + 1, X + w - 2):
                f.set(cx, Y, ("cast", 0))
        for b in range(bars):
            f.rect(X + (b + 1) * w // (bars + 1), Y, 1, h, ("cast", 0))
    return Paint(fn)

