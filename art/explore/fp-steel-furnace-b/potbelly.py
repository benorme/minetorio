"""Steel furnace, variation B: a pot-belly stove in riveted plate.

Bottom to top: four splayed feet on jacks' pads, a skirted ash base with a
spinning draught register on each side, a waist, a belly that swells to the
full tile with a fire door on each side, a lid ring, a domed lid cut with
draught slots, and a flue under a rain cap. Everything repeats every quarter turn."""
import math
import painters
import palette
from kit import Model, anim
from kit.paint import Paint
from painters import (NOTHING, T, add, bars, bolts, chequer, fill, h01, hseam, noise, run, shade, slots, smudge, text)
from shapes import annulus, bar, cone, lug, round_cap, vcyl

METALS = {"straw": "#6c614c", "bronzed": "#574943", "blued": "#3a4149"}      # temper colours of hot steel, dulled
painters.METAL.update(METALS)                                    # in this process only: they take the same grain and wear,
painters.PALETTE = palette.make(None, METALS)                    # and the finish pass, which knows only the base palette, finds them

C = (32, 32)
SIDES = ("south", "east", "north", "west")


def tint(rows, d=0):
    """Bare plate that has been hot: bands of temper colour by height, ragged.
    `rows` is [(until row, material, tone)], from the top of the face."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = y + 3.2 * (noise(x + 7, y, 5, 3) - .5) + 1.2 * (h01(x, y, 4) - .5)
                m, k = next(((m, k) for u, m, k in rows if q < u), rows[-1][1:])
                f.set(x, y, T(m, d + k))
    return Paint(fn)


def flame(x, y, w, h, hot=3):
    """Fire behind an opening: hottest low in the middle."""
    def fn(f):
        for j in range(h):
            for i in range(w):
                e = min(i, w - 1 - i)
                k = hot - 1.5 * (1 - (j + 1) / h) + .35 * min(e, 2) - .6 + 1.3 * (noise(i + x, j, 3, 6) - .5)
                f.set(x + i, y + j, ("fire", max(0, min(4, round(k))), 1))
    return Paint(fn)


def fire_door(f):
    """18 by 17: a cast frame, a riveted leaf on strap hinges, a barred window."""
    fill("char", .5)(f)
    for y in range(1, 16):
        for x in range(1, 17):
            edge = x in (1, 16) or y in (1, 15)
            f.set(x, y, T("char", -2.2) if edge else T("oxide", .5 + (.7 if y == 2 else 0)))
    flame(4, 5, 10, 7)(f)
    for x in range(3, 15):                                       # window surround
        f.set(x, 4, T("char", -1.6)); f.set(x, 12, T("steel", -.2))
    for y in range(5, 12):
        f.set(3, y, T("char", -1.4)); f.set(14, y, T("char", -.6))
        for x in (6, 9, 12):
            f.set(x - (x == 12), y, T("iron", -1.7))
    for y in (4, 11):                                            # strap hinges
        f.rect(0, y, 3, 2, T("steel", .2)); f.set(0, y, T("steel", 1.4))
    f.rect(15, 7, 2, 3, T("steel", .8))                          # latch
    for x in (4, 8, 12):
        f.set(x, 13, T("oxide", 1.7))


def petals(f, on, off):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r = math.hypot(dx, dy)
            a = (math.atan2(dy, dx) / math.tau * 4) % 1
            f.set(x, y, on(x, y, r) if 2 < r < c - 1.2 and a < .5 else off(r) if r <= c + .1 else None)


def around(b, lo, hi, paint, face=None, **kw):
    """The same box on all four sides; `lo` and `hi` are given for the south."""
    for s in SIDES:
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        l, h = {"south": ((x0, y0, z0), (x1, y1, z1)), "north": ((64 - x1, y0, 64 - z1), (64 - x0, y1, 64 - z0)),
                "east": ((z0, y0, 64 - x1), (z1, y1, 64 - x0)), "west": ((64 - z1, y0, x0), (64 - z0, y1, x1))}[s]
        b.box(l, h, paint, **({s: face} if face else {}), **kw)


def furnace():
    m = Model("steel-furnace", (2, 2), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    ch, ox = (lambda d=.2: fill("char", d)), (lambda d=.3: fill("oxide", d))
    # splayed feet: two crossed channels, corner to corner, on spreader pads. Forks go in between them
    for x in (7, 57):
        for z in (7, 57):
            b.box((x - 5, 0, z - 5), (x + 5, 2, z + 5), ch(), up=ch(.5) + bolts(y=1, pitch=4), down=None)
    web = Paint(lambda f: [add(f, x, y, {0: 1, 1: -.9, f.h - 1: .5}.get(y, 0)) for y in range(f.h) for x in range(f.w)] and None)
    for a, dy in ((45, 0), (-45, 0)):
        b.box((-4, 2, 28), (68, 8, 36), ch(.3) + web, up=ch(.7) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5), rot=("y", a, (32, 2, 32)), down=None)
    # ash base: a skirted drum, drawn in to a waist
    vcyl(b, C, 27, 7, 11, ch(.5) + bolts(y=1, pitch=5))
    cone(b, C, 27, 19, 11, 24, lambda i: ox(.2) + bolts(y=1, pitch=4) + bolts(y=-3, pitch=4) + (text("T2", 3, 5) if i % 4 == 2 else NOTHING))
    # belly
    cone(b, C, 19, 29, 24, 36, tint([(4, "bronzed", .7), (9, "blued", .6), (99, "char", .3)]) + bolts(y=-3, pitch=4))
    vcyl(b, C, 29, 36, 41, ch(.7) + shade(0, 0, 400, 1, .7) + bolts(y=2, pitch=4))

    def lower(i):
        p = tint([(1.5, "blued", 1.3), (4, "bronzed", 1), (99, "straw", .5)]) + bolts(y=-2, pitch=4)
        return p + smudge(6, 9, 10, 12, -2) if i % 4 == 0 else p

    def upper(i):
        p = tint([(3, "steel", .1), (9, "steel", .6), (99, "blued", 1.6)]) + bolts(y=1, pitch=3)
        if i % 4 == 2:
            return p + slits(4, 6)
        if i % 4 == 0:
            return p + smudge(6, 13, 8, 13, -2.2)
        return p + Paint(lambda f: [add(f, f.w // 2 + (1 if i % 4 == 1 else -1), y, -1.3) for y in range(f.h)] and None)
    cone(b, C, 29, 27, 41, 47, lower)
    cone(b, C, 27, 19, 47, 58, upper)
    # lid
    vcyl(b, C, 25, 58, 62, ox(.4) + bolts(y=1, pitch=5) + bars(2, 98, 1, 2, 3, 2) + bars(2, 18, 1, 2, 3, 2))
    cone(b, C, 19, 25, 57.1, 58.1, ch(-1))                           # its underside
    b.box((17, 58, 17), (47, 64, 47), ch(-2), solid=False)       # dark behind the seams of the lid
    cone(b, C, 25, 9, 62, 73, lambda i: tint([(3, "char", 0), (6, "blued", .8), (99, "steel", .2)]) + (vent() if i % 2 else NOTHING) + bolts(y=-2, pitch=4) + hseam(-5))
    for x, z, s in ((32, 50, "x"), (32, 12, "x"), (50, 32, "z"), (12, 32, "z")):
        lug(b, x, 65, z, s, "char", 1)
    # flue and rain cap
    vcyl(b, C, 10, 72, 75, ch(.7) + bolts(y=1, pitch=4), ch(.4), n=8, rim=False)
    cone(b, C, 5, 5, 75, 104, tint([(9, "char", -1), (18, "char", 0), (23, "blued", .5), (99, "bronzed", .6)]) + hseam(9, 19) + bolts(y=11, pitch=4) + bolts(y=21, pitch=4), n=8)
    vcyl(b, C, 6, 101, 104, ch(.7), Paint(lambda f: f.rect(0, 0, f.w, f.h, ("fire", 0, 1))), n=8, rim=False)
    for x in (28, 35):
        for z in (28, 35):
            b.box((x, 104, z), (x + 1, 108, z + 1), fill("steel", -.6), up=None, down=None)
    cone(b, C, 10, 2, 107, 111, ch(.6) + smudge(4, 0, 7, 5, -.8), n=8, inside=fill("char", -1.6))
    b.box((30, 110, 30), (34, 112, 34), ch(.6), down=None)
    # a fire door and a charging sill on each side, a draught register under them
    around(b, (23, 30, 50), (41, 47, 63), ch(.4) + bolts(y=1, pitch=4), Paint(fire_door), up=ch(.6) + bolts(y=-2, pitch=5))
    around(b, (22, 28, 50), (42, 30, 64), fill("steel", -.8), up=fill("steel", -.1) + smudge(10, 11, 9, 5, -1))
    under = Paint(lambda f: (petals(f, lambda x, y, r: ("fire", 3 if r < 4 else 2, 1), lambda r: T("char", -1.8)), [f.set(x, y, T("char", .3)) for y in range(f.h) for x in range(f.w) if not f.get(x, y)]) and None)
    around(b, (26, 10, 50), (38, 22, 60), ch(.3), under, up=ch(.4), down=None)
    disc = Paint(lambda f: petals(f, lambda x, y, r: None, lambda r: T("steel", .9 if r < 2 else .5 if r > 5 else -.2)))
    for s, lo, hi, piv, ax in (("south", (26, 10, 60), (38, 22, 61), (32, 16, 60), (0, 0, 1)), ("north", (26, 10, 3), (38, 22, 4), (32, 16, 4), (0, 0, -1)),
                               ("east", (60, 10, 26), (61, 22, 38), (60, 16, 32), (1, 0, 0)), ("west", (3, 10, 26), (4, 22, 38), (4, 16, 32), (-1, 0, 0))):
        r = m.part("register-" + s, anim=anim("spin", piv, ax, "work", scale=40, offset=-32, wave="tri"))    # open at pose, nearly shut at rest
        r.box(lo, hi, None, **{s: disc}, solid=False)
    return m


def slits(y, h=6):
    """Three upright draught slits in a gore, lit from inside."""
    def fn(f):
        c = f.w // 2
        for x in (c - 3, c, c + 3):
            for j in range(h):
                f.set(x, y + j, ("fire", 1 if j < 2 else 2, 1))
                add(f, x - 1, y + j, -1)
    return Paint(fn)


def vent():
    """A slot down the dome."""
    def fn(f):
        c = f.w // 2
        for j in range(5, 11):
            for i in (-1, 0):
                f.set(c + i, j, ("fire", 1 if j in (5, 10) else 2, 1))
            add(f, c - 2, j, -1.2), add(f, c + 1, j, .6)
    return Paint(fn)


def models():
    return [furnace()]
