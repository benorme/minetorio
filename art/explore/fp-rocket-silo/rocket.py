"""The rocket the silo builds: a clustered freight booster. Eight stock tanks round a
core make the first stage, one engine under each; an open truss lets the second
stage light; the cargo bay is as wide as the stage below it. Clean, sealed, new."""
import math
import painters
from kit import Model
from kit.paint import Paint
from painters import (NOTHING, T, add, bolts, brushed, door, fill, frame, h01, hazard, hseam, noise, text, vseam)
from shapes import cone, round_cap, vcyl
from silo import big, tidy

painters.ERA["rocket-silo-rocket"] = painters.LATE
C = (64, 64)
SKIRT, TANK, SPIDER, TRUSS, STAGE, FLARE, BAY, NOSE, TIP = 28, 56, 202, 210, 238, 304, 316, 388, 478
RING = 41                                          # how far out the tanks and engines stand


def crinkle(d=0):
    """Thermal blanket: gold film, creased."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                v = noise(x * 1.4 + y * .5, y, 3, 7) + .6 * noise(x - y, y * 1.6, 5, 9)
                f.set(x, y, T("foil", d + 2.6 * (v - .8) + (.9 if h01(x, y, 6) > .9 else 0)))
    return Paint(fn)


def skirt(f):
    """The tail: dark plate, a scorched lip, a hold-down pad at each corner, access doors."""
    n = f.w // 16
    fill("graphite", 1.5)(f), hseam(5, 22)(f), bolts(y=3, pitch=6)(f), bolts(y=26, pitch=6)(f)
    for i in range(16):
        x = i * n
        vseam(x)(f) if i % 2 else None
    for q in range(4):
        x = q * f.w // 4 + f.w // 8 + n // 2 - 8
        f.rect(x, 8, 16, 12, T("steel", -.3)), f.rect(x + 1, 9, 14, 10, T("steel", .6)), f.rect(x + 4, 12, 8, 4, T("ink", 0))
        for a, b in ((2, 10), (13, 10), (2, 17), (13, 17)):
            f.set(x + a, b, T("graphite", 0))
    for q in (0, 2):                                        # a way in for the engine crew, north and south
        door((f.w // 2 + q * f.w // 4) % f.w + n // 2 - 6, 3, 12, 22, d=.3)(f)
    for x in range(f.w):                                    # heat from below
        for y in range(18, f.h):
            add(f, x, y, -.12 * (y - 17) * (.5 + noise(x, y, 7, 3)))


def tank(i):
    """One stock tank: white or graphite in turn, weld rings, a frost line."""
    dark = i % 2
    def fn(f):
        fill("graphite", 1.7)(f) if dark else fill("white", .9)(f)
        hseam(20, 58, 96, 132)(f)
        for y in range(f.h):
            for x in range(f.w):
                if not dark and y < 58:
                    add(f, x, y, .35)
        f.rect(0, 0, f.w, 3, T("steel", .4)), f.rect(0, f.h - 4, f.w, 4, T("steel", 0))
        text("T%d" % (i + 1), f.w // 2 + 2, 64, "stencil" if dark else "ink", .4)(f)
    return Paint(fn)


def stage(f):
    """Second stage: bare metal barrel sections, a black band, the raceway's shadow."""
    brushed(.5)(f), hseam(20, 48)(f), bolts(y=19, pitch=5)(f)
    n = f.w // 16
    for i in range(16):
        vseam(i * n)(f) if i % 2 else None
    f.rect(0, 0, f.w, 4, T("graphite", 1.6))
    foil = crinkle(.2)(type(f)(f.w, 14, pal=f.pal))
    for y in range(14):
        f.px[f.h - 14 + y] = foil.px[y]
    f.rect(0, f.h - 15, f.w, 1, T("graphite", .2))


def bay(f):
    """Cargo bay: white panels, two loading doors, the freighter's number down its side."""
    n = f.w // 16
    fill("white", .9)(f), hseam(3, 40)(f), bolts(y=1, pitch=6)(f), bolts(y=-3, pitch=6)(f)
    for i in range(16):
        if i % 4 == 2:
            vseam(i * n)(f)
    for q in range(2):
        x = (f.w // 2 + q * f.w // 2) % f.w + n // 2 - 17                # south, and north across the join
        for k in (0, f.w) if x < 0 else (0,):
            door(x + k if x + k != 0 else 1, 8, 34, 56, handle=False, d=.25)(f)
            f.rect(x + k + 16, 10, 2, 52, T("graphite", .8))
            hazard(x + k + 1, 59, 32, 4, 4)(f)
            for a in (4, 28):
                f.rect(x + k + a, 14, 2, 4, T("steel", 0)), f.rect(x + k + a, 48, 2, 4, T("steel", 0))
    for q in (1, 3):
        x = q * f.w // 4 + n // 2 - 13
        big("TP", x + 1, 12, 3, "ink", .6)(f), big("01", x + 1, 32, 3, "ink", .6)(f)
        text("40T", x + 7, 54, "ink", .4)(f)


def lattice(f):
    """The open truss between stages."""
    for y in range(f.h):
        for x in range(f.w):
            u = y / (f.h - 1) * f.w / 2
            on = y < 3 or y > f.h - 4 or abs(x + .5 - u) < 1.6 or abs(f.w - x - .5 - u) < 1.6
            f.set(x, y, T("steel", .5 if y in (0, f.h - 3) else 0) if on else None)


def bell(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("steel", -.2 - 1.6 * y / f.h + (.9 if y % 6 == 0 else 0)) if y > 5 else T("copper", -.5 - .3 * (y % 2)))


def mouth(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c) / c
            f.set(x, y, T("steel", .4) if r > .86 else T("ink", 0) if r < .45 else T("graphite", -.6 + 1.2 * r))


def rocket():
    m = Model("rocket-silo-rocket", (4, 4), "none", res=32, contact=0)
    b = m.part("body")
    # engines: one under each tank
    for i in range(8):
        a = math.tau * i / 8
        c = (C[0] + RING * math.sin(a), C[1] + RING * math.cos(a))
        cone(b, c, 12, 6, 0, SKIRT, Paint(bell), n=8)
        x, z = round(c[0]), round(c[1])
        b.box((x - 12, 1, z - 12), (x + 12, 2, z + 12), None, down=round_cap(Paint(mouth), 11.6, 8), solid=False).raw = True
    cone(b, C, 12, 6, 4, SKIRT, Paint(bell), n=8)
    tidy(b, vcyl, C, 55, SKIRT, TANK, Paint(skirt), fill("graphite", 1) + bolts(y=8, pitch=9), down=None, rim=False)
    b.box((9, SKIRT, 9), (119, SKIRT + 1, 119), None, down=round_cap(fill("graphite", .2) + hseam(20, 50, 80) + vseam(20, 50, 80), 55.2), solid=False).facet = "lrtb"
    # first stage: eight tanks round a core
    b.box((34, TANK, 34), (94, SPIDER, 94), None, side=fill("graphite", -.4))
    for i in range(8):
        a = math.tau * i / 8
        c = (round(C[0] + RING * math.sin(a)), round(C[1] + RING * math.cos(a)))
        tidy(b, vcyl, c, 14, TANK, SPIDER, tank(i), n=8)
    # the spider beam that ties their heads, the truss, the vacuum engine seen through it
    tidy(b, vcyl, C, 55, SPIDER, TRUSS, fill("steel", -.2) + hseam(3) + bolts(y=5, pitch=6), fill("alu", -1.2) + bolts(y=12, pitch=8) + bolts(y=-13, pitch=8) + vseam(28, 81) + hseam(28, 81), down=("graphite", 0), rim=False)
    cone(b, C, 48, 40, TRUSS, STAGE, Paint(lattice), n=8, inside=Paint(lattice))
    cone(b, C, 20, 9, TRUSS + 1, STAGE - 4, Paint(bell), n=8)
    b.box((24, STAGE - 3, 24), (104, STAGE - 2, 104), None, down=round_cap(crinkle(-.6), 40), solid=False)
    # second stage, cargo bay, nose
    tidy(b, vcyl, C, 40, STAGE, FLARE, Paint(stage), None, down=("graphite", 0))
    cone(b, C, 40, 45, FLARE, BAY, fill("graphite", 1.6) + hseam(3))
    tidy(b, vcyl, C, 45, BAY, NOSE, Paint(bay), None)
    r = [45, 43, 36.5, 25, 11, 3]
    y = [NOSE, NOSE + 20, NOSE + 46, NOSE + 69, NOSE + 84, TIP]
    for k in range(5):
        dark = k > 2
        cone(b, C, r[k], r[k + 1], y[k], y[k + 1], (fill("graphite", 1.7) if dark else fill("white", .95)) + (hseam(-3) if k < 3 else NOTHING), n=16)
    b.box((56, NOSE + 60, 56), (72, NOSE + 83, 72), fill("graphite", 1.5)).raw = True      # shows dark through the joints of the cone
    b.box((60, TIP - 1, 60), (68, TIP + 1, 68), fill("steel", .4))
    # cable raceway up one side, from the tail to the bay
    for dx in (-1, 1):
        b.box((C[0] + (40 if dx > 0 else -46), STAGE + 4, 60), (C[0] + (46 if dx > 0 else -40), BAY + 6, 68), fill("graphite", 1.7) + hseam(18, 40, 62))
    return m


def models():
    return [rocket()]
