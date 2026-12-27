"""Oil refinery: one crude unit. A main fractionator with its side stripper,
tied by common platforms, a fired heater, exchangers and an overhead drum round
one pipe rack. Black lagging, green heads and roofs, mercury lamps on every deck."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (NOTHING, T, add, bars, bolts, box, coat, door, fill, grate, h01, hazard, hseam, light, louvre, pool, rail as railing, ribs, run, shade,
                      slots, smudge, text, vseam, worn)
from shapes import beam, cone, handrail, hcyl, ladder_at, lamp, pipe, ring, ring_cap, vcyl


def lagged(*bands, seed=0):
    """Black sheet lagging: one band a course, strapped, stained under the joints."""
    def fn(f):
        fill("alu", -.9)(f)
        for y in range(f.h):
            if y % 14 == 0:
                for x in range(f.w):
                    add(f, x, y, -1.4), add(f, x, min(f.h - 1, y + 1), .7)
        for i in range(9):
            run(int(h01(i, seed, 1) * f.w), int(h01(i, seed, 2) * f.h / 14) * 14 + 1, 10 + int(14 * h01(i, seed, 3)), "oil" if i % 3 else "rust", 0, 1 + i % 2)(f)
        for y, h in bands:
            coat("green", 0, .3, "alu", -.9, seed=seed + y, ragged=5, band=(y, h))(at_band(f, y - 6, h + 12))
            for x in range(0, f.w, 6):
                add(f, x, y + 1, 1.2) if y + 1 < f.h else None
    return Paint(fn)


def at_band(f, y, h):
    """A view on some rows of a face, for painters that repaint all of theirs."""
    class View:
        w, h_, pal = f.w, f.h, f.pal

        def __init__(s):
            s.h = f.h

        def set(s, x, j, t):
            if y <= j < y + h and 0 <= j < f.h and t[0] != "alu":
                f.px[j][x] = t
    return View()


def platform(b, c, r0, r1, y, lamps=4):
    """Round grating walkway, handrail, brackets and lamps."""
    x, z = c
    ring(b, c, r1, r0, y - 2, y, fill("char", .6), grate_on("char", .4) + pool(r1, r1, r1 + 3, 1.2), down=fill("char", -.4), n=8)
    vcyl(b, c, r1, y, y + 16, railing("green", .9, 10), n=8, solid=False)
    for i in range(lamps):
        a = math.tau * (i + .5) / lamps
        px, pz = round(x + (r1 - 2) * math.sin(a)), round(z + (r1 - 2) * math.cos(a))
        lamp(b, (px - 1, y + 13, pz - 1), (px + 2, y + 16, pz + 2), "mercury", 2)


def grate_on(m, d):
    return fill(m, d) + grate()


def refinery():
    m = Model("oil-refinery", (5, 5), "none", res=32, contact=0)
    b = m.part("body")
    g = lambda d=.2: fill("green", d)                            # noqa: E731
    ch = lambda d=.1: fill("char", d)                            # noqa: E731
    b.box((1, 0, 1), (159, 5, 159), fill("concrete", -.7) + bolts(y=1, pitch=12), up=fill("concrete", -.7) + vseam(53, 105) + hseam(53, 105) + smudge(80, 80, 90, 90, -1, "oil") + smudge(120, 120, 40, 40, -1.2, "oil")
          + box(0, 0, 158, 5, "green", .1) + box(0, -1, 158, 5, "green", .1) + box(0, 0, 5, 158, "green", .1) + box(-1, 0, 5, 158, "green", .1))
    # main fractionator
    C = (50, 54)
    vcyl(b, C, 21, 5, 26, ch(0) + bolts(y=2, pitch=5) + bolts(y=18, pitch=5) + hseam(4) + door(60, 5, 12, 14))
    vcyl(b, C, 20, 26, 142, lagged((4, 18), (76, 20)) + text("F1", 72, 48, "green", 1.6))
    cone(b, C, 20, 15, 142, 152, g(.3) + bolts(y=2, pitch=5) + bolts(y=8, pitch=5), 16)
    vcyl(b, C, 15, 152, 190, lagged((2, 14), seed=5))
    cone(b, C, 15, 7, 190, 198, g(.5) + bolts(y=6, pitch=5), 16)
    vcyl(b, C, 7, 197, 202, g(.5), g(.8), n=8, rim=False)
    lamp(m.part("lamp"), (48, 202, 52), (52, 206, 56), "red", 0)
    platform(b, C, 20, 31, 74), platform(b, C, 20, 31, 116), platform(b, C, 15, 26, 160)
    ladder_at(b, (46, 26, 75), (54, 90, 76), "green", .8), ladder_at(b, (46, 74, 76), (54, 132, 77), "green", .8), ladder_at(b, (46, 118, 71), (54, 176, 72), "green", .8)
    # side stripper on the same decks
    S = (112, 46)
    vcyl(b, S, 15, 5, 24, ch(0) + bolts(y=2, pitch=5) + hseam(4))
    vcyl(b, S, 15, 24, 112, lagged((3, 14), (50, 14), seed=3))
    cone(b, S, 15, 8, 112, 120, g(.5) + bolts(y=6, pitch=5), 16)
    vcyl(b, S, 8, 119, 125, g(.5), g(.8), n=8, rim=False)
    platform(b, S, 15, 25, 74)
    b.box((79, 72, 46), (90, 74, 58), ch(.6), up=grate_on("char", .4), down=ch(-.4)), handrail(b, (79, 74, 57), (90, 90, 58), "green", .9), handrail(b, (79, 74, 46), (90, 90, 47), "green", .9)
    ladder_at(b, (108, 24, 71), (116, 90, 72), "green", .8)
    # overhead vapour line, over and down to the drum
    al = dict(m="alu", d=.3)
    pipe(b, [(50, 194, 40), (50, 194, 32), (78, 194, 32), (78, 132, 32), (78, 132, 100), (78, 74, 100)], 7, **al)
    pipe(b, [(112, 122, 46), (138, 122, 46), (138, 52, 46), (138, 52, 84)], 5, **al)
    # pipe rack east to west, through the middle
    for x in (10, 60, 104, 146):
        for z in (82, 98):
            b.box((x, 5, z), (x + 4, 44, z + 4), ch(.2) + bolts(x=1, pitch=7))
        b.box((x, 40, 82), (x + 4, 44, 102), ch(.4))
    lines = Paint(lambda f: [f.set(x, y, T(("alu", "green", "alu", "steel")[y // 5], (.9, .3, -.4, -2.4, -2.4)[y % 5] + (0 if x % 24 else -1) + (-.8 if y // 5 == 3 else 0))) for y in range(f.h) for x in range(f.w)] and None)
    b.box((6, 44, 82), (154, 48, 102), fill("alu", -.6) + shade(0, 0, 148, 1, .9), up=lines + pool(72, 10, 30, 1.0) + pool(130, 10, 24, 1.0) + pool(20, 10, 24, 1.0), down=ch(-1), east=fill("alu", -.6) + slots((1, 0, -.4, -2, -2), "v"), west=fill("alu", -.6) + slots((1, 0, -.4, -2, -2), "v"))
    # fired heater: burners glowing under a black box, green roof, tall stack
    H0, H1 = 104, 152
    for x in (H0 + 2, H1 - 7):
        for z in (H0 + 4, H1 - 3):
            b.box((x, 5, z), (x + 5, 20, z + 5), ch(.2))
    peep = Paint(lambda f: [f.rect(x, 26, 4, 4, ("fire", 3, 1)) for x in range(8, f.w - 6, 12)] and None)
    hs = coat("green", .3, .2, seed=6, ragged=9) + ribs(12, 2, .7) + hseam(20) + peep + smudge(24, 40, 40, 12, -1.6)
    b.box((H0, 20, H0 + 2), (H1, 62, H1 + 4), hs, south=hs + text("H2", 32, 9), down=fill("brick", -1) + light(6, 6, 36, 42, "fire", 1),
          up=worn("green", .3, seed=4) + bolts(y=2, pitch=6) + vseam(24) + bars(2, 5, -5) + pool(5, 27, 22, 1.0, 34) + pool(43, 27, 22, 1.0, 34))
    b.box((H0 + 8, 12, H0 + 10), (H1 - 8, 16, H1 - 4), Paint(lambda f: [f.set(x, y, ("fire", (3, 2, 1, 1)[min(3, y)] if x % 8 in (2, 3, 4, 5) else 1, 1)) for y in range(f.h) for x in range(f.w)] and None), only=("north", "south", "east", "west"))
    b.box((H0 + 10, 62, H0 + 12), (H1 - 10, 70, H1 - 6), ch(.3) + louvre(2, 2, 24, 5), up=ch(.2))
    K = (128, 130)
    cone(b, K, 14, 9, 70, 80, ch(.4) + bolts(y=2, pitch=4), 8)
    vcyl(b, K, 9, 79, 160, fill("alu", -1.1) + hseam(20, 40, 60) + box(0, 4, 99, 6, "green", .4) + smudge(30, 0, 90, 26, -1.8) + run(20, 21, 18), n=8)
    vcyl(b, K, 10, 158, 163, ch(.6) + bolts(y=2, pitch=4), ch(-1.8), n=8, rim=False, down=("char", -.6))
    b.box((121, 163, 123), (135, 164, 137), None, up=ring_cap(Paint(lambda f: f.rect(0, 0, f.w, f.h, ("fire", 0, 1))), 6, 0, 8), solid=False)
    # exchangers: two shells one over the other
    for y in (19, 41):
        for z in (112, 142):
            b.box((12, y - 14 if y < 20 else y - 12, z), (30, y, z + 4), ch(.2))
        hcyl(b, "z", (y, 21), 10, 106, 154, lambda a: ("green", .1) if a < 9 or a > 40 else ("alu", -.8 if a % 10 else -2), (g(), g(.3) + bolts(y=3, pitch=4) + bolts(y=16, pitch=4)), n=16 if False else 8)
    pipe(b, [(21, 52, 112), (21, 58, 112), (21, 58, 92)], 5, **al), pipe(b, [(21, 62, 92), (21, 62, 70), (21, 62, 54), (32, 62, 54)][:1] + [(21, 62, 54), (32, 62, 54)], 5, **al)
    # overhead drum on its frame
    for x in (52, 86):
        for z in (110, 146):
            b.box((x, 5, z), (x + 4, 52, z + 4), ch(.2))
    b.box((48, 50, 106), (94, 54, 154), ch(.3), up=grate_on("char", .4), down=ch(-.6))
    hcyl(b, "z", (68, 71), 12, 108, 152, lambda a: ("green", .3) if a % 15 else ("green", -1.2), (g(.2), g(.4) + bolts(y=3, pitch=4) + bars(2, 9, 11, 2, 5)), n=8)
    handrail(b, (93, 54, 106), (94, 70, 154), "green", .9), handrail(b, (48, 54, 153), (94, 70, 154), "green", .9), handrail(b, (48, 54, 106), (49, 70, 154), "green", .9)
    lamp(b, (48, 68, 151), (51, 71, 154), "mercury", 2), lamp(b, (91, 68, 151), (94, 71, 154), "mercury", 2)
    for z in (116, 132):                                         # pumps under the drum
        hcyl(b, "x", (14, z + 4), 6, 58, 76, lambda a: ("green", (.5, -1)[a % 2]), (g(.3), g(.3)), n=8), b.box((54, 5, z - 2), (88, 8, z + 10), ch(.3)), b.box((76, 8, z - 1), (86, 21, z + 9), fill("iron", .6) + bolts(y=2, pitch=3))
    # connections: three to the north, two to the south
    for x, z0, zi in ((16, 0, 44), (80, 0, 82), (144, 0, 82), (48, 160, 104), (112, 160, 108)):
        lo, hi = min(z0, zi), max(z0, zi)
        a0, a1 = (2, hi) if z0 == 0 else (lo, 158)
        hcyl(b, "z", (12, x), 6, a0, a1, lambda a: ("alu", -.2 if a % 16 else -1.8), n=8, under=False)
        z = 0 if z0 == 0 else 158
        b.box((x - 8, 4, z), (x + 8, 20, z + 2), fill("steel", -1) + bolts(y=1, pitch=6, d=1.5) + bolts(y=-3, pitch=6, d=1.5))
    b.box((136, 5, 72), (154, 37, 82), ch(.4), east=ch(.4) + louvre(2, 5, 6, 10), north=ch(.4) + door(2, 3, 14, 27) + light(6, 7, 3, 1, "go", 0) + light(10, 7, 3, 1, "amber", 0))
    return m


def models():
    return [refinery()]
