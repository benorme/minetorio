"""Wall: freestanding precast blast walls, one unit to a tile. A block foot, a splayed
haunch, a slender stem, a chamfered top with one lifting loop.

Each open side of a tile is one cast face in four planes (foot, haunch, stem, chamfer),
standing one pixel proud of a core that runs on to the joined edge: that is the open joint
between units, a groove two pixels wide that notches the outline as well. Where two open
sides meet the planes are mitred. A run stops on a flat end that shows the unit's section,
with the tongue or the groove cast in it. The angle between two joined sides is filled, so
a doubled wall is one solid wall under one flat deck. All the paint is here: `raw` skips
Field Plant's finish pass, which would stamp the first wall's panel marks."""
import math
from kit import Model
from kit.model import DIRS
from kit.paint import Paint
from painters import _G, T, h01, noise

H, FOOT, KNEE, NECK = 48, 7, 19, 44          # top, foot, where haunch meets stem, where chamfer starts
TOE, STEM, RIDGE = 2, 11, 14                 # how far in from the tile's edge each stands
LEAN = math.degrees(math.atan2(3, 4))        # haunch 9 in and 12 up, 15 long; chamfer 3 in and 4 up, 5 long
BIT = {"north": 1, "east": 2, "south": 4, "west": 8}
ENDS = {"north": ("west", "east"), "south": ("west", "east"), "east": ("north", "south"), "west": ("north", "south")}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
SEED = {"north": 3, "east": 11, "south": 23, "west": 37}
LIFT = {"north": .4, "south": .4, "east": 1, "west": 1}      # a leaning face catches more sky than its side
MARK = {"north": "T3", "south": "T3", "east": "6T", "west": "6T"}
TIES = ((7, 25), (24, 25), (7, 38), (24, 38))


# ---- concrete, by place: a along the wall, y up ------------------------------------------
def tone(a, y, s):
    k = .3 + 1.0 * (noise(a, y, 8, s, 4) - .5) + .1 * (h01(a, y, s) - .5)
    c = h01(a, s, 41)                                    # rain off the top edge, dark and narrow
    n = 8 + 26 * h01(a, s, 42)
    if c > .74 and H - y < n:
        k -= 1.1 * (1 - (H - y) / n) + .15
    return k - 1.3 * max(0, (12 - y) / 12)               # damp from the ground


def cast(side, lo_j, hi_j, zone, code, slide=0):
    """One plane of a unit's face. Arrises at the joints are lit; some are chipped."""
    s = SEED[side] + code * 5

    def fn(a, y, t):
        k = tone(a, y, s) + (LIFT[side] if zone in ("haunch", "chamfer") else 0)
        edge = lo_j and a == 1 or hi_j and a == 30
        if edge:
            k += .7
        if zone == "stem":
            if y == NECK - 1:
                k += .5
            for x, h in TIES:
                if x <= a < x + 2 and h <= y < h + 2:
                    return T("ink", 1) if y == h + 1 else T("concrete", -2)
                if x <= a < x + 2 and y == h - 1:
                    k += .8
                elif a == x + (s % 2) and h - 9 < y < h - 1:
                    k -= .9 * (1 - (h - y) / 9)
            i, j = a - 12 - slide, 34 - y                        # the stencil, thinned by weather
            m = MARK[side]
            if side in ("north", "east"):
                i = 19 + slide - a
            if 0 <= i < 8 and 0 <= j < 5 and i % 4 < 3 and _G[m[i // 4]][j][i % 4] == "#":
                return T("stencil", .1 + .6 * h01(a, y, 5))
        elif zone == "foot":
            if (4 <= a < 11 or 21 <= a < 28) and 1 <= y < 5:
                return T("ink", 0) if y > 1 else T("concrete", -1.6)
            if y == FOOT - 1:
                k += .6
            if y < 3 and h01(a, y, s) > .35 + y / 5:
                return T("dirt", -1.2 + .8 * h01(a, y, 9))
        elif zone == "haunch":
            if t < 2 and h01(a // 2, s, 14) > .75:        # dirt lies on it
                return T("dirt", -.4)
            if t == 14:
                k -= .5
        # a chipped arris: broken aggregate, darker and coarse, ragged towards the joint
        for q, at in ((0, lo_j), (1, hi_j)):
            y0 = 9 + 34 * h01(s, q, 3)
            b = a - 1 if q == 0 else 30 - a
            if at and h01(s, q, 4) > .35 and b + abs(y - y0) * .8 < 3.2 + h01(a, y, 8):
                return T("stone", -.8 + 1.8 * h01(a, y, 6)) if b + abs(y - y0) * .8 < 2.6 else T("concrete", 1.3)
        return T("concrete", k)
    return fn


def joint(a, y, t):
    return T("concrete", -2.6 + .5 * h01(y, 3))


def cheek(a, y, t):
    return T("concrete", -1.3)


def rim(a, y, t):
    return T("concrete", .7 - 1.2 * max(0, (12 - y) / 12))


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


# ---- the unit ------------------------------------------------------------------------
def wall(m, c):
    p = m.part("wall")
    joined = {s for s, b in BIT.items() if c & b}
    if len(joined) == 1:
        ends = {OPP[s] for s in joined}
    else:
        ends = {"east", "west"} if not joined else set()

    def put(side, a0, a1, d0, d1, y0, y1, faces, lean=False):
        """a along the side, d in from the tile's edge; `lean` tips the top inward."""
        ns = side in ("north", "south")
        d = (d0, d1) if side in ("north", "west") else (32 - d1, 32 - d0)
        lo, hi = ((a0, y0, d[0]), (a1, y1, d[1])) if ns else ((d[0], y0, a0), (d[1], y1, a1))
        k, fs = 0 if ns else 2, {}
        for f, fn in faces.items():
            fs[{"front": side, "lo": ENDS[side][0], "hi": ENDS[side][1]}.get(f, f)] = lambda x, y, z, fn=fn: fn((x, y, z)[k], y)
        rot = None
        if lean:
            e = lean if side in ("north", "west") else 32 - lean
            rot = ("x" if ns else "z", LEAN * (1 if side in ("north", "east") else -1), (0, y0, e) if ns else (e, y0, 0))
        b = p.box(lo, hi, None, only=fs, rot=rot, **{f: placed(lo, hi, f, fn) for f, fn in fs.items()})
        b.raw = True

    for side in BIT:
        if side in joined or side in ends:
            continue
        # each end of a face is a joint (j), the flat end of a run (e) or a mitre (h)
        l, r = ("j" if q in joined else "e" if q in ends else "h" for q in ENDS[side])
        for zone, y0, y1, d, start in (("foot", 0, FOOT, TOE, 0), ("haunch", FOOT, FOOT + 15, TOE, FOOT),
                                       ("stem", KNEE - 2, NECK, STEM, 0), ("chamfer", NECK, NECK + 5, STEM, NECK)):
            lean = zone in ("haunch", "chamfer")
            fn = cast(side, l == "j", r == "j", zone, c, 5 * ((l == "h") - (r == "h")))

            def front(a, y, fn=fn, y0=y0, d=d, lean=lean, l=l, r=r):
                t = y - y0
                if lean and (l == "h" and a + 1 <= d + .6 * t or r == "h" and 32 - a <= d + .6 * t):
                    return None
                return fn(a, y0 + int(.8 * t) if lean else y, t)
            dark = lambda fn: (lambda a, y: fn(a, y, 0))                     # noqa: E731
            f = {"front": front}
            f.update({k: dark(cheek) for k, q in (("lo", l), ("hi", r)) if q == "j"})
            f.update({k: dark(rim) for k, q in (("lo", l), ("hi", r)) if q == "e"})
            if "e" in l + r:                             # the shell's inside, seen past the end's rim
                f[OPP[side]] = dark(cheek)
            put(side, d if l == "h" else 1, 32 - d if r == "h" else 31, d, d + 2, y0, y1, f, d if lean else False)
            if "j" in l + r:                                                 # the core, seen in the joint
                put(side, 0 if l == "j" else 29, 32 if r == "j" else 3, d + 1, d + 2, y0, y1 + (zone == "haunch"),
                    {"front": dark(joint)}, d if lean else False)

    for side in ends:                                                        # the section of the unit
        s = SEED[side]
        male = side in ("east", "south")

        def section(d, y, s=s, male=male):
            e = min(d, 31 - d)
            line = TOE if y < FOOT else TOE + .75 * (y + 1 - FOOT) if y < KNEE else STEM if y < NECK else STEM + .75 * (y + 1 - NECK)
            if e < line:
                return None
            if not male and 14 <= d < 18 and y < NECK:
                return T("concrete", -2.6 if d == 14 or y == NECK - 1 else -1.8)
            return T("concrete", tone(d, y, s) - .4)
        put(side, TOE, 32 - TOE, 2, 3, 0, KNEE, {"front": section})
        put(side, STEM, 32 - STEM, 2, 3, KNEE, H, {"front": section})
        if male:
            g = lambda a, y, s=s: T("concrete", .3 + tone(a, y, s))          # noqa: E731
            put(side, 14, 18, 0, 2, 0, NECK, {"front": g, "lo": g, "hi": g, "up": lambda a, y: T("concrete", .8)})

    # where two joined sides meet, the corner of the tile is solid
    for ns in ("north", "south"):
        for ew in ("west", "east"):
            if ns in joined and ew in joined:
                for side, q in ((ns, ew), (ew, ns)):
                    a = (0, RIDGE + 1) if q in ("north", "west") else (31 - RIDGE, 32)
                    inner = a[1] - 1 if a[0] == 0 else a[0]

                    def pier(u, y, s=SEED[side], inner=inner):
                        if y == H - 2:
                            return T("concrete", .9)
                        return T("concrete", tone(u, y, s) - (.8 if u == inner else 0))
                    put(side, *a, 0, 1, 0, H - 1, {"front": pier})

    # the deck: one slab, and the core under it showing in the joints
    x0, x1, z0, z1 = ((0 if s in joined else 1 if s in ends else RIDGE) for s in ("west", "east", "north", "south"))
    open_ = {s for s in BIT if s not in joined}

    def deck(x, y, z):
        k = 1.3 * (noise(x, z, 8, 5, 4) - .5) + .3 * (h01(x, z, 9) - .5) + .5
        for s, e in (("west", x), ("east", 31 - x), ("north", z), ("south", 31 - z)):
            if s in open_ and s not in ends and e == RIDGE:
                k += .6
            if s in joined and e == 1:
                k += .5
        if abs(x - 15.5) < 6 and abs(z - 15.5) < 2.5 and h01(x, z, 12) > .85:
            return T("rust", -.3)                         # below the loop
        return T("concrete", k)
    lo, hi = (max(1, x0), H - 1, max(1, z0)), (32 - max(1, x1), H, 32 - max(1, z1))
    fs = {"up": placed(lo, hi, "up", deck)}
    fs.update({s: placed(lo, hi, s, lambda x, y, z, k=.7 if s in ends else -1.3: T("concrete", k)) for s in joined | ends})
    if ends:
        fs["down"] = placed(lo, hi, "down", lambda x, y, z: T("concrete", -1.3))
    p.box(lo, hi, None, only=fs, **fs).raw = True
    if joined:
        lo, hi = (x0, H - 2, z0), (32 - x1, H - 1, 32 - z1)
        p.box(lo, hi, None, only=("up",), up=placed(lo, hi, "up", lambda x, y, z: T("concrete", -2.4))).raw = True

    # the cast-in lifting loop, along the run
    along_x = not (joined and joined <= {"north", "south"})
    arch = ("########", "##....##", "#......#", "#......#")

    def loop(x, y, z):
        i, j = (x if along_x else z) - 12, H + 3 - y
        return T("steel", (.6 if j == 0 else -.4) - .8 * h01(i, j, 3)) if arch[j][i] == "#" else None
    lo, hi = ((12, H, 15), (20, H + 4, 16)) if along_x else ((15, H, 12), (16, H + 4, 20))
    fs = {d: placed(lo, hi, d, loop) for d in ("up", "north", "south", "east", "west")}
    b = p.box(lo, hi, None, only=fs, solid=False, **fs)
    b.raw = True


def models():
    m = Model("stone-wall", (1, 1), "pipe", res=32, contact=0)
    m.by_shape(range(16), wall)
    return [m]
