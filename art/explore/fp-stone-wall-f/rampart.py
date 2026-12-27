"""Wall: a precast concrete rampart. One segment to a tile: a plinth, a battered
face, a deep coping with a bull nose, and a deck on top.

A tile is solid out to every joined side, and has the rampart's section on every open
one, so a doubled wall is one thick wall. Where two joined sides meet, the tile's corner
is a square pier: inside a doubled wall it is never seen, in a lone corner or tee it is
the buttress in the angle. The section is mitred at a free corner by cutting texels away.
Boxes are `raw`: Field Plant's finish pass, and its precast panel marks, are skipped."""
import math
from kit import Model
from kit.model import DIRS
from kit.paint import Paint
from painters import T, _G, h01, noise

PLINTH, FOOT, BATTER, RUN = 7, 1, 35, 7          # plinth height; batter: inset at its foot, length up the slope, how far it leans
COPE, LIP, NOSE, TOP = 41, 4, 45, 48             # coping: underside, inset, where the nose begins, deck
DECK = LIP + 4                                   # the nose runs 4 in for 3 up
LEAN, ROLL = math.degrees(math.asin(RUN / BATTER)), math.degrees(math.atan2(4, 3))
BIT = {"north": 1, "east": 2, "south": 4, "west": 8}
ENDS = {"north": ("west", "east"), "south": ("west", "east"), "east": ("north", "south"), "west": ("north", "south")}
SEED = {"north": 3, "east": 11, "south": 23, "west": 37}
SPOUT, WEEP = (13, 19), 13                       # the drain, and how far up the face it is
C = "concrete"


# ---- concrete ---------------------------------------------------------------------
def cast(a, y, s, d=0):
    """Board-marked: level boards 5 px deep, all the way along, and a slow stain.
    Everything meets itself at the tile's edge."""
    b, k = divmod(int(y), 5)
    v = d + .7 * (h01(b, 3, 7) - .5) + .9 * (noise(a, y, 8, s, 4) - .5) + .06 * (h01(a, y, s) - .5)
    return v - (.55 if k == 0 else 0) + (.25 if k == 4 else 0)


def joint(a, v, lo, hi):
    """The open joint and the steel angle cast into each edge."""
    if lo and a == 0:
        return T("ink", 0)
    if lo and a in (1, 2) or hi and a in (30, 31):
        return T("rust", .2) if v > .62 else T("char", 1.9 if a in (1, 30) else 1.0)
    if lo and a == 3 or hi and a == 29:
        return T(C, -1.1)
    return None


def face(side, lo, hi, marked):
    s = SEED[side]

    def fn(a, r):                                # r: up the slope from its foot
        y = PLINTH + r
        q = joint(a, noise(a, y, 5, s + 2), lo, hi)
        if q:
            return q
        v = cast(a, y, s, .3)
        if SPOUT[0] <= a < SPOUT[1] and r < WEEP - 1:                  # what the drain leaves: rust, then algae
            k, mid = (WEEP - r) / WEEP, a in (15, 16)
            if mid or h01(a, r // 4, s + 5) > .45 + .4 * k:
                return T("rust", 1.5 - 1.5 * k) if k < .45 and mid else T("kiosk", .9 - .9 * k)
        if a in (7, 24) and r in (7, 8, 28, 29):                       # form ties
            return T("ink", 1) if r in (8, 29) else T(C, 1.2)
        if marked:
            w = a if side in ("south", "west") else 31 - a             # letters read left to right
            t = _G["24T"[(w - 10) // 4]] if 10 <= w < 21 and 21 <= r < 26 else None
            if t and (w - 10) % 4 < 3 and t[25 - r][(w - 10) % 4] == "#":
                return T("stencil", .6 - .8 * h01(a, r, 5))
        if h01(a, s, 41) > .92:                                        # rain from under the coping
            v -= .6 * max(0, 1 - (BATTER - r) / (8 + 20 * h01(a, s, 42)))
        damp = 2 + 5 * noise(a, 0, 4, s, 8)                            # the wet line at the foot
        if r < damp:
            return T("kiosk", .3 + .12 * r) if r < damp - 2 else T(C, v - 1)
        return T(C, v)
    return fn


def plinth(side, lo, hi):
    s = SEED[side]

    def fn(a, y):
        q = joint(a, noise(a, y, 5, s + 2), lo, hi)
        if q:
            return q
        if 1 <= y < 5 and (6 <= a < 13 or 19 <= a < 26):              # fork pockets
            return T("steel", -1.2) if y == 1 else T("ink", 0)
        if y < 1 + 3 * noise(a, 0, 4, s + 9, 8):
            return T("dirt", -1.1)
        return T(C, cast(a, y, s, -.6) + (.9 if y == PLINTH - 1 else 0))
    return fn


def coping(side, lo, hi):
    s = SEED[side]

    def fn(a, y):
        if lo and a == 0:
            return T("ink", 0)
        if lo and a in (1, 2) or hi and a in (30, 31):
            return T("char", 1.9 if a in (1, 30) else 1.0)
        return T(C, .55 + .8 * (noise(a, y, 8, s, 4) - .5) + .3 * (h01(a, y, s) - .5) - (.9 if y == COPE else 0))
    return fn


def nose(side, lo, hi):
    f = coping(side, lo, hi)

    def fn(a, r):
        t = f(a, 43)
        return t if t[0] != C else T(C, .2 + .3 * r / 5 + .7 * (noise(a, r, 8, SEED[side], 4) - .5))
    return fn


def pier(side):
    s = SEED[side] + 1

    def fn(a, y):
        if y >= COPE:
            return coping(side, 0, 0)(a, y)
        if a in (0, 31):
            return T("char", 1.4)
        return T(C, cast(a, y, s, .1) - (1.2 if y == COPE - 1 else 0))
    return fn


def deck(joined):
    n, e, s, w = (q in joined for q in BIT)

    def fn(x, y, z):
        if w and x == 0 or n and z == 0:
            return T(C, -2.2)                                          # the joint: thin, or a doubled wall falls into tiles
        if x in (9, 10, 21, 22) and z in (9, 10, 21, 22):               # cast-in lifting anchors
            return T(C, -1.4)
        v = .1 + 1.1 * (noise(x, z, 8, 9, 4) - .5) + .3 * (h01(x, z, 3) - .5)
        if not (w or e) or n and s and not (w and e):
            v -= .3 * (z % 3 == 0)                                    # broomed across the run
        else:
            v -= .3 * (x % 3 == 0)
        return T(C, v)
    return fn


def strap(x, y, z):
    """Half a clamp plate: the next segment carries the other half."""
    a, b = (x, z) if min(z, 31 - z) < 6 and 12 <= x < 20 else (z, x)
    if a in (13, 18) and min(b, 31 - b) == 2:
        return T("steel", 1.2)
    return T("char", 1.6 - .8 * (a in (13, 18) and min(b, 31 - b) == 3) - 1.2 * (b in (0, 31)))


def guard(a, y):
    """The steel angle cast into a free corner, painted as a bumper."""
    k = (y - PLINTH) // 4
    return T("rust", .2) if noise(a, y, 3, 13) > .8 else T("safety", -1) if k % 2 else T("ink", 1)


# ---- the segment ------------------------------------------------------------------
def placed(lo, hi, d, fn):
    n, ua, us, va, vs = DIRS[d]

    def draw(f):
        p = list(lo)
        for j in range(f.h):
            p[va] = lo[va] + j if vs > 0 else hi[va] - 1 - j
            for i in range(f.w):
                p[ua] = lo[ua] + i if us > 0 else hi[ua] - 1 - i
                f.set(i, j, fn(*p))
    return Paint(draw)


def wall(m, code):
    p = m.part("wall")
    joined = {s for s, b in BIT.items() if code & b}

    def add(lo, hi, faces, **kw):
        fs = {}
        for d, fn in faces.items():
            k = 0 if d in ("north", "south") else 2
            fs[d] = placed(lo, hi, d, fn if d in ("up", "down") else lambda x, y, z, fn=fn, k=k: fn((x, y, z)[k], y))
        p.box(lo, hi, None, only=tuple(fs), **fs, **kw).raw = True

    def span(i):
        """The tile's plan, `i` in from every open side."""
        return [0 if q in joined else i for q in ("west", "north")], [32 if q in joined else 32 - i for q in ("east", "south")]

    def slab(i, y0, y1, faces):
        (x0, z0), (x1, z1) = span(i)
        add((x0, y0, z0), (x1, y1, z1), faces)

    def on(side, a0, a1, d0, d1, y0, y1, faces, **kw):
        """A box on a side: a0 to a1 along it, d0 to d1 in from the tile's edge."""
        c = (d0, d1) if side in ("north", "west") else (32 - d1, 32 - d0)
        fs = {side if d == "front" else d: fn for d, fn in faces.items()}
        if side in ("north", "south"):
            add((a0, y0, c[0]), (a1, y1, c[1]), fs, **kw)
        else:
            add((c[0], y0, a0), (c[1], y1, a1), fs, **kw)

    opens = [s for s in BIT if s not in joined]
    ends = {s: tuple(q in joined for q in ENDS[s]) for s in BIT}
    slab(0, 0, PLINTH, {**{s: plinth(s, *ends[s]) for s in opens}, "up": lambda x, y, z: T(C, .7)})
    slab(8, PLINTH, COPE, {})                    # the core: never seen, but it hides and shades
    slab(LIP, COPE, NOSE, {"up": lambda x, y, z: T(C, .3), **{s: coping(s, *ends[s]) for s in opens}, "down": lambda x, y, z: T(C, -1)})
    slab(DECK, NOSE, TOP, {"up": deck(joined)})

    for s in opens:
        lo, hi = ends[s]

        def slope(inset, y, length, lean, along, fn, s=s, lo=lo, hi=hi):
            """A leaning face, mitred at the free corners."""
            a0, a1 = 0 if lo else inset, 32 if hi else 32 - inset

            def cut(a, v):
                r = v - y
                i = inset + math.floor(r * along / length + .5)
                return None if not lo and a < i or not hi and a >= 32 - i else fn(a, r)
            c = inset if s in ("north", "west") else 32 - inset
            axis, sign = ("x", 1 if s == "north" else -1) if s in ("north", "south") else ("z", -1 if s == "west" else 1)
            pin = (0, y, c) if axis == "x" else (c, y, 0)
            on(s, a0, a1, inset, inset + 1, y, y + length, {"front": cut}, rot=(axis, sign * lean, pin), solid=False)
        slope(FOOT, PLINTH, BATTER, LEAN, RUN, face(s, lo, hi, not (lo and hi)))
        slope(LIP, NOSE, 5, ROLL, 4, nose(s, lo, hi))
        flank = lambda a, y: T("char", .8)                                    # noqa: E731
        side = {q: flank for q in ENDS[s]}
        on(s, *SPOUT, 2, 6, PLINTH + WEEP - 1, PLINTH + WEEP + 2,
           {"front": lambda a, y: T("ink", 0) if a not in (13, 18) and y == PLINTH + WEEP else T("char", 1.8), "up": lambda x, y, z: T("char", 2.2), **side})

    # a steel angle up every free corner, leaning in both ways at once
    run = 7 * math.sqrt(2)
    for ns in ("north", "south"):
        for ew in ("west", "east"):
            if ns in opens and ew in opens:
                n, w = ns == "north", ew == "west"
                x, z = 0 if w else 29, 0 if n else 29
                pin = (FOOT if w else 32 - FOOT, PLINTH, FOOT if n else 32 - FOOT)
                axis = (1 if n else -1, 0, -1 if w else 1)             # the top goes toward the middle
                add((x, PLINTH - 1, z), (x + 3, PLINTH + 35, z + 3), dict.fromkeys(BIT, guard), rot=(axis, math.degrees(math.atan2(run, 34.3)), pin), solid=False)

    for s in joined:
        lo, hi = ends[s]
        if lo:
            on(s, 0, DECK, 0, DECK, PLINTH, TOP, {"front": pier(s)})
        if hi:
            on(s, 32 - DECK, 32, 0, DECK, PLINTH, TOP, {"front": pier(s)})
        inner = {"north": "south", "south": "north", "east": "west", "west": "east"}[s]
        edge = lambda a, y: T("steel", -1.4)                                   # noqa: E731
        on(s, 12, 20, 0, 6, TOP, TOP + 1, {"up": strap, inner: edge, **{q: edge for q in ENDS[s]}})


def models():
    m = Model("stone-wall", (1, 1), "pipe", res=32, contact=0)
    m.by_shape(range(16), wall)
    return [m]
