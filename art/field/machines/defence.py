"""Defence that does not aim: the wall, the mine and the radar."""
import math
from kit import anim, Model
from kit.model import DIRS
from kit.paint import emit, Paint
from painters import (
    _G, bolts, box, chequer, door, fan, fill, frame, h01, hazard, hseam, light, louvre, noise, planks, plate as plate_painter, readout, ribs, run,
    shade, slots, T, text, vseam)
from shapes import bar, boom, cone, hcyl, ladder_at, lug, pipe, round_cap, sheet, vcyl


# ==== stone-wall ==== from fp-stone-wall-d/blastwall.py
# Wall: freestanding precast blast walls, one unit to a tile. A block foot, a splayed
# haunch, a slender stem, a chamfered top with one lifting loop.
#
# Each open side of a tile is one cast face in four planes (foot, haunch, stem, chamfer),
# standing one pixel proud of a core that runs on to the joined edge: that is the open joint
# between units, a groove two pixels wide that notches the outline as well. Where two open
# sides meet the planes are mitred. A run stops on a flat end that shows the unit's section,
# with the tongue or the groove cast in it. The angle between two joined sides is filled, so
# a doubled wall is one solid wall under one flat deck. All the paint is here: `raw` skips
# Field Plant's finish pass, which would stamp the first wall's panel marks.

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

    for side in [s for s in ("west", "east", "north", "south") if s in ends]:    # the section of the unit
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


def stone_wall():
    m = Model("stone-wall", (1, 1), "pipe", res=32, contact=0)
    m.by_shape(range(16), wall)
    return m


# ==== land-mine ==== from fp-land-mine/mine.py
# Land mine: a pressed-steel anti-vehicle disc of the 1940s, outside only. A
# low dished pan, a ribbed lid, a round plate standing proud in the middle, a
# marker lamp in the rim. Shape 0 lies on the ground with its carrying bail up
# over the plate and its lamp dark; shape 1 is dug in to the lid, bail gone, a
# ring of turned earth round it and the lamp lit.

C, N = (16, 16), 12
R, P = 9, 4                                     # radius of the lid and of the plate


def polar(f, x, y):
    a, b = x + .5 - f.w / 2, y + .5 - f.h / 2
    return math.hypot(a, b), math.degrees(math.atan2(a, b)) % 360


def lid(dug):
    """Rolled rim, four pressed ribs with a clip at the end of each, the dark
    well of the plate; dug in, soil has fallen over the rim."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                r, a = polar(f, x, y)
                q = abs((a + 45) % 90 - 45) * math.pi / 180 * r
                m, d = "drab", -.3
                if r > R - .8:
                    d = 1.1
                elif r > R - 1.7:
                    d = -1.5
                elif r < P + 1:
                    m, d = "char", -1.8
                elif q < 1.2:
                    d = 1
                elif q < 2.2:
                    d = -1.3
                if r > R - 1.7 and q < 1.2:
                    m, d = "steel", -.4
                if dug and r > R - 1.9 + 1.2 * h01(x // 2, y // 2, 4) and h01(x, y, 3) > .5:
                    m, d = "dirt", -.7 + h01(x, y, 9)
                f.set(x, y, T(m, d))
    return Paint(fn)


def plate(f):
    """A dished plate rubbed bright at the rim, a steel plug in the middle."""
    for y in range(f.h):
        for x in range(f.w):
            r, _ = polar(f, x, y)
            f.set(x, y, T("drab", 1.4 if r > P - 1 else .3 if x + y < f.w - 1 else .7))
    c = f.w // 2
    f.rect(c - 1, c - 1, 3, 3, T("drab", -1.4))
    f.rect(c - 1, c - 1, 2, 2, T("steel", .3))


def earth(i):
    """Turned soil: clods, and a ragged foot."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = .6 * h01(x // 2 + 31 * i, y // 2, 7) + .4 * h01(x + 31 * i, y, 8)
                f.set(x, y, T("dirt", -1.3 + 1.9 * k))
        for x in range(f.w):
            if h01(x // 2 + 17 * i, 0, 5) > .55:
                f.set(x, f.h - 1, None)
    return Paint(fn)


def bail(f):
    """The carrying bail: a bent rod, a taped grip, a red tag hung on it."""
    f.rect(0, 0, f.w, f.h, None)
    f.rect(1, 0, f.w - 2, 1, T("steel", .2))
    f.rect(0, 1, 1, f.h - 1, T("steel", -.6)), f.rect(f.w - 1, 1, 1, f.h - 1, T("steel", -.6))
    f.rect(f.w // 2 - 3, 0, 6, 1, T("rubber", 1))
    f.rect(f.w // 2 + 1, 1, 2, 2, T("valve", 1))


def pan(f):
    """The side of the pan: a lit shoulder, darker toward the ground."""
    for y in range(f.h):
        f.rect(0, y, f.w, 1, T("drab", (.4, -.4, -1, -1.6)[min(3, y)]))
pan = Paint(pan)


def lamp(p, y, lit):
    """A hooded marker lamp: seen from the side and from above."""
    x, z = 19, 10
    glass = ("red", 0, 1) if lit else T("valve", -.6)

    def side(f):
        fill("char", 0)(f)
        f.rect(0, 0, f.w, 1, T("char", 1.2))
        f.rect(0, 1, f.w, 1, glass)

    def top(f):
        fill("char", 1)(f)
        f.set(1, 1, glass)
    b = p.box((x, y, z), (x + 3, y + 3, z + 3), Paint(side), up=Paint(top), only=("up", "north", "south", "east", "west"))
    b.clean = True


def disc(p, r, y, paint, n):
    b = p.box((15 - r, y - 1, 15 - r), (17 + r, y, 17 + r), None, up=round_cap(paint, r + .4, n), solid=False)
    b.facet, b.clean = "lrtb", True


def land_mine():
    m = Model("land-mine", (1, 1), "lit", res=32, contact=0, pose={"work": 0})
    for code, top in ((0, 3), (1, 2)):
        b = m.part("body@%d" % code, shapes=[code])
        if code:
            cone(b, C, 13, R - .5, .6, top - .1, earth, n=N)
        else:
            cone(b, C, R + .9, R - .1, .1, top - .1, pan, n=N)
            for q in b.boxes:
                q.clean = True
        disc(b, R, top, lid(code), N)
        lamp(b, top, code)
        if not code:
            b.box((9, top, 16), (23, top + 5, 17), Paint(bail), only=("up", "north", "south"), solid=False,
                  up=Paint(lambda f: (fill("steel", .8)(f), f.rect(4, 0, 6, 1, T("rubber", 2))) and None)).clean = True
        p = m.part("plate@%d" % code, shapes=[code], anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=1))
        cone(p, C, P + .3, P, top, top + 1, fill("drab", -1), n=8)
        disc(p, P, top + 1, Paint(plate), 8)
    return m


# ==== radar ==== from fp-radar/surveillance.py
# Radar: a trailer-mounted surveillance set. The trailer is jacked clear of
# its tyres on two outrigger beams; the operators' shelter rides on it and the
# antenna turns on the shelter's roof: a wide mesh reflector, curved both ways,
# lit by a horn on a boom. The whole sweep stays inside the footprint.

d_ = lambda d=.1: fill("darkdrab", d)           # noqa: E731

# ---- the reflector: x across, y up from its middle, z back from the vertex --------------
A, B, P_RADAR = 47, 28, 2.7                       # half width, half height, how square the outline is
F4 = 128                                    # four times the focal length
MID_, BACK, TILT = 98, 63, math.radians(12)


def dish(x, y):
    """A point of the reflector, tipped back a little to look above the horizon."""
    z = -(x * x + y * y) / F4
    c, s = math.cos(TILT), math.sin(TILT)
    return 48 + x, MID_ + y * c - z * s, BACK + y * s + z * c


def net(cx, cy, w, h, front):
    """Woven mesh inside a tube rim, cut to the outline."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                x = cx + ((f.w / 2 - i - .5) if front else (i + .5 - f.w / 2))
                y = cy + f.h / 2 - j - .5
                v = (abs(x) / A) ** P_RADAR + (abs(y) / B) ** P_RADAR
                g = math.hypot(P_RADAR * (abs(x) / A) ** (P_RADAR - 1) / A, P_RADAR * (abs(y) / B) ** (P_RADAR - 1) / B) + 1e-6
                e = (1 - v) / g
                if e < 0:
                    f.set(i, j, None)
                elif e < 2.3:
                    f.set(i, j, T("darkdrab", 2.3 if front else 1.1))
                elif round(y) % 3 == 0 or round(x) % 4 == 0:
                    f.set(i, j, T("galv", 1.4 if front else -.2))
                else:
                    f.set(i, j, None)
    return Paint(fn)


def reflector(h):
    cols, rows = 9, 3
    xs = [-A + 2 * A * k / cols for k in range(cols + 1)]
    ys = [-B + 2 * B * k / rows for k in range(rows + 1)]
    for x0, x1 in zip(xs, xs[1:]):
        for y0, y1 in zip(ys, ys[1:]):
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            a, b = dish(x0, cy), dish(x1, cy)
            t = [q - p for p, q in zip(a, b)]
            wide = math.hypot(*t)
            t = [k / wide for k in t]
            a, b = dish(cx, y0), dish(cx, y1)
            u = [q - p for p, q in zip(a, b)]
            high = math.hypot(*u)
            k = sum(p * q for p, q in zip(t, u))
            u = [q - k * p for p, q in zip(t, u)]
            n = math.hypot(*u)
            u = [q / n for q in u]
            c = [sum(q) / 4 for q in zip(dish(x0, cy), dish(x1, cy), dish(cx, y0), dish(cx, y1))]
            sheet(h, c, tuple(t), tuple(u), math.ceil(wide), math.ceil(high), net(cx, cy, wide, high, False), net(cx, cy, wide, high, True))


def back(x, y, off):
    p = dish(x, y)
    return p[0], p[1], p[2] + off


def scanner(m):
    h = m.part("scanner", anim=anim("spin", (48, 0, 48), (0, 1, 0), "work", scale=360))
    vcyl(h, (48, 48), 12, 60, 65, fill("char", .5) + bolts(y=1, pitch=4), fill("char", .3), n=8)
    g = d_() + hseam(5) + bolts(y=2, pitch=4)
    h.box((42, 65, 41), (54, 79, 58), g, up=d_(.3) + bolts(y=2, pitch=4), north=g + box(2, 7, 8, 5, "char", 0))
    h.box((44, 66, 58), (52, 108, 65), d_(-.1) + bolts(x=1, pitch=6), up=d_(.4))                        # spine
    s = d_() + hseam(3) + louvre(3, 6, 14, 9)
    h.box((37, 70, 65), (59, 88, 76), d_() + hseam(3), south=s + text("HV", -9, 13, "safety", .5), up=d_(.4) + frame("darkdrab", .5, 1))      # transmitter, and the counterweight
    reflector(h)
    rib = d_(-.2) + bolts(y=3, pitch=8)
    for y in (-11, 11):                                          # two back beams each side, and the ribs they carry
        for sx in (-1, 1):
            boom(h, back(sx * 3, y, 4), back(sx * 40, y * .8, 2.5), 3, 4, rib)
    for x in (-34, -18, 18, 34):
        k = 24 if abs(x) < 20 else 19
        for a, b in ((-k, 0), (0, k)):
            bar(h, back(x, a, 1.5), back(x, b, 1.5), d_(-.4), 2, 2)
    for sx in (-1, 1):
        bar(h, (48 + sx * 6, 68, 56), back(sx * 33, -9, 3), fill("char", .8), 2)
    # feed: a boom under the beam, the horn looking back into the reflector
    boom(h, (48, 71, 42), (48, 81, 21), 4, 5, d_(.1), d_(-.1) + bolts(x=2, pitch=6))
    h.box((42, 80, 17), (54, 91, 24), fill("char", .6) + hseam(3), south=fill("char", .8) + box(2, 2, 8, 7, "ink"), up=fill("char", .8))
    h.box((45, 82, 12), (51, 88, 17), fill("copper", -.2))
    for sx in (-1, 1):
        bar(h, (48 + sx * 5, 82, 20), dish(sx * 27, -20), fill("char", .8), 1)
    top = dish(0, B)
    y, z = round(top[1]), round(top[2])
    h.box((46, y - 1, z - 1), (50, y + 1, z + 3), fill("char", .4))
    m.part("lamp", parent="scanner").box((47, y + 1, z), (49, y + 4, z + 2), Paint(lambda f: f.rect(0, 0, f.w, f.h, ("red", 0))), glow=True)


def radar():
    m = Model("radar", (3, 3), "none", res=32, contact=0, pose={"work": .55})
    b = m.part("body")
    ch = fill("char", .2)
    # trailer: two rails, cross beams run out on jacks, timber under each foot
    for x in (32, 58):
        b.box((x, 12, 3), (x + 6, 18, 93), ch + bolts(y=1, pitch=8))
    b.box((30, 17, 64), (66, 19, 94), ch + bolts(y=0, pitch=6), up=fill("char", .4) + chequer())
    for z in (6, 84):
        o = d_() + shade(0, 0, 96, 1, .6) + shade(0, -1, 96, 1, -.7) + hazard(0, 0, 12, 7, 3) + hazard(-1, 0, 12, 7, 3) + box(26, 0, 2, 7, "char", .3) + box(-27, 0, 2, 7, "char", .3)
        b.box((3, 10, z), (93, 17, z + 6), o, east=d_(), west=d_())
        for x in (9, 87):
            b.box((x - 8, 0, z - 5), (x + 8, 3, z + 11), planks(-.4), up=planks(0))
            b.box((x - 5, 3, z - 2), (x + 5, 5, z + 8), fill("char", .3), up=fill("char", .5) + bolts(y=1, pitch=4))
            b.box((x - 2, 5, z + 1), (x + 2, 10, z + 5), fill("steel", .4) + slots((0, -1.6)))
            b.box((x - 4, 9, z - 1), (x + 4, 27, z + 7), d_(.1) + bolts(y=2, pitch=4) + hseam(6), up=d_(.3) + box(2, 2, 4, 4, "steel", .4))
    # drawbar and towing eye
    b.box((45, 12, 0), (51, 16, 8), ch)
    # one axle, its tyres hanging clear of the ground
    hcyl(b, "x", (13, 46), 3, 28, 68, lambda k: ("char", 0))
    for x0, x1, e in ((18, 28, 0), (68, 78, 1)):
        hub = fill("rubber", 1.2) + Paint(lambda f: [f.set(i, j, T("darkdrab" if r > 2.4 else "steel", .5 if r > 5.6 else -.3 if r > 2.4 else .2)) for j in range(f.h) for i in range(f.w) for r in [math.hypot(i + .5 - f.w / 2, j + .5 - f.h / 2)] if r < 6.6] and None)
        hcyl(b, "x", (13, 46), 10, x0, x1, lambda k: ("rubber", 1.4 if k % 3 else -.4), (hub if not e else None, hub if e else None), n=16, under=False)
        k = x1 if not e else x0 - 1                              # the tyre's dark inner side
        b.box((k, 3, 36), (k + 1, 23, 56), None, solid=False, **{"west" if e else "east": round_cap(fill("rubber", -.6), 10, 16)})
        b.box((min(x0, 68), 24, 33), (max(x1, 28), 26, 59), d_(-.1), up=d_(.3))
    # shelter: ribbed walls, a door on the east, the operators' window
    w = d_() + ribs(9, 2, .5, start=6) + hseam(3) + bolts(y=1, pitch=5) + hseam(-4)
    b.box((28, 18, 12), (68, 52, 64), w,
          east=d_() + hseam(3) + bolts(y=1, pitch=5) + ribs(8, 2, .5, start=4) + box(31, 1, 20, 33, "darkdrab", .2) + box(4, 17, 24, 8, "darkdrab", .1) + text("SR-1", 8, 18, d=.4) + door(34, 3, 14, 29) + box(33, 2, 16, 1, "char", 0) + box(33, 2, 1, 32, "char", 0) + box(48, 2, 1, 32, "char", 0) + box(38, 8, 6, 6, "char", 0) + box(39, 9, 4, 4, "glass", 3) + box(7, 7, 18, 9, "char", .2) + _screen(9, 9, 14, 5) + run(27, 5, 14),
          west=w + box(6, 6, 24, 14, "darkdrab", .2) + louvre(7, 7, 22, 12) + box(33, 6, 17, 16, "darkdrab", .2) + text("SR-1", 34, 7, d=.4) + text("7.4T", 34, 15, d=.4),
          north=w + box(10, 6, 20, 17, "darkdrab", .2) + text("SR-1", 13, 8, d=.4) + text("7.4T", 13, 16, d=.4) + plate_painter(3, 24),
          south=w)
    b.box((26, 52, 10), (70, 54, 66), ch + bolts(y=0, pitch=6), up=fill("char", -.3) + chequer() + vseam(21) + frame("darkdrab", 0, 2))      # a dark walkway roof, so the pale net reads from above
    for x in (30, 66):
        for z in (15, 60):
            lug(b, x, 54, z, "x", "char", 1.4)
    # shelter cooler on the roof, clear of the sweep
    b.box((37, 54, 14), (59, 61, 30), fill("char", .6) + louvre(2, 2, 18, 4), up=fill("char", .5) + frame("char", .8, 1))
    f = m.part("fan", anim=anim("spin", (48, 0, 22), (0, 1, 0), "work", scale=700))
    f.box((41, 62, 15), (55, 63, 29), None, up=fan("steel", -.4), solid=False)
    # turning gear
    vcyl(b, (48, 48), 15, 54, 57, ch + bolts(y=0, pitch=3), fill("char", .4) + bolts(y=2, pitch=4), rim=False)
    vcyl(b, (48, 48), 10, 57, 60, fill("steel", -.2) + slots((.6, -1.2), "v"), n=8)
    b.box((60, 54, 43), (67, 64, 52), d_() + slots((.4, -.6)), up=d_(.4)), b.box((58, 54, 45), (61, 59, 50), ch)       # its motor
    # steps to the door
    ladder_at(b, (69, 1, 17), (70, 19, 29), "safety", -.4)
    b.box((68, 18, 15), (76, 20, 31), ch, up=fill("char", .6) + chequer())
    # generator on the tail
    gw = d_(-.1) + hseam(3)
    b.box((31, 19, 69), (65, 42, 83), gw, south=gw + louvre(3, 6, 14, 12) + door(19, 5, 12, 16) + light(21, 7, 2, 1, "go", 0), east=gw + louvre(2, 6, 10, 12), west=gw + louvre(2, 6, 10, 12),
          up=d_(-.3) + frame("darkdrab", .2, 1) + bolts(y=2, pitch=5))
    vcyl(b, (38, 76), 3, 42, 54, fill("rust", -.4) + shade(0, 0, 40, 3, -1.4), fill("oil", -1), n=8)
    # cable drum, on its stand beside the trailer, paid out to the shelter
    dz, dy = 70, 13
    fl = _flange()
    for x in (76, 88):
        hcyl(b, "x", (dy, dz), 10, x, x + 2, lambda k: ("crate", .5), (fl, fl), n=16)
    hcyl(b, "x", (dy, dz), 7, 78, 88, lambda k: ("rubber", 2.2 if k % 2 else .2), n=8)
    for x in (74, 90):
        b.box((x, 0, dz - 8), (x + 2, 3, dz + 8), ch), b.box((x, 3, dz - 2), (x + 2, 15, dz + 2), ch)
    pipe(b, [(83, 21, 66), (83, 21, 62), (70, 21, 62), (70, 34, 62)], 2, "rubber", 1.5)
    scanner(m)
    return m


def _screen(x, y, w, h):
    from kit.paint import Face
    def fn(f):
        for j, row in enumerate(readout(1)(Face(w, h, pal=f.pal)).px):
            f.px[y + j][x:x + w] = row
    return Paint(fn)


def _flange():
    """The drum's cheek: timber boards bolted round a steel hub."""
    def fn(f):
        planks(.4, "v", 4)(f)
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                r = math.hypot(i + .5 - c, j + .5 - c)
                if r < 3:
                    f.set(i, j, T("steel", -.4 if r > 1.2 else -2))
                elif 5.4 < r < 6.4 and (i + j) % 4 == 0:
                    f.set(i, j, T("steel", .8))
    return Paint(fn)


# ==== gate ==== from fp-gate/gate.py
# Gate: a telescopic rising barrier. One tile is one whole gate: a steel leaf in two
# stages, run up out of a pit by a ram and dropped back into it.
#
# Shut, the leaf stands 48 px, the wall's height: a heavy ribbed casing to 25 and a slimmer
# leaf out of it, under a hazard-striped cap beam that runs on from tile to tile. Open,
# casing and leaf nest in the ground and the cap closes the slot, a texel or so proud of a
# precast threshold as wide as the wall's foot. Guide shoes stay above ground at both ends.
#
# The lamp needs no driver of its own. The cap carries a red lens on its top and both faces;
# a green lens stands fixed in the slot, inside the leaf, and comes through over the red one
# only when the cap is right home. `progress` 0 is shut, 1 is sunk and open.

TOE_GATE, SILL, H_GATE = 2, 4, 48                       # where the threshold starts, its height, the wall's height
RAMP = math.degrees(math.atan2(4, 3))         # 3 up and 4 in, 5 long: whole texels, as on the wall
RAIL, CAP = 25, 44                            # top of the casing, underside of the cap beam
DROP1, DROP2 = RAIL - 4.5, H_GATE - 5.5            # travel of the casing and of the leaf. Home, the cap lies half a


                                              # texel over a track's sleepers (5) and half under its rail feet (6)


# ---- concrete: the wall's own, by place -----------------------------------------------------
def tone_gate(a, b, s):
    return .3 + 1.0 * (noise(a, b, 8, s, 4) - .5) + .1 * (h01(a, b, s) - .5)


def ramp(s):
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                k = tone_gate(i, j, s) - .3 + (.6 if j == 0 else 0) - (.9 if j in (2, 4) and 5 < i < 26 else 0)
                if i in (0, 31):
                    k = -2.6
                elif i in (1, 30):
                    k += .5
                f.set(i, j, T("dirt", -.6 + .5 * h01(i, j, 4)) if j > 2 and h01(i, j + s, 14) > .72 and 1 < i < 30 else T("concrete", k))
    return Paint(fn)


def toe(s):
    return Paint(lambda f: [f.set(i, 0, T("dirt", -1) if h01(i, s, 3) > .5 else T("concrete", -1.5)) for i in range(f.w)] and None)


def kerb(near):
    """Threshold top: one texel of concrete arris, then the steel angle that lines the pit."""
    def fn(f):
        for i in range(f.w):
            joint = i in (0, 31)
            for j in range(f.h):
                q = j if near == "north" else f.h - 1 - j            # 0 is the outer edge
                f.set(i, j, T("concrete", -2.4 if joint else .3) if q == 0 else T("steel", -2.6 if joint else (-1.3, .1)[q - 1] - .7 * h01(i, q, 6)))
    return Paint(fn)


def section(f):
    """The threshold's end: concrete either side of a steel channel."""
    for j in range(f.h):
        y = f.h - 1 - j
        for i in range(f.w):
            e = min(i, f.w - 1 - i)
            f.set(i, j, None if y and e + .5 < 1.33 * (y - .5) - .3 else T("ink", 0) if e >= 7 else T("char", .4) if e >= 5 else T("concrete", -.6))


# ---- steel --------------------------------------------------------------------------------
def steel(d, s):
    """Rolled plate that slides in a guide: even tone, bright streaks running up and down it."""
    def fn(f):
        for x in range(f.w):
            c = h01(x, s, 17)
            for y in range(f.h):
                on = c > .6 and h01(x, y // 7, s + 18) > .4
                f.set(x, y, T("char", d + (1.0 * c if on else 0) + .5 * (noise(x, y, 6, s) - .5)))
    return Paint(fn)


def weep(x, y, n):
    """Rust from under a bolt or a seam: strongest at the top, gone in a few texels."""
    def fn(f):
        for j in range(n):
            if h01(x, j, 31) > .8 * j / n:
                f.set(x, y + j, T("rust", -1.3 + .3 * (j == 0)))
    return Paint(fn)


def girder(d):
    """A flat stiffener: its upper edge catches the light, bolts along it."""
    return fill("char", d) + shade(0, 0, 40, 1, .9) + shade(0, -1, 40, 1, -.9)


def rail(f):
    """The channel round the casing's mouth: its upper flange painted, bolts along the lower."""
    for i in range(f.w):
        for j, t in enumerate((("drab", .5), ("drab", -.6), ("char", -1.6), ("char", .7))):
            f.set(i, j, T(*t))
    for i in range(3, f.w, 6):
        f.set(i, 3, T("char", 2)), f.set(i, 2, T("char", -2.4))
    for i in (6, 7, 19):                      # rubbed to the metal
        f.set(i, 0, T("steel", -.6))


def stripe(x, z):
    """Hazard paint at a place on the cap, so that it runs over the edge and on into the next tile."""
    worn = noise(x, z, 5, 9) + .15 * h01(x, z, 21)
    return T("safety", -.8 if worn > .72 else 0) if (x + z) // 4 % 2 else T("ink", worn > .7)


def cap(d):
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                if d == "up":                 # stripes along both edges, tread plate between
                    f.set(i, j, stripe(i, j) if j < 3 or j > 6 else T("char", 1 if (i + 2 * j) % 4 == 0 else 0))
                else:
                    f.set(i, j, stripe(i, 10 + j) if d == "south" else stripe(31 - i, -1 - j))
        lens(14, 4 if d == "up" else 1, 4, 2)(f)
        for j in range(f.h):                  # the joint between leaves
            f.set(0, j, T("ink", 0)), f.set(f.w - 1, j, T("ink", 0))
    return Paint(fn)


def lens(x, y, w, h):
    """A lamp let into plate: dark housing, dull rim, lit bar."""
    return box(x - 3, y - 1, w + 6, h + 2, "char", -.2) + box(x - 1, y, w + 2, h, "valve", 0) + emit(Paint(lambda f: f.rect(x, y, w, h, ("red", 0))))


def gate():
    m = Model("gate", (1, 1), "none", res=32, contact=0, pose={"progress": 0})
    b = m.part("sill")

    def raw(part, *a, **k):
        part.box(*a, **k).raw = True
    raw(b, (0, 0, TOE_GATE), (32, SILL, 32 - TOE_GATE), None, east=Paint(section), west=Paint(section), solid=False)
    raw(b, (0, 0, 9), (32, 1, 23), None, up=fill("ink"), solid=False)
    for side, z, s in (("north", TOE_GATE, 1), ("south", 32 - TOE_GATE, -1)):
        lo, hi = min(z, z + s), max(z, z + s)
        raw(b, (0, 0, lo), (32, 1, hi), None, only=(side,), **{side: toe(3 + s)})
        raw(b, (0, 1, lo), (32, 6, hi), None, only=(side,), rot=("x", s * RAMP, (0, 1, z)), solid=False, **{side: ramp(5 + s)})
        z0, z1 = sorted((z + 4 * s, z + 7 * s))
        raw(b, (0, 1, z0), (32, SILL, z1), None, up=kerb(side), **{"south" if s > 0 else "north": fill("steel", -1.6)})
        for x in (0, 28):                     # guide shoes: cast blocks with a painted cap and one bolt
            z0, z1 = sorted((z + 2 * s, z + 7 * s))
            top = fill("drab", .4) + shade(0, 0 if s > 0 else -1, 4, 1, -.8) + box(1, 1 if s > 0 else 2, 2, 2, "steel", .3)
            raw(b, (x, 1, z0), (x + 4, SILL + 2, z1), None, side=fill("char", .3) + shade(0, 0, 9, 1, .9) + shade(0, -2, 9, 2, -1), up=top)
    raw(b, (13, SILL, 14), (19, SILL + 3, 18), None, side=fill("char", .4), up=fill("char", .2) + box(0, 1, 6, 2, "ink") + emit(box(1, 1, 4, 2, "go")), solid=False)

    # the casing: a ribbed box with a painted rail round its mouth
    c = m.part("casing", anim=anim("slide", (0, 0, 0), (0, -1, 0), "progress", scale=DROP1))
    end = steel(-.6, 8)
    lipped = Paint(lambda f: [f.set(i, j, T("steel", -1.4 + 1.1 * (j % 6 == 2)) if i in (0, f.w - 1) else T("rubber", .6)) for j in range(f.h) for i in range(f.w)] and None)
    seal = dict(only=("north", "south", "east", "west", "up"), solid=False, east=lipped)
    raw(c, (0, 0, 15), (31, RAIL - 2, 17), fill("rubber", -.5), **{**seal, "only": ("north", "south", "west", "up")})
    raw(c, (31, 0, 13), (33, RAIL - 2, 19), fill("rubber", .3), **seal)
    bay = steel(.3, 2) + weep(7, 6, 5) + weep(23, 16, 6) + weep(10, 16, 4)
    c.box((1, 0, 10), (31, RAIL, 22), bay, up=None, east=end, west=end)
    for x0, x1 in ((1, 4), (13, 19), (28, 31)):
        c.box((x0, 0, 9), (x1, RAIL - 4, 23), steel(.8, x0), up=None)
    c.box((1, 9, 9), (31, 12, 23), girder(.8) + bolts(y=1, pitch=4, start=2))
    lip = fill("ink") + box(0, 0, 32, 2, "drab", .5) + box(0, -1, 32, 2, "drab", .5) + shade(0, 1, 32, 1, -1) + shade(0, -2, 32, 1, -1)
    raw(c, (1, RAIL - 4, 9), (31, RAIL, 23), Paint(rail), up=lip, down=fill("ink"))

    # the leaf: slimmer, under the cap beam
    u = m.part("leaf", anim=anim("slide", (0, 0, 0), (0, -1, 0), "progress", scale=DROP2))
    raw(u, (0, 20, 15), (30, H_GATE - 1, 17), fill("rubber", -.5), **{**seal, "only": ("north", "south", "west")})
    raw(u, (30, 20, 14), (34, H_GATE - 1, 18), fill("rubber", .3), **seal)
    face = steel(.3, 5) + text("G3", 11, 13) + weep(6, 8, 6) + weep(21, 8, 4)
    u.box((2, 20, 12), (30, CAP, 20), face, up=None, east=end, west=end)
    for x0, x1 in ((2, 5), (27, 30)):
        u.box((x0, 20, 11), (x1, CAP, 21), steel(1, x0 + 1), up=None)
    u.box((2, 36, 11), (30, 39, 21), girder(1) + bolts(y=1, pitch=5, start=4))
    raw(u, (0, CAP, 11), (32, H_GATE, 21), None, down=fill("char", -1.5), east=fill("char", -.5), west=fill("char", -.5), **{d: cap(d) for d in ("up", "north", "south")})
    return m


MODELS = {
    "stone-wall": stone_wall,
    "land-mine": land_mine,
    "radar": radar,
    "gate": gate,
}
