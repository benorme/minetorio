"""Fluids: lagged pipe on low plinths with a bolted joint at every tile, and a
welded storage tank."""
import math
from kit import anim
from kit.paint import Paint, hash_
from painters import (T, boltline, boltrow, disc, flat, hazard, ladder, panel, px, rubbed, seam, spangle, stiff, text, tone, weld)
from parts import climb, drum, machine, pipe as bore, rail

Y = 12
TOPS = lambda n: n[1] > -.3                              # noqa: E731


def lag(d=0):
    return Paint(lambda f: [f.set(x, y, T("alu", d + (hash_(x // 3, y // 5, 3) % 3 - 1) * .3)) for y in range(f.h) for x in range(f.w)] and None)


def pipe():
    m = machine("pipe", (1, 1), "pipe")
    sleeper = flat("concrete", -.8)
    ns, ew = [1, 4, 5], [2, 8, 10]
    for codes, lo, hi in ((ns, (9, 0, 12), (23, 7, 20)), (ew, (12, 0, 9), (20, 7, 23)), ([c for c in range(16) if c not in ns + ew], (10, 0, 10), (22, 7, 22))):
        m.part("sleeper%d" % codes[0], shapes=codes).box(lo, hi, sleeper, only=("north", "south", "east", "west") + (("up",) if codes in (ns, ew) else ()))
    p = m.part("middle_ns", shapes=ns)
    drum(p, (16, Y, 10), 5, 12, lag() + tone(0, 5, 9, 1, -1.2), axis="z", sides=8, facets=TOPS)
    p = m.part("middle_ew", shapes=ew)
    drum(p, (10, Y, 16), 5, 12, lag() + tone(5, 0, 1, 9, -1.2), axis="x", sides=8, facets=TOPS)
    p = m.part("fitting", shapes=[c for c in range(16) if c not in ns + ew])
    drum(p, (16, 7, 16), 6, 10, lag(-.3), sides=8, cap=lag(.4) + boltrow(3, 3, 2, 5, 0) + boltrow(3, 8, 2, 5, 0))

    def arm(p, side):
        ax = "z" if side in ("north", "south") else "x"
        a0 = 0 if side in ("north", "west") else 22
        c = [16, Y, 16]
        c["xyz".index(ax)] = a0
        drum(p, c, 5, 10, lag(), axis=ax, sides=8, facets=TOPS, proxy=False)
        c["xyz".index(ax)] = 0 if a0 == 0 else 30
        fl = flat("steel", -1.2)
        drum(p, c, 7, 2, fl + boltline(0, 3, 1), axis=ax, sides=8, facets=TOPS, proxy=False, cap=fl + boltrow(3, 2, 2, 7, 0) + boltrow(2, 7, 2, 9, 0), ends=(0, 1) if a0 == 0 else (1, 0))
    m.connect(None, arm)
    return m


def tank():
    m = machine("storage-tank", pose={"progress": .6})
    b = m.part("body")
    b.box((0, 0, 0), (96, 4, 96), flat("concrete", -.4), up=flat("concrete", -.8) + tone(20, 60, 60, 30, -.6))

    def shell(f):
        for y in range(f.h):
            c = (f.h - 1 - y) // 17
            for x in range(f.w):
                q = (.25, -.3, .1, -.15, 0)[c % 5]
                m0 = "alu"
                if (f.h - 1 - y) % 17 == 16:
                    q -= 1
                if x == (0 if c % 2 else f.w // 2):
                    q -= .7
                if y > f.h - 9:
                    m0, q = "charcoal", q
                f.set(x, y, T(m0, q))
    drum(b, (48, 4, 48), 43, 70, Paint(shell), sides=16, gloss=.6)
    drum(b, (48, 72, 48), 45, 3, flat("alu", -1.4), sides=16, cap=flat("alu", -.6), ends=(2, 1))
    plates = lambda q, x, y: (-.9 if abs(math.atan2(y, x) * 8 / math.pi % 1 - .5) > .5 - .5 / max(3, q * .4) else 0) + (.5 if q > 34 else 0)       # noqa: E731
    drum(b, (48, 75, 48), 38, 3, flat("alu", -.4), sides=16, cap=disc("alu", -.2, 38, plates))
    drum(b, (48, 78, 48), 20, 2, flat("alu", -.4), sides=16, cap=disc("alu", .2, 20, plates))
    b.box((44, 80, 44), (52, 84, 52), flat("steel", -1)), b.box((42, 84, 42), (54, 86, 54), flat("steel", -1.4))
    b.box((62, 78, 58), (72, 81, 68), flat("steel", -1.2), up=flat("steel", -1) + boltrow(1, 1, 3, 3, 0) + boltrow(1, -3, 3, 3, 0))
    # south face: number, ladder, gauge board, a walk at the top
    b.box((38, 48, 91), (59, 58, 92), flat("alu", .4), south=flat("alu", .4) + text("T-14", None, 2, "ink", 1), only=("south", "east", "west", "up"))
    climb(b, 30, 4, 93, 38, 94, 94, "safety", -.8)
    for y in (24, 48, 70):
        b.box((30, y, 91), (31, y + 1, 93), flat("steel", -1)), b.box((37, y, 91), (38, y + 1, 93), flat("steel", -1))
    rail(b, (38, 75, 88), (62, 92, 89), "safety", -.8)
    b.box((62, 14, 92), (67, 68, 93), flat("stencil"), south=flat("stencil", 1) + Paint(lambda f: [f.set(x, y, T("ink")) for y in range(2, f.h, 3) for x in range(4 if y % 5 else 2, f.w)] and None))
    fl = flat("steel", -1.2)
    for c, ax, z in (((16, Y, 0), "z", 0), ((80, Y, 78), "z", 93), ((0, Y, 16), "x", 0), ((78, Y, 80), "x", 93)):
        k = "xyz".index(ax)
        drum(b, c, 5, 18, lag(-.4), axis=ax, sides=8, proxy=False)
        e = list(c)
        e[k] = z
        drum(b, e, 7, 3, fl + boltline(1, 3, 1), axis=ax, sides=8, cap=fl + boltrow(3, 2, 2, 7, 0) + boltrow(2, 8, 2, 9, 0))
        v = [c[0], 0, c[2]]
        v[k] = 8 if z == 0 else 86
        b.box((v[0] - 3, 16, v[2] - 3), (v[0] + 3, 19, v[2] + 3), flat("charcoal", .5)), b.box((v[0] - 1, 19, v[2] - 1), (v[0] + 1, 26, v[2] + 1), rubbed("steel", -1))
        b.box((v[0] - 4, 23, v[2] - 4), (v[0] + 4, 24, v[2] + 4), flat("valve"), up=flat("valve") + px(1, 1, "ink", 0, 2, 2) + px(-2, 1, "ink", 0, 2, 2) + px(1, -2, "ink", 0, 2, 2) + px(-2, -2, "ink", 0, 2, 2), side=flat("valve"))
    mark = m.part("gauge", anim=anim("slide", (0, 0, 0), (0, 1, 0), "progress", scale=46))
    mark.box((61, 16, 93), (68, 19, 94), flat("valve", 1))
    return m


def models():
    return [pipe(), tank()]
